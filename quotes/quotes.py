
from bs4 import BeautifulSoup
import requests
import json
import csv
import time
from urllib.parse import urljoin


BASE_URL = "https://quotes.toscrape.com/"
HEADERS = {
    "User-Agent": "MyLearningProject/1.0 (educational scraper)"
}

#main scraper to get quotes
def scrape_quotes() -> list[dict]:
    """Scrape quotes from all available pages."""
    all_quotes = []
    url = BASE_URL
    page_number = 1

    with requests.Session() as session:
        session.headers.update(HEADERS)

        while url:
            print(f"Scraping page {page_number}: {url}")

            try:
                response = session.get(url, timeout=15)
                response.raise_for_status()
            except requests.RequestException as error:
                print(f"Request failed: {error}")
                break

            soup = BeautifulSoup(response.text, "html.parser")
            quotes = soup.select("div.quote")

            if not quotes:
                print("No quotes found on this page.")
                break

            for quote in quotes:
                text = quote.select_one("span.text")
                author = quote.select_one("small.author")
                tags = quote.select("a.tag")

                quote_data = {
                    "quote": text.get_text(strip=True) if text else "",
                    "author": author.get_text(strip=True) if author else "",
                    "tags": [tag.get_text(strip=True) for tag in tags],
                    "source_page": url
                }

                all_quotes.append(quote_data)

            print(f"Found {len(quotes)} quotes.")

            #find the next page
            next_button = soup.select_one("li.next a")

            if next_button:
                url = urljoin(url, next_button.get("href"))
                page_number += 1
                time.sleep(1)
            else:
                url = None

    return all_quotes

#saved the scraped data in json and csv files
def save_scraped_data(data: list[dict]) -> None:
    """Save scraped data into JSON and CSV files."""

    #json
    with open("quotes.json", "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    #csv
    with open("quotes.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["quote", "author", "tags", "source_page"]
        )
        writer.writeheader()
        for item in data:
            row = item.copy()
            row["tags"] = ", ".join(row["tags"])
            writer.writerow(row)

    print("\nData saved successfully!")
    print("Files created: quotes.json and quotes.csv")

#execute scraper code
def main():
    print("Starting Quotes Scraper...\n")
    scraped_data = scrape_quotes()
    print("\nSCRAPING SUMMARY\n")
    print("----------------------------------------")
    print(f"Total quotes scraped: {len(scraped_data)}")

    if scraped_data:
        save_scraped_data(scraped_data)
    else:
        print("No data collected. Files were not created.")


if __name__ == "__main__":
    main()