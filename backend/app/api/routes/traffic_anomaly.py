"""
GenSeo AI — Traffic Anomaly Detection API  ★  v1.0
=====================================================
Dashboard endpoints for viewing and managing anomalies.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Depends

from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user, require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/anomaly", tags=["Traffic Anomaly"])


# ── Run Detection ────────────────────────────────────────────────────

@router.post("/detect/{workspace_id}")
async def trigger_detection(workspace_id: int = Depends(require_workspace_access)):
    """Manually trigger anomaly detection for a workspace."""
    from app.services.traffic_anomaly import run_anomaly_detection
    result = await run_anomaly_detection(workspace_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Detection failed"))
    return result


@router.post("/detect-all")
async def trigger_detection_all(_admin: User = Depends(require_admin)):
    """Run anomaly detection for ALL workspaces CỦA KHÁCH người gọi (superadmin: mọi khách)."""
    from app.core.tenant import account_workspace_filter
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace
    from app.services.traffic_anomaly import run_anomaly_detection

    db = SessionLocal()
    try:
        workspaces = account_workspace_filter(
            db.query(Workspace).filter(Workspace.is_active == True), Workspace, _admin).all()
        ws_ids = [ws.id for ws in workspaces]
    finally:
        db.close()

    results = []
    for ws_id in ws_ids:
        try:
            r = await run_anomaly_detection(ws_id)
            results.append({"workspace_id": ws_id, **r})
        except Exception as e:
            results.append({"workspace_id": ws_id, "success": False, "error": str(e)})

    return {
        "success": True,
        "total_workspaces": len(ws_ids),
        "results": results,
    }


# ── Dashboard Summary ───────────────────────────────────────────────

@router.get("/summary/{workspace_id}")
async def get_summary(workspace_id: int = Depends(require_workspace_access)):
    """Get anomaly summary counts for dashboard header cards."""
    from app.services.traffic_anomaly import get_dashboard_summary
    return await get_dashboard_summary(workspace_id)


# ── List Anomalies (paginated) ───────────────────────────────────────

@router.get("/list/{workspace_id}")
async def list_anomalies(
    workspace_id: int = Depends(require_workspace_access),
    severity: Optional[str] = Query(None, description="critical|warning|info|positive"),
    days: int = Query(30, ge=1, le=365),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=5, le=100),
):
    """List anomalies for a workspace with optional severity filter."""
    from app.services.traffic_anomaly import get_anomalies
    return await get_anomalies(
        workspace_id,
        severity=severity,
        days=days,
        page=page,
        per_page=per_page,
    )


# ── Resolve Anomaly ─────────────────────────────────────────────────

@router.post("/resolve/{anomaly_id}")
async def resolve(anomaly_id: int, current_user: User = Depends(get_current_active_user)):
    """Mark an anomaly as resolved."""
    from app.models.database import SessionLocal
    from app.models.traffic_anomaly import TrafficAnomaly
    db = SessionLocal()
    try:
        anomaly = db.query(TrafficAnomaly).filter(TrafficAnomaly.id == anomaly_id).first()
        if not anomaly:
            raise HTTPException(status_code=404, detail="Anomaly not found")
        assert_workspace_access(anomaly.workspace_id, current_user)
    finally:
        db.close()

    from app.services.traffic_anomaly import resolve_anomaly
    result = await resolve_anomaly(anomaly_id)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result


# ── Settings GET/POST ────────────────────────────────────────────────

# Global defaults (mirrors traffic_anomaly.py constants)
_DEFAULT_SETTINGS = {
    "clickDropThreshold": 25.0,
    "posDropThreshold": 3.0,
    "ctrDropThreshold": 20.0,
    "impressionDropThreshold": 20.0,
    "notifyTelegram": True,
}


@router.get("/settings/{workspace_id}")
async def get_settings(workspace_id: int = Depends(require_workspace_access)):
    """Get per-workspace anomaly detection thresholds."""
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace không tồn tại")
        return {
            "workspace_id": workspace_id,
            "clickDropThreshold": ws.anomaly_click_drop_threshold or _DEFAULT_SETTINGS["clickDropThreshold"],
            "posDropThreshold": ws.anomaly_position_drop_threshold or _DEFAULT_SETTINGS["posDropThreshold"],
            "ctrDropThreshold": ws.anomaly_ctr_drop_threshold or _DEFAULT_SETTINGS["ctrDropThreshold"],
            "impressionDropThreshold": ws.anomaly_impression_drop_threshold or _DEFAULT_SETTINGS["impressionDropThreshold"],
            "notifyTelegram": ws.anomaly_notify_telegram if ws.anomaly_notify_telegram is not None else _DEFAULT_SETTINGS["notifyTelegram"],
        }
    finally:
        db.close()


@router.post("/settings/{workspace_id}")
async def save_settings(body: dict, workspace_id: int = Depends(require_workspace_access)):
    """Save per-workspace anomaly detection thresholds."""
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace không tồn tại")

        if "clickDropThreshold" in body:
            ws.anomaly_click_drop_threshold = float(body["clickDropThreshold"])
        if "posDropThreshold" in body:
            ws.anomaly_position_drop_threshold = float(body["posDropThreshold"])
        if "ctrDropThreshold" in body:
            ws.anomaly_ctr_drop_threshold = float(body["ctrDropThreshold"])
        if "impressionDropThreshold" in body:
            ws.anomaly_impression_drop_threshold = float(body["impressionDropThreshold"])
        if "notifyTelegram" in body:
            ws.anomaly_notify_telegram = bool(body["notifyTelegram"])

        db.commit()
        logger.info("✅ Anomaly settings saved for ws=%d", workspace_id)
        return {"success": True, "workspace_id": workspace_id}
    finally:
        db.close()


# ── Generate AI Summary (on-demand) ─────────────────────────────────

@router.post("/generate-summary/{anomaly_id}")
async def generate_summary(anomaly_id: int, current_user: User = Depends(get_current_active_user)):
    """Regenerate AI summary for a specific anomaly."""
    from app.models.database import SessionLocal
    from app.models.traffic_anomaly import TrafficAnomaly
    db = SessionLocal()
    try:
        anomaly = db.query(TrafficAnomaly).filter(TrafficAnomaly.id == anomaly_id).first()
        if not anomaly:
            raise HTTPException(status_code=404, detail="Anomaly not found")
        assert_workspace_access(anomaly.workspace_id, current_user)
    finally:
        db.close()

    from app.services.traffic_anomaly import generate_ai_summary_for_anomaly
    result = await generate_ai_summary_for_anomaly(anomaly_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result
