"""
GenSeo AI — Keyword Alert API Routes  ★  Alert System
========================================================
Endpoints for listing, reading, and triggering keyword alerts.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from app.models.database import SessionLocal
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.models.keyword_alert import KeywordAlert

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  LIST ALERTS
# ══════════════════════════════════════════════════════════════════════

@router.get("/{workspace_id}")
async def list_alerts(
    workspace_id: int = Depends(require_workspace_access),
    severity: Optional[str] = None,
    is_read: Optional[bool] = None,
    limit: int = 50,
    offset: int = 0,
):
    """
    Lấy danh sách keyword alerts cho workspace.
    Filter: ?severity=critical|warning|success|info  &is_read=false
    """
    db = SessionLocal()
    try:
        query = db.query(KeywordAlert).filter(
            KeywordAlert.workspace_id == workspace_id,
        )

        if severity:
            query = query.filter(KeywordAlert.severity == severity)
        if is_read is not None:
            query = query.filter(KeywordAlert.is_read == is_read)

        total = query.count()

        alerts = (
            query
            .order_by(KeywordAlert.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

        return {
            "success": True,
            "alerts": [a.to_dict() for a in alerts],
            "total": total,
            "limit": limit,
            "offset": offset,
        }
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  ALERT SUMMARY
# ══════════════════════════════════════════════════════════════════════

@router.get("/{workspace_id}/summary")
async def alert_summary(workspace_id: int = Depends(require_workspace_access)):
    """Tổng quan alerts: count by severity + unread count."""
    db = SessionLocal()
    try:
        all_alerts = db.query(KeywordAlert).filter(
            KeywordAlert.workspace_id == workspace_id,
        ).all()

        unread = sum(1 for a in all_alerts if not a.is_read)
        by_severity = {}
        for sev in ["critical", "warning", "success", "info"]:
            by_severity[sev] = sum(1 for a in all_alerts if a.severity == sev)

        # Recent (last 7 days)
        from datetime import datetime, timedelta, timezone
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)
        recent = [a for a in all_alerts if a.created_at and a.created_at >= cutoff]

        return {
            "success": True,
            "workspace_id": workspace_id,
            "total": len(all_alerts),
            "unread": unread,
            "by_severity": by_severity,
            "recent_7d": len(recent),
            "recent_critical": sum(1 for a in recent if a.severity == "critical"),
            "recent_warning": sum(1 for a in recent if a.severity == "warning"),
            "recent_gains": sum(1 for a in recent if a.severity == "success"),
        }
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  MARK AS READ
# ══════════════════════════════════════════════════════════════════════

class MarkReadRequest(BaseModel):
    alert_ids: list[int] = Field(..., description="List of alert IDs to mark as read")


@router.post("/mark-read")
async def mark_alerts_read(
    request: MarkReadRequest,
    current_user: User = Depends(get_current_active_user),
):
    """Đánh dấu alerts đã đọc (chỉ áp dụng cho alert thuộc workspace user có quyền truy cập)."""
    db = SessionLocal()
    try:
        updated = 0
        for aid in request.alert_ids:
            alert = db.query(KeywordAlert).filter(KeywordAlert.id == aid).first()
            if not alert:
                continue
            try:
                assert_workspace_access(alert.workspace_id, current_user)
            except HTTPException:
                # User không có quyền trên workspace của alert này — bỏ qua, không lộ dữ liệu
                continue
            if not alert.is_read:
                alert.is_read = True
                updated += 1

        db.commit()
        return {"success": True, "updated": updated}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(500, f"Lỗi cập nhật: {str(e)}")
    finally:
        db.close()


@router.post("/mark-all-read/{workspace_id}")
async def mark_all_read(workspace_id: int = Depends(require_workspace_access)):
    """Đánh dấu tất cả alerts đã đọc cho workspace."""
    db = SessionLocal()
    try:
        updated = (
            db.query(KeywordAlert)
            .filter(
                KeywordAlert.workspace_id == workspace_id,
                KeywordAlert.is_read == False,
            )
            .update({"is_read": True})
        )
        db.commit()
        return {"success": True, "updated": updated}
    except Exception as e:
        db.rollback()
        raise HTTPException(500, f"Lỗi: {str(e)}")
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  MANUAL TRIGGER — Run check now
# ══════════════════════════════════════════════════════════════════════

@router.post("/run-check/{workspace_id}")
async def run_check(workspace_id: int = Depends(require_workspace_access)):
    """Chạy keyword alert check thủ công (admin trigger)."""
    try:
        from app.services.keyword_monitor import run_keyword_alert_check
        alerts = await run_keyword_alert_check(workspace_id)
        return {
            "success": True,
            "alerts_generated": len(alerts),
            "alerts": alerts[:20],  # Cap at 20 for response
        }
    except Exception as e:
        logger.error("Manual keyword alert check failed: %s", e, exc_info=True)
        raise HTTPException(500, f"Check thất bại: {str(e)}")
