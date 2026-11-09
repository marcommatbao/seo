"""
GenSeo AI — Auth API Routes
"""
from datetime import timedelta, datetime, timezone
import secrets as _secrets
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.models.database import SessionLocal
from app.models.auth import User
from app.schemas.auth import Token, UserCreate, UserOut, UserUpdate, LoginRequest, ChangePasswordRequest
from app.services.auth_service import (
    AuthService, ACCESS_TOKEN_EXPIRE_MINUTES, check_login_rate_limit,
    record_failed_login, revoke_token, is_token_revoked,
)
from app.middleware.auth_middleware import get_current_active_user, require_admin, require_mfa_if_admin, get_db
from app.core.audit import audit_action
from typing import List, Optional

router = APIRouter()


def _ensure_non_admin_has_workspace_scope(role: str, workspace_ids: List[int]) -> None:
    """
    viewer/editor accounts must be scoped to at least one workspace.

    assert_workspace_access() treats an empty workspace_ids list as
    "access to every workspace" (see auth_middleware.py) — that's the opposite
    of a safe default for a non-admin account, so forgetting to scope one at
    creation/update time must be rejected here rather than silently granting
    cross-tenant access.
    """
    if role in ("viewer", "editor") and not workspace_ids:
        raise HTTPException(
            status_code=400,
            detail="viewer/editor phải được gán ít nhất 1 workspace (workspace_ids rỗng = truy cập mọi workspace)",
        )

def _ensure_workspaces_in_account(db: Session, workspace_ids: List[int], account_id: Optional[int]) -> None:
    """workspace_ids gán cho user phải thuộc đúng khách của user đó (SaaS Phase 1)."""
    if not workspace_ids or account_id is None:
        return
    from app.models.workspace import Workspace
    from app.models.account import INTERNAL_ACCOUNT_ID
    q = db.query(Workspace.id).filter(Workspace.id.in_(workspace_ids))
    if account_id == INTERNAL_ACCOUNT_ID:
        q = q.filter((Workspace.account_id == account_id) | (Workspace.account_id.is_(None)))
    else:
        q = q.filter(Workspace.account_id == account_id)
    found = {r[0] for r in q.all()}
    missing = [w for w in workspace_ids if w not in found]
    if missing:
        raise HTTPException(status_code=400, detail=f"Website không thuộc tài khoản này: {missing}")


def _get_user_in_scope(db: Session, user_id: int, current_user: User) -> User:
    """User cùng khách với người gọi; khác khách → 404 (không lộ tồn tại). superadmin: mọi user."""
    from app.core.tenant import is_superadmin, user_account_id
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if not is_superadmin(current_user) and (
        user.role == "superadmin" or user_account_id(user) != user_account_id(current_user)
    ):
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("/login")
async def login_for_access_token(request: Request, form_data: LoginRequest, db: Session = Depends(get_db)):
    from app.services.audit_log_service import log_action
    # The FIRST entry in X-Forwarded-For is whatever the client itself sent —
    # trivially spoofable, and taking it made the brute-force lockout below
    # (keyed on client_ip) a no-op (attacker sends a new fake IP each
    # attempt). The LAST entry is the one appended by our own reverse proxy
    # (Coolify/Traefik, a single hop in front of this app), which the client
    # cannot forge.
    xff = request.headers.get("x-forwarded-for", "")
    client_ip = (xff.split(",")[-1].strip() if xff else None) or (request.client.host if request.client else "unknown")
    ua = request.headers.get("user-agent", "")[:500]
    if check_login_rate_limit(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Quá nhiều lần thử đăng nhập. Vui lòng đợi 60 giây.",
        )

    user = AuthService.get_user_by_email(db, email=form_data.email)
    # bcrypt runs off the event loop and always once, known email or not.
    from starlette.concurrency import run_in_threadpool
    pw_ok = await run_in_threadpool(
        AuthService.verify_password_or_dummy, form_data.password,
        user.password_hash if user else None,
    )
    if not user or not pw_ok:
        record_failed_login(client_ip)
        log_action(db, "LOGIN_FAILED", entity_type="user",
                   entity_name=form_data.email, ip_address=client_ip,
                   user_agent=ua, status="failed",
                   error_message="Invalid credentials")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")

    # ── MFA gate: if enabled, do NOT issue JWT yet ──────────────────────
    if getattr(user, "mfa_enabled", False):
        mfa_token = AuthService.create_mfa_token(user.id)
        log_action(db, "LOGIN_MFA_CHALLENGE", entity_type="user",
                   user_id=user.id, user_email=user.email, user_role=user.role,
                   entity_id=str(user.id), ip_address=client_ip, user_agent=ua)
        return {
            "mfa_required": True,
            "mfa_token": mfa_token,
            "message": "Nhập mã xác thực 2 bước để hoàn tất đăng nhập.",
        }

    # Update last login info
    user.last_login = datetime.now(timezone.utc)
    user.login_count += 1
    db.commit()

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = AuthService.create_staff_token(
        user, amr=["pwd"], expires_delta=access_token_expires,
    )
    log_action(db, "LOGIN_SUCCESS", entity_type="user",
               user_id=user.id, user_email=user.email, user_role=user.role,
               entity_id=str(user.id), entity_name=user.email,
               ip_address=client_ip, user_agent=ua)
    # Serialize user via UserOut — without response_model=Token, FastAPI would
    # encode the raw SQLAlchemy object to an empty dict, breaking the frontend.
    return {"access_token": access_token, "token_type": "bearer",
            "user": UserOut.model_validate(user).model_dump(mode="json")}


