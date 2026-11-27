"""
GenSeo AI — SERP Service  ★  ValueSERP Integration
=====================================================
Unified SERP checking: rank position + features + AI Overview detection.
"""

from __future__ import annotations
import os
from typing import Optional
import httpx
import logging

from app.utils.domain_match import domain_matches

logger = logging.getLogger(__name__)

def get_valueserp_key() -> str:
    from app.config import get_settings
    settings = get_settings()
    return settings.VALUESERP_API_KEY or settings.SERPAPI_KEY or ""


def parse_serp_features(
    serp_data: dict,
    domain:    str,
) -> dict:
    """
    Parse toàn bộ SERP features từ ValueSERP response.
    Trả về: {features: list[str], domain_featured: bool}
    """
    features        = []
    domain_featured = False   # domain mình có trong feature không

    # ── Featured Snippet ──────────────────
    fs = serp_data.get("featured_snippet")
    if fs:
        features.append("featured_snippet")
        if domain_matches(domain, fs.get("link") or fs.get("domain") or ""):
            domain_featured = True
            features.append("owns_featured")

    # ── AI Overview ───────────────────────
    aio = serp_data.get("ai_overview") \
       or serp_data.get("answer_box")
    if aio:
        features.append("ai_overview")
        # Check domain trong sources AIO
        sources = aio.get("sources", [])
        if any(
            domain_matches(domain, s.get("link") or s.get("domain") or "")
            for s in sources
        ):
            domain_featured = True
            features.append("cited_in_aio")

    # ── People Also Ask ───────────────────
    if serp_data.get("related_questions") \
    or serp_data.get("people_also_ask"):
        features.append("paa")

    # ── Knowledge Graph ───────────────────
    kg = serp_data.get("knowledge_graph")
    if kg:
        features.append("knowledge_graph")
        if domain in (kg.get("website") or ""):
            domain_featured = True

    # ── Local Pack ────────────────────────
    if serp_data.get("local_results") \
    or serp_data.get("local_map"):
        features.append("local_pack")

    # ── Top Stories / News ────────────────
    if serp_data.get("top_stories") \
    or serp_data.get("news_results"):
        features.append("top_stories")

    # ── Shopping ──────────────────────────
    if serp_data.get("shopping_results"):
        features.append("shopping")

    # ── Videos ────────────────────────────
    if serp_data.get("video_results") \
    or serp_data.get("videos"):
        features.append("video")  # normalized name (matches DataForSEO path)

    # ── Image Pack ────────────────────────
    if serp_data.get("image_results"):
        features.append("image_pack")

    # ── Sitelinks ─────────────────────────
    organic = serp_data.get("organic_results", [])
    if organic and organic[0].get("sitelinks"):
        features.append("sitelinks")

    return {
        "features":        features,
        "domain_featured": domain_featured,
    }


