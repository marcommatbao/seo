"""
GenSeo AI — SEO Intelligence OS routes (Slice 1)  ★  Knowledge Feed
===================================================================
Read the scored knowledge feed; surface critical items for the dashboard
banner + weekly digest; admin-only manual ingest trigger.
Policy candidates / approval / module adapters arrive in Slice 2/3.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.knowledge import KnowledgeItem, KnowledgeSource
from app.middleware.auth_middleware import require_admin, require_platform_admin, require_workspace_access

router = APIRouter()


@router.get("/feed")
def get_feed(
    tier: Optional[int] = Query(None, description="1|2|3 source tier"),
    topic: Optional[str] = Query(None),
    module: Optional[str] = Query(None, description="affected module filter"),
    min_importance: int = Query(0, ge=0, le=100),
    level: Optional[str] = Query(None, description="low|watchlist|medium|high|critical"),
    conflict: bool = Query(False, description="only items with conflicting signals"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Scored knowledge stream, newest-important first."""
    q = db.query(KnowledgeItem).filter(KnowledgeItem.importance_score >= min_importance)
    if tier:
        q = q.filter(KnowledgeItem.source_tier == tier)
    if level:
        q = q.filter(KnowledgeItem.level == level)
    items = (
        q.order_by(KnowledgeItem.importance_score.desc(), KnowledgeItem.published_at.desc())
        .limit(limit * 2)  # over-fetch, JSON filters applied in Python
        .all()
    )
    out = []
    for it in items:
        if topic and topic not in (it.topics or []):
            continue
        if module and module not in (it.affected_modules or []):
            continue
        if conflict and not (it.score_breakdown or {}).get("conflict"):
            continue
        out.append(it.to_dict())
        if len(out) >= limit:
            break
    return {"total": len(out), "items": out}


@router.get("/items/{item_id}")
def get_item(item_id: int, db: Session = Depends(get_db)):
    """Full knowledge item — used by the Impact-tab inspector (which only has
    an id) so it shows real summary/topics/modules, not a stub."""
    it = db.query(KnowledgeItem).filter(KnowledgeItem.id == item_id).first()
    if not it:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Item không tồn tại")
    return it.to_dict()


@router.get("/critical")
def get_critical(days: int = Query(7, ge=1, le=30), db: Session = Depends(get_db)):
    """Latest alert-worthy items (for the dashboard banner). Empty → no banner."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    items = (
        db.query(KnowledgeItem)
        .filter(KnowledgeItem.is_alert == True, KnowledgeItem.discovered_at >= cutoff)  # noqa: E712
        .order_by(KnowledgeItem.importance_score.desc(), KnowledgeItem.discovered_at.desc())
        .limit(5).all()
    )
    return {"count": len(items), "items": [i.to_dict() for i in items]}


@router.get("/digest")
def get_digest(days: int = Query(7, ge=1, le=30), db: Session = Depends(get_db)):
    """Weekly Summary adapter source: ONLY high/critical items (≥70) +
    policies ACTIVATED in the window. Strict filter — never the whole feed."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    items = (
        db.query(KnowledgeItem)
        .filter(KnowledgeItem.importance_score >= 70, KnowledgeItem.discovered_at >= cutoff)
        .order_by(KnowledgeItem.importance_score.desc())
        .limit(15).all()
    )
    from app.models.knowledge import PolicyRule
    activated = (
        db.query(PolicyRule)
        .filter(PolicyRule.status == "enforced", PolicyRule.activated_at >= cutoff)
        .order_by(PolicyRule.activated_at.desc())
        .limit(10).all()
    )
    return {
        "days": days,
        "count": len(items),
        "items": [i.to_dict() for i in items],
        "activated_count": len(activated),
        "activated_policies": [{
            "id": p.id, "title": p.title, "severity": p.severity,
            "summary": p.summary,
            "affected_modules": p.affected_modules or [],
            "activated_at": str(p.activated_at) if p.activated_at else None,
        } for p in activated],
    }


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    """Counts by level + policy lifecycle + source health for the header band."""
    rows = dict(
        db.query(KnowledgeItem.level, func.count(KnowledgeItem.id))
        .group_by(KnowledgeItem.level).all()
    )
    total = sum(rows.values())
    sources = db.query(KnowledgeSource).filter(KnowledgeSource.is_active == True).count()  # noqa: E712
    last = db.query(func.max(KnowledgeSource.last_fetched_at)).scalar()

    from app.models.knowledge import PolicyRule
    pol = dict(
        db.query(PolicyRule.status, func.count(PolicyRule.id))
        .group_by(PolicyRule.status).all()
    )

    # Top topics — aggregate the JSON `topics` arrays (cheap at this scale).
    from collections import Counter
    cnt: Counter = Counter()
    conflict_topics: Counter = Counter()
    by_tier: dict = {1: 0, 2: 0, 3: 0}
    conflict_count = 0
    for tp, st, bd in db.query(KnowledgeItem.topics, KnowledgeItem.source_tier, KnowledgeItem.score_breakdown).all():
        for t in (tp or []):
            cnt[t] += 1
        if st in by_tier:
            by_tier[st] += 1
        if (bd or {}).get("conflict"):
            conflict_count += 1
            if tp:
                conflict_topics[tp[0]] += 1
    top_topics = [{"topic": t, "count": c} for t, c in cnt.most_common(10)]

    return {
        "total_items": total,
        "by_level": rows,
        "top_topics": top_topics,
        "by_tier": by_tier,
        "conflict_count": conflict_count,
        "conflict_topics": [{"topic": t, "count": c} for t, c in conflict_topics.most_common(5)],
        "active_sources": sources,
        "last_fetched_at": str(last) if last else None,
        "policies": {
            "recommended": pol.get("recommended", 0),   # awaiting approval
            "enforced": pol.get("enforced", 0),          # active
            "advisory": pol.get("advisory", 0),
            "archived": pol.get("archived", 0),
            "total": sum(pol.values()),
        },
    }


