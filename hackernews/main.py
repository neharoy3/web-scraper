from scraper import scrape_stories
from analyzer import analyze_stories
from exporter import (
    export_stories,
    save_history,
    load_checkpoint,
    save_checkpoint
)
from article_extractor import extract_article
from classifier import classify_story, TokenQuotaExceeded, AI_PROVIDER

def main():
    all_stories = scrape_stories()
    total_to_process = len(all_stories)
    checkpoint = load_checkpoint()

    for story in all_stories:
        saved = checkpoint.get(str(story["story_id"]))
        if saved and saved["processing_status"]=="classified":
            story["categories"] = saved["categories"]
            story["classification"] = saved["classification"]
            story["processing_status"] = "classified"

    for index, story in enumerate(all_stories, start=1):
        if story.get("processing_status") == "classified":
            print(f"Already classified. Skipping: {story['title']}")
            continue
        print(f"\n[{index}/{total_to_process}] Processing: {story['title']}")

        story['processing_status']='processing'
        content = extract_article(story['link'])
        if not content:
            print("Article extraction failed. Skipping AI classification")
            story['categories']=[]
            story['classification']=None
            story['processing_status'] = 'extraction_failed'
            save_checkpoint(all_stories)
            continue

        try:
            result = classify_story(
                title=story['title'],
                domain=story.get("domain",""),
                content=content
            )

            story['categories']=result['categories']
            story['classification']=result
            story['processing_status'] = 'classified'

            print("Categories:", result['categories'])

        except TokenQuotaExceeded as error:
            print(f"\n{AI_PROVIDER.upper()} token quota exhausted!")
            print(error)
            story['processing_status'] = 'pending'
            save_checkpoint(all_stories)
            break

        except RuntimeError as error:
            print("\nAll Gemini models failed!")
            print(error)
            story['processing_status'] = 'pending'
            save_checkpoint(all_stories)
            break

        except Exception as error:
            print(f"Classification failed: {error}")
            story['categories']=[]
            story['classification']=None
            story['processing_status'] = 'classification_failed'

        save_checkpoint(all_stories)

    classified_stories = [
        story for story in all_stories
        if story['categories']
    ]

    category_counts = analyze_stories(classified_stories)

    export_stories(all_stories, category_counts)
    save_history(classified_stories, category_counts)

if __name__ == "__main__":
    main()