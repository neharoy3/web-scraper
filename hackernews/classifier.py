import os
import json
import re
import time
import hashlib
from dotenv import load_dotenv
from groq import Groq, APIConnectionError, RateLimitError, APIStatusError
from google import genai
from google.genai import types

load_dotenv()

AI_PROVIDER = os.getenv("AI_PROVIDER", "groq").strip().lower()

client = None
gemini_client = None

if AI_PROVIDER == "groq":
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not found. Check your .env file.")

    #disable SDK retries, own retry logic handles them
    client = Groq(
        api_key=api_key,
        max_retries=0
    )

elif AI_PROVIDER == "gemini":
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        raise ValueError("GEMINI_API_KEY not found. Check your .env file.")
    gemini_client = genai.Client(api_key=gemini_api_key)

else:
    raise ValueError(f"Unsupported AI provider: {AI_PROVIDER}")

GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-helium",
    "gemini-4-helium"
]

#cache config
GROQ_CACHE_FILE = "output/cache_groq.json"
GEMINI_CACHE_FILE = "output/cache_gemini.json"

def load_cache(cache_file):
    try:
        with open(cache_file, "r", encoding="utf-8") as file:
            return json.load(file)

    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_cache(cache, cache_file):
    os.makedirs("output", exist_ok=True)

    temp_file = cache_file + ".tmp"

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(cache, file, indent=4, ensure_ascii=False)

    os.replace(temp_file, cache_file)


def generate_cache_key(title, domain, content):
    data = f"{title}|{domain}|{content}"

    return hashlib.sha256(
        data.encode("utf-8")
    ).hexdigest()

#custom exceptions
class TokenQuotaExceeded(Exception):
    pass

class GroqRateLimitExceeded(RuntimeError):
    pass

#categories config
CATEGORIES = [
    "AI",
    "Python",
    "JavaScript",
    "Cybersecurity",
    "Cloud",
    "Linux",
    "DevOps",
    "Database",
    "Digital Rights",
    "Hardware",
    "Other"
]

#AI output val
def validate_result(result):
    if not isinstance(result, dict):
        raise ValueError("AI returned an invalid response")

    required_fields = {
        "categories",
        "explanation",
        "confidence"
    }

    if not required_fields.issubset(result.keys()):
        raise ValueError("AI response is missing required fields")

    categories = result["categories"]

    if not isinstance(categories, list) or not categories:
        raise ValueError("Categories must be a non-empty list")

    invalid_categories = [
        category
        for category in categories
        if category not in CATEGORIES
    ]

    if invalid_categories:
        raise ValueError(f"Invalid categories: {invalid_categories}")

    if len(categories) != len(set(categories)):
        raise ValueError("Duplicate categories found")

    if (
        not isinstance(result["explanation"], str)
        or not result["explanation"].strip()
    ):
        raise ValueError("Explanation must be a non-empty string")

    confidence = result["confidence"]

    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not 0 <= confidence <= 1
    ):
        raise ValueError("Confidence must be a number between 0 and 1")

    if "Other" in categories and len(categories) > 1:
        raise ValueError("Other cannot be combined with other categories")

    return result

#groq retry
def get_retry_wait_time(error):

    headers = getattr(
        getattr(error, "response", None),
        "headers",
        {}
    ) or {}

    #first preference: retry-after header
    retry_after = headers.get("retry-after")

    if retry_after:
        try:
            return float(retry_after)
        except (ValueError, TypeError):
            pass

    #second preference: token reset header
    reset_tokens = headers.get("x-ratelimit-reset-tokens")

    if reset_tokens:
        match = re.search(
            r"([\d.]+)\s*(ms|s)",
            reset_tokens,
            re.IGNORECASE
        )

        if match:
            value = float(match.group(1))

            if match.group(2).lower() == "ms":
                return value / 1000

            return value

    #third preference: retry time in error message
    message = str(error)

    match = re.search(
        r"try again in ([\d.]+)\s*(ms|milliseconds|s|seconds)",
        message,
        re.IGNORECASE
    )

    if match:
        value = float(match.group(1))
        unit = match.group(2).lower()

        if unit.startswith("m"):
            return value / 1000

        return value

    return None

