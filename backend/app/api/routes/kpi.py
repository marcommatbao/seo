"""
GenSeo AI — KPI Routes
========================
API endpoints for SEO Employee KPI dashboard.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, require_admin, get_current_active_user
from app.services import kpi_service

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/workspace/{workspace_id}")
def workspace_kpi(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """KPI cho một workspace/domain."""
    result = kpi_service.get_workspace_kpi(db, workspace_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.get("/user/{user_id}")
def user_kpi(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """KPI tổng hợp cho một nhân viên SEO — chỉ chính chủ hoặc admin mới xem được."""
    if current_user.id != user_id and current_user.role not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Bạn không có quyền xem KPI của nhân viên khác")
    if current_user.id != user_id and current_user.role != "superadmin":
        # admin của khách chỉ xem nhân viên cùng khách; khác khách → 404 (không lộ tồn tại)
        from app.core.tenant import user_account_id
        target = db.query(User).filter(User.id == user_id).first()
        if target is None or target.role == "superadmin" or user_account_id(target) != user_account_id(current_user):
            raise HTTPException(status_code=404, detail="User not found")
    result = kpi_service.get_user_kpi(db, user_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.get("/all-users")
def all_users_kpi(db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    """KPI toàn bộ nhân viên SEO — xếp hạng theo Visibility Score. (admin only)"""
    return kpi_service.get_all_users_kpi(db, viewer=current_user)
