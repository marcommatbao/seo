"""
GenSeo AI — Rank Tracker Service  ★  Module 8 v6.0
=====================================================
DataForSEO SERP API integration for daily rank tracking.
"""

from __future__ import annotations

import base64
import logging
from datetime import datetime, timezone
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.rank_tracker import TrackedKeyword, RankHistory, CompetitorRank, RankCheckSchedule, CheckFrequency
from app.models.workspace import Workspace
from app.utils.domain_match import domain_matches

logger = logging.getLogger(__name__)


async def _dataforseo_serp(payload: list[dict]) -> dict:
    s = get_settings()
    if not s.DATAFORSEO_LOGIN or not s.DATAFORSEO_PASSWORD:
        raise ValueError("DataForSEO credentials chưa cấu hình")
    creds = base64.b64encode(f"{s.DATAFORSEO_LOGIN}:{s.DATAFORSEO_PASSWORD}".encode()).decode()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            "https://api.dataforseo.com/v3/serp/google/organic/live/advanced",
            headers={"Authorization": f"Basic {creds}"},
            json=payload,
        )
        resp.raise_for_status()
        return resp.json()


def add_keywords(db: Session, workspace_id: int, keywords: list[str],
                 device: str = "desktop", location: str = "Vietnam",
                 site: str = None, tags: list[str] = None,
                 keyword_tags: dict = None) -> dict:
    """Add keywords to track."""
    # Auto-detect site from workspace if not provided
    if not site:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        site = ws.site_url if ws else None

    from app.core.keyword_tags import sanitize_tags
    default_tags = sanitize_tags(tags or [])
    keyword_tags = keyword_tags or {}

    def _tags_for(k: str) -> list:
        # per-keyword group from import, else the batch default
        return sanitize_tags(keyword_tags.get(k) or []) or default_tags

    added = []
    skipped = []        # already tracked + active → duplicate, do nothing
    reactivated = []    # previously deleted → bring back
    over_limit = []     # would exceed the workspace's tracked-keyword budget
    seen: set[str] = set()  # dedupe within the same request too

    # Every active keyword is a paid SERP lookup on every scheduled scan.
    from app.config import get_settings
    limit = int(getattr(get_settings(), "MAX_TRACKED_KEYWORDS_PER_WORKSPACE", 0) or 0)
    active_count = db.query(TrackedKeyword).filter(
        TrackedKeyword.workspace_id == workspace_id,
        TrackedKeyword.is_active == True,  # noqa: E712
    ).count() if limit > 0 else 0

    # SaaS Phase 4: hạn mức từ khoá theo GÓI của khách (tổng mọi website của khách).
    # None = không giới hạn. Áp cùng lúc với trần env theo website ở trên.
    from app.services.plan_limits import account_room
    acc_room = account_room(db, workspace_id, "tracked_keywords")

    def _room_left() -> bool:
        return (limit <= 0 or active_count < limit) and (acc_room is None or acc_room > 0)

    for kw in keywords:
        key = (kw or "").strip()
        if not key or key.lower() in seen:
            continue
        seen.add(key.lower())
        kw_tags = _tags_for(key)
        existing = db.query(TrackedKeyword).filter(
            TrackedKeyword.workspace_id == workspace_id,
            TrackedKeyword.keyword == key,
            TrackedKeyword.device == device,
        ).first()
        if existing:
            if not existing.site and site:
                existing.site = site
            # Merge any provided group(s) onto the existing keyword.
            if kw_tags:
                existing.tags = sanitize_tags(list(existing.tags or []) + kw_tags)
            if not existing.is_active:
                if not _room_left():
                    over_limit.append(key)
                    continue
                if acc_room is not None:
                    acc_room -= 1
                # Re-adding a previously DELETED keyword reactivates it (was a
                # bug: dedup found the hidden row and skipped → it stayed
                # deleted and never came back).
                existing.is_active = True
                active_count += 1
                reactivated.append({"keyword": key, "device": device})
            else:
                skipped.append(key)
            continue
        if not _room_left():
            over_limit.append(key)
            continue
        if acc_room is not None:
            acc_room -= 1
        active_count += 1
        from app.utils.keyword_intent import classify_intent
        tk = TrackedKeyword(
            workspace_id=workspace_id, keyword=key, site=site,
            device=device, search_location=location, is_active=True,
            search_intent=classify_intent(key),
            tags=(kw_tags or None),
        )
        db.add(tk)
        added.append({"keyword": key, "device": device})
    db.commit()

    # Auto-create RankCheckSchedule nếu chưa có cho workspace này
    if site and (added or reactivated):
        _ensure_schedule(db, workspace_id, site)

    return {
        "added": added + reactivated,
        "new": len(added),
        "reactivated": len(reactivated),
        "skipped": len(skipped),
        "skipped_keywords": skipped,
        "over_limit": len(over_limit),
        "over_limit_keywords": over_limit[:100],
        "limit": limit or None,
    }


