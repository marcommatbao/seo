"""
Serper.dev keyword source.
Provides People Also Ask and Related Searches from Google SERP.
Requires SERPER_API_KEY in environment. Free tier: 2,500 queries/month.
"""
import os
import logging

import httpx

logger = logging.getLogger(__name__)

SERPER_URL = "https://google.serper.dev/search"


async def get_paa_keywords(
    seed_keyword: str,
    country: str = "vn",
    lang: str = "vi",
    num_results: int = 10,
) -> dict:
    """
    Fetch People Also Ask + Related Searches + Top 10 organic results
    from Google SERP via Serper.dev.

    Returns:
        {
            "organic": [...],           # top 10 ranking URLs
            "people_also_ask": [...],   # PAA questions
            "related_searches": [...],  # related queries
            "keyword": str,
            "total_paa": int,
            "total_related": int,
        }
    """
    from app.config import get_settings
    serper_api_key = get_settings().SERPER_API_KEY

    if not serper_api_key:
        raise ValueError("SERPER_API_KEY must be set to fetch keywords")

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(
                SERPER_URL,
                headers={
                    "X-API-KEY": serper_api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "q": seed_keyword,
                    "gl": country,
                    "hl": lang,
                    "num": num_results,
                },
            )
            r.raise_for_status()
            data = r.json()

        organic = [
            {
                "position": item.get("position", i + 1),
                "title": item.get("title", ""),
                "url": item.get("link", ""),
                "snippet": item.get("snippet", ""),
            }
            for i, item in enumerate(data.get("organic", []))
        ]

        paa = [q["question"] for q in data.get("peopleAlsoAsk", []) if "question" in q]

        related = [s["query"] for s in data.get("relatedSearches", []) if "query" in s]

        logger.info(
            "Serper: %d organic, %d PAA, %d related for '%s'",
            len(organic), len(paa), len(related), seed_keyword,
        )

        return {
            "keyword": seed_keyword,
            "organic": organic,
            "people_also_ask": paa,
            "related_searches": related,
            "total_paa": len(paa),
            "total_related": len(related),
        }

    except Exception as e:
        logger.error("Serper API error for '%s': %s", seed_keyword, e)
        raise


 
