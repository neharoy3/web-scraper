from scraper import scrape_stories
from analyzer import analyze_stories
from exporter import (
    export_stories,
    save_history,
    load_checkpoint,
    save_checkpoint
)
from article_extractor import extract_article
from classifier import (
    classify_story,
    TokenQuotaExceeded,
    AI_PROVIDER,
    validate_result
)


def main():
    all_stories = scrape_stories()
    total_to_process = len(all_stories)
    checkpoint = load_checkpoint()

    # Restore previously classified stories only after validation
    for story in all_stories:
        story_id = str(story["story_id"])
        saved = checkpoint.get(story_id)

        if not saved or saved.get("processing_status") != "classified":
            continue

        try:
            # Validate the saved classification
            validated = validate_result(saved.get("classification"))

            # Ensure the separately saved categories match
            if saved.get("categories") != validated["categories"]:
                raise ValueError(
                    "Checkpoint categories do not match classification"
                )

            story["categories"] = validated["categories"]
            story["classification"] = validated
            story["content_source"] = saved.get(
                "content_source", "unknown"
            )
            story["processing_status"] = "classified"

        except (ValueError, TypeError, KeyError) as error:
            print(
                f"Invalid checkpoint for story {story_id}: {error}"
            )
            print("Story will be classified again.")

            story["categories"] = []
            story["classification"] = None
            story["content_source"] = "unknown"
            story["processing_status"] = "pending"

    # Persist restored records and migrate legacy checkpoint entries
    save_checkpoint(all_stories)

    # Process stories
    for index, story in enumerate(all_stories, start=1):
        if story.get("processing_status") == "classified":
            print(f"Already classified. Skipping: {story['title']}")
            continue

        print(
            f"\n[{index}/{total_to_process}] "
            f"Processing: {story['title']}"
        )

        story["processing_status"] = "processing"

        extracted = extract_article(story["link"])

        if not extracted:
            print("Article extraction failed. Skipping AI classification")

            story["categories"] = []
            story["classification"] = None
            story["content_source"] = None
            story["processing_status"] = "extraction_failed"

            save_checkpoint(all_stories)
            continue

        # Store extraction source and extract actual text
        content = extracted["content"]
        story["content_source"] = extracted["content_source"]

        print("Content source:", story["content_source"])

        try:
            result = classify_story(
                title=story["title"],
                domain=story.get("domain", ""),
                content=content
            )

            # Validate the new classification too
            result = validate_result(result)

            story["categories"] = result["categories"]
            story["classification"] = result
            story["processing_status"] = "classified"

            print("Categories:", result["categories"])

        except TokenQuotaExceeded as error:
            print(f"\n{AI_PROVIDER.upper()} token quota exhausted!")
            print(error)

            story["processing_status"] = "pending"
            save_checkpoint(all_stories)
            break

        except RuntimeError as error:
            print(f"\n{AI_PROVIDER.upper()} classification failed!")
            print(error)

            story["processing_status"] = "pending"
            save_checkpoint(all_stories)
            break

        except Exception as error:
            print(f"Classification failed: {error}")

            story["categories"] = []
            story["classification"] = None
            story["processing_status"] = "classification_failed"

        save_checkpoint(all_stories)

    # Collect successfully classified stories
    classified_stories = [
        story for story in all_stories
        if story.get("processing_status") == "classified"
        and story.get("categories")
    ]

    # Analyze and export results
    category_counts = analyze_stories(classified_stories)

    export_stories(all_stories, category_counts)
    save_history(classified_stories, category_counts)


if __name__ == "__main__":
    main()
