"""
GenSeo AI — Shared Web Scraper + SERP Fetch Primitives
=======================================================
Extracted from `aio_intelligence_service.py` (Module 11E) so other services
(vd. `content_scoring.py`) có thể tái sử dụng cùng một pipeline scrape/SERP
đã được kiểm chứng thay vì tự viết bản mỏng hơn, kém chính xác hơn.

Chứa 2 nhóm primitive:
  1. `scrape_url()` — httpx + BeautifulSoup scraper (title/headings/tables/
     lists/main content/word_count), UA giả lập Chrome thật.
  2. `get_serp_data()` — chuỗi fallback SERP: DataForSEO → SerpAPI → Serper.dev,
     cộng thêm `get_aio_text_via_valueserp()` để backfill AI Overview text.

Không thay đổi hành vi so với bản gốc trong aio_intelligence_service.py —
đây là refactor thuần (move + generalize tham số `max_content_chars`).
"""

from __future__ import annotations

import asyncio
import logging
import re
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class SSRFBlockedError(Exception):
    """Raised when a fetch target resolves to a private/internal address."""


async def block_private_targets(request: httpx.Request) -> None:
    """httpx 'request' event hook — fires for the initial request AND every
    redirect hop httpx follows, so a target that starts public but redirects
    to an internal/metadata address is still caught. Shared by every real
    outbound fetch in this module (scrape_url) plus seo_audit_crawler.py —
    without this, any code path that lets a URL reach an httpx client here
    could be pointed at http://169.254.169.254/ or an internal admin panel
    and have the response persisted/returned back to a caller."""
    from app.utils.url_validator import host_is_blocked

    if request.url.scheme not in ("http", "https"):
        raise SSRFBlockedError(f"Blocked fetch scheme '{request.url.scheme}'")
    host = request.url.host
    blocked = await asyncio.get_event_loop().run_in_executor(
        None, host_is_blocked, host
    )
    if blocked:
        raise SSRFBlockedError(
            f"Blocked fetch target '{host}' (private/internal or unresolvable address)"
        )


# ═══════════════════════════════════════════════════════════════
# SERP Fallback Providers (DataForSEO → SerpAPI → Serper.dev)
# ═══════════════════════════════════════════════════════════════

_LOCATION_TO_GL_HL = {
    2704: ("vn", "vi"),   # Vietnam
    2840: ("us", "en"),   # US
    2826: ("gb", "en"),   # UK
    2702: ("us", "en"),   # Global
}


async def serp_via_serpapi(
    keyword: str,
    location_code: int = 2704,
    language_code: str = "vi",
    api_key: str = "",
) -> dict:
    """Fetch SERP data (AIO + organic) via SerpAPI. Free: 100 searches/month."""
    gl, hl = _LOCATION_TO_GL_HL.get(location_code, ("vn", language_code))
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(
                "https://serpapi.com/search.json",
                params={"engine": "google", "q": keyword, "api_key": api_key,
                        "hl": hl, "gl": gl, "num": 10},
            )
            r.raise_for_status()
            data = r.json()

        # AI Overview — step 1 may return only page_token+serpapi_link (async)
        aio_raw = data.get("ai_overview") or {}
        has_aio = bool(aio_raw)
        aio_payloads = [aio_raw]

        # Step 2: follow serpapi_link if present (SerpAPI async AIO fetch)
        serpapi_link = aio_raw.get("serpapi_link", "")
        if serpapi_link and not aio_raw.get("text_blocks"):
            try:
                async with httpx.AsyncClient(timeout=30) as client2:
                    r2 = await client2.get(serpapi_link, params={"api_key": api_key})
                    r2.raise_for_status()
                    data2 = r2.json()
                fetched_aio = data2.get("ai_overview")
                if isinstance(fetched_aio, dict):
                    aio_payloads.append(fetched_aio)
            except Exception as _e2:
                logger.warning("SerpAPI async AIO fetch failed: %s", _e2)

        def _extract_serpapi_aio_text(aio: dict) -> str:
            text = aio.get("answer") or aio.get("input_text") or ""
            if text:
                return text
            parts = []
            for blk in (aio.get("text_blocks") or []):
                snippet = blk.get("snippet") or blk.get("text") or ""
                if snippet:
                    parts.append(snippet)
                # list field is an ARRAY of {snippet, reference_indexes}
                list_items = blk.get("list") or []
                if isinstance(list_items, list):
                    for li in list_items:
                        li_snip = li.get("snippet") or li.get("text") or "" if isinstance(li, dict) else ""
                        if li_snip:
                            parts.append(li_snip)
                elif isinstance(list_items, dict):
                    for li in (list_items.get("items") or []):
                        li_snip = li.get("snippet") or li.get("text") or ""
                        if li_snip:
                            parts.append(li_snip)
            return " ".join(parts)

        # Merge evidence in response order; a partial follow-up must not erase
        # inline text or references from the initial response.
        text_parts = [_extract_serpapi_aio_text(payload) for payload in aio_payloads]
        aio_text = " ".join(dict.fromkeys(text for text in text_parts if text))

        from app.services.aio_integrity import safe_url

        references = []
        seen_urls = set()
        source_ordinal = 0
        if has_aio:
            for payload in aio_payloads:
                for field in ("sources", "references"):
                    ref_list = payload.get(field)
                    if not isinstance(ref_list, list):
                        continue
                    for src in ref_list:
                        source_ordinal += 1
                        if not isinstance(src, dict):
                            continue
                        link = safe_url(src.get("link") or src.get("url"))
                        if not link or link in seen_urls:
                            continue
                        seen_urls.add(link)
                        references.append({
                            "domain": urlparse(link).hostname.removeprefix("www."),
                            "url": link,
                            "_source_ordinal": source_ordinal,
                        })

        # Organic top-10
        organic_results = []
        for item in (data.get("organic_results") or [])[:10]:
            link = item.get("link", "")
            if not link:
                continue
            from urllib.parse import urlparse as _urlparse
            domain = _urlparse(link).netloc.replace("www.", "")
            organic_results.append({
                "domain": domain,
                "url": link,
                "title": item.get("title", ""),
                "description": item.get("snippet", ""),
                "position": item.get("position", len(organic_results) + 1),
            })

        serp_features = []
        if has_aio:
            serp_features.append("ai_overview")
        if organic_results:
            serp_features.append("organic")

        logger.info("SerpAPI SERP for '%s': has_aio=%s, organic=%d", keyword, has_aio, len(organic_results))
        return {
            "provider": "serpapi",
            "has_ai_overview": has_aio,
            "references": references,
            "organic_results": organic_results,
            "serp_features": serp_features,
            "aio_text": aio_text,
        }
    except Exception as e:
        logger.warning("SerpAPI error for '%s': %s", keyword, e)
        return {}


