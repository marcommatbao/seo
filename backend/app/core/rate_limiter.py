"""
GenSeo AI — Rate Limiter
========================
Singleton slowapi Limiter với key function theo JWT user (sub claim).
Fallback sang IP nếu không có token hợp lệ.

Giới hạn mặc định theo nhóm endpoint:
  - Full article generation : 10/minute  (rất tốn token)
  - Brief / Inline AI       : 20/minute  (tốn vừa)
  - GEO / Audit AI          : 30/minute
  - Endpoints còn lại       : 60/minute
"""
from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request


def _client_ip(request: Request) -> str:
    # Behind Next.js/Traefik every request reaches us from the proxy, so the
    # socket address is the same for all anonymous callers. Use the LAST
    # X-Forwarded-For entry (appended by our own proxy), as /auth/login does.
    xff = request.headers.get("x-forwarded-for", "")
    return (xff.split(",")[-1].strip() if xff else "") or get_remote_address(request)


def _key_by_user_or_ip(request: Request) -> str:
    """Rate limit per JWT user (sub). Falls back to client IP."""
    auth = request.headers.get("authorization", "")
    if auth.startswith("Bearer "):
        try:
            import jwt
            from app.services.auth_service import SECRET_KEY, ALGORITHM
            payload = jwt.decode(auth[7:], SECRET_KEY, algorithms=[ALGORITHM])
            sub = payload.get("sub")
            if sub:
                return f"{payload.get('role', 'user')}:{sub}"
        except Exception:
            pass
    key = request.headers.get("x-api-key")
    if key:
        import hashlib
        return "key:" + hashlib.sha256(key.encode()).hexdigest()[:16]
    return "ip:" + _client_ip(request)


def _build_limiter() -> Limiter:
    from app.config import get_settings
    s = get_settings()
    default = getattr(s, "RATE_LIMIT_DEFAULT", "") or "300/minute"
    storage = getattr(s, "RATE_LIMIT_STORAGE_URI", None)
    if storage is None:
        storage = getattr(s, "REDIS_URL", "") or ""
    kwargs = {}
    if storage:
        # Shared across uvicorn workers; if Redis is down, fall back to
        # per-process memory instead of failing the request.
        kwargs.update(storage_uri=storage, swallow_errors=True,
                      in_memory_fallback_enabled=True, in_memory_fallback=[default])
    return Limiter(key_func=_key_by_user_or_ip, default_limits=[default], **kwargs)


# default_limits only take effect because main.py installs SlowAPIMiddleware.
limiter = _build_limiter()


def enforce_account_quota(action: str, limit: int, window_seconds: int) -> None:
    """Hạn mức theo KHÁCH (SaaS Phase 6, R12) cho việc nặng (crawl, quét index): cộng dồn
    mọi người dùng của cùng một khách — giới hạn theo người dùng không chặn được khách có
    nhiều thành viên dồn tải lên máy chủ chung. Nội bộ Mắt Bão / superadmin không tính.
    Vượt → 429. Redis lỗi → cho qua (kiểm soát công bằng, không phải chốt bảo mật)."""
    from fastapi import HTTPException

    from app.core.credentials import current_account_id
    from app.models.account import INTERNAL_ACCOUNT_ID

    acc = current_account_id()
    if acc is None or acc == INTERNAL_ACCOUNT_ID:
        return
    try:
        import time

        from app.infrastructure import get_redis
        r = get_redis()
        key = f"quota:{action}:a{acc}:{int(time.time()) // window_seconds}"
        n = int(r.incr(key))
        if n == 1:
            r.expire(key, window_seconds + 60)
    except Exception:
        return
    if n > limit:
        raise HTTPException(status_code=429, detail={
            "code": "ACCOUNT_RATE_LIMITED", "action": action, "limit": limit,
            "message": f"Tài khoản đã chạy {limit} lượt trong {window_seconds // 60} phút gần đây — vui lòng thử lại sau.",
        })
