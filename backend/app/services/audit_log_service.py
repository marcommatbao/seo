"""
GenSeo AI — Audit Log Service
==============================
Ghi và truy vấn audit logs.

Quy tắc quan trọng:
  - log_action() KHÔNG BAO GIỜ raise exception → dùng trong mọi nơi an toàn
  - Luôn gọi log_action() SAU khi action chính thành công để tránh false positives
  - payload_before/after: chỉ include fields thực sự thay đổi, không dump toàn bộ object
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.schemas.audit_log import AuditLogCreate, AuditLogFilters, AuditLogListResponse, AuditLogResponse

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
# Write
# ──────────────────────────────────────────────────────────────────────

def log_action(
    db:             Session,
    action:         str,
    *,
    workspace_id:   Optional[int]   = None,
    user_id:        Optional[int]   = None,
    user_email:     Optional[str]   = None,
    user_role:      Optional[str]   = None,
    entity_type:    Optional[str]   = None,
    entity_id:      Optional[str]   = None,
    entity_name:    Optional[str]   = None,
    payload_before: Optional[Any]   = None,
    payload_after:  Optional[Any]   = None,
    http_method:    Optional[str]   = None,
    http_path:      Optional[str]   = None,
    status_code:    Optional[int]   = None,
    ip_address:     Optional[str]   = None,
    user_agent:     Optional[str]   = None,
    status:         str             = "success",
    error_message:  Optional[str]   = None,
    transactional:  bool            = False,
) -> Optional[AuditLog]:
    """
    Ghi một audit log entry. Mặc định KHÔNG raise exception nếu lỗi.
    transactional=True: flush trong transaction của caller; lỗi được raise để
    caller rollback cả business change và audit, không tự commit/rollback.

    Ví dụ:
        log_action(db, AuditAction.PUBLISH,
                   workspace_id=ws_id, user_id=user.id,
                   entity_type=AuditEntity.ARTICLE, entity_id=str(article.id),
                   entity_name=article.slug)
    """
    try:
        entry = AuditLog(
            workspace_id=workspace_id,
            user_id=user_id,
            user_email=user_email,
            user_role=user_role,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            entity_name=entity_name,
            payload_before=_safe_json(payload_before),
            payload_after=_safe_json(payload_after),
            http_method=http_method,
            http_path=http_path,
            status_code=status_code,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:500] if user_agent else None,
            status=status,
            error_message=(error_message or "")[:1000] if error_message else None,
            created_at=datetime.now(timezone.utc),
        )
        db.add(entry)
        if transactional:
            db.flush()
        else:
            db.commit()
            db.refresh(entry)
        return entry
    except Exception as exc:
        if transactional:
            raise
        logger.warning("audit_log: failed to write entry action=%s: %s", action, exc)
        try:
            db.rollback()
        except Exception:
            pass
        return None


def log_action_failed(
    db:             Session,
    action:         str,
    error:          str,
    **kwargs: Any,
) -> Optional[AuditLog]:
    """Shortcut cho log_action với status='failed'."""
    return log_action(
        db, action,
        status="failed",
        error_message=str(error)[:1000],
        **kwargs,
    )


# ──────────────────────────────────────────────────────────────────────
# Read
# ──────────────────────────────────────────────────────────────────────

def get_audit_logs(
    db:      Session,
    filters: AuditLogFilters,
) -> AuditLogListResponse:
    """
    Truy vấn audit logs với filters.
    Trả về paginated response, không raise exception.
    """
    try:
        from sqlalchemy import select, func, and_

        conditions = []

        if filters.workspace_id is not None:
            conditions.append(AuditLog.workspace_id == filters.workspace_id)
        if filters.scope_workspace_ids is not None or filters.scope_user_ids is not None:
            from sqlalchemy import or_
            conditions.append(or_(
                AuditLog.workspace_id.in_(filters.scope_workspace_ids or [-1]),
                AuditLog.user_id.in_(filters.scope_user_ids or [-1]),
            ))
        if filters.user_id is not None:
            conditions.append(AuditLog.user_id == filters.user_id)
        if filters.user_email:
            conditions.append(AuditLog.user_email.ilike(f"%{filters.user_email}%"))
        if filters.action:
            conditions.append(AuditLog.action == filters.action)
        if filters.entity_type:
            conditions.append(AuditLog.entity_type == filters.entity_type)
        if filters.entity_id:
            conditions.append(AuditLog.entity_id == filters.entity_id)
        if filters.status:
            conditions.append(AuditLog.status == filters.status)
        if filters.date_from:
            conditions.append(AuditLog.created_at >= filters.date_from)
        if filters.date_to:
            conditions.append(AuditLog.created_at <= filters.date_to)

        where_clause = and_(*conditions) if conditions else True

        total = db.execute(
            select(func.count(AuditLog.id)).where(where_clause)
        ).scalar_one()

        offset = (filters.page - 1) * filters.limit
        rows = db.execute(
            select(AuditLog)
            .where(where_clause)
            .order_by(AuditLog.created_at.desc())
            .offset(offset)
            .limit(filters.limit)
        ).scalars().all()

        return AuditLogListResponse(
            total=total,
            page=filters.page,
            limit=filters.limit,
            items=[AuditLogResponse.model_validate(r) for r in rows],
        )

    except Exception as exc:
        logger.error("audit_log: get_audit_logs failed: %s", exc)
        return AuditLogListResponse(total=0, page=filters.page, limit=filters.limit, items=[])


def get_recent_by_entity(
    db:          Session,
    entity_type: str,
    entity_id:   str,
    limit:       int = 20,
) -> list[AuditLogResponse]:
    """
    Lấy lịch sử thay đổi của 1 entity cụ thể.

    Ví dụ: get_recent_by_entity(db, "article", "42")
    """
    try:
        from sqlalchemy import select
        rows = db.execute(
            select(AuditLog)
            .where(AuditLog.entity_type == entity_type, AuditLog.entity_id == str(entity_id))
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        ).scalars().all()
        return [AuditLogResponse.model_validate(r) for r in rows]
    except Exception as exc:
        logger.error("audit_log: get_recent_by_entity failed: %s", exc)
        return []


def get_user_activity(
    db:          Session,
    user_id:     int,
    workspace_id: Optional[int] = None,
    limit:       int = 50,
) -> list[AuditLogResponse]:
    """Lấy activity gần đây của 1 user."""
    filters = AuditLogFilters(
        user_id=user_id,
        workspace_id=workspace_id,
        page=1,
        limit=limit,
    )
    result = get_audit_logs(db, filters)
    return result.items


# ──────────────────────────────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────────────────────────────

def _safe_json(value: Any) -> Any:
    """Convert value to JSON-serializable form. Return None if fails."""
    if value is None:
        return None
    if isinstance(value, (dict, list, str, int, float, bool)):
        return value
    try:
        import json
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        try:
            # SQLAlchemy models: use __dict__
            d = {k: v for k, v in vars(value).items() if not k.startswith("_")}
            return d
        except Exception:
            return str(value)[:500]