def _ensure_schedule(db: Session, workspace_id: int, site: str) -> None:
    """Tạo RankCheckSchedule (smart) nếu chưa tồn tại cho workspace+site."""
    existing = db.query(RankCheckSchedule).filter(
        RankCheckSchedule.workspace_id == workspace_id,
        RankCheckSchedule.site == site,
    ).first()
    if not existing:
        db.add(RankCheckSchedule(
            workspace_id=workspace_id,
            site=site,
            frequency=CheckFrequency.smart,
            is_active=True,
        ))
        db.commit()
        logger.info("[RankTracker] Auto-created schedule for ws=%d site=%s", workspace_id, site)
    elif not existing.is_active:
        existing.is_active = True
        db.commit()


def bootstrap_all_schedules(db: Session) -> dict:
    """
    Tạo RankCheckSchedule (smart) cho mọi workspace đang có keywords tracked
    nhưng chưa có schedule. Gọi 1 lần để kick-off.
    """
    pairs = (
        db.query(TrackedKeyword.workspace_id, TrackedKeyword.site)
        .filter(TrackedKeyword.is_active == True, TrackedKeyword.site.isnot(None))
        .distinct()
        .all()
    )

    created = 0
    already = 0
    for workspace_id, site in pairs:
        existing = db.query(RankCheckSchedule).filter(
            RankCheckSchedule.workspace_id == workspace_id,
            RankCheckSchedule.site == site,
        ).first()
        if existing:
            already += 1
            continue
        db.add(RankCheckSchedule(
            workspace_id=workspace_id,
            site=site,
            frequency=CheckFrequency.smart,
            is_active=True,
        ))
        created += 1

    db.commit()
    logger.info("[Bootstrap] Created %d schedules, %d already existed", created, already)
    return {"created": created, "already_existed": already, "total_sites": len(pairs)}


def _build_weekly_trend(db: Session, workspace_id: int, weeks: int = 8) -> list[dict]:
    """
    Trả về list dữ liệu phân phối position theo từng tuần (8 tuần gần nhất).
    Mỗi phần tử: { week, top3, top4_10, top11_20, top21_50, top51_100, unranked, total }
    Logic: lấy snapshot cuối mỗi tuần (latest checked_at per keyword per week).
    """
    from datetime import timedelta
    from sqlalchemy import func

    now_dt = datetime.now(timezone.utc)
    cutoff = now_dt - timedelta(weeks=weeks)

    histories = (
        db.query(RankHistory)
        .filter(
            RankHistory.workspace_id == workspace_id,
            RankHistory.checked_at >= cutoff,
        )
        .order_by(RankHistory.checked_at)
        .all()
    )

    if not histories:
        return []

    # Gom theo tuần ISO (year-week)
    from collections import defaultdict
    week_data: dict = defaultdict(dict)  # {week_label: {kw_id: latest_position}}

    for h in histories:
        dt = h.checked_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        iso = dt.isocalendar()
        week_label = f"{iso[0]}-W{iso[1]:02d}"
        # Giữ entry mới nhất (histories đã sort tăng dần → ghi đè là đúng)
        week_data[week_label][h.tracked_keyword_id] = h.position

    result = []
    for week_label in sorted(week_data.keys()):
        positions = week_data[week_label].values()
        t3 = sum(1 for p in positions if p and p <= 3)
        t4 = sum(1 for p in positions if p and 4 <= p <= 10)
        t11 = sum(1 for p in positions if p and 11 <= p <= 20)
        t21 = sum(1 for p in positions if p and 21 <= p <= 50)
        t51 = sum(1 for p in positions if p and 51 <= p <= 100)
        unranked = sum(1 for p in positions if not p)
        result.append({
            "week": week_label,
            "top3": t3,
            "top4_10": t4,
            "top11_20": t11,
            "top21_50": t21,
            "top51_100": t51,
            "unranked": unranked,
            "total": len(week_data[week_label]),
        })
    return result


