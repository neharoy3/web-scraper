from scraper import scrape_stories
from analyzer import analyze_stories
from exporter import export_stories, save_history
from article_extractor import extract_article
from classifier import classify_story

def main():
    all_stories = scrape_stories()
    total_to_process = len(all_stories)

    for index, story in enumerate(all_stories[:5], start=1):
        print(f"\n[{index}/{total_to_process}] Processing: {story['title']}")

        story['processing_status']='processing'
        content = extract_article(story['link'])
        if not content:
            print("Article extraction failed. Skipping AI classification")
            story['categories']=[]
            story['classification']=None
            story['processing_status'] = 'extraction_failed'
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

        except Exception as error:
            print(f"Classification failed: {error}")
            story['categories']=[]
            story['classification']=None
            story['processing_status'] = 'classification_failed'

    classified_stories = [
        story for story in all_stories
        if story['categories']
    ]

    category_counts = analyze_stories(classified_stories)

    export_stories(all_stories, category_counts)
    save_history(classified_stories, category_counts)

if __name__ == "__main__":
    main()
