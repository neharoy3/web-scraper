import json
import csv
import os
from datetime import datetime, timezone

def export_stories(all_stories, category_counts):
    os.makedirs("output", exist_ok=True)

    #save to json
    with open("output/stories.json", "w", encoding="utf-8") as file:
        json.dump(all_stories, file, indent=4, ensure_ascii=False)
    print("\nData saved to stories.json")

    #save to csv
    if all_stories:
        with open("output/stories.csv", "w", newline="", encoding="utf-8") as file:
            fieldnames = list(dict.fromkeys(
                key for story in all_stories
                for key in story.keys()
            ))
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_stories)
        print("\nData saved to stories.csv")
    else:
        print("\nNo stories available to save in csv")

    #calculate analytics
    total_scraped = len(all_stories)
    total_processed = sum(
        1 for story in all_stories
        if story.get('processing_status') in [
            'classified',
            'extraction_failed',
            'classification_failed'
        ]
    )
    total_classified = sum(
        1 for story in all_stories
        if story.get('processing_status')=='classified'
    )
    total_failed = sum(
        1 for story in all_stories
        if story.get('processing_status') in [
            'extraction_failed',
            'classification_failed'
        ]
    )

    total_extraction_failed = sum(
        1 for story in all_stories
        if story.get("processing_status") == "extraction_failed"
    )

    total_classification_failed = sum(
        1 for story in all_stories
        if story.get("processing_status") == "classification_failed"
    )

    total_pending = sum(
        1 for story in all_stories
        if story.get("processing_status") == "pending"
    )

    classified_stories = [
        story for story in all_stories
        if story.get('processing_status')=='classified'
    ]
    total_stories = len(classified_stories)
    
    average_score = (
        sum(story["score"] for story in classified_stories)/total_stories
        if total_stories else 0
    )

    average_comments = (
        sum(story["comments"] for story in classified_stories)/total_stories
        if total_stories else 0
    )

    top_stories = sorted(
        classified_stories,
        key=lambda story: story["score"],
        reverse=True
    )[:5]

    most_discussed = max(
        classified_stories,
        key=lambda story: story["comments"],
        default=None
    )

    #prepare trends report
    trends = {
         "total_scraped": total_scraped,
        "total_processed": total_processed,
        "total_classified": total_classified,
        "total_failed": total_failed,
        "total_extraction_failed": total_extraction_failed,
        "total_classification_failed": total_classification_failed,
        "total_pending": total_pending,
        "total_unprocessed": total_scraped - total_processed - total_pending,
        "category_counts": dict(category_counts),
        "average_score": round(average_score, 2),
        "average_comments": round(average_comments, 2),
        "top_5_stories": [
            {
                "title": story["title"],
                "score": story["score"],
                "link": story["link"]
            }
            for story in top_stories
        ],
        "most_discussed": {
            "title": most_discussed["title"],
            "comments": most_discussed["comments"],
            "link": most_discussed["link"]
        } if most_discussed else None
    }

    #save trends
    with open("output/trends.json", "w", encoding="utf-8") as file:
        json.dump(trends, file, indent=4, ensure_ascii=False)

    print("\nAnalytics report saved to trends.json")

#read history, create snapshot of current run, saved updated history
def save_history(all_stories, category_counts):
    os.makedirs("output", exist_ok=True)
    history_file = "output/history.json"

    #load existing history
    try:
        with open(history_file,"r",encoding="utf-8") as file:
            history = json.load(file)
        if not isinstance(history, list):
            history=[]
    except (FileNotFoundError, json.JSONDecodeError):
        history=[]

    #create current snapshot
    total_stories = len(all_stories)
    snapshot = {
        "scraped_at":datetime.now(timezone.utc).isoformat(),
        "total_stories": total_stories,
        "category_counts": dict(category_counts),
        "average_score": (
            round(sum(s["score"] for s in all_stories)/total_stories, 2) if total_stories else 0
        ),
        "average_comments": (
            round(sum(s["comments"] for s in all_stories)/total_stories, 2) if total_stories else 0
        )
    }

    #append snapshot
    history.append(snapshot)

    #save updated history
    with open(history_file,"w",encoding="utf-8") as file:
        json.dump(history, file, indent=4, ensure_ascii=False)
    print("\nHistorical snapshot saved to history.json")

#checkpointing
def load_checkpoint():
    checkpoint_file = "output/progress.json"

    try:
        with open(checkpoint_file,"r",encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_checkpoint(all_stories):
    os.makedirs("output", exist_ok=True)

    checkpoint_file = "output/progress.json"
    checkpoint = load_checkpoint()

    #migrate existing checkpoint records
    for story in checkpoint.values():
        story.setdefault("content_source", "unknown")

    #update records from the current scrape
    for story in all_stories:
        if story.get("processing_status") in [
            "classified",
            "extraction_failed",
            "classification_failed",
            "pending"
        ]:
            checkpoint[str(story["story_id"])] = {
                "categories": story.get("categories", []),
                "classification": story.get("classification"),
                "content_source": story.get("content_source", "unknown"),
                "processing_status": story["processing_status"]
            }

    #save safely
    temp_file = checkpoint_file + ".tmp"

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(checkpoint, file, indent=4, ensure_ascii=False)

    os.replace(temp_file, checkpoint_file)