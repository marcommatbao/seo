"""
GenSeo AI — GSC Command Center Service  ★  Module 15
======================================================
Part 1: Multi-Account OAuth Manager
Part 2: GSC Data Service (Keywords, Performance, Coverage)
Part 3: Content Decay Detector
Part 4: URL Submit & Indexing Actions
Part 5: Unified Dashboard — All Sites in 1 View
Part 6: Celery Tasks — Auto scan 24/7
Part 7: Gemini Analysis — Auto đề xuất fix
"""

from __future__ import annotations

import logging
import random
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
# Part 1 + 2: GSC Data Service
# ═══════════════════════════════════════════════════════════════

class GSCDataService:
    """Fetch and cache GSC data — keywords, performance, coverage."""

    @staticmethod
    async def get_keyword_rankings(workspace_id: int, db) -> dict:
        return await GSCDataService.get_keyword_rankings_live(workspace_id, db)

    @staticmethod
    async def get_performance_snapshot(workspace_id: int, db) -> dict:
        return await GSCDataService.get_performance_snapshot_live(workspace_id, db)

    # ── Live API methods (real GSC data) ──────────────────────────

    @staticmethod
    async def get_keyword_rankings_live(workspace_id: int, db) -> dict:
        """Fetch real keyword data from Google Search Console API."""
        from app.integrations.gsc_client import get_search_analytics, list_sites
        from app.models.gsc_command_center import GSCAccount, KeywordSnapshot

        # Find the site URL for this workspace
        account = db.query(GSCAccount).filter(
            GSCAccount.workspace_id == workspace_id,
            GSCAccount.is_active == True,
        ).first()

        site_url = account.site_url if account else None
        if not site_url:
            # No GSCAccount row pinning this workspace to a specific property —
            # match by domain against the connected GSC account's OWN site list
            # instead of blindly grabbing sites[0] (a completely unrelated
            # property if this account has multiple verified sites).
            from app.models.workspace import Workspace
            from app.integrations.gsc_client import _property_candidates
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            sites = await list_sites(workspace_id)
            if ws and ws.site_url:
                candidates = set(_property_candidates(ws.site_url))
                site_url = next((s["site_url"] for s in sites if s["site_url"] in candidates), None)

        if not site_url:
            return {"error": "No site configured. Connect a site first.", "keywords": []}

        data = await get_search_analytics(site_url, days=28, row_limit=100, workspace_id=workspace_id)
        if "error" in data:
            return data

        # Save to DB for caching
        for kw in data.get("keywords", [])[:50]:
            snap = KeywordSnapshot(
                workspace_id=workspace_id,
                keyword=kw["keyword"], url=kw["url"],
                clicks=kw["clicks"], impressions=kw["impressions"],
                ctr=kw["ctr"], position=kw["position"],
                position_delta=kw.get("position_delta", 0),
                clicks_delta_pct=kw.get("clicks_delta_pct", 0),
            )
            db.add(snap)
        db.commit()

        return data

    @staticmethod
    async def get_performance_snapshot_live(workspace_id: int, db) -> dict:
        """Fetch real performance data from GSC API and store snapshot."""
        from app.integrations.gsc_client import get_performance_summary, list_sites
        from app.models.gsc_command_center import GSCAccount, GSCSnapshot

        account = db.query(GSCAccount).filter(
            GSCAccount.workspace_id == workspace_id,
            GSCAccount.is_active == True,
        ).first()

        site_url = account.site_url if account else None
        if not site_url:
            # No GSCAccount row pinning this workspace to a specific property —
            # match by domain against the connected GSC account's OWN site list
            # instead of blindly grabbing sites[0] (a completely unrelated
            # property if this account has multiple verified sites).
            from app.models.workspace import Workspace
            from app.integrations.gsc_client import _property_candidates
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            sites = await list_sites(workspace_id)
            if ws and ws.site_url:
                candidates = set(_property_candidates(ws.site_url))
                site_url = next((s["site_url"] for s in sites if s["site_url"] in candidates), None)

        if not site_url:
            return {"error": "No site configured"}

        data = await get_performance_summary(site_url, days=28, workspace_id=workspace_id)
        if "error" in data:
            return data

        # Save snapshot
        snap = GSCSnapshot(
            workspace_id=workspace_id,
            total_clicks=data.get("total_clicks", 0),
            total_impressions=data.get("total_impressions", 0),
            avg_ctr=data.get("avg_ctr", 0),
            avg_position=data.get("avg_position", 0),
            top_keywords=data.get("top_keywords", []),
            top_pages=data.get("top_pages", []),
            health_status="healthy",
        )
        db.add(snap)
        db.commit()
        db.refresh(snap)

        return data


