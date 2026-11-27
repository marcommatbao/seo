"""
Nhịp tim tiến trình nền + trạng thái tự khai (Phase 7 — bản template Vibe Host)
==============================================================================
Bản cài của khách trên Vibe Host không đọc được log. Trang /api/v1/health/self (công khai)
trả CHỈ true/false + tuổi nhịp tim, không bao giờ trả giá trị cấu hình: khách và Mắt Bão
biết ngay bản cài thiếu gì (SMTP, mã hoá, OAuth Google) và job nền có đang chạy không.
"""
from __future__ import annotations

import time
from typing import Optional

_KEY = "sys:hb:{name}"
STALE_AFTER_SECONDS = 15 * 60


def beat(name: str) -> None:
    try:
        from app.infrastructure import get_redis
        get_redis().set(_KEY.format(name=name), str(int(time.time())), ex=7 * 86400)
    except Exception:
        pass


def age_seconds(name: str) -> Optional[int]:
    try:
        from app.infrastructure import get_redis
        raw = get_redis().get(_KEY.format(name=name))
        if raw is None:
            return None
        return max(0, int(time.time()) - int(raw if not isinstance(raw, bytes) else raw.decode()))
    except Exception:
        return None


def self_report() -> dict:
    from app.config import get_settings
    from app.core.key_manager import key_manager
    s = get_settings()
    out: dict = {
        "status": "ok",
        "version": s.APP_VERSION,
        "mode": "template" if s.is_template else "saas",
        "checks": {},
        "background": {},
    }
    checks = out["checks"]
    try:
        from sqlalchemy import text

        from app.models.database import SessionLocal
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
            checks["database"] = True
        finally:
            db.close()
    except Exception:
        checks["database"] = False
    try:
        from app.infrastructure import get_redis
        checks["redis"] = bool(get_redis().ping())
    except Exception:
        checks["redis"] = False
    checks["encryption"] = key_manager.encryption_enabled
    checks["smtp"] = bool(s.SMTP_HOST and s.SMTP_FROM)
    try:
        from app.services.google_oauth_settings import effective_google_oauth
        oauth = effective_google_oauth()
        if oauth.auth_mode == "broker":
            checks["google_oauth"] = bool((s.CONNECT_URL or "").startswith("https://") and s.CONNECT_ID and s.CONNECT_SECRET)
        else:
            checks["google_oauth"] = bool(oauth.client_id and oauth.client_secret)
    except Exception:
        checks["google_oauth"] = False
    checks["frontend_url"] = bool(s.FRONTEND_URL) and "localhost" not in (s.FRONTEND_URL or "")
    for name in ("scheduler", "worker"):
        age = age_seconds(name)
        out["background"][name] = {"alive": age is not None and age < STALE_AFTER_SECONDS,
                                   "last_seen_seconds_ago": age}
    if not (checks["database"] and checks["redis"]):
        out["status"] = "down"
    elif not checks["encryption"] or not all(v["alive"] for v in out["background"].values()):
        out["status"] = "degraded"
    return out
