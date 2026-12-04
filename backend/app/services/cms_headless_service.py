# -*- coding: utf-8 -*-
"""
GenSeo AI — Headless CMS reader (matbao.in and siblings)  ★ v1.0
================================================================
Read-only connector for sites that moved OFF WordPress onto a headless CMS
with a Next.js front end. matbao.in is the first of these: the public site is
Next.js, the admin UI lives on cms-admin.matbao.in, and the actual data API is
a separate host (cms-backend.matbao.in).

Why this exists: those sites serve no /wp-json at all, so the WordPress
connector 404s on every request no matter what credentials are supplied. This
is not an auth problem and cannot be fixed with an Application Password.

Contract (verified live against cms-backend.matbao.in on 2026-08-20):
  GET {base}/api/v1/articles?page=&limit=&search=&categoryId=
      → {"data": [Article], "meta": {page, limit, total, totalPages,
                                     hasNextPage, hasPrevPage}}
  GET {base}/api/v1/categories
      → {"data": [{_id, name, slug, description, parentCategory, ...}],
         "meta": {...}}
  GET {base}/health → {"status": "ok", ...}

Article fields: _id, title, slug, content, excerpt, coverImage, author{_id,
displayName}, status, publishedAt, categories[ObjectId], tags[str],
attachments, readingTimeMinutes, seo{metaTitle, metaDescription}, createdAt,
updatedAt.

Parameter notes (all established by probing, not by documentation):
  - `search` filters (contains match over the article text).
  - `categoryId` filters; `categories` / `category_id` are silently IGNORED
    and return the unfiltered set — do not "fix" this by renaming it back.
  - `status` is silently IGNORED, so status cannot be filtered server-side.

Reads need no credentials today. An optional API key is still sent when the
workspace has one configured, so tightening the CMS later does not require a
GenSeo change.
"""

from __future__ import annotations
from app.services.publication_permission import PublicationHeld, require_publication_check

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

TIMEOUT = 30.0


def _endpoint(base_url: str, path: str) -> str:
    base = (base_url or "").rstrip("/")
    # Accept both "https://host" and "https://host/api/v1" as the stored value.
    if base.endswith("/api/v1"):
        base = base[: -len("/api/v1")]
    return f"{base}/api/v1/{path.lstrip('/')}"


def _base_url_problem(base_url: str) -> Optional[str]:
    """Why this base URL cannot be called, or None if it is usable.

    A host pasted without a scheme reached httpx verbatim and came back as
    "Request URL is missing an 'http://' or 'https://' protocol" — accurate,
    but it names neither the field nor the value to fix.
    """
    if not base_url:
        return "Chưa cấu hình URL API của CMS."
    if not str(base_url).strip().startswith(("http://", "https://")):
        return (
            f"URL API CMS thiếu http:// hoặc https:// — đang lưu: '{base_url}'. "
            "Sửa ô 'CMS API base URL' trong cấu hình workspace."
        )
    return None


