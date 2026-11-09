"""
GenSeo AI — Social Backlink Service  ★  v2.0
================================================
Real dashboard aggregation over stored social backlinks +
synchronous index crawl (DataForSEO SERP only — no mock mode).
"""
from __future__ import annotations

import logging
from typing import List, Dict, Any
from datetime import datetime, timedelta, date
from collections import Counter

from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from app.models.social_backlink import SocialBacklink, SocialPlatform, SocialCrawlSession

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
#  Platform seed data (VN market focus)
# ──────────────────────────────────────────────
VN_PLATFORMS = [
    {"name": "YouTube",      "domain": "youtube.com",    "default_da": 100, "link_type": "nofollow",  "category": "tier1", "icon_name": "youtube",    "market": "vietnam"},
    {"name": "LinkedIn",     "domain": "linkedin.com",   "default_da": 98,  "link_type": "nofollow",  "category": "tier1", "icon_name": "linkedin",   "market": "vietnam"},
    {"name": "Medium",       "domain": "medium.com",     "default_da": 95,  "link_type": "mix",       "category": "tier1", "icon_name": "medium",     "market": "vietnam"},
    {"name": "Blogger",      "domain": "blogspot.com",   "default_da": 87,  "link_type": "dofollow",  "category": "tier1", "icon_name": "blogger",    "market": "vietnam"},
    {"name": "Tumblr",       "domain": "tumblr.com",     "default_da": 86,  "link_type": "dofollow",  "category": "tier1", "icon_name": "tumblr",     "market": "vietnam"},
    {"name": "Pinterest",    "domain": "pinterest.com",  "default_da": 94,  "link_type": "nofollow",  "category": "tier2", "icon_name": "pinterest",  "market": "global"},
    {"name": "About.me",     "domain": "about.me",       "default_da": 90,  "link_type": "dofollow",  "category": "tier2", "icon_name": "aboutme",    "market": "global"},
    {"name": "WordPress",    "domain": "wordpress.com",  "default_da": 93,  "link_type": "nofollow",  "category": "tier2", "icon_name": "wordpress",  "market": "global"},
    {"name": "Reddit",       "domain": "reddit.com",     "default_da": 99,  "link_type": "nofollow",  "category": "tier2", "icon_name": "reddit",     "market": "global"},
    {"name": "Quora",        "domain": "quora.com",      "default_da": 93,  "link_type": "nofollow",  "category": "tier2", "icon_name": "quora",      "market": "global"},
    {"name": "Zalo",         "domain": "zalo.me",        "default_da": 50,  "link_type": "nofollow",  "category": "tier3", "icon_name": "zalo",       "market": "vietnam"},
    {"name": "Facebook",     "domain": "facebook.com",   "default_da": 96,  "link_type": "nofollow",  "category": "tier3", "icon_name": "facebook",   "market": "vietnam"},
    {"name": "Diigo",        "domain": "diigo.com",      "default_da": 88,  "link_type": "dofollow",  "category": "tier3", "icon_name": "diigo",      "market": "global"},
    {"name": "Gravatar",     "domain": "gravatar.com",   "default_da": 87,  "link_type": "dofollow",  "category": "tier3", "icon_name": "gravatar",   "market": "global"},
    {"name": "500px",        "domain": "500px.com",      "default_da": 91,  "link_type": "nofollow",  "category": "tier3", "icon_name": "500px",      "market": "global"},
]

# NOTE: a DEMO_BACKLINKS fixture list + `_ensure_demo_data()` seeder used to
# live here. The seeder was already neutered ("DEMO DISABLED - Real data mode"
# early `return`) but the fixture rows and the random-DA / random-is_indexed
# body were left behind, one deleted `return` away from silently re-seeding
# fabricated backlinks into every workspace. Deleted outright — social
# backlinks only ever come from real user input via create_backlink().


def _ensure_platforms(db: Session):
    """Seed platform table once."""
    if db.query(SocialPlatform).count() == 0:
        for p in VN_PLATFORMS:
            db.add(SocialPlatform(**p))
        db.commit()


