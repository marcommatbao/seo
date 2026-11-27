"""
GenSeo AI — Rank Tracker Routes  ★  Module 8 v6.0
====================================================
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.models.auth import User
from app.middleware.auth_middleware import (
    require_platform_admin,
    require_admin, require_workspace_access, assert_workspace_access, get_current_active_user,
)
from app.services import rank_tracker_service
from app.schemas.rank_tracker import AddKeywordsRequest, CheckRanksRequest, CompetitorCompareRequest, AddAnnotationRequest

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _has_workspace_access(workspace_id: int, user: User) -> bool:
    """Boolean wrapper for bulk operations that should silently skip
    inaccessible rows rather than fail the whole batch with a 403."""
    try:
        assert_workspace_access(workspace_id, user)
        return True
    except HTTPException:
        return False


@router.get("/dashboard/{workspace_id}")
def rank_dashboard(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Rank tracker dashboard — tổng quan rankings."""
    return rank_tracker_service.get_dashboard(db, workspace_id)



@router.get("/gsc-overview/{workspace_id}")
async def gsc_organic_overview(
    workspace_id: int = Depends(require_workspace_access),
    days: int = 28,
    db: Session = Depends(get_db),
):
    """
    Kéo toàn bộ keywords từ GSC (miễn phí, max 50K).
    Trả về distribution stats + top 500 keywords theo impressions.
    """
    from app.models.workspace import Workspace
    from app.integrations.gsc_client import get_organic_overview

    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    # Ưu tiên sc-domain: (nhiều data nhất) → gsc_property → tự tạo từ site_url
    site_url = ws.gsc_property
    if not site_url and ws.site_url:
        from urllib.parse import urlparse
        domain = urlparse(ws.site_url).netloc.lstrip("www.")
        site_url = f"sc-domain:{domain}"
    if not site_url:
        raise HTTPException(status_code=400, detail="Workspace chưa có site_url")

    return await get_organic_overview(
        site_url=site_url,
        workspace_id=workspace_id,
        days=days,
    )