async def serp_via_serper(
    keyword: str,
    location_code: int = 2704,
    language_code: str = "vi",
    api_key: str = "",
) -> dict:
    """Fetch SERP organic results via Serper.dev. Free trial: 2500 searches."""
    gl, hl = _LOCATION_TO_GL_HL.get(location_code, ("vn", language_code))
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
                json={"q": keyword, "gl": gl, "hl": hl, "num": 10},
            )
            r.raise_for_status()
            data = r.json()

        organic_results = []
        for item in (data.get("organic") or [])[:10]:
            link = item.get("link", "")
            if not link:
                continue
            from urllib.parse import urlparse as _urlparse
            domain = _urlparse(link).netloc.replace("www.", "")
            organic_results.append({
                "domain": domain,
                "url": link,
                "title": item.get("title", ""),
                "description": item.get("snippet", ""),
                "position": item.get("position", len(organic_results) + 1),
            })

        logger.info("Serper SERP for '%s': organic=%d", keyword, len(organic_results))
        return {
            "has_ai_overview": False,  # Serper doesn't return AIO yet
            "references": [],
            "organic_results": organic_results,
            "serp_features": ["organic"] if organic_results else [],
        }
    except Exception as e:
        logger.warning("Serper error for '%s': %s", keyword, e)
        return {}


async def get_aio_text_via_valueserp(
    keyword: str,
    location_code: int = 2704,
    language_code: str = "vi",
    api_key: str = "",
) -> str:
    """Fetch AIO text via ValueSERP. Response uses ai_overview_contents array."""
    gl, hl = _LOCATION_TO_GL_HL.get(location_code, ("vn", language_code))
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(
                "https://api.valueserp.com/search",
                params={"api_key": api_key, "q": keyword, "gl": gl, "hl": hl,
                        "num": 5, "include_ai_overview": "true"},
            )
            r.raise_for_status()
            data = r.json()

        aio = data.get("ai_overview") or {}
        # ValueSERP response: ai_overview.ai_overview_contents is array of
        # {type:"paragraph", text:"..."} or {type:"list", list:[{text:"..."},...]}
        contents = aio.get("ai_overview_contents") or []
        parts = []
        for c in contents:
            if not isinstance(c, dict):
                continue
            t = c.get("text") or c.get("snippet") or ""
            if t:
                parts.append(t)
            list_items = c.get("list") or []
            if isinstance(list_items, list):
                for li in list_items:
                    if isinstance(li, dict):
                        s = li.get("text") or li.get("snippet") or ""
                        if s:
                            parts.append(s)
        text = " ".join(parts)
        if text:
            logger.info("ValueSERP AIO text for '%s': %d chars", keyword, len(text))
        return text
    except Exception as e:
        logger.warning("ValueSERP AIO text error for '%s': %s", keyword, e)
        return ""


