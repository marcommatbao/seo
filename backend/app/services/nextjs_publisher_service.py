# -*- coding: utf-8 -*-
"""
GenSeo AI — Next.js Publisher Service  ★  v7.1
================================================
Publishes articles to Next.js sites via a standardized API contract.
Each Next.js site must implement:
  POST /api/genseo/publish  — nhận bài viết
  GET  /api/genseo/posts    — kéo danh sách bài

Auth: X-API-Key header.
"""

from __future__ import annotations
from app.services.publication_permission import PublicationHeld, require_publication_check

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

TIMEOUT = 30.0


# ══════════════════════════════════════════════════════════════════════
#  Publish Post to Next.js
# ══════════════════════════════════════════════════════════════════════

async def publish_post_to_nextjs(
    api_url: str,
    api_key: str,
    title: str,
    content_html: str,
    slug: str,
    meta_title: Optional[str] = None,
    meta_description: Optional[str] = None,
    focus_keyword: Optional[str] = None,
    featured_image_url: Optional[str] = None,
    categories: Optional[list[str]] = None,
    tags: Optional[list[str]] = None,
    status: str = "publish",
    author: Optional[str] = None,
    schema_json: Optional[str] = None,
    external_id: Optional[str] = None,
    publication_check=None,
) -> dict:
    """
    Publish bài viết lên Next.js site qua API contract chuẩn.

    API endpoint cần có trên Next.js site:
      POST {api_url}/api/genseo/publish
      Header: X-API-Key: {api_key}

    `external_id` (the stable GenSeo content id) is sent so the receiving site
    can upsert by it instead of the mutable slug. Recommended upsert key.

    NOTE: `schema_json` (JSON-LD string) is sent in the body as "schema_json".
    The Next.js site MUST render it itself, e.g. in the article page <head>:
        {data.schema_json && (
          <script type="application/ld+json"
                  dangerouslySetInnerHTML={{ __html: data.schema_json }} />
        )}
    (There is no plugin on Next.js — nothing renders it automatically.)

    Returns:
        {"success": True, "post_id": int, "post_url": str, "published_at": str}
        {"success": False, "error": str}
    """
    require_publication_check(publication_check)
    endpoint = f"{api_url.rstrip('/')}/api/genseo/publish"
    headers = {
        "X-API-Key": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "title": title,
        "content_html": content_html,
        "slug": slug,
        "status": status,
    }
    if external_id:
        body["external_id"] = external_id
    if meta_title:
        body["meta_title"] = meta_title
    if meta_description:
        body["meta_description"] = meta_description
    if focus_keyword:
        body["focus_keyword"] = focus_keyword
    if featured_image_url:
        body["featured_image_url"] = featured_image_url
    if categories:
        body["categories"] = categories
    if tags:
        body["tags"] = tags
    if author:
        body["author"] = author
    if schema_json:
        body["schema_json"] = schema_json

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            require_publication_check(publication_check)
            resp = await client.post(endpoint, json=body, headers=headers)

        if resp.status_code == 401:
            return {"success": False, "error": "API Key không hợp lệ (401 Unauthorized)"}

        if resp.status_code in (200, 201):
            data = resp.json()
            return {
                "success": True,
                "post_id": data.get("post_id"),
                "post_url": data.get("post_url", ""),
                "published_at": data.get("published_at", ""),
            }

        error_text = resp.text[:300]
        logger.error("Next.js publish error: %s %s", resp.status_code, error_text)
        return {"success": False, "error": f"HTTP {resp.status_code}: {error_text}"}

    except httpx.ConnectError:
        return {"success": False, "error": f"Không thể kết nối tới {api_url}"}
    except httpx.TimeoutException:
        return {"success": False, "error": f"Timeout khi kết nối tới {api_url}"}
    except PublicationHeld:
        raise
    except Exception as e:
        logger.error("Next.js publish failed: %s", e)
        return {"success": False, "error": str(e)}


# ══════════════════════════════════════════════════════════════════════
#  Unpublish on Next.js
# ══════════════════════════════════════════════════════════════════════

