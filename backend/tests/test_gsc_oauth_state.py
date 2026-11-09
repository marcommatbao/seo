"""OAuth Google (Audit C03 + SaaS Phase 3).

Callback công khai (Google gọi) chỉ nhận state do CHÍNH máy chủ phát, dùng một lần,
lấy user/khách/website từ bản ghi state — không bao giờ từ query string. id_token
phải đúng nonce. Kết nối thuộc một khách; website chỉ gắn được kết nối cùng khách.
"""
import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.infrastructure as infra
from app.integrations import google_connection as gc
from app.middleware.auth_middleware import get_current_active_user, get_current_user_or_api_key, get_db
from app.models.account import DEFAULT_PLANS, Account, Plan
from app.models.auth import User
from app.models.database import Base
from app.models.google_connection import GoogleConnection
from app.models.workspace import Workspace

ACC_A, ACC_B = 2, 3


class _FakeRedis(dict):
    def setex(self, k, ttl, v):
        self[k] = v.encode() if isinstance(v, str) else v

    def get(self, k):
        return dict.get(self, k)

    def delete(self, k):
        self.pop(k, None)

    def set(self, k, v, nx=False, ex=None):
        if nx and k in self:
            return False
        self[k] = v
        return True


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import app.models.database as database
    from app.config import get_settings
    engine = create_engine(f"sqlite:///{tmp_path}/g.db")
    Base.metadata.create_all(bind=engine, tables=[Plan.__table__, Account.__table__, Workspace.__table__,
                                                  User.__table__, GoogleConnection.__table__])
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    s = Session()
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.add_all([Account(id=1, name="MB", slug="mb", status="active", plan_code="internal"),
               Account(id=ACC_A, name="A", slug="a", status="active", plan_code="starter"),
               Account(id=ACC_B, name="B", slug="b", status="active", plan_code="starter")])
    s.add_all([Workspace(id=1, account_id=ACC_A, name="A", site_url="https://a.example"),
               Workspace(id=3, account_id=ACC_B, name="B", site_url="https://b.example")])
    s.add_all([User(id=10, email="ed@example.com", display_name="ed", password_hash="x", role="editor",
                    account_id=ACC_A, workspace_ids=[1], is_active=True),
               User(id=11, email="other@example.com", display_name="o", password_hash="x", role="editor",
                    account_id=ACC_B, workspace_ids=[3], is_active=True)])
    s.commit()
    r = _FakeRedis()
    monkeypatch.setattr(infra, "get_redis", lambda: r)
    object.__setattr__(get_settings(), "GSC_CLIENT_ID", "cid.apps.googleusercontent.com")
    object.__setattr__(get_settings(), "GSC_CLIENT_SECRET", "csecret")
    exchanges = []

    async def fake_exchange(code, verifier):
        exchanges.append((code, verifier))
        return {"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "id_token": "IDT",
                "scope": f"openid {gc.SCOPE_GSC} {gc.SCOPE_GA4}"}
    monkeypatch.setattr(gc, "exchange_code", fake_exchange)
    flags = {}

    def fake_verify(token, nonce):
        if flags.get("bad_nonce"):
            raise ValueError("id_token nonce không khớp")
        return {"sub": "google-sub-1", "email": "chu@a.example", "name": "Chủ A"}
    monkeypatch.setattr(gc, "verify_id_token", fake_verify)

    async def no_sites(token):
        return []
    monkeypatch.setattr(gc, "list_gsc_sites", no_sites)
    yield SimpleNamespace(redis=r, Session=Session, db=s, exchanges=exchanges, flags=flags)
    s.close()


ED = SimpleNamespace(id=10, role="editor", account_id=ACC_A, workspace_ids=[1], is_active=True)
OTHER = SimpleNamespace(id=11, role="editor", account_id=ACC_B, workspace_ids=[3], is_active=True)


