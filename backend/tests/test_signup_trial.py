"""SaaS Phase 4 — đăng ký dùng thử, xác minh email, lời mời, gói & hạn mức, console, webhook."""
import asyncio
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.infrastructure as infra
from app.middleware.auth_middleware import get_current_active_user, get_current_user_or_api_key, get_db
from app.models.account import DEFAULT_PLANS, Account, Plan
from app.models.auth import User
from app.models.database import Base


class _FakeRedis(dict):
    def set(self, k, v, nx=False, ex=None):
        if nx and k in self:
            return False
        self[k] = v
        return True

    def get(self, k):
        return dict.get(self, k)

    def incr(self, k):
        self[k] = int(dict.get(self, k, 0)) + 1
        return self[k]

    def expire(self, k, ttl):
        return True


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import app.main  # noqa: F401  nạp đủ model
    import app.models.database as database
    from app.config import get_settings
    from app.core.rate_limiter import limiter
    engine = create_engine(f"sqlite:///{tmp_path}/s.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    s = Session()
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.add(Account(id=1, name="MB", slug="mb", status="active", plan_code="internal", allow_env_fallback=True))
    s.commit()
    monkeypatch.setattr(infra, "get_redis", lambda: _FakeRedis())
    r = _FakeRedis()
    monkeypatch.setattr(infra, "get_redis", lambda: r)
    monkeypatch.setattr(limiter, "enabled", False)
    sent = []

    async def fake_send(to, subject, text, html):
        sent.append({"to": to, "subject": subject, "text": text})
        return True
    import app.services.email_service as es
    monkeypatch.setattr(es, "send_email", fake_send)
    object.__setattr__(get_settings(), "FRONTEND_URL", "https://app.example")
    yield SimpleNamespace(db=s, Session=Session, sent=sent)
    s.close()


def _app(db, user=None):
    import sys
    from app.api.routes import account_self, admin_accounts, signup
    app = FastAPI()
    app.include_router(signup.router, prefix="/signup")
    app.include_router(account_self.router, prefix="/account")
    app.include_router(admin_accounts.router, prefix="/admin")
    app.include_router(admin_accounts.billing_router, prefix="/billing")
    app.dependency_overrides[get_db] = lambda: db
    for name, mod in list(sys.modules.items()):
        if name.startswith("app.api.routes.") and callable(getattr(mod, "get_db", None)):
            app.dependency_overrides[mod.get_db] = lambda: db
    if user is not None:
        app.dependency_overrides[get_current_active_user] = lambda: user
        app.dependency_overrides[get_current_user_or_api_key] = lambda: user
    return app


def _req(app, method, path, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.request(method, path, **kw)
    return asyncio.run(go())


SIGNUP = {"email": "chu@congty.vn", "company": "Công ty ABC", "accept_terms": True}


def _link_token(env):
    text = env.sent[-1]["text"]
    assert "#token=" in text            # token trong fragment, không trong query
    return text.split("token=")[1].split()[0]


def test_signup_creates_pending_account_and_sends_verification(env):
    r = _req(_app(env.db), "POST", "/signup", json=SIGNUP)
    assert r.status_code == 200 and r.json()["status"] == "check_email"
    acc = env.db.query(Account).filter(Account.slug == "cong-ty-abc").one()
    user = env.db.query(User).filter(User.email == "chu@congty.vn").one()
    assert acc.status == "pending" and acc.plan_code == "starter" and not acc.allow_env_fallback
    assert user.role == "admin" and user.account_id == acc.id and user.email_verified_at is None
    assert "verify-email#token=" in env.sent[-1]["text"]


def test_signup_does_not_reveal_existing_email(env):
    _req(_app(env.db), "POST", "/signup", json=SIGNUP)
    _req(_app(env.db), "POST", "/signup/verify", json={"token": _link_token(env), "password": "matkhau123"})
    first = env.db.query(Account).count()
    r = _req(_app(env.db), "POST", "/signup", json={**SIGNUP, "company": "Khác"})
    assert r.status_code == 200 and r.json()["status"] == "check_email"   # y hệt đăng ký mới
    assert env.db.query(Account).count() == first                         # không tạo thêm
    assert "đã có tài khoản" in env.sent[-1]["subject"]


def test_signup_requires_terms_and_password_rules(env):
    assert _req(_app(env.db), "POST", "/signup", json={**SIGNUP, "accept_terms": False}).status_code == 400
    assert _req(_app(env.db), "POST", "/signup", json={**SIGNUP, "plan_code": "internal"}).status_code == 422
    _req(_app(env.db), "POST", "/signup", json=SIGNUP)
    r = _req(_app(env.db), "POST", "/signup/verify", json={"token": _link_token(env), "password": "ngan"})
    assert r.status_code == 422


def test_verify_link_starts_trial_and_is_single_use(env):
    _req(_app(env.db), "POST", "/signup", json=SIGNUP)
    token = _link_token(env)
    r = _req(_app(env.db), "POST", "/signup/verify", json={"token": token, "password": "matkhau123"})
    assert r.status_code == 200 and r.json()["status"] == "verified"
    env.db.expire_all()
    acc = env.db.query(Account).filter(Account.slug == "cong-ty-abc").one()
    assert acc.status == "trial" and acc.trial_ends_at > datetime.utcnow() + timedelta(days=13)
    r = _req(_app(env.db), "POST", "/signup/verify", json={"token": token, "password": "khac12345"})
    assert r.status_code == 400                                            # dùng lại link


def test_forged_or_wrong_kind_token_rejected(env):
    from app.services.account_lifecycle import make_token
    _req(_app(env.db), "POST", "/signup", json=SIGNUP)
    uid = env.db.query(User).filter(User.email == "chu@congty.vn").one().id
    invite = make_token("invite", uid)
    assert _req(_app(env.db), "POST", "/signup/verify", json={"token": invite, "password": "matkhau123"}).status_code == 400
    assert _req(_app(env.db), "POST", "/signup/verify", json={"token": "x" * 40, "password": "matkhau123"}).status_code == 400


def test_pending_account_is_blocked_with_clear_code(env):
    from app.core.tenant import assert_account_active
    _req(_app(env.db), "POST", "/signup", json=SIGNUP)
    user = env.db.query(User).filter(User.email == "chu@congty.vn").one()
    with pytest.raises(HTTPException) as e:
        assert_account_active(user, env.db)
    assert e.value.status_code == 423 and e.value.detail["code"] == "EMAIL_NOT_VERIFIED"


def test_expired_trial_auto_suspends(env):
    from app.core.tenant import assert_account_active
    acc = Account(name="Hết hạn", slug="het-han", status="trial", plan_code="starter",
                  trial_ends_at=datetime.utcnow() - timedelta(minutes=1))
    env.db.add(acc)
    env.db.commit()
    u = SimpleNamespace(role="admin", account_id=acc.id)
    with pytest.raises(HTTPException) as e:
        assert_account_active(u, env.db)
    assert e.value.detail["code"] == "ACCOUNT_SUSPENDED"
    env.db.expire_all()
    assert env.db.get(Account, acc.id).status == "suspended"


def test_account_plan_usage_and_member_invite(env):
    acc = Account(id=5, name="K", slug="k", status="trial", plan_code="starter",
                  trial_ends_at=datetime.utcnow() + timedelta(days=5))
    env.db.add(acc)
    admin = User(id=50, email="ad@k.vn", display_name="Ad", password_hash="x", role="admin", account_id=5,
                 workspace_ids=[], is_active=True)
    env.db.add(admin)
    env.db.commit()
    me = SimpleNamespace(id=50, email="ad@k.vn", display_name="Ad", role="admin", account_id=5,
                         workspace_ids=[], is_active=True, mfa_enabled=False, _session_amr=())
    r = _req(_app(env.db, me), "GET", "/account")
    body = r.json()
    assert body["status"] == "trial" and body["metrics"]["members"] == {"used": 1, "limit": 3}
    r = _req(_app(env.db, me), "POST", "/account/members/invite", json={"email": "moi@k.vn", "role": "editor"})
    assert r.status_code == 200, r.text
    assert "invite_link" not in r.json()    # không bao giờ trả link lời mời cho admin của khách
    assert "accept-invite#token=" in env.sent[-1]["text"]
    token = _link_token(env)
    r = _req(_app(env.db), "POST", "/signup/accept-invite",
             json={"token": token, "password": "matkhaumoi1", "display_name": "Thành viên"})
    assert r.status_code == 200
    env.db.expire_all()
    invited = env.db.query(User).filter(User.email == "moi@k.vn").one()
    assert invited.account_id == 5 and invited.email_verified_at is not None
    for i in range(1):   # Starter: 3 thành viên → còn 1 chỗ
        _req(_app(env.db, me), "POST", "/account/members/invite", json={"email": f"x{i}@k.vn"})
    r = _req(_app(env.db, me), "POST", "/account/members/invite", json={"email": "vuot@k.vn"})
    assert r.status_code == 402 and r.json()["detail"]["code"] == "PLAN_LIMIT_REACHED"


def test_admin_console_requires_superadmin(env):
    tenant_admin = SimpleNamespace(id=60, role="admin", account_id=5, workspace_ids=[], is_active=True,
                                   mfa_enabled=True, _session_amr=("pwd", "otp"))
    assert _req(_app(env.db, tenant_admin), "GET", "/admin").status_code == 403
    sa = SimpleNamespace(id=1, role="superadmin", account_id=None, workspace_ids=[], is_active=True,
                         mfa_enabled=True, _session_amr=("pwd", "otp"))
    r = _req(_app(env.db, sa), "POST", "/admin", json={"name": "Khách X", "owner_email": "x@khach.vn"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "trial" and r.json()["owner_email"] == "x@khach.vn"
    r = _req(_app(env.db, sa), "GET", "/admin")
    assert any(a["name"] == "Khách X" for a in r.json()["accounts"])
    assert "credentials" not in r.text and "refresh_token" not in r.text


def _sign(secret, body, ts=None):
    ts = str(ts or int(time.time()))
    sig = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return {"x-genseo-timestamp": ts, "x-genseo-signature": f"sha256={sig}", "content-type": "application/json"}


def test_billing_webhook_signature_and_activation(env):
    from app.config import get_settings
    object.__setattr__(get_settings(), "BILLING_WEBHOOK_SECRET", "bi-mat-webhook-" + "x" * 32)
    acc = Account(id=7, name="Mua", slug="mua", status="trial", plan_code="starter")
    env.db.add(acc)
    env.db.commit()
    body = json.dumps({"event_id": "evt-00000001", "event": "activate", "account_id": 7, "plan_code": "agency",
                       "paid_until": "2027-10-13T00:00:00"}).encode()
    app = _app(env.db)
    assert _req(app, "POST", "/billing/webhook", content=body,
                headers=_sign("sai-bi-mat", body)).status_code == 401
    assert _req(app, "POST", "/billing/webhook", content=body,
                headers=_sign("bi-mat-webhook-" + "x" * 32, body, ts=int(time.time()) - 3600)).status_code == 401   # phát lại
    r = _req(app, "POST", "/billing/webhook", content=body, headers=_sign("bi-mat-webhook-" + "x" * 32, body))
    assert r.status_code == 200, r.text
    env.db.expire_all()
    a = env.db.get(Account, 7)
    assert a.status == "active" and a.plan_code == "agency" and a.paid_until.year == 2027
    again = _req(app, "POST", "/billing/webhook", content=body, headers=_sign("bi-mat-webhook-" + "x" * 32, body))
    assert again.json().get("duplicate") is True                                     # phát lại cùng event_id
    no_date = json.dumps({"event_id": "evt-00000002", "event": "activate", "account_id": 7}).encode()
    assert _req(app, "POST", "/billing/webhook", content=no_date,
                headers=_sign("bi-mat-webhook-" + "x" * 32, no_date)).status_code == 400  # thiếu paid_until
    internal = json.dumps({"event_id": "evt-00000003", "event": "suspend", "account_id": 1}).encode()
    assert _req(app, "POST", "/billing/webhook", content=internal,
                headers=_sign("bi-mat-webhook-" + "x" * 32, internal)).status_code == 404   # không đụng account nội bộ


def test_billing_webhook_disabled_without_secret(env):
    from app.config import get_settings
    object.__setattr__(get_settings(), "BILLING_WEBHOOK_SECRET", None)
    r = _req(_app(env.db), "POST", "/billing/webhook", content=b"{}")
    assert r.status_code == 503



# ── Vá phát hiện review độc lập Phase 4 ─────────────────────────────────

def test_attacker_signup_with_victim_email_cannot_take_over(env):
    """Kẻ xấu đăng ký bằng email nạn nhân: không đặt được mật khẩu (không còn ô mật khẩu);
    nạn nhân đăng ký lại → bản chờ cũ bị thay; người mở link (nạn nhân) mới đặt mật khẩu."""
    from app.services.auth_service import AuthService
    _req(_app(env.db), "POST", "/signup", json={**SIGNUP, "company": "Kẻ xấu"})
    assert env.db.query(Account).filter(Account.name == "Kẻ xấu").count() == 1
    _req(_app(env.db), "POST", "/signup", json={**SIGNUP, "company": "Nạn nhân"})
    env.db.expire_all()
    assert env.db.query(Account).filter(Account.name == "Kẻ xấu").count() == 0                      # bản chờ của kẻ xấu đã bị thay
    token = _link_token(env)
    _req(_app(env.db), "POST", "/signup/verify", json={"token": token, "password": "matkhau-nan-nhan"})
    env.db.expire_all()
    u = env.db.query(User).filter(User.email == "chu@congty.vn").one()
    assert AuthService.verify_password("matkhau-nan-nhan", u.password_hash)
    assert env.db.get(Account, u.account_id).name == "Nạn nhân"


def test_pending_signup_does_not_block_invite(env):
    _req(_app(env.db), "POST", "/signup", json={**SIGNUP, "email": "nguoi@a.vn"})
    acc = Account(id=9, name="K9", slug="k9", status="active", plan_code="agency")
    env.db.add(acc)
    env.db.add(User(id=90, email="ad@k9.vn", display_name="A", password_hash="x", role="admin", account_id=9,
                    workspace_ids=[], is_active=True))
    env.db.commit()
    me = SimpleNamespace(id=90, email="ad@k9.vn", display_name="A", role="admin", account_id=9,
                         workspace_ids=[], is_active=True, mfa_enabled=False, _session_amr=())
    r = _req(_app(env.db, me), "POST", "/account/members/invite", json={"email": "nguoi@a.vn"})
    assert r.status_code == 200, r.text


def test_per_email_mail_quota(env):
    for _ in range(5):
        _req(_app(env.db), "POST", "/signup", json=SIGNUP)
    assert len([m for m in env.sent if m["to"] == "chu@congty.vn"]) <= 3


def test_celery_task_skipped_for_suspended_account(env):
    import app.tasks as tasks
    from app.models.workspace import Workspace
    env.db.add(Account(id=11, name="Ngưng", slug="ngung", status="suspended", plan_code="starter"))
    env.db.add(Workspace(id=110, account_id=11, name="w", site_url="https://w.example"))
    env.db.commit()
    ran = []
    w = tasks._with_tenant_scope(lambda self, workspace_id: ran.append(workspace_id) or "ran")
    assert w(None, 110) is None and ran == []
