"""Audit group B (C07, C09, C11, C22, C23, C25, C26, C42, C44): a user scoped to
workspace 1 must not read or write workspace 2's data through ids or query
parameters, and global resources need an admin."""
import asyncio
import hashlib
from datetime import date
from types import SimpleNamespace

import httpx
import pytest
from fastapi import Depends, FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.middleware.auth_middleware import (
    get_current_active_user, get_current_user_or_api_key, get_db, require_workspace_access,
)
from app.models.database import Base
import app.models.workspace as _ws_models  # noqa: F401  (FK targets)
import app.models.auth as _auth_models  # noqa: F401
import app.models.api_key as _key_models  # noqa: F401
import app.models.link_building as _lb_models  # noqa: F401
import app.models.content_calendar as _cc_models  # noqa: F401
import app.models.content_planner as _cp_models  # noqa: F401
import app.models.article as _art_models  # noqa: F401
import app.models.seo_audit as _audit_models  # noqa: F401

from app.models.workspace import Workspace
from app.models.auth import User

EDITOR = SimpleNamespace(id=10, email="ed@x.test", role="editor", workspace_ids=[1], is_active=True)
ADMIN = SimpleNamespace(id=1, email="ad@x.test", role="admin", workspace_ids=[], is_active=True, mfa_enabled=True)


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/b.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    s = Session()
    s.add_all([Workspace(id=1, name="A", site_url="https://a.example", is_active=True),
               Workspace(id=2, name="B", site_url="https://b.example", is_active=True)])
    s.commit()
    yield s, Session
    s.close()


def _app(router, prefix, user, db_session):
    app = FastAPI()
    app.include_router(router, prefix=prefix)
    app.dependency_overrides[get_current_active_user] = lambda: user
    app.dependency_overrides[get_current_user_or_api_key] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session
    return app


