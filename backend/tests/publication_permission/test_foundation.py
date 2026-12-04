import ast
import asyncio
import importlib
import importlib.util
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, text, update
from sqlalchemy.orm import Session, sessionmaker

from app.models.database import Base
from app.models.workspace import Workspace
from app.models.article import Article
import app.models.content_planner  # FK targets only; no settings
from app.models.calendar import CalendarEntry, PublishLog
from app.schemas.workspace import PublishingPermissionRequest, WorkspaceUpdate
from app.services.publication_permission import (
    HOLD_REASON, PublicationHeld, apply_workspace_changes, normalized_site,
    publication_check, set_publication_permission,
)

ROOT = Path(__file__).resolve().parents[2] / "app"

@pytest.fixture
def db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path}/private.sqlite")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    import app.models.database as database
    monkeypatch.setattr(database, "SessionLocal", factory, raising=False)
    with factory() as session:
        session.add(Workspace(id=1, name="A", site_url="https://a.example", is_active=False))
        session.add(Workspace(id=2, name="Other", site_url="https://b.example", is_active=True))
        session.commit()
    yield factory
    engine.dispose()


def request(enabled, expected=False, site="https://a.example", confirmation=None):
    return PublishingPermissionRequest(enabled=enabled, expected_enabled=expected,
        confirmed_site_url=site, confirmation=confirmation or ("ALLOW PUBLISH" if enabled else "HOLD PUBLISH"))


def activate(factory, enabled=False):
    with factory() as s:
        s.execute(update(Workspace).where(Workspace.id == 1).values(is_active=True, publishing_enabled=enabled))
        s.commit()


def test_activation_deactivation_credentials_and_legacy_hold(db):
    with db() as s:
        ws = s.get(Workspace, 1)
        assert ws.publishing_enabled is False
        # Simulate historical inconsistent inactive/allowed row: activation resets it.
        ws.publishing_enabled = True
        s.commit()
        apply_workspace_changes(ws, {"is_active": True})
        s.commit()
        assert ws.is_active and not ws.publishing_enabled
        apply_workspace_changes(ws, {"cms_username": "test-user"})
        s.commit()
        assert ws.is_active and not ws.publishing_enabled
        set_publication_permission(s, 1, request(True))
        apply_workspace_changes(ws, {"cms_username": "updated-user"})
        s.commit()
        assert ws.is_active and ws.publishing_enabled
        apply_workspace_changes(ws, {"is_active": False})
        s.commit()
        assert not ws.is_active and not ws.publishing_enabled
        apply_workspace_changes(ws, {"is_active": True})
        s.commit()
        assert not ws.publishing_enabled
        with pytest.raises(HTTPException):
            apply_workspace_changes(ws, {"publishing_enabled": True})


@pytest.mark.parametrize("field,value", [
    ("site_url", "https://new-target.example"),
    ("wp_api_url", "https://new-wp.example"),
    ("nextjs_api_url", "https://new-cms.example"),
    ("news_api_url", "https://new-news.example"),
    ("platform_type", "matbao_news"),
])
def test_destination_change_revokes_publication_consent(db, field, value):
    activate(db, enabled=True)
    with db() as s:
        ws = s.get(Workspace, 1)
        apply_workspace_changes(ws, {field: value})
        s.commit()
        s.expire_all()
        assert s.get(Workspace, 1).publishing_enabled is False
        with pytest.raises(PublicationHeld):
            publication_check(s, 1)()


def test_unchanged_destination_preserves_permission(db):
    activate(db, enabled=True)
    with db() as s:
        ws = s.get(Workspace, 1)
        apply_workspace_changes(ws, {"site_url": ws.site_url, "platform_type": ws.platform_type})
        s.commit()
        assert ws.publishing_enabled is True


@pytest.mark.parametrize("field,value", [("publishing_enabled",True),("publishing_enabled",False)])
def test_generic_patch_cannot_set_permission(field,value):
    with pytest.raises(ValidationError):
        WorkspaceUpdate.model_validate({field:value})


def test_strict_contract():
    for value in (1,"true",None):
        with pytest.raises(ValidationError):
            PublishingPermissionRequest.model_validate(dict(enabled=value, expected_enabled=False,
                confirmed_site_url="https://a.example",confirmation="ALLOW PUBLISH"))
    assert normalized_site("A.EXAMPLE/") == normalized_site("https://a.example:443")
    assert normalized_site("https://a.example.evil") != normalized_site("https://a.example")


