"""
GenSeo AI — SerpApi Client (portable)
=========================================
Standalone wrapper around the real SerpApi (serpapi.com) Google Search API.

Extracted from app.infrastructure.fallback_chains.serpapi_fallback() so the
same connection logic can be dropped into another Python agent/tool without
pulling in this project's Settings/circuit-breaker/Redis stack. Only
dependency is `httpx`.

Usage as a plain function:
    from serpapi_client import serpapi_search
    data = await serpapi_search("máy lọc nước", location="Vietnam")

Usage as an agent tool (OpenAI/Claude function-calling style):
    result = await serpapi_search_tool(keyword="máy lọc nước", location="Vietnam")
"""

from __future__ import annotations

import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

SERPAPI_BASE_URL = "https://serpapi.com/search"
SERPAPI_KEY_ENV_VAR = "SERPAPI_KEY"


class SerpApiError(Exception):
    """Raised when SerpApi returns a non-2xx response or an error payload."""


def get_serpapi_key(explicit_key: Optional[str] = None) -> str:
    """Resolve the API key: explicit arg > env var. Raises if neither is set."""
    key = explicit_key or os.environ.get(SERPAPI_KEY_ENV_VAR, "")
    if not key:
        raise SerpApiError(
            f"No SerpApi key found. Pass api_key= explicitly or set "
            f"{SERPAPI_KEY_ENV_VAR} in the environment."
        )
    return key


async def serpapi_search(
    keyword: str,
    location: str = "Vietnam",
    gl: str = "vn",
    hl: str = "vi",
    engine: str = "google",
    num: int = 100,
    api_key: Optional[str] = None,
    timeout: float = 30.0,
) -> dict:
    """
    Call SerpApi's /search endpoint (real Google SERP data).

    Args:
        keyword: search query.
        location: human-readable location string (SerpApi geocodes it), e.g. "Vietnam", "Hanoi,Vietnam".
        gl: Google country code (vn, us, ...).
        hl: Google UI language code (vi, en, ...).
        engine: SerpApi engine — "google" for standard SERP.
        num: number of organic results to request (max ~100).
        api_key: overrides SERPAPI_KEY env var if provided.
        timeout: request timeout in seconds.

    Returns:
        Parsed JSON response as returned by SerpApi (organic_results,
        answer_box, knowledge_graph, related_questions, ai_overview, ...).

    Raises:
        SerpApiError: on HTTP error, timeout, or an SerpApi-reported error field.
    """
    key = get_serpapi_key(api_key)

    params = {
        "q": keyword,
        "location": location,
        "gl": gl,
        "hl": hl,
        "engine": engine,
        "num": num,
        "api_key": key,
    }

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(SERPAPI_BASE_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPStatusError as e:
        raise SerpApiError(f"SerpApi HTTP {e.response.status_code}: {e.response.text[:300]}") from e
    except httpx.HTTPError as e:
        raise SerpApiError(f"SerpApi request failed: {e}") from e

    if data.get("error"):
        raise SerpApiError(f"SerpApi error: {data['error']}")

    return data


async def serpapi_search_tool(
    keyword: str,
    location: str = "Vietnam",
    gl: str = "vn",
    hl: str = "vi",
) -> dict:
    """
    Thin, agent-tool-friendly wrapper: fixed simple signature, never raises
    (returns {"ok": False, "error": ...} instead) — safer as a tool-call
    target for an LLM agent that can't handle exceptions.
    """
    try:
        data = await serpapi_search(keyword=keyword, location=location, gl=gl, hl=hl)
        return {"ok": True, "data": data}
    except SerpApiError as e:
        logger.error("serpapi_search_tool failed for '%s': %s", keyword, e)
        return {"ok": False, "error": str(e)}


# ── JSON Schema for LLM function-calling / MCP tool registration ────────
SERPAPI_SEARCH_TOOL_SCHEMA = {
    "name": "serpapi_search",
    "description": "Search Google via SerpApi and return SERP data (organic results, AI Overview, knowledge graph, related questions).",
    "parameters": {
        "type": "object",
        "properties": {
            "keyword": {"type": "string", "description": "Search query / keyword"},
            "location": {"type": "string", "description": "Location string, e.g. 'Vietnam' or 'Hanoi,Vietnam'", "default": "Vietnam"},
            "gl": {"type": "string", "description": "Google country code", "default": "vn"},
            "hl": {"type": "string", "description": "Google UI language code", "default": "vi"},
        },
        "required": ["keyword"],
    },
}


if __name__ == "__main__":
    import asyncio
    import json

    async def _demo():
        result = await serpapi_search_tool("máy lọc nước")
        print(json.dumps(result, ensure_ascii=False, indent=2)[:2000])

    asyncio.run(_demo())
