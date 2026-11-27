"""
GenSeo AI — Auth Middleware / Dependencies
"""
import hashlib
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.orm import Session
from app.models.database import get_db  # re-export the CANONICAL get_db (shared session)
from app.models.auth import User
from app.schemas.auth import TokenData
from app.services.auth_service import SECRET_KEY, ALGORITHM, AuthService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# IMPORTANT: get_current_user MUST depend on the SAME get_db as the route
# handlers (imported from app.models.database). Previously this module defined
# its own local get_db, so FastAPI treated it as a DIFFERENT dependency and
# created a SECOND DB session per request: current_user lived in session A while
# the route's `db` was session B. Any route doing `current_user.x = y; db.commit()`
# silently persisted NOTHING (commit hit the wrong session) — which broke MFA
# setup (/setup saved mfa_secret to session A, /verify-setup read None → "Chưa có
# secret"). Re-exporting the canonical get_db unifies the session for every
# authenticated route.

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        # Reject MFA-pending and client-portal tokens — not staff access tokens
        if not AuthService.is_staff_access_claims(payload):
            raise credentials_exception
        email: str = payload.get("sub")
        jti: str = payload.get("jti", "")
        if email is None:
            raise credentials_exception
        # Reject revoked tokens (logout blacklist)
        from app.services.auth_service import is_token_revoked
        if jti and is_token_revoked(jti):
            raise credentials_exception
        token_data = TokenData(email=email)
    except jwt.PyJWTError:
        raise credentials_exception

    user = db.query(User).filter(User.email == token_data.email).first()
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    if not AuthService.check_session_claims(payload, user):
        raise credentials_exception  # password changed since this token was issued
    from app.core.tenant import assert_account_active
    assert_account_active(user, db)  # khách tạm ngưng → 423 ở MỌI route, không chỉ route có workspace_id
    from app.core.credentials import set_tenant_context
    set_tenant_context(user)  # mọi settings.<KHOÁ> trong request này = khoá của khách này
    user._session_amr = tuple(payload.get("amr") or ())
    return user

async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user


async def get_current_client(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """
    Validates a client-portal JWT (issued by ClientWorkspaceService.authenticate_client,
    role='client') against the ClientAccount table — NOT the internal User table.
    Used exclusively by client-facing routes so external ClientAccount holders can
    actually use the token they receive from /clients/login.
    """
    from app.models.client_portal import ClientAccount
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate client credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("role") != "client":
            raise credentials_exception
        email = payload.get("sub")
        if not email:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    client = db.query(ClientAccount).filter(ClientAccount.email == email).first()
    if client is None or not client.is_active:
        raise credentials_exception
    return client

def require_admin(current_user: User = Depends(get_current_active_user)) -> User:
    if current_user.role not in ["superadmin", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user doesn't have enough privileges"
        )
    return current_user

def require_editor(current_user: User = Depends(get_current_active_user)) -> User:
    if current_user.role not in ["superadmin", "admin", "editor"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user doesn't have enough privileges"
        )
    return current_user


def require_superadmin(current_user: User = Depends(get_current_active_user)) -> User:
    if current_user.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ superadmin được truy cập endpoint này",
        )
    return current_user


