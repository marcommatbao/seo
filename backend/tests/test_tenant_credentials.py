"""SaaS Phase 2 — khoá API theo khách.

Khách không bao giờ được dùng khoá của Mắt Bão; khoá của khách A không bao giờ
lọt sang khách B; khoá không bao giờ bị trả ra API.
"""
import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core import credentials as cred
from app.middleware.auth_middleware import get_current_active_user, get_current_user_or_api_key, get_db
from app.models.account import DEFAULT_PLANS, Account, Plan
from app.models.database import Base
from app.models.tenant_credential import TenantCredential

ACC_A, ACC_B = 2, 3
ENV_GEMINI = "ENV-MATBAO-GEMINI-KEY-000000"
A_GEMINI = "AIza-CUSTOMER-A-000000000001"


def _u(id, role, account_id):
    return SimpleNamespace(id=id, email=f"u{id}@example.com", role=role, account_id=account_id,
                           workspace_ids=[], is_active=True, mfa_enabled=False, _session_amr=())


ADMIN_A, ADMIN_B, SUPER = _u(1, "admin", ACC_A), _u(2, "admin", ACC_B), _u(3, "superadmin", None)
INTERNAL_ADMIN = SimpleNamespace(id=4, email="i@example.com", role="admin", account_id=1, workspace_ids=[],
                                 is_active=True, mfa_enabled=True, _session_amr=("pwd", "otp"))


@pytest.fixture()
def db(tmp_path, monkeypatch):
    import app.models.database as database
    from app.config import get_settings
    engine = create_engine(f"sqlite:///{tmp_path}/cred.db")
    Base.metadata.create_all(engine, tables=[Plan.__table__, Account.__table__, TenantCredential.__table__])
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    s = Session()
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.add_all([Account(id=1, name="MB", slug="mb", status="active", plan_code="internal", allow_env_fallback=True),
               Account(id=ACC_A, name="A", slug="a", status="active", plan_code="starter"),
               Account(id=ACC_B, name="B", slug="b", status="active", plan_code="starter")])
    s.add(TenantCredential(account_id=ACC_A, provider="gemini", secret=A_GEMINI,
                           fingerprint=cred.fingerprint(A_GEMINI), status="valid"))
    s.add(TenantCredential(account_id=ACC_A, provider="dataforseo",
                           secret=json.dumps({"login": "a@x", "password": "A-DFS-PASSWORD"}),
                           fingerprint="x", status="valid"))
    s.commit()
    # Khoá env của Mắt Bão (đọc qua Settings như production)
    monkeypatch.setattr(type(get_settings()), "model_fields", type(get_settings()).model_fields)
    object.__setattr__(get_settings(), "GEMINI_API_KEY", ENV_GEMINI)
    object.__setattr__(get_settings(), "DATAFORSEO_LOGIN", "matbao@x")
    object.__setattr__(get_settings(), "DATAFORSEO_PASSWORD", "MATBAO-DFS-PASSWORD")
    object.__setattr__(get_settings(), "TELEGRAM_BOT_TOKEN", "MATBAO-OPS-BOT")
    yield s
    cred._ctx.set(None)
    s.close()


def _as(user):
    cred.set_tenant_context(user)


# ── resolve_field ───────────────────────────────────────────────────────

def test_no_context_uses_platform_key(db):
    from app.config import get_settings
    cred._ctx.set(None)
    assert get_settings().GEMINI_API_KEY == ENV_GEMINI


def test_customer_uses_own_key(db):
    from app.config import get_settings
    _as(ADMIN_A)
    assert get_settings().GEMINI_API_KEY == A_GEMINI
    assert get_settings().DATAFORSEO_PASSWORD == "A-DFS-PASSWORD"


def test_customer_without_key_never_gets_platform_key(db):
    from app.config import get_settings
    _as(ADMIN_B)
    assert get_settings().GEMINI_API_KEY is None
    assert get_settings().DATAFORSEO_LOGIN is None
    assert get_settings().TELEGRAM_BOT_TOKEN is None       # kênh ops Mắt Bão


def test_internal_account_falls_back_to_platform_key(db):
    from app.config import get_settings
    _as(INTERNAL_ADMIN)
    assert get_settings().GEMINI_API_KEY == ENV_GEMINI


def test_settings_captured_at_import_follow_tenant(db):
    """Nhiều module giữ `settings = get_settings()` từ lúc import — vẫn phải theo khách."""
    from app.config import get_settings
    captured = get_settings()
    _as(ADMIN_B)
    assert captured.GEMINI_API_KEY is None
    _as(ADMIN_A)
    assert captured.GEMINI_API_KEY == A_GEMINI