# ═══════════════════════════════════════════════════════════════
# Part 3: Content Decay Detector
# ═══════════════════════════════════════════════════════════════

class ContentDecayService:
    """Detect content losing rankings/traffic — decay score algorithm."""

    PAGE_DECAY_THRESHOLDS = {
        "blog":     {"critical": -40, "high": -25, "medium": -15, "min_clicks": 20, "compare_days": 28},
        "service":  {"critical": -30, "high": -20, "medium": -10, "min_clicks": 50, "compare_days": 28},
        "product":  {"critical": -35, "high": -20, "medium": -10, "min_clicks": 30, "compare_days": 28},
        "landing":  {"critical": -50, "high": -35, "medium": -20, "min_clicks": 100, "compare_days": 365},
        "tool":     {"critical": -45, "high": -30, "medium": -15, "min_clicks": 10, "compare_days": 28},
        "homepage": {"critical": -20,  "high": -10,  "medium": -5, "min_clicks": 500, "compare_days": 28},
    }

    @staticmethod
    def detect_page_type(url: str) -> str:
        import re
        patterns = {
            "blog":     r"/(blog|wiki|tin-tuc|huong-dan|kien-thuc)/",
            "service":  r"/(hosting|vps|email|ssl|may-chu|dich-vu)/",
            "product":  r"/(ten-mien|domain|dang-ky-ten-mien)/",
            "landing":  r"/(khuyen-mai|sale|uu-dai|giam-gia)/",
            "tool":     r"/(kiem-tra-|check-|lookup|app)/",
        }
        for page_type, pattern in patterns.items():
            if re.search(pattern, url):
                return page_type
        return "other"

    @staticmethod
    async def detect_decay(workspace_id: int, site_url: str, db) -> dict:
        from app.models.gsc_command_center import ContentDecay
        from app.integrations.gsc_client import get_search_analytics, load_credentials

        creds = load_credentials(workspace_id)
        if not creds:
             return {"error": "GSC not connected"}
             
        data = await get_search_analytics(site_url, days=28, workspace_id=workspace_id, row_limit=5000)
        keywords = data.get("keywords", [])
        
        page_stats = {}
        for kw in keywords:
            url = kw["url"]
            if url not in page_stats:
                page_stats[url] = {"url": url, "keyword": kw["keyword"], "clicks": 0, "impressions": 0, "sum_position": 0, "prev_clicks": 0, "prev_sum_position": 0}
            
            page_stats[url]["clicks"] += kw["clicks"]
            page_stats[url]["impressions"] += kw["impressions"]
            page_stats[url]["sum_position"] += (kw["position"] * kw["impressions"])
            
            current_clicks = kw["clicks"]
            if kw["clicks_delta_pct"] != 0 and current_clicks > 0:
                prev_click = current_clicks / (1 + kw["clicks_delta_pct"]/100)
            elif kw["clicks_delta_pct"] == 0 and current_clicks > 0:
                prev_click = current_clicks
            else:
                prev_click = 0
            page_stats[url]["prev_clicks"] += prev_click
            
            prev_pos = kw["position"] + kw["position_delta"]
            page_stats[url]["prev_sum_position"] += (prev_pos * kw["impressions"])

        decaying_articles = []
        for stat in page_stats.values():
            url = stat["url"]
            clicks = stat["clicks"]
            prev_clicks = stat["prev_clicks"]
            
            page_type = ContentDecayService.detect_page_type(url)
            thresholds = ContentDecayService.PAGE_DECAY_THRESHOLDS.get(page_type, ContentDecayService.PAGE_DECAY_THRESHOLDS["blog"])
            
            if prev_clicks < thresholds["min_clicks"]:
                continue
                
            clicks_change = ((clicks - prev_clicks) / prev_clicks * 100) if prev_clicks > 0 else 0
            
            avg_pos = stat["sum_position"] / stat["impressions"] if stat["impressions"] > 0 else 0
            prev_avg_pos = stat["prev_sum_position"] / stat["impressions"] if stat["impressions"] > 0 else 0
            pos_change = avg_pos - prev_avg_pos
            
            if clicks_change <= thresholds["critical"]:
                severity = "critical"
            elif clicks_change <= thresholds["high"]:
                severity = "high"
            elif clicks_change <= thresholds["medium"]:
                severity = "medium"
            else:
                continue

            max_drop = abs(thresholds["critical"])
            score = min(abs(clicks_change) / max_drop * 100, 100)
            action = ContentDecayService.get_decay_action(page_type, clicks_change, pos_change, url)
            
            decay = db.query(ContentDecay).filter(ContentDecay.workspace_id == workspace_id, ContentDecay.url == url, ContentDecay.is_resolved == False).first()
            if not decay:
                decay = ContentDecay(
                    workspace_id=workspace_id,
                    url=url, keyword=stat["keyword"],
                    page_title=stat["keyword"].replace("-", " ").title(),
                )
                db.add(decay)
                
            decay.clicks_current = clicks
            decay.clicks_previous = int(prev_clicks)
            decay.clicks_drop_pct = clicks_change
            decay.position_current = avg_pos
            decay.position_previous = prev_avg_pos
            decay.position_drop = pos_change
            decay.decay_score = round(float(score), 1)
            decay.severity = severity
            decay.recommendation = action
            
            decaying_articles.append({
                "url": url,
                "keyword": stat["keyword"],
                "page_type": page_type,
                "severity": severity,
                "score": round(float(score), 1),
                "clicks_now": clicks,
                "clicks_prev": int(prev_clicks),
                "clicks_drop_pct": round(float(abs(clicks_change)), 1),
                "pos_change": round(float(pos_change), 1),
                "action": action
            })

        db.commit()
        decaying_articles.sort(key=lambda x: x["score"], reverse=True)
        logger.info("🔍 Detected %d decaying articles", len(decaying_articles))
        return {"decay_count": len(decaying_articles), "articles": decaying_articles}

    @staticmethod
    def get_decay_action(page_type, clicks_change, pos_change, url) -> str:
        actions = {
            "blog": ("Rewrite nội dung 2026, thêm FAQ Schema, cập nhật số liệu mới nhất" if clicks_change < -35 else "Thêm internal links, cập nhật H2/H3"),
            "service": ("Kiểm tra đối thủ mới, cập nhật bảng giá, thêm trust signals" if clicks_change < -25 else "Tối ưu title tag và meta description"),
            "product": "Kiểm tra trang đối thủ, cập nhật tính năng mới, thêm review/testimonial",
            "landing": "Kiểm tra seasonal trend, cập nhật offer và ngày hết hạn",
            "tool": "Kiểm tra tool còn hoạt động, cải thiện UX, thêm hướng dẫn sử dụng",
            "homepage": "⚠️ KHẨN CẤP: Homepage decay — check Google Search Console ngay!"
        }
        base = actions.get(page_type, "Rewrite nội dung")
        if pos_change > 3:
            base += f" (position rớt {pos_change:.1f} bậc)"
        return base