def test_enable_active_confirmation_cas_and_idempotent_disable(db):
    with db() as s:
        with pytest.raises(HTTPException, match="409"):
            set_publication_permission(s,1,request(True))
    activate(db)
    for data in (request(True,site="https://b.example"), request(True,confirmation="allow publish"),
                 request(True,site="https://a.example.evil")):
        with db() as s, pytest.raises(HTTPException):
            set_publication_permission(s,1,data)
    with db() as s:
        assert set_publication_permission(s,1,request(True)).publishing_enabled
    with db() as s, pytest.raises(HTTPException, match="409"):
        set_publication_permission(s,1,request(False,expected=False))
    with db() as s:
        assert not set_publication_permission(s,1,request(False,expected=True)).publishing_enabled
        assert not set_publication_permission(s,1,request(False)).publishing_enabled
        assert not s.get(Workspace,2).publishing_enabled


def test_revoke_visible_to_existing_check_and_retry(db):
    activate(db,True)
    with db() as reader:
        reader.get(Workspace,1)  # existing identity/snapshot cannot authorize later calls
        check=publication_check(reader,1)
        check()
        with db() as writer:
            set_publication_permission(writer,1,request(False,True))
        for _ in range(2):
            with pytest.raises(PublicationHeld): check()


def test_migration_idempotent_no_legacy_true(tmp_path):
    spec=importlib.util.spec_from_file_location("migration008",ROOT.parent/"migrations/008_workspace_publishing_permission.py")
    migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
    engine=create_engine(f"sqlite:///{tmp_path}/legacy.sqlite")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE workspaces (id INTEGER PRIMARY KEY, is_active BOOLEAN)"))
        conn.execute(text("INSERT INTO workspaces VALUES (1, true), (2, false)"))
        migration.run_migration(conn);migration.run_migration(conn)
        assert conn.execute(text("SELECT publishing_enabled FROM workspaces ORDER BY id")).scalars().all()==[0,0]
        conn.execute(text("INSERT INTO workspaces (id,is_active) VALUES (3,true)"))
        assert conn.execute(text("SELECT publishing_enabled FROM workspaces WHERE id=3")).scalar()==0
    engine.dispose()


def load_function(relative,name,namespace):
    """Execute unchanged source function, without importing route/app/config graph."""
    tree=ast.parse((ROOT/relative).read_text())
    node=next(n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name)
    node.decorator_list=[]
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(ROOT/relative),"exec"),namespace)
    return namespace[name]


def task_namespace(factory):
    return dict(PublicationHeld=PublicationHeld,HOLD_REASON=HOLD_REASON,publication_check=publication_check,
                logger=logging.getLogger("test"), _run_async=asyncio.run)


def test_due_task_stays_scheduled_on_hold_and_stale_message_no_drain(db):
    with db() as s:
        s.add(Article(id="due",workspace_id=1,title="Due",status="scheduled",scheduled_at=datetime.now(timezone.utc)-timedelta(hours=1)))
        s.commit()
    fn=load_function("tasks.py","publish_scheduled_article",task_namespace(db))
    for _ in range(2):
        assert fn(None,"due")["held"]
    with db() as s:
        a=s.get(Article,"due")
        assert a.status=="scheduled" and a.error_message==HOLD_REASON and a.published_at is None
        a.status="draft";s.commit()
    fn(None,"due")
    with db() as s: assert s.get(Article,"due").status=="draft"


def test_calendar_due_entry_stays_approved_on_hold(db):
    from app.services.publisher_service import process_publish_queue
    with db() as s:
        s.add(CalendarEntry(workspace_id=1,title="Due",keyword="test",month="2026-12",status="approved",
            content_html="body", scheduled_date=datetime.now(timezone.utc)-timedelta(hours=1)))
        s.commit()
        result=asyncio.run(process_publish_queue(s))
        assert result.get("held")==1 and result["published"]==result["failed"]==0
        entry=s.query(CalendarEntry).one()
        assert entry.status=="approved" and entry.error_message==HOLD_REASON and entry.retry_count==0
        assert s.query(PublishLog).count()==0


def test_scheduler_does_not_claim_held_due(db,monkeypatch):
    # Source-isolated job avoids scheduler startup, env or route imports.
    tenant=SimpleNamespace(active_workspace_ids=lambda db,ids:ids,workspace_job=None)
    monkeypatch.setitem(__import__('sys').modules,"app.services.tenant_jobs",tenant)
    with db() as s:
        s.add(Article(id="due",workspace_id=1,title="Due",status="scheduled",scheduled_at=datetime.now(timezone.utc)-timedelta(hours=1)))
        s.commit()
    ns=dict(SessionLocal=db,Article=Article,datetime=datetime,timezone=timezone,logger=logging.getLogger("test"))
    fn=load_function("services/publish_scheduler.py","_run_due_publishes",ns)
    asyncio.run(fn())
    with db() as s:
        a=s.get(Article,"due");assert a.status=="scheduled" and a.error_message==HOLD_REASON


