"""
GenSeo AI — Fallback Chains  ★  v7.0
======================================
Each primary API has 1-2 fallback options.
System auto-routes when circuit breaker OPEN.
"""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)


# ── Fallback Matrix ─────────────────────────────────────────────────
# Primary API       │ Fallback L1          │ Fallback L2
# ────────────────────────────────────────────────────────────────────
# DataForSEO SERP   │ SerpApi              │ Cached data (24h)
# DataForSEO Crawl  │ Direct crawl         │ Skip + Alert
# DataForSEO BL     │ Skip + Alert         │ —
# Gemini Image    │ Unsplash API         │ Placeholder image
# Google Indexing   │ Queue retry 1h       │ Queue retry 24h
# GSC API           │ Cached data <48h     │ Skip + Alert
# Gemini API        │ Cached/Skip + Alert  │ —
# WordPress API     │ Queue retry 15m      │ Queue retry 1h
# GA4 API           │ Cached data <48h     │ Skip + Alert
# Telegram Bot      │ Log only             │ —
# ────────────────────────────────────────────────────────────────────


async def serpapi_fallback(keyword: str, location: str = "Vietnam", **kwargs) -> dict:
    """Fallback for DataForSEO SERP → Use SerpApi."""
    import httpx
    from app.config import get_settings
    s = get_settings()
    if not s.SERPAPI_KEY:
        return _cache_fallback("serp", keyword)

    logger.warning("⚡ SERP fallback: DataForSEO → SerpApi for '%s'", keyword)
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get("https://serpapi.com/search", params={
                "q": keyword, "location": location,
                "api_key": s.SERPAPI_KEY, "engine": "google",
            })
            resp.raise_for_status()
            return {"source": "serpapi_fallback", "data": resp.json()}
    except Exception as e:
        logger.error("⚡ SerpApi fallback also failed: %s", e)
        return _cache_fallback("serp", keyword)


async def unsplash_fallback(prompt: str, size: str = "1200x630", **kwargs) -> str:
    """Fallback for Gemini Image → Unsplash free API."""
    import httpx
    logger.warning("⚡ Image fallback: Gemini Image → Unsplash for '%s'", prompt[:50])
    try:
        keywords = " ".join(prompt.split()[:5])
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://api.unsplash.com/photos/random",
                params={"query": keywords, "w": 1200, "h": 630},
                headers={"Authorization": "Client-ID placeholder"},
            )
            if resp.status_code == 200:
                return resp.json().get("urls", {}).get("regular", "")
    except Exception as e:
        logger.error("⚡ Unsplash fallback failed: %s", e)
    return await placeholder_image_fallback(prompt)


async def placeholder_image_fallback(prompt: str, **kwargs) -> str:
    """Fallback L2: Generate placeholder image URL."""
    logger.warning("⚡ Using placeholder image for '%s'", prompt[:50])
    title = prompt[:60].replace(" ", "+")
    return f"https://placehold.co/1200x630/1a1d21/ffffff?text={title}"


async def queue_retry_fallback(site_id: str = None, post_data: dict = None, **kwargs) -> dict:
    """Fallback for WordPress publish → Queue for later retry."""
    from app.infrastructure.dead_letter_queue import DeadLetterQueue
    from app.infrastructure import get_redis

    logger.warning("⚡ WP publish fallback: queueing for retry in 15 min")
    dlq = DeadLetterQueue(get_redis())
    await dlq.add({
        "type": "wordpress_publish",
        "site_id": site_id,
        "post_data": post_data or {},
        "retry_delay_minutes": 15,
    })
    return {"status": "queued_for_retry", "retry_in": "15 minutes"}


async def cached_data_fallback(data_type: str = "gsc", workspace_id: int = None, **kwargs) -> dict:
    """Fallback: Return cached data if available."""
    logger.warning("⚡ Using cached data fallback for %s (workspace %s)", data_type, workspace_id)
    return {"source": "cache_fallback", "data_type": data_type, "note": "Dữ liệu cache — có thể không mới nhất"}


async def skip_with_alert(**kwargs) -> dict:
    """Fallback L2: Skip operation and alert user."""
    logger.error("⚡ Operation skipped — All fallbacks exhausted")
    return {"status": "skipped", "reason": "All API fallbacks exhausted", "action_required": True}


def _cache_fallback(data_type: str, key: str) -> dict:
    """Try to get data from Redis cache."""
    try:
        from app.infrastructure import get_redis
        r = get_redis()
        from app.core.credentials import cache_scope
        cached = r.get(f"cache:{data_type}:{cache_scope()}:{key}")
        if cached:
            import json
            return {"source": "cache", "data": json.loads(cached)}
    except Exception:
        pass
    return {"source": "none", "data": None, "note": "Không có cached data"}


# ── Fallback registry ───────────────────────────────────────────────

FALLBACK_REGISTRY = {
    "dataforseo": serpapi_fallback,
    "gemini_image": unsplash_fallback,
    "wordpress_api": queue_retry_fallback,
    "gsc_api": cached_data_fallback,
    "ga4_api": cached_data_fallback,
    "gemini": skip_with_alert,
    "google_indexing": queue_retry_fallback,
    "serpapi": cached_data_fallback,
    "brightdata_proxy": skip_with_alert,
    "originality_ai": skip_with_alert,
    "telegram_bot": skip_with_alert,
}


def get_fallback(api_name: str):
    """Get registered fallback function for an API."""
    return FALLBACK_REGISTRY.get(api_name)
