# -*- coding: utf-8 -*-
"""
GenSeo AI — matbao.net News (Tin tức) Publisher Service  ★ v1.0
================================================================
Publishes GenSeo articles to the matbao.net News CMS via its NewsController.

Contract (provided by the matbao.net dev team):
  POST {api_url}/list      — list (paged)         [not used for publishing]
  GET  {api_url}/{id}      — detail
  POST {api_url}           — create
  POST {api_url}/upsert    — create OR update (id>0 = update, 0 = create)
  Auth: header  X-Api-Key: <key>

Response wrapper (HTTP 200, even for business failures):
  { "status": bool, "message": str, "data": object|array, "totalRecord": int }
  - 403 → bad/missing API key
  - 500 → system error (same wrapper)

We publish via /upsert so the SAME GenSeo article maps to ONE News row:
  - first publish  → id=0  → create, store returned id on the article
  - re-publish     → id=<stored> → update (News keeps untouched columns)

API key is issued by the matbao.net dev team AT GO-LIVE. Until then the
workspace's news_api_key is empty and publish returns a clear, honest error.
"""

from __future__ import annotations
from app.services.publication_permission import PublicationHeld, require_publication_check

import base64
import logging
import mimetypes
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

TIMEOUT = 45.0  # uploads (base64 image) can be slower than a plain post

DEFAULT_NEWS_API_URL = "https://api-ai.matbao.com/api/News"


# ── response helpers ──────────────────────────────────────────────────

def _get(d: dict, *keys, default=None):
    """Case-insensitive-ish getter (the API mixes `status`/`Status`)."""
    for k in keys:
        if k in d:
            return d[k]
    return default


def _parse_wrapper(resp: httpx.Response) -> dict:
    """Normalise the News {status,message,data} wrapper into our result dict."""
    if resp.status_code == 403:
        return {"success": False, "error": "API key News không hợp lệ (403)."}
    if resp.status_code == 405:
        return {"success": False, "error": f"HTTP 405 Method Not Allowed — endpoint: {str(resp.url)[:200]}"}
    try:
        body = resp.json()
    except Exception:
        return {"success": False, "error": f"HTTP {resp.status_code}: {resp.text[:300]}"}

    ok = bool(_get(body, "status", "Status", default=False))
    msg = _get(body, "message", "Message", default="")
    data = _get(body, "data", "Data", default=None)
    if not ok:
        return {"success": False, "error": msg or f"HTTP {resp.status_code}", "raw": body}
    return {"success": True, "message": msg, "data": data if isinstance(data, dict) else {}}


# ── image → base64 ────────────────────────────────────────────────────

async def _resolve_image_base64(images: list[dict]) -> Optional[str]:
    """
    Pick the featured image from an article's images_json and return it as a
    base64 data-URI string the News API accepts. Prefers an already-encoded
    `image_base64`; otherwise downloads the image URL and encodes it.
    Returns None if there is no usable image (publish proceeds without one).
    """
    if not images:
        return None

    def _is_featured(im: dict) -> bool:
        return im.get("type") == "featured" or im.get("is_featured") is True

    # featured first, then any image with usable bytes
    ordered = sorted(images, key=lambda im: 0 if _is_featured(im) else 1)

    for im in ordered:
        b64 = im.get("image_base64")
        if b64:
            if b64.startswith("data:"):
                return b64
            return f"data:image/png;base64,{b64}"
        url = im.get("url") or im.get("source_url") or im.get("wp_media_url")
        if url and url.startswith("http"):
            try:
                async with httpx.AsyncClient(timeout=30, verify=False, follow_redirects=True) as hc:
                    r = await hc.get(url)
                if r.status_code == 200 and r.content:
                    mime = r.headers.get("content-type") or mimetypes.guess_type(url)[0] or "image/png"
                    mime = mime.split(";")[0].strip()
                    enc = base64.b64encode(r.content).decode("ascii")
                    return f"data:{mime};base64,{enc}"
            except Exception as exc:
                logger.warning("News publish: cannot fetch image %s: %s", url, exc)
    return None


# ── low-level upsert call ─────────────────────────────────────────────

async def upsert_news(api_url: str, api_key: str, payload: dict, *, publication_check=None) -> dict:
    """
    POST {api_url} — single endpoint for both create and update:
      id == 0  → server creates a new article
      id >  0  → server updates the existing article

    Confirmed via live OPTIONS/method probing: only POST on the base URL
    is accepted; /upsert and /{id} only allow GET (read-only).
    """
    require_publication_check(publication_check)
    headers = {"X-Api-Key": api_key, "Content-Type": "application/json"}
    endpoint = api_url.rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            require_publication_check(publication_check)
            resp = await client.post(endpoint, json=payload, headers=headers)
        result = _parse_wrapper(resp)
        if not result.get("success"):
            logger.error("News upsert failed (HTTP %s body=%s)", resp.status_code, resp.text[:300])
        return result
    except httpx.ConnectError:
        return {"success": False, "error": f"Không thể kết nối tới {api_url}"}
    except httpx.TimeoutException:
        return {"success": False, "error": f"Timeout khi gọi News API ({api_url})"}
    except PublicationHeld:
        raise
    except Exception as e:
        logger.error("News upsert failed: %s", e)
        return {"success": False, "error": str(e)}