def get_dashboard(db: Session, workspace_id: int) -> dict:
    """Get rank tracker dashboard data."""
    keywords = (
        db.query(TrackedKeyword)
        .filter(TrackedKeyword.workspace_id == workspace_id, TrackedKeyword.is_active == True)
        .order_by(TrackedKeyword.current_position)
        .all()
    )

    ranked = [k for k in keywords if k.current_position and k.current_position > 0]
    top3   = [k for k in ranked if k.current_position <= 3]
    top4_10  = [k for k in ranked if 4  <= k.current_position <= 10]
    top11_20 = [k for k in ranked if 11 <= k.current_position <= 20]
    top21_50 = [k for k in ranked if 21 <= k.current_position <= 50]
    top51_100= [k for k in ranked if 51 <= k.current_position <= 100]
    top10 = [k for k in ranked if k.current_position <= 10]
    top20 = [k for k in ranked if k.current_position <= 20]
    improving = [k for k in keywords if (k.change_7d or 0) > 0]
    declining = [k for k in keywords if (k.change_7d or 0) < 0]

    avg_pos = sum(k.current_position for k in ranked) / len(ranked) if ranked else 0

    best_mover = max(keywords, key=lambda k: k.change_7d or 0, default=None)
    worst_mover = min(keywords, key=lambda k: k.change_7d or 0, default=None)

    from datetime import timedelta
    now_dt = datetime.now(timezone.utc)
    cutoff = now_dt - timedelta(days=7)
    histories = (
        db.query(RankHistory)
        .filter(RankHistory.workspace_id == workspace_id, RankHistory.checked_at >= cutoff)
        .order_by(RankHistory.checked_at.desc())
        .all()
    )
    history_by_kw = {}
    for h in histories:
        history_by_kw.setdefault(h.tracked_keyword_id, []).append({
            "date": str(h.checked_at),
            "position": h.position
        })

    # Weekly trend: lấy 8 tuần gần nhất từ rank_history
    weekly_trend = _build_weekly_trend(db, workspace_id, weeks=8)

    keywords_list = []
    
    # CTR estimation per position for Share of Voice
    CTR_ESTIMATES = {
        1: 0.30, 2: 0.15, 3: 0.10, 4: 0.07, 5: 0.05,
        6: 0.04, 7: 0.03, 8: 0.02, 9: 0.015, 10: 0.01
    }
    sov_total = 0.0
    sov_potential = 0.0

    for k in keywords:
        kw_data = _kw_to_dict(k)
        kw_data["history"] = history_by_kw.get(k.id, [])
        keywords_list.append(kw_data)
        
        vol = (k.search_volume or 0)
        sov_potential += vol * 0.30  # Max SoV is if rank=1
        pos = k.current_position
        if pos and 1 <= pos <= 10:
            sov_total += vol * CTR_ESTIMATES.get(pos, 0.0)
            
    sov_percentage = round((sov_total / sov_potential * 100) if sov_potential > 0 else 0, 2)

    # SERP feature summary across all active keywords
    feature_counts: dict = {}
    for k in keywords:
        for f in (k.serp_features or []):
            feature_counts[f] = feature_counts.get(f, 0) + 1

    unranked_count = len(keywords) - len(ranked)
    # Split unranked → dropped (had a rank before) vs never-ranked
    dropped_count = sum(
        1 for k in keywords
        if k.current_position is None and k.best_position is not None
    )
    not_ranked_count = unranked_count - dropped_count
    return {
        "workspace_id": workspace_id,
        "total_tracked": len(keywords),
        "total_ranked": len(ranked),
        # Detailed position distribution buckets (Semrush-style)
        "distribution": {
            "top3":      len(top3),
            "top4_10":   len(top4_10),
            "top11_20":  len(top11_20),
            "top21_50":  len(top21_50),
            "top51_100": len(top51_100),
            "unranked":  unranked_count,
        },
        # Legacy compat fields
        "top_3_count": len(top3),
        "top_10_count": len(top10),
        "top_20_count": len(top20),
        "outside_20": len(ranked) - len(top20),
        "dropped_count": dropped_count,
        "not_ranked_count": not_ranked_count,
        "avg_position": round(avg_pos, 1),
        "improving_count": len(improving),
        "declining_count": len(declining),
        "stable_count": len(keywords) - len(improving) - len(declining),
        "sov_percentage": sov_percentage,
        "sov_total_estimated_traffic": round(sov_total),
        "weekly_trend": weekly_trend,
        "keywords": keywords_list,
        "serp_feature_summary": {
            "featured_snippet_count": feature_counts.get("featured_snippet", 0),
            "ai_overview_count": feature_counts.get("ai_overview", 0),
            "paa_count": feature_counts.get("paa", 0),
            "local_pack_count": feature_counts.get("local_pack", 0),
            "owned_featured_count": feature_counts.get("owns_featured", 0),
            "sitelinks_count": feature_counts.get("sitelinks", 0),
            "image_pack_count": feature_counts.get("image_pack", 0),
            "video_count": feature_counts.get("video", 0),
            "knowledge_graph_count": feature_counts.get("knowledge_graph", 0),
        },
    }


