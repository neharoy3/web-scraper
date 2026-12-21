from scraper import scrape_stories
from analyzer import analyze_stories
from exporter import export_stories, save_history

def main():
    all_stories = scrape_stories()
    category_counts = analyze_stories(all_stories)
    export_stories(all_stories, category_counts)
    save_history(all_stories, category_counts)
if __name__ == "__main__":
    main()