@router.post("/register", response_model=UserOut, dependencies=[Depends(require_mfa_if_admin)])
@audit_action("CREATE_USER", "user",
              get_entity_id=lambda r, **kw: str(getattr(r, "id", "")),
              get_entity_name=lambda r, **kw: getattr(r, "email", None))
def register_user(user_in: UserCreate, account_id: Optional[int] = None,
                  db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    """Admin tạo user trong khách của mình; superadmin chọn khách bằng ?account_id=."""
    from app.core.tenant import user_account_id
    from app.models.account import INTERNAL_ACCOUNT_ID
    from app.services.plan_limits import check_or_raise
    if user_in.role == "superadmin" and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Only superadmin can assign superadmin role")
    _ensure_non_admin_has_workspace_scope(user_in.role, user_in.workspace_ids)
    if user_in.role == "superadmin":
        target_account = None
    elif current_user.role == "superadmin":
        target_account = account_id or INTERNAL_ACCOUNT_ID
    else:
        target_account = user_account_id(current_user)
    _ensure_workspaces_in_account(db, user_in.workspace_ids, target_account)
    if target_account is not None:
        check_or_raise(db, target_account, "members")
    user = AuthService.get_user_by_email(db, email=user_in.email)
    if user:
        raise HTTPException(status_code=400, detail="Email already registered")
    from sqlalchemy import func
    from app.models.client_portal import ClientAccount
    if db.query(ClientAccount).filter(func.lower(ClientAccount.email) == user_in.email.strip().lower()).first():
        raise HTTPException(status_code=400, detail="Email này đã thuộc về một tài khoản khách hàng (client portal)")
    return AuthService.create_user(db, user_in, account_id=target_account)


@router.get("/me", response_model=UserOut)
async def read_users_me(current_user: User = Depends(get_current_active_user)):
    return current_user


@router.post("/change-password")
@audit_action("PASSWORD_CHANGE", "user",
              get_entity_id=lambda r, **kw: str(getattr(kw.get("current_user"), "id", "")))
async def change_password(data: ChangePasswordRequest, current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    if not AuthService.verify_password(data.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Incorrect old password")
    
    current_user.password_hash = AuthService.get_password_hash(data.new_password)
    db.commit()
    return {"status": "success", "message": "Password updated successfully"}


@router.get("/users", response_model=List[UserOut])
def list_users(db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    """superadmin: mọi user. admin của khách: chỉ user cùng khách (không thấy superadmin)."""
    from app.core.tenant import is_superadmin, user_account_id
    from app.models.account import INTERNAL_ACCOUNT_ID
    q = db.query(User)
    if not is_superadmin(current_user):
        acc = user_account_id(current_user)
        q = q.filter(User.role != "superadmin")
        if acc == INTERNAL_ACCOUNT_ID:
            q = q.filter((User.account_id == acc) | (User.account_id.is_(None)))
        else:
            q = q.filter(User.account_id == acc)
    return q.all()


@router.patch("/users/{user_id}", response_model=UserOut, dependencies=[Depends(require_mfa_if_admin)])
@audit_action("UPDATE_USER", "user",
              get_entity_id=lambda r, **kw: str(kw.get("user_id", "")))
def update_user(user_id: int, user_in: UserUpdate, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    user = _get_user_in_scope(db, user_id, current_user)

    # Prevent non-superadmin from modifying or promoting to superadmin
    if user.role == "superadmin" and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Cannot modify a superadmin account")
    update_data = user_in.model_dump(exclude_unset=True)
    if "role" in update_data and update_data["role"] == "superadmin" and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Only superadmin can assign superadmin role")

    effective_role = update_data.get("role", user.role)
    effective_workspace_ids = update_data.get("workspace_ids", user.workspace_ids)
    _ensure_non_admin_has_workspace_scope(effective_role, effective_workspace_ids or [])
    if "workspace_ids" in update_data:
        _ensure_workspaces_in_account(db, update_data["workspace_ids"] or [], user.account_id)

    if update_data.get("is_active") and not user.is_active and user.account_id is not None:
        from app.services.plan_limits import check_or_raise
        check_or_raise(db, user.account_id, "members")  # bật lại user = thêm một thành viên

    if "password" in update_data:
        update_data["password_hash"] = AuthService.get_password_hash(update_data.pop("password"))

    for field, value in update_data.items():
        setattr(user, field, value)

    from sqlalchemy.exc import IntegrityError
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email đã được dùng cho tài khoản khác")
    db.refresh(user)
    return user


@router.delete("/users/{user_id}", dependencies=[Depends(require_mfa_if_admin)])
@audit_action("DELETE_USER", "user",
              get_entity_id=lambda r, **kw: str(kw.get("user_id", "")))
def delete_user(user_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    user = _get_user_in_scope(db, user_id, current_user)

    # Cannot delete superadmin or yourself
    if user.role == "superadmin":
        raise HTTPException(status_code=400, detail="Cannot delete superadmin")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")

    db.delete(user)
    db.commit()
    return {"status": "success"}


# ══════════════════════════════════════════════════════════════════════
#  Microsoft OAuth — Login with Microsoft Account
# ══════════════════════════════════════════════════════════════════════

@router.get("/microsoft/authorize")
async def microsoft_authorize():
    """Return the Microsoft authorization URL for the frontend to redirect to."""
    try:
        from app.integrations.microsoft_oauth import get_authorize_url
        state = _secrets.token_urlsafe(16)
        url = get_authorize_url(state=state)
        return {"url": url, "state": state}
    except ValueError as e:
        raise HTTPException(status_code=503, detail=str(e))


class MicrosoftExchangeRequest(BaseModel):
    code: str


@router.post("/microsoft/exchange", response_model=Token)
async def microsoft_exchange(body: MicrosoftExchangeRequest, db: Session = Depends(get_db)):
    """
    Exchange Microsoft OAuth code for a GenSeo JWT.
    Called by the frontend callback page after Microsoft redirects back.
    """
    from app.integrations.microsoft_oauth import exchange_code_for_token, get_microsoft_user

    if not body.code:
        raise HTTPException(status_code=400, detail="Missing authorization code")

    try:
        token_data = await exchange_code_for_token(body.code)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    access_token_ms = token_data.get("access_token", "")
    if not access_token_ms:
        raise HTTPException(status_code=400, detail="Failed to obtain Microsoft access token")

    try:
        ms_user = await get_microsoft_user(access_token_ms)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch Microsoft profile: {e}")

    ms_id    = ms_user.get("id", "")
    ms_email = (ms_user.get("mail") or ms_user.get("userPrincipalName") or "").lower()
    ms_name  = ms_user.get("displayName") or ms_email.split("@")[0]

    if not ms_id or not ms_email:
        raise HTTPException(status_code=400, detail="Microsoft account has no email — cannot log in")

    # Find existing user by oauth_id or by email
    user = (
        db.query(User)
        .filter(User.oauth_provider == "microsoft", User.oauth_id == ms_id)
        .first()
    )
    if user is None:
        user = db.query(User).filter(User.email == ms_email).first()

    if user is None:
        # Domain allowlist for Microsoft OAuth — set OAUTH_ALLOWED_DOMAINS=matbao.com,example.com
        import os as _os
        _allowed_raw = _os.getenv("OAUTH_ALLOWED_DOMAINS", "")
        if _allowed_raw:
            _allowed = [d.strip().lower() for d in _allowed_raw.split(",") if d.strip()]
            _email_domain = ms_email.split("@")[-1].lower()
            if _email_domain not in _allowed:
                raise HTTPException(
                    status_code=403,
                    detail=f"Email domain '{_email_domain}' không được phép đăng nhập qua Microsoft OAuth",
                )
        # Auto-create as viewer — admin can promote later
        _new_role = "viewer"
        _new_workspace_ids: List[int] = []
        # Same invariant register_user/update_user enforce: a non-admin with an
        # empty workspace_ids list means "every workspace" to
        # assert_workspace_access() — a brand-new, never-vetted OAuth account
        # must not land there. Raises 400 exactly like the admin-driven paths,
        # so an admin has to pre-create/scope the account (creating it by email
        # is enough — the lookup above links the Microsoft identity to it on the
        # next login) instead of the account silently getting read access to
        # every workspace's dashboards, GA4, client reports and revenue configs.
        _ensure_non_admin_has_workspace_scope(_new_role, _new_workspace_ids)
        import bcrypt as _bcrypt
        random_pw = _secrets.token_hex(32)
        user = User(
            email=ms_email,
            display_name=ms_name,
            password_hash=_bcrypt.hashpw(random_pw.encode(), _bcrypt.gensalt()).decode(),
            role=_new_role,
            workspace_ids=_new_workspace_ids,
            is_active=True,
            oauth_provider="microsoft",
            oauth_id=ms_id,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        # Link Microsoft identity to existing account if not yet linked
        if not user.oauth_provider:
            user.oauth_provider = "microsoft"
            user.oauth_id = ms_id

    if not user.is_active:
        raise HTTPException(status_code=400, detail="Tài khoản đã bị vô hiệu hóa")

    user.last_login = datetime.now(timezone.utc)
    user.login_count = (user.login_count or 0) + 1
    db.commit()

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    jwt_token = AuthService.create_staff_token(
        user, amr=["ms"], expires_delta=access_token_expires,
    )
    return {"access_token": jwt_token, "token_type": "bearer", "user": user}


# ══════════════════════════════════════════════════════════════════════
#  Logout — revoke current token
# ══════════════════════════════════════════════════════════════════════

@router.post("/logout")
@audit_action("LOGOUT", "user",
              get_entity_id=lambda r, **kw: str(getattr(kw.get("current_user"), "id", "")),
              get_entity_name=lambda r, **kw: getattr(kw.get("current_user"), "email", None))
async def logout(request: Request, current_user: User = Depends(get_current_active_user)):
    """Blacklist the current JWT so it cannot be reused."""
    import jwt as _jwt
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header.split(" ", 1)[1].strip()
        try:
            from app.services.auth_service import SECRET_KEY as _SK, ALGORITHM as _ALG
            payload = _jwt.decode(raw_token, _SK, algorithms=[_ALG])
            jti = payload.get("jti", "")
            if jti:
                revoke_token(jti)
        except Exception:
            pass
    return {"status": "success", "message": "Logged out successfully"}


# ══════════════════════════════════════════════════════════════════════
#  Token Refresh — issue a new 24-hour token
# ══════════════════════════════════════════════════════════════════════

@router.post("/refresh", response_model=Token)
async def refresh_token(request: Request, current_user: User = Depends(get_current_active_user)):
    """Issue a fresh token; the old one is revoked to enforce single-session.

    The new token keeps the original login time and authentication methods,
    and refreshing stops working SESSION_MAX_AGE_HOURS after that login.
    """
    import time as _time
    import jwt as _jwt
    from app.config import get_settings as _gs
    payload = {}
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header.split(" ", 1)[1].strip()
        try:
            from app.services.auth_service import SECRET_KEY as _SK, ALGORITHM as _ALG
            payload = _jwt.decode(raw_token, _SK, algorithms=[_ALG])
        except Exception:
            payload = {}

    auth_time = int(payload.get("auth_time") or payload.get("iat") or _time.time())
    max_age_h = int(getattr(_gs(), "SESSION_MAX_AGE_HOURS", 168) or 0)
    if max_age_h > 0 and _time.time() - auth_time > max_age_h * 3600:
        raise HTTPException(status_code=401, detail="Phiên đăng nhập đã quá hạn, vui lòng đăng nhập lại.")

    jti = payload.get("jti", "")
    if jti:
        revoke_token(jti)

    new_token = AuthService.create_staff_token(
        current_user, amr=payload.get("amr") or ["pwd"], auth_time=auth_time,
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    return {"access_token": new_token, "token_type": "bearer", "user": current_user}
