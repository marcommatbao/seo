"""Audit C38 follow-up: enrolling an authenticator needs the current password,
so a stolen password-only session cannot attach the attacker's TOTP."""
import asyncio

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.middleware.auth_middleware import get_current_active_user, get_db
from app.models.auth import User
from app.models.database import Base
from app.services.auth_service import AuthService


@pytest.fixture()
def env(tmp_path, monkeypatch):
    from app.api.routes import mfa
    from app.services import auth_service
    engine = create_engine(f"sqlite:///{tmp_path}/m.db")
    Base.metadata.create_all(engine, tables=[User.__table__])
    s = sessionmaker(bind=engine)()
    user = User(id=1, email="ed@example.com", display_name="e", role="editor", workspace_ids=[1],
                password_hash=AuthService.get_password_hash("right-pass"), is_active=True, mfa_enabled=False)
    s.add(user); s.commit()
    store = {}
    monkeypatch.setattr(mfa, "check_login_rate_limit", lambda k: store.get(k, 0) >= 5)
    monkeypatch.setattr(mfa, "record_failed_login", lambda k: store.__setitem__(k, store.get(k, 0) + 1))
    app = FastAPI()
    app.include_router(mfa.router, prefix="/mfa")
    app.dependency_overrides[get_db] = lambda: s
    app.dependency_overrides[get_current_active_user] = lambda: user
    return app, s, user


def _post(app, json):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.post("/mfa/setup", json=json)
    return asyncio.run(go())


def test_setup_without_password_is_rejected(env):
    app, s, user = env
    assert _post(app, {}).status_code == 422
    assert user.mfa_secret is None


def test_setup_with_wrong_password_is_rejected(env):
    app, s, user = env
    r = _post(app, {"password": "wrong"})
    assert r.status_code == 400
    assert user.mfa_secret is None


def test_setup_with_right_password_returns_secret(env):
    pytest.importorskip("pyotp")
    app, s, user = env
    r = _post(app, {"password": "right-pass"})
    assert r.status_code == 200 and r.json()["secret"]


def test_setup_password_guess_is_throttled(env):
    app, s, user = env
    codes = [_post(app, {"password": f"g{i}"}).status_code for i in range(7)]
    assert codes[-1] == 429