async def check_ranks(db: Session, workspace_id: int, keyword_ids: list[int] = None) -> dict:
    """
    Check SERP positions via DataForSEO — BATCH mode (100 keywords/request).
    Nhanh hơn 10-20x so với sequential (83 keywords ~5s thay vì ~83s).
    """
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise ValueError("Workspace không tồn tại")

    domain = ws.site_url.replace("https://", "").replace("http://", "").rstrip("/")

    query = db.query(TrackedKeyword).filter(
        TrackedKeyword.workspace_id == workspace_id, TrackedKeyword.is_active == True
    )
    if keyword_ids:
        query = query.filter(TrackedKeyword.id.in_(keyword_ids))
    keywords = query.all()

    if not keywords:
        return {"checked": 0, "total": 0, "errors": []}

    checked = 0
    errors = []
    now = datetime.now(timezone.utc)

    # ── DataForSEO: MỘT task mỗi lời gọi, nhiều lời gọi chạy song song ──
    #
    # Gửi nhiều task trong một request bị tài khoản từ chối:
    #   status_code 40000 "You can set only one task at a time"
    # và chỉ task ĐẦU TIÊN được xử lý. Bản cũ gửi 10 task/request nên 9/10 từ
    # khoá lặng lẽ không bao giờ được kiểm tra — không báo lỗi, không ghi gì.
    # Đo trực tiếp trên tài khoản thật ngày 21-09-2026.
    import asyncio

    CONCURRENCY = 5   # số REQUEST chạy song song, mỗi request đúng 1 task
    for batch_start in range(0, len(keywords), CONCURRENCY):
        batch = keywords[batch_start: batch_start + CONCURRENCY]
        # Dùng tag = str(kw.id) để match kết quả — batch không đảm bảo thứ tự
        kw_map = {str(kw.id): kw for kw in batch}
        payloads = [[{
            "keyword": kw.keyword,
            "tag": str(kw.id),
            "location_name": kw.search_location or "Vietnam",
            "language_name": "Vietnamese",
            "device": kw.device or "desktop",
            "depth": 100,  # top 100 — capture keywords ranking 21-100
        }] for kw in batch]

        responses = await asyncio.gather(
            *[_dataforseo_serp(pl) for pl in payloads], return_exceptions=True
        )

        tasks = []
        for kw, resp in zip(batch, responses):
            if isinstance(resp, BaseException):
                errors.append(f"{kw.keyword}: {resp}")
                logger.error("DataForSEO lỗi cho '%s': %s", kw.keyword, resp)
                continue
            tasks.extend(resp.get("tasks") or [])

        # Log summary cho debug
        status_counts: dict = {}
        for t in tasks:
            sc = t.get("status_code", 0)
            status_counts[sc] = status_counts.get(sc, 0) + 1
        logger.info("[DataForSEO] nhóm=%d task=%d trạng thái=%s", batch_start, len(tasks), status_counts)

        for task in tasks:
            # Bỏ qua task lỗi — không update position, giữ nguyên data cũ
            task_status = task.get("status_code", 20000)
            if task_status != 20000:
                logger.warning("[DataForSEO] task error status=%d msg=%s",
                               task_status, task.get("status_message", ""))
                continue

            tag = task.get("data", {}).get("tag") or task.get("tag", "")
            kw = kw_map.get(str(tag))
            if not kw:
                kw_str = task.get("data", {}).get("keyword", "")
                kw = next((k for k in batch if k.keyword == kw_str), None)
            if not kw:
                continue
            try:
                items = (task.get("result", [{}])[0].get("items", [])
                         if task.get("result") else [])
                # Không có items (Google trả empty) → bỏ qua, giữ data cũ
                if not items:
                    logger.debug("[DataForSEO] empty result for '%s', keeping previous position", kw.keyword)
                    continue

                position = None
                ranking_url = None
                features: list[str] = []

                for item in items:
                    itype = item.get("type", "")
                    idom  = item.get("domain", "") or ""
                    iurl  = item.get("url", "") or ""

                    if itype == "organic" and domain_matches(domain, idom or iurl) and position is None:
                        position    = item.get("rank_group")
                        ranking_url = iurl

                    if itype == "featured_snippet":
                        features.append("featured_snippet")
                        if domain_matches(domain, idom or iurl):
                            features.append("owns_featured")
                            kw.has_featured_snippet = True
                            kw.featured_snippet_owner = idom or iurl

                    if itype in ("people_also_ask", "people_also_search"):
                        features.append("paa")
                        kw.has_paa = True

                    if itype == "local_pack":
                        features.append("local_pack")

                    if itype == "knowledge_graph":
                        features.append("knowledge_graph")

                    # New SERP features (Sitelinks / Image Pack / Video)
                    if itype == "images":
                        features.append("image_pack")
                        kw.has_image_pack = True

                    if itype in ("video", "youtube"):
                        features.append("video")

                    # Sitelinks: top-level item OR nested in an organic result
                    if itype == "sitelinks" or (itype == "organic" and item.get("links")):
                        features.append("sitelinks")

                    if itype == "ai_overview":
                        features.append("ai_overview")
                        # Kiểm tra workspace domain có là nguồn trong AI Overview không
                        ai_sources = item.get("items") or item.get("sources") or []
                        for src in ai_sources:
                            src_dom = src.get("domain", "") or src.get("url", "") or ""
                            if domain_matches(domain, src_dom):
                                features.append("cited_in_aio")
                                break

                # Update TrackedKeyword
                kw.previous_position = kw.current_position
                kw.current_position  = position
                if position and (not kw.best_position or position < kw.best_position):
                    kw.best_position = position
                kw.ranking_url   = ranking_url
                kw.last_checked  = now
                kw.serp_features = list(set(features))
                kw.domain_featured = "owns_featured" in features
                # Classify search intent once (rule-based, free)
                if not kw.search_intent:
                    from app.utils.keyword_intent import classify_intent
                    kw.search_intent = classify_intent(kw.keyword)

                if kw.previous_position and position:
                    kw.change_7d = kw.previous_position - position

                db.add(RankHistory(
                    tracked_keyword_id=kw.id,
                    workspace_id=workspace_id,
                    keyword=kw.keyword,
                    position=position,
                    ranking_url=ranking_url,
                    device=kw.device,
                    checked_at=now,
                    serp_features=kw.serp_features,
                ))
                checked += 1

            except Exception as e:
                errors.append(f"{kw.keyword}: {e}")
                logger.error("Error processing result for '%s': %s", kw.keyword, e)

    # ── Backfill Volume + KD via DataForSEO (only keywords still missing them) ──
    # Volume and KD are fetched + committed INDEPENDENTLY so a failure in one
    # (e.g. KD endpoint hiccup) never rolls back the other.
    need = [k for k in keywords
            if (k.search_volume in (None, 0) and k.volume_updated_at is None)
            or k.keyword_difficulty is None]
    if need:
        from app.services.dataforseo_service import DataForSEOService
        svc = DataForSEOService()
        if svc._configured:
            terms = [k.keyword for k in need]
            # Volume / CPC / competition
            try:
                vol_map = {r["keyword"].lower(): r for r in await svc.get_keyword_data(terms)}
                for k in need:
                    vr = vol_map.get(k.keyword.lower())
                    if vr:
                        k.search_volume = vr.get("search_volume") or 0
                        k.cpc = vr.get("cpc") or k.cpc
                        k.competition = vr.get("competition") or k.competition
                        k.volume_updated_at = now
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning("Volume backfill skipped: %s", e)
            # KD (separate — Labs endpoint can fail independently)
            try:
                kd_map = {r["keyword"].lower(): r for r in await svc.get_keyword_difficulty(terms)}
                for k in need:
                    kr = kd_map.get(k.keyword.lower())
                    if kr and kr.get("difficulty") is not None:
                        k.keyword_difficulty = kr["difficulty"]
                db.commit()
            except Exception as e:
                db.rollback()
                logger.warning("KD backfill skipped: %s", e)

    db.commit()
    logger.info("[DataForSEO] ws=%d checked=%d/%d errors=%d",
                workspace_id, checked, len(keywords), len(errors))
    return {"checked": checked, "total": len(keywords), "errors": errors}


