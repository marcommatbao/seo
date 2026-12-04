"""Named regressions, run in a separate process from foundation tests.

Unchanged production functions are source-isolated from app.main/config imports.
Stale-message/claim assertions retain the existing group D safety requirements.
"""
import asyncio
import logging
import sys
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from types import ModuleType, SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from test_foundation import Base, Workspace, Article, load_function, task_namespace

@pytest.fixture
def db(tmp_path,monkeypatch):
    engine=create_engine(f"sqlite:///{tmp_path}/regressions.sqlite")
    Base.metadata.create_all(engine)
    factory=sessionmaker(bind=engine)
    import app.models.database as database
    monkeypatch.setattr(database,"SessionLocal",factory,raising=False)
    with factory() as s:
        s.add(Workspace(id=1,name="Allowed fixture",site_url="https://a.example",is_active=True,publishing_enabled=True))
        s.commit()
    yield factory
    engine.dispose()


def add_article(factory,aid,status="scheduled",when=-60):
    with factory() as s:
        s.add(Article(id=aid,workspace_id=1,title=aid,status=status,
                      scheduled_at=datetime.now(timezone.utc)+timedelta(seconds=when)))
        s.commit()


@pytest.mark.parametrize("state,when",[("draft",-60),("scheduled",3600),("published",-60),("publishing",-60)])
def test_stale_message_does_not_claim_or_publish(db,state,when):
    add_article(db,"stale",state,when)
    fn=load_function("tasks.py","publish_scheduled_article",task_namespace(db))
    fn(None,"stale")
    with db() as s: assert s.get(Article,"stale").status==state


def test_held_stale_message_does_not_reset_another_inflight_claim(db):
    add_article(db,"inflight","publishing")
    with db() as s: s.get(Workspace,1).publishing_enabled=False;s.commit()
    fn=load_function("tasks.py","publish_scheduled_article",task_namespace(db))
    fn(None,"inflight")
    with db() as s: assert s.get(Article,"inflight").status=="publishing"


def test_scheduler_claims_current_row_after_another_article_cancelled(db,monkeypatch):
    add_article(db,"A",when=-120);add_article(db,"B")
    published=[]
    async def publish(aid,workspace_id,**kwargs):
        published.append(aid)
        with db() as s:
            if aid=="A":
                b=s.get(Article,"B");b.status="draft";b.scheduled_at=None
            s.get(Article,aid).status="published"
            s.commit()
    # Import packages only, not the route module or its settings graph.
    import app.api.routes
    module=ModuleType("app.api.routes.articles");module._direct_publish=publish
    monkeypatch.setitem(sys.modules,module.__name__,module)
    monkeypatch.setattr(app.api.routes,"articles",module,raising=False)
    tenant=SimpleNamespace(active_workspace_ids=lambda s,ids:ids,workspace_job=lambda *args:nullcontext())
    monkeypatch.setitem(sys.modules,"app.services.tenant_jobs",tenant)
    fn=load_function("services/publish_scheduler.py","_run_due_publishes",
        dict(SessionLocal=db,Article=Article,datetime=datetime,timezone=timezone,logger=logging.getLogger("test")))
    asyncio.run(fn())
    assert published==["A"]
    with db() as s: assert s.get(Article,"B").status=="draft"


def test_hold_does_not_starve_other_workspaces_calendar_batch(db,monkeypatch):
    from app.models.calendar import CalendarEntry
    from app.services import publisher_service as publisher
    from unittest.mock import AsyncMock
    with db() as s:
        s.add(Workspace(id=2,name="Held",site_url="https://held.example",is_active=True))
        # Credentials are synthetic and use legacy test prefix; no key/config load.
        s.get(Workspace,1).platform_type="nextjs"
        s.get(Workspace,1).nextjs_api_url="https://a.example"
        s.get(Workspace,1).nextjs_api_key="plain:synthetic"
        s.commit()
        for i in range(12):
            s.add(CalendarEntry(workspace_id=2,title=f"held {i}",keyword="k",month="2026-12",
                status="approved",content_html="b",scheduled_date=datetime.now(timezone.utc)-timedelta(days=2)))
        s.add(CalendarEntry(workspace_id=1,title="Allowed",keyword="k",month="2026-12",
            status="approved",content_html="b",scheduled_date=datetime.now(timezone.utc)-timedelta(days=1)))
        s.commit()
    # Avoid credential/config read by providing a test-only decrypt adapter.
    key_manager=ModuleType("app.core.key_manager")
    key_manager.key_manager=SimpleNamespace(decrypt_value=lambda v:v.removeprefix("plain:"),encryption_enabled=True,encrypt_value=lambda v:v)
    monkeypatch.setitem(sys.modules,key_manager.__name__,key_manager)
    from app.services import nextjs_publisher_service as nextjs
    publish=AsyncMock(return_value={"success":False,"error":"mock failure"})
    monkeypatch.setattr(nextjs,"publish_post_to_nextjs",publish)
    with db() as s:
        result=asyncio.run(publisher.process_publish_queue(s))
        assert result["held"]==12 and result["processed"]==1
        assert s.query(CalendarEntry).filter(CalendarEntry.workspace_id==2,CalendarEntry.status=="approved").count()==12
        assert s.query(CalendarEntry).filter(CalendarEntry.workspace_id==2,CalendarEntry.retry_count!=0).count()==0
    assert publish.await_count==1
