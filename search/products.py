import json
import os
from typing import Dict, List, NamedTuple
from urllib.parse import quote_plus

from google import genai
from google.genai import types

from app.ai.utils import call_with_retry


class ProductResult(NamedTuple):
    items: List[Dict]
    note: str


PROMPT_TEMPLATE = """You are an expert product analyst.
Given the following user problem or startup idea, name up to 3 well-known existing commercial apps, platforms, products, or tools that address this or related spaces.

Problem / Idea:
{query}

Return ONLY valid JSON in exactly this format with no markdown fences:
[
  {{"name": "App or Product Name", "summary": "One-line summary of what it does and how it relates."}}
]

Rules:
- List up to 3 real, well-known products.
- Do NOT provide any URLs or websites. Any URLs provided will be discarded.
- If none exist or you are unsure, return an empty array [].
"""


def fetch_products(query: str, limit: int = 3) -> ProductResult:
    """
    Asks Gemini WITHOUT search grounding for up to 3 existing commercial products/tools.
    Ignores any URLs returned by the model; builds Google Search links in code.
    Labels results 'AI-suggested, please verify'.
    Never raises exceptions to the caller.
    """
    if not query or not query.strip():
        return ProductResult([], "Query is empty.")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return ProductResult([], "GEMINI_API_KEY is not set in environment.")

    model_name = os.getenv("GEMINI_MODEL", "gemini-3.7-flash")
    prompt = PROMPT_TEMPLATE.format(query=query.strip())

    try:
        client = genai.Client(api_key=api_key)

        response = call_with_retry(
            lambda: client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
        )

        raw_text = (getattr(response, "text", "") or "").strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.split("\n", 1)[-1]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]
            raw_text = raw_text.strip()

        parsed = json.loads(raw_text)
        if isinstance(parsed, dict) and "products" in parsed:
            parsed = parsed["products"]
        if not isinstance(parsed, list):
            return ProductResult([], f"Malformed response: expected JSON list, got {type(parsed).__name__}")

        products = []
        for item in parsed[:limit]:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            summary = str(item.get("summary") or "").strip()
            # Construct link in code - ignore any model-generated URLs
            link = f"https://www.google.com/search?q={quote_plus(name)}"

            products.append({
                "name": name,
                "summary": summary,
                "link": link,
                "source": "AI-suggested, please verify",
            })

        note = "" if products else "No products suggested by model."
        return ProductResult(products, note)

    except Exception as exc:
        return ProductResult([], f"Product discovery failed: {exc}")