#groq api error handling w/ retries
def call_groq(messages):
    max_attempts = 4

    for attempt in range(max_attempts):
        try:
            response = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=messages,
                response_format={"type": "json_object"}
            )

            return response

        except RateLimitError as error:
            message = str(error)
            #daily token quota cannot be fixed by a short wait
            if (
                "TPD" in message.upper()
                or "tokens per day" in message.lower()
            ):
                raise TokenQuotaExceeded(message) from error

            #stop after the final retry
            if attempt == max_attempts - 1:
                raise GroqRateLimitExceeded(message) from error

            wait_time = get_retry_wait_time(error)

            #fallback if groq doesn't provide a retry interval
            if wait_time is None:
                wait_time = 2 ** (attempt + 1)

            #add a small buffer
            wait_time += 0.5

            print(f"\nGroq rate limit reached: {error}")
            print(
                f"Attempt {attempt + 1}/{max_attempts}"
            )
            print(
                f"Waiting {wait_time:.2f} seconds before retry..."
            )

            time.sleep(wait_time)

        except APIConnectionError as error:
            if attempt == max_attempts - 1:
                raise

            wait_time = 2 ** (attempt + 1)

            print(f"\nGroq connection error: {error}")
            print(f"Retrying in {wait_time} seconds...")

            time.sleep(wait_time)

        except APIStatusError as error:
            #retry only temporary server errors
            if error.status_code not in [500, 502, 503, 504]:
                raise

            if attempt == max_attempts - 1:
                raise

            wait_time = 2 ** (attempt + 1)

            print(f"\nGroq server error: {error}")
            print(f"Retrying in {wait_time} seconds...")

            time.sleep(wait_time)


#groq classifier
def classify_story_groq(title, domain, content):
    cache = load_cache(GROQ_CACHE_FILE)

    cache_key = generate_cache_key(
        title,
        domain,
        content
    )

    #check existing cache
    if cache_key in cache:
        try:
            print("Groq cache hit. Validating cached result.")

            result = validate_result(cache[cache_key])

            print("Cached classification is valid.")

            return result

        except (ValueError, TypeError, KeyError) as error:
            print(f"Invalid Groq cache entry: {error}")
            print("Removing invalid cache entry.")

            del cache[cache_key]

            save_cache(cache, GROQ_CACHE_FILE)

    prompt = f"""
    Analyze this technology news article.

    TITLE: {title}
    DOMAIN: {domain}

    CONTENT:
    {content[:6000]}

    Classify this article using ONLY these categories:
    {CATEGORIES}

    Rules:
    1. Assign one or more relevant categories.
    2. Use Other only if none of the categories fit.
    3. Do not invent new categories.
    4. Base your decision on the actual article content.
    5. Give a short explanation.
    6. Give a confidence score between 0 and 1.

    IMPORTANT CLASSIFICATION RULES:

    1. Classify based on the article's PRIMARY SUBJECT,
       not merely technical terms mentioned in it.

    2. Cybersecurity is for articles primarily about security,
       vulnerabilities, malware, attacks, encryption and defense.

    3. Digital Rights is for articles about digital ownership,
       privacy rights, open platforms, consumer rights,
       right to repair and digital sovereignty.

    4. Hardware is for articles primarily about physical
       computing components and hardware engineering.

    5. Linux is for Linux operating systems, distributions,
       kernel development and related tools.

    6. Do not classify an article as Cybersecurity merely
       because it mentions bootloaders, software integrity
       or permissions.

    7. Assign multiple categories only when the article
       genuinely covers multiple subjects.

    Return JSON with these fields:

    {{
        "categories": ["Linux"],
        "explanation": "The article discusses Linux kernel development.",
        "confidence": 0.98
    }}
    """

    response = call_groq([
        {
            "role": "system",
            "content": (
                "You are a technology news classification assistant. "
                "Follow the user's category restrictions strictly."
            )
        },
        {
            "role": "user",
            "content": prompt
        }
    ])

    #display token usage
    if response.usage:
        print("Prompt tokens:", response.usage.prompt_tokens)
        print("Completion tokens:", response.usage.completion_tokens)
        print("Total tokens:", response.usage.total_tokens)

    result = json.loads(
        response.choices[0].message.content
    )

    result = validate_result(result)

    # Store valid classification
    cache[cache_key] = result

    save_cache(cache, GROQ_CACHE_FILE)

    return result


