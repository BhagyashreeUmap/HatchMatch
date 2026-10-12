import json
from pathlib import Path

from google.genai import types
from pydantic import BaseModel, Field

from app.ai.structure_problem import MODEL, _client
from app.ai.understand_idea import IdeaCard
from app.ai.utils import call_with_retry

PROMPT_PATH = Path(__file__).parent / "prompts" / "compare_and_rate_v1.txt"
MAX_TEXT_CHARS = 1500


class _RawMatch(BaseModel):
    index: int
    similarity: int = Field(ge=0, le=100)
    same: str
    different: str


class FeatureRating(BaseModel):
    feature: str
    found: bool
    found_in: list[int] = []


class _RawComparison(BaseModel):
    matches: list[_RawMatch]
    features: list[FeatureRating]


class RatedMatch(BaseModel):
    index: int
    type: str
    title: str
    link: str
    similarity: int
    same: str
    different: str


class Comparison(BaseModel):
    matches: list[RatedMatch]
    features: list[FeatureRating]


def _check(raw: _RawComparison, idea: IdeaCard, n_matches: int) -> None:
    if sorted(m.index for m in raw.matches) != list(range(n_matches)):
        raise ValueError("match indexes do not cover every match exactly once")
    if sorted(f.feature for f in raw.features) != sorted(idea.features):
        raise ValueError("feature list does not match the idea's features")
    for f in raw.features:
        if any(i < 0 or i >= n_matches for i in f.found_in):
            raise ValueError("found_in has an invalid index")
        if not f.found:
            f.found_in = []


def compare_and_rate(idea: IdeaCard, matches: list[dict]) -> Comparison:
    """matches: list of {type, title, link, text} from the search step."""
    if not matches:  # nothing found: no AI call needed
        return Comparison(
            matches=[],
            features=[FeatureRating(feature=f, found=False) for f in idea.features],
        )

    idea_json = json.dumps(
        {"title": idea.title, "summary": idea.summary, "features": idea.features},
        ensure_ascii=False,
    )
    matches_json = json.dumps(
        [
            {"index": i, "type": m["type"], "title": m["title"],
             "text": m["text"][:MAX_TEXT_CHARS]}
            for i, m in enumerate(matches)
        ],
        ensure_ascii=False,
    )
    prompt = (
        PROMPT_PATH.read_text(encoding="utf-8")
        .replace("{idea_json}", idea_json)
        .replace("{matches_json}", matches_json)
    )

    client = _client()
    last_error = None
    for _ in range(2):  # parse/validation retries
        try:
            response = call_with_retry(
                lambda: client.models.generate_content(
                    model=MODEL,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.1,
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

            raw = _RawComparison.model_validate(json.loads(raw_text))
            _check(raw, idea, len(matches))
            by_index = {m.index: m for m in raw.matches}
            rated = [
                RatedMatch(
                    index=i,
                    type=matches[i]["type"],
                    title=matches[i]["title"],
                    link=matches[i]["link"],
                    similarity=by_index[i].similarity,
                    same=by_index[i].same,
                    different=by_index[i].different,
                )
                for i in range(len(matches))
            ]
            return Comparison(matches=rated, features=raw.features)
        except (json.JSONDecodeError, ValueError, TypeError, KeyError) as e:
            last_error = e

    raise ValueError(f"compare_and_rate failed after retries: {last_error}")