def test_credential_store_error_fails_closed(db, monkeypatch):
    from app.config import get_settings
    import app.models.database as database

    def boom():
        raise RuntimeError("DB down")
    monkeypatch.setattr(database, "SessionLocal", boom)
    _as(ADMIN_B)
    assert get_settings().GEMINI_API_KEY is None   # KHÔNG rơi về khoá Mắt Bão


def test_dataforseo_singleton_reads_per_tenant(db):
    from app.services.dataforseo_service import dataforseo_service
    _as(ADMIN_A)
    assert dataforseo_service.password == "A-DFS-PASSWORD"
    _as(ADMIN_B)
    assert not dataforseo_service._configured


def test_gemini_client_per_key(db):
    from app.core.gemini import GeminiNotConfigured, gemini_client
    c1, c2 = gemini_client("KEY-ONE-0000000000"), gemini_client("KEY-TWO-0000000000")
    assert c1 is not c2 and gemini_client("KEY-ONE-0000000000") is c1
    with pytest.raises(GeminiNotConfigured):
        gemini_client(None)


def test_singleton_services_do_not_reuse_first_tenant_client(db):
    """Service singleton trước đây giữ client của khách gọi ĐẦU TIÊN."""
    from app.services.ai_engine import _engine
    _as(ADMIN_A)
    first = _engine._ensure_client()
    _as(INTERNAL_ADMIN)
    second = _engine._ensure_client()
    assert first is not second


def test_circuit_breaker_scoped_per_customer_key(db, monkeypatch):
    import app.infrastructure.circuit_breaker as cb_mod
    monkeypatch.setattr(cb_mod, "get_redis", lambda: None)
    _as(ADMIN_A)
    a = cb_mod.CircuitBreaker.for_api("gemini")
    cred._ctx.set(None)
    platform = cb_mod.CircuitBreaker.for_api("gemini")
    assert a._state_key != platform._state_key
    assert platform._state_key == "circuit:gemini:state"   # dashboard Health giữ nguyên


# ── API /account/credentials ────────────────────────────────────────────

def _app(user, db_session):
    from app.api.routes import account_credentials
    app = FastAPI()
    app.include_router(account_credentials.router, prefix="/c")
    app.dependency_overrides[get_current_active_user] = lambda: user
    app.dependency_overrides[get_current_user_or_api_key] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session
    return app