@router.get("/sources")
def list_sources(db: Session = Depends(get_db)):
    src = db.query(KnowledgeSource).order_by(KnowledgeSource.tier, KnowledgeSource.name).all()
    return {
        "sources": [{
            "id": s.id, "name": s.name, "tier": s.tier, "source_type": s.source_type,
            "site_url": s.site_url, "is_active": s.is_active,
            "credibility_score": s.credibility_score,
            "last_fetched_at": str(s.last_fetched_at) if s.last_fetched_at else None,
        } for s in src]
    }


# ── Impact Analyzer (Tab 2) ────────────────────────────────────────────

@router.get("/impact")
def get_impact(db: Session = Depends(get_db)):
    """Knowledge items grouped by affected module + whether a policy exists."""
    from app.services import policy_engine_service
    return policy_engine_service.impact_by_module(db)


# ── Article Manager adapter — policy risk flags ────────────────────────

@router.get("/article-risk/{workspace_id}")
def get_article_risk(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Flag existing articles against enforced content policies (heuristic,
    gated — empty when no relevant enforced policy)."""
    from app.services.policy_adapter_service import article_risk
    return article_risk(db, workspace_id)


# ── Content Policy Engine (Tab 3) ──────────────────────────────────────

@router.get("/policies")
def list_policies(
    status: Optional[str] = Query(None, description="advisory|recommended|enforced|archived"),
    module: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    from app.services import policy_engine_service
    return {"policies": policy_engine_service.list_policies(db, status, module)}


@router.get("/policies/{policy_id}")
def policy_detail(policy_id: int, db: Session = Depends(get_db)):
    from app.services import policy_engine_service
    d = policy_engine_service.policy_detail(db, policy_id)
    if not d:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Policy không tồn tại")
    return d


@router.post("/policies/generate")
def generate_policies(background: BackgroundTasks, _user=Depends(require_platform_admin)):
    """Admin-only: draft policy candidates from high-importance items (≥70),
    in the background (AI-gated + capped). Page polls /stats."""
    from app.services.policy_engine_service import generate_candidates
    background.add_task(generate_candidates)
    return {"status": "started", "message": "Đang soạn policy candidate ở chế độ nền…"}


@router.post("/policies/{policy_id}/{action}")
def policy_action(
    policy_id: int,
    action: str,
    body: Optional[dict] = None,
    db: Session = Depends(get_db),
    user=Depends(require_platform_admin),
):
    """Admin-only lifecycle action: approve|request_changes|archive|rollback|deactivate."""
    from app.services import policy_engine_service
    notes = (body or {}).get("notes") if isinstance(body, dict) else None
    res = policy_engine_service.transition(db, policy_id, action, user, notes)
    if res.get("error"):
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=res["error"])
    return res


# ── Slice 3: enforced-policy guardrails + kill-switch ──────────────────

@router.get("/guardrails")
def get_guardrails(db: Session = Depends(get_db)):
    """Kill-switch state + enforced recommendations grouped by module."""
    from app.services.policy_adapter_service import get_active_guardrails
    return get_active_guardrails(db)


@router.post("/guardrails/toggle")
def toggle_guardrails(body: Optional[dict] = None, db: Session = Depends(get_db), _user=Depends(require_platform_admin)):
    """Admin kill-switch. Body {enabled: bool}; omit to flip. Takes effect
    immediately (next generation/audit), no redeploy."""
    from app.services.policy_adapter_service import is_enabled, set_enabled
    desired = (body or {}).get("enabled")
    new_val = (not is_enabled(db)) if desired is None else bool(desired)
    set_enabled(db, new_val)
    return {"enabled": new_val}


@router.post("/rescore")
def trigger_rescore(force: bool = Query(False), db: Session = Depends(get_db), _user=Depends(require_platform_admin)):
    """Admin: re-score ALL historical items to the current 7-factor model +
    conflict. Synchronous (deterministic, no external calls). Returns the audit
    summary (rescored / status_changed / conflicts / manual_review)."""
    from app.services.knowledge_intel_service import rescore_all
    return rescore_all(db, force=force)


@router.post("/ingest")
def trigger_ingest(background: BackgroundTasks, _user=Depends(require_platform_admin)):
    """Admin-only: kick off a full ingest in the BACKGROUND and return
    immediately. Fetching 5 RSS feeds inline could exceed the gateway/worker
    timeout → 502. The ingest runs after the response (own DB session); the
    page polls /stats to show results."""
    from app.services.knowledge_intel_service import ingest_all
    background.add_task(ingest_all)
    return {"status": "started", "message": "Đang quét nguồn ở chế độ nền — kết quả cập nhật sau ~10-40 giây."}