async def check_single_keyword(
    keyword:  str,
    domain:   str,
    location: str = "Vietnam",
    gl:       str = "vn",
    hl:       str = "vi",
) -> dict:
    """
    Check rank + SERP features cho 1 keyword.
    """
    from app.infrastructure.circuit_breaker import CircuitBreaker, CircuitOpenError

    cb = CircuitBreaker.for_api("valueserp")
    if not cb.can_execute():
        raise CircuitOpenError("valueserp circuit is OPEN — no fallback configured")

    try:
        async with httpx.AsyncClient(
            timeout=20
        ) as client:
            res = await client.get(
                "https://api.valueserp.com/search",
                params={
                    "api_key":  get_valueserp_key(),
                    "q":        keyword,
                    "location": location,
                    "gl":       gl,
                    "hl":       hl,
                    "num":      100,
                    "device":   "desktop",
                },
            )
            data = res.json()

            if "request_info" in data and not data["request_info"].get("success", True):
                msg = data["request_info"].get("message", "ValueSERP API Error")
                logger.error(f"ValueSERP API Error: {msg}")
                raise Exception(f"ValueSERP: {msg}")
    except Exception:
        cb.record_failure()
        raise
    cb.record_success()

    # ── Tìm position của domain ────────
    position = None
    rank_url  = None
    organic   = data.get(
        "organic_results", []
    )

    matched_urls = []
    top_100 = []
    for i, result in enumerate(organic):
        link = result.get("link", "")
        extracted_domain = result.get("domain", "")
        if extracted_domain:
            top_100.append({"position": i + 1, "domain": extracted_domain, "url": link})

        if domain.lower() in link.lower():
            if position is None:
                position = i + 1
                rank_url  = link
            if link not in matched_urls:
                matched_urls.append(link)

    is_cannibalization = len(matched_urls) > 1

    # ── Parse SERP features ────────────
    serp_info = parse_serp_features(
        data, domain
    )

    return {
        "keyword":        keyword,
        "position":       position,   # None = >100
        "url":            rank_url,
        "is_cannibalization": is_cannibalization,
        "cannibalized_urls": matched_urls if is_cannibalization else None,
        "features":       serp_info["features"],
        "domain_featured":serp_info["domain_featured"],
        "top_100":        top_100,
        "checked_at":     None,   # set bởi caller
        "error":          None,
    }


async def check_keywords_batch(
    keywords:  list[str],
    domain:    str,
    max_concurrent: int = 5,
) -> list[dict]:
    """Check nhiều keyword song song."""
    import asyncio
    from datetime import datetime, timezone

    sem = asyncio.Semaphore(max_concurrent)

    async def _bounded(kw: str) -> dict:
        async with sem:
            try:
                result = await check_single_keyword(
                    kw, domain
                )
                result["checked_at"] = datetime.now(
                    timezone.utc
                ).isoformat()
                return result
            except Exception as e:
                # A single keyword's transient failure (rate limit, timeout,
                # malformed response) must not lose rank results for every
                # other keyword in the same batch.
                logger.error("Rank check failed for '%s': %s", kw, e)
                return {
                    "keyword": kw, "position": None, "url": None,
                    "is_cannibalization": False, "cannibalized_urls": None,
                    "features": [], "domain_featured": False, "top_100": [],
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                    "error": str(e),
                }

    tasks = [_bounded(kw) for kw in keywords]
    return await asyncio.gather(*tasks)


async def fetch_search_volumes(
    keywords: list[str],
    gl:       str = "vn",
    hl:       str = "vi",
) -> dict[str, dict]:
    """
    Lấy search volume + competition từ ValueSERP.
    Trả về: {keyword: {volume, competition, cpc}}
    """
    api_key_val = get_valueserp_key()
    if not api_key_val or not keywords:
        return {}

    # ValueSERP batch: tối đa 100 keywords/request
    results: dict[str, dict] = {}

    # Chunk 100 keywords mỗi batch
    chunks = [
        keywords[i:i+100]
        for i in range(0, len(keywords), 100)
    ]

    for chunk in chunks:
        try:
            async with httpx.AsyncClient(
                timeout=30
            ) as client:
                res = await client.get(
                    "https://api.valueserp.com"
                    "/keywords_volume",
                    params={
                        "api_key":  api_key_val,
                        "keywords": ",".join(chunk),
                        "gl":       gl,
                        "hl":       hl,
                    },
                )
                data = res.json()

            for item in data.get(
                "keywords_volume", []
            ):
                kw = item.get("keyword", "")
                results[kw] = {
                    "volume":      item.get(
                        "search_volume", 0
                    ) or 0,
                    "competition": item.get(
                        "competition_level", ""
                    ),
                    "cpc":         item.get(
                        "cpc", 0
                    ) or 0,
                    "trend":       item.get(
                        "trend", []
                    ),  # 12 tháng gần nhất
                }

        except Exception:
            # Nếu fail, trả về empty cho chunk đó
            for kw in chunk:
                results.setdefault(kw, {
                    "volume":      None,
                    "competition": None,
                    "cpc":         None,
                    "trend":       [],
                })

    return results
