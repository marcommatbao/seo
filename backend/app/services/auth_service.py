"""
GenSeo AI — Auth Service
"""
import secrets
from datetime import datetime, timedelta, timezone
from collections import defaultdict
import jwt
import bcrypt
from sqlalchemy.orm import Session
from app.models.auth import User
from app.schemas.auth import UserCreate, UserUpdate
import logging

logger = logging.getLogger(__name__)

from app.config import get_settings as _get_settings
_RAW_SECRET = _get_settings().JWT_SECRET_KEY or ""
if not _RAW_SECRET:
    logger.warning(
        "JWT_SECRET_KEY not set — using a session-only random key. "
        "All tokens will be invalidated on restart. Set JWT_SECRET_KEY in env."
    )
    _RAW_SECRET = secrets.token_hex(32)
SECRET_KEY = _RAW_SECRET

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours (reduced from 7 days)

# ── Login rate limiter (Redis-backed, shared across workers) ──────────
# 5 failed attempts per 5 minutes → 429 + exponential backoff
_LOGIN_WINDOW_SEC = 300       # 5-minute window
_LOGIN_MAX_ATTEMPTS = 5       # max 5 attempts per window
_LOGIN_LOCKOUT_SEC = 900      # 15-min lockout after _LOCKOUT_THRESHOLD failures
_LOCKOUT_THRESHOLD = 10       # total failures before lockout

# Revoked-token TTL: a JTI only needs to be remembered for as long as the
# token it belongs to could still be presented. Every token this service
# issues (login, /refresh, MFA step-2) uses ACCESS_TOKEN_EXPIRE_MINUTES, so
# that is the max lifetime — no need to decode the JWT again just to shave
# a few minutes off, and this guarantees entries do not live forever.
_REVOKED_TTL_SEC = ACCESS_TOKEN_EXPIRE_MINUTES * 60

_REVOKED_KEY = "revoked_jti:{}"
_ATTEMPTS_KEY = "login_attempts:{}"
_LOCKOUT_KEY = "login_lockout:{}"

# ── Per-process fallback, used ONLY when Redis itself errors ──────────
# The app runs `uvicorn --workers 2` (see backend/Dockerfile): two OS
# processes with separate memory. Keeping this state in-process meant a
# token revoked on worker A stayed valid on worker B for the rest of its
# 24h life, and failed-login counters split across two independent dicts,
# roughly doubling the brute-force budget before the lockout engaged.
# Redis is the source of truth now; these dicts only catch the case where
# a Redis call raises mid-request. That degrades back to the OLD (per
# worker) behaviour instead of either hard-failing the request or silently
# granting more trust than before — the same "infra hiccup → degrade, do
# not block, do not escalate trust" direction enforce_viewer_readonly()
# in main.py already takes for a DB hiccup.
_fallback_revoked: dict[str, datetime] = {}
_fallback_attempts: dict[str, list] = defaultdict(list)
_fallback_lockouts: dict[str, datetime] = {}


def _redis():
    """Shared Redis handle (falls back to InMemoryRedis for dev — see
    app/infrastructure/__init__.py). Imported lazily so importing this
    module never forces a Redis connection at import time."""
    from app.infrastructure import get_redis
    return get_redis()


def revoke_token(jti: str) -> None:
    """Blacklist a token by its JTI claim (used on logout/refresh)."""
    if not jti:
        return
    try:
        _redis().set(_REVOKED_KEY.format(jti), "1", ex=_REVOKED_TTL_SEC)
        return
    except Exception as exc:
        logger.error(
            "Redis unavailable while revoking token %s (%s) — this worker will "
            "still reject it, but other workers may not until it expires.",
            jti[:8], exc,
        )
    _fallback_revoked[jti] = datetime.now(timezone.utc) + timedelta(seconds=_REVOKED_TTL_SEC)


