"""
GenSeo AI — Audit Logs API  ★  Admin Only
==========================================
GET  /audit-logs        — paginated list (admin: own workspace, superadmin: all)
GET  /audit-logs/export — CSV export (superadmin only)
"""
from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import (
    assert_workspace_access, require_admin, require_superadmin, require_mfa_if_admin,
)
from app.schemas.audit_log import AuditLogFilters, AuditLogListResponse
from app.services.audit_log_service import get_audit_logs

router = APIRouter()


@router.get("", response_model=AuditLogListResponse, dependencies=[Depends(require_mfa_if_admin)])
def list_audit_logs(
    # Filters
    workspace_id: Optional[int]  = Query(None),
    user_id:      Optional[int]  = Query(None),
    user_email:   Optional[str]  = Query(None),
    action:       Optional[str]  = Query(None),
    entity_type:  Optional[str]  = Query(None),
    entity_id:    Optional[str]  = Query(None),
    status:       Optional[str]  = Query(None),
    date_from:    Optional[str]  = Query(None, description="ISO datetime string"),
    date_to:      Optional[str]  = Query(None, description="ISO datetime string"),
    # Pagination
    page:         int            = Query(default=1,  ge=1),
    limit:        int            = Query(default=50, ge=1, le=500),
    # Auth
    db:           Session        = Depends(get_db),
    current_user: User           = Depends(require_admin),
) -> AuditLogListResponse:
    """
    List audit logs.
    - admin: can only see logs for their own workspaces
    - superadmin: can see all logs
    """
    # Parse dates safely
    dt_from = _parse_dt(date_from)
    dt_to   = _parse_dt(date_to)

    # Admin role: restrict to workspace(s) they manage.
    # superadmin can query any workspace (or all if workspace_id is None).
    if current_user.role == "admin" and workspace_id is None:
        workspace_id = current_user.workspace_ids[0] if hasattr(current_user, "workspace_ids") and current_user.workspace_ids else None
    # Enforced even when workspace_id IS explicitly passed — previously an
    # admin restricted to workspace 3 could read workspace 9's audit trail
    # just by adding ?workspace_id=9, since the check above only ran when
    # the param was omitted.
    assert_workspace_access(workspace_id, current_user, db)

    # Không chỉ định workspace: admin của khách chỉ thấy log của website và
    # nhân viên CÙNG KHÁCH — trước đây thấy log của mọi khách.
    scope_ws = scope_users = None
    if current_user.role != "superadmin":
        from app.core.tenant import accessible_workspace_ids, user_account_id
        from app.models.account import INTERNAL_ACCOUNT_ID
        scope_ws = accessible_workspace_ids(current_user, db) or []
        acc = user_account_id(current_user)
        uq = db.query(User.id)
        uq = uq.filter((User.account_id == acc) | (User.account_id.is_(None))) if acc == INTERNAL_ACCOUNT_ID \
            else uq.filter(User.account_id == acc)
        scope_users = [r[0] for r in uq.all()]

    filters = AuditLogFilters(
        scope_workspace_ids=scope_ws,
        scope_user_ids=scope_users,
        workspace_id=workspace_id,
        user_id=user_id,
        user_email=user_email,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        status=status,
        date_from=dt_from,
        date_to=dt_to,
        page=page,
        limit=limit,
    )
    return get_audit_logs(db, filters)


@router.get("/export", dependencies=[Depends(require_mfa_if_admin)])
def export_audit_logs_csv(
    workspace_id: Optional[int] = Query(None),
    user_email:   Optional[str] = Query(None),
    action:       Optional[str] = Query(None),
    entity_type:  Optional[str] = Query(None),
    date_from:    Optional[str] = Query(None),
    date_to:      Optional[str] = Query(None),
    db:           Session       = Depends(get_db),
    _:            User          = Depends(require_superadmin),
) -> StreamingResponse:
    """Export audit logs as CSV. Superadmin only."""
    dt_from = _parse_dt(date_from)
    dt_to   = _parse_dt(date_to)

    filters = AuditLogFilters(
        workspace_id=workspace_id,
        user_email=user_email,
        action=action,
        entity_type=entity_type,
        date_from=dt_from,
        date_to=dt_to,
        page=1,
        limit=5000,  # max export rows
    )
    result = get_audit_logs(db, filters)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "created_at", "workspace_id", "user_email", "user_role",
        "action", "entity_type", "entity_id", "entity_name",
        "http_method", "http_path", "status_code",
        "ip_address", "status", "error_message",
    ])
    for row in result.items:
        writer.writerow([
            row.id,
            row.created_at.isoformat() if row.created_at else "",
            row.workspace_id or "",
            row.user_email or "",
            row.user_role or "",
            row.action,
            row.entity_type or "",
            row.entity_id or "",
            row.entity_name or "",
            row.http_method or "",
            row.http_path or "",
            row.status_code or "",
            row.ip_address or "",
            row.status,
            row.error_message or "",
        ])

    output.seek(0)
    filename = f"audit_logs_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ──────────────────────────────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────────────────────────────

def _parse_dt(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f",
                "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None