def test_direct_publish_rechecks_and_preserves_pending(db):
    with db() as s:
        s.add(Article(id="due",workspace_id=1,title="Due",status="publishing",scheduled_at=datetime.now(timezone.utc)-timedelta(hours=1)))
        s.commit()
    ns=task_namespace(db)|dict(SessionLocal=db,Article=Article,Optional=__import__('typing').Optional,
                             datetime=datetime,timezone=timezone)
    fn=load_function("api/routes/articles.py","_direct_publish",ns)
    assert asyncio.run(fn("due",1))["held"]
    with db() as s: assert s.get(Article,"due").status=="scheduled"
    # A mismatched workspace never changes or publishes that article.
    assert asyncio.run(fn("due",2)) is None


PUBLISHERS=[
 ("wp_publisher","publish_to_wordpress",dict(site_url="https://a.example",wp_username="u",wp_app_password="p",title="t",html_content="b")),
 ("publisher_service","publish_post_to_wordpress",dict(site_url="https://a.example",username="u",app_password="p",seo_plugin="yoast",title="t",content_html="b")),
 ("nextjs_publisher_service","publish_post_to_nextjs",dict(api_url="https://a.example",api_key="test",title="t",content_html="b",slug="t")),
 ("cms_headless_service","publish_to_cms",dict(base_url="https://a.example",username="u",password="p",title="t",content_html="b")),
 ("cms_headless_service","publish_article_to_cms",dict(article=SimpleNamespace(),workspace=SimpleNamespace())),
 ("news_publisher_service","upsert_news",dict(api_url="https://a.example",api_key="test",payload={})),
 ("news_publisher_service","publish_content_to_news",dict(api_url="https://a.example",api_key="test",title="t",html_content="b")),
 ("news_publisher_service","publish_article_to_news",dict(article=SimpleNamespace(),workspace=SimpleNamespace())),
]

@pytest.mark.parametrize("module,name,kwargs",PUBLISHERS)
def test_all_publisher_entrypoints_hold_before_transport(db,monkeypatch,module,name,kwargs):
    publisher=importlib.import_module("app.services."+module)
    transport=Mock(side_effect=AssertionError("Network forbidden"))
    monkeypatch.setattr(httpx,"AsyncClient",transport)
    monkeypatch.setattr(__import__('subprocess'),"run",transport)
    fn=getattr(publisher,name)
    for check in (None,publication_check(db(),1)):
        with pytest.raises(PublicationHeld): asyncio.run(fn(**kwargs,publication_check=check))
    transport.assert_not_called()


def test_endpoint_authorization_and_atomic_update_source():
    tree=ast.parse((ROOT/"api/routes/workspace.py").read_text())
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="set_workspace_publishing_permission")
    source=ast.unparse(node)
    assert 'Depends(require_admin)' in source and 'Depends(require_mfa_if_admin)' in source
    assert 'Depends(require_workspace_access)' in source and 'Depends(get_current_active_user)' in source
    assert 'SET_WORKSPACE_PUBLISHING_PERMISSION' in source
    patch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="update_workspace")
    assert '.with_for_update().populate_existing()' in ast.unparse(patch)
    assert 'apply_workspace_changes(ws, update_data)' in ast.unparse(patch)


@pytest.mark.parametrize("role,mfa,amr,allowed", [
    ("editor",True,("otp",),False),("viewer",True,("otp",),False),
    ("admin",False,(),False),("admin",True,(),False),("superadmin",True,(),False),
    ("admin",True,("pwd","otp"),True),("superadmin",True,("otp",),True),
])
def test_permission_requires_admin_and_actual_session_mfa(role,mfa,amr,allowed):
    from app.services.publication_permission import assert_publication_admin_mfa
    user=SimpleNamespace(role=role,mfa_enabled=mfa,_session_amr=amr)
    if allowed: assert_publication_admin_mfa(user)
    else:
        with pytest.raises(HTTPException) as exc: assert_publication_admin_mfa(user)
        assert exc.value.status_code==403


def test_real_tenant_guard_denies_other_account_on_sqlite(db):
    from app.core.tenant import assert_same_account
    with db() as s:
        with pytest.raises(HTTPException) as exc:
            assert_same_account(1,SimpleNamespace(role="admin",account_id=99),s)
        assert exc.value.status_code==404
        assert not s.get(Workspace,1).publishing_enabled


