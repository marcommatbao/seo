"""
GenSeo AI — Internal Links source adapter for the headless CMS  ★  v1.0
=========================================================================
matbao.in stopped being served by WordPress. The 660 articles the public site
renders live in a headless CMS (cms-backend.matbao.in); the WordPress box
behind image-wp.matbao.in has been frozen since 2026-06-30 and now only serves
media. Internal Link Automation kept reading and writing WordPress, so any
link it inserted would never appear on the site at all.

This module gives Internal Links the CMS as a source, shaped exactly like the
WordPress one so the discovery algorithm does not care which it got.

Two constraints from the live API, measured 2026-09-19:

  * ``search=`` only matches the TITLE, not the body — useless for finding
    where a keyword occurs, so the whole corpus has to be pulled.
  * No field selection: every documented variant (fields/select/projection/…)
    is ignored and the full document comes back regardless. One article is
    ~394 KB because cover images and inline images are base64 data URIs, so
    the full corpus is ~260 MB on the wire.

Hence: page through it, strip each article down to plain text plus its hrefs
as it arrives, and keep only that (~4 MB). The full HTML of a single article
is re-fetched on demand when a link is actually inserted.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

import httpx

from app.services.cms_headless_service import (
    TIMEOUT,
    _endpoint,
    _headers,
    cms_login,
    list_cms_articles,
)
from app.services.public_url import build_public_url

logger = logging.getLogger(__name__)

# Page size trades request count against peak memory: 25 articles is roughly
# 10 MB in flight, and the corpus is ~27 pages.
CMS_PAGE_SIZE = 25
# Stop runaway paging if the CMS ever reports a wrong totalPages.
CMS_MAX_PAGES = 200
# The CMS answers 429 when pages are pulled back-to-back. Pace them, and back
# off when it complains — a half-fetched corpus silently makes every caller
# wrong (links "unfixable" that are fine, opportunities never found).
CMS_PAGE_DELAY = 0.25
CMS_MAX_RETRIES = 4


class CmsCorpusError(RuntimeError):
    """The article corpus could not be read in full."""

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_HREF_RE = re.compile(r'href=["\']([^"\']+)["\']', re.IGNORECASE)


def html_to_text(html: str) -> str:
    """Plain text for keyword matching, with script/style bodies removed."""
    if not html:
        return ""
    cleaned = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.I | re.S)
    return _WS_RE.sub(" ", _TAG_RE.sub(" ", cleaned)).strip()


def extract_hrefs(html: str) -> list[str]:
    """Every link target in the document — what the duplicate guard needs.

    Kept separately from the text so the duplicate check keeps working
    without holding several hundred MB of article HTML in memory.
    """
    if not html:
        return []
    return [h for h in _HREF_RE.findall(html) if not h.startswith("data:")]


def to_post(item: dict, public_url_pattern: Optional[str], site_url: str) -> dict:
    """Shape one CMS article like a WordPress post for the discovery engine."""
    slug = (item.get("slug") or "").strip()
    content = item.get("content") or ""
    public = build_public_url(public_url_pattern, slug)
    if not public:
        base = (site_url or "").rstrip("/")
        public = f"{base}/{slug}" if base and slug else ""
    return {
        "id": None,                       # WordPress post id — CMS has none
        "cms_id": item.get("_id") or "",
        "slug": slug,
        "title": (item.get("title") or "").strip(),
        "url": public,
        "wp_link": "",
        "content_text": html_to_text(content),
        "hrefs": extract_hrefs(content),
        "categories": [str(c) for c in (item.get("categories") or [])],
    }


async def fetch_cms_posts(
    base_url: str,
    api_key: Optional[str],
    public_url_pattern: Optional[str],
    site_url: str,
) -> list[dict]:
    """Pull every published CMS article, stripped to what discovery needs."""
    import asyncio

    posts: list[dict] = []
    page = 1
    total_pages = 1
    reported_total = 0

    while page <= total_pages and page <= CMS_MAX_PAGES:
        res = None
        for attempt in range(CMS_MAX_RETRIES):
            res = await list_cms_articles(
                base_url, api_key, page=page, per_page=CMS_PAGE_SIZE
            )
            if res.get("success"):
                break
            wait = CMS_PAGE_DELAY * (2 ** attempt)
            logger.warning(
                "CMS trang %d lỗi (%s) — thử lại sau %.1fs", page, res.get("error"), wait
            )
            await asyncio.sleep(wait)

        if not res or not res.get("success"):
            # Returning what we have would quietly corrupt every caller.
            raise CmsCorpusError(
                f"Không đọc hết được danh sách bài từ CMS (dừng ở trang {page}): "
                f"{(res or {}).get('error')}"
            )

        items = res.get("items") or []
        if not items:
            break
        total_pages = res.get("total_pages") or 1
        reported_total = res.get("total") or reported_total

        for item in items:
            # PUBLISHED is what the CMS returns for a live article; anything
            # else is not on the site and must not be offered as a source.
            if (item.get("status") or "").upper() not in ("", "PUBLISHED"):
                continue
            post = to_post(item, public_url_pattern, site_url)
            if post["slug"] and post["url"]:
                posts.append(post)

        # Free the raw page (each is ~10 MB) before pulling the next one.
        del items
        page += 1
        if page <= total_pages:
            await asyncio.sleep(CMS_PAGE_DELAY)

    # Completeness check: drafts are filtered out above, so allow for those,
    # but a large shortfall means pages went missing.
    if reported_total and len(posts) < reported_total * 0.9:
        raise CmsCorpusError(
            f"CMS báo có {reported_total} bài nhưng chỉ đọc được {len(posts)} — "
            "dữ liệu không đầy đủ, dừng để tránh kết luận sai."
        )

    logger.info("CMS source: %d/%s published articles from %s",
                len(posts), reported_total or "?", base_url)
    return posts


# slug → public URL. Reading the whole corpus costs ~260 MB and trips the
# CMS rate limiter when done twice in a row, so the cheap part of it is kept
# for a while: a preview followed by an apply then costs one fetch, not two.
SLUG_MAP_TTL = 1800


def _slug_map_key(workspace_id: int) -> str:
    return f"cms_slugmap:{workspace_id}"


def cache_slug_map(workspace_id: int, slug_map: dict) -> None:
    import json
    from app.infrastructure import get_redis
    try:
        get_redis().set(_slug_map_key(workspace_id), json.dumps(slug_map), ex=SLUG_MAP_TTL)
    except Exception as exc:
        logger.debug("Slug map cache write failed: %s", exc)


async def get_slug_map(
    workspace_id: int,
    base_url: str,
    api_key: Optional[str],
    public_url_pattern: Optional[str],
    site_url: str,
) -> dict:
    """slug → public URL, from cache when it is warm."""
    import json
    from app.infrastructure import get_redis
    try:
        raw = get_redis().get(_slug_map_key(workspace_id))
        if raw:
            cached = json.loads(raw)
            if cached:
                logger.info("CMS slug map: %d bài lấy từ cache", len(cached))
                return cached
    except Exception as exc:
        logger.debug("Slug map cache read failed: %s", exc)

    posts = await fetch_cms_posts(base_url, api_key, public_url_pattern, site_url)
    slug_map = {p["slug"]: p["url"] for p in posts}
    cache_slug_map(workspace_id, slug_map)
    return slug_map


async def fetch_cms_article(base_url: str, slug: str, api_key: Optional[str] = None) -> dict:
    """Fetch one article in full — the detail route is keyed by SLUG, not id."""
    if not base_url or not slug:
        return {"success": False, "error": "Thiếu URL API CMS hoặc slug bài viết."}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            res = await client.get(
                _endpoint(base_url, f"articles/{slug}"), headers=_headers(api_key)
            )
    except Exception as e:
        logger.error("CMS article fetch failed (%s): %s", slug, e)
        return {"success": False, "error": f"Không gọi được API CMS: {e}"}

    if res.status_code == 404:
        return {"success": False, "error": f"CMS không có bài viết slug '{slug}'."}
    if res.status_code >= 400:
        return {"success": False, "error": f"API CMS trả về HTTP {res.status_code}."}

    try:
        payload = res.json()
    except Exception:
        return {"success": False, "error": "API CMS không trả về JSON (kiểm tra lại URL)."}

    # The detail route answers either the bare document or {"data": {...}}.
    item = payload.get("data") if isinstance(payload, dict) and "data" in payload else payload
    if not isinstance(item, dict) or not item.get("_id"):
        return {"success": False, "error": "CMS trả về dữ liệu bài viết không hợp lệ."}
    return {"success": True, "article": item}


async def update_cms_article_content(
    base_url: str,
    username: str,
    password: str,
    article_id: str,
    content_html: str,
    token: Optional[str] = None,
    *, db=None, workspace_id=None, source_slug=None, expected_content=None,
) -> dict:
    """PATCH one article's body. Only `content` is sent — nothing else is touched.

    A partial update is deliberate: sending the whole document back would let
    any field this code does not understand (attachments, seo, categories) be
    overwritten by a stale copy.
    """
    # Only trusted server DB scope is accepted, never an HTTP callback.
    from app.services.publication_permission import PublicationHeld, publication_check
    from app.models.workspace import Workspace
    if db is None or workspace_id is None:
        raise PublicationHeld()
    ws = db.get(Workspace, workspace_id)
    if ws is None or (ws.nextjs_api_url or "").rstrip("/") != base_url.rstrip("/"):
        raise PublicationHeld()
    check = publication_check(db, workspace_id)
    check()
    if not source_slug or expected_content is None:
        from fastapi import HTTPException
        raise HTTPException(409, "cms_source_changed")
    if not article_id or not content_html:
        return {"success": False, "error": "Thiếu id bài viết hoặc nội dung mới."}

    # A caller updating many articles logs in once and passes the token —
    # otherwise a 300-article repair run means 300 logins.
    if not token:
        auth = await cms_login(base_url, username, password)
        if not auth.get("success"):
            return {"success": False, "error": auth.get("error")}
        token = auth["token"]

    current = await fetch_cms_article(base_url, source_slug, ws.nextjs_api_key)
    article = current.get("article") or {}
    if not current.get("success") or article.get("_id") != article_id or article.get("content") != expected_content:
        from fastapi import HTTPException
        raise HTTPException(409, "cms_source_changed")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            check()
            res = await client.patch(
                _endpoint(base_url, f"admin/articles/{article_id}"),
                json={"content": content_html},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                },
            )
    except PublicationHeld:
        raise
    except Exception as e:
        logger.error("CMS article update unverified id=%s type=%s", article_id, type(e).__name__)
        return {"success": False, "error": "cms_write_unverified"}

    if res.status_code in (401, 403):
        return {
            "success": False,
            "error": "Tài khoản CMS không có quyền sửa bài viết này.",
        }
    if res.status_code >= 400:
        return {"success": False, "error": f"CMS trả về HTTP {res.status_code} khi cập nhật."}
    try:
        payload = res.json()
    except ValueError:
        return {"success": False, "error": "cms_write_unverified"}
    if not isinstance(payload, dict) or payload.get("success") is False:
        return {"success": False, "error": "cms_write_unverified"}
    saved = await fetch_cms_article(base_url, source_slug, ws.nextjs_api_key)
    saved_article = saved.get("article") or {}
    if not saved.get("success") or saved_article.get("_id") != article_id or saved_article.get("content") != content_html:
        return {"success": False, "error": "cms_write_unverified"}
    return {"success": True}
