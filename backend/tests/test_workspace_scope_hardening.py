"""Workspace-scope hardening:
- assert_workspace_access rejects 0 / negative / non-integer ids for non-admins
  (it used to skip the check for them).
- suggest-internal-links never pairs stored or global WordPress credentials
  with a caller-chosen site_url (audit C27/C43).
- global (workspace_id None) SEO templates are admin-only to write (audit C48)."""
import asyncio
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, HTTPException

from app.middleware.auth_middleware import assert_workspace_access, get_current_active_user

EDITOR = SimpleNamespace(id=10, role="editor", workspace_ids=[1], is_active=True)
EDITOR_ALL = SimpleNamespace(id=11, role="editor", workspace_ids=[], is_active=True)
ADMIN = SimpleNamespace(id=1, role="admin", workspace_ids=[], is_active=True)


@pytest.mark.parametrize("ws", [0, -1, "abc", True, 1.5])
@pytest.mark.parametrize("user", [EDITOR, EDITOR_ALL])
def test_invalid_workspace_id_rejected_for_non_admin(ws, user):
    with pytest.raises(HTTPException) as e:
        assert_workspace_access(ws, user)
    assert e.value.status_code == 403


def test_valid_and_none_unchanged():
    assert_workspace_access(1, EDITOR)
    assert_workspace_access(None, EDITOR)
    assert_workspace_access(0, ADMIN)
    with pytest.raises(HTTPException):
        assert_workspace_access(2, EDITOR)


# ── suggest-internal-links ────────────────────────────────────────────

@pytest.fixture()
def links_app(monkeypatch):
    import app.config as config
    import app.models.database as database
    import app.services.internal_link_suggester as ils
    from app.api.routes import content

    calls = []

    async def fake_fetch(site_url, wp_username=None, wp_app_password=None, **kw):
        calls.append((site_url, wp_username, wp_app_password))
        return []
    monkeypatch.setattr(ils, "_fetch_wp_posts", fake_fetch)
    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(
        WP_SITE_URL="https://global.example", WP_USERNAME="g", WP_APP_PASSWORD="GLOBAL-PW"))

    ws = SimpleNamespace(wp_base_url="https://8.8.4.4", wp_username="w1", wp_app_password="W1-PW",
                         platform_type="wordpress", news_api_url=None, news_api_key=None,
                         public_url_pattern=None)

    class _Q:
        def filter(self, *a): return self
        def first(self): return ws

    class _OwnerQ(_Q):
        # tra chủ sở hữu workspace (app/core/tenant.py): (account_id, status) — account nội bộ
        def outerjoin(self, *a, **k): return self
        def first(self): return (None, None)

    class _S:
        def query(self, *a): return _OwnerQ() if len(a) == 2 else _Q()
        def close(self): pass
    monkeypatch.setattr(database, "SessionLocal", lambda: _S())

    app = FastAPI()
    app.include_router(content.router, prefix="/c")
    app.dependency_overrides[get_current_active_user] = lambda: EDITOR
    return app, calls


def _post(app, path, json):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.post(path, json=json)
    return asyncio.run(go())


def test_workspace_creds_never_go_to_body_site_url(links_app):
    app, calls = links_app
    _post(app, "/c/suggest-internal-links", {"keyword": "k", "content_html": "<p>x</p>",
                                             "workspace_id": 1, "site_url": "https://attacker.example"})
    assert calls == [("https://8.8.4.4", "w1", "W1-PW")]


def test_no_workspace_never_uses_global_env_creds(links_app):
    app, calls = links_app
    r = _post(app, "/c/suggest-internal-links", {"keyword": "k", "content_html": "<p>x</p>",
                                                 "site_url": "https://8.8.8.8"})
    assert r.status_code == 200
    assert calls == [("https://8.8.8.8", None, None)]


def test_no_workspace_no_site_is_rejected(links_app):
    app, calls = links_app
    r = _post(app, "/c/suggest-internal-links", {"keyword": "k", "content_html": "<p>x</p>"})
    assert r.status_code == 400 and calls == []


def test_private_site_url_is_rejected(links_app):
    app, calls = links_app
    r = _post(app, "/c/suggest-internal-links", {"keyword": "k", "content_html": "<p>x</p>",
                                                 "site_url": "http://127.0.0.1:8000"})
    assert r.status_code == 422 and calls == []


# ── global templates ─────────────────────────────────────────────────

@pytest.mark.parametrize("path", ["/a/tpl/create", "/a/tpl/preset/x/materialize", "/a/tpl/overrides/upsert"])
def test_editor_cannot_write_global_template(path):
    from app.api.routes import seo_audit
    app = FastAPI()
    app.include_router(seo_audit.router, prefix="/a")
    app.dependency_overrides[get_current_active_user] = lambda: EDITOR_ALL
    r = _post(app, path, {"name": "INJECTED-GLOBAL"})
    assert r.status_code == 403


def test_admin_template_write_check():
    from app.api.routes.seo_audit import _assert_template_write
    _assert_template_write(None, ADMIN)
    _assert_template_write(1, EDITOR)
    with pytest.raises(HTTPException):
        _assert_template_write(None, EDITOR)