def _headers(api_key: Optional[str]) -> dict:
    headers = {"Accept": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    return headers


async def list_cms_articles(
    base_url: str,
    api_key: Optional[str] = None,
    *,
    page: int = 1,
    per_page: int = 20,
    search: Optional[str] = None,
    category_id: Optional[str] = None,
) -> dict:
    """
    Pull a page of articles.
    Returns {"success": True, "items": [...], "total": int, "total_pages": int}
    or {"success": False, "error": str}.
    """
    if _base_url_problem(base_url):
        return {"success": False, "error": _base_url_problem(base_url)}

    params: dict = {"page": page, "limit": per_page}
    if search:
        params["search"] = search
    if category_id:
        params["categoryId"] = str(category_id)

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            res = await client.get(
                _endpoint(base_url, "articles"),
                params=params,
                headers=_headers(api_key),
            )
    except Exception as e:
        logger.error("CMS articles request failed (%s): %s", base_url, e)
        return {"success": False, "error": f"Không gọi được API CMS: {e}"}

    if res.status_code in (401, 403):
        return {"success": False, "error": "API CMS từ chối truy cập (sai hoặc thiếu API key)."}
    if res.status_code >= 400:
        return {"success": False, "error": f"API CMS trả về HTTP {res.status_code}."}

    try:
        payload = res.json()
    except Exception:
        # A headless CMS host that has been repointed at the marketing site
        # answers 200 with HTML — report that instead of a parse traceback.
        return {"success": False, "error": "API CMS không trả về JSON (kiểm tra lại URL)."}

    items = payload.get("data") or []
    meta = payload.get("meta") or {}
    total = meta.get("total", len(items))
    total_pages = meta.get("totalPages") or max(1, (total + per_page - 1) // per_page)
    return {"success": True, "items": items, "total": total, "total_pages": total_pages}


async def list_cms_categories(base_url: str, api_key: Optional[str] = None) -> dict:
    """Return {"success": True, "items": [...]} of category documents."""
    if _base_url_problem(base_url):
        return {"success": False, "error": _base_url_problem(base_url)}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            res = await client.get(
                _endpoint(base_url, "categories"),
                headers=_headers(api_key),
            )
        if res.status_code >= 400:
            return {"success": False, "error": f"API CMS trả về HTTP {res.status_code}."}
        payload = res.json()
    except Exception as e:
        logger.error("CMS categories request failed (%s): %s", base_url, e)
        return {"success": False, "error": f"Không gọi được API CMS: {e}"}
    return {"success": True, "items": payload.get("data") or []}


async def count_cms_articles(base_url: str, api_key: Optional[str], category_id: str) -> int:
    """Article count for one category — the list API carries it in meta.total."""
    res = await list_cms_articles(
        base_url, api_key, page=1, per_page=1, category_id=category_id
    )
    return res.get("total", 0) if res.get("success") else 0


# ══════════════════════════════════════════════════════════════════════
#  WRITE SIDE — publish
# ══════════════════════════════════════════════════════════════════════
#
# Contract recovered from the admin UI bundle (cms-admin.matbao.in), because
# the CMS ships no API docs:
#   POST   /api/v1/auth/login              {email, password} → {accessToken}
#   POST   /api/v1/admin/articles          create   → article incl. _id
#   PATCH  /api/v1/admin/articles/{id}     update   (partial)
#   PATCH  /api/v1/admin/articles/{id}/publish      {} | {publishedAt}
#   DELETE /api/v1/admin/articles/{id}
# Auth on every /admin/ call: `Authorization: Bearer <accessToken>`.
#
# Create payload the admin UI itself sends:
#   {title, content, excerpt?, slug?, coverImage|null, categoryIds[], tags[],
#    seo:{metaTitle|null, metaDescription|null}, attachmentIds[]}
#
# NOTE the asymmetry with the read side: create takes `categoryIds`, while the
# read model returns `categories`. Sending `categories` on create silently
# drops the association.


async def cms_login(base_url: str, username: str, password: str) -> dict:
    """Exchange CMS account credentials for a bearer token."""
    if not base_url or not username or not password:
        return {"success": False, "error": "Thiếu URL API hoặc tài khoản CMS."}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            res = await client.post(
                _endpoint(base_url, "auth/login"),
                json={"email": username, "password": password},
                headers={"Accept": "application/json"},
            )
        if res.status_code in (400, 401, 403):
            return {"success": False, "error": "Sai tài khoản hoặc mật khẩu CMS."}
        if res.status_code >= 400:
            return {"success": False, "error": f"CMS trả về HTTP {res.status_code} khi đăng nhập."}
        token = (res.json() or {}).get("accessToken")
    except Exception as e:
        logger.error("CMS login failed (%s): %s", base_url, e)
        return {"success": False, "error": f"Không đăng nhập được CMS: {e}"}

    if not token:
        return {"success": False, "error": "CMS không trả về accessToken."}
    return {"success": True, "token": token}


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


async def publish_to_cms(
    base_url: str,
    username: str,
    password: str,
    *,
    title: str,
    content_html: str,
    meta_title: Optional[str] = None,
    meta_description: Optional[str] = None,
    tags: Optional[list] = None,
    category_ids: Optional[list] = None,
    cover_image: Optional[str] = None,
    slug: Optional[str] = None,
    existing_id: Optional[str] = None,
    site_url: str = "",
    publication_check=None,
) -> dict:
    """
    Create-or-update a row on the CMS and flip it live.

    Passing `existing_id` updates that row instead of creating a duplicate —
    the CMS has no upsert-by-slug, so a stored id is the only stable link.

    Returns {"success": bool, "post_id": str, "post_url": str, "error": str}.
    """
    require_publication_check(publication_check)
    if _base_url_problem(base_url):
        return {"success": False, "error": _base_url_problem(base_url)}
    if not username or not password:
        return {
            "success": False,
            "error": "Chưa cấu hình tài khoản CMS. Vào Workspaces → CMS headless → "
                     "nhập email + mật khẩu tài khoản đăng bài.",
        }
    if not (title or "").strip():
        return {"success": False, "error": "Bài viết chưa có tiêu đề."}
    if not (content_html or "").strip():
        return {"success": False, "error": "Bài viết chưa có nội dung."}

    auth = await cms_login(base_url, username, password)
    if not auth.get("success"):
        return {"success": False, "error": auth.get("error")}
    headers = _auth_headers(auth["token"])

    payload = {
        "title": title,
        "content": content_html,
        "seo": {
            "metaTitle": meta_title or title or None,
            "metaDescription": meta_description or None,
        },
        "tags": [t for t in (tags or []) if t],
        "categoryIds": [c for c in (category_ids or []) if c],
    }
    if meta_description:
        payload["excerpt"] = meta_description
    if cover_image:
        payload["coverImage"] = cover_image
    if slug:
        payload["slug"] = slug

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            if existing_id:
                require_publication_check(publication_check)
                res = await client.patch(
                    _endpoint(base_url, f"admin/articles/{existing_id}"),
                    json=payload, headers=headers,
                )
                if res.status_code == 404:
                    # Row deleted on the CMS side — fall back to creating a new one
                    # rather than failing the publish outright.
                    existing_id = None
                    require_publication_check(publication_check)
                    res = await client.post(
                        _endpoint(base_url, "admin/articles"),
                        json=payload, headers=headers,
                    )
            else:
                require_publication_check(publication_check)
                res = await client.post(
                    _endpoint(base_url, "admin/articles"),
                    json=payload, headers=headers,
                )

            if res.status_code in (401, 403):
                return {"success": False, "error": "Tài khoản CMS không có quyền đăng bài."}
            if res.status_code >= 400:
                return {"success": False, "error": _error_text(res)}

            saved = res.json() or {}
            post_id = saved.get("_id") or existing_id
            if not post_id:
                return {"success": False, "error": "CMS không trả về id bài viết."}

            # Creating leaves the row in DRAFT — a separate call flips it live.
            require_publication_check(publication_check)
            pub = await client.patch(
                _endpoint(base_url, f"admin/articles/{post_id}/publish"),
                json={}, headers=headers,
            )
            if pub.status_code >= 400:
                return {
                    "success": False,
                    "error": f"Đã lưu bài lên CMS nhưng không đăng được: {_error_text(pub)}",
                }
            published = pub.json() or {}
    except PublicationHeld:
        raise
    except Exception as e:
        logger.error("CMS publish failed (%s): %s", base_url, e)
        return {"success": False, "error": f"Lỗi khi đăng lên CMS: {e}"}

    final_slug = published.get("slug") or saved.get("slug") or slug or ""
    base_site = (site_url or "").rstrip("/")
    post_url = f"{base_site}/{final_slug}" if base_site and final_slug else ""
    return {"success": True, "post_id": str(post_id), "post_url": post_url, "error": None}


async def publish_article_to_cms(article, workspace, *, publication_check=None) -> dict:
    """Publish (or re-publish) a GenSeo Article to the workspace's headless CMS."""
    require_publication_check(publication_check)
    default_cat = getattr(workspace, "cms_default_category_id", None)
    return await publish_to_cms(
        (getattr(workspace, "nextjs_api_url", "") or "").strip(),
        (getattr(workspace, "cms_username", "") or "").strip(),
        (getattr(workspace, "cms_password", "") or "").strip(),
        title=article.title or "",
        content_html=article.content_html or "",
        meta_title=article.meta_title,
        meta_description=article.meta_description,
        tags=_split_tags(article),
        category_ids=[default_cat] if default_cat else [],
        cover_image=_first_image_url(article),
        existing_id=getattr(article, "cms_post_id", None),
        site_url=getattr(workspace, "site_url", "") or "",
        publication_check=publication_check,
    )


async def unpublish_article_from_cms(base_url: str, username: str, password: str,
                                     post_id: str) -> dict:
    """Delete a published row from the CMS (used when a publish is rolled back)."""
    auth = await cms_login(base_url, username, password)
    if not auth.get("success"):
        return {"success": False, "error": auth.get("error")}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            res = await client.delete(
                _endpoint(base_url, f"admin/articles/{post_id}"),
                headers=_auth_headers(auth["token"]),
            )
        if res.status_code == 404:
            return {"success": True, "error": None}   # already gone
        if res.status_code >= 400:
            return {"success": False, "error": _error_text(res)}
    except Exception as e:
        return {"success": False, "error": str(e)}
    return {"success": True, "error": None}


def _error_text(res) -> str:
    try:
        body = res.json()
        if isinstance(body, dict):
            return str(body.get("message") or body.get("error") or body)[:300]
        return str(body)[:300]
    except Exception:
        return f"HTTP {res.status_code}"


def _split_tags(article) -> list:
    raw = (getattr(article, "focus_keyword", "") or
           getattr(article, "primary_keyword", "") or "")
    return [t.strip() for t in raw.split(",") if t.strip()]


def _first_image_url(article) -> Optional[str]:
    """Featured image URL from the article's stored image specs, if any."""
    import json as _json

    try:
        images = _json.loads(getattr(article, "images_json", "") or "[]")
    except Exception:
        return None
    for img in images if isinstance(images, list) else []:
        if isinstance(img, dict):
            url = img.get("url") or img.get("src") or img.get("image_url")
            if url and str(url).startswith("http"):
                return str(url)
    return None


async def test_cms_connection(base_url: str, api_key: Optional[str] = None) -> dict:
    """
    Verify the configured base URL really answers the articles API.
    Returns {"success": bool, "total": int, "error": str|None}.
    """
    res = await list_cms_articles(base_url, api_key, page=1, per_page=1)
    if not res.get("success"):
        return {"success": False, "error": res.get("error")}
    return {"success": True, "total": res.get("total", 0), "error": None}


def to_post_shape(item: dict, category_names: dict) -> dict:
    """
    Map one CMS article onto the shape Article Manager's posts tab already
    renders for WordPress and News, so the tab needs no new row component.
    """
    seo = item.get("seo") or {}
    author = item.get("author") or {}
    cat_ids = [c for c in (item.get("categories") or []) if c]
    content = item.get("content") or ""
    # Plain-text word count — content is HTML, so strip tags crudely rather
    # than reporting a number inflated by markup.
    text = _strip_tags(content)

    return {
        "id": item.get("_id") or "",
        "title": item.get("title") or "",
        "slug": item.get("slug") or "",
        "link": item.get("link") or "",
        "date": item.get("publishedAt") or item.get("createdAt") or "",
        "modified": item.get("updatedAt") or item.get("createdAt") or "",
        "categories": [category_names.get(c, str(c)) for c in cat_ids],
        "category_ids": cat_ids,
        "tags": [t.strip('"') for t in (item.get("tags") or []) if t],
        "featured_image": item.get("coverImage") or None,
        "word_count": len(text.split()) if text else 0,
        "excerpt": (item.get("excerpt") or "")[:300],
        "seo_score": None,
        "focus_keyword": "",
        "meta_title": seo.get("metaTitle") or item.get("title") or "",
        "meta_description": seo.get("metaDescription") or "",
        "status": item.get("status") or "",
        "author": author.get("displayName") or "",
    }


def _strip_tags(html: str) -> str:
    import re

    without_blocks = re.sub(
        r"<(script|style)\b[^>]*>.*?</\1>", " ", html, flags=re.I | re.S
    )
    return re.sub(r"<[^>]+>", " ", without_blocks)