# ── test connection ───────────────────────────────────────────────────

async def test_news_connection(api_url: str, api_key: str) -> dict:
    """
    Validate the API key by calling POST {api_url}/list with pagesize=1.
    The lightest authenticated call — used by the Workspace 'Test kết nối' button
    so the user can confirm the go-live key works before publishing.
    """
    if not api_key:
        return {"success": False, "error": "Chưa có API key News (liên hệ dev matbao.net khi go-live)."}
    endpoint = f"{(api_url or DEFAULT_NEWS_API_URL).rstrip('/')}/list"
    headers = {"X-Api-Key": api_key, "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(endpoint, json={"page": 1, "pagesize": 1}, headers=headers)
        res = _parse_wrapper(resp)
        if res.get("success"):
            total = _get(resp.json(), "totalRecord", "TotalRecord", default=0)
            return {"success": True, "message": f"Kết nối News OK — {total} bài trong hệ thống.", "total": total}
        return res
    except httpx.ConnectError:
        return {"success": False, "error": f"Không thể kết nối tới {api_url}"}
    except httpx.TimeoutException:
        return {"success": False, "error": f"Timeout khi gọi News API ({api_url})"}
    except Exception as e:
        logger.error("News test connection failed: %s", e)
        return {"success": False, "error": str(e)}


# ── list / pull published News rows ───────────────────────────────────

async def list_news(
    api_url: str,
    api_key: str,
    *,
    page: int = 1,
    pagesize: int = 20,
    search: Optional[str] = None,
    machuyenmuc: Optional[int] = None,
    servicetype: Optional[int] = None,
    hienthi: Optional[bool] = None,
) -> dict:
    """
    Pull published News rows via POST {api_url}/list (paged). Used to mirror
    matbao.net's existing articles into Article Manager.
    Returns {"success": True, "items": [...], "total": int} or {"success": False, "error"}.
    """
    if not api_key:
        return {"success": False, "error": "Chưa có API key News."}
    endpoint = f"{(api_url or DEFAULT_NEWS_API_URL).rstrip('/')}/list"
    headers = {"X-Api-Key": api_key, "Content-Type": "application/json"}
    body: dict = {"page": page, "pagesize": pagesize}
    if search:
        body["tieude"] = search          # API does a contains-match on tieude
    if machuyenmuc:
        body["machuyenmuc"] = int(machuyenmuc)
    if servicetype:
        body["servicetype"] = int(servicetype)
    if hienthi is not None:
        body["hienthi"] = hienthi
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(endpoint, json=body, headers=headers)
        if resp.status_code == 403:
            return {"success": False, "error": "API key News không hợp lệ (403)."}
        raw = resp.json()
        if not bool(_get(raw, "status", "Status", default=False)):
            return {"success": False, "error": _get(raw, "message", "Message", default=f"HTTP {resp.status_code}")}
        data = _get(raw, "data", "Data", default=[]) or []
        return {
            "success": True,
            "items": data if isinstance(data, list) else [],
            "total": _get(raw, "totalRecord", "TotalRecord", default=0) or 0,
        }
    except httpx.ConnectError:
        return {"success": False, "error": f"Không thể kết nối tới {api_url}"}
    except httpx.TimeoutException:
        return {"success": False, "error": f"Timeout khi gọi News API ({api_url})"}
    except Exception as e:
        logger.error("News list failed: %s", e)
        return {"success": False, "error": str(e)}


# ── high-level: publish raw content (Content Engine) ─────────────────

async def publish_content_to_news(
    api_url: str,
    api_key: str,
    *,
    title: str,
    html_content: str,
    meta_description: str = "",
    focus_keyword: str = "",
    images: Optional[list[dict]] = None,
    machuyenmuc: Optional[int] = None,
    servicetype: Optional[int] = None,
    existing_id: int = 0,
    hienthi: bool = True,
    publication_check=None,
) -> dict:
    """
    Publish raw content from Content Engine to matbao.net News.
    Does NOT require an Article ORM object — use for the /upload-wp flow.

    Returns: {"success": bool, "post_id": int|None, "post_url": str, "error": str}
    """
    require_publication_check(publication_check)
    if not api_key:
        return {
            "success": False,
            "error": "Workspace chưa có API key News. Vào Workspaces → matbao.net News → dán key.",
        }

    kw = (focus_keyword or "").strip()
    payload: dict = {
        "id": existing_id,
        "tieude": title or "",
        "tongquat": meta_description or "",
        "noidung": html_content or "",
        "metadesc": meta_description or "",
        "metakeyword": kw,
        "tag": kw,
        "hienthi": hienthi,
    }
    if machuyenmuc:
        payload["machuyenmuc"] = int(machuyenmuc)
    if servicetype:
        payload["servicetype"] = int(servicetype)

    # Thumbnail: resolve from images list (featured first, then any)
    if images:
        b64 = await _resolve_image_base64(images)
        if b64:
            payload["hinhanh"] = b64
            payload["tenhinhanh"] = (title or "tin-tuc")[:120]

    result = await upsert_news(api_url, api_key, payload, publication_check=publication_check)
    if not result.get("success"):
        return {"success": False, "error": result.get("error", "Upsert News thất bại.")}

    data = result.get("data") or {}
    return {
        "success": True,
        "post_id": _get(data, "id", "Id", default=None),
        "post_url": _get(data, "link", "Link", default=""),
        "message": result.get("message", ""),
    }


# ── high-level: publish a GenSeo Article ──────────────────────────────

# machuyenmuc reference (matbao.net): 1=Tin công ty, 2=Tin công nghệ, 3=Thông báo
# servicetype reference: 1=Tên miền chung … 12=Mắt Bão Workspace (see API doc)

async def publish_article_to_news(article, workspace, category_id: Optional[int] = None, hienthi: Optional[bool] = None, *, publication_check=None) -> dict:
    """
    Map a GenSeo Article → News upsert payload and publish it.

    Field mapping:
      tieude       ← article.title
      tongquat     ← article.meta_description (summary)
      noidung      ← article.content_html
      metadesc     ← article.meta_description
      metakeyword  ← article.focus_keyword | primary_keyword
      tag          ← article.focus_keyword | primary_keyword
      machuyenmuc  ← category_id arg | workspace.news_default_machuyenmuc
      servicetype  ← workspace.news_default_servicetype
      hinhanh      ← featured image as base64 (only on FIRST publish; on update
                     we omit it so the News side keeps the existing image)
      id           ← article.news_post_id (0 → create, >0 → update)
      hienthi      ← True (publish visible)

    Returns: {"success": bool, "post_id": int, "post_url": str, "error": str}
    """
    require_publication_check(publication_check)
    import json as _json

    api_url = (getattr(workspace, "news_api_url", "") or DEFAULT_NEWS_API_URL).strip()
    api_key = (getattr(workspace, "news_api_key", "") or "").strip()
    if not api_key:
        return {
            "success": False,
            "error": "Workspace chưa có API key News. Vào Workspaces → matbao.net News → "
                     "dán key (liên hệ dev matbao.net cấp khi go-live).",
        }

    existing_id = getattr(article, "news_post_id", None) or 0
    is_create = existing_id <= 0

    kw = (getattr(article, "focus_keyword", "") or getattr(article, "primary_keyword", "") or "").strip()
    payload: dict = {
        "id": existing_id,
        "tieude": article.title or "",
        "tongquat": getattr(article, "meta_description", "") or "",
        "noidung": getattr(article, "content_html", "") or "",
        "metadesc": getattr(article, "meta_description", "") or "",
        "metakeyword": kw,
        "tag": kw,
        # Visibility: caller decides (publish dialog). None → default visible.
        "hienthi": True if hienthi is None else bool(hienthi),
    }
    cat = category_id or getattr(workspace, "news_default_machuyenmuc", None)
    if cat:
        payload["machuyenmuc"] = int(cat)
    svc = getattr(workspace, "news_default_servicetype", None)
    if svc:
        payload["servicetype"] = int(svc)

    # Featured image only on first publish (avoid re-uploading on every edit).
    if is_create:
        try:
            images = _json.loads(getattr(article, "images_json", "") or "[]")
        except Exception:
            images = []
        b64 = await _resolve_image_base64(images)
        if b64:
            payload["hinhanh"] = b64
            payload["tenhinhanh"] = (article.title or "tin-tuc")[:120]

    result = await upsert_news(api_url, api_key, payload, publication_check=publication_check)
    if not result.get("success"):
        return {"success": False, "error": result.get("error", "Upsert News thất bại.")}

    data = result.get("data") or {}
    return {
        "success": True,
        "post_id": _get(data, "id", "Id", default=None),
        "post_url": _get(data, "link", "Link", default=""),
        "message": result.get("message", ""),
    }