#gemini classifier
def classify_story_gemini(title, domain, content):
    cache = load_cache(GEMINI_CACHE_FILE)

    cache_key = generate_cache_key(
        title,
        domain,
        content
    )

    #check Gemini cache
    if cache_key in cache:
        try:
            print("Gemini cache hit. Validating cached result.")

            result = validate_result(cache[cache_key])

            print("Cached classification is valid.")

            return result

        except (ValueError, TypeError, KeyError) as error:
            print(f"Invalid Gemini cache entry: {error}")
            print("Removing invalid cache entry.")

            del cache[cache_key]

            save_cache(cache, GEMINI_CACHE_FILE)

    prompt = f"""
    Analyze this technology news article.

    TITLE: {title}
    DOMAIN: {domain}

    CONTENT:
    {content[:6000]}

    Classify this article using ONLY these categories:
    {CATEGORIES}

    Rules:
    1. Assign one or more relevant categories.
    2. Use Other only if none of the categories fit.
    3. Do not invent new categories.
    4. Base your decision on the actual article content.
    5. Give a short explanation.
    6. Give a confidence score between 0 and 1.

    IMPORTANT CLASSIFICATION RULES:

    1. Classify based on the article's PRIMARY SUBJECT.

    2. Cybersecurity is for security, vulnerabilities, malware,
       attacks, encryption and defense.

    3. Digital Rights is for privacy rights, digital ownership,
       open platforms, consumer rights, right to repair and
       digital sovereignty.

    4. Hardware is for physical computing components and
       hardware engineering.

    5. Linux is for Linux operating systems, distributions,
       kernel development and related tools.

    6. Do not classify an article as Cybersecurity merely
       because it mentions bootloaders, software integrity
       or permissions.

    7. Assign multiple categories only when genuinely relevant.

    Return JSON with these fields:

    {{
        "categories": ["Linux"],
        "explanation": "The article discusses Linux kernel development.",
        "confidence": 0.98
    }}
    """

    result = None
    response = None

    daily_quota_failures = 0

    for model in GEMINI_MODELS:
        try:
            print(f"\nTrying Gemini model: {model}")

            response = gemini_client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json"
                )
            )

            result = json.loads(response.text)
            result = validate_result(result)
            print(f"Successfully classified using: {model}")

            break

        except Exception as error:
            error_code = getattr(error, "code", None)
            error_message = str(error).lower()

            if error_code == 429:
                if any(term in error_message for term in [
                    "per day",
                    "daily",
                    "per_day",
                    "requests per day"
                ]):

                    daily_quota_failures += 1

                    print(f"{model} daily quota exhausted.")

                else:
                    print(f"{model} rate limit reached: {error}")

            elif error_code in [500, 502, 503, 504]:
                print(f"{model} temporarily unavailable: {error}")

            elif isinstance(error, (json.JSONDecodeError, ValueError)):
                print(f"{model} returned invalid classification: {error}")

            else:
                raise

            print("Trying next model...")

    if result is None:
        if daily_quota_failures == len(GEMINI_MODELS):
            raise TokenQuotaExceeded(
                "Daily quota exhausted for all Gemini models."
            )

        raise RuntimeError("All Gemini models failed.")

    #display token usage
    usage = response.usage_metadata

    if usage:
        print("\nGemini token usage:")
        print("Prompt tokens:", usage.prompt_token_count)
        print("Output tokens:", usage.candidates_token_count)
        print("Total tokens:", usage.total_token_count)

    #store valid classification
    cache[cache_key] = result
    save_cache(cache, GEMINI_CACHE_FILE)

    return result


#main classifier router
def classify_story(title, domain, content, provider=AI_PROVIDER):
    if provider == "gemini":
        return classify_story_gemini(
            title,
            domain,
            content
        )

    elif provider == "groq":
        return classify_story_groq(
            title,
            domain,
            content
        )

    else:
        raise ValueError(
            f"Unsupported AI provider: {provider}"
        )
