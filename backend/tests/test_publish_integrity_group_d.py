"""Audit group D (C20, C21, C28, C43): scheduled publishing must only publish
an article that is still scheduled and due, exactly once, never into a
deactivated workspace; JSON-LD must not break out of its <script>."""
import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models.database as database
from app.models.database import Base
from app.models.workspace import Workspace
from app.models.article import Article
import app.models.content_planner as _cp  # noqa: F401  (FK target of articles)


# ── C28 ───────────────────────────────────────────────────────────────

def test_jsonld_cannot_close_script_element():
    from app.services.schema_generator_service import inject_schema_script
    payload = {"@type": "FAQPage", "a": "x</script><img src=y onerror=alert(1)>&z"}
    out = inject_schema_script("<p>body</p>", json.dumps(payload, ensure_ascii=False))
    assert out.lower().count("</script") == 1
    inner = out.split('<script type="application/ld+json">')[1].split("</script>")[0]
    assert json.loads(inner) == payload


# ── shared DB fixture ─────────────────────────────────────────────────

@pytest.fixture()
def db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path}/p.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    s = Session()
    s.add_all([Workspace(id=1, name="A", site_url="https://a.example", is_active=True),
               Workspace(id=2, name="Gone", site_url="https://g.example", is_active=False)])
    s.commit()
    return Session


def _article(Session, aid, ws=1, status="scheduled", when=-60):
    s = Session()
    s.add(Article(id=aid, workspace_id=ws, title=aid, status=status,
                  scheduled_at=datetime.now(timezone.utc) + timedelta(seconds=when)))
    s.commit(); s.close()


def _status(Session, aid):
    s = Session(); st = s.get(Article, aid).status; s.close(); return st


def _run_task(aid):
    from app.tasks import publish_scheduled_article
    fn = getattr(publish_scheduled_article, "run", None) or publish_scheduled_article
    fn(aid)


# ── C21: stale Celery message ─────────────────────────────────────────

def test_stale_message_for_cancelled_article_is_noop(db):
    _article(db, "cancelled", status="draft")
    _run_task("cancelled")
    assert _status(db, "cancelled") == "draft"


def test_message_for_rescheduled_later_article_is_noop(db):
    _article(db, "later", when=3600)
    _run_task("later")
    assert _status(db, "later") == "scheduled"


# ── C20: deactivated workspace ────────────────────────────────────────

def test_due_article_in_deactivated_workspace_is_not_published(db):
    _article(db, "gone", ws=2)
    _run_task("gone")
    s = db(); a = s.get(Article, "gone")
    assert a.status == "failed" and "tắt" in (a.error_message or "")
    s.close()


def test_cannot_schedule_into_deactivated_workspace(db):
    from app.api.routes.articles import _require_active_workspace
    s = db()
    _require_active_workspace(s, 1)
    with pytest.raises(HTTPException):
        _require_active_workspace(s, 2)


# ── C43: APScheduler loop claims the CURRENT row ──────────────────────

def test_scheduler_loop_skips_article_cancelled_mid_run(db, monkeypatch):
    import app.api.routes.articles as articles
    from app.services import publish_scheduler
    _article(db, "A", when=-120)
    _article(db, "B", when=-60)
    published = []

    async def fake_direct_publish(aid, ws_id, category_id=None, hienthi=None):
        published.append(aid)
        if aid == "A":
            s = db(); b = s.get(Article, "B"); b.status = "draft"; b.scheduled_at = None; s.commit(); s.close()
        s = db(); s.get(Article, aid).status = "published"; s.commit(); s.close()
    monkeypatch.setattr(articles, "_direct_publish", fake_direct_publish)
    monkeypatch.setattr(publish_scheduler, "SessionLocal", db)
    asyncio.run(publish_scheduler._run_due_publishes())
    assert published == ["A"]
    assert _status(db, "B") == "draft"
