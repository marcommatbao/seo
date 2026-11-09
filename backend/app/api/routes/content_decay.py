"""
GenSeo AI — Content Decay API  ★  v1.0
=========================================
Endpoints for content decay detection and management.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel

from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/content-decay", tags=["Content Decay Detection"])


@router.post("/detect/{workspace_id}")
async def trigger_detection(workspace_id: int = Depends(require_workspace_access)):
    """Run content decay detection for a workspace."""
    from app.services.content_decay import run_decay_detection
    result = await run_decay_detection(workspace_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.get("/summary/{workspace_id}")
async def get_summary(workspace_id: int = Depends(require_workspace_access)):
    """Get decay summary for dashboard cards."""
    from app.services.content_decay import get_decay_summary
    return await get_decay_summary(workspace_id)


@router.get("/list/{workspace_id}")
async def list_decay(
    workspace_id: int = Depends(require_workspace_access),
    severity: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=5, le=100),
):
    """List decaying pages with optional severity filter."""
    from app.services.content_decay import get_decay_list
    return await get_decay_list(workspace_id, severity, page, per_page)


@router.post("/update/{decay_id}")
async def update_status(decay_id: int, status: str = Query("refreshed"), current_user: User = Depends(get_current_active_user)):
    """Update status of a decay record (rewriting/refreshed/ignored)."""
    from app.models.database import SessionLocal
    from app.models.content_decay import ContentDecay
    db = SessionLocal()
    try:
        decay = db.query(ContentDecay).filter(ContentDecay.id == decay_id).first()
        if not decay:
            raise HTTPException(status_code=404, detail="Decay record not found")
        assert_workspace_access(decay.workspace_id, current_user)
    finally:
        db.close()

    from app.services.content_decay import update_decay_status
    result = await update_decay_status(decay_id, status)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result


class AIFixRequest(BaseModel):
    decay_id: int

@router.post("/ai-analysis")
async def ai_analysis_decay(req: AIFixRequest, current_user: User = Depends(get_current_active_user)):
    """Generate AI analysis for a decaying page."""
    from app.models.database import SessionLocal
    from app.models.content_decay import ContentDecay
    db = SessionLocal()
    try:
        decay = db.query(ContentDecay).filter(ContentDecay.id == req.decay_id).first()
        if not decay:
            raise HTTPException(status_code=404, detail="Decay record not found")
        assert_workspace_access(decay.workspace_id, current_user)
    finally:
        db.close()

    from app.services.content_decay import ai_analyze_decay
    result = await ai_analyze_decay(req.decay_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


# ── Phase 8: Auto-Optimizer Endpoints ────────────────────────────────

@router.post("/auto-rewrite/{workspace_id}")
async def auto_rewrite(workspace_id: int = Depends(require_workspace_access)):
    """Auto-queue critical decay pages for AI rewrite."""
    from app.services.content_decay import auto_rewrite_critical
    result = await auto_rewrite_critical(workspace_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.post("/auto-refresh/{workspace_id}")
async def auto_refresh(workspace_id: int = Depends(require_workspace_access)):
    """Smart-schedule warning/moderate decay pages for refresh."""
    from app.services.auto_optimizer import schedule_auto_refreshes
    result = await schedule_auto_refreshes(workspace_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.post("/track-impact/{decay_id}")
async def track_impact(decay_id: int, current_user: User = Depends(get_current_active_user)):
    """Track post-optimization recovery impact using GSC data."""
    from app.models.database import SessionLocal
    from app.models.content_decay import ContentDecay
    db = SessionLocal()
    try:
        decay = db.query(ContentDecay).filter(ContentDecay.id == decay_id).first()
        if not decay:
            raise HTTPException(status_code=404, detail="Decay record not found")
        assert_workspace_access(decay.workspace_id, current_user)
    finally:
        db.close()

    from app.services.content_decay import track_rewrite_impact
    result = await track_rewrite_impact(decay_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result