def get_rank_history(db: Session, keyword_id: int, days: int = 30) -> list[dict]:
    """Get rank history for a keyword."""
    cutoff = datetime.now(timezone.utc) - __import__("datetime").timedelta(days=days)
    entries = (
        db.query(RankHistory)
        .filter(RankHistory.tracked_keyword_id == keyword_id, RankHistory.checked_at >= cutoff)
        .order_by(RankHistory.checked_at)
        .all()
    )
    return [{"position": e.position, "checked_at": str(e.checked_at), "ranking_url": e.ranking_url}
            for e in entries]


async def check_competitor_ranks(db: Session, workspace_id: int,
                                   competitor_domains: list[str]) -> list[dict]:
    """Check competitor rankings for same keywords."""
    keywords = (
        db.query(TrackedKeyword)
        .filter(TrackedKeyword.workspace_id == workspace_id, TrackedKeyword.is_active == True)
        .all()
    )
    results = []
    for kw in keywords:
        latest_hist = db.query(RankHistory).filter(
            RankHistory.tracked_keyword_id == kw.id
        ).order_by(RankHistory.checked_at.desc()).first()
        
        comp_positions = {comp: None for comp in competitor_domains}
        if latest_hist and latest_hist.top_100:
            for item in latest_hist.top_100:
                domain = item.get("domain", "").lower()
                for comp in competitor_domains:
                    if comp.lower() in domain and comp_positions[comp] is None:
                        comp_positions[comp] = item.get("position")
                        
        for comp in competitor_domains:
            results.append({
                "keyword": kw.keyword,
                "competitor_domain": comp,
                "your_position": kw.current_position,
                "competitor_position": comp_positions[comp]
            })
    return results