def _app(user, db):
    import sys
    import app.api.routes.gsc_command_center as gsc
    from app.api.routes import google_oauth
    app = FastAPI()
    app.include_router(gsc.router, prefix="/g")
    app.include_router(gsc.public_router, prefix="/g")
    app.include_router(google_oauth.router, prefix="/google")
    app.dependency_overrides[get_current_active_user] = lambda: user
    app.dependency_overrides[get_current_user_or_api_key] = lambda: user
    app.dependency_overrides[get_db] = lambda: db
    for name, mod in list(sys.modules.items()):
        if name.startswith("app.api.routes.") and callable(getattr(mod, "get_db", None)):
            app.dependency_overrides[mod.get_db] = lambda: db
    return app


def _req(app, method, path, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.request(method, path, **kw)
    return asyncio.run(go())


def _start(env, user=ED, ws=1):
    r = _req(_app(user, env.db), "GET", f"/g/oauth/authorize?workspace_id={ws}")
    assert r.status_code == 200, r.text
    env.cookie = r.cookies.get("genseo_goauth")   # trình duyệt đã bấm "Kết nối"
    assert env.cookie
    return r.json()["state"]


def _cb(env, query, user=ED, cookie=True):
    """Callback từ Google, trên CÙNG trình duyệt (gửi kèm cookie gắn luồng) nếu cookie=True."""
    kw = {"cookies": {"genseo_goauth": env.cookie}} if cookie and getattr(env, "cookie", None) else {}
    return _req(_app(user, env.db), "GET", f"/g/oauth/callback?{query}", **kw)


def test_forged_state_is_rejected(env):
    r = _req(_app(ED, env.db), "GET", "/g/oauth/callback?code=attacker-code&state=2")
    assert r.status_code in (302, 307) and "reason=invalid_state" in r.headers["location"]
    assert env.exchanges == []


def test_authorize_issues_random_state_bound_to_user_and_workspace(env):
    r = _req(_app(ED, env.db), "GET", "/g/oauth/authorize?workspace_id=1")
    body = r.json()
    rec = json.loads(env.redis[f"oauth_flow:{body['state']}"])
    assert rec["user_id"] == 10 and rec["workspace_id"] == 1 and rec["account_id"] == ACC_A
    assert len(body["state"]) >= 32 and rec["code_verifier"] and rec["nonce"]
    assert "code_challenge_method=S256" in body["auth_url"] and "nonce=" in body["auth_url"]
    scopes = body["auth_url"].split("scope=")[1].split("&")[0]
    assert "webmasters.readonly" in scopes and "analytics.readonly" in scopes
    assert "auth%2Fwebmasters+" not in scopes and not scopes.endswith("auth%2Fwebmasters")  # không xin quyền ghi


def test_valid_state_saves_connection_once_and_binds_workspace(env):
    state = _start(env)
    r = _cb(env, f"code=c1&state={state}")
    assert "google=connected" in r.headers["location"]
    conn = env.db.query(GoogleConnection).one()
    assert conn.account_id == ACC_A and conn.google_email == "chu@a.example" and conn.refresh_token == "RT"
    env.db.expire_all()
    assert env.db.get(Workspace, 1).google_connection_id == conn.id
    r = _cb(env, f"code=c2&state={state}")   # dùng lại state
    assert "reason=invalid_state" in r.headers["location"]
    assert len(env.exchanges) == 1


def test_state_of_user_who_lost_access_is_rejected(env):
    state = _start(env)
    env.db.query(User).filter(User.id == 10).update({"workspace_ids": [3]})
    env.db.commit()
    r = _cb(env, f"code=c&state={state}")
    assert "reason=invalid_state" in r.headers["location"]
    assert env.exchanges == []


def test_bad_id_token_nonce_rejected(env):
    state = _start(env)
    env.flags["bad_nonce"] = True
    r = _cb(env, f"code=c&state={state}")
    assert "reason=exchange_failed" in r.headers["location"]
    assert env.db.query(GoogleConnection).count() == 0


def test_user_denied_consent(env):
    state = _start(env)
    r = _cb(env, f"error=access_denied&state={state}")
    assert "reason=access_denied" in r.headers["location"]


def test_return_to_cannot_redirect_offsite():
    from app.api.routes.google_oauth import _safe_return_to
    for bad in ("https://evil.example/x", "//evil.example", "/\\evil.example", "javascript:alert(1)"):
        assert _safe_return_to(bad) == "/settings/google"
    assert _safe_return_to("/workspaces/1") == "/workspaces/1"


def test_connections_scoped_to_account_and_binding_cross_tenant_rejected(env):
    state = _start(env)
    _cb(env, f"code=c&state={state}")
    conn_id = env.db.query(GoogleConnection).one().id
    r = _req(_app(OTHER, env.db), "GET", "/google/connections")
    assert r.json()["connections"] == []
    r = _req(_app(OTHER, env.db), "PUT", "/google/workspaces/3", json={"connection_id": conn_id})
    assert r.status_code == 404           # khách B không gắn được kết nối của khách A
    r = _req(_app(OTHER, env.db), "GET", f"/google/connections/{conn_id}/gsc-sites")
    assert r.status_code == 404
    r = _req(_app(ED, env.db), "GET", "/google/connections")
    c = r.json()["connections"][0]
    assert c["has_gsc"] and c["has_ga4"] and '"RT"' not in r.text and '"AT"' not in r.text


def test_load_credentials_only_from_same_account_connection(env, monkeypatch):
    from app.integrations import gsc_client
    conn = GoogleConnection(account_id=ACC_B, google_sub="x", refresh_token="R", access_token="A",
                            granted_scopes=[gc.SCOPE_GSC], status="active")
    env.db.add(conn)
    env.db.commit()
    env.db.query(Workspace).filter(Workspace.id == 1).update({"google_connection_id": conn.id})  # ws của A
    env.db.commit()
    called = []
    monkeypatch.setattr(gc, "get_credentials", lambda cid, db=None: called.append(cid) or "CREDS")
    import app.core.key_manager as km
    monkeypatch.setattr(km.key_manager, "load_token", lambda ws: None)
    assert gsc_client.load_credentials(1) is None and called == []   # kết nối khác khách → bỏ qua
    env.db.query(Workspace).filter(Workspace.id == 3).update({"google_connection_id": conn.id})  # đúng khách
    env.db.commit()
    assert gsc_client.load_credentials(3) == "CREDS"


def test_refresh_failure_marks_needs_reauth(env, monkeypatch):
    from datetime import datetime
    from google.auth.exceptions import RefreshError
    from google.oauth2.credentials import Credentials
    conn = GoogleConnection(account_id=ACC_A, google_sub="s", refresh_token="R", access_token="old",
                            access_token_expires_at=datetime(2000, 1, 1), granted_scopes=[gc.SCOPE_GSC],
                            status="active")
    env.db.add(conn)
    env.db.commit()

    def boom(self, request):
        raise RefreshError("invalid_grant")
    monkeypatch.setattr(Credentials, "refresh", boom)
    with pytest.raises(gc.GoogleReauthRequired):
        gc.get_credentials(conn.id)
    env.db.expire_all()
    assert env.db.get(GoogleConnection, conn.id).status == "needs_reauth"


def test_ga4_uses_oauth_connection_and_requires_scope(env, monkeypatch):
    from app.services import ga4_service
    conn = GoogleConnection(account_id=ACC_A, google_sub="g", refresh_token="R", access_token="A",
                            granted_scopes=[gc.SCOPE_GSC], status="active")   # CHƯA có quyền GA4
    env.db.add(conn)
    env.db.commit()
    ws = SimpleNamespace(id=1, account_id=ACC_A, google_connection_id=conn.id, ga4_property_id="123",
                         ga4_credentials_json=None)
    with pytest.raises(ValueError, match="Google Analytics"):
        ga4_service.get_ga4_client(ws)
    conn.granted_scopes = [gc.SCOPE_GSC, gc.SCOPE_GA4]
    env.db.commit()
    monkeypatch.setattr(gc, "get_credentials", lambda cid, db=None: "OAUTH-CREDS")
    import google.analytics.data_v1beta as ga
    monkeypatch.setattr(ga, "BetaAnalyticsDataClient", lambda credentials: ("CLIENT", credentials))
    client, prop = ga4_service.get_ga4_client(ws)
    assert client == ("CLIENT", "OAUTH-CREDS") and prop == "123"
    other = SimpleNamespace(id=3, account_id=ACC_B, google_connection_id=conn.id, ga4_property_id="9",
                            ga4_credentials_json=None)
    with pytest.raises(ValueError, match="không thuộc"):
        ga4_service.get_ga4_client(other)       # kết nối của khách A không dùng cho website khách B


def test_file_tokens_migrate_to_connections(env, tmp_path, monkeypatch):
    import app.core.key_manager as km
    import app.main as main
    monkeypatch.setattr(km, "_get_token_dir", lambda: tmp_path)
    (tmp_path / "gsc_token_ws1.json").write_text(json.dumps(
        {"token": "OLD-AT", "refresh_token": "OLD-RT", "scopes": [gc.SCOPE_GSC]}))
    m = km.KeyManager()
    m._cipher = None
    monkeypatch.setattr(km, "key_manager", m)
    main._migrate_gsc_file_tokens()
    main._migrate_gsc_file_tokens()           # lần 2: không tạo trùng
    env.db.expire_all()
    conns = env.db.query(GoogleConnection).all()
    assert len(conns) == 1 and conns[0].account_id == ACC_A and conns[0].refresh_token == "OLD-RT"
    assert env.db.get(Workspace, 1).google_connection_id == conns[0].id
    assert not (tmp_path / "gsc_token_ws1.json").exists()
    assert not list(tmp_path.glob("gsc_token_ws1*"))   # refresh token không còn nằm trong file


def test_ga4_reuse_existing_only_within_same_account(env):
    from app.services.ga4_service import ga4_service
    env.db.query(Workspace).filter(Workspace.id == 3).update({"ga4_credentials_json": '{"sa":"B"}'})
    env.db.commit()
    r = asyncio.run(ga4_service.connect_ga4(workspace_id=1, ga4_property_id="1",
                                            credentials_json="__reuse_existing__"))
    assert r["success"] is False      # chỉ website khác khách có SA → không được chép
    env.db.expire_all()
    assert env.db.get(Workspace, 1).ga4_credentials_json in (None, "")


def test_url_inspection_uses_customer_oauth_not_platform_sa(env, monkeypatch):
    """Website có kết nối Google → URL Inspection dùng token OAuth của khách."""
    from app.services.index_manager import IndexManager
    from app.integrations import gsc_client
    conn = GoogleConnection(account_id=ACC_A, google_sub="u", refresh_token="R", access_token="CUST-TOKEN",
                            granted_scopes=[gc.SCOPE_GSC], status="active")
    env.db.add(conn)
    env.db.commit()
    env.db.query(Workspace).filter(Workspace.id == 1).update({"google_connection_id": conn.id})
    env.db.commit()
    monkeypatch.setattr(gsc_client, "load_credentials", lambda ws: SimpleNamespace(token="CUST-TOKEN"))

    async def sa_token(self):
        return "MATBAO-SA-TOKEN"
    monkeypatch.setattr(IndexManager, "_get_google_access_token_searchconsole", sa_token)
    m = IndexManager()
    assert asyncio.run(m._access_token_for(1)) == "CUST-TOKEN"
    assert m.can_inspect(1)
    # website của khách B chưa kết nối → KHÔNG rơi về service account Mắt Bão
    assert asyncio.run(m._access_token_for(3)) is None


# ── Vá phát hiện review độc lập Phase 3 ─────────────────────────────────

def test_callback_from_another_browser_is_rejected(env):
    """Kẻ xấu bắt đầu luồng rồi gửi auth_url cho nạn nhân: trình duyệt nạn nhân không có
    cookie gắn luồng → không nối tài khoản Google của nạn nhân vào tài khoản kẻ xấu."""
    state = _start(env)
    r = _cb(env, f"code=c&state={state}", cookie=False)
    assert "reason=browser_mismatch" in r.headers["location"]
    assert env.exchanges == [] and env.db.query(GoogleConnection).count() == 0
    state = _start(env)
    env.cookie = "cookie-cua-trinh-duyet-khac"
    r = _cb(env, f"code=c&state={state}")
    assert "reason=browser_mismatch" in r.headers["location"]


def test_write_scope_never_stored_or_requested(env, monkeypatch):
    async def exchange_with_old_write_scope(code, verifier):
        return {"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "id_token": "IDT",
                "scope": f"openid {gc.SCOPE_GSC} https://www.googleapis.com/auth/webmasters"}
    monkeypatch.setattr(gc, "exchange_code", exchange_with_old_write_scope)
    state = _start(env)
    _cb(env, f"code=c&state={state}")
    conn = env.db.query(GoogleConnection).one()
    assert "https://www.googleapis.com/auth/webmasters" not in conn.granted_scopes
    assert "include_granted_scopes" not in gc.build_auth_url("s", "v" * 50, "n")


def test_transient_refresh_error_does_not_force_reconnect(env, monkeypatch):
    from datetime import datetime
    from google.auth.exceptions import RefreshError
    from google.oauth2.credentials import Credentials
    conn = GoogleConnection(account_id=ACC_A, google_sub="t", refresh_token="R", access_token="old",
                            access_token_expires_at=datetime(2000, 1, 1), granted_scopes=[gc.SCOPE_GSC],
                            status="active")
    env.db.add(conn)
    env.db.commit()

    def temporary(self, request):
        raise RefreshError("('internal_failure: Backend Error', {'error': 'internal_failure'})")
    monkeypatch.setattr(Credentials, "refresh", temporary)
    with pytest.raises(gc.GoogleTemporarilyUnavailable):
        gc.get_credentials(conn.id)
    env.db.expire_all()
    assert env.db.get(GoogleConnection, conn.id).status == "active"


def test_revoke_keeps_token_when_google_did_not_confirm(env, monkeypatch):
    conn = GoogleConnection(account_id=ACC_A, google_sub="r", refresh_token="R", access_token="A",
                            granted_scopes=[gc.SCOPE_GSC], status="active")
    env.db.add(conn)
    env.db.commit()

    async def google_down(self, url, data=None, **kw):
        return httpx.Response(503, text="unavailable", request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx.AsyncClient, "post", google_down)
    with pytest.raises(gc.GoogleTemporarilyUnavailable):
        asyncio.run(gc.revoke(env.db, conn))
    env.db.expire_all()
    row = env.db.get(GoogleConnection, conn.id)
    assert row.status == "active" and row.refresh_token == "R"


def test_customer_workspace_without_connection_never_uses_platform_sa(env, monkeypatch):
    from app.services.index_manager import IndexManager

    async def sa_token(self):
        return "MATBAO-SA-TOKEN"
    monkeypatch.setattr(IndexManager, "_get_google_access_token_searchconsole", sa_token)
    monkeypatch.setattr(IndexManager, "has_service_account", lambda self: True)
    import app.core.credentials as cred
    cred._ctx.set(None)                       # job nền: KHÔNG có ngữ cảnh khách
    m = IndexManager()
    assert asyncio.run(m._access_token_for(3)) is None and not m.can_inspect(3)   # ws khách B


def test_viewer_cannot_list_properties(env):
    state = _start(env)
    _cb(env, f"code=c&state={state}")
    cid = env.db.query(GoogleConnection).one().id
    viewer = SimpleNamespace(id=12, role="viewer", account_id=ACC_A, workspace_ids=[1], is_active=True)
    r = _req(_app(viewer, env.db), "GET", f"/google/connections/{cid}/gsc-sites")
    assert r.status_code == 403
