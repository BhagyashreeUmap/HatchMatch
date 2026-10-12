import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.ai.utils import call_with_retry, normalize_lang
from app.models.problem import ProblemCard

load_dotenv()

PROMPT_PATH = Path(__file__).parent / "prompts" / "structure_problem_v1.txt"
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.7-flash")


class StructuredProblem(BaseModel):
    status: str = "ok"  # "ok", "not_a_problem", "unsafe"
    language: str
    safe: bool
    card: ProblemCard
    card_en: ProblemCard


def _client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable is not set. Please set it in your .env file.")
    return genai.Client(api_key=api_key)


def _sanitize_card_data(card_raw: Any, default_title: str = "N/A") -> dict[str, str]:
    card_dict = card_raw if isinstance(card_raw, dict) else {}
    return {
        "title": str(card_dict.get("title") or default_title),
        "who": str(card_dict.get("who") or "N/A"),
        "pain": str(card_dict.get("pain") or "N/A"),
        "frequency": str(card_dict.get("frequency") or "N/A"),
        "workaround": str(card_dict.get("workaround") or "N/A"),
        "category": str(card_dict.get("category") or "Other"),
    }


def structure_problem(raw_text: str) -> StructuredProblem:
    prompt = PROMPT_PATH.read_text(encoding="utf-8").replace("{raw_text}", raw_text)
    client = _client()
    last_error = None

    for _ in range(2):  # first try + one retry on JSON/validation errors
        try:
            response = call_with_retry(
                lambda: client.models.generate_content(
                    model=MODEL,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.2,
                        response_mime_type="application/json",
                    ),
                )
            )

            raw_text_resp = response.text.strip()
            if raw_text_resp.startswith("```"):
                raw_text_resp = raw_text_resp.split("\n", 1)[-1]
                if raw_text_resp.endswith("```"):
                    raw_text_resp = raw_text_resp[:-3]
                raw_text_resp = raw_text_resp.strip()

            parsed = json.loads(raw_text_resp)

            # 1. Status normalization
            raw_status = str(parsed.get("status", "")).strip().lower()
            if raw_status in {"ok", "not_a_problem", "unsafe"}:
                status = raw_status
            elif parsed.get("safe") is False:
                status = "unsafe"
            else:
                status = "ok"

            # 2. Language normalization
            language = normalize_lang(parsed.get("language"))

            # 3. Safe flag consistency
            safe = (status == "ok")

            # 4. ProblemCard extraction and validation
            if status in {"unsafe", "not_a_problem"}:
                card_data = _sanitize_card_data(parsed.get("card"))
                card_en_data = _sanitize_card_data(parsed.get("card_en"))
                card = ProblemCard.model_validate(card_data)
                card_en = ProblemCard.model_validate(card_en_data)
            else:
                card = ProblemCard.model_validate(parsed.get("card", {}))
                card_en = ProblemCard.model_validate(parsed.get("card_en", parsed.get("card", {})))

            return StructuredProblem(
                status=status,
                language=language,
                safe=safe,
                card=card,
                card_en=card_en,
            )

        except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as e:
            last_error = e

    raise ValueError(f"structure_problem failed after retry: {last_error}")