def _kw_to_dict(k: TrackedKeyword) -> dict:
    return {
        "id": k.id, "keyword": k.keyword, "cluster_name": k.cluster_name,
        "is_pillar": k.is_pillar, "current_position": k.current_position,
        "previous_position": k.previous_position, "best_position": k.best_position,
        "change_7d": k.change_7d or 0, "search_volume": k.search_volume,
        "competition": k.competition, "cpc": k.cpc,
        "keyword_difficulty": k.keyword_difficulty,
        "search_intent": k.search_intent,
        "tags": k.tags or [],
        "device": k.device, "ranking_url": k.ranking_url,
        "has_featured_snippet": k.has_featured_snippet,
        "featured_snippet_owner": k.featured_snippet_owner,
        "has_paa": k.has_paa, "paa_count": k.paa_count,
        # dropped = had a rank before, lost it now
        "dropped": k.current_position is None and k.best_position is not None,
        "serp_features": k.serp_features or [],
        "last_checked": str(k.last_checked) if k.last_checked else None,
    }

async def check_serp_rankings(keywords: list[str], site: str, api_key: str) -> list[dict]:
    """Check SERP tracking for Google Search using actual SerpAPI."""
    import httpx
    import asyncio
    
    results = []
    domain_to_check = site.replace("https://", "").replace("http://", "").rstrip("/")
    
    async def fetch_serp(client: httpx.AsyncClient, kw: str):
        # Query SerpAPI
        # params: q, location, gl=vn, hl=vi, google_domain=google.com.vn, api_key
        url = "https://serpapi.com/search.json"
        params = {
            "q": kw,
            "location": "Vietnam",
            "gl": "vn",
            "hl": "vi",
            "google_domain": "google.com.vn",
            "api_key": api_key,
            "num": 100 # check top 100
        }
        
        try:
            resp = await client.get(url, params=params, timeout=30.0)
            data = resp.json()
            organic = data.get("organic_results", [])
            
            position = None
            ranking_url = None
            
            for item in organic:
                link = item.get("link", "")
                if domain_to_check in link:
                    position = item.get("position")
                    ranking_url = link
                    break
                    
            features = parse_serp_features(data, domain_to_check)
            
            results.append({
                "keyword": kw,
                "position": position,
                "ranking_url": ranking_url,
                "serp_features": features
            })
        except Exception as e:
            logger.error(f"Failed to check SerpAPI for {kw}: {e}")
            results.append({
                "keyword": kw,
                "position": None,
                "ranking_url": None,
                "serp_features": []
            })

    async with httpx.AsyncClient() as client:
        # Run queries concurrently
        tasks = [fetch_serp(client, kw) for kw in keywords]
        await asyncio.gather(*tasks)
        
    # Fetch search volumes
    volumes = await fetch_keyword_volumes(keywords, api_key)
    
    # Merge volumes into results
    for item in results:
        item["volume"] = volumes.get(item["keyword"], None)
        
    return results


async def fetch_keyword_volumes(
    keywords: list[str],
    api_key: str,
    location: str = "Vietnam",
) -> dict[str, int]:
    """
    Lấy search volume từ ValueSERP
    Keywords Research endpoint.
    """
    if not api_key:
        return {}

    try:
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.get(
                "https://api.valueserp.com/keywords",
                params={
                    "api_key":  api_key,
                    "keywords": ",".join(keywords),
                    "location": location,
                    "gl":       "vn",
                    "hl":       "vi",
                },
            )
            data = res.json()

        volumes = {}
        for item in data.get("keywords_results", []):
            kw  = item.get("keyword", "")
            vol = item.get("search_volume", 0) or 0
            volumes[kw] = vol

        return volumes

    except Exception as e:
        logger.error(f"Failed to fetch volumes: {e}")
        return {}