class MockClient:
    def __init__(self,on_enter=None,handler=None):
        self.on_enter=on_enter
        self.handler=handler
        self.calls=[]
    async def __aenter__(self):
        if self.on_enter: self.on_enter()
        return self
    async def __aexit__(self,*args): pass
    async def post(self,url,**kwargs): return self.send("POST",url,kwargs)
    async def patch(self,url,**kwargs): return self.send("PATCH",url,kwargs)
    def send(self,method,url,kwargs):
        self.calls.append((method,url,kwargs))
        if self.handler: return self.handler(method,url,kwargs)
        return httpx.Response(200,json={"id":7,"link":"https://a.example/p","post_id":7,"post_url":"https://a.example/p",
            "status":True,"data":{"id":7,"link":"https://a.example/p"},"_id":"cms-7"})


def revoke(factory):
    with factory() as s: set_publication_permission(s,1,request(False,True))


@pytest.mark.parametrize("module,name,kwargs",[PUBLISHERS[i] for i in (1,2,3,5)])
def test_revoke_after_entry_before_final_http_write_blocks(db,monkeypatch,module,name,kwargs):
    activate(db,True)
    publisher=importlib.import_module("app.services."+module)
    client=MockClient(on_enter=lambda:revoke(db))
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client)
    if module=="cms_headless_service":
        monkeypatch.setattr(publisher,"cms_login",AsyncMock(return_value={"success":True,"token":"test-only"}))
    with db() as s, pytest.raises(PublicationHeld):
        asyncio.run(getattr(publisher,name)(**kwargs,publication_check=publication_check(s,1)))
    assert client.calls==[]


def test_cms_revoke_after_save_blocks_live_flip_truthfully(db,monkeypatch):
    from app.services import cms_headless_service as cms
    activate(db,True)
    def handler(method,url,kwargs):
        revoke(db)
        return httpx.Response(200,json={"_id":"cms-7"})
    client=MockClient(handler=handler)
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client)
    monkeypatch.setattr(cms,"cms_login",AsyncMock(return_value={"success":True,"token":"test-only"}))
    with db() as s, pytest.raises(PublicationHeld):
        asyncio.run(cms.publish_to_cms(**PUBLISHERS[3][2],publication_check=publication_check(s,1)))
    assert len(client.calls)==1 and not client.calls[0][1].endswith('/publish')
    # A provider draft may exist; a committed revocation prevents the live flip.


def test_wordpress_final_thread_check_after_wait_blocks_revoke(db,monkeypatch):
    from app.services import wp_publisher as wp
    activate(db,True)
    monkeypatch.setattr(wp,"_is_public_http_url",lambda url:True) # no DNS
    monkeypatch.setattr(wp.asyncio,"sleep",AsyncMock(side_effect=lambda *args:revoke(db)))
    transport=Mock(side_effect=AssertionError("Network forbidden"))
    monkeypatch.setattr(wp.subprocess,"run",transport)
    with db() as s, pytest.raises(PublicationHeld):
        asyncio.run(wp.publish_to_wordpress(**PUBLISHERS[0][2],publication_check=publication_check(s,1)))
    transport.assert_not_called()


@pytest.mark.parametrize("module,name,kwargs",[PUBLISHERS[i] for i in (1,2,3,5)])
def test_allowed_explicit_permission_reaches_mocked_http(db,monkeypatch,module,name,kwargs):
    activate(db,True)
    publisher=importlib.import_module("app.services."+module)
    client=MockClient()
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client)
    if module=="cms_headless_service":
        monkeypatch.setattr(publisher,"cms_login",AsyncMock(return_value={"success":True,"token":"test-only"}))
    with db() as s: result=asyncio.run(getattr(publisher,name)(**kwargs,publication_check=publication_check(s,1)))
    assert result["success"] and client.calls


def test_inflight_request_is_not_claimed_cancellable(db,monkeypatch):
    from app.services.nextjs_publisher_service import publish_post_to_nextjs
    activate(db,True)
    # The request was already authorized/sent when a provider receives it.
    def handler(*args):
        revoke(db)
        return httpx.Response(200,json={"post_id":7,"post_url":"https://a.example/p"})
    client=MockClient(handler=handler)
    monkeypatch.setattr(httpx,"AsyncClient",lambda **kw:client)
    with db() as s:
        check=publication_check(s,1)
        assert asyncio.run(publish_post_to_nextjs(**PUBLISHERS[2][2],publication_check=check))["success"]
        with pytest.raises(PublicationHeld):
            asyncio.run(publish_post_to_nextjs(**PUBLISHERS[2][2],publication_check=check))
    assert len(client.calls)==1