def require_platform_admin(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> User:
    """Route hạ tầng dùng chung (cấu hình khoá env, số dư API, service account hệ thống):
    superadmin hoặc admin của account nội bộ Mắt Bão. Admin của khách → 403."""
    from app.core.tenant import is_platform_admin
    if not is_platform_admin(current_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ quản trị hệ thống Mắt Bão được truy cập mục này",
        )
    return current_user


def require_mfa_if_admin(current_user: User = Depends(get_current_active_user)) -> User:
    """
    Bắt buộc MFA cho quản trị Mắt Bão trên các route nhạy cảm: superadmin và
    admin của account nội bộ. Admin của KHÁCH (tenant) chỉ được khuyến khích
    bật 2FA — quyết định chủ sản phẩm 13/10/2026 (không cản onboarding).
    Chưa bật MFA → 403 (kèm hướng dẫn setup). editor/viewer không bị ảnh hưởng.
    """
    from app.config import get_settings as _gs
    if _gs().is_template:
        # Bản template: người quản trị là chính khách sở hữu bản cài → 2FA khuyến khích,
        # không bắt buộc (cùng chính sách với admin của khách ở bản SaaS, quyết định 13/10/2026).
        return current_user
    if current_user.role == "admin":
        from app.core.tenant import is_platform_admin
        if not is_platform_admin(current_user):
            return current_user
    if current_user.role in ("admin", "superadmin"):
        if not getattr(current_user, "mfa_enabled", False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MFA required for admin accounts. Please setup at /settings/security",
            )
        # The account having MFA is not enough: THIS session must have passed
        # the TOTP step (amr contains "otp"), not just the password.
        if "otp" not in getattr(current_user, "_session_amr", ()):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Thao tác này cần phiên đã xác thực 2 bước. Vui lòng đăng xuất và đăng nhập lại với mã MFA.",
            )
    return current_user


# ──────────────────────────────────────────────────────────────────────
# Workspace access control
# ──────────────────────────────────────────────────────────────────────

def assert_workspace_access(workspace_id, user: User, db=None) -> None:
    """
    Xác minh user có quyền truy cập workspace này.

    SaaS Phase 1 — thứ tự kiểm:
      - superadmin (Mắt Bão)          → mọi workspace
      - workspace thuộc KHÁCH KHÁC     → 404 (không lộ là nó tồn tại)
      - khách đang tạm ngưng           → 423
      - admin (quản trị viên của khách) → mọi workspace CỦA KHÁCH ĐÓ
      - user có workspace_ids cụ thể  → workspace_id phải nằm trong list
      - user có workspace_ids RỖNG    → mọi workspace của khách đó

    `db`: truyền session của request khi có; không có thì mở session ngắn.
    Raises HTTPException 403/404/423 nếu bị từ chối.
    """
    # workspace_id không xác định / aggregate → route tự lọc bằng
    # app.core.tenant.accessible_workspace_ids
    if workspace_id is None:
        return

    if user.role == "superadmin":
        return

    # 0, số âm hay giá trị không phải số nguyên không phải workspace thật.
    # Trước đây hàm bỏ qua kiểm tra với các giá trị này, nên một route
    # dùng chúng làm khóa (vd. token GSC của workspace 1) bị đọc chéo.
    if isinstance(workspace_id, int) and not isinstance(workspace_id, bool):
        ws_id = workspace_id
    elif isinstance(workspace_id, str) and workspace_id.strip().isdigit():
        ws_id = int(workspace_id.strip())
    else:
        ws_id = 0
    if ws_id <= 0:
        if user.role == "admin":
            return  # không phải workspace thật → không có dữ liệu khách nào để lộ (giữ hành vi cũ)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="workspace_id không hợp lệ",
        )

    from app.core.tenant import assert_same_account
    assert_same_account(ws_id, user, db)

    if user.role == "admin":
        return

    assigned = getattr(user, "workspace_ids", None) or []
    if not assigned:
        return  # rỗng = xem tất cả (safe default)

    if ws_id not in assigned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Bạn không có quyền truy cập workspace {ws_id}",
        )


# NOTE: require_workspace_access() is defined AFTER get_current_user_or_api_key
# below — it depends on it, and a Depends(...) default is evaluated at def time.


# ──────────────────────────────────────────────────────────────────────
# API Key auth — accepts X-API-Key header as alternative to Bearer JWT
# ──────────────────────────────────────────────────────────────────────

