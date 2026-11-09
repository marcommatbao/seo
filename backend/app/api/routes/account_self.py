"""
GenSeo AI — Tài khoản của khách (gói, hạn mức, thành viên)  ★ SaaS Phase 4
=========================================================================
GET  /api/v1/account                 gói + trạng thái + hạn mức + mức đã dùng
POST /api/v1/account/members/invite  quản trị viên khách mời thành viên (email lời mời)
"""
from __future__ import annotations

from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.rate_limiter import limiter
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.tenant import user_account_id
from app.middleware.auth_middleware import get_current_active_user, get_db, require_admin
from app.models.account import Account, Plan
from app.models.auth import User
from app.services.plan_limits import _METRIC_COLUMN, get_limit, usage

router = APIRouter()

_SHOWN_METRICS = ("websites", "tracked_keywords", "members", "google_connections", "audit_schedules")


class InviteIn(BaseModel):
    email: EmailStr = Field(..., max_length=254)
    role: Literal["admin", "editor", "viewer"] = "editor"
    workspace_ids: List[int] = []


@router.get("")
def my_account(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    from app.services.account_lifecycle import effective_status
    acc = db.query(Account).filter(Account.id == user_account_id(current_user)).first()
    if acc is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    plan = db.query(Plan).filter(Plan.code == acc.plan_code).first()
    metrics = {}
    for m in _SHOWN_METRICS:
        try:
            used = usage(db, acc.id, m)
        except ValueError:
            used = None
        metrics[m] = {"used": used, "limit": get_limit(db, acc.id, m)}
    return {
        "id": acc.id, "name": acc.name, "status": effective_status(db, acc),
        "plan_code": acc.plan_code, "plan_name": plan.name if plan else acc.plan_code,
        "trial_ends_at": acc.trial_ends_at.isoformat() if acc.trial_ends_at else None,
        "paid_until": acc.paid_until.isoformat() if acc.paid_until else None,
        "metrics": metrics,
    }


@router.post("/members/invite")
@limiter.limit("20/hour")  # mỗi lời mời = một thư tới địa chỉ do người gọi chọn
async def invite_member(request: Request, body: InviteIn, db: Session = Depends(get_db),
                        current_user: User = Depends(require_admin)):
    import secrets
    from app.api.routes.auth import _ensure_workspaces_in_account
    from app.config import get_settings
    from app.services import account_lifecycle as lc
    from app.services.auth_service import AuthService
    from app.services.email_service import send_invite_email
    from app.services.plan_limits import check_or_raise
    if current_user.role == "superadmin":
        raise HTTPException(status_code=400, detail="Superadmin mời thành viên cho khách tại Console tài khoản khách")
    acc_id = user_account_id(current_user)
    email = body.email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == email).first()
    from app.api.routes.signup import drop_unverified_signup, unverified_signup
    if existing is not None and unverified_signup(db, existing):
        drop_unverified_signup(db, existing)  # bản đăng ký chưa xác minh không được "giữ chỗ" email
        existing = None
    if existing is not None:
        raise HTTPException(status_code=400, detail="Email này đã có tài khoản GenSeo AI")
    _ensure_workspaces_in_account(db, body.workspace_ids, acc_id)
    check_or_raise(db, acc_id, "members")
    user = User(email=email, display_name=email.split("@")[0],
                password_hash=AuthService.get_password_hash(secrets.token_urlsafe(24)),  # chưa ai biết
                role=body.role, account_id=acc_id, workspace_ids=body.workspace_ids,
                is_active=True, invited_by=current_user.id)
    db.add(user)
    db.commit()
    db.refresh(user)
    acc = db.query(Account).filter(Account.id == acc_id).first()
    link = f"{get_settings().FRONTEND_URL.rstrip('/')}/accept-invite#token={lc.make_token('invite', user.id)}"
    sent = await send_invite_email(email, current_user.display_name or current_user.email, acc.name, link)
    # KHÔNG trả đường dẫn cho admin của khách khi gửi thư hỏng: ai nắm đường dẫn là đặt
    # được mật khẩu cho một email chưa ai chứng minh sở hữu. Superadmin lấy link ở Console.
    return {"id": user.id, "email": email, "role": user.role, "email_sent": sent}
