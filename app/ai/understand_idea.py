import json
from pathlib import Path

from google.genai import types
from pydantic import BaseModel, Field, ValidationError

from app.ai.structure_problem import MODEL, _client
from app.ai.utils import call_with_retry

PROMPT_PATH = Path(__file__).parent / "prompts" / "understand_idea_v1.txt"


class IdeaCard(BaseModel):
    safe: bool
    title: str
    summary: str
    features: list[str] = Field(max_length=5)
    keywords: list[str]


def understand_idea(idea_text: str) -> IdeaCard:
    prompt = PROMPT_PATH.read_text(encoding="utf-8").replace("{idea_text}", idea_text)
    client = _client()
    last_error = None

    for _ in range(2):  # retry on parse/validation errors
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
            raw_text = response.text.strip()
            if raw_text.startswith("```"):
                raw_text = raw_text.split("\n", 1)[-1]
                if raw_text.endswith("```"):
                    raw_text = raw_text[:-3]
                raw_text = raw_text.strip()

            return IdeaCard.model_validate(json.loads(raw_text))
        except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as e:
            last_error = e

    raise ValueError(f"understand_idea failed after retries: {last_error}")