def _req(app, method, path, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.request(method, path, **kw)
    return asyncio.run(go())


def test_list_never_returns_secret_and_is_scoped(db):
    r = _req(_app(ADMIN_A, db), "GET", "/c")
    assert r.status_code == 200
    assert A_GEMINI not in r.text and "A-DFS-PASSWORD" not in r.text and ENV_GEMINI not in r.text
    g = next(p for p in r.json()["providers"] if p["provider"] == "gemini")
    assert g["configured"] and g["fingerprint"].startswith(A_GEMINI[-4:])
    r = _req(_app(ADMIN_B, db), "GET", "/c")
    g = next(p for p in r.json()["providers"] if p["provider"] == "gemini")
    assert not g["configured"] and g["source"] is None   # B không thấy khoá của A


def test_set_valid_key_stores_encrypted_and_hides_it(db, monkeypatch):
    from app.api.routes import account_credentials

    async def ok(provider, secret):
        return "valid", None
    monkeypatch.setattr(account_credentials, "_verify", ok)
    r = _req(_app(ADMIN_B, db), "PUT", "/c/gemini", json={"secret": "AIza-CUSTOMER-B-000000000002"})
    assert r.status_code == 200, r.text
    assert "AIza-CUSTOMER-B" not in r.text
    row = db.query(TenantCredential).filter_by(account_id=ACC_B, provider="gemini").one()
    assert row.secret == "AIza-CUSTOMER-B-000000000002" and row.status == "valid"


def test_rejected_key_is_not_saved(db, monkeypatch):
    from app.api.routes import account_credentials

    async def bad(provider, secret):
        return "invalid", "Khoá bị từ chối (HTTP 400)"
    monkeypatch.setattr(account_credentials, "_verify", bad)
    r = _req(_app(ADMIN_B, db), "PUT", "/c/gemini", json={"secret": "AIza-WRONG-000000000"})
    assert r.status_code == 400
    assert db.query(TenantCredential).filter_by(account_id=ACC_B).count() == 0


def test_delete_only_own_account(db):
    r = _req(_app(ADMIN_B, db), "DELETE", "/c/gemini")
    assert r.status_code == 200 and r.json()["removed"] is False
    assert db.query(TenantCredential).filter_by(account_id=ACC_A, provider="gemini").count() == 1


def test_pair_provider_requires_both_parts(db):
    r = _req(_app(ADMIN_B, db), "PUT", "/c/dataforseo", json={"login": "b@x"})
    assert r.status_code == 400


# ── Tích hợp: ngữ cảnh khách đi qua chuỗi xác thực THẬT tới route sync + async ──

def test_context_propagates_through_real_auth_to_sync_and_async_routes(db, monkeypatch):
    """get_current_user (async) đặt contextvar; route SYNC chạy trong threadpool phải
    thấy đúng khoá của khách — nếu không, mọi route sync âm thầm dùng khoá Mắt Bão."""
    from fastapi import Depends
    from app.config import get_settings
    from app.middleware.auth_middleware import get_current_active_user as real_dep
    from app.models.auth import User
    from app.services.auth_service import AuthService
    import app.services.auth_service as auth_service

    Base.metadata.create_all(db.get_bind(), tables=[User.__table__])
    for uid, acc in ((11, ACC_A), (12, ACC_B)):
        db.add(User(id=uid, email=f"p{uid}@example.com", display_name="p", password_hash="x",
                    role="editor", account_id=acc, workspace_ids=[1], is_active=True))
    db.commit()
    monkeypatch.setattr(auth_service, "is_token_revoked", lambda jti: False)

    app = FastAPI()
    app.dependency_overrides[get_db] = lambda: db

    @app.get("/sync")
    def sync_route(u=Depends(real_dep)):
        return {"k": get_settings().GEMINI_API_KEY}

    @app.get("/async")
    async def async_route(u=Depends(real_dep)):
        return {"k": get_settings().GEMINI_API_KEY}

    def token_for(uid):
        u = db.query(User).filter(User.id == uid).one()
        return AuthService.create_staff_token(u, amr=["pwd"])  # đúng loại token mà /auth/login cấp

    for uid, expect in ((11, A_GEMINI), (12, None)):
        h = {"Authorization": f"Bearer {token_for(uid)}"}
        for path in ("/sync", "/async"):
            r = _req(app, "GET", path, headers=h)
            assert r.status_code == 200, (path, r.text)
            assert r.json()["k"] == expect, (uid, path, r.json())


def test_celery_task_with_workspace_runs_in_owner_tenant(db, monkeypatch):
    """Task Celery nhận workspace_id dùng khoá của khách sở hữu website đó."""
    from app.config import get_settings
    from app.models.workspace import Workspace
    import app.tasks as tasks

    Base.metadata.create_all(db.get_bind(), tables=[Workspace.__table__])
    db.add_all([Workspace(id=50, account_id=ACC_A, name="A", site_url="https://a.example"),
                Workspace(id=60, account_id=ACC_B, name="B", site_url="https://b.example")])
    db.commit()
    seen = {}

    def fake_task(self, workspace_id: int, keyword: str = ""):
        seen[workspace_id] = get_settings().GEMINI_API_KEY
    wrapped = tasks._with_tenant_scope(fake_task)
    cred._ctx.set(None)
    wrapped(None, 50, keyword="x")
    wrapped(None, workspace_id=60)
    assert seen == {50: A_GEMINI, 60: None}       # B không có khoá → không dùng khoá Mắt Bão
    assert cred._ctx.get() is None                 # ngữ cảnh được trả lại sau task


# ── Vá phát hiện review độc lập Phase 2 ─────────────────────────────────

def test_sdk_env_fallback_is_removed(db):
    """google-genai / openai TỰ đọc GEMINI_API_KEY/OPENAI_API_KEY trong env khi nhận khoá
    rỗng → sau khi Settings nạp, các biến này phải biến khỏi os.environ."""
    import os
    from app.config import _SDK_FALLBACK_ENV, get_settings
    get_settings()
    for name in _SDK_FALLBACK_ENV:
        assert name not in os.environ, name


def test_sdk_client_with_empty_key_does_not_pick_up_platform_key(db, monkeypatch):
    from app.config import _scrub_sdk_fallback_env
    from google import genai
    monkeypatch.setenv("GEMINI_API_KEY", "PLATFORM-KEY-SHOULD-NOT-LEAK")
    _scrub_sdk_fallback_env()
    with pytest.raises(Exception):
        genai.Client(api_key=None)   # không còn khoá nào để SDK tự lấy


def test_scoped_field_sets_stay_in_sync():
    from app.config import _TENANT_SCOPED_FIELDS
    assert _TENANT_SCOPED_FIELDS == cred.TENANT_SCOPED_FIELDS


def test_matbao_search_is_platform_only(db):
    from app.config import get_settings
    object.__setattr__(get_settings(), "MATBAO_SEARCH_ENABLED", True)
    _as(ADMIN_B)
    assert not get_settings().MATBAO_SEARCH_ENABLED
    _as(INTERNAL_ADMIN)
    assert get_settings().MATBAO_SEARCH_ENABLED


def test_deleted_workspace_scope_never_uses_platform_key(db):
    from app.config import get_settings
    from app.models.workspace import Workspace
    Base.metadata.create_all(db.get_bind(), tables=[Workspace.__table__])
    with cred.tenant_scope(workspace_id=999):   # không tồn tại
        assert get_settings().GEMINI_API_KEY is None


def test_platform_service_account_hidden_from_customers(db, monkeypatch):
    import app.services.index_manager as im
    monkeypatch.setattr(im, "_cached_service_account", {"client_email": "mb@matbao"})
    _as(ADMIN_B)
    assert im.IndexManager._get_service_account() is None
    _as(INTERNAL_ADMIN)
    assert im.IndexManager._get_service_account() is not None


def test_celery_task_by_article_runs_in_owner_tenant(db):
    from app.config import get_settings
    from app.models.workspace import Workspace
    from app.models.article import Article
    import app.main  # noqa: F401  nạp đủ model cho khoá ngoại
    import app.tasks as tasks
    Base.metadata.create_all(db.get_bind(), tables=[Workspace.__table__, Article.__table__])
    db.add(Workspace(id=70, account_id=ACC_A, name="A", site_url="https://a2.example"))
    db.commit()
    db.add(Article(id="art-1", workspace_id=70, title="t", status="draft"))
    db.commit()
    seen = []

    def fake(self, article_id: str):
        seen.append(get_settings().GEMINI_API_KEY)
    w = tasks._with_tenant_scope(fake)
    cred._ctx.set(None)
    w(None, "art-1")
    w(None, "khong-ton-tai")
    assert seen == [A_GEMINI, None]


def test_fingerprint_hides_short_secret_tail():
    fp = cred.fingerprint("short-pass")
    assert "pass" not in fp
    long_fp = cred.fingerprint("AIza" + "x" * 30 + "ab12")
    assert long_fp.startswith("ab12")


RETIRED_PROVIDERS = ("originality", "gptzero", "copyleaks")


def test_configurable_catalog_keeps_remaining_providers_unchanged(db):
    expected = {p: spec for p, spec in cred.PROVIDERS.items() if p not in RETIRED_PROVIDERS}
    assert cred.CONFIGURABLE_PROVIDERS == expected
    response = _req(_app(ADMIN_A, db), "GET", "/c")
    assert response.status_code == 200
    assert [p["provider"] for p in response.json()["providers"]] == list(expected)


@pytest.mark.parametrize("provider", RETIRED_PROVIDERS)
def test_retired_provider_rejected_without_touching_legacy_credentials(db, monkeypatch, provider):
    from app.api.routes import account_credentials

    async def unexpected_verify(*args):
        pytest.fail("Retired provider must not make external verification calls")

    monkeypatch.setattr(account_credentials, "_verify", unexpected_verify)
    secret = json.dumps({"email": "legacy@example.test", "key": "legacy-key-1234567890"}) if provider == "copyleaks" else "legacy-key-1234567890"
    db.add(TenantCredential(account_id=ACC_A, provider=provider, secret=secret,
                           fingerprint=cred.fingerprint(secret), status="valid"))
    db.commit()
    app = _app(ADMIN_A, db)
    response = _req(app, "GET", "/c")
    assert provider not in [p["provider"] for p in response.json()["providers"]]
    assert secret not in response.text
    for method, suffix, kwargs in (("PUT", "", {"json": {"secret": "replacement-key-12345"}}),
                                   ("POST", "/verify", {}), ("DELETE", "", {})):
        response = _req(app, method, f"/c/{provider}{suffix}", **kwargs)
        assert response.status_code == 404, response.text
    assert db.query(TenantCredential).filter_by(account_id=ACC_A, provider=provider).one().secret == secret


@pytest.mark.parametrize("provider", RETIRED_PROVIDERS)
def test_legacy_provider_fields_remain_tenant_isolated(db, monkeypatch, provider):
    from app.config import get_settings
    settings = get_settings()
    fields = cred.PROVIDERS[provider]["fields"]
    values = {name: f"tenant-secret-{name}" for name in fields}
    secret = json.dumps({part: values[name] for name, part in fields.items()}) if any(fields.values()) else next(iter(values.values()))
    db.add(TenantCredential(account_id=ACC_A, provider=provider, secret=secret,
                           fingerprint=cred.fingerprint(secret), status="valid"))
    db.commit()
    cred.invalidate_account(ACC_A)
    cred.invalidate_account(ACC_B)
    for name in fields:
        assert name in cred.TENANT_SCOPED_FIELDS
        monkeypatch.setattr(settings, name, f"platform-secret-{name}")
    _as(ADMIN_A)
    for name in fields:
        assert getattr(settings, name) == values[name]
    _as(ADMIN_B)
    for name in fields:
        assert getattr(settings, name) is None
