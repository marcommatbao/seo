"""GenSeo khi kết nối Google qua cổng chung (GOOGLE_AUTH_MODE=broker)."""
import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.account import DEFAULT_PLANS, Account, Plan
from app.models.database import Base

# Vector cố định — PHẢI trùng với connect/tests/test_connect.py
SIGN_VECTOR = ("bi-mat-thu", ("1700000000", "POST", "/token", "abc"), "KYlB4USVS4hIOvGkSNGQsO7g10Vf5Xf8EDgbf1KeOXU")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import app.main  # noqa: F401
    import app.models.database as database
    from app.config import get_settings
    engine = create_engine(f"sqlite:///{tmp_path}/g.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    s = Session()
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.commit()
    s.add(Account(id=1, name="MB", slug="mb", status="active", plan_code="internal", allow_env_fallback=True))
    s.commit()
    st = get_settings()
    for k, v in {"GOOGLE_AUTH_MODE": "broker", "CONNECT_URL": "https://connect.example",
                 "CONNECT_ID": "gc_test", "CONNECT_SECRET": "bi-mat-ban-cai",
                 "BACKEND_API_URL": "https://ban-cai.example", "GSC_CLIENT_ID": None, "GSC_CLIENT_SECRET": None}.items():
        monkeypatch.setattr(st, k, v, raising=False)

    class R(dict):
        def set(self, k, v, nx=False, ex=None, px=None):
            if nx and k in self:
                return False
            self[k] = v
            return True

        def get(self, k):
            return dict.get(self, k)

        def delete(self, k):
            self.pop(k, None)

        def eval(self, *a, **k):
            return 1
    import app.infrastructure as infra
    r = R()
    monkeypatch.setattr(infra, "get_redis", lambda: r)
    yield SimpleNamespace(db=s)
    s.close()


def test_signature_vector_matches_connect():
    from app.integrations.google_connection import _broker_sign
    secret, parts, expected = SIGN_VECTOR
    assert _broker_sign(secret, *parts) == expected


def test_auth_url_goes_to_broker_signed_without_client_secret(env):
    from app.integrations import google_connection as gc
    url = gc.build_auth_url("state-1", "verifier", "nonce")
    p = urlparse(url)
    assert f"{p.scheme}://{p.netloc}{p.path}" == "https://connect.example/authorize"
    q = {k: v[0] for k, v in parse_qs(p.query).items()}
    assert q["cid"] == "gc_test" and q["state"] == "state-1"
    assert q["return_url"] == "https://ban-cai.example/api/v1/gsc-command/oauth/callback"
    assert q["sig"] == gc._broker_sign("bi-mat-ban-cai", q["ts"], "authorize", "gc_test", "state-1", q["return_url"])
    assert "bi-mat-ban-cai" not in url and "client_secret" not in url


def test_handoff_creates_connection_without_refresh_token(env, monkeypatch):
    from app.integrations import google_connection as gc
    from app.models.google_connection import GoogleConnection
    sent = []

    def fake_post(path, body):
        sent.append((path, body))
        return 200, {"connection": "h-1", "sub": "g-1", "email": "a@b.vn", "name": "A",
                     "scopes": ["https://www.googleapis.com/auth/webmasters.readonly"],
                     "access_token": "AT1", "expires_in": 3599}
    monkeypatch.setattr(gc, "broker_post", fake_post)
    claims, tokens = asyncio.run(gc.broker_exchange("ho-1"))
    row = gc.upsert_connection(env.db, account_id=1, user_id=None, claims=claims, tokens=tokens)
    assert sent == [("/token", {"handoff": "ho-1"})]
    assert row.broker_connection_id == "h-1" and row.refresh_token is None and row.access_token == "AT1"
    assert row.has_scope(gc.SCOPE_GSC)

    # hết hạn → xin cổng (không cần client_secret)
    row.access_token_expires_at = gc._now() - timedelta(minutes=1)
    env.db.commit()
    monkeypatch.setattr(gc, "broker_post", lambda path, body: (200, {"access_token": "AT2", "expires_in": 3599}))
    creds = gc.get_credentials(row.id, env.db)
    assert creds.token == "AT2"

    # cổng báo cần cấp lại quyền → needs_reauth
    row.access_token_expires_at = gc._now() - timedelta(minutes=1)
    env.db.commit()
    monkeypatch.setattr(gc, "broker_post", lambda path, body: (409, {"code": "REAUTH_REQUIRED"}))
    with pytest.raises(gc.GoogleReauthRequired):
        gc.get_credentials(row.id, env.db)
    env.db.refresh(row)
    assert row.status == "needs_reauth"

    # cổng lỗi tạm → KHÔNG khoá kết nối
    row.status = "active"
    env.db.commit()
    monkeypatch.setattr(gc, "broker_post", lambda path, body: (503, {}))
    with pytest.raises(gc.GoogleTemporarilyUnavailable):
        gc.get_credentials(row.id, env.db)
    env.db.refresh(row)
    assert row.status == "active"


def test_revoke_goes_through_broker(env, monkeypatch):
    from app.integrations import google_connection as gc
    from app.models.google_connection import GoogleConnection
    row = GoogleConnection(account_id=1, google_sub="g-2", broker_connection_id="h-2", access_token="AT",
                           status="active", granted_scopes=[])
    env.db.add(row)
    env.db.commit()
    calls = []
    monkeypatch.setattr(gc, "broker_post", lambda path, body: calls.append((path, body)) or (503, {}))
    with pytest.raises(gc.GoogleTemporarilyUnavailable):
        asyncio.run(gc.revoke(env.db, row))
    assert row.status != "revoked"                                     # chưa thu hồi được → giữ
    monkeypatch.setattr(gc, "broker_post", lambda path, body: calls.append((path, body)) or (200, {"ok": True}))
    asyncio.run(gc.revoke(env.db, row))
    assert calls[-1] == ("/revoke", {"connection": "h-2"}) and row.status == "revoked"


def test_callback_requires_handoff_in_broker_mode(env, monkeypatch):
    """Cổng trả error (vd scope ngoài danh sách) → báo lỗi, không tạo kết nối."""
    from app.api.routes import google_oauth
    monkeypatch.setattr(google_oauth, "_pop_flow", lambda state: {
        "kind": "google", "user_id": 1, "account_id": 1, "workspace_id": None, "return_to": "/settings/google",
        "code_verifier": "v", "nonce": "n", "binding": google_oauth._bind_hash("b")})
    r = asyncio.run(google_oauth.handle_callback(None, "st", "scope_not_allowed", binding_cookie="b", handoff=None))
    assert "reason=scope_denied" in r.headers["location"]
    r = asyncio.run(google_oauth.handle_callback(None, "st", None, binding_cookie="b", handoff=None))
    assert "reason=no_code" in r.headers["location"]


def test_proxy_404_is_temporary_not_reauth(env, monkeypatch):
    """404/409 KHÔNG kèm mã lỗi của cổng (proxy, cổng đang deploy) → lỗi tạm, không bắt kết nối lại."""
    from app.integrations import google_connection as gc
    from app.models.google_connection import GoogleConnection
    row = GoogleConnection(account_id=1, google_sub="g-3", broker_connection_id="h-3", access_token="AT",
                           access_token_expires_at=gc._now() - timedelta(minutes=1), status="active", granted_scopes=[])
    env.db.add(row)
    env.db.commit()
    monkeypatch.setattr(gc, "broker_post", lambda path, body: (404, {}))
    with pytest.raises(gc.GoogleTemporarilyUnavailable):
        gc.get_credentials(row.id, env.db)
    env.db.refresh(row)
    assert row.status == "active"
    monkeypatch.setattr(gc, "broker_post", lambda path, body: (404, {"code": "CONNECTION_NOT_FOUND"}))
    with pytest.raises(gc.GoogleReauthRequired):
        gc.get_credentials(row.id, env.db)


def test_google_auth_refresh_goes_through_broker(env, monkeypatch):
    """Token còn < 180 giây: google-auth tự gọi refresh() — phải xin cổng, không sập."""
    from google.auth.transport.requests import Request
    from app.integrations import google_connection as gc
    from app.models.google_connection import GoogleConnection
    row = GoogleConnection(account_id=1, google_sub="g-4", broker_connection_id="h-4", access_token="AT-old",
                           access_token_expires_at=gc._now() + timedelta(seconds=400), status="active", granted_scopes=[])
    env.db.add(row)
    env.db.commit()
    creds = gc.get_credentials(row.id, env.db)          # còn > 300 giây → dùng token cũ
    assert creds.token == "AT-old"
    creds.expiry = gc._now() + timedelta(seconds=90)    # thư viện coi là sắp hết hạn
    monkeypatch.setattr(gc, "broker_post", lambda path, body: (200, {"access_token": "AT-new", "expires_in": 3599}))
    headers = {}
    creds.before_request(Request(), "GET", "https://searchconsole.googleapis.com/x", headers)
    assert creds.token == "AT-new" and headers["authorization"] == "Bearer AT-new"