async def unpublish_post_on_nextjs(
    api_url: str,
    api_key: str,
    external_id: Optional[str] = None,
    slug: Optional[str] = None,
) -> dict:
    """
    Ask the receiving site to unpublish/archive a post.

    Contract (the site implements this endpoint):
      POST {api_url}/api/genseo/unpublish
      Header: X-API-Key: {api_key}
      Body:   {"external_id": "...", "slug": "..."}  (external_id preferred)
      200 → {"success": true, "status": "draft"}  ·  404 → not found  ·  401 → bad key
    """
    if not external_id and not slug:
        return {"success": False, "error": "external_id hoặc slug là bắt buộc"}
    endpoint = f"{api_url.rstrip('/')}/api/genseo/unpublish"
    headers = {"X-API-Key": api_key, "Content-Type": "application/json"}
    body: dict = {}
    if external_id:
        body["external_id"] = external_id
    if slug:
        body["slug"] = slug
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(endpoint, json=body, headers=headers)
        if resp.status_code == 401:
            return {"success": False, "error": "API Key không hợp lệ (401)"}
        if resp.status_code == 404:
            return {"success": False, "error": "Bài viết không tồn tại trên site (404)"}
        if resp.status_code in (200, 201, 204):
            return {"success": True, "status": "draft"}
        return {"success": False, "error": f"HTTP {resp.status_code}: {resp.text[:200]}"}
    except httpx.ConnectError:
        return {"success": False, "error": f"Không thể kết nối tới {api_url}"}
    except httpx.TimeoutException:
        return {"success": False, "error": f"Timeout khi kết nối tới {api_url}"}
    except Exception as e:
        logger.error("Next.js unpublish failed: %s", e)
        return {"success": False, "error": str(e)}


# ══════════════════════════════════════════════════════════════════════
#  Pull Posts from Next.js
# ══════════════════════════════════════════════════════════════════════

async def pull_posts_from_nextjs(
    api_url: str,
    api_key: str,
    page: int = 1,
    limit: int = 50,
) -> dict:
    """
    Kéo danh sách bài viết từ Next.js site.

    API endpoint cần có trên Next.js site:
      GET {api_url}/api/genseo/posts?page=1&limit=50
      Header: X-API-Key: {api_key}

    Returns:
        {"success": True, "total": int, "posts": [...]}
        {"success": False, "error": str}
    """
    endpoint = f"{api_url.rstrip('/')}/api/genseo/posts"
    headers = {"X-API-Key": api_key}
    params = {"page": page, "limit": limit}

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.get(endpoint, headers=headers, params=params)

        if resp.status_code == 401:
            return {"success": False, "error": "API Key không hợp lệ (401 Unauthorized)"}

        if resp.status_code == 200:
            data = resp.json()
            return {
                "success": True,
                "total": data.get("total", 0),
                "posts": data.get("posts", []),
            }

        error_text = resp.text[:300]
        return {"success": False, "error": f"HTTP {resp.status_code}: {error_text}"}

    except httpx.ConnectError:
        return {"success": False, "error": f"Không thể kết nối tới {api_url}"}
    except httpx.TimeoutException:
        return {"success": False, "error": f"Timeout khi kết nối tới {api_url}"}
    except Exception as e:
        logger.error("Next.js pull failed: %s", e)
        return {"success": False, "error": str(e)}


# ══════════════════════════════════════════════════════════════════════
#  Test Connection
# ══════════════════════════════════════════════════════════════════════

async def test_nextjs_connection(api_url: str, api_key: str) -> dict:
    """
    Kiểm tra kết nối tới Next.js site bằng cách gọi thử endpoint pull.

    Returns:
        {"success": True, "message": str, "total_posts": int}
        {"success": False, "error": str}
    """
    result = await pull_posts_from_nextjs(api_url, api_key, page=1, limit=1)
    if result.get("success"):
        total = result.get("total", 0)
        return {
            "success": True,
            "message": f"Kết nối thành công. Site có {total} bài viết.",
            "total_posts": total,
        }
    return {"success": False, "error": result.get("error", "Unknown error")}
