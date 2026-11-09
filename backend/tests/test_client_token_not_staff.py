"""Audit C01: a client-portal JWT must never authenticate as a staff User,
even when a ClientAccount shares its email with a staff account."""
import asyncio

import httpx
import pytest
from fastapi import Depends, FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.middleware.auth_middleware import (
    get_current_active_user,
    get_current_client,
    get_current_user_or_api_key,
    get_db,
)
from app.models.auth import User
from app.models.client_portal import ClientAccount
from app.models.database import Base
from app.models.workspace import Workspace
from app.services.auth_service import AuthService
from app.services.client_portal_service import ClientWorkspaceService

EMAIL = "boss@example.test"


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/a.db")
    Base.metadata.create_all(bind=engine, tables=[Workspace.__table__, User.__table__, ClientAccount.__table__])
    s = sessionmaker(bind=engine)()
    s.add(User(email=EMAIL, display_name="Boss", password_hash="x", role="superadmin",
               workspace_ids=[], is_active=True))
    # Legacy row created before the email-namespace check existed.
    s.add(ClientAccount(workspace_id=1, email=EMAIL, display_name="Client", password_hash="x",
                        role="viewer", company_name="c", visible_modules=[], is_active=True))
    s.commit()
    yield s
    s.close()


def _app(db):
    app = FastAPI()

    @app.get("/staff")
    def staff(u=Depends(get_current_active_user)):
        return {"role": u.role}

    @app.get("/staff-or-key")
    def staff_or_key(u=Depends(get_current_user_or_api_key)):
        return {"role": u.role}

    @app.get("/client")
    def client(c=Depends(get_current_client)):
        return {"email": c.email}

    app.dependency_overrides[get_db] = lambda: db
    return app


def _get(db, path, token):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app(db)), base_url="http://t") as c:
            return await c.get(path, headers={"Authorization": f"Bearer {token}"})
    return asyncio.run(go())


def _client_token():
    return AuthService.create_access_token(
        data={"sub": EMAIL, "role": "client", "typ": "client", "id": 1, "workspace_id": 1})


def test_client_token_rejected_on_staff_routes(db):
    tok = _client_token()
    assert _get(db, "/staff", tok).status_code == 401
    assert _get(db, "/staff-or-key", tok).status_code == 401


def test_legacy_client_token_without_typ_is_rejected(db):
    tok = AuthService.create_access_token(data={"sub": EMAIL, "role": "client", "id": 1})
    assert _get(db, "/staff", tok).status_code == 401
    assert _get(db, "/staff-or-key", tok).status_code == 401


def test_client_token_still_works_on_client_routes(db):
    r = _get(db, "/client", _client_token())
    assert r.status_code == 200 and r.json()["email"] == EMAIL


def test_staff_token_still_works(db):
    tok = AuthService.create_access_token(data={"sub": EMAIL, "role": "superadmin", "id": 1})
    assert _get(db, "/staff", tok).json() == {"role": "superadmin"}
    assert _get(db, "/client", tok).status_code == 401


def test_cannot_create_client_with_staff_email(db):
    res = asyncio.run(ClientWorkspaceService.create_client(
        1, "BOSS@example.test", "x", "viewer", "c", [], db))
    assert "error" in res