# ═══════════════════════════════════════════════════════════════
# Part 4: URL Submit & Indexing Actions
# ═══════════════════════════════════════════════════════════════

class GSCIndexingService:
    """Gửi URL tới Google Indexing API — CHỈ ghi "submitted" khi Google đã nhận (HTTP 200).

    Trước 15/10/2026 ba hàm dưới đây chỉ ghi DB với status="submitted" mà không gọi Google
    (bulk còn báo mọi URL thành công) → người dùng tưởng đã gửi. Nay:
      * Website không được dùng service account Indexing của Mắt Bão (khách SaaS/template,
        OAuth của khách chỉ có quyền đọc) → 409 INDEXING_NOT_AVAILABLE, không ghi gì.
      * URL ngoài tên miền của website → bị loại (không gửi URL người khác lên Google).
      * Google từ chối → ghi "failed", trả về đúng như vậy.
      * Sitemap: Search Console API chỉ nộp sitemap được bằng quyền GHI (ứng dụng chỉ có
        quyền đọc) → 409, hướng dẫn khai sitemap trong robots.txt / Search Console.
    """

    @staticmethod
    def _require_indexing_api(workspace_id: int):
        from fastapi import HTTPException

        from app.core.credentials import workspace_allows_platform
        from app.services.index_manager import _manager
        if not (workspace_allows_platform(workspace_id) and _manager.has_service_account()):
            raise HTTPException(status_code=409, detail={
                "code": "INDEXING_NOT_AVAILABLE",
                "message": ("Website này chưa gửi trực tiếp được tới Google Indexing API. "
                            "Dùng tính năng Ép index (sitemap, IndexNow, liên kết nội bộ) để Google "
                            "tìm thấy trang nhanh hơn."),
            })
        return _manager

    @staticmethod
    def _own_urls(workspace_id: int, urls: list[str]) -> list[str]:
        from app.models.database import SessionLocal
        from app.models.workspace import Workspace
        from app.utils.domain_match import normalize_domain, url_on_site
        s = SessionLocal()
        try:
            ws = s.query(Workspace).filter(Workspace.id == workspace_id).first()
            hosts = {normalize_domain((r or "").replace("sc-domain:", ""))
                     for r in ((ws.site_url, ws.gsc_property) if ws else ())}
        finally:
            s.close()
        hosts.discard("")
        if not hosts:
            return []  # chưa khai tên miền → không gửi gì (không phó mặc cho Google)
        return [u for u in urls if any(url_on_site(h, u) for h in hosts)]

    @staticmethod
    async def _publish(manager, workspace_id: int, url: str, db, quota_used: int) -> bool:
        from app.models.gsc_command_center import IndexSubmission
        ok = await manager._submit_google_indexing_api(url)
        db.add(IndexSubmission(
            workspace_id=workspace_id, url=url, submission_type="URL_UPDATED",
            status="submitted" if ok else "failed",
            response_data={"notifyTime": datetime.now(timezone.utc).isoformat()} if ok else None,
            daily_quota_used=quota_used, daily_quota_limit=200,
        ))
        return ok

    @staticmethod
    async def submit_url(workspace_id: int, url: str, db) -> dict:
        from fastapi import HTTPException
        manager = GSCIndexingService._require_indexing_api(workspace_id)
        if not GSCIndexingService._own_urls(workspace_id, [url]):
            raise HTTPException(status_code=400, detail={
                "code": "URL_NOT_ON_WEBSITE", "message": "URL không thuộc tên miền của website này"})
        ok = await GSCIndexingService._publish(manager, workspace_id, url, db, 1)
        db.commit()
        logger.info("📤 Indexing API %s: %s", "OK" if ok else "FAILED", url)
        return {"url": url, "status": "submitted" if ok else "failed"}

    @staticmethod
    async def bulk_submit(workspace_id: int, urls: list[str], db) -> dict:
        import asyncio
        from typing import Any
        manager = GSCIndexingService._require_indexing_api(workspace_id)
        own = list(dict.fromkeys(GSCIndexingService._own_urls(workspace_id, urls[:200])))  # bỏ trùng
        results: dict[str, Any] = {"success": [], "failed": [], "skipped_other_domain": len(urls[:200]) - len(own),
                                   "quota_used": 0, "quota_limit": 200}
        for i, url in enumerate(own):
            ok = await GSCIndexingService._publish(manager, workspace_id, url, db, i + 1)
            (results["success"] if ok else results["failed"]).append(url)
            results["quota_used"] = i + 1
            await asyncio.sleep(0.5)
        db.commit()
        logger.info("📤 Bulk Indexing API: %d OK, %d failed", len(results["success"]), len(results["failed"]))
        return results

    @staticmethod
    async def submit_sitemap(workspace_id: int, sitemap_url: str, db) -> dict:
        from fastapi import HTTPException
        raise HTTPException(status_code=409, detail={
            "code": "SITEMAP_SUBMIT_NOT_AVAILABLE",
            "message": ("Ứng dụng chỉ có quyền ĐỌC Search Console nên không nộp sitemap thay bạn được. "
                        "Khai sitemap trong Search Console (Sitemaps › Thêm) và dòng 'Sitemap: <url>' trong robots.txt."),
        })

    @staticmethod
    async def get_submission_history(workspace_id: int, db) -> list:
        from app.models.gsc_command_center import IndexSubmission

        subs = db.query(IndexSubmission).filter(
            IndexSubmission.workspace_id == workspace_id
        ).order_by(IndexSubmission.submitted_at.desc()).limit(50).all()
        return subs

    @staticmethod
    async def get_index_status(workspace_id: int, site_url: str, db) -> dict:
        """
        Get index coverage status — fetches ALL pages from GSC Search Analytics API
        (up to 25,000 URLs) and merges with submission history.
        """
        from app.models.gsc_command_center import IndexSubmission
        from app.integrations.gsc_client import get_all_pages, load_credentials

        # ── 1. Get submission history (last 24h for submitted_today flag) ──
        try:
            recent_subs = db.query(IndexSubmission).filter(
                IndexSubmission.workspace_id == workspace_id,
                IndexSubmission.submitted_at >= datetime.now(timezone.utc) - timedelta(hours=24)
            ).all()
            submitted_urls = set(str(s.url) for s in recent_subs if s.url)
        except Exception:
            submitted_urls = set()

        # ── 2. Fetch ALL pages from GSC Search Analytics API ──
        creds = load_credentials(workspace_id)
        if not creds:
            # Fallback: return empty
            return {"summary": None, "urls": [], "status": "not_measured", "message": "Chưa kết nối Google Search Console hoặc không lấy được dữ liệu"}

        data = await get_all_pages(site_url, workspace_id=workspace_id)
        if "error" in data:
            logger.warning("GSC get_all_pages error: %s", data["error"])
            return {"summary": None, "urls": [], "status": "not_measured", "message": "Chưa kết nối Google Search Console hoặc không lấy được dữ liệu"}

        gsc_pages = data.get("pages", [])

        # ── 3. Process each page → build URL list with status ──
        results = []
        for page in gsc_pages:
            full_url = page["page"]
            # Convert to relative path for display
            rel_url = full_url.replace(site_url.rstrip("/"), "")
            if not rel_url.startswith("/"):
                rel_url = "/" + rel_url

            page_type = ContentDecayService.detect_page_type(full_url)
            clicks = page.get("clicks", 0)
            impressions = page.get("impressions", 0)

            # Estimate status from GSC data:
            #   clicks > 0 or impressions > 0 → indexed (Google served it)
            #   Otherwise → unknown (need URL Inspection API to confirm)
            if clicks > 0 or impressions > 0:
                status = "indexed"
                reason = None
            else:
                status = "unknown"
                reason = "Discovered — currently not indexed"

            results.append({
                "url": full_url,
                "rel_url": rel_url,
                "page_type": page_type,
                "status": status,
                "clicks": clicks,
                "impressions": impressions,
                "avg_position": page.get("position", 0),
                "ctr": page.get("ctr", 0),
                "last_crawled": None,  # Only available via URL Inspection API
                "reason": reason,
                "submitted_today": full_url in submitted_urls,
            })

        # ── 4. Sort: Error/Excluded first, then by clicks desc ──
        status_order = {"error": 0, "excluded": 1, "unknown": 2, "pending": 3, "indexed": 4}
        results.sort(key=lambda x: (status_order.get(x["status"], 9), -x["clicks"]))

        # ── 5. Summary counts ──
        summary = {
            "indexed": sum(1 for r in results if r["status"] == "indexed"),
            "error": sum(1 for r in results if r["status"] == "error"),
            "excluded": sum(1 for r in results if r["status"] == "excluded"),
            "pending": sum(1 for r in results if r["status"] in ("pending", "unknown")),
            "total": len(results),
        }

        logger.info("📊 Index status: %d total URLs for %s", len(results), site_url)
        return {"summary": summary, "urls": results}

    @staticmethod
    async def get_coverage_status(workspace_id: int, site_url: str, db) -> dict:
        """Get coverage health data — real data from GSC."""
        from app.integrations.gsc_client import get_coverage_real
        return await get_coverage_real(site_url, workspace_id)



