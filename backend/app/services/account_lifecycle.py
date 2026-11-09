"""
GenSeo AI — Vòng đời tài khoản khách  ★ SaaS Phase 4
====================================================
- Token một lần (JWT có hạn + jti dùng một lần trong Redis) cho link xác minh email và
  lời mời thành viên.
- Tạo tài khoản dùng thử (account pending + user admin) từ trang đăng ký công khai.
- effective_status(): dùng thử / gói đã mua hết hạn → tự chuyển "suspended" ngay lần
  kiểm kế tiếp (không phụ thuộc job hằng ngày còn chạy hay không).
- activate(): kích hoạt / gia hạn gói (webhook thanh toán hoặc superadmin).
"""
from __future__ import annotations

import re
import secrets
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import HTTPException

TOKEN_TTL_HOURS = 72
_USED_KEY = "otok:used:{jti}"


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ── Token một lần ───────────────────────────────────────────────────────

def make_token(kind: str, user_id: int) -> str:
    from app.services.auth_service import ALGORITHM, SECRET_KEY
    now = datetime.now(timezone.utc)
    return jwt.encode({"typ": kind, "sub": str(user_id), "jti": secrets.token_urlsafe(16),
                       "iat": now, "exp": now + timedelta(hours=TOKEN_TTL_HOURS)},
                      SECRET_KEY, algorithm=ALGORITHM)


def consume_token(kind: str, token: str) -> int:
    """→ user_id. Sai loại / hết hạn / đã dùng → 400 (thông báo chung, không lộ lý do cụ thể)."""
    from app.services.auth_service import ALGORITHM, SECRET_KEY
    bad = HTTPException(status_code=400, detail={"code": "LINK_INVALID",
                                                 "message": "Đường dẫn không hợp lệ hoặc đã hết hạn"})
    try:
        claims = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise bad
    if claims.get("typ") != kind or not claims.get("jti") or not str(claims.get("sub", "")).isdigit():
        raise bad
    try:
        from app.infrastructure import get_redis
        if not get_redis().set(_USED_KEY.format(jti=claims["jti"]), "1", nx=True,
                               ex=TOKEN_TTL_HOURS * 3600 + 60):
            raise bad  # đã dùng
    except HTTPException:
        raise
    except Exception:
        # Redis lỗi → không kiểm được "dùng một lần" → từ chối (fail-closed)
        raise HTTPException(status_code=503, detail="Tạm thời không xử lý được, vui lòng thử lại")
    return int(claims["sub"])


# ── Trạng thái tài khoản ───────────────────────────────────────────────

def effective_status(db, account) -> str:
    """Trạng thái thật tại thời điểm này; hết hạn dùng thử / gói → suspended (và lưu lại)."""
    from app.models.account import Account
    now = _now()
    expired = ((account.status == "trial" and account.trial_ends_at and account.trial_ends_at < now) or
               (account.status == "active" and account.paid_until and account.paid_until < now))
    if expired:
        # UPDATE CÓ ĐIỀU KIỆN trên chính DB: webhook vừa gia hạn (đổi status/paid_until) thì
        # điều kiện không còn khớp → không ghi đè khách vừa trả tiền thành "suspended".
        cond = (Account.trial_ends_at < now) if account.status == "trial" else (Account.paid_until < now)
        try:
            n = db.query(Account).filter(Account.id == account.id, Account.status == account.status, cond) \
                .update({"status": "suspended", "suspended_at": now}, synchronize_session=False)
            db.commit()
        except Exception:
            db.rollback()
            n = 0
        db.refresh(account)
        if not n:
            return account.status
    return account.status


def activate(db, account, *, plan_code: Optional[str], paid_until: Optional[datetime],
             billing_ref: Optional[str] = None):
    from app.models.account import Plan
    if plan_code:
        if db.query(Plan.code).filter(Plan.code == plan_code).first() is None:
            raise HTTPException(status_code=400, detail=f"Gói không tồn tại: {plan_code}")
        account.plan_code = plan_code
    account.status = "active"
    account.activated_at = account.activated_at or _now()
    account.paid_until = paid_until
    account.suspended_at = None
    if billing_ref:
        account.billing_ref = billing_ref
    db.commit()
    return account


# ── Đăng ký dùng thử ───────────────────────────────────────────────────

def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", (text or "").replace("đ", "d").replace("Đ", "D"))
    t = t.encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "khach"


def unique_slug(db, base: str) -> str:
    from app.models.account import Account
    slug = base
    while db.query(Account.id).filter(Account.slug == slug).first() is not None:
        slug = f"{base}-{secrets.token_hex(2)}"
    return slug


def create_trial_account(db, *, email: str, company: str, plan_code: str):
    """Account 'pending' (chưa xác minh email) + user admin CHƯA CÓ mật khẩu dùng được
    (mật khẩu ngẫu nhiên không ai biết; chủ email đặt mật khẩu ở bước xác minh)."""
    from app.models.account import Account
    from app.models.auth import User
    from app.services.auth_service import AuthService
    acc = Account(name=company.strip()[:255], slug=unique_slug(db, slugify(company)),
                  status="pending", plan_code=plan_code, allow_env_fallback=False)
    db.add(acc)
    db.flush()
    user = User(email=email, display_name=company.strip()[:255] or email.split("@")[0],
                password_hash=AuthService.get_password_hash(secrets.token_urlsafe(24)), role="admin",
                account_id=acc.id, workspace_ids=[], is_active=True)
    db.add(user)
    db.flush()
    acc.owner_user_id = user.id
    db.commit()
    db.refresh(acc)
    db.refresh(user)
    return acc, user


def start_trial(db, account, user, trial_days: int):
    """Email đã xác minh → bắt đầu dùng thử."""
    if account.status == "pending":
        account.status = "trial"
        account.trial_ends_at = _now() + timedelta(days=trial_days)
    user.email_verified_at = user.email_verified_at or _now()
    db.commit()