async def get_serp_data(
    keyword: str,
    location_code: int = 2704,
    language_code: str = "vi",
    depth: int = 50,
) -> dict:
    """Try DataForSEO → SerpAPI → Serper in priority order."""
    from app.config import get_settings
    from app.services.dataforseo_service import dataforseo_service
    settings = get_settings()

    # 1. DataForSEO (most data, paid)
    if dataforseo_service._configured:
        try:
            serp_map = await dataforseo_service.check_serp_ai_overview(
                [keyword], location_code=location_code, language_code=language_code, depth=depth,
            )
            data = serp_map.get(keyword, {})
            if data.get("serp_features") or data.get("organic_results"):
                logger.info("SERP provider: DataForSEO for '%s'", keyword)
                return data
        except Exception as e:
            logger.warning("DataForSEO failed, trying fallback: %s", e)

    # 2. SerpAPI (AIO + organic, 100 free/month)
    serpapi_key = getattr(settings, "SERPAPI_KEY", None) or ""
    if serpapi_key:
        data = await serp_via_serpapi(keyword, location_code, language_code, serpapi_key)
        if data.get("serp_features") or data.get("organic_results"):
            logger.info("SERP provider: SerpAPI for '%s'", keyword)
            return data

    # 3. Serper.dev (organic only, 2500 free trial)
    serper_key = getattr(settings, "SERPER_API_KEY", None) or ""
    if serper_key:
        data = await serp_via_serper(keyword, location_code, language_code, serper_key)
        if data.get("organic_results"):
            logger.info("SERP provider: Serper for '%s'", keyword)
            return data

    logger.warning("No SERP provider available for '%s' — configure DATAFORSEO_LOGIN, SERPAPI_KEY, or SERPER_API_KEY", keyword)
    return {"_no_provider": True}


# ═══════════════════════════════════════════════════════════════
# Web Page Scraper (httpx + BeautifulSoup)
# ═══════════════════════════════════════════════════════════════

_SCRAPE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
}

_REMOVE_TAGS = ["script", "style", "nav", "footer", "header", "aside",
                "noscript", "iframe", "svg", "form", "button"]


async def scrape_url(url: str, max_content_chars: int | None = 5000) -> dict:
    """
    Scrape a URL and return structured content.
    Uses httpx + BeautifulSoup (handles 95%+ static HTML pages).

    max_content_chars: cap applied to the returned `content_text` field only
        (default 5000, matches legacy AIO-prompt callers which feed this text
        straight into an LLM prompt). Pass a higher value, or None, when the
        caller needs the full page text (vd. accurate word-count benchmarking).
        `word_count` is ALWAYS computed from the full extracted text,
        regardless of this cap.
    """
    result = {
        "url": url,
        "domain": urlparse(url).netloc,
        "page_title": "",
        "content_text": "",
        "headings": [],
        "has_tables": False,
        "has_lists": False,
        "word_count": 0,
        "scrape_status": "failed",
        "scrape_error": None,
    }

    try:
        async with httpx.AsyncClient(
            timeout=20.0,
            follow_redirects=True,
            headers=_SCRAPE_HEADERS,
            verify=False,
            event_hooks={"request": [block_private_targets]},
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            html = resp.text

        soup = BeautifulSoup(html, "html.parser")

        # Page title
        if soup.title:
            result["page_title"] = soup.title.get_text(strip=True)[:500]

        # Remove noise tags
        for tag in soup.find_all(_REMOVE_TAGS):
            tag.decompose()

        # Extract headings
        headings = []
        for h in soup.find_all(["h1", "h2", "h3", "h4"]):
            text = h.get_text(strip=True)
            if text:
                headings.append({"tag": h.name, "text": text[:200]})
        result["headings"] = headings[:30]  # cap at 30

        # Check tables and lists
        result["has_tables"] = bool(soup.find("table"))
        result["has_lists"] = bool(soup.find("ul") or soup.find("ol"))

        # Extract main content text
        main = (
            soup.find("article")
            or soup.find("main")
            or soup.find(id=re.compile(r"content|article|post", re.I))
            or soup.find(class_=re.compile(r"content|article|post|entry", re.I))
            or soup.find("body")
        )
        if main:
            text = main.get_text(separator="\n", strip=True)
            # Clean excessive whitespace
            text = re.sub(r"\n{3,}", "\n\n", text)
            result["content_text"] = text if max_content_chars is None else text[:max_content_chars]
            result["word_count"] = len(text.split())  # always from FULL text, not the capped slice

        result["scrape_status"] = "done"

    except httpx.HTTPStatusError as e:
        result["scrape_error"] = f"HTTP {e.response.status_code}"
        logger.warning("Scrape HTTP error %s: %s", url, e)
    except httpx.TimeoutException:
        result["scrape_error"] = "Timeout"
        logger.warning("Scrape timeout: %s", url)
    except Exception as e:
        result["scrape_error"] = str(e)[:200]
        logger.warning("Scrape error %s: %s", url, e)

    return result