# ═══════════════════════════════════════════════════════════════
# Part 5: Unified Dashboard
# ═══════════════════════════════════════════════════════════════

class GSCUnifiedDashboardService:
    """Get all-sites snapshot for multi-site dashboard."""

    @staticmethod
    async def get_all_sites_snapshot(db, workspace_ids=None) -> list:
        """workspace_ids: giới hạn theo khách (None = mọi workspace, chỉ superadmin)."""
        from app.models.gsc_command_center import GSCSnapshot

        q = db.query(GSCSnapshot)
        if workspace_ids is not None:
            q = q.filter(GSCSnapshot.workspace_id.in_(workspace_ids or [-1]))
        snapshots = q.order_by(GSCSnapshot.created_at.desc()).all()
        return snapshots

    @staticmethod
    async def get_health_summary(workspace_id: int, db) -> dict:
        from app.models.gsc_command_center import GSCSnapshot, ContentDecay

        snap = db.query(GSCSnapshot).filter(
            GSCSnapshot.workspace_id == workspace_id
        ).order_by(GSCSnapshot.created_at.desc()).first()

        decay_count = db.query(ContentDecay).filter(
            ContentDecay.workspace_id == workspace_id,
            ContentDecay.is_resolved == False,
        ).count()

        if not snap:
            return {"health": "unknown", "message": "No data available"}

        return {
            "health_status": snap.health_status,
            "indexed_urls": snap.indexed_urls,
            "error_count": snap.error_count,
            "decay_count": decay_count,
            "clicks_delta_pct": snap.clicks_delta_pct,
            "message": GSCUnifiedDashboardService._health_message(snap),
        }

    @staticmethod
    def _health_message(snap) -> str:
        if snap.health_status == "critical":
            return f"🔴 Critical: {snap.error_count} errors, {snap.decay_critical} critical decay"
        elif snap.health_status == "warning":
            return f"🟡 Warning: {snap.error_count} errors cần fix, clicks giảm {abs(snap.clicks_delta_pct):.1f}%"
        return f"🟢 Healthy: {snap.indexed_urls} pages indexed, clicks ổn định"
