"""
GenSeo AI — Internal Link Discovery Service  ★  v2.0
=======================================================
Site-wide internal link opportunity finder with 4-layer relevance safeguards.

Algorithm (v2.0 — Production-grade):
  1. Pick Target Page (page you want to boost).
  2. Get top-5 GSC keywords for that page.
  3. Crawl all published posts via WordPress API (including categories).
  4. Full-text search with Word Boundary regex (Layer 1).
  5. Category match check between source & target (Layer 2).
  6. Context quality validation ≥ 50 chars (Layer 3).
  7. Duplicate link guard — skip if source already links to target (Layer 4).
  8. For each match → create InternalLinkOpportunity with weighted score.
  9. approve_and_apply() → 1-click insert link into WordPress with anti-spam.
  10. Progress tracking via Redis for real-time UI polling.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException
from app.services.publication_permission import publication_check

from app.models.database import SessionLocal
from app.models.workspace import Workspace
from app.models.internal_link import InternalLinkOpportunity
from app.services.cms_link_source import extract_hrefs
from app.services.public_url import (
    build_public_url,
    check_url_alive,
    extract_slug,
    is_definitely_missing,
    is_http_url,
    normalize_url,
)

logger = logging.getLogger(__name__)

# ── Constants ───────────────────────────────────────────────────────
MIN_SENTENCE_LEN = 50        # Ignore tiny fragments (Layer 3)
MAX_SUGGESTIONS = 50          # Cap per target URL
MIN_RELEVANCE_SCORE = 0.3    # Don't show below 30%
MAX_LINKS_PER_POST = 3       # Anti-spam: max new internal links per post
MIN_CHAR_BETWEEN_LINKS = 500 # Anti-spam: min distance between 2 links
WP_RATE_LIMIT = 1.0          # 1 second between WP API calls


class InternalLinkDiscovery:
    """Site-wide internal link opportunity engine with 4-layer relevance."""

    # ══════════════════════════════════════════════════════════════════
    #  1. Run Discovery for a Target URL
    # ══════════════════════════════════════════════════════════════════

    async def discover_for_target(
        self,
        workspace_id: int,
        target_url: str,
        _posts: Optional[list[dict]] = None,
    ) -> dict:
        """
        Find all internal-link opportunities that can point TO target_url.
        Uses GSC keyword data + WordPress full-text search + 4-layer validation.
        """
        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws:
                return {"success": False, "error": "Workspace not found"}

            site_url = ws.site_url
            if not site_url:
                return {"success": False, "error": "Workspace site_url chưa cấu hình"}

            public_url_pattern = getattr(ws, "public_url_pattern", None)
            # A headless site serves its public pages somewhere the WordPress
            # REST API does not live: matbao.in answers 404 on /wp-json while
            # the content sits on image-wp.matbao.in. Reading WordPress from
            # site_url there returns zero posts and the whole feature dies
            # silently, so the API base is configurable on its own.
            wp_base = (getattr(ws, "wp_api_url", None) or site_url).rstrip("/")

            # ── Step 0: Refuse anything that is not a real URL ──
            # Keyword Intel's "Bơm Link" button used to hand a *keyword* to
            # this endpoint; that produced opportunities whose href was a bare
            # phrase. Fail loudly rather than store an unusable link.
            raw_target = (target_url or "").strip()
            if not is_http_url(raw_target):
                return {
                    "success": False,
                    "error": (
                        f"URL đích không hợp lệ: '{raw_target[:120]}'. "
                        "Cần URL đầy đủ, VD: https://example.com/bai-viet"
                    ),
                }

            # ── Step 1: Fetch the article corpus from whichever CMS runs the site ──
            cms_base = self._cms_base(ws)
            if _posts is not None:
                posts = _posts
            elif cms_base:
                from app.services.cms_link_source import CmsCorpusError, fetch_cms_posts
                try:
                    posts = await fetch_cms_posts(
                        cms_base, getattr(ws, "nextjs_api_key", None),
                        public_url_pattern, site_url,
                    )
                except CmsCorpusError as exc:
                    # Half a corpus means half the sources — the scan would
                    # look successful while silently missing opportunities.
                    return {"success": False, "error": str(exc)}
            else:
                posts = await self._fetch_all_posts(
                    wp_base, ws.wp_username, ws.wp_app_password, public_url_pattern
                )

            if not posts:
                if (getattr(ws, "platform_type", "") or "") == "cms_headless" and not cms_base:
                    return {
                        "success": False,
                        "error": (
                            "Workspace chạy CMS headless nhưng chưa điền 'CMS API Base URL' "
                            "trong cấu hình — Internal Links không biết lấy bài ở đâu."
                        ),
                    }
                source = f"CMS tại {cms_base}" if cms_base else f"WordPress tại {wp_base}/wp-json/wp/v2/posts"
                return {
                    "success": False,
                    "error": (
                        f"Không đọc được bài viết nào từ {source}. "
                        "Kiểm tra lại địa chỉ API trong cấu hình workspace."
                    ),
                }

            # ── Step 1b: Resolve the target to a URL that actually loads ──
            # GSC keeps reporting legacy permalinks long after a site moves
            # (matbao.in/<slug>/ → matbao.in/articles/<slug>), so the top-pages
            # scan feeds this function URLs that now 404. Never build an
            # opportunity on one.
            target_url, resolve_note = await self._resolve_target_url(
                raw_target, posts, public_url_pattern
            )
            if not target_url:
                return {"success": False, "error": resolve_note}

            if normalize_url(target_url) != normalize_url(raw_target):
                logger.info("🔀 Internal links: target %s → %s", raw_target, target_url)
                self._repoint_stale_opportunities(db, workspace_id, raw_target, target_url)

            # Get target post categories for Layer 2 and title for fallback keyword
            target_post = (
                self._match_post(posts, target_url)
                or self._match_post(posts, raw_target)
            )
            target_categories = set(target_post.get("categories", [])) if target_post else set()

            # Exclude the target itself — by identity, so a host/path gap
            # between the CMS permalink and the public URL can no longer let a
            # page be offered as a source of a link to itself.
            if target_post is not None:
                posts = [p for p in posts if p is not target_post]

            # Every spelling of this target that may already appear in content
            target_variants = self._target_variants(
                target_url,
                raw_target,
                (target_post or {}).get("wp_link"),
                (target_post or {}).get("url"),
            )

            # ── Step 2: Get top GSC keywords for target page ──
            # Ask under the URL GSC actually holds data for (the one the scan
            # supplied) first; only then under the resolved one.
            keywords = await self._get_top_keywords(raw_target, workspace_id)
            if not keywords and normalize_url(target_url) != normalize_url(raw_target):
                keywords = await self._get_top_keywords(target_url, workspace_id)
            
            # ── Fallback: Extract from title/slug if GSC data is empty (Orphan/Weak pages) ──
            if not keywords:
                fallback_kw = ""
                if target_post and target_post.get("title"):
                    clean_title = re.sub(r'<[^>]+>', '', target_post["title"]).strip()
                    if clean_title:
                        # Extract main topic before SEO separators like "-", "|"
                        for sep in [" - ", " | ", " – "]:
                            if sep in clean_title:
                                clean_title = clean_title.split(sep)[0]
                        fallback_kw = clean_title.strip()
                
                if not fallback_kw:
                    parsed_url = urlparse(target_url)
                    slug = parsed_url.path.strip("/").split("/")[-1]
                    fallback_kw = slug.replace("-", " ").strip()
                
                if fallback_kw:
                    keywords.append({"keyword": fallback_kw, "score": 0.5})
                else:
                    return {"success": False, "error": f"Không có dữ liệu GSC cho {target_url}"}

            logger.info(
                "🔗 Internal Link Discovery v2: target=%s, keywords=%s",
                target_url, [k["keyword"] for k in keywords[:5]],
            )

            # ── Step 3: Search with 4-layer validation ──
            opportunities: list[InternalLinkOpportunity] = []
            seen_sources = set()

            # Layer 0: already suggested. seen_sources only dedupes inside one
            # call, so every re-scan used to recreate the same rows — the list
            # grew to hundreds of copies of the same handful of suggestions.
            target_norm = normalize_url(target_url)
            already_suggested: set = set()
            existing_pairs = {
                (normalize_url(t), normalize_url(s))
                for t, s in db.query(
                    InternalLinkOpportunity.target_url,
                    InternalLinkOpportunity.source_url,
                ).filter(InternalLinkOpportunity.workspace_id == workspace_id).all()
            }

            for kw_data in keywords[:5]:
                keyword = kw_data["keyword"]
                for post in posts:
                    if post["url"] in seen_sources:
                        continue
                    if (target_norm, normalize_url(post["url"])) in existing_pairs:
                        already_suggested.add(post["url"])
                        continue

                    # ── Layer 1: Word Boundary Match ──
                    sentences = self._find_keyword_word_boundary(post["content_text"], keyword)
                    if not sentences:
                        continue

                    # ── Layer 2: Category Match ──
                    post_categories = set(post.get("categories", []))
                    is_category_match = bool(target_categories & post_categories) if target_categories else True
                    category_multiplier = 1.0 if is_category_match else 0.7

                    # ── Layer 3: Context Quality (already enforced in _find_keyword_word_boundary) ──
                    best_sentence = sentences[0]

                    # ── Layer 4: Duplicate Guard ──
                    if self._has_existing_link(post.get("hrefs"), target_variants):
                        continue

                    # ── Calculate weighted score ──
                    context_bonus = 1.2 if best_sentence.lower().strip().startswith(keyword.lower()) else 1.0
                    raw_score = kw_data.get("score", 0.5) * category_multiplier * context_bonus
                    final_score = min(1.0, round(raw_score, 2))

                    if final_score < MIN_RELEVANCE_SCORE:
                        continue

                    seen_sources.add(post["url"])
                    existing_pairs.add((target_norm, normalize_url(post["url"])))
                    opp = InternalLinkOpportunity(
                        workspace_id=workspace_id,
                        target_url=target_url,
                        target_keyword=keyword,
                        source_url=post["url"],
                        source_title=post["title"],
                        wp_post_id=post.get("id"),
                        cms_post_id=post.get("cms_id") or None,
                        source_slug=post.get("slug") or None,
                        anchor_text=keyword,
                        context_sentence=best_sentence[:500],
                        relevance_score=final_score,
                        category_match=is_category_match,
                        status="pending",
                    )
                    opportunities.append(opp)

                    if len(opportunities) >= MAX_SUGGESTIONS:
                        break
                if len(opportunities) >= MAX_SUGGESTIONS:
                    break

            # ── Step 4: Persist ──
            for opp in opportunities:
                db.add(opp)
            db.commit()

            return {
                "success": True,
                "target_url": target_url,
                "keywords_used": [k["keyword"] for k in keywords[:5]],
                "opportunities_found": len(opportunities),
                # A re-scan legitimately finds nothing new once everything is
                # already suggested; without this the report showed "0 cơ hội"
                # and read like a failure.
                "already_suggested": len(already_suggested),
                "source_pages": list(seen_sources),
            }

        except Exception as exc:
            logger.error("Internal link discovery failed: %s", exc, exc_info=True)
            return {"success": False, "error": str(exc)}
        finally:
            db.close()

    # ══════════════════════════════════════════════════════════════════
    #  2. Auto-discover for ALL top pages (with progress tracking)
    # ══════════════════════════════════════════════════════════════════

    async def discover_all(self, workspace_id: int) -> dict:
        """
        Run discovery for Top 10 pages (by GSC clicks) in the workspace.
        Publishes progress to Redis for real-time UI polling.
        """
        from app.infrastructure import get_redis

        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws:
                return {"success": False, "error": "Workspace not found"}
        finally:
            db.close()

        # Get top pages from GSC — verified GSC property often differs
        # from ws.site_url (apex vs www vs sc-domain); try variants.
        from urllib.parse import urlparse
        from app.integrations.gsc_client import get_all_pages
        base = ws.gsc_property or ws.site_url
        parsed = urlparse(base)
        host = parsed.netloc.replace("sc-domain:", "")
        root = host[4:] if host.startswith("www.") else host
        scheme = parsed.scheme or "https"
        variants = [base, f"{scheme}://{root}", f"{scheme}://www.{root}", f"sc-domain:{root}"]
        seen, ordered = set(), []
        for v in variants:
            if v and v not in seen:
                seen.add(v); ordered.append(v)
        pages = []
        for variant in ordered:
            pages_data = await get_all_pages(variant, workspace_id)
            if pages_data.get("pages"):
                pages = pages_data["pages"][:10]
                logger.info("✅ Internal links: matched GSC property %s (%d pages)", variant, len(pages))
                break

        redis_client = get_redis()
        redis_key = f"ilink_scan:{workspace_id}:progress"

        # Clear out copies left by earlier scans before adding anything new.
        _db = SessionLocal()
        try:
            duplicates_removed = self._dedupe_pending(_db, workspace_id)
        finally:
            _db.close()

        if not pages:
            report = {
                "status": "completed", "step": 0, "total_steps": 0, "pct": 100,
                "current_page": "", "found_so_far": 0,
                "duplicates_removed": duplicates_removed,
                "page_results": [],
                "scan_error": (
                    "Google Search Console không trả về trang nào cho property này. "
                    "Kiểm tra ô 'GSC Property' trong cấu hình workspace và quyền truy cập."
                ),
            }
            self._set_progress(workspace_id, report, ttl=600)
            return {"success": False, "error": report["scan_error"], "pages_analyzed": 0,
                    "total_opportunities": 0, "errors": 0, "page_results": [],
                    "duplicates_removed": duplicates_removed}

        # Pull the corpus ONCE. The CMS ships ~260 MB of base64-laden articles
        # and there is no way to ask it for less, so fetching per target would
        # mean 2.6 GB for a ten-page scan.
        shared_posts: Optional[list[dict]] = None
        corpus_error: Optional[str] = None
        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            cms_base = self._cms_base(ws) if ws else ""
            if ws and cms_base:
                from app.services.cms_link_source import fetch_cms_posts
                shared_posts = await fetch_cms_posts(
                    cms_base,
                    getattr(ws, "nextjs_api_key", None),
                    getattr(ws, "public_url_pattern", None),
                    ws.site_url,
                )
                if not shared_posts:
                    corpus_error = f"Không đọc được bài viết nào từ CMS tại {cms_base}."
        except Exception as exc:
            logger.error("Corpus prefetch failed: %s", exc, exc_info=True)
            corpus_error = f"Không tải được danh sách bài viết: {exc}"
        finally:
            db.close()

        total = 0
        errors = 0
        # Per-page outcome. Without this a scan that skipped every page looked
        # identical to a scan that simply found nothing, and the reason — dead
        # target, unreachable source — was thrown away.
        page_results: list[dict] = []
        for i, page in enumerate(pages):
            # Update progress in Redis
            progress = {
                "status": "running",
                "step": i + 1,
                "total_steps": len(pages),
                "pct": round((i / len(pages)) * 100) if len(pages) > 0 else 0,
                "current_page": page["page"][:100],
                "found_so_far": total,
            }
            self._set_progress(workspace_id, progress)

            try:
                result = await self.discover_for_target(
                    workspace_id, page["page"], _posts=shared_posts
                )
                found = result.get("opportunities_found", 0)
                total += found
                page_results.append({
                    "page": page["page"],
                    "found": found,
                    "already": result.get("already_suggested", 0),
                    "error": None if result.get("success") else result.get("error"),
                })
                if not result.get("success"):
                    errors += 1
            except Exception as e:
                errors += 1
                logger.error("Discovery failed for %s: %s", page["page"], e)
                page_results.append({"page": page["page"], "found": 0, "error": str(e)[:300]})

        # Mark completed
        self._set_progress(workspace_id, {
            "scan_error": corpus_error,
            "status": "completed",
            "step": len(pages),
            "total_steps": len(pages),
            "pct": 100,
            "current_page": "",
            "found_so_far": total,
            "duplicates_removed": duplicates_removed,
            "page_results": page_results,
        }, ttl=600)

        return {
            "success": True,
            "pages_analyzed": len(pages),
            "total_opportunities": total,
            "errors": errors,
            "duplicates_removed": duplicates_removed,
            "page_results": page_results,
        }

    # A scan that dies mid-flight (proxy timeout, container restart) used to
    # leave "running" in Redis forever, and the UI spun until reload.
    SCAN_STALE_AFTER = 900   # seconds

    @staticmethod
    def _set_progress(workspace_id: int, payload: dict, ttl: int = 3600) -> None:
        """Write progress, always stamped so staleness can be detected."""
        from app.infrastructure import get_redis
        payload = {**payload, "updated_at": datetime.now(timezone.utc).timestamp()}
        try:
            get_redis().set(
                f"ilink_scan:{workspace_id}:progress", json.dumps(payload), ex=ttl
            )
        except Exception as exc:
            logger.debug("Redis progress update failed: %s", exc)

    def get_scan_progress(self, workspace_id: int) -> dict:
        """Read current scan progress from Redis."""
        from app.infrastructure import get_redis
        redis_client = get_redis()
        try:
            data = redis_client.get(f"ilink_scan:{workspace_id}:progress")
            if data:
                progress = json.loads(data)
                if progress.get("status") == "running" and self._is_stale(progress):
                    return {
                        **progress,
                        "status": "completed",
                        "scan_error": (
                            "Lượt quét bị gián đoạn giữa chừng (tiến trình không cập nhật "
                            f"quá {self.SCAN_STALE_AFTER // 60} phút). Hãy quét lại."
                        ),
                    }
                return progress
        except Exception:
            pass
        return {"status": "idle", "pct": 0}

    def _is_stale(self, progress: dict) -> bool:
        stamp = progress.get("updated_at")
        if not stamp:
            return False
        return (datetime.now(timezone.utc).timestamp() - float(stamp)) > self.SCAN_STALE_AFTER

    def start_scan(self, workspace_id: int) -> dict:
        """Kick the scan off in the background and return immediately.

        discover_all used to run inside the HTTP request. With the CMS corpus
        it takes well over a minute, so the proxy closed the connection, the
        request task was cancelled mid-scan, and progress sat at "running"
        forever. The client polls scan-progress; it never needed the response.
        """
        import asyncio

        progress = self.get_scan_progress(workspace_id)
        if progress.get("status") == "running":
            return {"success": True, "already_running": True, "progress": progress}

        self._set_progress(workspace_id, {
            "status": "running", "step": 0, "total_steps": 0, "pct": 0,
            "current_page": "Đang chuẩn bị…", "found_so_far": 0,
        })
        asyncio.create_task(self._run_scan_guarded(workspace_id))
        return {"success": True, "started": True}

    async def _run_scan_guarded(self, workspace_id: int) -> None:
        """Run a scan so that it ALWAYS leaves a terminal state behind."""
        try:
            await self.discover_all(workspace_id)
        except Exception as exc:
            logger.error("Internal link scan crashed (ws=%d): %s", workspace_id, exc, exc_info=True)
            self._set_progress(workspace_id, {
                "status": "completed", "step": 0, "total_steps": 0, "pct": 100,
                "current_page": "", "found_so_far": 0, "page_results": [],
                "scan_error": f"Lượt quét dừng vì lỗi hệ thống: {str(exc)[:200]}",
            }, ttl=600)

    # ══════════════════════════════════════════════════════════════════
    #  3. Get Top GSC Keywords for a URL
    # ══════════════════════════════════════════════════════════════════

    async def _get_top_keywords(self, page_url: str, workspace_id: int) -> list[dict]:
        """Fetch top keywords from GSC for a specific page."""
        from app.integrations.gsc_client import get_gsc_service, resolve_gsc_property

        service = get_gsc_service(workspace_id)
        if not service:
            return []

        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            site_url = ws.gsc_property or ws.site_url if ws else None
        finally:
            db.close()

        if not site_url:
            return []

        try:
            site_url = resolve_gsc_property(service, site_url)
        except Exception as e:
            logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
            return []

        now = datetime.now()
        end_date = now - timedelta(days=3)
        start_date = end_date - timedelta(days=28)

        try:
            resp = service.searchanalytics().query(
                siteUrl=site_url,
                body={
                    "startDate": start_date.strftime("%Y-%m-%d"),
                    "endDate": end_date.strftime("%Y-%m-%d"),
                    "dimensions": ["query"],
                    "dimensionFilterGroups": [{
                        "filters": [{
                            "dimension": "page",
                            "expression": page_url,
                        }]
                    }],
                    "rowLimit": 10,
                    "type": "web",
                },
            ).execute()

            keywords = []
            for row in resp.get("rows", []):
                clicks = row.get("clicks", 0)
                keywords.append({
                    "keyword": row["keys"][0],
                    "clicks": clicks,
                    "impressions": row.get("impressions", 0),
                    "score": min(1.0, clicks / 50),
                })

            keywords.sort(key=lambda x: x["clicks"], reverse=True)
            return keywords[:5]

        except Exception as e:
            logger.error("GSC keyword fetch failed for %s: %s", page_url, e)
            return []

    # ══════════════════════════════════════════════════════════════════
    #  4. Fetch All Published WordPress Posts (with categories)
    # ══════════════════════════════════════════════════════════════════

    async def _fetch_all_posts(
        self,
        site_url: str,
        wp_username: Optional[str],
        wp_app_password: Optional[str],
        public_url_pattern: Optional[str] = None,
    ) -> list[dict]:
        """Fetch posts with full content AND categories from WordPress API.

        ``url`` is the PUBLIC url a reader can open. On a headless site that is
        not the WP permalink, so it is derived from the slug via the
        workspace's public_url_pattern; ``wp_link`` keeps the raw permalink for
        duplicate detection against content that still links the CMS host.
        """
        api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/posts"
        auth = None
        if wp_username and wp_app_password:
            auth = (wp_username, wp_app_password.replace(" ", ""))

        all_posts = []
        page = 1
        per_page = 50

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                while True:
                    resp = await client.get(
                        api_url,
                        params={
                            "per_page": per_page,
                            "page": page,
                            "status": "publish",
                            "_fields": "id,title,link,slug,content,categories",
                        },
                        auth=auth,
                    )
                    if resp.status_code != 200:
                        break

                    posts = resp.json()
                    if not posts:
                        break

                    for p in posts:
                        raw_content = p.get("content", {}).get("rendered", "")
                        text = re.sub(r"<[^>]+>", " ", raw_content)
                        text = re.sub(r"\s+", " ", text).strip()

                        wp_link = p.get("link", "")
                        slug = p.get("slug") or extract_slug(wp_link)
                        all_posts.append({
                            "id": p["id"],
                            "cms_id": "",
                            "title": re.sub(r"<[^>]+>", "", p.get("title", {}).get("rendered", "")),
                            "slug": slug,
                            "wp_link": wp_link,
                            "url": build_public_url(public_url_pattern, slug) or wp_link,
                            "content_text": text,
                            "content_html": raw_content,
                            "hrefs": extract_hrefs(raw_content),
                            "categories": p.get("categories", []),
                        })

                    if len(posts) < per_page:
                        break
                    page += 1

        except Exception as e:
            logger.error("WP posts fetch failed: %s", e)

        return all_posts

    # ══════════════════════════════════════════════════════════════════
    #  5. Layer 1: Word Boundary Keyword Match
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def _find_keyword_word_boundary(content_text: str, keyword: str) -> list[str]:
        """
        Layer 1 + Layer 3: Find sentences containing the keyword as a
        COMPLETE phrase (word boundary), with minimum quality.
        """
        if not content_text or not keyword:
            return []

        # Word boundary pattern for the exact keyword phrase
        try:
            pattern = re.compile(
                r'\b' + re.escape(keyword) + r'\b',
                re.IGNORECASE | re.UNICODE,
            )
        except re.error:
            # Fallback for regex edge cases
            pattern = re.compile(re.escape(keyword), re.IGNORECASE)

        sentences = re.split(r"[.!?。]\s*", content_text)
        matches = []

        for sent in sentences:
            # Layer 3: Context quality — sentence must be substantial
            if len(sent.strip()) < MIN_SENTENCE_LEN:
                continue
            # Layer 1: Word boundary match
            if pattern.search(sent):
                # Skip if sentence already has HTML link remnant
                if "<a " in sent.lower() or "href=" in sent.lower():
                    continue
                matches.append(sent.strip())

        return matches[:3]

    # ══════════════════════════════════════════════════════════════════
    #  6. URL Identity + Layer 4: Duplicate Link Guard
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def _cms_base(ws) -> str:
        """CMS API base when this site is served by the headless CMS, else "".

        The CMS URL is stored in nextjs_api_url — the app reuses those columns
        for the cms_headless platform (see cms_headless_service).
        """
        if (getattr(ws, "platform_type", "") or "") != "cms_headless":
            return ""
        return (getattr(ws, "nextjs_api_url", None) or "").strip()

    @staticmethod
    def _match_post(posts: list[dict], url: Optional[str]) -> Optional[dict]:
        """Find the post a URL refers to, in whichever form the URL arrives.

        The same article shows up as a CMS permalink, a public URL and a
        legacy indexed URL; plain string equality matched none of them, which
        is why the category layer and self-exclusion silently did nothing.
        """
        if not url or not posts:
            return None
        norm = normalize_url(url)
        for post in posts:
            if normalize_url(post.get("url", "")) == norm:
                return post
            if normalize_url(post.get("wp_link", "")) == norm:
                return post
        slug = extract_slug(url)
        if slug:
            for post in posts:
                if post.get("slug") == slug:
                    return post
        return None

    @staticmethod
    def _target_variants(*urls: Optional[str]) -> set[str]:
        """Normalized set of every known spelling of one target URL."""
        return {normalize_url(u) for u in urls if u}

    @staticmethod
    def _soft_404_probe_url(url: str) -> str:
        """A sibling URL that cannot exist, used as a negative control."""
        parsed = urlparse(url)
        path = parsed.path.rstrip("/")
        parent = path.rsplit("/", 1)[0] if "/" in path else ""
        token = uuid.uuid4().hex[:12]
        return f"{parsed.scheme}://{parsed.netloc}{parent}/genseo-soft404-probe-{token}"

    async def _path_soft_404s(self, url: str, client: httpx.AsyncClient) -> bool:
        """True when this path prefix answers 200 to a URL that cannot exist.

        matbao.in serves its SPA shell for every /articles/<anything>, so a
        200 there proves nothing. Without this control probe the liveness
        check would happily "verify" a target that is really a 404 page.
        """
        alive, _code = await check_url_alive(self._soft_404_probe_url(url), client)
        return alive

    async def _resolve_target_url(
        self,
        raw_target: str,
        posts: list[dict],
        public_url_pattern: Optional[str],
    ) -> tuple[Optional[str], str]:
        """Return (a URL worth linking to, note), or (None, reason).

        Two asymmetries are deliberate:

        * WordPress outranks HTTP. A slug that matches a published post is
          proof the article exists; an HTTP 200 is not, because matbao.in
          answers 200 for every /articles/<anything> (see _path_soft_404s).
        * Only 404/410 refuse a target. A 403 or a timeout means we could not
          look, and refusing on that would break any site behind a
          bot-protecting edge.
        """
        if not is_http_url(raw_target):
            return None, f"URL đích không hợp lệ: '{(raw_target or '')[:120]}'"

        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            # 1. WordPress knows this slug → its public URL is the answer.
            post = self._match_post(posts, raw_target)
            if post and post.get("url"):
                candidate = post["url"]
                ok, code = await check_url_alive(candidate, client)
                same = normalize_url(candidate) == normalize_url(raw_target)
                if ok:
                    return candidate, "" if same else f"đã chuyển đích sang URL công khai {candidate}"
                if not is_definitely_missing(code):
                    # Could not verify, but WordPress has the article.
                    logger.warning(
                        "Không xác minh được %s (HTTP %s) — vẫn dùng vì WordPress có bài này",
                        candidate, code or "lỗi kết nối",
                    )
                    return candidate, "" if same else f"đã chuyển đích sang URL công khai {candidate}"

            # 2. Not a known article (landing page, chuyên mục…) → trust HTTP,
            #    but only after the negative control says HTTP can be trusted.
            alive, code = await check_url_alive(raw_target, client)
            if alive:
                if not post and await self._path_soft_404s(raw_target, client):
                    return None, (
                        f"Không xác minh được URL đích tồn tại: {raw_target} — "
                        "site trả HTTP 200 cho cả URL không tồn tại (soft 404), "
                        "và không có bài viết WordPress nào khớp slug này."
                    )
                return raw_target, ""

            # 3. Last resort: the CMS permalink.
            if post and post.get("wp_link"):
                ok, _code = await check_url_alive(post["wp_link"], client)
                if ok:
                    return post["wp_link"], f"dùng permalink CMS {post['wp_link']}"

            # 4. Nothing worked. Refuse only when the page is provably gone.
            if not is_definitely_missing(code):
                logger.warning(
                    "Không kiểm tra được URL đích %s (HTTP %s) — vẫn quét",
                    raw_target, code or "lỗi kết nối",
                )
                return raw_target, ""

        slug = extract_slug(raw_target)
        if public_url_pattern:
            # The mapping is configured and still nothing matched, so the
            # article is simply not in the content source any more. Telling
            # the user to go and fill in a field they already filled sent
            # them looking in the wrong place.
            tail = (
                f"Không có bài viết nào khớp slug '{slug}' trong nguồn nội dung — "
                "trang này nhiều khả năng đã bị xoá khi đổi cấu trúc site. "
                "Cần khôi phục bài hoặc đặt redirect 301 sang trang thay thế."
            )
        else:
            tail = (
                "Nếu site đã đổi cấu trúc URL, hãy điền 'Mẫu URL công khai' trong "
                "cấu hình workspace (VD: https://matbao.in/articles/{slug}) rồi quét lại."
            )
        return None, f"URL đích không còn tồn tại (HTTP {code}): {raw_target}. {tail}"

    async def _verify_apply_target(
        self,
        target_url: Optional[str],
        public_url_pattern: Optional[str],
        site_url: Optional[str] = None,
        auth: Optional[tuple] = None,
        exists_check=None,
        source_label: str = "",
    ) -> tuple[Optional[str], str]:
        """Re-check a stored target right before it is written into an article.

        Rows can sit in the queue for days, and rows created before this
        validation existed may still carry a keyword or a dead URL.

        ``exists_check`` is an async ``(slug) -> bool`` that asks the system
        which actually owns the articles whether this one exists. It is not
        optional in practice: matbao.in answers HTTP 200 for every
        /articles/<anything>, so on that site a 200 proves nothing and the CMS
        (or WordPress) is the only real evidence. Without it this method
        refused every target on a soft-404 site, valid ones included.
        """
        if not is_http_url(target_url):
            return None, (
                f"❌ Đích không phải URL hợp lệ ('{(target_url or '')[:80]}') — "
                "hãy quét lại để tạo cơ hội mới"
            )

        if exists_check is None and site_url and auth:
            source_label = source_label or "WordPress"

            async def exists_check(slug: str) -> bool:   # noqa: F811
                return bool(await self._find_wp_post_id(site_url, slug, auth))

        code = 0
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            alive, code = await check_url_alive(target_url, client)
            trustworthy = alive and not await self._path_soft_404s(target_url, client)
            if trustworthy:
                return target_url, ""

            slug = extract_slug(target_url)
            exists = False
            evidence = "không có nguồn xác minh nào được cấu hình"
            if exists_check and slug:
                label = source_label or "hệ thống nội dung"
                try:
                    exists = bool(await exists_check(slug))
                    evidence = (
                        f"{label} có bài '{slug}'" if exists
                        else f"{label} KHÔNG có bài nào slug '{slug}'"
                    )
                except Exception as exc:
                    logger.warning("Kiểm tra bài tồn tại thất bại cho %s: %s", slug, exc)
                    evidence = f"không hỏi được {label}: {exc}"

            if exists:
                mapped = build_public_url(public_url_pattern, slug)
                if mapped and normalize_url(mapped) != normalize_url(target_url):
                    ok, _code = await check_url_alive(mapped, client)
                    if ok:
                        return mapped, f"đã đổi đích sang {mapped}"
                # The owning system says the article is there; a 200 we cannot
                # trust, or a transient failure, must not block the insert.
                if alive or not is_definitely_missing(code):
                    return target_url, ""

        return None, (
            f"❌ Chưa chèn — URL đích không dùng được (HTTP {code or 'lỗi kết nối'}): "
            f"{target_url} · đã kiểm: {evidence}. "
            "Chèn link hỏng vào bài viết sẽ hại SEO."
        )

    @staticmethod
    def _wp_permission_hint(status_code: int) -> str:
        """Turn a bare WordPress status code into something actionable.

        WordPress answers 401 when nobody is logged in and 403 when the
        account *is* authenticated but lacks the capability, so a 403 means
        the credentials are fine and the role is the problem — not obvious
        from the number on its own.
        """
        if status_code == 403:
            return (
                " — tài khoản WordPress đăng nhập được nhưng KHÔNG có quyền sửa bài. "
                "Cần role Editor/Administrator, hoặc plugin bảo mật đang chặn ghi qua REST."
            )
        if status_code == 401:
            return " — sai WP Username hoặc Application Password (chưa đăng nhập được)."
        return ""

    @staticmethod
    def _dedupe_pending(db, workspace_id: int) -> int:
        """Drop duplicate PENDING suggestions, keeping the best-scoring one.

        Only pending rows: an approved, applied or rejected row records a
        decision someone made, and a copy of it is not noise to be discarded.
        """
        try:
            rows = (
                db.query(InternalLinkOpportunity)
                .filter(
                    InternalLinkOpportunity.workspace_id == workspace_id,
                    InternalLinkOpportunity.status == "pending",
                )
                .order_by(
                    InternalLinkOpportunity.relevance_score.desc(),
                    InternalLinkOpportunity.id.asc(),
                )
                .all()
            )
            seen: set = set()
            removed = 0
            for row in rows:
                key = (normalize_url(row.target_url), normalize_url(row.source_url))
                if key in seen:
                    db.delete(row)
                    removed += 1
                else:
                    seen.add(key)
            if removed:
                db.commit()
                logger.info("🧹 Removed %d duplicate pending opportunities (ws=%d)", removed, workspace_id)
            return removed
        except Exception as exc:
            logger.warning("Dedupe failed for workspace %s: %s", workspace_id, exc)
            try:
                db.rollback()
            except Exception:
                pass
            return 0

    @staticmethod
    def _repoint_stale_opportunities(db, workspace_id: int, old_url: str, new_url: str) -> int:
        """Move not-yet-applied rows off a dead target onto the working one.

        Rows stored before the site moved still carry the 404 URL, so the
        dashboard would keep offering dead links until every target was
        re-scanned. Applied rows are left untouched: their href is already
        inside a published article and rewriting the record would misreport
        what was actually inserted.
        """
        try:
            rows = (
                db.query(InternalLinkOpportunity)
                .filter(
                    InternalLinkOpportunity.workspace_id == workspace_id,
                    InternalLinkOpportunity.target_url == old_url,
                    InternalLinkOpportunity.status.in_(["pending", "approved"]),
                )
                .all()
            )
            for row in rows:
                row.target_url = new_url
            if rows:
                db.commit()
                logger.info(
                    "🔁 Repointed %d internal-link rows: %s → %s",
                    len(rows), old_url, new_url,
                )
            return len(rows)
        except Exception as exc:
            logger.warning("Repointing stale opportunities failed: %s", exc)
            try:
                db.rollback()
            except Exception:
                pass
            return 0

    @staticmethod
    def _has_existing_link(source, target_urls) -> bool:
        """Layer 4: does the source post already link to this target?

        ``source`` is either raw HTML or an already-extracted list of hrefs —
        the CMS corpus keeps only the hrefs, because holding 660 articles of
        HTML in memory would cost hundreds of MB.

        ``target_urls`` is the set of normalized spellings of one target (see
        _target_variants); comparing against a single raw string missed every
        link written in a different form and let duplicates through.
        """
        if not source or not target_urls:
            return False

        if isinstance(target_urls, str):
            target_urls = {normalize_url(target_urls)}

        hrefs = source if isinstance(source, (list, tuple, set)) else extract_hrefs(source)
        for href in hrefs:
            if normalize_url(href) in target_urls:
                return True

        return False

    # ══════════════════════════════════════════════════════════════════
    #  7. Approve & Apply — 1-click WordPress Link Insertion
    # ══════════════════════════════════════════════════════════════════

    async def _apply_via_cms(self, db, opp, ws) -> dict:
        """Insert the link into the headless CMS article that the site renders.

        Mirrors the WordPress path: verify the target still resolves, re-fetch
        the article body fresh (never write back a cached copy), run the
        anti-spam checks, then PATCH only the `content` field.
        """
        from app.services.cms_link_source import (
            extract_hrefs,
            fetch_cms_article,
            update_cms_article_content,
        )

        cms_base = self._cms_base(ws)
        api_key = getattr(ws, "nextjs_api_key", None)
        public_url_pattern = getattr(ws, "public_url_pattern", None)

        def _fail(note: str) -> dict:
            opp.apply_note = note
            db.commit()
            return {"success": False, "error": note, "apply_note": note}

        if not ws.cms_username or not ws.cms_password:
            return _fail(
                "❌ Chưa cấu hình tài khoản CMS (email + mật khẩu) trong workspace — "
                "không ghi được vào bài viết."
            )

        # ── Step 0: the target must still resolve ──
        async def _cms_has(slug: str) -> bool:
            return bool((await fetch_cms_article(cms_base, slug, api_key)).get("success"))

        verified_target, target_note = await self._verify_apply_target(
            opp.target_url, public_url_pattern,
            exists_check=_cms_has, source_label="CMS",
        )
        if not verified_target:
            return _fail(target_note)
        if verified_target != opp.target_url:
            logger.info("🔀 Apply target %s → %s", opp.target_url, verified_target)
            opp.target_url = verified_target

        # ── Step 1: re-fetch the source article, by slug ──
        slug = opp.source_slug or extract_slug(opp.source_url)
        if not slug:
            return _fail("❌ Không xác định được bài nguồn trên CMS (thiếu slug)")

        res = await fetch_cms_article(cms_base, slug, api_key)
        if not res.get("success"):
            return _fail(f"❌ Không đọc được bài nguồn trên CMS: {res.get('error')}")

        article = res["article"]
        article_id = article.get("_id")
        if opp.cms_post_id and opp.cms_post_id != article_id:
            raise HTTPException(409, "cms_source_changed")
        html_content = article.get("content") or ""
        if not html_content:
            return _fail("❌ Nội dung bài nguồn rỗng — dừng để tránh ghi đè bài bằng nội dung trống")

        # ── Step 2: anti-spam ──
        target_slug = extract_slug(opp.target_url)
        mapped_target = build_public_url(public_url_pattern, target_slug)
        target_variants = self._target_variants(opp.target_url, mapped_target)
        internal_hosts = {
            host.lower()
            for host in (
                urlparse(opp.target_url).hostname,
                urlparse(mapped_target).hostname if mapped_target else None,
                urlparse(ws.site_url or "").hostname,
            )
            if host
        }
        spam_note = self._check_anti_spam(
            html_content, opp, target_variants, internal_hosts
        )
        if spam_note:
            return _fail(spam_note)

        # ── Step 3: insert ──
        new_content = self._insert_link_into_content(
            html_content, opp.anchor_text or opp.target_keyword, opp.target_url
        )
        if new_content == html_content:
            return _fail("⚠️ Không tìm thấy vị trí phù hợp để chèn link trong bài viết")

        # ── Step 4: write ──
        upd = await update_cms_article_content(
            cms_base, ws.cms_username, ws.cms_password, article_id, new_content,
            db=db, workspace_id=opp.workspace_id, source_slug=slug, expected_content=html_content
        )
        if not upd.get("success"):
            return _fail(f"❌ Lỗi cập nhật CMS: {upd.get('error')}")

        now = datetime.now(timezone.utc)
        note = f'✅ Đã chèn link vào CMS — anchor: "{opp.anchor_text}" → {opp.target_url}'
        opp.status = "applied"
        opp.approved_at = now
        opp.applied_at = now
        opp.cms_post_id = article_id
        opp.source_slug = slug
        opp.apply_note = note
        db.commit()
        logger.info("✅ CMS link applied: %s → %s (%s)", opp.source_url, opp.target_url, article_id)
        return {"success": True, "id": opp.id, "apply_note": note, "status": "applied"}

    async def approve_and_apply(self, opp_id: int, *, workspace_id=None) -> dict:
        """
        1-click: Approve the opportunity AND insert the link into WordPress.
        Performs anti-spam checks before insertion.
        Returns result with apply_note explaining what happened.
        """
        import asyncio

        db = SessionLocal()
        try:
            opp = db.query(InternalLinkOpportunity).filter(
                InternalLinkOpportunity.id == opp_id
            ).first()
            if not opp:
                return {"success": False, "error": "Opportunity not found"}

            if workspace_id is None or opp.workspace_id != workspace_id:
                raise HTTPException(404, "Opportunity not found")

            if opp.status == "applied":
                return {"success": False, "error": "Đã áp dụng rồi", "apply_note": opp.apply_note}

            ws = db.query(Workspace).filter(Workspace.id == opp.workspace_id).first()
            if not ws:
                return {"success": False, "error": "Workspace not found"}

            check = publication_check(db, opp.workspace_id)
            check()

            # A site served by the headless CMS takes a different write path:
            # inserting into WordPress would change nothing a reader can see.
            if self._cms_base(ws):
                return await self._apply_via_cms(db, opp, ws)

            if (getattr(ws, "platform_type", "") or "") == "cms_headless":
                # Falling through to WordPress here would "succeed" against a
                # system the website no longer reads from — the link would
                # never appear. Refuse and say what is missing.
                note = (
                    "❌ Chưa chèn — workspace chạy CMS headless nhưng chưa điền "
                    "'CMS API Base URL'. Ghi vào WordPress sẽ KHÔNG hiện trên website "
                    "vì site đang lấy bài từ CMS."
                )
                opp.apply_note = note
                db.commit()
                return {"success": False, "error": note, "apply_note": note}

            if not ws.wp_username or not ws.wp_app_password:
                note = "❌ Workspace chưa cấu hình WordPress credentials"
                opp.apply_note = note
                db.commit()
                return {"success": False, "error": note, "apply_note": note}

            wp_base = (getattr(ws, "wp_api_url", None) or ws.site_url).rstrip("/")
            auth = (ws.wp_username, ws.wp_app_password.replace(" ", ""))
            public_url_pattern = getattr(ws, "public_url_pattern", None)

            # ── Step 0: The target must still resolve ──
            # This is the last gate before writing into a published article.
            # A link-building feature that injects a 404 hurts the site it is
            # meant to help, so a dead target stops here.
            verified_target, target_note = await self._verify_apply_target(
                opp.target_url, public_url_pattern, wp_base, auth
            )
            if not verified_target:
                opp.apply_note = target_note
                db.commit()
                return {"success": False, "error": target_note, "apply_note": target_note}
            if verified_target != opp.target_url:
                logger.info("🔀 Apply target %s → %s", opp.target_url, verified_target)
                opp.target_url = verified_target

            # ── Step 1: Get the WordPress post ──
            post_id = opp.wp_post_id
            if not post_id:
                # Try to find post by URL slug
                post_id = await self._find_wp_post_id(wp_base, opp.source_url, auth)
                if not post_id:
                    note = "❌ Không tìm thấy bài viết trên WordPress (post ID missing)"
                    opp.apply_note = note
                    db.commit()
                    return {"success": False, "error": note, "apply_note": note}

            # ── Step 2: Fetch the RAW post content ──
            # context=edit is the only place WordPress exposes the stored
            # markup. The previous code silently fell back to
            # content.rendered when that call failed and then wrote it back,
            # which replaces Gutenberg block comments and shortcodes with
            # their rendered output — a destructive edit. Now it stops.
            async with httpx.AsyncClient(timeout=30) as client:
                raw_resp = await client.get(
                    f"{wp_base}/wp-json/wp/v2/posts/{post_id}",
                    params={"context": "edit", "_fields": "id,content"},
                    auth=auth,
                )
                if raw_resp.status_code != 200:
                    note = (
                        f"❌ Không đọc được nội dung gốc bài viết "
                        f"(HTTP {raw_resp.status_code}){self._wp_permission_hint(raw_resp.status_code)}"
                    )
                    opp.apply_note = note
                    db.commit()
                    return {"success": False, "error": note, "apply_note": note}

                html_content = (raw_resp.json().get("content") or {}).get("raw", "")

            if not html_content:
                note = "❌ Nội dung gốc bài viết rỗng — dừng để tránh ghi đè bài bằng nội dung trống"
                opp.apply_note = note
                db.commit()
                return {"success": False, "error": note, "apply_note": note}

            # ── Step 3: Anti-spam checks ──
            target_slug = extract_slug(opp.target_url)
            mapped_target = build_public_url(public_url_pattern, target_slug)
            target_variants = self._target_variants(
                opp.target_url,
                mapped_target,
                f"{wp_base}/{target_slug}/" if target_slug else None,
            )
            internal_hosts = {
                host.lower()
                for host in (
                    urlparse(opp.target_url).hostname,
                    urlparse(mapped_target).hostname if mapped_target else None,
                    urlparse(wp_base).hostname,
                )
                if host
            }
            spam_note = self._check_anti_spam(
                html_content, opp, target_variants, internal_hosts
            )
            if spam_note:
                opp.apply_note = spam_note
                db.commit()
                return {"success": False, "error": spam_note, "apply_note": spam_note}

            # ── Step 4: Insert the link ──
            new_content = self._insert_link_into_content(
                html_content, opp.anchor_text or opp.target_keyword, opp.target_url
            )

            if new_content == html_content:
                note = "⚠️ Không tìm thấy vị trí phù hợp để chèn link trong bài viết"
                opp.apply_note = note
                db.commit()
                return {"success": False, "error": note, "apply_note": note}

            # ── Step 5: Update WordPress post ──
            async with httpx.AsyncClient(timeout=30) as client:
                await asyncio.sleep(WP_RATE_LIMIT)  # Rate limit
                current = await client.get(
                    f"{wp_base}/wp-json/wp/v2/posts/{post_id}",
                    params={"context": "edit", "_fields": "id,content"}, auth=auth,
                )
                if current.status_code != 200 or current.json().get("id") != post_id or (current.json().get("content") or {}).get("raw") != html_content:
                    raise HTTPException(409, "cms_source_changed")
                check()
                put_resp = await client.post(
                    f"{wp_base}/wp-json/wp/v2/posts/{post_id}",
                    json={"content": new_content},
                    auth=auth,
                )
                if put_resp.status_code not in (200, 201):
                    note = (
                        f"❌ Lỗi cập nhật WordPress (HTTP {put_resp.status_code})"
                        f"{self._wp_permission_hint(put_resp.status_code)}"
                    )
                    opp.apply_note = note
                    db.commit()
                    return {"success": False, "error": note, "apply_note": note}

                saved = await client.get(
                    f"{wp_base}/wp-json/wp/v2/posts/{post_id}",
                    params={"context": "edit", "_fields": "id,content"}, auth=auth,
                )
                if saved.status_code != 200 or saved.json().get("id") != post_id or (saved.json().get("content") or {}).get("raw") != new_content:
                    return {"success": False, "error": "cms_write_unverified"}

            # ── Step 6: Mark as applied ──
            now = datetime.now(timezone.utc)
            note = f"✅ Đã chèn link thành công — anchor: \"{opp.anchor_text}\" → {opp.target_url}"
            opp.status = "applied"
            opp.approved_at = now
            opp.applied_at = now
            opp.wp_post_id = post_id
            opp.apply_note = note
            db.commit()

            logger.info("✅ Link applied: %s → %s (post #%d)", opp.source_url, opp.target_url, post_id)
            return {"success": True, "id": opp_id, "apply_note": note, "status": "applied"}

        except HTTPException:
            db.rollback()
            raise
        except Exception as exc:
            db.rollback()
            logger.error("Internal link apply failed opp=%d type=%s", opp_id, type(exc).__name__)
            note = "cms_write_unverified"
            try:
                opp.apply_note = note
                db.commit()
            except Exception:
                pass
            return {"success": False, "error": note, "apply_note": note}
        finally:
            db.close()

    # ══════════════════════════════════════════════════════════════════
    #  8. Anti-Spam Validator
    # ══════════════════════════════════════════════════════════════════

    def _check_anti_spam(
        self,
        html_content: str,
        opp,
        target_variants: set,
        internal_hosts: set,
    ) -> Optional[str]:
        """
        Run anti-spam checks. Returns a warning note if blocked, None if OK.
        """
        # Check 1: Duplicate link — across every spelling of the target
        if self._has_existing_link(html_content, target_variants):
            return f"⚠️ Bài viết đã có link đến {opp.target_url} rồi — bỏ qua để tránh trùng"

        # Check 2: How many internal links does this post already carry?
        # Counting by the target's hostname alone missed everything on a
        # headless site, where content links the CMS host or uses relative
        # paths — so the cap below never actually applied.
        hrefs = re.findall(r'href=["\']([^"\']+)["\']', html_content, re.IGNORECASE)
        internal_links = []
        for href in hrefs:
            candidate = href.strip()
            if candidate.startswith("/") and not candidate.startswith("//"):
                internal_links.append(candidate)      # site-relative link
                continue
            host = (urlparse(candidate).hostname or "").lower()
            if host and host in internal_hosts:
                internal_links.append(candidate)

        if len(internal_links) > 20:
            return f"⚠️ Bài viết đã có {len(internal_links)} internal links — quá nhiều, bỏ qua"

        # Check 3: Count recently applied links (from DB) for this source
        db = SessionLocal()
        try:
            recent_applied = (
                db.query(InternalLinkOpportunity)
                .filter(
                    InternalLinkOpportunity.workspace_id == opp.workspace_id,
                    InternalLinkOpportunity.source_url == opp.source_url,
                    InternalLinkOpportunity.status == "applied",
                )
                .count()
            )
            if recent_applied >= MAX_LINKS_PER_POST:
                return (
                    f"⚠️ Bài viết này đã được chèn {recent_applied} link mới "
                    f"(tối đa {MAX_LINKS_PER_POST}) — bỏ qua để tránh spam"
                )
        finally:
            db.close()

        return None  # All checks passed

    # ══════════════════════════════════════════════════════════════════
    #  9. Link Insertion Engine
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def _insert_link_into_content(html: str, anchor_text: str, target_url: str) -> str:
        """
        Find the FIRST occurrence of anchor_text in the HTML content
        (outside of existing links and headings) and wrap it with <a> tag.
        """
        if not anchor_text or not html:
            return html

        # Build pattern: match anchor text NOT already inside <a> or <h> tags
        # Simple approach: find first plain-text occurrence
        escaped = re.escape(anchor_text)
        pattern = re.compile(
            r'(?<!</a>)(?<!href=["\'])(?<![<>/])\b(' + escaped + r')\b',
            re.IGNORECASE | re.UNICODE,
        )

        # Only replace the FIRST occurrence
        replacement = f'<a href="{target_url}" title="{anchor_text}">{anchor_text}</a>'

        new_html, count = pattern.subn(replacement, html, count=1)

        if count == 0:
            # Fallback: simple string replacement for first occurrence
            idx = html.lower().find(anchor_text.lower())
            if idx >= 0:
                # Check we're not inside a tag
                before = html[:idx]
                # Simple heuristic: count open < vs > before this position
                if before.count("<") <= before.count(">") + 1:
                    original = html[idx:idx + len(anchor_text)]
                    new_html = (
                        html[:idx]
                        + f'<a href="{target_url}" title="{anchor_text}">{original}</a>'
                        + html[idx + len(anchor_text):]
                    )

        return new_html

    # ══════════════════════════════════════════════════════════════════
    #  10. Helper: Find WordPress Post ID by URL
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    async def _find_wp_post_id(site_url: str, post_url: str, auth: tuple) -> Optional[int]:
        """Find WordPress post ID from its URL — or from a bare slug."""
        slug = extract_slug(post_url) if "/" in (post_url or "") else (post_url or "").strip()

        if not slug:
            return None

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    f"{site_url}/wp-json/wp/v2/posts",
                    params={"slug": slug, "_fields": "id"},
                    auth=auth,
                )
                if resp.status_code == 200:
                    posts = resp.json()
                    if posts:
                        return posts[0]["id"]
        except Exception as e:
            logger.warning("WP post lookup failed for %s: %s", slug, e)

        return None

    # ══════════════════════════════════════════════════════════════════
    #  11. CRUD Operations (for dashboard)
    # ══════════════════════════════════════════════════════════════════

    async def get_opportunities(
        self,
        workspace_id: int,
        status: Optional[str] = None,
        page: int = 1,
        per_page: int = 20,
    ) -> dict:
        """Fetch opportunities for the dashboard."""
        db = SessionLocal()
        try:
            query = (
                db.query(InternalLinkOpportunity)
                .filter(InternalLinkOpportunity.workspace_id == workspace_id)
            )
            if status:
                query = query.filter(InternalLinkOpportunity.status == status)

            total = query.count()
            total_pages = max(1, (total + per_page - 1) // per_page)

            records = (
                query.order_by(InternalLinkOpportunity.relevance_score.desc())
                .offset((page - 1) * per_page)
                .limit(per_page)
                .all()
            )

            # Summary counts
            all_items = (
                db.query(InternalLinkOpportunity)
                .filter(InternalLinkOpportunity.workspace_id == workspace_id)
                .all()
            )
            summary = {
                "pending": sum(1 for i in all_items if i.status == "pending"),
                "approved": sum(1 for i in all_items if i.status == "approved"),
                "applied": sum(1 for i in all_items if i.status == "applied"),
                "rejected": sum(1 for i in all_items if i.status == "rejected"),
                "total": len(all_items),
            }

            return {
                "success": True,
                "opportunities": [r.to_dict() for r in records],
                "summary": summary,
                "pagination": {"page": page, "total": total, "total_pages": total_pages},
            }
        finally:
            db.close()

    async def update_status(self, opp_id: int, new_status: str) -> dict:
        """Update status of an opportunity (approve, reject, apply)."""
        if new_status not in {"pending", "approved", "rejected"}:
            raise HTTPException(409, "Use approve-apply")
        db = SessionLocal()
        try:
            opp = db.query(InternalLinkOpportunity).filter(
                InternalLinkOpportunity.id == opp_id
            ).first()
            if not opp:
                return {"success": False, "error": "Not found"}

            opp.status = new_status
            if new_status == "approved":
                opp.approved_at = datetime.now(timezone.utc)
            elif new_status == "applied":
                opp.applied_at = datetime.now(timezone.utc)

            db.commit()
            return {"success": True, "id": opp_id, "status": new_status}
        finally:
            db.close()


# ── Module-level singleton ────────────────────────────────────────────
link_discovery = InternalLinkDiscovery()
