"""Web search through Tavily.

The assistant uses this only when TAVILY_API_KEY is set. Results are real
external pages with titles, links and extracted text, so the model can cite
them. The service never invents a result and never logs the API key.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import settings


class WebSearchError(Exception):
    """A web search failure with a safe message for the user."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class WebSearchNotConfigured(WebSearchError):
    def __init__(self) -> None:
        super().__init__(
            "Web search is not configured. Set TAVILY_API_KEY in the backend .env."
        )


async def search_web(query: str, max_results: int | None = None) -> dict[str, Any]:
    """Run one Tavily search and return cited results."""
    if not settings.TAVILY_API_KEY:
        raise WebSearchNotConfigured()

    cleaned = (query or "").strip()
    if not cleaned:
        raise WebSearchError("Web search needs a query.")

    limit = max(1, min(int(max_results or settings.TAVILY_MAX_RESULTS), 10))
    payload = {
        "query": cleaned[:400],
        "max_results": limit,
        "search_depth": "basic",
        "include_answer": False,
        "include_raw_content": False,
    }
    base = settings.TAVILY_BASE_URL.rstrip("/")

    try:
        async with httpx.AsyncClient(timeout=settings.TAVILY_TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"{base}/search",
                headers={
                    "Authorization": f"Bearer {settings.TAVILY_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except httpx.TimeoutException:
        raise WebSearchError("Web search timed out. Please try again.")
    except httpx.HTTPError:
        raise WebSearchError("Web search is unreachable.")

    if response.status_code in (401, 403):
        raise WebSearchError("Tavily rejected the API key.")
    if response.status_code == 429:
        raise WebSearchError("Tavily rate limit reached. Try again later.")
    if response.status_code >= 400:
        raise WebSearchError(f"Tavily returned HTTP {response.status_code}.")

    try:
        data = response.json()
    except ValueError:
        raise WebSearchError("Tavily returned invalid data.")

    items = data.get("results") or []
    results = []
    for item in items[:limit]:
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        results.append(
            {
                "title": str(item.get("title") or url)[:200],
                "url": url,
                "content": str(item.get("content") or "")[:1200],
            }
        )

    return {
        "query": cleaned,
        "results": results,
        "count": len(results),
        "source": "TAVILY",
        "data_status": "web",
        "note": (
            "External web results. Cite the link and check it before you rely "
            "on it."
        ),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }
