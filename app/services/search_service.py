
from app.ai.structure_problem import MODEL, _client
from app.ai.utils import call_with_retry
from google.genai import types


MAX_RESULTS_PER_CATEGORY = 5


def _search_category(idea_text: str, category: str) -> list[dict]:
    """Search the web for existing work in one category."""

    prompts = {
        "product": (
            "Find existing products, apps, websites, and commercial tools "
            "related to this idea. Prefer official product pages."
        ),
        "research_paper": (
            "Find relevant academic research papers, preferably publisher, "
            "journal, conference, DOI, or university repository pages."
        ),
        "patent": (
            "Find relevant patent records. Prefer official patent database "
            "pages such as Google Patents or patent office websites."
        ),
    }

    prompt = f"""
You are researching existing work for an idea-checking platform.

Idea:
{idea_text}

Research category: {category}

Task:
{prompts[category]}

Use Google Search to find relevant sources.
Discuss only sources supported by the search results.
Do not invent titles, authors, dates, patent numbers, or URLs.
Explain briefly why each source is relevant.
Prefer distinct sources and include source-specific information.
"""

    client = _client()

    response = call_with_retry(
        lambda: client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                tools=[
                    types.Tool(
                        google_search=types.GoogleSearch()
                    )
                ],
            ),
        )
    )

    candidates = response.candidates or []
    if not candidates:
        return []

    metadata = candidates[0].grounding_metadata
    if not metadata or not metadata.grounding_chunks:
        return []

    # Associate grounded response passages with their source URLs.
    snippets_by_index = {}

    for support in metadata.grounding_supports or []:
        segment = support.segment
        if not segment or not segment.text:
            continue

        for index in support.grounding_chunk_indices or []:
            snippets_by_index.setdefault(index, []).append(segment.text)

    results = []
    seen_urls = set()

    for index, chunk in enumerate(metadata.grounding_chunks):
        web_source = chunk.web
        if not web_source or not web_source.uri:
            continue

        url = web_source.uri
        title = web_source.title or "Untitled source"

        if url in seen_urls:
            continue
        seen_urls.add(url)

        snippets = snippets_by_index.get(index, [])
        source_text = " ".join(dict.fromkeys(snippets))

        results.append({
            "type": category,
            "title": title,
            "link": url,
            "text": source_text[:1500],
            # Similarity must be calculated separately.
            # Do not treat search ranking as similarity.
            "similarity": 0,
        })

        if len(results) >= MAX_RESULTS_PER_CATEGORY:
            break

    return results


def search_existing_solutions(idea_text: str) -> list[dict]:
    """Search for existing products, papers, and patents."""

    if not idea_text or not idea_text.strip():
        raise ValueError("idea_text cannot be empty")

    results = []

    for category in ("product", "research_paper", "patent"):
        results.extend(_search_category(idea_text.strip(), category))

    return results
