"""
GEO/AEO Intelligence — GEO Score API
====================================
A unified scoring/aggregation VIEW over the data that
`ai_visibility_service.scan_visibility()` already persists
(`ai_visibility_snapshots` + `ai_visibility_results`).

It does NOT run a separate pipeline — it reads the latest snapshot/results and
projects them through the `geo_engines` registry (weights, icons, enabled state)
to produce the GEO Score, per-engine breakdown, and keyword × engine matrix.

Mounted at /api/v1/geo/score (the AI Visibility CRUD lives at /api/v1/geo/visibility).
"""
from __future__ import annotations

import os

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.database import get_db, SessionLocal
from app.models.ai_visibility import (
    AIVisibilitySnapshot,
    AIVisibilityResult,
    AIVisibilityPromptConfig,
)
from app.models.workspace import Workspace
from app.middleware.auth_middleware import (
    assert_workspace_access, get_current_active_user, require_workspace_access,
)
from app.core.geo_engines import GEO_ENGINES, SCORING_ENGINES

router = APIRouter(prefix="/api/v1/geo/score", tags=["GEO/AEO Intelligence"])


def _latest_snapshot(db: Session, workspace_id: int) -> AIVisibilitySnapshot | None:
    return (
        db.query(AIVisibilitySnapshot)
        .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
        .order_by(desc(AIVisibilitySnapshot.scan_date))
        .first()
    )


# Per-engine citation/mention counts live on the snapshot as <platform>_citations.
def _engine_counts(snap: AIVisibilitySnapshot, engine_key: str) -> tuple[int, int]:
    """(citations, mentions) for an engine, read from the snapshot columns."""
    platform = GEO_ENGINES[engine_key]["platform"]
    cit = getattr(snap, f"{platform}_citations", 0) or 0
    men = getattr(snap, f"{platform}_mentions", 0) or 0
    return cit, men



def _engine_key_present(env_name: str) -> bool:
    """Engine có khoá cho KHÁCH đang gọi không (SaaS Phase 2: khoá theo khách, qua Settings)."""
    from app.config import Settings, get_settings
    if env_name in Settings.model_fields:
        return bool(getattr(get_settings(), env_name))
    from app.core.credentials import current_account_id
    # Khoá ngoài Settings (vd BING_SEARCH_API_KEY) là của Mắt Bão: khách không dùng.
    return current_account_id() is None and bool(os.environ.get(env_name))