# ══════════════════════════════════════════════════
#  Service class
# ══════════════════════════════════════════════════

class SocialBacklinkService:

    # ────── Platforms ──────
    @staticmethod
    def get_platforms(db: Session) -> List[SocialPlatform]:
        _ensure_platforms(db)
        return db.query(SocialPlatform).filter(SocialPlatform.is_active == True).all()

    # ────── CRUD ──────
    @staticmethod
    def create_backlink(db: Session, workspace_id: int, platform_id: int,
                        profile_url: str, target_url: str,
                        anchor_text: str = None) -> SocialBacklink:
        platform = db.query(SocialPlatform).filter(SocialPlatform.id == platform_id).first()
        link = SocialBacklink(
            workspace_id=workspace_id,
            platform_id=platform_id,
            profile_url=profile_url,
            target_url=target_url,
            anchor_text=anchor_text,
            da_score=platform.default_da if platform else 0,
            link_type=platform.link_type if platform else "nofollow",
            status="active",
        )
        db.add(link)
        db.commit()
        db.refresh(link)
        return link

    @staticmethod
    def delete_backlink(db: Session, link_id: int):
        link = db.query(SocialBacklink).filter(SocialBacklink.id == link_id).first()
        if link:
            db.delete(link)
            db.commit()
        return {"success": True}

    # ────── Dashboard ──────
    @staticmethod
    def get_dashboard(db: Session, workspace_id: int) -> Dict[str, Any]:
        links = db.query(SocialBacklink).filter(SocialBacklink.workspace_id == workspace_id).all()
        total = len(links)
        indexed = sum(1 for l in links if l.is_indexed)
        not_indexed = total - indexed
        dofollows = sum(1 for l in links if l.link_type == "dofollow")
        avg_da = round(sum(l.da_score for l in links) / total, 1) if total else 0
        active_platforms = len(set(l.platform_id for l in links))

        # ── Trend data: group by week over last 5 weeks ──
        today = date.today()
        trend_data = []
        for weeks_ago in range(4, -1, -1):
            d = today - timedelta(weeks=weeks_ago)
            label = d.strftime("%d/%m")
            count = sum(1 for l in links if l.created_at and l.created_at.date() <= d)
            idx = sum(1 for l in links if l.is_indexed and l.created_at and l.created_at.date() <= d)
            trend_data.append({"date": label, "total": count, "indexed": idx})

        # ── Platform donut ──
        platforms = {p.id: p.name for p in db.query(SocialPlatform).all()}
        dist: Dict[str, int] = Counter()
        for l in links:
            dist[platforms.get(l.platform_id, "Other")] += 1
        platform_distribution = [{"name": k, "value": v} for k, v in dist.most_common()]

        # ── Recent activity ──
        recent_raw = (
            db.query(SocialBacklink)
            .filter(SocialBacklink.workspace_id == workspace_id)
            .order_by(desc(SocialBacklink.created_at))
            .limit(8)
            .all()
        )
        recent = []
        for r in recent_raw:
            recent.append({
                "id": r.id,
                "profile_url": r.profile_url,
                "target_url": r.target_url,
                "anchor_text": r.anchor_text,
                "da_score": r.da_score,
                "link_type": r.link_type,
                "status": r.status,
                "is_indexed": r.is_indexed,
                "platform_name": platforms.get(r.platform_id, "Other"),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })

        # ── Link Velocity & Index Rate Change ──
        # Compare last 7 days vs previous 7 days
        week_ago = today - timedelta(days=7)
        two_weeks_ago = today - timedelta(days=14)
        
        new_this_week = sum(1 for l in links if l.created_at and week_ago <= l.created_at.date() <= today)
        new_last_week = sum(1 for l in links if l.created_at and two_weeks_ago <= l.created_at.date() < week_ago)
        link_velocity = f"+{new_this_week}" if new_this_week >= new_last_week else str(new_this_week)
        
        indexed_this_week = sum(1 for l in links if l.is_indexed and l.created_at and week_ago <= l.created_at.date() <= today)
        indexed_last_week = sum(1 for l in links if l.is_indexed and l.created_at and two_weeks_ago <= l.created_at.date() < week_ago)
        
        rate_this = (indexed_this_week / new_this_week * 100) if new_this_week else 0
        rate_last = (indexed_last_week / new_last_week * 100) if new_last_week else 0
        index_rate_change = round(rate_this - rate_last, 1)
        
        # ── Last Crawl ──
        last_crawl = db.query(SocialCrawlSession).filter(SocialCrawlSession.workspace_id == workspace_id).order_by(desc(SocialCrawlSession.completed_at)).first()
        last_crawl_at = last_crawl.completed_at.isoformat() if last_crawl and last_crawl.completed_at else None

        return {
            "total_links": total,
            "indexed": indexed,
            "not_indexed": not_indexed,
            "dofollow_percentage": round(dofollows / total * 100, 1) if total else 0,
            "avg_da": avg_da,
            "platforms_active": active_platforms,
            "trend_data": trend_data,
            "platform_distribution": platform_distribution,
            "recent_activity": recent,
            "link_velocity": link_velocity,
            "index_rate_change": index_rate_change,
            "last_crawl_at": last_crawl_at,
        }

    # ────── Backlinks list (with filter) ──────
    @staticmethod
    def list_backlinks(db: Session, workspace_id: int,
                       platform_id: int = None, status: str = None,
                       search: str = None, da_min: int = None, da_max: int = None) -> Dict[str, Any]:
        q = db.query(SocialBacklink).filter(SocialBacklink.workspace_id == workspace_id)
        if platform_id:
            q = q.filter(SocialBacklink.platform_id == platform_id)
        if status:
            q = q.filter(SocialBacklink.status == status)
        if search:
            pat = f"%{search}%"
            q = q.filter(
                SocialBacklink.profile_url.ilike(pat) | SocialBacklink.target_url.ilike(pat) | SocialBacklink.anchor_text.ilike(pat)
            )
        if da_min is not None:
            q = q.filter(SocialBacklink.da_score >= da_min)
        if da_max is not None:
            q = q.filter(SocialBacklink.da_score <= da_max)

        items = q.order_by(desc(SocialBacklink.created_at)).all()
        platforms = {p.id: p for p in db.query(SocialPlatform).all()}

        results = []
        for item in items:
            p = platforms.get(item.platform_id)
            results.append({
                "id": item.id,
                "workspace_id": item.workspace_id,
                "platform_id": item.platform_id,
                "platform_name": p.name if p else "Unknown",
                "domain": p.domain if p else "",
                "category": p.category if p else "",
                "profile_url": item.profile_url,
                "target_url": item.target_url,
                "anchor_text": item.anchor_text,
                "da_score": item.da_score,
                "link_type": item.link_type,
                "status": item.status,
                "is_indexed": item.is_indexed,
                "index_checked_at": item.index_checked_at.isoformat() if item.index_checked_at else None,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            })
        return {"items": results, "total": len(results)}

    # ────── Platform stats ──────
    @staticmethod
    def get_platform_stats(db: Session, workspace_id: int) -> Dict[str, Any]:
        links = db.query(SocialBacklink).filter(SocialBacklink.workspace_id == workspace_id).all()
        platforms = {p.id: p for p in db.query(SocialPlatform).all()}

        per_platform: Dict[int, list] = {}
        for l in links:
            per_platform.setdefault(l.platform_id, []).append(l)

        result = []
        for pid, plinks in per_platform.items():
            p = platforms.get(pid)
            total = len(plinks)
            indexed = sum(1 for l in plinks if l.is_indexed)
            dofollow = sum(1 for l in plinks if l.link_type == "dofollow")
            avg_da = round(sum(l.da_score for l in plinks) / total, 1) if total else 0

            result.append({
                "platform_id": pid,
                "name": p.name if p else "Unknown",
                "domain": p.domain if p else "",
                "category": p.category if p else "",
                "link_type": p.link_type if p else "nofollow",
                "total_links": total,
                "indexed_count": indexed,
                "indexed_percentage": round(indexed / total * 100, 1) if total else 0,
                "dofollow_count": dofollow,
                "avg_da": avg_da,
            })
        result.sort(key=lambda x: x["total_links"], reverse=True)
        return {"platforms": result}

    # ────── Top pages ──────
    @staticmethod
    def get_top_pages(db: Session, workspace_id: int) -> Dict[str, Any]:
        links = db.query(SocialBacklink).filter(SocialBacklink.workspace_id == workspace_id).all()

        # Real period-over-period delta: backlinks created in the last 30
        # days vs the 30 days before that, per target page — same bucketing
        # idea as content_decay.py's P1/P2/P3 windows, using SocialBacklink's
        # real created_at instead of random.uniform().
        now = datetime.utcnow()
        curr_start = now - timedelta(days=30)
        prev_start = now - timedelta(days=60)

        pages_data = {}
        for l in links:
            url = l.target_url
            if url not in pages_data:
                pages_data[url] = {"count": 0, "indexed": 0, "dofollow": 0, "sum_da": 0, "curr_period": 0, "prev_period": 0}

            p = pages_data[url]
            p["count"] += 1
            if l.is_indexed:
                p["indexed"] += 1
            if l.link_type == "dofollow":
                p["dofollow"] += 1
            p["sum_da"] += (l.da_score or 0)
            if l.created_at:
                if l.created_at >= curr_start:
                    p["curr_period"] += 1
                elif l.created_at >= prev_start:
                    p["prev_period"] += 1

        pages = []
        for url, pd in sorted(pages_data.items(), key=lambda x: x[1]["count"], reverse=True)[:20]:
            prev, curr = pd["prev_period"], pd["curr_period"]
            if prev > 0:
                delta = round((curr - prev) / prev * 100, 1)
            elif curr > 0:
                delta = 100.0  # backlinks gained with no prior-period baseline
            else:
                delta = 0.0
            pages.append({
                "target_url": url,
                "backlink_count": pd["count"],
                "delta_percentage": delta,
                "dofollow_count": pd["dofollow"],
                "nofollow_count": pd["count"] - pd["dofollow"],
                "avg_da": round(pd["sum_da"] / pd["count"], 1),
                "index_rate": round((pd["indexed"] / pd["count"]) * 100, 1)
            })
        return {"pages": pages}

    # ────── Anchor text ──────
    @staticmethod
    def get_anchor_analysis(db: Session, workspace_id: int) -> Dict[str, Any]:
        links = db.query(SocialBacklink).filter(SocialBacklink.workspace_id == workspace_id).all()

        def _classify(anchor: str, target: str) -> str:
            if not anchor:
                return "generic"
            low = anchor.lower()
            if "http" in low or ".com" in low or ".vn" in low:
                return "url"
            if any(w in low for w in ["click", "here", "xem", "tìm hiểu", "đọc thêm"]):
                return "generic"
            if any(w in low for w in ["genseo", "gen seo", "brand"]):
                return "branded"
            return "keyword"

        distribution = []
        type_counts: Dict[str, int] = Counter()
        anchor_counts: Dict[str, dict] = {}

        for l in links:
            anchor = l.anchor_text or "(no anchor)"
            atype = _classify(anchor, l.target_url)
            type_counts[atype] += 1
            if anchor not in anchor_counts:
                anchor_counts[anchor] = {"anchor_text": anchor, "count": 0, "type": atype}
            anchor_counts[anchor]["count"] += 1

        distribution = sorted(anchor_counts.values(), key=lambda x: x["count"], reverse=True)
        total = sum(type_counts.values()) or 1
        type_mix = {k: round(v / total * 100, 1) for k, v in type_counts.items()}

        return {"distribution": distribution, "type_mix": type_mix}

    # ────── Crawl Now (Synchronous & Real Index Checking) ──────
    @staticmethod
    async def serp_index_check(urls: List[str]) -> Dict[str, bool]:
        """Tra Google qua DataForSEO SERP `site:<url>` — {url: đã index?}. URL không có kết quả
        (lỗi mạng / task lỗi) KHÔNG có trong dict: người gọi giữ nguyên trạng thái cũ.
        Chi phí tính theo khoá DataForSEO của khách (ngữ cảnh tenant)."""
        from app.services.dataforseo_service import dataforseo_service
        payloads = [{"keyword": f"site:{u}", "location_code": 2704, "language_code": "vi", "depth": 10}
                    for u in urls]
        out: Dict[str, bool] = {}
        for i in range(0, len(payloads), 100):  # Live API: tối đa 100 task/lượt
            try:
                resp = await dataforseo_service._post("/serp/google/organic/live/regular", payloads[i:i + 100])
            except Exception as e:
                logger.error("DataForSEO index check error: %s", e)
                continue
            for task in resp.get("tasks", []) or []:
                if task.get("result"):
                    kw = (task.get("data") or {}).get("keyword", "")
                    out[kw.replace("site:", "", 1)] = (task["result"][0].get("items_count") or 0) > 0
        return out

    @staticmethod
    async def crawl_now(db: Session, workspace_id: int) -> Dict[str, Any]:
        """
        Check index status of all social backlinks.
        Uses DataForSEO SERP API `site:url` query — the only real index-status
        source we have (these are third-party profile URLs, so Google's
        Indexing API doesn't apply). If DataForSEO isn't configured we refuse
        and leave every link's last honest status untouched, mirroring
        link_building.check_backlinks_indexing_status(). There is NO mock mode:
        this branch used to flip `is_indexed` with random.random() and commit
        it as if a real crawl had happened.
        """
        links = db.query(SocialBacklink).filter(SocialBacklink.workspace_id == workspace_id).all()

        from app.services.dataforseo_service import dataforseo_service
        if not dataforseo_service._configured:
            logger.warning(
                "Crawl Now workspace %s: DataForSEO chưa cấu hình — không thể "
                "kiểm tra chỉ mục thật, không cập nhật is_indexed cho %d link.",
                workspace_id, len(links),
            )
            stored_indexed = sum(1 for l in links if l.is_indexed)
            # No SocialCrawlSession row is written on purpose: no crawl actually
            # ran, so `last_crawl_at` on the dashboard must not move.
            return {
                "success": False,
                "session_id": None,
                "status": "not_available",
                "message": (
                    "DataForSEO chưa cấu hình — không thể kiểm tra chỉ mục thật. "
                    "Trạng thái index của các link được giữ nguyên (không có link "
                    "nào được cập nhật)."
                ),
                "total_checked": 0,
                "total_indexed": stored_indexed,
                "newly_indexed": 0,
                "index_rate": round(stored_indexed / len(links) * 100, 1) if links else 0,
            }

        session = SocialCrawlSession(workspace_id=workspace_id)
        db.add(session)
        db.commit()
        db.refresh(session)

        newly_indexed = 0
        already_indexed = 0
        now = datetime.utcnow()

        if links:
            logger.info("Using DataForSEO SERP API for real index checking...")
            payloads = []
            # We check only those that are not indexed or indexed > 7 days ago, but for this crawl, we check all of them.
            for link in links:
                payloads.append({
                    "keyword": f"site:{link.profile_url}",
                    "location_code": 2704,  # Vietnam
                    "language_code": "vi",
                    "depth": 10
                })
            
            # DataForSEO allows up to 100 tasks per Live API request
            chunks = [payloads[i:i + 100] for i in range(0, len(payloads), 100)]
            results_dict = {}
            
            for chunk in chunks:
                try:
                    resp = await dataforseo_service._post("/serp/google/organic/live/regular", chunk)
                    tasks = resp.get("tasks", [])
                    for task in tasks:
                        if task.get("result"):
                            keyword = task.get("data", {}).get("keyword", "")
                            items_count = task["result"][0].get("items_count", 0)
                            url = keyword.replace("site:", "", 1)
                            results_dict[url] = items_count > 0
                except Exception as e:
                    logger.error("DataForSEO index check error: %s", e)

            for link in links:
                link.index_checked_at = now
                # If DataForSEO failed to return for some reason, we assume it's still not indexed or keep its old status.
                # Actually, only change status if it was successfully checked.
                is_indexed_now = results_dict.get(link.profile_url)
                
                if is_indexed_now is True:
                    if link.is_indexed:
                        already_indexed += 1
                    else:
                        link.is_indexed = True
                        newly_indexed += 1
                elif is_indexed_now is False:
                    link.is_indexed = False
                elif is_indexed_now is None:
                    # Request failed or not checked
                    if link.is_indexed:
                        already_indexed += 1

        session.total_checked = len(links)
        session.indexed_count = already_indexed + newly_indexed
        session.status = "completed"
        session.completed_at = now
        db.commit()

        total_indexed = sum(1 for l in links if l.is_indexed)
        return {
            "success": True,
            "session_id": session.id,
            "status": "completed",
            "total_checked": len(links),
            "total_indexed": total_indexed,
            "newly_indexed": newly_indexed,
            "index_rate": round(total_indexed / len(links) * 100, 1) if links else 0,
        }

    # ────── Index Doctor ──────
    @staticmethod
    def diagnose_not_indexed(db: Session, workspace_id: int) -> Dict[str, Any]:
        """
        Analyzes all non-indexed links and returns a list of actionable diagnoses.
        """
        links = db.query(SocialBacklink).filter(
            SocialBacklink.workspace_id == workspace_id,
            SocialBacklink.is_indexed == False
        ).all()
        
        diagnoses = []
        now = datetime.utcnow()
        
        # Load platforms for lookup
        platforms = {p.id: p for p in db.query(SocialPlatform).all()}
        
        for link in links:
            causes = []
            solutions = []
            
            p = platforms.get(link.platform_id)
            link_type = p.link_type if p else "nofollow"
            da_score = link.da_score or (p.default_da if p else 50)
            
            # Rule 1: Too new
            if link.created_at and (now - link.created_at).days < 7:
                causes.append({"code": "too_new", "label": "URL quá mới (< 7 ngày)", "severity": "info"})
                solutions.append("Chờ thêm 7-14 ngày để Google tự động crawl.")
                
            # Rule 2: NoFollow
            if link_type == "nofollow":
                causes.append({"code": "nofollow", "label": "Link NoFollow", "severity": "warning"})
                solutions.append("Google ít ưu tiên index nofollow. Cân nhắc đa dạng sang DoFollow platforms (Blogger, Tumblr).")
                
            # Rule 3: Low DA
            if da_score < 30:
                causes.append({"code": "low_da", "label": f"DA thấp ({da_score})", "severity": "error"})
                solutions.append("Ưu tiên tạo backlink trên các platform Tier 1 (DA > 70).")
                
            # Rule 4: Stale cache check
            if not link.index_checked_at or (now - link.index_checked_at).days > 30:
                causes.append({"code": "stale_check", "label": "Chưa check index gần đây", "severity": "warning"})
                solutions.append("Bấm 'Crawl Now' để cập nhật trạng thái mới nhất.")
                
            # Rule 5: Generic default
            if not causes:
                causes.append({"code": "delayed", "label": "Crawler Delay hoặc thiếu Internal Link", "severity": "warning"})
                solutions.append("Đi internal link từ site chính tới URL này hoặc submit trực tiếp file sitemap XML.")
                
            diagnoses.append({
                "backlink_id": link.id,
                "profile_url": link.profile_url,
                "platform_name": p.name if p else "Unknown",
                "target_url": link.target_url,
                "causes": causes,
                "solutions": solutions
            })
            
        return {"not_indexed_total": len(links), "diagnoses": diagnoses}