async def get_current_user_or_api_key(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """
    Dual-auth dependency: accepts either a JWT Bearer token OR an X-API-Key header.
    API keys grant viewer-level read access only — they cannot escalate privileges.

    Usage on a router:
        router = APIRouter(dependencies=[Depends(get_current_user_or_api_key)])
    """
    api_key_header = request.headers.get("x-api-key")

    if api_key_header:
        from app.models.api_key import ApiKey

        key_hash = hashlib.sha256(api_key_header.encode()).hexdigest()
        record = db.query(ApiKey).filter(
            ApiKey.key_hash == key_hash,
            ApiKey.is_active == True,  # noqa: E712
        ).first()

        if not record:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked API key",
                headers={"WWW-Authenticate": "ApiKey"},
            )

        if record.expires_at and record.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="API key has expired",
            )

        # Update last_used_at (fire-and-forget style — don't fail the request on error)
        try:
            record.last_used_at = datetime.now(timezone.utc)
            db.commit()
        except Exception:
            db.rollback()

        user = db.query(User).filter(User.id == record.user_id, User.is_active == True).first()  # noqa: E712
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Key owner not found")
        from app.core.tenant import assert_account_active
        assert_account_active(user, db)
        from app.core.credentials import set_tenant_context
        set_tenant_context(user)

        # API keys are capped at viewer regardless of the owner's role, and
        # their scope is the key's workspaces intersected with what the owner
        # can access *now* — for every owner role, so a viewer-owned key and
        # a key whose owner lost a workspace cannot read beyond either limit.
        owner_ids = list(user.workspace_ids or [])
        key_ids = list(record.workspace_ids or [])
        owner_is_admin = user.role in ("superadmin", "admin")
        if owner_is_admin or not owner_ids:
            # Owner may see every workspace: the key's own list (if any) is the limit.
            effective = key_ids
        elif key_ids:
            effective = [w for w in key_ids if w in owner_ids]
            if not effective:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="API key không còn quyền với workspace nào",
                )
        else:
            effective = owner_ids
        return User(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            password_hash="",
            role="viewer",
            account_id=user.account_id,  # thiếu dòng này mọi API key bị coi là khách khác
            workspace_ids=effective,
            is_active=True,
        )

    # Fall back to standard JWT auth
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated — provide Authorization: Bearer <token> or X-API-Key: <key>",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization.removeprefix("Bearer ").strip()

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if not AuthService.is_staff_access_claims(payload):
            raise credentials_exception
        email: str | None = payload.get("sub")
        jti: str = payload.get("jti", "") or ""
        if email is None:
            raise credentials_exception
        from app.services.auth_service import is_token_revoked
        if jti and is_token_revoked(jti):
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    user = db.query(User).filter(User.email == email).first()
    if user is None or not user.is_active:
        raise credentials_exception
    if not AuthService.check_session_claims(payload, user):
        raise credentials_exception  # password changed since this token was issued
    from app.core.tenant import assert_account_active
    assert_account_active(user, db)  # khách tạm ngưng → 423 ở MỌI route, không chỉ route có workspace_id
    from app.core.credentials import set_tenant_context
    set_tenant_context(user)  # mọi settings.<KHOÁ> trong request này = khoá của khách này
    user._session_amr = tuple(payload.get("amr") or ())
    return user


def require_workspace_access(
    workspace_id: int,
    current_user: User = Depends(get_current_user_or_api_key),
    db: Session = Depends(get_db),
) -> int:
    """
    FastAPI dependency cho route có workspace_id ở path/query.

    Dùng:
        @router.get("/dashboard/{workspace_id}")
        def dashboard(workspace_id: int = Depends(require_workspace_access)):
            ...
    Trả về workspace_id nếu hợp lệ, raise 403 nếu không.

    Depends on get_current_user_or_api_key (NOT get_current_active_user) so the
    documented external Connector API (X-API-Key, see connector_docs.py) can
    actually reach the endpoints it advertises — dashboard_overview, ga4,
    rank_tracker… all gate on this dependency, and get_current_active_user
    hard-401s any request without an Authorization header. The routers are
    already mounted behind Depends(get_current_user_or_api_key) in main.py, so
    this only stops the second, stricter gate from rejecting a caller the
    router-level gate already accepted. It grants READ access only:
    get_current_user_or_api_key caps API-key users at role="viewer", and
    enforce_viewer_readonly() in main.py blocks every write method outright
    whenever an X-API-Key header is present.
    """
    assert_workspace_access(workspace_id, current_user, db)
    return workspace_id
