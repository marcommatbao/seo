"""
GenSeo AI — MFA / 2FA Routes (TOTP)
====================================
Mounted at /api/v1/auth/mfa

  POST /setup         — bắt đầu setup, trả QR code + secret (chưa enable)
  POST /verify-setup  — xác nhận code → enable MFA, trả backup codes
  POST /disable       — disable MFA (password + TOTP confirm)
  POST /verify        — login flow: mfa_token + TOTP/backup → access token
  GET  /status        — mfa_enabled của current user
"""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import get_current_active_user
from app.services.auth_service import (
    AuthService, ACCESS_TOKEN_EXPIRE_MINUTES,
    check_login_rate_limit, record_failed_login,
)
from app.services.mfa_service import mfa_service

router = APIRouter()


def _mfa_rate_limit_key(user_id: int) -> str:
    """Rate-limit bucket for the MFA login step.

    The mfa_token payload carries only {user_id, type, exp, jti} (see
    AuthService.create_mfa_token) — no email/sub — so the account is keyed by
    user_id. Keying on the token's own jti would be useless: a fresh jti is
    minted on every /login, so an attacker would simply reset the counter.
    The "mfa:" prefix keeps this bucket separate from /login's IP buckets
    while reusing the same Redis-backed counters and thresholds
    (5 attempts / 5 min, 10 / 15-min lockout).
    """
    return f"mfa:{user_id}"


# ── Schemas ───────────────────────────────────────────────────────────

class SetupRequest(BaseModel):
    password: str


class VerifySetupRequest(BaseModel):
    code: str

class DisableRequest(BaseModel):
    password: str
    code: str

class MfaVerifyRequest(BaseModel):
    mfa_token: str
    code: str
    is_backup_code: bool = False


# ── POST /setup ───────────────────────────────────────────────────────