def _req(app, method, path, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.request(method, path, **kw)
    return asyncio.run(go())


# ── C07 / C42 index manager ───────────────────────────────────────────

def test_editor_cannot_replace_global_service_account(db):
    from app.api.routes import index_mgr
    app = _app(index_mgr.router, "/i", EDITOR, db[0])
    r = _req(app, "POST", "/i/upload-service-account", files={"file": ("sa.json", b"{}")})
    assert r.status_code == 403


def test_index_results_are_per_user(db, monkeypatch):
    from app.api.routes import index_mgr
    index_mgr._last_check_results.clear()
    fake = index_mgr.IndexCheckResponse.model_construct(results=["A-PRIVATE"])

    async def fake_check(req):
        return fake
    monkeypatch.setattr(index_mgr, "check_bulk_index", fake_check)
    monkeypatch.setattr(index_mgr, "export_csv", lambda rows: ",".join(rows))
    index_mgr._last_check_results[EDITOR.id] = ["A-PRIVATE"]
    other = SimpleNamespace(id=99, email="o@x.test", role="editor", workspace_ids=[2], is_active=True)
    r = _req(_app(index_mgr.router, "/i", other, db[0]), "GET", "/i/export-csv")
    assert r.status_code == 404
    r = _req(_app(index_mgr.router, "/i", EDITOR, db[0]), "GET", "/i/export-csv")
    assert r.status_code == 200 and "A-PRIVATE" in r.text


# ── C09 content gap ───────────────────────────────────────────────────

def test_content_gap_checks_workspace(db, monkeypatch):
    from app.api.routes import keyword
    called = []

    async def fake(req):
        called.append(req.workspace_id)
        return {}
    monkeypatch.setattr(keyword, "analyze_content_gap", fake)
    app = _app(keyword.router, "/k", EDITOR, db[0])
    r = _req(app, "POST", "/k/content-gap", json={"domain": "a.example", "competitors": ["c.example"], "workspace_id": 2})
    assert r.status_code == 403 and called == []


# ── C22 GA4 reuse ─────────────────────────────────────────────────────

def test_non_admin_cannot_reuse_other_workspace_ga4_credentials(db):
    from app.api.routes import ga4
    app = _app(ga4.router, "/g", EDITOR, db[0])
    r = _req(app, "POST", "/g/connect", json={"workspace_id": 1, "ga4_property_id": "1",
                                              "credentials_json": "__reuse_existing__"})
    assert r.status_code == 403


# ── C11 API key scope ─────────────────────────────────────────────────

def _key_app(Session):
    app = FastAPI()

    @app.get("/probe/{workspace_id}")
    def probe(workspace_id: int = Depends(require_workspace_access)):
        return {"ok": workspace_id}
    app.dependency_overrides[get_db] = lambda: Session()
    return app


@pytest.mark.parametrize("owner_role,owner_ws,key_ws,target,expected", [
    ("viewer", [1, 2], [1], 2, 403),   # viewer-owned key used to ignore its scope
    ("viewer", [1, 2], [1], 1, 200),
    ("editor", [1], [2], 2, 401),      # owner lost workspace 2 after the key was made
    ("editor", [1, 2], [2], 1, 403),
    ("admin", [], [1], 2, 403),
])
def test_api_key_scope_is_key_intersect_owner(db, owner_role, owner_ws, key_ws, target, expected):
    from app.models.api_key import ApiKey
    s, Session = db
    s.add(User(id=50, email="own@x.test", display_name="o", password_hash="x", role=owner_role,
               workspace_ids=owner_ws, is_active=True))
    s.add(ApiKey(user_id=50, name="k", key_hash=hashlib.sha256(b"K1").hexdigest(),
                 key_prefix="K1", workspace_ids=key_ws, is_active=True))
    s.commit()
    r = _req(_key_app(Session), "GET", f"/probe/{target}", headers={"X-API-Key": "K1"})
    assert r.status_code == expected


# ── C23 link-building outreach ────────────────────────────────────────

def test_outreach_writes_stay_in_authorized_workspace(db):
    from app.api.routes import link_building
    from app.models.link_building import (
        Backlink, CompetitorBacklink, CompetitorDomain, OutreachCampaign, OutreachProspect,
    )
    s, _ = db
    s.add_all([OutreachCampaign(id=1, workspace_id=1, name="A"), OutreachCampaign(id=2, workspace_id=2, name="B")])
    s.add(OutreachProspect(id=7, campaign_id=1, workspace_id=1, prospect_url="https://p.example",
                           prospect_domain="p.example", status="new"))
    s.add(CompetitorDomain(id=5, workspace_id=1, domain="c.example"))
    s.add(CompetitorBacklink(id=3, competitor_id=5, workspace_id=1, source_domain="g.example",
                             source_url="https://g.example"))
    s.commit()
    app = _app(link_building.router, "/l", EDITOR, s)
    _req(app, "PATCH", "/l/outreach/prospects/7/status?workspace_id=2",
         json={"status": "won", "link_url": "https://injected.example/x"})
    assert s.query(Backlink).filter(Backlink.workspace_id == 2).count() == 0
    r = _req(app, "POST", "/l/competitors/gap/3/add-outreach?campaign_id=2&workspace_id=1")
    assert r.status_code == 404
    assert s.query(OutreachProspect).filter(OutreachProspect.campaign_id == 2).count() == 0


# ── C26 content calendar ──────────────────────────────────────────────

def test_calendar_item_of_other_workspace_is_not_found(db):
    from app.api.routes import content_calendar
    from app.models.content_calendar import ContentItem
    s, _ = db
    s.add(ContentItem(id=700, workspace_id=2, title="B-ITEM", status="idea"))
    s.commit()
    app = _app(content_calendar.router, "/cc", EDITOR, s)
    r = _req(app, "PATCH", "/cc/items/700?workspace_id=1", json={"title": "HIJACK"})
    assert r.status_code == 404
    s.expire_all()
    assert s.get(ContentItem, 700).title == "B-ITEM"


# ── C25 save-draft planner link ───────────────────────────────────────

def test_save_draft_rejects_planner_item_of_other_workspace(db, monkeypatch):
    from app.api.routes import articles
    from app.models.content_planner import CPItem, ContentPlan
    s, Session = db
    s.add(ContentPlan(id=1, workspace_id=2, name="B", month="2026-10"))
    s.add(CPItem(id=99, plan_id=1, workspace_id=2, title="B-PLAN", status="idea"))
    s.commit()
    monkeypatch.setattr(articles, "SessionLocal", Session)
    from fastapi import HTTPException
    req = articles.SaveDraftRequest(workspace_id=1, title="t", primary_keyword="k",
                                    content_html="<p>x</p>", planner_item_id=99)
    # Called directly: the audit_action wrapper's body is not resolvable by the
    # local FastAPI 0.110 test client.
    with pytest.raises(HTTPException) as e:
        asyncio.run(articles.save_draft(req, current_user=EDITOR))
    assert e.value.status_code == 404
    s.expire_all()
    assert s.get(CPItem, 99).workspace_id == 2


# ── C44 session-id binding ────────────────────────────────────────────

def test_foreign_session_id_is_not_loaded(db):
    from app.api.routes.seo_intelligence import _load_session_and_issues
    from app.api.routes.seo_automation import _load_session_issues
    from app.models.seo_audit import AuditSession
    s, _ = db
    s.add(AuditSession(id=90, workspace_id=2, site_url="https://b.example", status="completed"))
    s.commit()
    sess, issues = _load_session_and_issues(1, "x", 90, s)
    assert sess is None and issues == []
    sid, issues = _load_session_issues(1, "x", 90, s)
    assert sid is None and issues == []
