import requests
from bs4 import BeautifulSoup
import time
from datetime import datetime, timezone

def scrape_stories():
    sections = {
        "Top": "https://news.ycombinator.com/",
        "Show": "https://news.ycombinator.com/show",
        "Ask": "https://news.ycombinator.com/ask"
    }

    all_stories = []

    seen_story_ids = set()

    #keywords
    categories = {
        "AI": [
            "artificial intelligence", "machine learning", "deep learning",
            "llm", "gpt", "neural network", "transformer", "inference",
            "generative ai", "agent", "chatgpt", "openai", "anthropic",
            "computer vision", "natural language processing", "rag"
        ],

        "Python": [
            "python", "django", "flask", "pytorch", "pandas",
            "numpy", "scikit-learn", "fastapi", "jupyter"
        ],

        "JavaScript": [
            "javascript", "node.js", "react", "typescript",
            "next.js", "vue", "angular", "bun", "deno",
            "svelte", "express.js"
        ],

        "Cybersecurity": [
            "cybersecurity", "hacking", "vulnerability", "malware",
            "zero-day", "encryption", "exploit", "ransomware",
            "phishing", "penetration testing", "infosec"
        ],

        "Cloud": [
            "cloud", "aws", "azure", "serverless",
            "cloudflare", "google cloud", "gcp", "lambda",
            "digitalocean"
        ],

        "Linux": [
            "linux", "ubuntu", "kernel", "unix",
            "fedora", "debian", "arch linux", "gnome",
            "bash", "shell"
        ],

        "DevOps": [
            "docker", "kubernetes", "jenkins", "devops",
            "ci/cd", "terraform", "ansible", "helm",
            "github actions", "continuous integration"
        ],

        "Database": [
            "mongodb", "postgresql", "mysql", "database",
            "redis", "sqlite", "supabase", "elasticsearch",
            "dynamodb", "mariadb", "cassandra"
        ]
    }

    total_pages = 3

    for section, url in sections.items():
        for page in range(1, total_pages + 1):
            print(f"Scraping {section} - page {page}...")

            response = requests.get(url, params={"p": page}, timeout = 15)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, "html.parser")
            stories = soup.select("tr.athing")

            for story in stories:
                title_tag = story.select_one(".titleline > a")
                if not title_tag:
                    continue

                title = title_tag.get_text("", strip=True)

                #prevent duplicates
                story_id = story.get("id")
                if not story_id:
                    continue
                if story_id in seen_story_ids:
                    continue

                title_lower = title.lower()
                matched_categories = []

                for category, keywords in categories.items():
                    for keyword in keywords:
                        if keyword in title_lower:
                            matched_categories.append(category)
                            break

                if not matched_categories:
                    matched_categories.append("Other")

                link = title_tag.get("href")
                if link and link.startswith("item?"):
                    link = "https://news.ycombinator.com/" + link

                #metadata (next row)
                metadata = story.find_next_sibling("tr")
                if not metadata:
                    continue

                seen_story_ids.add(story_id)
                
                score_tag = metadata.select_one(".score")
                author_tag = metadata.select_one('a[href^="user?id="]')
                time_tag = metadata.select_one(".age")

                score = int(score_tag.get_text(strip=True).split()[0]) if score_tag else 0
                author = author_tag.get_text("", strip=True) if author_tag else "Unknown"
                posted_time = time_tag.get_text("", strip=True) if time_tag else "Unknown"
                posted_timestamp = time_tag.get("title") if time_tag else None
                scraped_at = datetime.now(timezone.utc).isoformat()

                #comments link
                comments_tags = metadata.select('a[href^="item?id="]')
                comments_tag = comments_tags[-1] if comments_tags else None
                comments_text = comments_tag.get_text(strip=True) if comments_tag else "0"
                comments = (
                    int(comments_text.split()[0].replace(",", ""))
                    if comments_text.split()[0].isdigit()
                    else 0
                )

                discussion_link = (
                    "https://news.ycombinator.com/" + comments_tag["href"]
                    if comments_tag else None
                )

                story_data = {
                    "title": title,
                    "link": link,
                    "score": score,
                    "author": author,
                    "posted_time": posted_time,
                    "comments": comments,
                    "discussion_link": discussion_link,
                    "categories": matched_categories,
                    "section": section,
                    "story_id": story_id,
                    "posted_timestamp": posted_timestamp,
                    "scraped_at": scraped_at
                }

                all_stories.append(story_data)
            time.sleep(1)

    print("\nTotal stories collected:", len(all_stories))

    if all_stories:
        print(all_stories[0])
    else:
        print("No stories collected.")

    return all_stories
