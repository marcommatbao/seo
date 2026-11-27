"""
GenSeo AI — Đăng ký dùng thử (công khai)  ★ SaaS Phase 4
========================================================
POST /api/v1/signup                 đăng ký (email, công ty, gói — KHÔNG mật khẩu) → email xác minh
POST /api/v1/signup/verify          người mở link (chủ thật của email) ĐẶT MẬT KHẨU → dùng thử
POST /api/v1/signup/resend          gửi lại email xác minh
POST /api/v1/signup/accept-invite   thành viên được mời đặt mật khẩu

Phản hồi đăng ký / gửi lại LUÔN giống nhau và trả NGAY (gửi mail chạy nền) dù email đã
có hay chưa → không dò được email qua nội dung lẫn thời gian. Giới hạn theo IP + theo email.

Chống chiếm trước tài khoản: không nhận mật khẩu lúc đăng ký (kẻ xấu đăng ký bằng email
nạn nhân sẽ không biết mật khẩu); đăng ký lại một email còn đang chờ xác minh thì thay
bản chờ cũ (không ai giữ chỗ được email của người khác).
"""
from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.rate_limiter import limiter
from app.models.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter()

_GENERIC = {"status": "check_email",
            "message": "Nếu email hợp lệ, chúng tôi đã gửi hướng dẫn tiếp theo vào hộp thư của bạn."}


def _pw_rule(v: str) -> str:
    from app.schemas.auth import _bcrypt_max_bytes
    return _bcrypt_max_bytes(v)


class SignupIn(BaseModel):
    email: EmailStr = Field(..., max_length=254)
    company: str = Field(..., min_length=2, max_length=255)
    plan_code: Literal["starter", "agency"] = "starter"
    accept_terms: bool


class VerifyIn(BaseModel):
    token: str = Field(..., min_length=20, max_length=2000)
    password: str = Field(..., min_length=8, max_length=128)

    _pw = field_validator("password")(_pw_rule)


class ResendIn(BaseModel):
    email: EmailStr = Field(..., max_length=254)


class AcceptInviteIn(BaseModel):
    token: str = Field(..., min_length=20, max_length=2000)
    password: str = Field(..., min_length=8, max_length=128)
    display_name: str = Field(..., min_length=1, max_length=100)

    _pw = field_validator("password")(_pw_rule)


def _frontend(path: str) -> str:
    from app.config import get_settings
    return f"{get_settings().FRONTEND_URL.rstrip('/')}{path}"


def _find_user(db: Session, email: str):
    from app.models.auth import User
    return db.query(User).filter(func.lower(User.email) == email.strip().lower()).first()


_EMAIL_LIMIT = (3, 3600)  # tối đa 3 thư/giờ cho MỘT địa chỉ (chặn dội thư vào email người khác)


def _email_quota_ok(email: str) -> bool:
    import hashlib
    try:
        from app.infrastructure import get_redis
        r = get_redis()
        key = "signup:mail:" + hashlib.sha256(email.encode()).hexdigest()[:32]
        n = r.incr(key)
        if n == 1:
            r.expire(key, _EMAIL_LIMIT[1])
        return n <= _EMAIL_LIMIT[0]
    except Exception:
        return True  # Redis lỗi: vẫn còn giới hạn theo IP


def unverified_signup(db: Session, user) -> bool:
    """User là chủ một tài khoản TỰ ĐĂNG KÝ còn chờ xác minh (chưa ai chứng minh sở hữu email)."""
    from app.models.account import Account
    if user is None or user.email_verified_at is not None or user.invited_by is not None:
        return False
    acc = db.query(Account).filter(Account.id == user.account_id).first()
    return acc is not None and acc.status == "pending" and acc.owner_user_id == user.id


def drop_unverified_signup(db: Session, user) -> None:
    """Xoá tài khoản chờ xác minh (chưa có website/dữ liệu) để chủ thật của email đăng ký."""
    from app.models.account import Account
    acc = db.query(Account).filter(Account.id == user.account_id).first()
    db.delete(user)
    db.flush()
    if acc is not None:
        db.delete(acc)
    db.commit()


