"""Audit group E (C35, C37, C38, C41): sessions end on password change and
cannot be refreshed forever, admin step-up needs an OTP-verified session,
secrets are masked in every log record and never returned in CWV errors."""
import asyncio
import io
import logging
import time
from types import SimpleNamespace

import httpx
import pytest
from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.middleware.auth_middleware import (
    get_current_active_user, get_current_user_or_api_key, get_db, require_mfa_if_admin,
)
from app.models.auth import User
from app.models.database import Base
from app.services.auth_service import AuthService


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/s.db")
    from app.models.account import Account, Plan
    # Như DB thật: get_current_user kiểm khách có đang tạm ngưng (SaaS Phase 1).
    Base.metadata.create_all(engine, tables=[Plan.__table__, Account.__table__, User.__table__])
    s = sessionmaker(bind=engine)()
    s.add(User(id=1, email="boss@example.com", display_name="b", role="admin", workspace_ids=[],
               password_hash=AuthService.get_password_hash("old-pass"), is_active=True, mfa_enabled=True))
    s.commit()
    yield s
    s.close()


def _app(db):
    app = FastAPI()

    @app.get("/me")
    def me(u=Depends(get_current_active_user)):
        return {"id": u.id}

    @app.get("/me2")
    def me2(u=Depends(get_current_user_or_api_key)):
        return {"id": u.id}

    @app.get("/admin-sensitive")
    def sensitive(u=Depends(require_mfa_if_admin)):
        return {"ok": True}

    app.dependency_overrides[get_db] = lambda: db
    return app


def _get(app, path, token):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, headers={"Authorization": f"Bearer {token}"})
    return asyncio.run(go())


# ── C35 ───────────────────────────────────────────────────────────────

def test_password_change_invalidates_existing_tokens(db):
    user = db.get(User, 1)
    tok = AuthService.create_staff_token(user, amr=["pwd", "otp"])
    app = _app(db)
    assert _get(app, "/me", tok).status_code == 200
    user.password_hash = AuthService.get_password_hash("new-pass"); db.commit()
    assert _get(app, "/me", tok).status_code == 401
    assert _get(app, "/me2", tok).status_code == 401


def test_refresh_stops_after_max_session_age(db, monkeypatch):
    import app.config as config
    from app.api.routes import auth as auth_routes
    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(SESSION_MAX_AGE_HOURS=168))
    user = db.get(User, 1)
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/auth")
    app.dependency_overrides[get_db] = lambda: db
    old = AuthService.create_staff_token(user, amr=["pwd"], auth_time=int(time.time()) - 8 * 24 * 3600)

    async def go(tok):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.post("/auth/refresh", headers={"Authorization": f"Bearer {tok}"})
    assert asyncio.run(go(old)).status_code == 401
    fresh = AuthService.create_staff_token(user, amr=["pwd"])
    r = asyncio.run(go(fresh))
    assert r.status_code == 200
    import jwt
    from app.services.auth_service import SECRET_KEY, ALGORITHM
    claims = jwt.decode(r.json()["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    assert claims["amr"] == ["pwd"] and abs(claims["auth_time"] - time.time()) < 60


# ── C38 ───────────────────────────────────────────────────────────────

def test_admin_step_up_requires_otp_in_this_session(db):
    user = db.get(User, 1)
    app = _app(db)
    pwd_only = AuthService.create_staff_token(user, amr=["pwd"])
    legacy = AuthService.create_access_token(data={"sub": user.email, "role": "admin", "id": 1})
    with_otp = AuthService.create_staff_token(user, amr=["pwd", "otp"])
    assert _get(app, "/admin-sensitive", pwd_only).status_code == 403
    assert _get(app, "/admin-sensitive", legacy).status_code == 403
    assert _get(app, "/admin-sensitive", with_otp).status_code == 200


# ── C37 ───────────────────────────────────────────────────────────────

def test_secrets_masked_on_any_logger():
    from app.core.log_filter import install_global_masking
    install_global_masking()
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    lg = logging.getLogger("app.some.child.module")
    lg.addHandler(handler); lg.setLevel(logging.INFO); lg.propagate = False
    try:
        lg.info("GET https://www.googleapis.com/x?key=AIzaSyDUMMYDUMMYDUMMYDUMMYDUMMYDUMMY12&url=y")
        lg.info("token %s", "Authorization: Bearer eyJdummytokenvalue1234567890")
    finally:
        lg.removeHandler(handler)
    out = stream.getvalue()
    assert "AIzaSyDUMMY" not in out and "eyJdummytokenvalue" not in out


def test_celery_installs_masking():
    src = open("app/celery_app.py", encoding="utf-8").read()
    assert "install_global_masking" in src


# ── C41 ───────────────────────────────────────────────────────────────

def test_psi_key_not_in_url_or_client_error(monkeypatch):
    from app.services import cwv_service
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["hdr"] = request.headers.get("x-goog-api-key")
        return httpx.Response(503, text="Service Unavailable")

    real_client = httpx.AsyncClient
    monkeypatch.setattr(cwv_service.httpx, "AsyncClient",
                        lambda *a, **k: real_client(transport=httpx.MockTransport(handler), **{x: v for x, v in k.items() if x != "transport"}))
    monkeypatch.setattr(cwv_service, "get_settings", lambda: SimpleNamespace(PSI_API_KEY="PSI-DUMMY-KEY-123"), raising=False)
    fn = cwv_service.fetch_cwv
    try:
        res = asyncio.run(fn("https://example.com", "mobile"))
    except TypeError:
        res = asyncio.run(fn("https://example.com"))
    assert "PSI-DUMMY-KEY-123" not in seen.get("url", "")
    assert "PSI-DUMMY-KEY-123" not in str(res)
