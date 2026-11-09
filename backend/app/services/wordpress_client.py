"""
GenSeo AI — WordPress REST API Client  ★  Auto-Apply Fix v3.0
===============================================================
Handles authentication, CRUD operations, and safety guards
for auto-applying AI-generated SEO fixes to WordPress.
"""

from __future__ import annotations

import base64
import json
import logging
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from app.config import get_settings
from app.services.web_scraper import block_private_targets
from app.utils.url_validator import host_is_blocked

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  Snapshot storage (in-memory for now, can migrate to DB)
# ══════════════════════════════════════════════════════════════════════

_snapshots: dict[str, dict] = {}  # key=f"{post_id}:{field}" → original data
_rate_window: deque[float] = deque()  # timestamps of recent auto-fixes


# ══════════════════════════════════════════════════════════════════════
#  WordPress Client
# ══════════════════════════════════════════════════════════════════════

def _is_public_http_url(url: str) -> bool:
    p = urlparse(url)
    return p.scheme in ("http", "https") and bool(p.hostname) and not host_is_blocked(p.hostname)


class WordPressClient:
    """WordPress REST API client with Application Password auth."""

    def __init__(
        self,
        site_url: str | None = None,
        username: str | None = None,
        app_password: str | None = None,
        seo_plugin: str = "yoast",
    ) -> None:
        settings = get_settings()
        # Credentials are only ever used together with the URL they came
        # with: never fill a missing field from the global WP_* settings,
        # or a caller-chosen site_url would receive the server's password.
        self.site_url = (site_url or "").strip().rstrip("/")
        self.username = (username or "").strip()
        self.app_password = app_password or ""
        self.seo_plugin = seo_plugin or settings.WP_SEO_PLUGIN or "yoast"
        self.max_rate = settings.WP_MAX_AUTOFIX_PER_MIN

        if not (self.site_url and self.username and self.app_password):
            raise ValueError("Cần đủ WordPress site URL, username và application password.")
        if not _is_public_http_url(self.site_url):
            raise ValueError("WordPress site URL không hợp lệ (chỉ http/https tới địa chỉ công cộng).")

    @staticmethod
    def _http(timeout: float) -> httpx.AsyncClient:
        """Every request (and redirect hop) is checked against private/internal targets."""
        return httpx.AsyncClient(
            timeout=timeout, verify=False, follow_redirects=True,
            event_hooks={"request": [block_private_targets]},
        )

    @property
    def _auth_header(self) -> dict[str, str]:
        # WP App Passwords copies from dashboard usually have spaces (XXXX XXXX XXXX XXXX)
        # Strip them out to prevent HTTP Basic Auth errors
        clean_pass = self.app_password.replace(" ", "")
        creds = f"{self.username}:{clean_pass}"
        token = base64.b64encode(creds.encode()).decode()
        return {
            "Authorization": f"Basic {token}",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

    @property
    def _api_base(self) -> str:
        return f"{self.site_url}/wp-json/wp/v2"

    # ── Rate Limiter ───────────────────────────────────────────────

    def _check_rate_limit(self) -> bool:
        """Check if we're under the rate limit (max N fixes/minute)."""
        now = time.time()
        # Remove timestamps older than 60 seconds
        while _rate_window and _rate_window[0] < now - 60:
            _rate_window.popleft()
        if len(_rate_window) >= self.max_rate:
            return False
        _rate_window.append(now)
        return True

    # ── GET Post by URL/Slug ───────────────────────────────────────

    async def get_post_by_url(self, url: str) -> dict | None:
        """Convert URL → Post object (including ID)."""
        parsed = urlparse(url)
        slug = parsed.path.strip("/").split("/")[-1]
        if not slug:
            return None

        async with self._http(15.0) as client:
            resp = await client.get(
                f"{self._api_base}/posts",
                params={"slug": slug, "_fields": "id,title,content,meta,slug,link"},
                headers=self._auth_header,
            )
            resp.raise_for_status()
            posts = resp.json()
            return posts[0] if posts else None

    async def get_post_by_id(self, post_id: int) -> dict:
        """Get post by ID."""
        async with self._http(15.0) as client:
            resp = await client.get(
                f"{self._api_base}/posts/{post_id}",
                params={"_fields": "id,title,content,meta,slug,link"},
                headers=self._auth_header,
            )
            resp.raise_for_status()
            return resp.json()

    # ── Snapshot (Safety Guard #1) ─────────────────────────────────

    def _save_snapshot(self, post_id: int, field: str, original: Any) -> str:
        key = f"{post_id}:{field}"
        _snapshots[key] = {
            "post_id": post_id,
            "field": field,
            "original_value": original,
            "saved_at": datetime.now(timezone.utc).isoformat(),
        }
        logger.info("📸 Snapshot saved: %s", key)
        return key

    def get_snapshot(self, post_id: int, field: str) -> dict | None:
        return _snapshots.get(f"{post_id}:{field}")

    # ── FIX 1: SEO Title & Meta ────────────────────────────────────

    async def fix_seo_title_meta(
        self,
        post_id: int,
        new_title: str | None = None,
        new_meta_desc: str | None = None,
    ) -> dict:
        """Update SEO title and/or meta description via Yoast or Rank Math."""
        if not self._check_rate_limit():
            return {"success": False, "error": "Rate limit: tối đa 10 auto-fix/phút"}

        # Snapshot original
        post = await self.get_post_by_id(post_id)
        meta = post.get("meta", {})
        self._save_snapshot(post_id, "seo_title_meta", meta)

        # Build meta update
        body: dict = {"meta": {}}
        if self.seo_plugin == "yoast":
            if new_title:
                body["meta"]["_yoast_wpseo_title"] = new_title
            if new_meta_desc:
                body["meta"]["_yoast_wpseo_metadesc"] = new_meta_desc
        elif self.seo_plugin == "rankmath":
            if new_title:
                body["meta"]["rank_math_title"] = new_title
            if new_meta_desc:
                body["meta"]["rank_math_description"] = new_meta_desc

        async with self._http(15.0) as client:
            resp = await client.patch(
                f"{self._api_base}/posts/{post_id}",
                json=body,
                headers={**self._auth_header, "Content-Type": "application/json"},
            )
            resp.raise_for_status()

        return {
            "success": True,
            "post_id": post_id,
            "fields_updated": list(body["meta"].keys()),
            "applied_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── FIX 2: Content Update ──────────────────────────────────────

    async def fix_content(
        self,
        post_id: int,
        new_content: str | None = None,
        new_h1: str | None = None,
    ) -> dict:
        """Update post content and/or H1 (title)."""
        if not self._check_rate_limit():
            return {"success": False, "error": "Rate limit exceeded"}

        post = await self.get_post_by_id(post_id)
        self._save_snapshot(post_id, "content", {
            "title": post.get("title", {}).get("rendered", ""),
            "content": post.get("content", {}).get("rendered", "")[:500],  # truncate
        })

        body: dict = {}
        if new_content:
            body["content"] = new_content
        if new_h1:
            body["title"] = new_h1

        from app.infrastructure.circuit_breaker import CircuitBreaker, CircuitOpenError

        cb = CircuitBreaker.for_api("wordpress_api")
        if not cb.can_execute():
            raise CircuitOpenError("wordpress_api circuit is OPEN — no fallback configured")
        try:
            async with self._http(15.0) as client:
                resp = await client.patch(
                    f"{self._api_base}/posts/{post_id}",
                    json=body,
                    headers={**self._auth_header, "Content-Type": "application/json"},
                )
                resp.raise_for_status()
        except Exception:
            cb.record_failure()
            raise
        cb.record_success()

        return {"success": True, "post_id": post_id, "applied_at": datetime.now(timezone.utc).isoformat()}

    # ── FIX 3: Image Alt Text ──────────────────────────────────────

    async def fix_alt_text(self, media_id: int, alt_text: str, caption: str | None = None) -> dict:
        """Update alt text for a media item."""
        if not self._check_rate_limit():
            return {"success": False, "error": "Rate limit exceeded"}

        body: dict = {"alt_text": alt_text}
        if caption:
            body["caption"] = caption

        async with self._http(15.0) as client:
            resp = await client.patch(
                f"{self._api_base}/media/{media_id}",
                json=body,
                headers={**self._auth_header, "Content-Type": "application/json"},
            )
            resp.raise_for_status()

        return {"success": True, "media_id": media_id, "applied_at": datetime.now(timezone.utc).isoformat()}

    # ── FIX 4: Schema JSON-LD ─────────────────────────────────────

    async def fix_schema(self, post_id: int, schema_jsonld: str) -> dict:
        """Add Schema JSON-LD to post meta."""
        if not self._check_rate_limit():
            return {"success": False, "error": "Rate limit exceeded"}

        post = await self.get_post_by_id(post_id)
        self._save_snapshot(post_id, "schema", post.get("meta", {}))

        body = {"meta": {"custom_schema_jsonld": schema_jsonld}}
        if self.seo_plugin == "yoast":
            body["meta"]["_yoast_wpseo_schema_article_type"] = "Article"

        async with self._http(15.0) as client:
            resp = await client.patch(
                f"{self._api_base}/posts/{post_id}",
                json=body,
                headers={**self._auth_header, "Content-Type": "application/json"},
            )
            resp.raise_for_status()

        return {"success": True, "post_id": post_id, "applied_at": datetime.now(timezone.utc).isoformat()}

    # ── FIX 5: Categories & Tags ──────────────────────────────────

    async def fix_categories_tags(
        self,
        post_id: int,
        category_ids: list[int] | None = None,
        tag_ids: list[int] | None = None,
    ) -> dict:
        """Update post categories and/or tags."""
        if not self._check_rate_limit():
            return {"success": False, "error": "Rate limit exceeded"}

        body: dict = {}
        if category_ids:
            body["categories"] = category_ids
        if tag_ids:
            body["tags"] = tag_ids

        async with self._http(15.0) as client:
            resp = await client.patch(
                f"{self._api_base}/posts/{post_id}",
                json=body,
                headers={**self._auth_header, "Content-Type": "application/json"},
            )
            resp.raise_for_status()

        return {"success": True, "post_id": post_id, "applied_at": datetime.now(timezone.utc).isoformat()}

    # ── Undo Fix (Restore Snapshot) ────────────────────────────────

    async def undo_fix(self, post_id: int, field: str) -> dict:
        """Restore original value from snapshot."""
        snapshot = self.get_snapshot(post_id, field)
        if not snapshot:
            return {"success": False, "error": "Không tìm thấy snapshot để hoàn tác"}

        original = snapshot["original_value"]

        if field == "seo_title_meta":
            body = {"meta": original}
        elif field == "content":
            body = original  # already has title/content keys
        elif field == "schema":
            body = {"meta": original}
        else:
            return {"success": False, "error": f"Không hỗ trợ undo cho field: {field}"}

        async with self._http(15.0) as client:
            resp = await client.patch(
                f"{self._api_base}/posts/{post_id}",
                json=body,
                headers={**self._auth_header, "Content-Type": "application/json"},
            )
            resp.raise_for_status()

        del _snapshots[f"{post_id}:{field}"]
        return {"success": True, "post_id": post_id, "field": field, "restored": True}

    # ── Connection Test ────────────────────────────────────────────

    async def test_connection(self) -> dict:
        """Test WordPress API connectivity and authentication."""
        try:
            async with self._http(10.0) as client:
                resp = await client.get(
                    f"{self._api_base}/users/me",
                    headers=self._auth_header,
                )
                if resp.status_code == 200:
                    user = resp.json()
                    return {
                        "connected": True,
                        "user": user.get("name", "Unknown"),
                        "roles": user.get("roles", []),
                        "site_url": self.site_url,
                    }
                return {
                    "connected": False,
                    "error": f"WordPress trả về HTTP {resp.status_code}",
                }
        except httpx.ConnectError:
            return {"connected": False, "error": "Không thể kết nối WordPress. Kiểm tra lại URL site."}
        except httpx.ConnectTimeout:
            return {"connected": False, "error": "Hết thời gian kết nối — site không phản hồi."}
        except httpx.RemoteProtocolError:
            return {"connected": False, "error": "Server WordPress ngắt kết nối bất ngờ."}
        except Exception as e:
            return {"connected": False, "error": str(e)}

    # ── List Posts ─────────────────────────────────────────────────

    async def list_posts(
        self,
        page: int = 1,
        per_page: int = 20,
        search: str = "",
        category_id: Optional[int] = None,
        status: str = "publish",
    ) -> dict:
        """List WordPress posts with pagination. Returns posts + total + total_pages."""
        import re
        import asyncio

        params: dict[str, Any] = {
            "status": status,
            "per_page": min(per_page, 100),
            "page": page,
            "_embed": 1,
            "context": "edit",  # exposes more meta fields
        }
        if search:
            params["search"] = search
        if category_id:
            params["categories"] = category_id

        async with self._http(30.0) as client:
            resp = await client.get(
                f"{self._api_base}/posts",
                params=params,
                headers=self._auth_header,
            )
            resp.raise_for_status()
            posts_raw = resp.json()
            total = int(resp.headers.get("X-WP-Total", len(posts_raw)))
            total_pages = int(resp.headers.get("X-WP-TotalPages", 1))

        posts = []
        for p in posts_raw:
            embedded = p.get("_embedded") or {}

            # Featured image
            featured_image = None
            media_list = embedded.get("wp:featuredmedia") or []
            if media_list and isinstance(media_list[0], dict):
                featured_image = media_list[0].get("source_url")

            # Category & tag names from _embedded wp:term
            wp_terms = embedded.get("wp:term") or []
            category_names = [t["name"] for t in (wp_terms[0] if wp_terms else []) if isinstance(t, dict)]
            tag_names = [t["name"] for t in (wp_terms[1] if len(wp_terms) > 1 else []) if isinstance(t, dict)]

            # Word count from rendered content
            content_html = (p.get("content") or {}).get("rendered", "")
            content_text = re.sub(r"<[^>]+>", " ", content_html)
            word_count = len(content_text.split())

            # Clean excerpt
            excerpt_html = (p.get("excerpt") or {}).get("rendered", "")
            excerpt = re.sub(r"<[^>]+>", "", excerpt_html).strip()

            # SEO meta from WP REST (context=edit may expose Rank Math / Yoast fields)
            meta = p.get("meta") or {}
            seo_score = meta.get("rank_math_seo_score") or meta.get("rank_math_ca_score") or None
            focus_kw = meta.get("rank_math_focus_keyword") or meta.get("_yoast_wpseo_focuskw") or ""
            meta_title = meta.get("rank_math_title") or meta.get("_yoast_wpseo_title") or ""
            meta_desc = meta.get("rank_math_description") or meta.get("_yoast_wpseo_metadesc") or ""

            posts.append({
                "id": p.get("id"),
                "title": (p.get("title") or {}).get("rendered", ""),
                "slug": p.get("slug", ""),
                "link": p.get("link", ""),
                "date": p.get("date", ""),
                "modified": p.get("modified", ""),
                "categories": category_names,
                "tags": tag_names,
                "featured_image": featured_image,
                "word_count": word_count,
                "excerpt": excerpt[:200] if excerpt else "",
                "seo_score": int(seo_score) if seo_score is not None else None,
                "focus_keyword": focus_kw,
                "meta_title": meta_title,
                "meta_description": meta_desc,
            })

        # If Rank Math fields are still empty (not registered in REST API),
        # fall back to Rank Math's own REST endpoint fetched concurrently
        needs_rm = [p for p in posts if not p["focus_keyword"] and p["seo_score"] is None]
        if needs_rm and self.seo_plugin == "rankmath":
            rm_base = self.site_url + "/wp-json/rankmath/v1"
            async with self._http(10.0) as client:
                async def _fetch_rm(post_id: int) -> tuple[int, dict]:
                    try:
                        r = await client.get(
                            f"{rm_base}/getPostData",
                            params={"objectID": post_id, "objectType": "post"},
                            headers=self._auth_header,
                        )
                        return post_id, r.json() if r.status_code == 200 else {}
                    except Exception:
                        return post_id, {}

                rm_results = await asyncio.gather(*[_fetch_rm(p["id"]) for p in needs_rm])

            rm_map: dict[int, dict] = {pid: data for pid, data in rm_results if data}
            for post in posts:
                rm = rm_map.get(post["id"])
                if not rm:
                    continue
                if not post["seo_score"] and rm.get("seo_score"):
                    post["seo_score"] = int(rm["seo_score"])
                if not post["focus_keyword"] and rm.get("focus_keyword"):
                    post["focus_keyword"] = rm["focus_keyword"]
                if not post["meta_title"] and rm.get("title"):
                    post["meta_title"] = rm["title"]
                if not post["meta_description"] and rm.get("description"):
                    post["meta_description"] = rm["description"]

        return {
            "posts": posts,
            "total": total,
            "total_pages": total_pages,
            "page": page,
            "per_page": per_page,
        }

    async def list_categories(self) -> list[dict]:
        """Fetch all categories from WordPress."""
        async with self._http(15.0) as client:
            resp = await client.get(
                f"{self._api_base}/categories",
                params={"per_page": 100, "_fields": "id,name,count"},
                headers=self._auth_header,
            )
            resp.raise_for_status()
            return resp.json()
