"""
Google Autocomplete (Suggest) keyword source.
Free — no API key required. Uses the "alphabet soup" technique.
"""
import asyncio
import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

SUGGEST_URL = "https://suggestqueries.google.com/complete/search"


async def get_autocomplete_keywords(
    seed_keyword: str,
    lang: str = "vi",
    country: str = "vn",
    include_alphabet: bool = True,
) -> list[dict]:
    """
    Fetch Google Suggest keywords using the "alphabet soup" technique.

    For a seed keyword, queries:
      - The seed itself
      - seed + " a", seed + " b", ..., seed + " z"
      - "a " + seed, "b " + seed, ..., "z " + seed

    Returns ~130-200 unique keyword suggestions.
    """
    keywords: dict[str, dict] = {}

    # Build query variations
    queries = [seed_keyword]
    if include_alphabet:
        alphabet = "abcdefghijklmnopqrstuvwxyz"
        queries += [f"{seed_keyword} {c}" for c in alphabet]
        queries += [f"{c} {seed_keyword}" for c in alphabet]

    async with httpx.AsyncClient(timeout=8) as client:
        for query in queries:
            try:
                r = await client.get(SUGGEST_URL, params={
                    "client": "firefox",
                    "q": query,
                    "hl": lang,
                    "gl": country,
                })
                if r.status_code == 200:
                    data = r.json()
                    suggestions = data[1] if isinstance(data, list) and len(data) > 1 else []
                    for kw in suggestions:
                        kw_lower = kw.strip().lower()
                        if kw_lower and kw_lower != seed_keyword.lower():
                            keywords[kw_lower] = {
                                "keyword": kw.strip(),
                                "source": "suggest",
                                "seed": seed_keyword,
                            }
                # Small rate limit to avoid being blocked
                await asyncio.sleep(0.08)
            except Exception as e:
                logger.debug("Autocomplete error for '%s': %s", query, e)
                continue

    result = list(keywords.values())
    logger.info(
        "Google Autocomplete: %d suggestions for '%s' (%d queries)",
        len(result), seed_keyword, len(queries),
    )
    return result