@router.post("/setup")
def mfa_setup(
    body: SetupRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Bắt đầu setup MFA — sinh secret mới, lưu (encrypted) nhưng CHƯA enable.
    Trả về QR code base64 + secret để user nhập tay.

    Requires the current password: otherwise anyone holding a stolen
    password-only session could enrol their own authenticator and then
    pass every MFA gate as this user.
    """
    if current_user.mfa_enabled:
        raise HTTPException(400, "MFA đã được bật. Disable trước nếu muốn setup lại.")
    rl_key = f"mfa-setup:{current_user.id}"
    if check_login_rate_limit(rl_key):
        raise HTTPException(429, "Thử sai mật khẩu quá nhiều lần. Vui lòng đợi rồi thử lại.")
    if not AuthService.verify_password_or_dummy(body.password, current_user.password_hash):
        record_failed_login(rl_key)
        detail = "Mật khẩu hiện tại không đúng."
        if getattr(current_user, "oauth_provider", None):
            detail += (" Tài khoản đăng nhập bằng Microsoft chưa có mật khẩu riêng —"
                       " nhờ admin đặt mật khẩu trong User Management trước khi bật 2FA.")
        raise HTTPException(400, detail)

    secret = mfa_service.generate_secret()
    # Lưu encrypted secret tạm (mfa_enabled vẫn False cho tới verify-setup)
    current_user.mfa_secret = mfa_service.encrypt_secret(secret)
    db.commit()

    qr = mfa_service.generate_qr_code(current_user.email, secret)
    return {
        "qr_code": qr,        # data:image/png;base64,...
        "secret": secret,     # để nhập tay nếu không quét được
        "issuer": "GenSeo AI",
        "account": current_user.email,
    }


# ── POST /verify-setup ────────────────────────────────────────────────

@router.post("/verify-setup")
def mfa_verify_setup(
    body: VerifySetupRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Xác nhận code đúng → enable MFA + sinh 8 backup codes."""
    if current_user.mfa_enabled:
        raise HTTPException(400, "MFA đã được bật.")
    secret = mfa_service.get_user_secret(current_user)
    if not secret:
        raise HTTPException(400, "Chưa có secret. Gọi /setup trước.")

    if not mfa_service.verify_totp(secret, body.code):
        raise HTTPException(400, "Mã xác thực không đúng. Thử lại.")

    backup_codes = mfa_service.generate_backup_codes(8)
    current_user.mfa_backup_codes = backup_codes
    current_user.mfa_enabled = True
    db.commit()

    # Audit
    from app.services.audit_log_service import log_action
    log_action(db, "MFA_ENABLED", entity_type="user",
               user_id=current_user.id, user_email=current_user.email,
               user_role=current_user.role, entity_id=str(current_user.id))

    return {
        "success": True,
        "message": "MFA đã được bật thành công.",
        "backup_codes": backup_codes,
    }


# ── POST /disable ─────────────────────────────────────────────────────

@router.post("/disable")
def mfa_disable(
    body: DisableRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Disable MFA — yêu cầu password + TOTP code hợp lệ."""
    if not current_user.mfa_enabled:
        raise HTTPException(400, "MFA chưa được bật.")
    if not AuthService.verify_password(body.password, current_user.password_hash):
        raise HTTPException(400, "Mật khẩu không đúng.")

    secret = mfa_service.get_user_secret(current_user)
    valid = (secret and mfa_service.verify_totp(secret, body.code)) or \
            mfa_service.verify_backup_code(current_user, body.code, db)
    if not valid:
        raise HTTPException(400, "Mã xác thực không đúng.")

    current_user.mfa_enabled = False
    current_user.mfa_secret = None
    current_user.mfa_backup_codes = None
    db.commit()

    from app.services.audit_log_service import log_action
    log_action(db, "MFA_DISABLED", entity_type="user",
               user_id=current_user.id, user_email=current_user.email,
               user_role=current_user.role, entity_id=str(current_user.id))

    return {"success": True, "message": "MFA đã được tắt."}


# ── POST /verify (login flow) ─────────────────────────────────────────

@router.post("/verify")
def mfa_verify(body: MfaVerifyRequest, db: Session = Depends(get_db)):
    """
    Bước 2 của login: mfa_token (từ /login) + TOTP/backup code → access token.
    """
    try:
        user_id = AuthService.verify_mfa_token(body.mfa_token)
        if not user_id:
            raise HTTPException(401, "Phiên xác thực MFA hết hạn hoặc không hợp lệ. Đăng nhập lại.")

        # Brute-force guard — same Redis-backed counters and thresholds as
        # /login (5 attempts / 5 min, 10 / 15-min lockout). Without this a
        # caller holding one valid mfa_token could hammer a 6-digit TOTP or an
        # 8-char backup code indefinitely; this endpoint guards the SAME
        # account as the password step, so it must be at least as strict.
        rl_key = _mfa_rate_limit_key(user_id)
        if check_login_rate_limit(rl_key):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Quá nhiều lần thử mã xác thực. Vui lòng đợi rồi đăng nhập lại.",
            )

        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active:
            raise HTTPException(401, "Tài khoản không hợp lệ.")
        if not user.mfa_enabled:
            raise HTTPException(400, "MFA chưa được bật cho tài khoản này.")

        if body.is_backup_code:
            ok = mfa_service.verify_backup_code(user, body.code, db)
        else:
            secret = mfa_service.get_user_secret(user)
            ok = bool(secret) and mfa_service.verify_totp(secret, body.code)

        if not ok:
            record_failed_login(rl_key)
            raise HTTPException(401, "Mã xác thực không đúng.")

        access_token = AuthService.create_staff_token(
            user, amr=["pwd", "otp"],
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        from app.services.audit_log_service import log_action
        from app.schemas.auth import UserOut
        log_action(db, "LOGIN_SUCCESS_MFA", entity_type="user",
                   user_id=user.id, user_email=user.email, user_role=user.role,
                   entity_id=str(user.id))
        return {"access_token": access_token, "token_type": "bearer",
                "user": UserOut.model_validate(user).model_dump(mode="json")}
    except HTTPException:
        raise
    except Exception as exc:
        import logging as _log
        _log.getLogger(__name__).error("mfa_verify unexpected error: %s", exc, exc_info=True)
        raise HTTPException(500, "Lỗi hệ thống khi xác thực MFA. Vui lòng thử lại.")


# ── GET /status ───────────────────────────────────────────────────────

@router.get("/status")
def mfa_status(current_user: User = Depends(get_current_active_user)):
    """Trả về trạng thái MFA của current user."""
    backup_remaining = len(current_user.mfa_backup_codes or []) if current_user.mfa_enabled else 0
    return {
        "mfa_enabled": bool(current_user.mfa_enabled),
        "backup_codes_remaining": backup_remaining,
        "role": current_user.role,
        "mfa_required_for_role": current_user.role in ("admin", "superadmin"),
    }