def is_token_revoked(jti: str) -> bool:
    if not jti:
        return False
    try:
        return bool(_redis().exists(_REVOKED_KEY.format(jti)))
    except Exception as exc:
        logger.warning("Redis unavailable while checking revocation (%s) — using local fallback", exc)
        expires_at = _fallback_revoked.get(jti)
        if expires_at is None:
            return False
        if expires_at <= datetime.now(timezone.utc):
            _fallback_revoked.pop(jti, None)
            return False
        return True


def _incr_with_window(r, key: str) -> int:
    """INCR `key`, attaching the 5-minute window TTL when it is first created."""
    count = int(r.incr(key))
    if count <= 1:
        r.expire(key, _LOGIN_WINDOW_SEC)
    return count


def check_login_rate_limit(ip: str) -> bool:
    """Returns True if this identifier has exceeded the login rate limit or is
    locked out. `ip` is any caller-chosen identifier string (client IP for
    /login, "mfa:<user_id>" for the MFA step-2 endpoint)."""
    try:
        r = _redis()
        if r.exists(_LOCKOUT_KEY.format(ip)):
            return True

        attempts_key = _ATTEMPTS_KEY.format(ip)
        raw = r.get(attempts_key)
        attempts = int(raw or 0)

        # Trigger 15-min lockout after too many total recent failures
        if attempts >= _LOCKOUT_THRESHOLD:
            r.set(_LOCKOUT_KEY.format(ip), "1", ex=_LOGIN_LOCKOUT_SEC)
            return True

        if attempts >= _LOGIN_MAX_ATTEMPTS:
            return True

        # Count this attempt. The TTL is set only when the counter is created
        # so the 5-minute window stays anchored to the FIRST attempt in it —
        # re-arming it on every INCR would let a slow drip of attempts keep
        # the window alive forever and lock out legitimate users.
        _incr_with_window(r, attempts_key)
        return False
    except Exception as exc:
        logger.warning("Redis unavailable for login rate limit (%s) — using per-process fallback", exc)
        return _check_login_rate_limit_local(ip)


def record_failed_login(ip: str) -> None:
    """Record a failed login attempt (called after auth failure)."""
    try:
        _incr_with_window(_redis(), _ATTEMPTS_KEY.format(ip))
        return
    except Exception as exc:
        logger.warning("Redis unavailable for failed-login counter (%s) — using per-process fallback", exc)
    _fallback_attempts[ip].append(datetime.now(timezone.utc))


def _check_login_rate_limit_local(ip: str) -> bool:
    """Original in-process implementation — Redis-outage fallback only."""
    now = datetime.now(timezone.utc)

    lockout_until = _fallback_lockouts.get(ip)
    if lockout_until and now < lockout_until:
        return True

    cutoff = now - timedelta(seconds=_LOGIN_WINDOW_SEC)
    attempts = [t for t in _fallback_attempts[ip] if t > cutoff]
    _fallback_attempts[ip] = attempts

    if len(attempts) >= _LOCKOUT_THRESHOLD:
        _fallback_lockouts[ip] = now + timedelta(seconds=_LOGIN_LOCKOUT_SEC)
        return True

    if len(attempts) >= _LOGIN_MAX_ATTEMPTS:
        return True

    _fallback_attempts[ip].append(now)
    return False


# Same cost as real hashes: comparing against it for unknown accounts makes
# a failed login take the same time whether or not the email exists.
_DUMMY_PASSWORD_HASH = bcrypt.hashpw(b"genseo-dummy-password-never-valid", bcrypt.gensalt()).decode()


