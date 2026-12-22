import requests
import trafilatura
from io import BytesIO
from bs4 import BeautifulSoup
from pypdf import PdfReader


def extract_article(url):
    try:
        response = requests.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; HackerNewsScraper/1.0)"
            },
            timeout=(5, 15)
        )

        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "").lower()

        #PDF extraction
        if "application/pdf" in content_type:
            pdf = PdfReader(BytesIO(response.content))

            text = "\n".join(
                page.extract_text() or ""
                for page in pdf.pages
            )

            if text.strip():
                print(f"Successfully extracted PDF: {url}")
                return {
                    "content": text,
                    "content_source": "pdf"
                }

            print(f"No extractable PDF text: {url}")
            return None

        #plain-text extraction
        if "text/plain" in content_type:
            text = response.text.strip()

            if text:
                print(f"Successfully extracted plain text: {url}")
                return {
                    "content": text,
                    "content_source": "plain_text"
                }

            print(f"Empty text file: {url}")
            return None

        #HTML extraction
        if (
            "text/html" in content_type
            or "application/xhtml+xml" in content_type
        ):
            content = trafilatura.extract(
                response.text,
                include_comments=False,
                include_tables=True
            )

            if content:
                print(f"Successfully extracted HTML article: {url}")
                return {
                    "content": content,
                    "content_source": "full_article"
                }

            #metadata fallback
            soup = BeautifulSoup(response.text, "html.parser")

            title = (
                soup.title.get_text(strip=True)
                if soup.title else ""
            )

            description = ""

            for attribute in [
                {"name": "description"},
                {"property": "og:description"},
                {"name": "twitter:description"}
            ]:
                tag = soup.find("meta", attrs=attribute)

                if tag and tag.get("content"):
                    description = tag["content"].strip()
                    break

            metadata = "\n".join(
                item for item in [
                    f"Title: {title}" if title else "",
                    f"Description: {description}" if description else ""
                ] if item
            )

            if metadata:
                print(f"Using metadata only: {url}")
                return {
                    "content": metadata,
                    "content_source": "metadata_only"
                }

            print(f"No extractable content or metadata: {url}")
            return None

        print(f"Unsupported content type: {content_type}")
        return None

    except requests.HTTPError as error:
        print(f"HTTP error: {error}")

    except requests.Timeout:
        print(f"Request timed out: {url}")

    except requests.ConnectionError as error:
        print(f"Connection error: {error}")

    except requests.RequestException as error:
        print(f"Request failed: {error}")

    except Exception as error:
        print(f"Content extraction failed: {error}")

    return None
