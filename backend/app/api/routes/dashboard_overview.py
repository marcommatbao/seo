"""
GenSeo AI — Master Dashboard Overview Aggregator  ★  Per-Workspace Analytics
============================================================================
ONE endpoint that composes the existing per-module summaries into a single
site-scoped overview for the redesigned `Tổng quan` dashboard.

It invents NO new metrics — every number is read from a module's real table.
Each block is wrapped in try/except so a single failing/empty module degrades
to `has_* = false` (frontend hides that block) instead of 500-ing the page.

Metric definitions (Phase 8 of the spec) — all scoped by `workspace_id`:
  • AI Overview affected keywords = AIOverviewImpact rows with has_ai_overview
  • Top 3 / 10 / 100 = TrackedKeyword count by latest current_position bucket
  • Index health = UrlIndexStatus indexed vs not_indexed (latest scan state)
  • Backlinks new/lost = BacklinkProfile.new_links_7d / lost_links_7d (7-day)
  • Clicks / impressions = latest GSCSnapshot (≈28-day window, "as of" date)
Time granularity is uneven across sources: rank_history is per-day (drives the
trend chart + compare); GSC traffic & AI-visibility are latest snapshots shown
"as of" their date (honest — no fabricated per-day series).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.workspace import Workspace
from app.middleware.auth_middleware import require_workspace_access

logger = logging.getLogger(__name__)

router = APIRouter()


# ── Top-pages hygiene ─────────────────────────────────────────────────
# "Trang kéo traffic" must list CONTENT pages, not system/auth endpoints.
import re as _re

# /auth, /login, /logout, /signin, /signup, /admin, /api, /dashboard (+ subpaths)
_SYSTEM_PAGE_RE = _re.compile(
    r"^/(auth|login|logout|sign[-_]?in|sign[-_]?up|admin|api|dashboard)(/|$)", _re.I
)


def _norm_path(url: str) -> str:
    """Strip origin/query/fragment → a canonical path so '/' and the homepage
    URL collapse to one key (kills the duplicate '/' rows)."""
    if not url:
        return ""
    p = _re.sub(r"^https?://[^/]+", "", url.strip())  # drop scheme+host
    p = p.split("?")[0].split("#")[0]                  # drop query + fragment
    if not p:
        return "/"
    return p.rstrip("/") or "/"


def _is_content_page(url: str) -> bool:
    """True for real content URLs; False for auth/system/admin/api endpoints."""
    p = _norm_path(url)
    if not p:
        return False
    return not _SYSTEM_PAGE_RE.match(p)


def _clean_top_pages(rows: list[dict]) -> list[dict]:
    """Filter out system/auth URLs, drop 0-click rows, dedupe by path, top 5."""
    by_path: dict[str, dict] = {}
    for r in rows or []:
        url = r.get("url") or ""
        if not _is_content_page(url) or (r.get("clicks") or 0) <= 0:
            continue
        key = _norm_path(url)
        cur = by_path.get(key)
        if cur is None:
            by_path[key] = {**r, "url": url}
        else:  # merge duplicates that normalise to the same path
            cur["clicks"] = (cur.get("clicks") or 0) + (r.get("clicks") or 0)
            cur["impressions"] = (cur.get("impressions") or 0) + (r.get("impressions") or 0)
    return sorted(by_path.values(), key=lambda x: x.get("clicks", 0) or 0, reverse=True)[:5]


# ── Range resolution ──────────────────────────────────────────────────

def _resolve_range(range_str: str) -> dict:
    """Map a UI range token → days + current/previous period windows."""
    now = datetime.now(timezone.utc)
    if range_str == "7d":
        days = 7
    elif range_str == "90d" or range_str == "3m":
        days = 90
    elif range_str == "this_month":
        days = max(1, now.day)
    else:  # default 30d
        days = 30
    start = now - timedelta(days=days)
    prev_end = start
    prev_start = start - timedelta(days=days)
    return {
        "days": days,
        "start": start,
        "end": now,
        "prev_start": prev_start,
        "prev_end": prev_end,
        "label": range_str if range_str in ("7d", "30d", "90d", "this_month", "3m") else "30d",
    }


def _cum_from_trend_row(row: dict) -> dict:
    """Cumulative top3/top10/top100 from a weekly_trend bucket row."""
    t3 = row.get("top3", 0) or 0
    t10 = t3 + (row.get("top4_10", 0) or 0)
    t100 = t10 + (row.get("top11_20", 0) or 0) + (row.get("top21_50", 0) or 0) + (row.get("top51_100", 0) or 0)
    return {"top3": t3, "top10": t10, "top100": t100}


def _build_daily_series(db: Session, workspace_id: int, start, end) -> list[dict]:
    """Per-DAY Top3/10/100 keyword counts + AI-Overview-affected count, from
    rank_history within [start, end]. This is REAL daily data (Rank Tracker
    runs daily ~06:00 UTC, depth top 100) — drives the time-range-aware central
    chart, the AIO trend, and compare overlays. For each day we take the latest
    snapshot per keyword."""
    from app.models.rank_tracker import RankHistory
    rows = (
        db.query(RankHistory)
        .filter(
            RankHistory.workspace_id == workspace_id,
            RankHistory.checked_at >= start,
            RankHistory.checked_at <= end,
        )
        .order_by(RankHistory.checked_at)
        .all()
    )
    by_day: dict[str, dict] = {}  # day -> {kw_id: (position, serp_features)}
    for h in rows:
        dt = h.checked_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        day = dt.date().isoformat()
        by_day.setdefault(day, {})[h.tracked_keyword_id] = (h.position, h.serp_features or [])
    series = []
    for day in sorted(by_day.keys()):
        vals = list(by_day[day].values())
        series.append({
            "date": day,
            "top3": sum(1 for p, _ in vals if p and p <= 3),
            "top10": sum(1 for p, _ in vals if p and p <= 10),
            "top100": sum(1 for p, _ in vals if p and p <= 100),
            "aio": sum(1 for _, f in vals if isinstance(f, list) and "ai_overview" in f),
        })
    return series


def _domain_of(ws: Workspace) -> str:
    url = (ws.site_url or "").replace("https://", "").replace("http://", "")
    return url.split("/")[0] if url else (ws.name or f"workspace-{ws.id}")


# ── Main endpoint ─────────────────────────────────────────────────────

@router.get("/overview")
async def dashboard_overview(
    workspace_id: int = Depends(require_workspace_access),
    range: str = Query("30d", description="7d | 30d | 90d | this_month | 3m"),
    compare: bool = Query(False, description="Include delta vs previous period"),
    db: Session = Depends(get_db),
):
    """Per-workspace strategic SEO overview, aggregated from existing modules."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    rng = _resolve_range(range)
    days = rng["days"]

    summary: dict = {}
    trends: dict = {}
    insights: dict = {}
    deltas: dict = {}
    availability = {
        "has_aio": False, "has_rank": False, "has_index": False,
        "has_backlinks": False, "has_traffic": False, "has_aivis": False,
    }
    as_of: dict = {}
    ws_status = "healthy"
    anomaly_critical = anomaly_warning = 0

    # ── 1. AI Overview impact (priority #1) ──
    try:
        from app.models.ai_defense import AIOverviewImpact
        rows = db.query(AIOverviewImpact).filter(
            AIOverviewImpact.workspace_id == workspace_id
        ).all()
        if rows:
            affected = [r for r in rows if r.has_ai_overview]
            summary["aio_affected_keywords"] = len(affected)
            # Traffic-lost AND the severity breakdown must reflect ONLY keywords
            # that actually show an AI Overview (has_ai_overview). _classify_severity
            # assigns medium on CTR-drop alone (and low by default) WITHOUT requiring
            # an AI Overview — so counting all rows here produced the contradiction
            # "0 từ khóa ảnh hưởng" beside "46 medium · 55 low" (those 101 rows are
            # CTR-drop keywords with NO AI Overview; they belong to content-decay /
            # traffic-anomaly, not this block). Scope all three to `affected`.
            summary["aio_traffic_lost"] = sum(r.traffic_lost_estimate or 0 for r in affected)
            sev = {"critical": 0, "high": 0, "medium": 0, "low": 0}
            for r in affected:
                if r.severity in sev:
                    sev[r.severity] += 1
            insights["aio_severity"] = sev
            top_risks = sorted(
                affected, key=lambda r: (r.traffic_lost_estimate or 0), reverse=True
            )[:5]
            insights["top_aio_risks"] = [{
                "keyword": r.keyword,
                "ctr_drop_pct": round(r.ctr_drop_pct or 0, 1),
                "traffic_lost_estimate": r.traffic_lost_estimate or 0,
                "severity": r.severity,
            } for r in top_risks]
            availability["has_aio"] = True
    except Exception as e:
        logger.warning("overview: AIO block failed for ws %s: %s", workspace_id, e)

    # ── 2. Keyword ranking (priority #2) ──
    try:
        # Kết quả lượt quét gần nhất — để màn hình nói được VÌ SAO trống, thay
        # vì trình 0/0/0 y như khi site thật sự không có thứ hạng nào.
        from app.services.rank_scheduler import get_scan_outcome
        outcome = get_scan_outcome(workspace_id)
        if outcome:
            insights["rank_scan_outcome"] = outcome
    except Exception as e:
        logger.debug("overview: rank scan outcome unavailable for ws %s: %s", workspace_id, e)

    try:
        from app.services import rank_tracker_service
        rd = rank_tracker_service.get_dashboard(db, workspace_id)
        if rd and rd.get("total_tracked", 0) > 0:
            dist = rd.get("distribution", {})
            cur = {
                "top3": rd.get("top_3_count", 0),
                "top10": rd.get("top_10_count", 0),
                "top100": rd.get("total_ranked", 0),
            }
            summary["tracked_keywords_total"] = rd.get("total_tracked", 0)
            summary["top3_keywords"] = cur["top3"]
            summary["top10_keywords"] = cur["top10"]
            summary["top100_keywords"] = cur["top100"]
            summary["avg_position"] = rd.get("avg_position", 0)
            # Từ khoá đang theo dõi mà KHÔNG có vị trí nào. Khi con số này
            # bằng tổng số theo dõi, gần như chắc chắn là nhà cung cấp SERP
            # hỏng chứ không phải site rơi khỏi top 100 cùng lúc.
            summary["unranked_keywords"] = max(
                0, rd.get("total_tracked", 0) - rd.get("total_ranked", 0)
            )
            summary["improving_count"] = rd.get("improving_count", 0)
            summary["declining_count"] = rd.get("declining_count", 0)
            # Non-overlapping position buckets (1-3/4-10/11-20/21-50/51-100/unranked)
            # for the Position-Tracking distribution chart — already computed by
            # the service, just surfaced here.
            if isinstance(dist, dict) and dist:
                summary["rank_distribution"] = dist

            # Central chart: REAL daily Top3/10/100 within the SELECTED range
            # (was a fixed 8-week weekly trend that ignored the range switcher).
            series = _build_daily_series(db, workspace_id, rng["start"], rng["end"])
            trends["keyword_distribution"] = [
                {"date": d["date"], "top3": d["top3"], "top10": d["top10"], "top100": d["top100"]}
                for d in series
            ]
            # AIO impact trend (real): #keywords showing an AI Overview per day,
            # derived from rank_history.serp_features (NOT ai_overview_impacts).
            if any(d["aio"] for d in series):
                trends["aio_impact"] = [{"date": d["date"], "affected": d["aio"]} for d in series]

            # Compare vs previous period: overlay series + KPI deltas from the
            # SAME daily source, so the numbers and the chart agree.
            if compare:
                prev = _build_daily_series(db, workspace_id, rng["prev_start"], rng["prev_end"])
                if prev:
                    trends["keyword_distribution_prev"] = [
                        {"top3": d["top3"], "top10": d["top10"], "top100": d["top100"]} for d in prev
                    ]
                    base = prev[-1]
                    deltas["top3_keywords"] = cur["top3"] - base["top3"]
                    deltas["top10_keywords"] = cur["top10"] - base["top10"]
                    deltas["top100_keywords"] = cur["top100"] - base["top100"]

            # Largest drops (range-aware: 30d+ uses change_30d else change_7d)
            from app.models.rank_tracker import TrackedKeyword
            use_30 = days >= 30
            kws = db.query(TrackedKeyword).filter(
                TrackedKeyword.workspace_id == workspace_id,
                TrackedKeyword.is_active == True,  # noqa: E712
            ).all()
            def _chg(k):
                return (k.change_30d if use_30 else k.change_7d) or 0
            drops = sorted([k for k in kws if _chg(k) < 0], key=_chg)[:8]
            insights["largest_keyword_drops"] = [{
                "keyword": k.keyword,
                "current_position": k.current_position,
                "change": _chg(k),
                "window": "30d" if use_30 else "7d",
            } for k in drops]
            availability["has_rank"] = True
    except Exception as e:
        logger.warning("overview: rank block failed for ws %s: %s", workspace_id, e)

    # ── 3. Index health (priority #3) ──
    try:
        from app.models.index_status import UrlIndexStatus
        counts = dict(
            db.query(UrlIndexStatus.status, func.count(UrlIndexStatus.id))
            .filter(UrlIndexStatus.workspace_id == workspace_id)
            .group_by(UrlIndexStatus.status).all()
        )
        total_urls = sum(counts.values())
        if total_urls > 0:
            indexed = counts.get("indexed", 0)
            not_indexed = counts.get("not_indexed", 0)
            summary["indexed_urls"] = indexed
            summary["not_indexed_urls"] = not_indexed
            summary["index_errors"] = counts.get("error", 0)
            summary["index_rate"] = round(indexed / total_urls * 100, 1)
            problem = (
                db.query(UrlIndexStatus)
                .filter(
                    UrlIndexStatus.workspace_id == workspace_id,
                    UrlIndexStatus.status.in_(["not_indexed", "deindexed", "error"]),
                )
                .order_by(UrlIndexStatus.checked_at.desc())
                .limit(10).all()
            )
            insights["index_alerts"] = [
                {"url": p.url, "status": p.status} for p in problem
            ]
            availability["has_index"] = True
            if not_indexed > indexed:
                ws_status = "warning"
    except Exception as e:
        logger.warning("overview: index block failed for ws %s: %s", workspace_id, e)

    # ── 4. Backlinks (priority #4) ──
    try:
        from app.models.backlink import BacklinkProfile, BacklinkEntry
        profile = db.query(BacklinkProfile).filter(
            BacklinkProfile.workspace_id == workspace_id
        ).first()
        # New/lost counted within the SELECTED range (#2) — was fixed 7d.
        recent_new = (
            db.query(BacklinkEntry)
            .filter(BacklinkEntry.workspace_id == workspace_id,
                    BacklinkEntry.entry_type == "new",
                    BacklinkEntry.first_seen >= rng["start"],
                    BacklinkEntry.first_seen <= rng["end"])
            .order_by(BacklinkEntry.first_seen.desc()).limit(10).all()
        )
        recent_lost = (
            db.query(BacklinkEntry)
            .filter(BacklinkEntry.workspace_id == workspace_id,
                    BacklinkEntry.entry_type == "lost",
                    BacklinkEntry.lost_at >= rng["start"],
                    BacklinkEntry.lost_at <= rng["end"])
            .order_by(BacklinkEntry.lost_at.desc()).limit(10).all()
        )
        new_in_range = db.query(func.count(BacklinkEntry.id)).filter(
            BacklinkEntry.workspace_id == workspace_id,
            BacklinkEntry.entry_type == "new",
            BacklinkEntry.first_seen >= rng["start"],
            BacklinkEntry.first_seen <= rng["end"],
        ).scalar() or 0
        lost_in_range = db.query(func.count(BacklinkEntry.id)).filter(
            BacklinkEntry.workspace_id == workspace_id,
            BacklinkEntry.entry_type == "lost",
            BacklinkEntry.lost_at >= rng["start"],
            BacklinkEntry.lost_at <= rng["end"],
        ).scalar() or 0
        total_entries = db.query(func.count(BacklinkEntry.id)).filter(
            BacklinkEntry.workspace_id == workspace_id
        ).scalar() or 0
        if profile or total_entries > 0:
            summary["backlinks_new"] = new_in_range
            summary["backlinks_lost"] = lost_in_range
            summary["backlinks_total"] = (profile.total_backlinks if profile else total_entries) or 0
            summary["referring_domains"] = (profile.referring_domains if profile else 0) or 0
            summary["backlink_health"] = (profile.health_score if profile else None)
            insights["backlink_changes"] = {
                "new": [{"source_domain": e.source_domain,
                         "first_seen": str(e.first_seen) if e.first_seen else None}
                        for e in recent_new],
                "lost": [{"source_domain": e.source_domain,
                          "lost_at": str(e.lost_at) if e.lost_at else None}
                         for e in recent_lost],
            }
            availability["has_backlinks"] = True
    except Exception as e:
        logger.warning("overview: backlink block failed for ws %s: %s", workspace_id, e)

    # ── GSC connection (real check via encrypted token store, NOT just the
    # ws columns — the Command Center connects through key_manager) ──
    gsc_creds = None
    try:
        from app.integrations.gsc_client import load_credentials
        gsc_creds = load_credentials(workspace_id)
    except Exception as e:
        logger.warning("overview: gsc creds check failed ws %s: %s", workspace_id, e)

    # ── 5. Traffic (priority #5) ──
    # Prefer LIVE GSC for the SELECTED range: GSC API is free (Google quota), so
    # we get range-aware totals + real vs-previous-period deltas + top pages/
    # keywords that all match the chosen 7d/30d/90d window. Falls back to the
    # cached ~28-day snapshot only if the live call fails.
    try:
        from app.models.gsc_command_center import GSCSnapshot, GSCAccount
        live = None
        if gsc_creds:
            try:
                from app.integrations.gsc_client import get_search_analytics, list_sites, _property_candidates
                acct = db.query(GSCAccount).filter(
                    GSCAccount.workspace_id == workspace_id,
                    GSCAccount.is_active == True,  # noqa: E712
                ).first()
                site_url = acct.site_url if acct else None
                if not site_url and ws and ws.site_url:
                    # No GSCAccount row pinning this workspace to a specific
                    # property — match by domain against the connected GSC
                    # account's OWN site list instead of blindly grabbing
                    # sites[0] (a completely unrelated property, e.g. a
                    # different workspace's/company's site, if this account
                    # has multiple verified properties).
                    sites = await list_sites(workspace_id)
                    candidates = set(_property_candidates(ws.site_url))
                    site_url = next((s["site_url"] for s in sites if s["site_url"] in candidates), None)
                if site_url:
                    live = await get_search_analytics(site_url, days=days, workspace_id=workspace_id)
            except Exception as e:
                logger.warning("overview: live GSC range fetch failed ws %s: %s", workspace_id, e)
                live = None

        if live and not live.get("error") and (live.get("total_impressions") or live.get("total_clicks")):
            clicks = live.get("total_clicks", 0) or 0
            imp = live.get("total_impressions", 0) or 0
            summary["clicks"] = clicks
            summary["impressions"] = imp
            summary["ctr"] = round(clicks / imp * 100, 2) if imp else 0
            summary["avg_position_gsc"] = round(live.get("avg_position", 0) or 0, 1)
            deltas["clicks"] = round(live.get("clicks_delta_pct", 0) or 0, 1)
            deltas["impressions"] = round(live.get("impressions_delta_pct", 0) or 0, 1)
            deltas["avg_position_gsc"] = round(live.get("position_delta", 0) or 0, 1)
            as_of["traffic"] = (live.get("period") or {}).get("end", "")
            # Top pages + keywords for THIS range (aggregate the query/page rows).
            kws = live.get("keywords", []) or []
            page_stats: dict = {}
            for kw in kws:
                u = kw.get("url")
                if not u:
                    continue
                ps = page_stats.setdefault(u, {"url": u, "clicks": 0, "impressions": 0})
                ps["clicks"] += kw.get("clicks", 0) or 0
                ps["impressions"] += kw.get("impressions", 0) or 0
            # Exclude auth/system pages + 0-click junk + duplicate '/' rows.
            insights["top_pages"] = _clean_top_pages(list(page_stats.values()))
            insights["top_keywords"] = sorted(kws, key=lambda x: x.get("clicks", 0) or 0, reverse=True)[:5]
            availability["has_traffic"] = True
        else:
            # Fallback: cached snapshot (lazy-populate once), fixed ~28d window.
            snap = (
                db.query(GSCSnapshot)
                .filter(GSCSnapshot.workspace_id == workspace_id)
                .order_by(GSCSnapshot.id.desc()).first()
            )
            if (not snap or not (snap.total_impressions or snap.total_clicks)) and gsc_creds:
                try:
                    from app.services.gsc_command_center_service import GSCDataService
                    await GSCDataService.get_performance_snapshot_live(workspace_id, db)
                    snap = (
                        db.query(GSCSnapshot)
                        .filter(GSCSnapshot.workspace_id == workspace_id)
                        .order_by(GSCSnapshot.id.desc()).first()
                    )
                except Exception as e:
                    logger.warning("overview: live GSC snapshot failed ws %s: %s", workspace_id, e)
            if snap and (snap.total_impressions or snap.total_clicks):
                _imp = snap.total_impressions or 0
                summary["clicks"] = snap.total_clicks or 0
                summary["impressions"] = _imp
                summary["ctr"] = round((snap.total_clicks or 0) / _imp * 100, 2) if _imp else 0
                summary["avg_position_gsc"] = round(snap.avg_position or 0, 1)
                deltas["clicks"] = round(snap.clicks_delta_pct or 0, 1)
                deltas["impressions"] = round(snap.impressions_delta_pct or 0, 1)
                deltas["avg_position_gsc"] = round(snap.position_delta or 0, 1)
                as_of["traffic"] = str(snap.period_end or "")
                if snap.top_pages:
                    insights["top_pages"] = _clean_top_pages(list(snap.top_pages or []))
                if snap.top_keywords:
                    insights["top_keywords"] = (snap.top_keywords or [])[:5]
                if (snap.health_status or "") == "warning" and ws_status == "healthy":
                    ws_status = "warning"
                if (snap.health_status or "") == "critical":
                    ws_status = "error"
                availability["has_traffic"] = True
    except Exception as e:
        logger.warning("overview: traffic block failed for ws %s: %s", workspace_id, e)

    # ── Competitors: your rank vs each competitor (from stored CompetitorRank).
    # Read-only summary; empty when no competitor has been configured/scanned. ──
    competitors: list[dict] = []
    try:
        from app.models.rank_tracker import CompetitorRank, TrackedKeyword
        comp_rows = db.query(CompetitorRank).filter(
            CompetitorRank.workspace_id == workspace_id
        ).all()
        if comp_rows:
            my = {
                (k.keyword or "").lower(): k.current_position
                for k in db.query(TrackedKeyword).filter(
                    TrackedKeyword.workspace_id == workspace_id,
                    TrackedKeyword.is_active == True,  # noqa: E712
                ).all() if k.keyword
            }
            # latest competitor row per (domain, keyword)
            latest: dict = {}
            for r in comp_rows:
                key = (r.competitor_domain, (r.keyword or "").lower())
                cur = latest.get(key)
                if cur is None or (r.checked_at and (not cur.checked_at or r.checked_at > cur.checked_at)):
                    latest[key] = r
            by_comp: dict = {}
            for (domain, kw), r in latest.items():
                d = by_comp.setdefault(domain, {"domain": domain, "win": 0, "lose": 0, "tracked": 0})
                d["tracked"] += 1
                mypos, their = my.get(kw), r.position
                if mypos and their:
                    if mypos < their:
                        d["win"] += 1
                    elif mypos > their:
                        d["lose"] += 1
                elif mypos and not their:
                    d["win"] += 1          # you rank, they don't
                elif their and not mypos:
                    d["lose"] += 1         # they rank, you don't
            competitors = sorted(by_comp.values(), key=lambda x: x["tracked"], reverse=True)[:5]
    except Exception as e:
        logger.warning("overview: competitor block failed for ws %s: %s", workspace_id, e)

    # ── AI visibility (compact, secondary) ──
    ai_engines: dict = {}
    try:
        from app.services.ai_visibility_service import ai_visibility_service
        ov = ai_visibility_service.get_latest_overview(workspace_id, db)
        if ov and (ov.get("total_mentions") or ov.get("visibility_score")):
            summary["ai_visibility_score"] = ov.get("visibility_score", 0)
            summary["geo_score"] = ov.get("geo_score", 0)
            summary["ai_mentions"] = ov.get("total_mentions", 0)
            summary["ai_citations"] = ov.get("total_citations", 0)
            summary["ai_cited_pages"] = ov.get("cited_pages_count", 0)
            availability["has_aivis"] = True
            # Per-engine breakdown (REAL, already stored per snapshot) — the
            # GenSeo differentiator the aggregate score alone hides.
            ai_engines = {
                "distribution": ov.get("distribution_by_llm", []),  # [{platform,mentions,citations,mention_pct}]
                "mentions_change_pct": ov.get("mentions_change_pct", 0),
                "citations_change_pct": ov.get("citations_change_pct", 0),
                "share_of_voice": ov.get("share_of_voice", 0),
            }
    except Exception as e:
        logger.warning("overview: aivis block failed for ws %s: %s", workspace_id, e)

    # ── Traffic anomalies (recent alerts + status signal) ──
    try:
        from app.models.traffic_anomaly import TrafficAnomaly
        an_rows = db.query(TrafficAnomaly.severity, func.count(TrafficAnomaly.id)).filter(
            TrafficAnomaly.workspace_id == workspace_id,
            TrafficAnomaly.detected_at >= rng["start"],
        ).group_by(TrafficAnomaly.severity).all()
        an = {sev: cnt for sev, cnt in an_rows}
        anomaly_critical = an.get("critical", 0)
        anomaly_warning = an.get("warning", 0)
        if anomaly_critical or anomaly_warning:
            insights["anomaly_counts"] = an
    except Exception as e:
        logger.warning("overview: anomaly block failed for ws %s: %s", workspace_id, e)

    # ── Derived workspace status ──
    if anomaly_critical > 0:
        ws_status = "error"
    elif anomaly_warning > 0 and ws_status == "healthy":
        ws_status = "warning"

    # ── Consolidated critical-alerts strip (top, workspace-scoped) ──
    # Built from the REAL signals already computed above. Prioritised by
    # severity; the frontend strip shows the top few + merges global Google
    # updates (knowledge) client-side.
    alerts: list[dict] = []
    if anomaly_critical:
        alerts.append({"severity": "critical", "key": "anomaly",
                       "text": f"{anomaly_critical} bất thường traffic nghiêm trọng",
                       "module": "traffic-anomaly", "count": anomaly_critical})
    idx_err = summary.get("index_errors", 0) or 0
    idx_alert_rows = insights.get("index_alerts") or []
    if idx_err or idx_alert_rows:
        n = idx_err or len(idx_alert_rows)
        alerts.append({"severity": "critical" if idx_err else "warning", "key": "index",
                       "text": f"{n} URL lỗi/chưa được index",
                       "module": "index-manager", "count": n})
    aio_sev = insights.get("aio_severity") or {}
    aio_crit = aio_sev.get("critical", 0)
    if aio_crit:
        alerts.append({"severity": "critical", "key": "ai_overview",
                       "text": f"{aio_crit} từ khóa rủi ro AI Overview cao",
                       "module": "ai-defense", "count": aio_crit})
    lost_bl = summary.get("backlinks_lost", 0) or 0
    if lost_bl:
        alerts.append({"severity": "warning", "key": "backlink",
                       "text": f"Mất {lost_bl} backlink trong kỳ",
                       "module": "backlink-monitor", "count": lost_bl})
    if anomaly_warning and not anomaly_critical:
        alerts.append({"severity": "warning", "key": "anomaly",
                       "text": f"{anomaly_warning} cảnh báo traffic",
                       "module": "traffic-anomaly", "count": anomaly_warning})
    # severity order then keep top 3
    _ord = {"critical": 0, "warning": 1}
    alerts.sort(key=lambda a: _ord.get(a["severity"], 2))
    insights["alerts"] = alerts[:3]

    # ── SEO Risk Score (signature composite, deterministic) ──
    try:
        from app.services import dashboard_risk_service
        risk = dashboard_risk_service.compute(db, workspace_id, summary, insights, availability)
    except Exception as e:
        logger.warning("overview: risk score failed for ws %s: %s", workspace_id, e)
        risk = {"score": 0, "label": "low", "drivers": [], "has_signal": False}

    quick_actions = {
        "show_ai_warnings": availability["has_aio"],
        "create_article": True,
        "run_seo_audit": True,
        "view_keyword_drops": availability["has_rank"],
        "submit_index": availability["has_index"],
        "open_gsc_command": True,
    }

    return {
        "workspace": {
            "id": ws.id,
            "name": ws.name,
            "domain": _domain_of(ws),
            "status": ws_status,
            "gsc_connected": bool(gsc_creds or ws.gsc_property or ws.gsc_credentials_json),
        },
        "time_range": rng["label"],
        "days": days,
        "compare_previous": compare,
        "as_of": as_of,
        "summary": summary,
        "deltas": deltas,
        "trends": trends,
        "insights": insights,
        "ai_engines": ai_engines,
        "risk": risk,
        "competitors": competitors,
        "quick_actions": quick_actions,
        "data_availability": availability,
    }