class AuthService:

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        try:
            return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
        except ValueError:  # bcrypt 5: > 72 byte → không thể khớp, không phải lỗi 500
            return False

    @staticmethod
    def verify_password_or_dummy(plain_password: str, hashed_password: str | None) -> bool:
        """Always performs exactly one bcrypt check (against a dummy hash when
        the account does not exist), so timing does not reveal registration."""
        if not hashed_password:
            # Cắt 72 byte như nhánh có tài khoản sẽ lỗi → cùng kết quả 401,
            # không để email không tồn tại trả 500 (lộ email nào đã đăng ký).
            bcrypt.checkpw((plain_password or "").encode("utf-8")[:72], _DUMMY_PASSWORD_HASH.encode())
            return False
        try:
            return bcrypt.checkpw((plain_password or "").encode("utf-8"), hashed_password.encode("utf-8"))
        except ValueError:
            return False

    @staticmethod
    def get_password_hash(password: str) -> str:
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    @staticmethod
    def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=15)
        # Add unique JTI for token revocation (logout blacklist)
        to_encode.update({"exp": expire, "jti": secrets.token_hex(16)})
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt

    @staticmethod
    def create_mfa_token(user_id: int) -> str:
        """
        Short-lived (15 min) token issued after password verify when MFA is on.
        Payload: {user_id, type: "mfa_pending"}. NOT a valid access token —
        get_current_user rejects type=="mfa_pending".
        """
        to_encode = {
            "user_id": user_id,
            "type": "mfa_pending",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
            "jti": secrets.token_hex(8),
        }
        return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

    @staticmethod
    def password_version(password_hash: str | None) -> str:
        """Short fingerprint of the current password hash, embedded in access
        tokens: changing/resetting the password makes every older token stale."""
        import hashlib
        return hashlib.sha256((password_hash or "").encode()).hexdigest()[:16]

    @staticmethod
    def create_staff_token(user, amr: list[str], auth_time: int | None = None,
                           expires_delta: timedelta | None = None) -> str:
        """Access token for a staff User.

        amr       — how THIS session authenticated ("pwd", "otp", "ms"); admin
                    step-up checks it instead of only the account's MFA flag.
        auth_time — original login time; /refresh carries it forward so a
                    session cannot be renewed forever.
        """
        import time as _time
        return AuthService.create_access_token(
            data={
                "sub": user.email, "role": user.role, "id": user.id,
                "pwv": AuthService.password_version(user.password_hash),
                "amr": list(amr),
                "auth_time": int(auth_time or _time.time()),
            },
            expires_delta=expires_delta,
        )

    @staticmethod
    def check_session_claims(payload: dict, user) -> bool:
        """False when the token predates a password change for this user."""
        pwv = payload.get("pwv")
        if pwv is not None and pwv != AuthService.password_version(user.password_hash):
            return False
        return True

    @staticmethod
    def is_staff_access_claims(payload: dict) -> bool:
        """True only for a full staff access token.

        Client-portal tokens are signed with the same key and carry the
        client's email in `sub`; without this check a ClientAccount whose
        email equals a staff User's email would be accepted as that User.
        """
        if payload.get("type") == "mfa_pending":
            return False
        if payload.get("role") == "client" or payload.get("typ") == "client":
            return False
        return True

    @staticmethod
    def verify_mfa_token(token: str) -> int | None:
        """Validate an mfa_pending token → return user_id, or None if invalid."""
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            if payload.get("type") != "mfa_pending":
                return None
            return payload.get("user_id")
        except jwt.PyJWTError:
            return None

    @staticmethod
    def create_user(db: Session, user: UserCreate, account_id: int | None = None) -> User:
        db_user = User(
            email=user.email,
            display_name=user.display_name,
            password_hash=AuthService.get_password_hash(user.password),
            role=user.role,
            account_id=account_id,
            workspace_ids=user.workspace_ids,
            is_active=user.is_active,
            avatar_url=user.avatar_url
        )
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user

    @staticmethod
    def get_user_by_email(db: Session, email: str) -> User | None:
        return db.query(User).filter(User.email == email).first()

    @staticmethod
    def auto_create_admin(db: Session) -> dict | None:
        """Returns a dict with data-loss signal info when a fresh superadmin had
        to be created (empty `users` table) — None otherwise. A fresh superadmin
        on an app that has run before means the database was reset/lost, not a
        first install; callers should surface that loudly instead of treating
        this the same as the routine password-sync branch below."""
        admin = db.query(User).filter(User.role == "superadmin").first()
        _s = _get_settings()
        initial_password = _s.ADMIN_INITIAL_PASSWORD or ""

        if not admin:
            if not initial_password:
                initial_password = secrets.token_urlsafe(20)
                # SECURITY: never log password — write to stdout only on first boot
                print(  # noqa: T201
                    f"\n{'='*60}\n"
                    f"[FIRST BOOT] Superadmin password: {initial_password}\n"
                    f"Set ADMIN_INITIAL_PASSWORD in env to control this.\n"
                    f"{'='*60}\n"
                )
            admin_email = _s.ADMIN_EMAIL
            admin_user = UserCreate(
                email=admin_email,
                display_name="System Admin",
                password=initial_password,
                role="superadmin",
                workspace_ids=[],
                is_active=True
            )
            AuthService.create_user(db, admin_user)

            # Data-loss detector: 0 superadmins is only expected on a genuine
            # first install. On every other boot it means `users` was wiped —
            # count sibling tables so the alert shows scope immediately.
            from app.models.workspace import Workspace
            from app.models.article import Article
            workspace_count = db.query(Workspace).count()
            try:
                article_count = db.query(Article).count()
            except Exception:
                article_count = -1  # table missing/renamed — don't fail boot over it
            logger.error(
                "🚨 [DATA-LOSS SUSPECTED] No superadmin existed — auto-created '%s'. "
                "This is expected ONLY on a brand-new install. If this app has run "
                "before, the database was reset or the volume was lost. "
                "workspaces=%d articles=%s",
                admin_email, workspace_count, article_count,
            )
            return {
                "fresh_admin_created": True,
                "admin_email": admin_email,
                "workspace_count": workspace_count,
                "article_count": article_count,
            }
        elif initial_password and not getattr(_s, "is_template", False):
            # Bản template (Phase 7): ADMIN_INITIAL_PASSWORD chỉ dùng cho LẦN CÀI ĐẦU — khách không
            # gỡ được biến trên Vibe Host bằng công cụ AI, nên không được âm thầm đặt lại mật khẩu
            # mỗi lần khởi động (khách đổi mật khẩu trên giao diện rồi bị trả về mật khẩu cũ).
            # ADMIN_INITIAL_PASSWORD is set and superadmin exists. Only touch the
            # password if it doesn't already match — otherwise this branch runs
            # on EVERY boot and silently reverts any password the admin changed
            # via the UI the moment they forget to unset this env var, which is
            # exactly the class of bug that masked the 2026-07-08 data-loss
            # incident. A real overwrite here is loud (ERROR), a no-op is silent.
            already_matches = AuthService.verify_password(initial_password, admin.password_hash)
            if not already_matches:
                admin.password_hash = AuthService.get_password_hash(initial_password)
                logger.error(
                    "🚨 [ADMIN PASSWORD OVERWRITTEN] Superadmin '%s' password did not "
                    "match ADMIN_INITIAL_PASSWORD and was reset to it. If someone "
                    "changed the password via the UI since, that change was just "
                    "silently discarded — unset ADMIN_INITIAL_PASSWORD in Coolify "
                    "once you're happy with the current password.",
                    admin.email,
                )
            # Sync email to ADMIN_EMAIL if explicitly changed and not taken by another user
            desired_email = _s.ADMIN_EMAIL
            if desired_email and desired_email != admin.email:
                clash = db.query(User).filter(User.email == desired_email, User.id != admin.id).first()
                if not clash:
                    old = admin.email
                    admin.email = desired_email
                    logger.info("✅ Superadmin email updated: %s → %s", old, desired_email)
                else:
                    logger.warning("Cannot rename superadmin to %s — email already in use", desired_email)
            db.commit()
            if not already_matches:
                print(  # noqa: T201
                    f"\n{'='*60}\n"
                    f"[ADMIN SYNC] Superadmin '{admin.email}' password reset via ADMIN_INITIAL_PASSWORD.\n"
                    f"{'='*60}\n"
                )
            return {"password_overwritten": not already_matches, "admin_email": admin.email}