def parse_serp_features(
    serp_response: dict,
    domain: str,
) -> list[str]:
    """
    Extract SERP features có mặt trong kết quả.
    """
    features = []

    if serp_response.get("featured_snippet"):
        fs = serp_response["featured_snippet"]
        features.append("Featured Snippet")
        # Check nếu domain mình được featured
        if domain in fs.get("link", ""):
            features.append("⭐ Featured")

    if serp_response.get("ai_overview"):
        features.append("AI Overview")

    if serp_response.get("local_results"):
        features.append("Local Pack")

    if serp_response.get("knowledge_graph"):
        features.append("Knowledge Graph")

    if serp_response.get("top_stories"):
        features.append("Top Stories")

    if serp_response.get("people_also_ask"):
        features.append("PAA")

    if serp_response.get("shopping_results"):
        features.append("Shopping")

    if serp_response.get("videos"):
        features.append("Videos")

    return features


def get_serp_feature_history(db: Session, workspace_id: int, days: int = 30) -> dict:
    """
    Phân tích lịch sử SERP features theo thời gian cho workspace.
    Trả về: timeline per keyword, danh sách events win/loss, AI Overview risk keywords.
    """
    import datetime as dt
    cutoff = datetime.now(timezone.utc) - dt.timedelta(days=days)

    histories = (
        db.query(RankHistory)
        .filter(
            RankHistory.workspace_id == workspace_id,
            RankHistory.checked_at >= cutoff,
        )
        .order_by(RankHistory.checked_at)
        .all()
    )

    # Group by keyword → build timeline
    by_keyword: dict[str, list[dict]] = {}
    for h in histories:
        entry = {
            "date": h.checked_at.date().isoformat() if h.checked_at else "",
            "features": h.serp_features or [],
            "position": h.position,
        }
        by_keyword.setdefault(h.keyword, []).append(entry)

    # Detect feature change events between consecutive checks
    events: list[dict] = []
    for kw, timeline in by_keyword.items():
        for i in range(1, len(timeline)):
            prev_features = set(timeline[i - 1]["features"])
            curr_features = set(timeline[i]["features"])
            gained = curr_features - prev_features
            lost = prev_features - curr_features
            if gained or lost:
                events.append({
                    "keyword": kw,
                    "date": timeline[i]["date"],
                    "gained": list(gained),
                    "lost": list(lost),
                    "position": timeline[i]["position"],
                })

    # AI Overview risk: keywords where ai_overview appears in ≥60% of checks
    ai_risk_keywords: list[str] = []
    for kw, timeline in by_keyword.items():
        if not timeline:
            continue
        ai_count = sum(1 for t in timeline if "ai_overview" in t["features"] or "AI Overview" in t["features"])
        if ai_count / len(timeline) >= 0.6:
            ai_risk_keywords.append(kw)

    # Featured snippet opportunities: currently have featured_snippet but don't own it
    fs_opportunities: list[dict] = []
    keywords_now = (
        db.query(TrackedKeyword)
        .filter(
            TrackedKeyword.workspace_id == workspace_id,
            TrackedKeyword.is_active == True,
        )
        .all()
    )
    for k in keywords_now:
        features = k.serp_features or []
        has_fs = "featured_snippet" in features or "Featured Snippet" in features
        owns_fs = "owns_featured" in features or k.domain_featured
        if has_fs and not owns_fs and k.current_position and k.current_position <= 10:
            fs_opportunities.append({
                "keyword": k.keyword,
                "position": k.current_position,
                "search_volume": k.search_volume,
                "featured_snippet_owner": k.featured_snippet_owner,
            })

    # Weekly trend: đếm số keywords có mỗi feature theo từng tuần
    TRACKED_FEATURES = ["ai_overview", "featured_snippet", "owns_featured", "paa", "local_pack", "sitelinks", "image_pack", "video", "knowledge_graph"]
    from collections import defaultdict
    week_kw: dict = defaultdict(lambda: defaultdict(set))  # {week: {feature: set(keywords)}}

    for h in histories:
        if not h.checked_at:
            continue
        dt = h.checked_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        iso = dt.isocalendar()
        week = f"{iso[0]}-W{iso[1]:02d}"
        for f in (h.serp_features or []):
            f_key = f.lower().replace(" ", "_")
            if f_key in TRACKED_FEATURES:
                week_kw[week][f_key].add(h.keyword)

    weekly_trend = []
    for week in sorted(week_kw.keys()):
        entry: dict = {"week": week}
        for f in TRACKED_FEATURES:
            entry[f] = len(week_kw[week].get(f, set()))
        weekly_trend.append(entry)

    return {
        "days": days,
        "timeline": by_keyword,
        "events": sorted(events, key=lambda e: e["date"], reverse=True),
        "ai_risk_keywords": ai_risk_keywords,
        "fs_opportunities": fs_opportunities,
        "total_events": len(events),
        "weekly_trend": weekly_trend,
        "current_summary": {
            "ai_overview": sum(1 for k in keywords_now if "ai_overview" in (k.serp_features or [])),
            "featured_snippet": sum(1 for k in keywords_now if "featured_snippet" in (k.serp_features or [])),
            "owns_featured": sum(1 for k in keywords_now if "owns_featured" in (k.serp_features or []) or k.domain_featured),
            "paa": sum(1 for k in keywords_now if "paa" in (k.serp_features or [])),
            "local_pack": sum(1 for k in keywords_now if "local_pack" in (k.serp_features or [])),
            "sitelinks": sum(1 for k in keywords_now if "sitelinks" in (k.serp_features or [])),
        },
    }


