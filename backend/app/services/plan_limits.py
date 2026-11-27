"""
GenSeo AI — Hạn mức theo gói  ★ SaaS Phase 1
============================================
get_limits(account)        → hạn mức hiệu lực (gói + plan_overrides_json)
check_or_raise(db, account_id, metric) → 402 PLAN_LIMIT_REACHED khi vượt

None = không giới hạn (gói 'internal'). Phase 1 móc 'websites'; các metric khác
(tracked_keywords, members, …) móc ở Phase 4 theo cùng hàm này.
"""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException

from app.models.account import Account, Plan

_METRIC_COLUMN = {
    "websites": "max_websites",
    "tracked_keywords": "max_tracked_keywords",
    "crawl_pages_per_audit": "max_crawl_pages_per_audit",
    "audit_schedules": "max_audit_schedules",
    "members": "max_members",
    "google_connections": "max_google_connections",
}


def get_limit(db, account_id: int, metric: str) -> Optional[int]:
    col = _METRIC_COLUMN[metric]
    acc = db.query(Account).filter(Account.id == account_id).first()
    if acc is None:
        return None  # account chưa bootstrap (vd test cũ) → không chặn
    overrides = acc.plan_overrides_json or {}
    if col in overrides:
        return overrides[col]
    plan = db.query(Plan).filter(Plan.code == acc.plan_code).first()
    return getattr(plan, col, None) if plan else None


def usage(db, account_id: int, metric: str) -> int:
    if metric == "websites":
        from app.models.workspace import Workspace
        return db.query(Workspace).filter(Workspace.account_id == account_id,
                                          Workspace.is_active == True).count()  # noqa: E712
    if metric == "members":
        from app.models.auth import User
        return db.query(User).filter(User.account_id == account_id,
                                     User.is_active == True).count()  # noqa: E712
    if metric == "google_connections":
        from app.models.google_connection import GoogleConnection
        return db.query(GoogleConnection).filter(GoogleConnection.account_id == account_id,
                                                 GoogleConnection.status != "revoked").count()
    from app.models.workspace import Workspace
    ws_ids = db.query(Workspace.id).filter(Workspace.account_id == account_id)
    if metric == "tracked_keywords":
        from app.models.rank_tracker import TrackedKeyword
        return db.query(TrackedKeyword).filter(TrackedKeyword.workspace_id.in_(ws_ids),
                                               TrackedKeyword.is_active == True).count()  # noqa: E712
    if metric == "audit_schedules":
        from app.models.seo_audit import AuditSchedule
        return db.query(AuditSchedule).filter(AuditSchedule.workspace_id.in_(ws_ids)).count()
    raise ValueError(f"usage() chưa hỗ trợ metric {metric}")


def account_room(db, workspace_id: int, metric: str) -> Optional[int]:
    """Còn được thêm bao nhiêu (theo gói của khách sở hữu website); None = không giới hạn."""
    from app.models.workspace import Workspace
    acc_id = db.query(Workspace.account_id).filter(Workspace.id == workspace_id).scalar() or 1
    limit = get_limit(db, acc_id, metric)
    if limit is None:
        return None
    return max(0, limit - usage(db, acc_id, metric))


def crawl_page_cap(db, workspace_id: int) -> Optional[int]:
    """Số trang tối đa một lần quét theo gói của khách sở hữu website; None = không giới hạn."""
    from app.models.workspace import Workspace
    acc_id = db.query(Workspace.account_id).filter(Workspace.id == workspace_id).scalar() or 1
    return get_limit(db, acc_id, "crawl_pages_per_audit")


def check_crawl_pages(db, workspace_id: int, requested: int) -> None:
    """402 PLAN_LIMIT_REACHED khi số trang yêu cầu vượt hạn mức gói."""
    cap = crawl_page_cap(db, workspace_id)
    if cap is not None and int(requested or 0) > cap:
        raise HTTPException(status_code=402, detail={
            "code": "PLAN_LIMIT_REACHED", "metric": "crawl_pages_per_audit", "used": int(requested), "limit": cap,
            "message": f"Gói hiện tại cho quét tối đa {cap} trang mỗi lần.",
        })


def check_or_raise(db, account_id: int, metric: str, delta: int = 1) -> None:
    limit = get_limit(db, account_id, metric)
    if limit is None:
        return
    used = usage(db, account_id, metric)
    if used + delta > limit:
        raise HTTPException(status_code=402, detail={
            "code": "PLAN_LIMIT_REACHED", "metric": metric, "used": used, "limit": limit,
            "message": f"Gói hiện tại cho tối đa {limit} ({metric}). Đang dùng {used}.",
        })
