"""GenSeo Connect — luồng đầy đủ + các đường tấn công."""
import hashlib
import json
import time
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

ADMIN = "a" * 40


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/c.db")
    monkeypatch.setenv("CONNECT_PUBLIC_URL", "https://connect.example")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "GOCSPX-test")
    monkeypatch.setenv("CONNECT_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("CONNECT_ADMIN_TOKEN", ADMIN)
    from app import db as D, google as G, main
    D.init()
    main._hits.clear()
    calls = {"revoked": [], "refresh": []}

    async def exchange(code, verifier):
        assert code == "good-code"
        return {"access_token": "AT1", "refresh_token": "RT1", "expires_in": 3599, "id_token": "idt",
                "scope": "openid email https://www.googleapis.com/auth/webmasters.readonly"}

    def verify(tok, nonce):
        return {"sub": "g-123", "email": "chu@congty.vn", "name": "Chủ", "nonce": nonce}

    async def refresh(rt, scopes):
        calls["refresh"].append(rt)
        if rt == "RT-dead":
            raise G.GoogleError("x", reauth=True)
        return {"access_token": "AT2", "expires_in": 3599}

    async def revoke(tok):
        calls["revoked"].append(tok)
    monkeypatch.setattr(G, "exchange_code", exchange)
    monkeypatch.setattr(G, "verify_id_token", verify)
    monkeypatch.setattr(G, "refresh", refresh)
    monkeypatch.setattr(G, "revoke", revoke)
    c = TestClient(main.app, base_url="https://connect.example")
    r = c.post("/admin/instances", json={"name": "Khách A", "base_url": "https://a.example"},
               headers={"Authorization": f"Bearer {ADMIN}"})
    assert r.status_code == 200, r.text
    inst = r.json()
    r = c.post("/admin/instances", json={"name": "Khách B", "base_url": "https://b.example"},
               headers={"Authorization": f"Bearer {ADMIN}"})
    yield type("E", (), {"c": c, "a": inst, "b": r.json(), "calls": calls, "D": D})


def _authorize_url(inst, state="st-1", ret=None, ts=None, secret=None):
    from app.security import sign
    ret = ret or f"{inst['base_url']}/api/v1/gsc-command/oauth/callback"
    ts = str(ts or int(time.time()))
    sig = sign(secret or inst["secret"], ts, "authorize", inst["cid"], state, ret)
    return "/authorize?" + "&".join(f"{k}={v}" for k, v in
                                    [("cid", inst["cid"]), ("state", state), ("return_url", ret), ("ts", ts), ("sig", sig)])


def _signed_post(c, inst, path, body: dict, secret=None, ts=None):
    from app.security import sha256, sign
    raw = json.dumps(body)
    ts = str(ts or int(time.time()))
    sig = sign(secret or inst["secret"], ts, "POST", path, sha256(raw))
    return c.post(path, content=raw, headers={"X-Connect-Id": inst["cid"], "X-Connect-Ts": ts,
                                              "X-Connect-Signature": sig, "Content-Type": "application/json"})


def _connect(env, inst=None):
    inst = inst or env.a
    r = env.c.get(_authorize_url(inst), follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].startswith("https://accounts.google.com/")
    q = parse_qs(urlparse(r.headers["location"]).query)
    assert "readonly" in q["scope"][0] and "webmasters " not in q["scope"][0] + " "
    assert q["code_challenge_method"] == ["S256"] and q["redirect_uri"] == ["https://connect.example/callback"]
    cb = env.c.get(f"/callback?state={q['state'][0]}&code=good-code", follow_redirects=False)
    assert cb.status_code == 302
    back = urlparse(cb.headers["location"])
    assert f"{back.scheme}://{back.netloc}" == inst["base_url"]
    bq = parse_qs(back.query)
    assert bq["state"] == ["st-1"]
    return bq["handoff"][0]


def test_full_flow_refresh_token_never_leaves(env):
    handoff = _connect(env)
    r = _signed_post(env.c, env.a, "/token", {"handoff": handoff})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["access_token"] == "AT1" and body["email"] == "chu@congty.vn"
    assert "RT1" not in r.text and "refresh" not in json.dumps(body)       # refresh token ở lại cổng
    s = env.D.session()
    conn = s.query(env.D.Connection).one()
    assert conn.refresh_token_enc and "RT1" not in conn.refresh_token_enc  # lưu đã mã hoá
    s.close()
    r = _signed_post(env.c, env.a, "/token", {"connection": body["connection"]})
    assert r.json()["access_token"] == "AT2" and env.calls["refresh"] == ["RT1"]


def test_handoff_single_use_and_bound_to_instance(env):
    handoff = _connect(env)
    assert _signed_post(env.c, env.b, "/token", {"handoff": handoff}).status_code == 400   # bản cài khác
    assert _signed_post(env.c, env.a, "/token", {"handoff": handoff}).status_code == 200
    assert _signed_post(env.c, env.a, "/token", {"handoff": handoff}).status_code == 400   # dùng lại


def test_other_instance_cannot_use_connection(env):
    handle = _signed_post(env.c, env.a, "/token", {"handoff": _connect(env)}).json()["connection"]
    assert _signed_post(env.c, env.b, "/token", {"connection": handle}).status_code == 404
    assert _signed_post(env.c, env.b, "/revoke", {"connection": handle}).status_code == 404


def test_signature_required_and_fresh(env):
    assert _signed_post(env.c, env.a, "/token", {"connection": "x"}, secret="sai").status_code == 401
    assert _signed_post(env.c, env.a, "/token", {"connection": "x"}, ts=int(time.time()) - 3600).status_code == 401
    r = env.c.post("/token", json={"connection": "x"})
    assert r.status_code == 401


def test_authorize_rejects_bad_sig_foreign_return_and_stale(env):
    for url in (_authorize_url(env.a, secret="sai"),
                _authorize_url(env.a, ret="https://ke-xau.example/cb"),
                _authorize_url(env.a, ret="https://a.example@ke-xau.example/cb"),
                _authorize_url(env.a, ts=int(time.time()) - 3600)):
        r = env.c.get(url, follow_redirects=False)
        assert r.status_code == 400 and "accounts.google.com" not in r.headers.get("location", ""), url


def test_callback_needs_same_browser_and_single_use(env):
    r = env.c.get(_authorize_url(env.a), follow_redirects=False)
    state = parse_qs(urlparse(r.headers["location"]).query)["state"][0]
    other = TestClient(env.c.app, base_url="https://connect.example")         # trình duyệt khác (không cookie)
    cb = other.get(f"/callback?state={state}&code=good-code", follow_redirects=False)
    assert "error=browser_mismatch" in cb.headers["location"]
    # trình duyệt lạ KHÔNG tiêu được luồng: trình duyệt thật vẫn hoàn tất được
    cb2 = env.c.get(f"/callback?state={state}&code=good-code", follow_redirects=False)
    assert "handoff=" in cb2.headers["location"] and cb2.headers.get("cache-control") == "no-store"
    cb3 = env.c.get(f"/callback?state={state}&code=good-code", follow_redirects=False)   # dùng lại (cookie đã xoá)
    assert "handoff=" not in cb3.headers.get("location", "")
    from app.security import sha256                                     # dùng lại kèm cookie hợp lệ → vẫn chặn
    s = env.D.session()
    flow = s.get(env.D.Flow, state)
    flow.binding_hash = sha256("cookie-cu")
    s.commit()
    s.close()
    env.c.cookies.set("gconnect_bind", "cookie-cu", domain="connect.example", path="/callback")
    cb4 = env.c.get(f"/callback?state={state}&code=good-code", follow_redirects=False)
    assert cb4.status_code == 400


def test_scope_outside_allowlist_is_rejected_and_revoked(env, monkeypatch):
    from app import google as G

    async def exchange(code, verifier):
        return {"access_token": "AT-w", "refresh_token": "RT-w", "id_token": "x", "expires_in": 3599,
                "scope": "openid https://www.googleapis.com/auth/webmasters"}   # quyền GHI
    monkeypatch.setattr(G, "exchange_code", exchange)
    r = env.c.get(_authorize_url(env.a), follow_redirects=False)
    state = parse_qs(urlparse(r.headers["location"]).query)["state"][0]
    cb = env.c.get(f"/callback?state={state}&code=c", follow_redirects=False)
    assert "error=scope_not_allowed" in cb.headers["location"] and "RT-w" in env.calls["revoked"]
    s = env.D.session()
    assert s.query(env.D.Connection).count() == 0
    s.close()


def test_reauth_and_revoke_instance(env):
    handle = _signed_post(env.c, env.a, "/token", {"handoff": _connect(env)}).json()["connection"]
    from app import security as S
    s = env.D.session()
    conn = s.query(env.D.Connection).one()
    conn.refresh_token_enc = S.encrypt("RT-dead")
    s.commit()
    s.close()
    r = _signed_post(env.c, env.a, "/token", {"connection": handle})
    assert r.status_code == 409 and r.json()["code"] == "REAUTH_REQUIRED"
    # thu hồi bản cài: chặn mọi request + thu hồi token phía Google
    r = env.c.post(f"/admin/instances/{env.a['cid']}/revoke", headers={"Authorization": f"Bearer {ADMIN}"})
    assert r.status_code == 200 and "RT-dead" in env.calls["revoked"]
    assert _signed_post(env.c, env.a, "/token", {"connection": handle}).status_code == 403
    assert env.c.get(_authorize_url(env.a), follow_redirects=False).status_code == 403


def test_admin_requires_token_and_secret_shown_once(env):
    assert env.c.get("/admin/instances").status_code == 401
    assert env.c.get("/admin/instances", headers={"Authorization": "Bearer sai"}).status_code == 401
    listing = env.c.get("/admin/instances", headers={"Authorization": f"Bearer {ADMIN}"}).json()
    assert len(listing) == 2 and all("secret" not in json.dumps(i) for i in listing)
    r = env.c.post("/admin/instances", json={"name": "Khách X", "base_url": "http://khong-https.example"},
                   headers={"Authorization": f"Bearer {ADMIN}"})
    assert r.status_code == 400


def test_healthz_reports_booleans_only(env):
    r = env.c.get("/healthz")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert "GOCSPX" not in r.text and ADMIN not in r.text


# Vector cố định — PHẢI trùng với backend/tests/test_google_broker_mode.py (hai bên ký giống nhau)
SIGN_VECTOR = ("bi-mat-thu", ("1700000000", "POST", "/token", "abc"), "KYlB4USVS4hIOvGkSNGQsO7g10Vf5Xf8EDgbf1KeOXU")


def test_signature_vector_matches_genseo_client():
    from app.security import sign
    secret, parts, expected = SIGN_VECTOR
    assert sign(secret, *parts) == expected


def test_return_url_pinned_to_callback_path(env):
    for ret in ("https://a.example/trang-khac", "https://a.example/api/v1/gsc-command/oauth/callback?x=1",
                "https://a.example\\@ke-xau.example/api/v1/gsc-command/oauth/callback"):
        r = env.c.get(_authorize_url(env.a, ret=ret), follow_redirects=False)
        assert r.status_code == 400, ret


def test_non_object_body_and_unknown_connection_codes(env):
    assert _signed_post(env.c, env.a, "/token", [1]).status_code == 400  # type: ignore[arg-type]
    r = _signed_post(env.c, env.a, "/token", {"connection": "khong-co"})
    assert r.status_code == 404 and r.json()["code"] == "CONNECTION_NOT_FOUND"
    r = _signed_post(env.c, env.a, "/revoke", {"connection": "khong-co"})
    assert r.status_code == 404 and r.json()["code"] == "CONNECTION_NOT_FOUND"


def test_unknown_cid_does_not_grow_rate_table(env):
    from app import main
    before = len(main._hits)
    for i in range(30):
        env.c.post("/token", content="{}", headers={"X-Connect-Id": f"gc_gia_{i}", "X-Connect-Ts": "1",
                                                     "X-Connect-Signature": "x"})
    assert len(main._hits) - before <= 1          # chỉ khoá theo IP, không khoá cho cid giả


def test_disconnect_keeps_same_google_account_on_other_instance(env):
    """Cùng tài khoản Google kết nối ở 2 bản cài: ngắt ở A KHÔNG thu hồi phía Google (sẽ giết B)."""
    ha = _signed_post(env.c, env.a, "/token", {"handoff": _connect(env, env.a)}).json()["connection"]
    hb = _signed_post(env.c, env.b, "/token", {"handoff": _connect(env, env.b)}).json()["connection"]
    assert _signed_post(env.c, env.a, "/revoke", {"connection": ha}).json() == {"ok": True}
    assert env.calls["revoked"] == []                                   # B còn dùng → không thu hồi Google
    assert _signed_post(env.c, env.b, "/token", {"connection": hb}).status_code == 200
    assert _signed_post(env.c, env.a, "/token", {"connection": ha}).status_code == 404
    assert _signed_post(env.c, env.b, "/revoke", {"connection": hb}).json() == {"ok": True}
    assert env.calls["revoked"] == ["RT1"]                              # người cuối → thu hồi thật
