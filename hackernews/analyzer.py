from collections import Counter

def analyze_stories(all_stories):
    #count categories
    category_counts = Counter()

    for story in all_stories:
        for category in story["categories"]:
            category_counts[category]+= 1

    #total stories
    total_stories = len(all_stories)

    #average score and comments
    total_score = sum(story["score"] for story in all_stories)
    total_comments = sum(story["comments"] for story in all_stories)

    average_score = total_score/total_stories if total_stories else 0
    average_comments = total_comments/total_stories if total_stories else 0

    #top 5 stories by score
    top_stories = sorted(
        all_stories,
        key = lambda story: story["score"],
        reverse=True
    )[:5]

    #most discussed story
    most_discussed = max(
        all_stories,
        key = lambda story: story["comments"],
        default=None
    )

    #display insights
    print("\n===== HACKER NEWS INTELLIGENCE =====")
    print("Total stories:", total_stories)

    print("\n===== TOPIC POPULARITY =====")
    for category, count in category_counts.most_common():
        print(f"{category}: {count} stories")

    print("\n===== ENGAGEMENT =====")
    print(f"Average score: {average_score:.2f}")
    print(f"Average comments: {average_comments:.2f}")

    print("\n===== TOP 5 STORIES =====")
    for story in top_stories:
        print(f"{story['score']} points - {story['title']}")

    print("\n===== MOST DISCUSSED STORY =====")
    if most_discussed:
        print(most_discussed["title"])
        print("Comments:", most_discussed["comments"])

    return category_counts