@router.post("")
@limiter.limit("5/hour")
async def signup(request: Request, body: SignupIn, background: BackgroundTasks, db: Session = Depends(get_db)):
    from sqlalchemy.exc import IntegrityError
    from app.config import get_settings
    from app.models.client_portal import ClientAccount
    from app.services import account_lifecycle as lc
    from app.services.email_service import send_already_registered_email, send_verification_email
    if not get_settings().SIGNUP_ENABLED:
        raise HTTPException(status_code=403, detail="Đăng ký dùng thử đang tạm đóng")
    if not body.accept_terms:
        raise HTTPException(status_code=400, detail="Vui lòng đồng ý Điều khoản dịch vụ và Chính sách bảo mật")
    email = body.email.strip().lower()
    if not _email_quota_ok(email):
        return _GENERIC  # cùng phản hồi — không gửi thêm thư

    existing = _find_user(db, email)
    if existing is not None and unverified_signup(db, existing):
        drop_unverified_signup(db, existing)  # bản chờ cũ (có thể do người khác tạo) → thay
        existing = None
    taken = existing is not None or db.query(ClientAccount.id).filter(
        func.lower(ClientAccount.email) == email).first() is not None
    if taken:
        background.add_task(send_already_registered_email, email, _frontend("/login"))
        return _GENERIC  # cùng phản hồi, cùng thời gian (thư gửi nền)

    try:
        acc, user = lc.create_trial_account(db, email=email, company=body.company, plan_code=body.plan_code)
    except IntegrityError:
        db.rollback()  # hai yêu cầu cùng email chạy song song
        return _GENERIC
    # token đặt trong #fragment: không đi vào log máy chủ / Referer
    link = _frontend(f"/verify-email#token={lc.make_token('verify_email', user.id)}")
    background.add_task(send_verification_email, email, acc.name, link)
    try:
        from app.services.audit_log_service import log_action
        log_action(db, "SIGNUP", user_id=user.id, user_email=email, entity_type="account",
                   entity_id=str(acc.id), entity_name=acc.name, status="success")
    except Exception:
        pass
    return _GENERIC


@router.post("/verify")
@limiter.limit("20/hour")
async def verify_email(request: Request, body: VerifyIn, db: Session = Depends(get_db)):
    """Người mở link trong hộp thư (chủ thật của email) đặt mật khẩu → bắt đầu dùng thử."""
    from app.config import get_settings
    from app.models.account import Account
    from app.models.auth import User
    from app.services import account_lifecycle as lc
    from app.services.auth_service import AuthService
    user_id = lc.consume_token("verify_email", body.token)
    user = db.query(User).filter(User.id == user_id).first()
    acc = db.query(Account).filter(Account.id == user.account_id).first() if user else None
    if user is None or acc is None or user.email_verified_at is not None:
        raise HTTPException(status_code=400, detail={"code": "LINK_INVALID",
                                                     "message": "Đường dẫn không hợp lệ hoặc đã hết hạn"})
    user.password_hash = AuthService.get_password_hash(body.password)
    lc.start_trial(db, acc, user, get_settings().TRIAL_DAYS)
    return {"status": "verified", "trial_ends_at": acc.trial_ends_at.isoformat() if acc.trial_ends_at else None}


@router.post("/resend")
@limiter.limit("3/hour")
async def resend(request: Request, body: ResendIn, background: BackgroundTasks, db: Session = Depends(get_db)):
    from app.services import account_lifecycle as lc
    from app.services.email_service import send_verification_email
    email = body.email.strip().lower()
    user = _find_user(db, email)
    if user is not None and unverified_signup(db, user) and _email_quota_ok(email):
        from app.models.account import Account
        acc = db.query(Account).filter(Account.id == user.account_id).first()
        link = _frontend(f"/verify-email#token={lc.make_token('verify_email', user.id)}")
        background.add_task(send_verification_email, user.email, acc.name, link)
    return _GENERIC  # trả ngay — không lộ qua thời gian


@router.post("/accept-invite")
@limiter.limit("20/hour")
async def accept_invite(request: Request, body: AcceptInviteIn, db: Session = Depends(get_db)):
    from datetime import datetime, timezone
    from app.models.auth import User
    from app.services import account_lifecycle as lc
    from app.services.auth_service import AuthService
    user_id = lc.consume_token("invite", body.token)
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()  # noqa: E712
    if user is None or user.email_verified_at is not None:
        raise HTTPException(status_code=400, detail={"code": "LINK_INVALID",
                                                     "message": "Đường dẫn không hợp lệ hoặc đã hết hạn"})
    user.password_hash = AuthService.get_password_hash(body.password)
    user.display_name = body.display_name.strip()
    user.email_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return {"status": "accepted"}