@router.get("/summary")
def geo_summary(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """GEO Score + per-engine breakdown + 30-day trend."""
    snap = _latest_snapshot(db, workspace_id)
    if not snap:
        return {
            "workspace_id": workspace_id,
            "geo_score": 0.0,
            "geo_score_change": 0.0,
            "total_keywords": 0,
            "engines": [],
            "trend": [],
            "scanned_at": None,
            "has_data": False,
        }

    total_kw = snap.total_prompts_scanned or 0

    # Which engines actually ran in this snapshot? A daily quick-check only scans
    # a subset (AIO+Gemini), so engines with no result rows are "not checked"
    # here — distinct from "checked but cited 0". Used so partial snapshots
    # don't misreport ChatGPT/Perplexity as 0%.
    checked_platforms = {
        row[0] for row in
        db.query(AIVisibilityResult.platform)
        .filter(AIVisibilityResult.snapshot_id == snap.id)
        .distinct()
        .all()
    }

    # GEO Score: prefer the persisted value; fall back to computing it from the
    # snapshot's per-engine citation counts over engines that actually ran (so
    # snapshots taken before geo_score existed still show a score).
    geo_score = snap.geo_score or 0.0
    if not geo_score and total_kw:
        from app.core.geo_engines import compute_geo_score
        ratios = {
            GEO_ENGINES[k]["platform"]: (getattr(snap, f'{GEO_ENGINES[k]["platform"]}_citations', 0) or 0) / total_kw
            for k in SCORING_ENGINES
            if GEO_ENGINES[k]["platform"] in checked_platforms
        }
        geo_score = compute_geo_score(ratios)

    # Change vs previous snapshot
    prev = (
        db.query(AIVisibilitySnapshot)
        .filter(
            AIVisibilitySnapshot.workspace_id == workspace_id,
            AIVisibilitySnapshot.id != snap.id,
        )
        .order_by(desc(AIVisibilitySnapshot.scan_date))
        .first()
    )
    def _effective_geo(s):
        if s.geo_score:
            return s.geo_score
        tk = s.total_prompts_scanned or 0
        if not tk:
            return 0.0
        from app.core.geo_engines import compute_geo_score
        return compute_geo_score({
            GEO_ENGINES[k]["platform"]: (getattr(s, f'{GEO_ENGINES[k]["platform"]}_citations', 0) or 0) / tk
            for k in SCORING_ENGINES
        })
    geo_change = round(geo_score - _effective_geo(prev), 1) if prev else 0.0

    # Per-engine breakdown (live engines only; disabled engines reported as N/A)
    engines = []
    for key, cfg in GEO_ENGINES.items():
        key_present = _engine_key_present(cfg["api_key_env"])
        if cfg["status"] == "live":
            ran = cfg["platform"] in checked_platforms
            if not ran:
                # live engine but not part of this (partial/quick) scan
                engines.append({
                    "engine": key, "name": cfg["name"], "icon": cfg["icon"],
                    "status": "not_checked", "weight": cfg["weight"],
                    "cited": None, "mentioned": None, "total": total_kw,
                    "coverage_pct": None, "api_key_configured": key_present,
                })
                continue
            cit, men = _engine_counts(snap, key)
            pct = round((cit / total_kw) * 100, 1) if total_kw else 0.0
            engines.append({
                "engine": key, "name": cfg["name"], "icon": cfg["icon"],
                "status": "on", "weight": cfg["weight"],
                "cited": cit, "mentioned": men, "total": total_kw,
                "coverage_pct": pct, "api_key_configured": key_present,
            })
        else:
            engines.append({
                "engine": key, "name": cfg["name"], "icon": cfg["icon"],
                "status": "off", "weight": cfg["weight"],
                "cited": None, "mentioned": None, "total": total_kw,
                "coverage_pct": None, "api_key_configured": key_present,
                "note": cfg.get("notes", ""),
            })

    # 30-day trend
    trend_rows = (
        db.query(AIVisibilitySnapshot)
        .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
        .order_by(desc(AIVisibilitySnapshot.scan_date))
        .limit(30)
        .all()
    )
    trend = [
        {
            "date": r.scan_date.isoformat() if r.scan_date else None,
            "geo_score": r.geo_score or 0.0,
            "visibility_score": r.visibility_score or 0.0,
        }
        for r in reversed(trend_rows)
    ]

    return {
        "workspace_id": workspace_id,
        "geo_score": geo_score,
        "geo_score_change": geo_change,
        "visibility_score": snap.visibility_score or 0.0,
        "total_keywords": total_kw,
        "engines": engines,
        "trend": trend,
        "scanned_at": snap.scan_date.isoformat() if snap.scan_date else None,
        "has_data": True,
    }


@router.get("/compare-engines")
def compare_engines(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Keyword × engine citation matrix for the latest snapshot."""
    snap = _latest_snapshot(db, workspace_id)
    if not snap:
        return {"workspace_id": workspace_id, "engines": [], "rows": [], "has_data": False}

    results = (
        db.query(AIVisibilityResult)
        .filter(AIVisibilityResult.snapshot_id == snap.id)
        .all()
    )

    # column order = scoring engines (live, weighted)
    engine_cols = [
        {"engine": k, "name": GEO_ENGINES[k]["name"], "icon": GEO_ENGINES[k]["icon"]}
        for k in SCORING_ENGINES
    ]

    # group results by prompt → {engine_key: cell}
    by_prompt: dict[str, dict] = {}
    for r in results:
        # map stored platform → scoring engine key
        ekey = next((k for k in SCORING_ENGINES if GEO_ENGINES[k]["platform"] == r.platform), None)
        if not ekey:
            continue
        row = by_prompt.setdefault(r.prompt, {})
        if r.is_cited:
            state = "cited"
        elif r.is_mentioned:
            state = "mentioned"
        else:
            state = "none"
        row[ekey] = {"state": state, "url": r.citation_url, "position": r.citation_position}

    rows = []
    for prompt, cells in by_prompt.items():
        cited_count = sum(1 for c in cells.values() if c["state"] == "cited")
        # row color: green=multi-engine cited, yellow=partial, red=none
        if cited_count >= 2:
            color = "green"
        elif cited_count == 1 or any(c["state"] == "mentioned" for c in cells.values()):
            color = "yellow"
        else:
            color = "red"
        rows.append({
            "keyword": prompt,
            "cited_count": cited_count,
            "color": color,
            "cells": {k: cells.get(k, {"state": "na"}) for k in SCORING_ENGINES},
        })

    rows.sort(key=lambda x: x["cited_count"])  # gaps first
    return {
        "workspace_id": workspace_id,
        "engines": engine_cols,
        "rows": rows,
        "total_keywords": len(rows),
        "scanned_at": snap.scan_date.isoformat() if snap.scan_date else None,
        "has_data": True,
    }


@router.get("/keyword-detail")
def keyword_detail(
    workspace_id: int = Depends(require_workspace_access),
    keyword: str = Query(..., description="the tracked prompt/keyword to drill into"),
    db: Session = Depends(get_db),
):
    """
    Drill-down for ONE keyword: what each AI engine actually answered
    (response_snippet) and which URL it cited. This is the 'why' behind the
    matrix — it shows how customers phrase the query to the AI and what the AI
    grounded its answer on.
    """
    snap = _latest_snapshot(db, workspace_id)
    if not snap:
        return {"workspace_id": workspace_id, "keyword": keyword, "engines": [], "has_data": False}

    results = (
        db.query(AIVisibilityResult)
        .filter(
            AIVisibilityResult.snapshot_id == snap.id,
            AIVisibilityResult.prompt == keyword,
        )
        .all()
    )
    by_platform = {r.platform: r for r in results}

    engines = []
    search_volume = 0
    for k in SCORING_ENGINES:
        cfg = GEO_ENGINES[k]
        r = by_platform.get(cfg["platform"])
        if r is None:
            engines.append({
                "engine": k, "name": cfg["name"], "icon": cfg["icon"],
                "checked": False, "state": "na",
            })
            continue
        search_volume = r.search_volume or search_volume
        state = "cited" if r.is_cited else ("mentioned" if r.is_mentioned else "none")
        engines.append({
            "engine": k, "name": cfg["name"], "icon": cfg["icon"],
            "checked": True, "state": state,
            "is_cited": r.is_cited, "is_mentioned": r.is_mentioned,
            "citation_url": r.citation_url,
            "citation_position": r.citation_position,
            "answer_snippet": r.response_snippet,   # what the AI actually said
        })
    return {
        "workspace_id": workspace_id,
        "keyword": keyword,
        "search_volume": search_volume,
        "engines": engines,
        "scanned_at": snap.scan_date.isoformat() if snap.scan_date else None,
        "has_data": True,
    }


@router.get("/keywords")
def keywords_by_engine(
    workspace_id: int = Depends(require_workspace_access),
    engine: str = Query(..., description="engine key: google_aio|gemini|chatgpt|perplexity"),
    db: Session = Depends(get_db),
):
    """Cited / not-cited keyword list for a single engine."""
    cfg = GEO_ENGINES.get(engine)
    if not cfg:
        return {"error": f"unknown engine '{engine}'", "valid": list(GEO_ENGINES.keys())}
    snap = _latest_snapshot(db, workspace_id)
    if not snap:
        return {"workspace_id": workspace_id, "engine": engine, "keywords": [], "has_data": False}

    platform = cfg["platform"]
    results = (
        db.query(AIVisibilityResult)
        .filter(
            AIVisibilityResult.snapshot_id == snap.id,
            AIVisibilityResult.platform == platform,
        )
        .all()
    )
    keywords = [
        {
            "keyword": r.prompt,
            "is_cited": r.is_cited,
            "is_mentioned": r.is_mentioned,
            "citation_url": r.citation_url,
            "citation_position": r.citation_position,
            "search_volume": r.search_volume or 0,
        }
        for r in results
    ]
    keywords.sort(key=lambda k: (k["is_cited"], k["is_mentioned"]))  # gaps first
    return {
        "workspace_id": workspace_id,
        "engine": engine,
        "name": cfg["name"],
        "icon": cfg["icon"],
        "cited_count": sum(1 for k in keywords if k["is_cited"]),
        "total": len(keywords),
        "keywords": keywords,
        "has_data": True,
    }


@router.get("/engine-status")
def engine_status(
    workspace_id: int = Query(None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_active_user),
):
    """Which engines are enabled, API key configured, and last-check time."""
    last_check = None
    if workspace_id:
        assert_workspace_access(workspace_id, current_user)
        snap = _latest_snapshot(db, workspace_id)
        last_check = snap.scan_date.isoformat() if snap and snap.scan_date else None

    engines = []
    for key, cfg in GEO_ENGINES.items():
        engines.append({
            "engine": key,
            "name": cfg["name"],
            "icon": cfg["icon"],
            "status": cfg["status"],          # live | planned
            "enabled_default": cfg["enabled_default"],
            "weight": cfg["weight"],
            "api_key_env": cfg["api_key_env"],
            "api_key_configured": _engine_key_present(cfg["api_key_env"]),
            "check_interval_hours": cfg["check_interval_hours"],
            "notes": cfg.get("notes", ""),
        })
    return {
        "workspace_id": workspace_id,
        "last_check": last_check,
        "scoring_engines": SCORING_ENGINES,
        "engines": engines,
    }


def _fallback_prompts(db, workspace_id: int, brand: str) -> list[str]:
    """Starter prompts when AI suggestion is unavailable: use the workspace's
    tracked keywords, else brand-based generics."""
    try:
        from app.models.rank_tracker import TrackedKeyword
        kws = [
            k.keyword for k in db.query(TrackedKeyword)
            .filter(TrackedKeyword.workspace_id == workspace_id,
                    TrackedKeyword.is_active == True)  # noqa: E712
            .limit(5).all()
            if k.keyword
        ]
    except Exception:
        kws = []
    if kws:
        return kws
    b = (brand or "thương hiệu").strip()
    return [f"{b} là gì", f"{b} có tốt không", f"đánh giá {b}"]


def _run_scan_bg(workspace_id: int):
    """Resolve workspace + active prompts and run a full scan (background).
    AUTO-BOOTSTRAPS: if no prompts are enabled yet, generate a starter set
    (AI-suggested, else tracked keywords) + enable them, so "Check ngay" works
    out of the box without the user manually configuring prompts first."""
    from app.services.ai_visibility_service import ai_visibility_service
    import asyncio

    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            return
        domain = (ws.site_url or "").replace("https://", "").replace("http://", "").rstrip("/")
        industry = getattr(ws, "industry", None)

        async def _go():
            prompts = [
                p.prompt for p in db.query(AIVisibilityPromptConfig)
                .filter(
                    AIVisibilityPromptConfig.workspace_id == workspace_id,
                    AIVisibilityPromptConfig.is_active == True,  # noqa: E712
                ).all()
            ]
            if not prompts:
                # Auto-bootstrap a starter prompt set.
                try:
                    suggested = await ai_visibility_service.suggest_prompts(industry, ws.name)
                except Exception:
                    suggested = []
                suggested = [s for s in (suggested or []) if s][:5] or _fallback_prompts(db, workspace_id, ws.name)
                for p in suggested:
                    db.add(AIVisibilityPromptConfig(workspace_id=workspace_id, prompt=p, is_active=True))
                db.commit()
                prompts = suggested
            if not prompts:
                return
            await ai_visibility_service.scan_visibility(
                workspace_id=workspace_id,
                brand_name=ws.name,
                domain=domain,
                prompts=prompts,
                industry=industry,
                competitors=[],
                db=db,
            )

        from app.core.geo_scan_context import geo_scan_scope
        with geo_scan_scope(workspace_id, db):
            asyncio.run(_go())
    finally:
        db.close()


_CHECK_NOW_COOLDOWN_SECONDS = 600  # 10 min — each run burns real Gemini quota


@router.post("/check-now")
def check_now(
    background_tasks: BackgroundTasks,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Trigger a full GEO scan now (async). Auto-creates a starter prompt set on
    the first run so it always scans something.

    Cooldown-limited per workspace regardless of GEO_AUTO_SCAN_ENABLED (which
    only gates the unattended cron) — without this, a workspace owner could
    spam this endpoint and burn through the Gemini quota the flag was added
    to protect."""
    from app.core.geo_scan_context import scan_account_id
    scan_account_id(workspace_id, db)

    try:
        from app.infrastructure import get_redis
        redis = get_redis()
        cooldown_key = f"geo_check_now_cooldown:{workspace_id}"
        if not redis.set(cooldown_key, "1", nx=True, ex=_CHECK_NOW_COOLDOWN_SECONDS):
            ttl = redis.ttl(cooldown_key)
            return {
                "queued": False,
                "error": f"Đã quét gần đây — vui lòng đợi {max(ttl, 1)}s rồi thử lại.",
            }
    except Exception:
        pass  # Redis unavailable — degrade to no rate limit rather than block the feature.

    active = (
        db.query(AIVisibilityPromptConfig)
        .filter(
            AIVisibilityPromptConfig.workspace_id == workspace_id,
            AIVisibilityPromptConfig.is_active == True,  # noqa: E712
        )
        .count()
    )
    background_tasks.add_task(_run_scan_bg, workspace_id)
    if active == 0:
        return {"queued": True, "bootstrap": True,
                "message": "Chưa có prompt — đang tự tạo prompt gợi ý + quét lần đầu (vài phút). Tải lại sau."}
    return {"queued": True, "workspace_id": workspace_id, "active_prompts": active}
