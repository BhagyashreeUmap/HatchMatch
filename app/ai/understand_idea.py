import json
import time
from pathlib import Path

from google.genai import errors, types
from pydantic import BaseModel, Field, ValidationError

from app.ai.structure_problem import MODEL, _client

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
    for attempt in range(3):  # first try + two retries
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            return IdeaCard.model_validate(json.loads(response.text))
        except errors.ServerError as e:  # 503 etc: wait and retry
            last_error = e
            time.sleep(3)
        except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as e:
            last_error = e
    raise ValueError(f"understand_idea failed after retries: {last_error}")
