"""
Tavily search wrapper.
Free tier gives 1 000 credits/month — more than enough for this project.
"""

import os
from tavily import TavilyClient


def get_tavily_client() -> TavilyClient:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise ValueError("TAVILY_API_KEY not set in environment variables.")
    return TavilyClient(api_key=api_key)


def search_company(query: str, max_results: int = 5) -> dict:
    """
    Run an advanced Tavily search and return structured results.

    Returns:
        {
            "results": [{"title": ..., "url": ..., "content": ...}, ...],
            "formatted": "Full text blob for LLM consumption"
        }
    """
    client = get_tavily_client()

    try:
        response = client.search(
            query=query,
            search_depth="advanced",
            max_results=max_results,
            include_answer=True,          # Tavily's own AI answer
            include_raw_content=False,
        )
    except Exception as e:
        return {
            "results": [],
            "formatted": f"Search failed: {str(e)}",
            "error": str(e),
        }

    results = response.get("results", [])
    tavily_answer = response.get("answer", "")

    # Build a clean text blob for the LLM
    lines = []
    if tavily_answer:
        lines.append(f"[Tavily Summary]: {tavily_answer}\n")

    for i, r in enumerate(results, 1):
        lines.append(f"[Source {i}] {r.get('title', 'No title')}")
        lines.append(f"URL: {r.get('url', '')}")
        lines.append(r.get("content", "")[:800])   # cap per-result to 800 chars
        lines.append("")

    return {
        "results": results,
        "formatted": "\n".join(lines),
        "count": len(results),
    }
