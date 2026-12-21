import requests
import trafilatura

def extract_article(url):
    try:
        response = requests.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; HackerNewsScraper/1.0)"
            },
            timeout=15
        )
        response.raise_for_status()

        content = trafilatura.extract(
            response.text,
            include_comments = False,
            include_tables = True
        )
        if not content:
            return None

        return content
    except requests.RequestException as error:
        print(f"Article extraction failed: {error}")
        return None