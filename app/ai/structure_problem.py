import json
import os
from pathlib import Path
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.models.problem import ProblemCard

load_dotenv()

PROMPT_PATH = Path(__file__).parent / "prompts" / "structure_problem_v1.txt"
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

class StructuredProblem(BaseModel):
    language: str
    safe: bool
    card: ProblemCard
    card_en: ProblemCard


def _client() -> genai.Client:
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:  # local testing with AI Studio key
        return genai.Client(api_key=api_key)
    return genai.Client(  # Vertex AI (needs billing)
        vertexai=True,
        project=os.getenv("GOOGLE_CLOUD_PROJECT"),
        location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
    )


def structure_problem(raw_text: str) -> StructuredProblem:
    prompt = PROMPT_PATH.read_text(encoding="utf-8").replace("{raw_text}", raw_text)
    client = _client()
    last_error = None
    for attempt in range(3):  # first try + one retry
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            return StructuredProblem.model_validate(json.loads(response.text))
        except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as e:
            last_error = e
    raise ValueError(f"structure_problem failed after retry: {last_error}")