def detect_serp_feature_changes(
    db: Session,
    workspace_id: int,
    keyword: str,
    new_features: list,
    prev_features: list,
    site: str = "",
) -> list:
    """
    Tạo RankAlert khi SERP features thay đổi (Featured Snippet win/loss, AI Overview appeared).
    Gọi sau mỗi keyword check trong /check-ranks.
    """
    from app.models.rank_tracker import RankAlert

    prev_set = set(prev_features or [])
    curr_set = set(new_features or [])

    alerts_to_create = []

    # Featured Snippet won
    if "owns_featured" in curr_set and "owns_featured" not in prev_set:
        alerts_to_create.append(RankAlert(
            workspace_id=workspace_id,
            site=site,
            keyword=keyword,
            alert_type="won_featured_snippet",
            severity="high",
            message=f'"{keyword}": Bạn vừa giành được Featured Snippet! 🏆',
        ))

    # Featured Snippet lost
    if "owns_featured" in prev_set and "owns_featured" not in curr_set:
        alerts_to_create.append(RankAlert(
            workspace_id=workspace_id,
            site=site,
            keyword=keyword,
            alert_type="lost_featured_snippet",
            severity="high",
            message=f'"{keyword}": Bạn vừa mất Featured Snippet! ⚠️',
        ))

    # AI Overview appeared (traffic risk)
    ai_curr = "ai_overview" in curr_set or "AI Overview" in curr_set
    ai_prev = "ai_overview" in prev_set or "AI Overview" in prev_set
    if ai_curr and not ai_prev:
        alerts_to_create.append(RankAlert(
            workspace_id=workspace_id,
            site=site,
            keyword=keyword,
            alert_type="ai_overview_appeared",
            severity="medium",
            message=f'"{keyword}": AI Overview xuất hiện — nguy cơ giảm CTR 🤖',
        ))

    # AI Overview disappeared (opportunity restored)
    if ai_prev and not ai_curr:
        alerts_to_create.append(RankAlert(
            workspace_id=workspace_id,
            site=site,
            keyword=keyword,
            alert_type="ai_overview_disappeared",
            severity="info",
            message=f'"{keyword}": AI Overview biến mất — cơ hội tăng traffic ✅',
        ))

    # PAA appeared
    if "paa" in curr_set and "paa" not in prev_set:
        alerts_to_create.append(RankAlert(
            workspace_id=workspace_id,
            site=site,
            keyword=keyword,
            alert_type="new_paa",
            severity="info",
            message=f'"{keyword}": People Also Ask xuất hiện — cơ hội tối ưu FAQ ❓',
        ))

    # Generic SERP feature change (any add/remove not already alerted above)
    handled = {"owns_featured", "ai_overview", "paa", "AI Overview"}
    changed = (curr_set ^ prev_set) - handled
    if changed and prev_set:  # skip first-ever check (prev empty)
        alerts_to_create.append(RankAlert(
            workspace_id=workspace_id,
            site=site,
            keyword=keyword,
            alert_type="serp_feature_change",
            severity="info",
            message=f'"{keyword}": SERP features thay đổi ({", ".join(sorted(changed))})',
        ))

    for alert in alerts_to_create:
        try:
            db.add(alert)
        except Exception:
            pass

    # Return the created alerts so schedulers can optionally Telegram the
    # high-value ones (route callers simply ignore the return value).
    return alerts_to_create