@router.post("/keywords")
def add_keywords(req: AddKeywordsRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Thêm keywords để track ranking."""
    assert_workspace_access(req.workspace_id, current_user)
    res = rank_tracker_service.add_keywords(
        db, req.workspace_id, req.keywords, req.device, req.location,
        tags=req.tags, keyword_tags=req.keyword_tags,
    )
    # Back-compat keys (added/total_added) + new dedup feedback.
    return {
        "added": res["added"],
        "total_added": len(res["added"]),
        "new": res["new"],
        "reactivated": res["reactivated"],
        "skipped": res["skipped"],
        "skipped_keywords": res["skipped_keywords"],
    }


@router.delete("/keywords/{keyword_id}")
def remove_keyword(keyword_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Xóa keyword khỏi danh sách theo dõi."""
    from app.models.rank_tracker import TrackedKeyword
    kw = db.query(TrackedKeyword).filter(TrackedKeyword.id == keyword_id).first()
    if kw:
        assert_workspace_access(kw.workspace_id, current_user)
        kw.is_active = False
        db.commit()
        return {"success": True, "keyword": kw.keyword}
    return {"success": False, "error": "Keyword không tồn tại"}


@router.post("/check")
async def check_ranks(req: CheckRanksRequest, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """Trigger rank check cho keywords (DataForSEO SERP API). Yêu cầu admin — tốn DataForSEO credits."""
    return await rank_tracker_service.check_ranks(db, req.workspace_id, req.keyword_ids)


@router.post("/check-ranks")
async def check_ranks_manual(
    payload: __import__("app.schemas.rank_tracker", fromlist=[""]).CheckRanksManualRequest,
    workspace_id: int = Query(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin)
):
    assert_workspace_access(workspace_id, _, db)  # admin chỉ chạy cho website của khách mình
    try:
        return await _check_ranks_manual_impl(payload, workspace_id, db)
    except HTTPException:
        raise
    except Exception as e:
        import logging, traceback
        logging.getLogger(__name__).error(
            "check_ranks_manual failed: %s\n%s", e, traceback.format_exc()
        )
        raise HTTPException(500, f"Rank check failed: {type(e).__name__}: {e}")


async def _check_ranks_manual_impl(payload, workspace_id: int, db):
    from datetime import datetime, timezone
    from app.services.serp_service import check_keywords_batch, fetch_search_volumes, get_valueserp_key
    from app.config import get_settings

    settings = get_settings()
    use_dataforseo = False

    # ── Chọn SERP provider: ValueSERP → DataForSEO fallback ──────
    if not get_valueserp_key():
        use_dataforseo = True

    # Keywords rỗng → dùng DataForSEO check toàn workspace
    if not payload.keywords:
        if settings.DATAFORSEO_LOGIN and settings.DATAFORSEO_PASSWORD:
            result = await rank_tracker_service.check_ranks(db, workspace_id)
            return {"results": [], "total": result.get("checked", 0), "provider": "dataforseo", **result}
        raise HTTPException(400, "Không có keyword nào để check")

    if use_dataforseo:
        # DataForSEO path
        if not settings.DATAFORSEO_LOGIN or not settings.DATAFORSEO_PASSWORD:
            raise HTTPException(500, "Chưa cấu hình API Key. Thêm VALUESERP_API_KEY hoặc DATAFORSEO_LOGIN vào .env")
        result = await rank_tracker_service.check_ranks(db, workspace_id)
        return {"results": [], "total": result.get("checked", 0), "provider": "dataforseo", **result}

    # ── ValueSERP path ─────────────────────────────────────────
    domain = payload.site.replace("https://", "").replace("http://", "").rstrip("/")
    results = await check_keywords_batch(keywords=payload.keywords, domain=domain)

    # check_keywords_batch isolates per-keyword failures (a single bad
    # keyword no longer aborts the whole batch) — but if EVERY keyword
    # failed with the same "credits exhausted" signal, that's a real
    # account-level outage: auto-fallback to DataForSEO for the whole batch,
    # same as the old exception-based path used to do.
    failed = [r for r in results if r.get("error")]
    if failed and len(failed) == len(results):
        combined_err = " ".join(str(r["error"]).lower() for r in failed)
        if any(s in combined_err for s in ("credits", "top up", "subscribe")):
            if settings.DATAFORSEO_LOGIN and settings.DATAFORSEO_PASSWORD:
                result = await rank_tracker_service.check_ranks(db, workspace_id)
                return {"results": [], "total": result.get("checked", 0), "provider": "dataforseo", **result}
        raise HTTPException(400, f"Lỗi SERP API: {failed[0]['error']}")

    # ── Fetch search volumes song song ────
    volumes = await fetch_search_volumes(payload.keywords)

    from app.models.rank_tracker import TrackedKeyword, RankHistory

    # ── Lưu vào DB ────────────────────────
    for r in results:
        tk = db.query(TrackedKeyword).filter(
            TrackedKeyword.workspace_id == workspace_id,
            TrackedKeyword.keyword == r["keyword"]
        ).first()

        if not tk:
            continue

        tk.previous_position = tk.current_position
        tk.current_position = r["position"]
        if tk.current_position and (not tk.best_position or tk.current_position < tk.best_position):
            tk.best_position = tk.current_position
        tk.ranking_url = r.get("url")
        tk.is_cannibalized = r.get("is_cannibalization", False)
        tk.cannibalized_urls = r.get("cannibalized_urls", None)

        # Volume (now returns {volume, competition, cpc, trend})
        vol_data = volumes.get(r["keyword"], {})
        if vol_data.get("volume") is not None:
            tk.search_volume = vol_data["volume"]
        if vol_data.get("competition"):
            tk.competition = vol_data["competition"]
        if vol_data.get("cpc") is not None:
            tk.cpc = vol_data["cpc"]

        # SERP features (snake_case from serp_service)
        features = r.get("features", [])
        prev_features = list(tk.serp_features or [])  # capture before update for alert detection

        tk.has_featured_snippet = "featured_snippet" in features or "owns_featured" in features
        if "owns_featured" in features:
            tk.featured_snippet_owner = payload.site
        tk.has_paa = "paa" in features
        tk.has_image_pack = "image_pack" in features
        tk.serp_features = features
        tk.domain_featured = "owns_featured" in features  # Fix: persist ownership flag

        # Detect SERP feature changes and create alerts
        try:
            rank_tracker_service.detect_serp_feature_changes(
                db, workspace_id, tk.keyword, features, prev_features,
                site=payload.site,
            )
        except Exception:
            pass

        # Change calc
        if tk.previous_position and tk.current_position:
            tk.change_7d = tk.previous_position - tk.current_position

        tk.last_checked = datetime.now(timezone.utc)

        # Save history
        hist = RankHistory(
            tracked_keyword_id=tk.id,
            workspace_id=workspace_id,
            keyword=tk.keyword,
            position=tk.current_position,
            ranking_url=tk.ranking_url,
            checked_at=datetime.now(timezone.utc),
            serp_features=features,
            top_100=r.get("top_100"),
        )
        db.add(hist)
    try:
        db.commit()
    except Exception as commit_err:
        import logging, traceback
        logging.getLogger(__name__).error("check_ranks commit failed: %s\n%s", commit_err, traceback.format_exc())
        db.rollback()
        raise HTTPException(500, f"DB commit error: {commit_err}")

    return {"results": results, "total": len(results)}


@router.get("/history/{keyword_id}")
def get_history(keyword_id: int, days: int = 30, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Lịch sử ranking 30/60/90 ngày."""
    from app.models.rank_tracker import TrackedKeyword
    kw = db.query(TrackedKeyword).filter(TrackedKeyword.id == keyword_id).first()
    if not kw:
        raise HTTPException(status_code=404, detail="Keyword không tồn tại")
    assert_workspace_access(kw.workspace_id, current_user)
    return rank_tracker_service.get_rank_history(db, keyword_id, days)


@router.post("/competitors")
async def compare_competitors(req: CompetitorCompareRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """So sánh ranking với đối thủ."""
    assert_workspace_access(req.workspace_id, current_user)
    return await rank_tracker_service.check_competitor_ranks(
        db, req.workspace_id, req.competitor_domains
    )


@router.get("/keywords/{workspace_id}")
def list_keywords(
    workspace_id: int = Depends(require_workspace_access),
    trend_days: int = Query(None, description="7|30|90 — include rank history + trend stats in this window"),
    db: Session = Depends(get_db),
):
    """
    Danh sách tracked keywords. Nếu trend_days (7/30/90) → kèm sparkline history
    + best/worst/avg/current rank trong khoảng đó. History được batch-load 1 query
    (không N+1).
    """
    from app.models.rank_tracker import TrackedKeyword, RankHistory
    from app.services.trend_forecast import linear_forecast
    from datetime import datetime, timezone, timedelta

    keywords = (
        db.query(TrackedKeyword)
        .filter(TrackedKeyword.workspace_id == workspace_id, TrackedKeyword.is_active == True)  # noqa: E712
        .order_by(TrackedKeyword.current_position)
        .all()
    )
    out = [rank_tracker_service._kw_to_dict(k) for k in keywords]

    if trend_days in (7, 30, 90) and keywords:
        cutoff = datetime.now(timezone.utc) - timedelta(days=trend_days)
        # one query for the whole workspace window, grouped in Python
        rows = (
            db.query(RankHistory)
            .filter(
                RankHistory.workspace_id == workspace_id,
                RankHistory.checked_at >= cutoff,
            )
            .order_by(RankHistory.checked_at)
            .all()
        )
        hist_by_kw: dict[int, list] = {}
        for h in rows:
            hist_by_kw.setdefault(h.tracked_keyword_id, []).append(h)

        # Forecast uses ALL real history (not just the selected 7/30/90d sparkline
        # window) — real check cadence is ~2x/week (see rank_scheduler.py), so a
        # 7-day window almost never has enough points; bounding the forecast to
        # the display window would make it look like "not enough data" even when
        # months of real history exist. One extra batch query, still no N+1.
        all_rows = (
            db.query(RankHistory)
            .filter(RankHistory.workspace_id == workspace_id)
            .order_by(RankHistory.checked_at)
            .all()
        )
        full_hist_by_kw: dict[int, list] = {}
        for h in all_rows:
            full_hist_by_kw.setdefault(h.tracked_keyword_id, []).append(h)

        for kd in out:
            pts = hist_by_kw.get(kd["id"], [])
            kd["history"] = [
                {"date": str(h.checked_at), "position": h.position} for h in pts
            ]
            positions = [h.position for h in pts if h.position]
            kd["trend_days"] = trend_days

            full_pts = full_hist_by_kw.get(kd["id"], [])
            full_positions = [(h.checked_at, h.position) for h in full_pts if h.position]
            if full_positions:
                base_date = full_positions[0][0]
                series = [((dt - base_date).total_seconds() / 86400.0, pos) for dt, pos in full_positions]
                forecast_30d = linear_forecast(series, forecast_days=30, value_floor=1.0)
            else:
                forecast_30d = {"available": False, "reason": "Chưa có dữ liệu lịch sử ranking nào.", "points_used": 0}

            kd["trend"] = {
                "best": min(positions) if positions else None,
                "worst": max(positions) if positions else None,
                "avg": round(sum(positions) / len(positions), 1) if positions else None,
                "current": positions[-1] if positions else kd.get("current_position"),
                "points": len(pts),
                "forecast_30d": forecast_30d,
            }
    return out


# ── ITEM 2: Keyword tags (tracked_keywords.tags column already exists) ──
@router.get("/tags")
def list_keyword_tags():
    """Predefined tag palette for the UI."""
    from app.core.keyword_tags import KEYWORD_TAGS
    return KEYWORD_TAGS


@router.patch("/keywords/{keyword_id}/tags")
def set_keyword_tags(keyword_id: int, body: dict, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Set tags for one keyword. Body: {"tags": ["brand", "product"]}."""
    from app.models.rank_tracker import TrackedKeyword
    from app.core.keyword_tags import sanitize_tags

    kw = db.query(TrackedKeyword).filter(TrackedKeyword.id == keyword_id).first()
    if not kw:
        raise HTTPException(status_code=404, detail="Keyword not found")
    assert_workspace_access(kw.workspace_id, current_user)
    kw.tags = sanitize_tags(body.get("tags", []))
    db.commit()
    return {"id": kw.id, "tags": kw.tags}


@router.patch("/keywords/bulk-tag")
def bulk_tag_keywords(body: dict, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """
    Apply tags to many keywords. Body: {"keyword_ids": [1,2,3], "tags": ["brand"],
    "mode": "replace"|"add"} (default replace).
    """
    from app.models.rank_tracker import TrackedKeyword
    from app.core.keyword_tags import sanitize_tags

    ids = body.get("keyword_ids") or []
    tags = sanitize_tags(body.get("tags", []))
    mode = body.get("mode", "replace")
    if not ids:
        return {"updated": 0}
    # Only touch keywords the caller can actually access — IDs from a
    # workspace they don't own are silently skipped, not an error, since
    # the caller only sees the count of what actually got updated.
    kws = [
        kw for kw in db.query(TrackedKeyword).filter(TrackedKeyword.id.in_(ids)).all()
        if _has_workspace_access(kw.workspace_id, current_user)
    ]
    for kw in kws:
        if mode == "add":
            kw.tags = sanitize_tags(list(kw.tags or []) + tags)
        else:
            kw.tags = tags
    db.commit()
    return {"updated": len(kws), "tags": tags, "mode": mode}


@router.post("/keywords/bulk-delete")
def bulk_delete_keywords(body: dict, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Soft-delete many keywords at once (mirrors the single DELETE — sets
    is_active=False, keeps rank_history for analytics). Body: {"keyword_ids":[1,2]}.
    POST (not DELETE) so the id list survives any proxy that strips DELETE bodies."""
    from app.models.rank_tracker import TrackedKeyword
    ids = body.get("keyword_ids") or []
    if not ids:
        return {"deleted": 0}
    kws = [
        kw for kw in db.query(TrackedKeyword).filter(TrackedKeyword.id.in_(ids)).all()
        if _has_workspace_access(kw.workspace_id, current_user)
    ]
    for kw in kws:
        kw.is_active = False
    db.commit()
    return {"deleted": len(kws), "keyword_ids": ids}


@router.get("/serp-features/{workspace_id}")
def get_serp_features(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """SERP Feature opportunities."""
    from app.models.rank_tracker import TrackedKeyword
    keywords = (
        db.query(TrackedKeyword)
        .filter(TrackedKeyword.workspace_id == workspace_id, TrackedKeyword.is_active == True)
        .all()
    )
    opportunities = []
    for kw in keywords:
        if kw.has_featured_snippet:
            opportunities.append({
                "keyword": kw.keyword,
                "feature_type": "Featured Snippet",
                "status": "competitor" if kw.featured_snippet_owner else "unclaimed",
                "current_owner": kw.featured_snippet_owner,
            })
        if kw.has_paa:
            opportunities.append({
                "keyword": kw.keyword,
                "feature_type": "People Also Ask",
                "status": "owned",
                "paa_count": kw.paa_count,
            })
    return {"workspace_id": workspace_id, "opportunities": opportunities}


@router.get("/serp-feature-history/{workspace_id}")
def get_serp_feature_history(
    workspace_id: int = Depends(require_workspace_access),
    days: int = Query(30, ge=7, le=90),
    db: Session = Depends(get_db),
):
    """
    Lịch sử thay đổi SERP Features + AI Overview risk + Featured Snippet opportunities.
    Dùng bởi SerpFeaturesDashboard tab trong Rank Tracker.
    """
    return rank_tracker_service.get_serp_feature_history(db, workspace_id, days)


from sqlalchemy import desc
from typing import Optional
from app.models.rank_tracker import RankAlert


@router.get("/alerts")
def get_alerts(
    workspace_id: int = Depends(require_workspace_access),
    site:         Optional[str] = None,
    is_read:      Optional[bool]= None,
    severity:     Optional[str] = None,
    limit:        int = Query(50, le=200),
    db:           Session = Depends(get_db),
):
    q = db.query(RankAlert).filter(
        RankAlert.workspace_id == workspace_id
    )
    if site:     q = q.filter(RankAlert.site     == site)
    if is_read is not None:
                 q = q.filter(RankAlert.is_read  == is_read)
    if severity: q = q.filter(RankAlert.severity == severity)

    alerts = q.order_by(
        desc(RankAlert.created_at)
    ).limit(limit).all()

    return alerts


@router.patch("/alerts/{alert_id}/read")
def mark_alert_read(
    alert_id:     int,
    workspace_id: int = Depends(require_workspace_access),
    db:           Session = Depends(get_db),
):
    alert = db.query(RankAlert).filter(
        RankAlert.id           == alert_id,
        RankAlert.workspace_id == workspace_id,
    ).first()
    if not alert:
        raise HTTPException(404, "Alert not found")
    alert.is_read = True
    db.commit()
    return {"ok": True}


@router.patch("/alerts/read-all")
def mark_all_read(
    workspace_id: int = Depends(require_workspace_access),
    site:         Optional[str] = None,
    db:           Session = Depends(get_db),
):
    q = db.query(RankAlert).filter(
        RankAlert.workspace_id == workspace_id,
        RankAlert.is_read      == False,
    )
    if site: q = q.filter(RankAlert.site == site)
    q.update({"is_read": True})
    db.commit()
    return {"ok": True}

from fastapi.responses import StreamingResponse
from datetime import date
import csv, io
from app.models.rank_tracker import TrackedKeyword, RankHistory

@router.get("/export")
def export_rankings_csv(
    workspace_id: int             = Depends(require_workspace_access),
    site:         str             = Query(...),
    date_from:    Optional[date]  = None,
    date_to:      Optional[date]  = None,
    db:           Session         = Depends(get_db),
):
    """Export toàn bộ ranking history → CSV."""
    q = (
        db.query(
            TrackedKeyword,
            RankHistory,
        )
        .join(
            RankHistory,
            RankHistory.tracked_keyword_id == TrackedKeyword.id,
        )
        .filter(
            TrackedKeyword.workspace_id == workspace_id,
            TrackedKeyword.site         == site,
        )
    )

    if date_from:
        q = q.filter(
            RankHistory.checked_at >= date_from
        )
    if date_to:
        q = q.filter(
            RankHistory.checked_at <= date_to
        )

    rows = q.order_by(
        TrackedKeyword.keyword,
        desc(RankHistory.checked_at),
    ).all()

    # Build CSV
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Keyword",
        "Position",
        "Change",
        "Best Position",
        "Search Volume",
        "Competition",
        "CPC",
        "SERP Features",
        "URL",
        "Domain Featured",
        "Checked At",
    ])

    for tracked, history in rows:
        features_str = "|".join(
            history.serp_features or []
        )
        writer.writerow([
            tracked.keyword,
            history.position or ">100",
            "",   # change tính ở FE
            tracked.best_position or "",
            tracked.search_volume or "",
            tracked.competition or "",
            tracked.cpc or "",
            features_str,
            history.ranking_url or "",
            "Yes" if tracked.domain_featured else "No",
            history.checked_at.strftime(
                "%Y-%m-%d %H:%M"
            ) if history.checked_at else "",
        ])

    output.seek(0)

    # BOM cho Excel đọc được UTF-8
    bom     = "\ufeff"
    content = bom + output.getvalue()

    filename = (
        f"rank-tracker_{site}_"
        f"{date.today().strftime('%Y%m%d')}.csv"
    )

    return StreamingResponse(
        iter([content]),
        media_type = "text/csv; charset=utf-8",
        headers    = {
            "Content-Disposition":
                f'attachment; filename="{filename}"'
        },
    )


# ══════════════════════════════════════════════════════════════════
#  SCHEDULE MANAGEMENT (for APScheduler)
# ══════════════════════════════════════════════════════════════════

from app.models.rank_tracker import RankCheckSchedule, CheckFrequency, TrackedKeyword as _TK


@router.get("/schedules")
def list_schedules(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Danh sách lịch trình check rank."""
    items = db.query(RankCheckSchedule).filter(
        RankCheckSchedule.workspace_id == workspace_id
    ).all()

    result = []
    for s in items:
        kw_count = db.query(_TK).filter(
            _TK.workspace_id == workspace_id,
            _TK.site == s.site,
            _TK.is_active == True,
        ).count()
        result.append({
            "id": s.id,
            "site": s.site,
            "frequency": s.frequency.value,
            "is_active": s.is_active,
            "last_run": s.last_run.isoformat() if s.last_run else None,
            "keyword_count": kw_count,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        })
    return {"schedules": result}


@router.patch("/schedules/{schedule_id}")
def update_schedule(
    schedule_id: int,
    is_active: Optional[bool] = Query(None),
    frequency: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Cập nhật frequency hoặc bật/tắt schedule."""
    s = db.query(RankCheckSchedule).filter(RankCheckSchedule.id == schedule_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Schedule không tồn tại")
    assert_workspace_access(s.workspace_id, current_user)
    if is_active is not None:
        s.is_active = is_active
    if frequency:
        try:
            s.frequency = CheckFrequency(frequency)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"frequency không hợp lệ: {frequency}")
    db.commit()
    return {"id": s.id, "is_active": s.is_active, "frequency": s.frequency.value}


@router.post("/schedules/bootstrap-all")
def bootstrap_all_schedules(db: Session = Depends(get_db), _: User = Depends(require_platform_admin)):  # SaaS: thao tác toàn hệ thống → chỉ quản trị Mắt Bão
    """Tạo RankCheckSchedule (smart) cho mọi workspace có keywords nhưng chưa có schedule.
    Cross-workspace by design — admin only."""
    return rank_tracker_service.bootstrap_all_schedules(db)


@router.post("/schedules")
def create_schedule(
    workspace_id: int = Depends(require_workspace_access),
    site: str = Query(...),
    frequency: str = Query("smart"),
    db: Session = Depends(get_db),
):
    """Tạo lịch check rank tự động cho 1 site."""
    existing = db.query(RankCheckSchedule).filter(
        RankCheckSchedule.workspace_id == workspace_id,
        RankCheckSchedule.site == site,
    ).first()
    if existing:
        existing.is_active = True
        try:
            existing.frequency = CheckFrequency(frequency)
        except ValueError:
            existing.frequency = CheckFrequency.smart
        db.commit()
        return {"id": existing.id, "message": "Schedule đã được kích hoạt lại"}

    try:
        freq_enum = CheckFrequency(frequency)
    except ValueError:
        freq_enum = CheckFrequency.smart

    s = RankCheckSchedule(
        workspace_id=workspace_id, site=site, frequency=freq_enum, is_active=True,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": s.id, "message": f"Đã tạo schedule check rank cho {site}"}


@router.delete("/schedules/{schedule_id}")
def delete_schedule(schedule_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Tắt lịch check rank."""
    s = db.query(RankCheckSchedule).filter(RankCheckSchedule.id == schedule_id).first()
    if s:
        assert_workspace_access(s.workspace_id, current_user)
        s.is_active = False
        db.commit()
    return {"success": True}


@router.post("/schedules/trigger")
async def trigger_schedule_now(
    workspace_id: int = Depends(require_workspace_access),
    site: str = Query(...),
    db: Session = Depends(get_db),
):
    """Chạy check rank thủ công ngay lập tức cho 1 site."""
    from app.services.rank_scheduler import run_rank_check_for_site
    from datetime import datetime, timezone
    result = await run_rank_check_for_site(
        workspace_id=workspace_id,
        site=site,
        frequency=CheckFrequency.daily,
        db=db,
    )
    # Cập nhật last_run cho schedule tương ứng
    sched = db.query(RankCheckSchedule).filter(
        RankCheckSchedule.workspace_id == workspace_id,
        RankCheckSchedule.site == site,
    ).first()
    if sched:
        sched.last_run = datetime.now(timezone.utc)
        db.commit()
    return result

@router.get("/annotations")
def get_annotations(workspace_id: int = Depends(require_workspace_access), site: str = Query(...), keyword: Optional[str] = None, db: Session = Depends(get_db)):
    """Lấy danh sách các note/annotation của site/keyword để vẽ lên chart."""
    from app.models.rank_tracker import RankingAnnotation
    query = db.query(RankingAnnotation).filter(
        RankingAnnotation.workspace_id == workspace_id,
        RankingAnnotation.site == site
    )
    if keyword:
        # Lấy annotations chung của site OR annotations riêng của keyword này
        query = query.filter((RankingAnnotation.keyword == None) | (RankingAnnotation.keyword == keyword))
    else:
        query = query.filter(RankingAnnotation.keyword == None)
        
    items = query.order_by(RankingAnnotation.annotation_date).all()
    return [{
        "id": a.id,
        "keyword": a.keyword,
        "date": a.annotation_date.isoformat(),
        "description": a.description
    } for a in items]

@router.post("/annotations")
def add_annotation(req: AddAnnotationRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Thêm một note/annotation vào dòng thời gian rank tracking."""
    assert_workspace_access(req.workspace_id, current_user)
    from app.models.rank_tracker import RankingAnnotation
    ann = RankingAnnotation(
        workspace_id=req.workspace_id,
        site=req.site,
        keyword=req.keyword,
        annotation_date=req.annotation_date,
        description=req.description
    )
    db.add(ann)
    db.commit()
    db.refresh(ann)
    return {"success": True, "id": ann.id}


# ══════════════════════════════════════════════════════════════════════
#  Khôi phục thứ hạng bị ghi đè bởi lỗi nhà cung cấp SERP
# ══════════════════════════════════════════════════════════════════════
#
# Trước bản vá, một lượt gọi ValueSERP hỏng (key sai, hết credit, mạch ngắt
# mở) được ghi vào DB thành "không lọt top 100": current_position bị đặt về
# None và đè mất vị trí thật. Dữ liệu thật vẫn còn trong rank_history — đây là
# đường lấy lại.

@router.post("/scan-now/{workspace_id}")
async def scan_now(workspace_id: int = Depends(require_workspace_access)):
    """Chạy ngay một lượt quét thứ hạng đầy đủ, không chờ tới lịch.

    Trả về ngay; theo dõi tiến trình qua /scan-status. Tốn credits của nhà
    cung cấp SERP nên giao diện phải hỏi xác nhận trước khi gọi.
    """
    from app.services.rank_scheduler import start_manual_scan
    return start_manual_scan(workspace_id)


@router.get("/scan-status/{workspace_id}")
async def scan_status(workspace_id: int = Depends(require_workspace_access)):
    """Trạng thái lượt quét đang chạy (hoặc kết quả lượt gần nhất)."""
    from app.services.rank_scheduler import get_scan_outcome
    return get_scan_outcome(workspace_id) or {"status": "idle"}


@router.get("/restore-positions/{workspace_id}")
async def preview_restore_positions(
    workspace_id: int = Depends(require_workspace_access),
):
    """Xem trước: từ khoá nào lấy lại được vị trí nào. KHÔNG ghi gì."""
    return _restore_positions(workspace_id, apply=False)


@router.post("/restore-positions/{workspace_id}")
async def apply_restore_positions(
    workspace_id: int = Depends(require_workspace_access),
):
    """Ghi lại current_position từ bản ghi lịch sử gần nhất còn giá trị thật."""
    return _restore_positions(workspace_id, apply=True)


def _restore_positions(workspace_id: int, *, apply: bool) -> dict:
    from app.models.rank_tracker import TrackedKeyword, RankHistory

    db = SessionLocal()
    try:
        blanked = (
            db.query(TrackedKeyword)
            .filter(
                TrackedKeyword.workspace_id == workspace_id,
                TrackedKeyword.is_active == True,  # noqa: E712
                TrackedKeyword.current_position.is_(None),
            )
            .all()
        )
        if not blanked:
            return {
                "success": True, "candidates": 0, "restored": 0, "items": [],
                "message": "Không có từ khoá nào bị mất vị trí — không cần khôi phục.",
            }

        items: list[dict] = []
        restored = 0
        for kw in blanked:
            last_good = (
                db.query(RankHistory)
                .filter(
                    RankHistory.tracked_keyword_id == kw.id,
                    RankHistory.position.isnot(None),
                )
                .order_by(RankHistory.checked_at.desc())
                .first()
            )
            if not last_good:
                items.append({"keyword": kw.keyword, "position": None,
                              "as_of": None, "note": "Chưa từng có vị trí nào được ghi"})
                continue

            items.append({
                "keyword": kw.keyword,
                "position": last_good.position,
                "as_of": last_good.checked_at.isoformat() if last_good.checked_at else None,
                "url": last_good.ranking_url,
            })
            if apply:
                kw.current_position = last_good.position
                # last_checked phải nói đúng sự thật: đây là số liệu CỦA NGÀY ĐÓ,
                # không phải vừa đo xong. Nếu đặt thành "bây giờ" thì màn hình sẽ
                # trình một con số cũ như thể vừa kiểm tra.
                kw.last_checked = last_good.checked_at
                if last_good.serp_features is not None:
                    kw.serp_features = last_good.serp_features
                restored += 1

        if apply and restored:
            db.commit()

        return {
            "success": True,
            "applied": apply,
            "candidates": len(blanked),
            "restored": restored if apply else 0,
            "restorable": sum(1 for i in items if i.get("position")),
            "items": items[:200],
        }
    finally:
        db.close()