# ── Pages & Content Movers (Phase 2) ──────────────────────────────────
# Page-level winners/losers/refresh/risky/index — all from REAL tables.
# CTR-opportunities tab is intentionally NOT here (needs live GSC per-page;
# deferred). Each bucket degrades to [] + has_* = false when empty.

@router.get("/pages")
def dashboard_pages(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Page-level movers for the Overview 'Pages & Content' section."""
    if not db.query(Workspace.id).filter(Workspace.id == workspace_id).first():
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    winners: list[dict] = []
    losers: list[dict] = []
    refresh: list[dict] = []
    risky: dict = {"enabled": False, "flagged": 0, "articles": []}
    index_issues: list[dict] = []
    av = {"has_decay": False, "has_risky": False, "has_index": False}

    # ── Content decay → winners / losers / refresh ──
    try:
        from app.models.content_decay import ContentDecay

        def _row(d):
            return {
                "page_url": d.page_url, "page_title": d.page_title,
                "clicks_p3": d.clicks_p3 or 0, "clicks_p1": d.clicks_p1 or 0,
                "clicks_trend_pct": round(d.clicks_trend_pct or 0, 1),
                "decay_score": round(d.decay_score or 0, 1), "severity": d.severity,
            }

        # is_resolved=False only — run_decay_detection() deletes unresolved rows
        # before writing a fresh batch, but resolved rows are intentionally kept
        # as history. Without this filter, a page that decayed, got resolved, then
        # decayed again shows up TWICE here (its old resolved row + the new one),
        # with two different click counts for the same URL.
        base = db.query(ContentDecay).filter(
            ContentDecay.workspace_id == workspace_id,
            ContentDecay.is_resolved == False,  # noqa: E712
        )
        if base.count() > 0:
            av["has_decay"] = True
            winners = [_row(d) for d in base.filter(
                ContentDecay.clicks_trend_pct > 0, ContentDecay.clicks_p3 > 0
            ).order_by(ContentDecay.clicks_trend_pct.desc()).limit(10).all()]
            losers = [_row(d) for d in base.filter(
                ContentDecay.clicks_trend_pct < 0, ContentDecay.clicks_p1 > 0
            ).order_by(ContentDecay.clicks_trend_pct.asc()).limit(10).all()]
            refresh = [_row(d) for d in base.filter(
                ContentDecay.severity.in_(["critical", "warning"]),
                ContentDecay.status == "needs_review",
            ).order_by(ContentDecay.decay_score.desc()).limit(10).all()]
    except Exception as e:
        logger.warning("pages: decay block failed ws %s: %s", workspace_id, e)

    # ── Policy/content-risk pages (gated on enforced content policies) ──
    try:
        from app.services.policy_adapter_service import article_risk
        risky = article_risk(db, workspace_id)
        av["has_risky"] = bool(risky.get("enabled") and risky.get("flagged"))
        risky["articles"] = (risky.get("articles") or [])[:10]
    except Exception as e:
        logger.warning("pages: risky block failed ws %s: %s", workspace_id, e)

    # ── Index-issue pages (deindex alerts first) ──
    try:
        from app.models.index_status import UrlIndexStatus
        rows = (
            db.query(UrlIndexStatus)
            .filter(UrlIndexStatus.workspace_id == workspace_id,
                    UrlIndexStatus.status.in_(["not_indexed", "error", "soft_404", "excluded", "deindexed"]))
            .order_by(UrlIndexStatus.is_deindex_alert.desc(), UrlIndexStatus.checked_at.desc())
            .limit(12).all()
        )
        index_issues = [{
            "url": r.url, "status": r.status,
            "coverage_state": r.coverage_state,
            "is_deindex_alert": bool(r.is_deindex_alert),
        } for r in rows]
        av["has_index"] = len(index_issues) > 0
    except Exception as e:
        logger.warning("pages: index block failed ws %s: %s", workspace_id, e)

    return {
        "winners": winners, "losers": losers, "refresh": refresh,
        "risky": risky, "index_issues": index_issues,
        "data_availability": av,
    }
