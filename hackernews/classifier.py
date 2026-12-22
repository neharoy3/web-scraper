import os
import json
from dotenv import load_dotenv
from groq import Groq, APIConnectionError, RateLimitError, APIStatusError
import time
import hashlib
from google import genai
from google.genai import types

load_dotenv()

AI_PROVIDER = "gemini"  #groq or gemini

client = None
gemini_client = None

if AI_PROVIDER == "groq":
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not found. Check your .env file.")
    client = Groq(api_key=api_key)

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

GEMINI_CACHE_FILE = "output/cache_gemini.json"

class TokenQuotaExceeded(Exception):
    pass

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

##CLASSIFICATION CASHING
CACHE_FILE = "output/cache_test.json"

#read prev classifications
def load_cache(cache_file=CACHE_FILE):
    try:
        with open(cache_file,"r",encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

#store updated classifications
def save_cache(cache, cache_file=CACHE_FILE):
    os.makedirs("output", exist_ok=True)
    with open(cache_file,"w",encoding="utf-8") as file:
        json.dump(cache, file, indent=4, ensure_ascii=False)

#unique fingerprint
def generate_cache_key(title, domain, content):
    data = f"{title}|{domain}|{content}"
    return hashlib.sha256(data.encode("utf-8")).hexdigest()

##AI OUTPUT VALIDATION
def validate_result(result):
    #check whether the response is a dict
    if not isinstance(result, dict):
        raise ValueError("AI returned an invalid response")

    #check required fields
    required_fields = {"categories","explanation","confidence"}

    if not required_fields.issubset(result.keys()):
        raise ValueError("AI response is missing required fields")

    #validate categories
    categories = result["categories"]
    if not isinstance(categories,list) or not categories:
        raise ValueError("Categories must be a non-empty list")

    invalid_categories = [
        category for category in categories if category not in CATEGORIES
    ]

    if invalid_categories:
        raise ValueError(f"Invalid categories: {invalid_categories}")

    if(len(categories)!=len(set(categories))):
        raise ValueError("Duplicate categories found")
    
    #validate explanation
    if not isinstance(result["explanation"],str) or not result["explanation"].strip():
        raise ValueError("Explanation must be a non-empty string")

    #validate confidence
    confidence = result["confidence"]
    if(isinstance(confidence,bool) or not isinstance(confidence,(int,float)) or not 0<=confidence<=1):
        raise ValueError("Confidence must be a number between 0 and 1")

    if "Other" in categories and len(categories)>1:
        raise ValueError("Other cannot be combined with other categories")
    return result

#API ERROR HANDLING WITH RETRIES
def call_groq(messages):
    max_attempts = 3
    for attempt in range(max_attempts):
        try:
            response = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages = messages,
                response_format = {"type":"json_object"}
            )
            return response

        except RateLimitError as error:
            message = str(error)
            #stop immediately if the token quota is exhausted
            if "TPD" in message or "tokens per day" in message.lower():
                raise TokenQuotaExceeded(message) from error

            #other rate limits can be retried
            if attempt==max_attempts-1:
                raise

            wait_time = 2**(attempt+1)
            print(f"Groq rate limit: {error}")
            print(f"Retrying in {wait_time} seconds...")
            time.sleep(wait_time)

        except (APIConnectionError, APIStatusError) as error:
            if attempt == max_attempts-1:
                raise
            wait_time = 2**(attempt+1)

            print(f"GROQ API error: {error}")
            print(f"Retrying in {wait_time} seconds...")
            time.sleep(wait_time)

#AI CLASSIFIER
def classify_story(title, domain, content, provider=AI_PROVIDER):
    if provider == "gemini":
        return classify_story_gemini(title, domain, content)
    elif provider != "groq":
        raise ValueError(f"Unsupported AI provider: {provider}")

    cache = load_cache()
    cache_key = generate_cache_key(title, domain, content)

    #check whether classification already exists
    if cache_key in cache:
        print("Using cached classification...")
        return validate_result(cache[cache_key])
    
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

    1. Classify based on the article's PRIMARY SUBJECT, not merely
    technical terms mentioned in it.

    2. Cybersecurity is for articles primarily about security,
    vulnerabilities, malware, attacks, encryption and defense.

    3. Digital Rights is for articles about digital ownership,
    privacy rights, open platforms, consumer rights, right to
    repair and digital sovereignty.

    4. Hardware is for articles primarily about physical computing
    components and hardware engineering.

    5. Linux is for Linux operating systems, distributions,
    kernel development and related tools.

    6. Do not classify an article as Cybersecurity merely because
    it mentions bootloaders, software integrity or permissions.

    7. Assign multiple categories only when the article genuinely
    covers multiple subjects.

    Return JSON with these fields:
    {{
        "categories": ["Linux"],
        "explanation": "The article discusses Linux kernel memory management.",
        "confidence": 0.98
    }}
    """

    response = call_groq([
        {
            "role":"system",
            "content":"You are a technology news classification assistant. Follow the user's category restrictions strictly."
        },
        {
            "role":"user",
            "content":prompt
        }
    ])

    #display token usage
    if response.usage:
        print("Prompt tokens:", response.usage.prompt_tokens)
        print("Completion tokens:", response.usage.completion_tokens)
        print("Total tokens:", response.usage.total_tokens)

    result = json.loads(response.choices[0].message.content)
    result = validate_result(result)

    #store in cache
    cache[cache_key] = result
    save_cache(cache)

    return result


#GEMINI CLASSIFIER
def classify_story_gemini(title, domain, content):
    cache = load_cache(GEMINI_CACHE_FILE)
    cache_key = generate_cache_key(title, domain, content)

    if cache_key in cache:
        print("Gemini cache hit. Skipping API call.")
        return validate_result(cache[cache_key])
    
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
    6. Do not classify an article as Cybersecurity merely because
       it mentions bootloaders, software integrity or permissions.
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
                    daily_quota_failures+= 1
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

    cache[cache_key] = result
    save_cache(cache, GEMINI_CACHE_FILE)

    return result