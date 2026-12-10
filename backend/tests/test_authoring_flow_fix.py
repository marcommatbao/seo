"""Authoring regression tests: isolated SQLite and mocked Gemini only."""
import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session, sessionmaker

from test_content_evidence_review import client
from app.api.routes import content_ai, articles
from app.core.credentials import current_account_id, tenant_scope
from app.core.gemini import GeminiNotConfigured
from app.models.article import Article
from app.models.content_planner import CPItem, ContentBrief
from app.services import gemini_brief


def run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize('failure,code', [(GeminiNotConfigured('SECRET'), 'GEMINI_NOT_CONFIGURED'), (RuntimeError('SECRET'), 'BRIEF_GENERATION_FAILED')])
def test_client_failure_terminal(monkeypatch, failure, code):
    def fail():
        raise failure
    monkeypatch.setattr(gemini_brief, '_get_client', fail)
    async def collect():
        return [json.loads(x[6:]) async for x in gemini_brief.stream_brief('kw', 'blog')]
    events = run(collect())
    assert events[-1]['event'] == 'error'
    assert events[-1]['terminal'] and not events[-1]['success']
    assert events[-1]['code'] == code
    assert 'SECRET' not in str(events)


@pytest.mark.parametrize('phase', ['open', 'iterate', 'failure', 'success'])
def test_provider_deadline_and_safe_events(monkeypatch, phase):
    async def response():
        if phase == 'iterate':
            await asyncio.sleep(1)
        if phase == 'failure':
            raise RuntimeError('SECRET')
        yield SimpleNamespace(text='{"title_suggestions":["OK"]}')
    async def open_stream(**kw):
        if phase == 'open':
            await asyncio.sleep(1)
        return response()
    monkeypatch.setattr(gemini_brief, 'BRIEF_DEADLINE_SECONDS', .02)
    monkeypatch.setattr(gemini_brief, 'BRIEF_IDLE_SECONDS', .01)
    monkeypatch.setattr(gemini_brief, '_get_client', lambda: SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content_stream=open_stream))))
    async def collect():
        return [json.loads(x[6:]) async for x in gemini_brief.stream_brief('kw', 'blog')]
    events = run(collect())
    assert events[-1]['terminal']
    assert events[-1]['success'] == (phase == 'success')
    if phase in ('open', 'iterate'):
        assert events[-1]['code'] == 'BRIEF_TIMEOUT'
    assert 'SECRET' not in str(events)


def test_scope_iteration_concurrency_and_close(monkeypatch):
    seen = []
    async def source(**kw):
        try:
            seen.append(current_account_id())
            await asyncio.sleep(0)
            assert current_account_id() == kw['keyword']
            yield 'first'
            seen.append(current_account_id())
            raise RuntimeError('closed')
        finally:
            seen.append(current_account_id())
    monkeypatch.setattr(content_ai, 'stream_brief', source)
    async def one(owner, close):
        with tenant_scope(account_id=99):
            stream = content_ai._workspace_brief_stream(owner, keyword=owner)
            assert await anext(stream) == 'first'
            assert current_account_id() == 99
            if close:
                await stream.aclose()
            else:
                with pytest.raises(RuntimeError):
                    await anext(stream)
            assert current_account_id() == 99
    async def both():
        await asyncio.gather(one(7, True), one(8, False))
    run(both())
    assert set(seen) == {7, 8}
    assert current_account_id() is None


def test_brief_guard_and_race(client, monkeypatch):
    _, engine = client
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(content_ai, 'SessionLocal', factory)
    with factory() as db:
        db.add(ContentBrief(item_id=1, workspace_id=2, title='Manual'))
        db.commit()
    payload = content_ai.BriefGenerateRequest(keyword='kw')
    with pytest.raises(HTTPException) as exc:
        run(content_ai.generate_brief_for_item(1, payload, 2))
    assert exc.value.status_code == 409
    revision = exc.value.detail['existing_brief_revision']
    payload.overwrite_existing = True
    payload.expected_brief_revision = revision
    seen = []
    async def source(**kw):
        seen.append(current_account_id())
        yield 'data: {"event":"complete","brief":{"title_suggestions":["AI"]}}\n\n'
    monkeypatch.setattr(content_ai, 'stream_brief', source)
    response = run(content_ai.generate_brief_for_item(1, payload, 2))
    # Manual changes after approval must survive stream completion.
    with factory() as db:
        db.query(ContentBrief).first().title = 'Edited after approval'
        db.commit()
    async def collect():
        return [x async for x in response.body_iterator]
    assert 'BRIEF_SAVE_CONFLICT' in ''.join(run(collect()))
    with factory() as db:
        assert db.query(ContentBrief).first().title == 'Edited after approval'
    assert seen == [1]


@pytest.mark.parametrize('link', ['forward', 'reverse', 'both'])
def test_save_draft_duplicate_actual_route(client, monkeypatch, link):
    c, engine = client
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(articles, 'SessionLocal', factory)
    monkeypatch.setattr(articles, 'assert_workspace_access', lambda *a: None)
    c.app.include_router(articles.router)
    with Session(engine) as db:
        db.add(Article(id='existing', workspace_id=2, planner_item_id=1 if link != 'forward' else None, title='Keep'))
        if link != 'reverse':
            db.get(CPItem, 1).article_id = 'existing'
        db.commit()
    result = c.post('/save-draft', json={'workspace_id': 2, 'planner_item_id': 1, 'title': 'Duplicate'})
    assert result.status_code == 409, result.text
    assert result.json()['detail']['existing_article_id'] == 'existing'
    with Session(engine) as db:
        assert db.query(Article).count() == 1
        assert db.get(Article, 'existing').title == 'Keep'


def test_save_draft_create_then_update_envelope(client, monkeypatch):
    c, engine = client
    monkeypatch.setattr(articles, 'SessionLocal', sessionmaker(bind=engine))
    monkeypatch.setattr(articles, 'assert_workspace_access', lambda *a: None)
    c.app.include_router(articles.router)
    r = c.post('/save-draft', json={'workspace_id': 2, 'planner_item_id': 1, 'title': 'First'})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['success'] and data['is_new']
    article_id = data['article_id']
    with Session(engine) as db:
        assert db.get(CPItem, 1).article_id == article_id
        assert db.get(Article, article_id).planner_item_id == 1
    r = c.post('/save-draft', json={'workspace_id': 2, 'article_id': article_id, 'title': 'Updated'})
    assert r.status_code == 200, r.text
    assert not r.json()['is_new']
    assert c.post('/save-draft', json={'workspace_id': 2, 'planner_item_id': 1}).status_code == 409


@pytest.mark.parametrize('route', ['/brief/generate', '/items/1/brief/generate-ai'])
def test_http_workspace_owner_and_denial(client, monkeypatch, route):
    from app.middleware.auth_middleware import get_current_user_or_api_key, get_current_active_user
    from sqlalchemy import text
    c, engine = client
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(content_ai, 'SessionLocal', factory)
    import app.models.database as database
    monkeypatch.setattr(database, 'SessionLocal', factory)
    c.app.include_router(content_ai.router, prefix='/authoring')
    route = '/authoring' + route
    user = SimpleNamespace(id=7, role='superadmin', account_id=None, workspace_ids=[])
    c.app.dependency_overrides[get_current_user_or_api_key] = lambda: user
    c.app.dependency_overrides[get_current_active_user] = lambda: user
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO accounts VALUES (7, 'active')"))
        conn.execute(text('UPDATE workspaces SET account_id=7 WHERE id=2'))
    seen = []
    async def source(**kw):
        seen.append(current_account_id())
        yield 'data: {"event":"error","terminal":true,"success":false}\n\n'
    monkeypatch.setattr(content_ai, 'stream_brief', source)
    assert c.post(route + '?workspace_id=2', json={'keyword':'kw'}).status_code == 200
    assert seen == [7]
    assert current_account_id() is None
    # Legacy NULL owner resolves safely to the internal account.
    with engine.begin() as conn:
        conn.execute(text('UPDATE workspaces SET account_id=NULL WHERE id=2'))
    assert c.post(route + '?workspace_id=2', json={'keyword':'kw'}).status_code == 200
    assert seen == [7, 1]
    with engine.begin() as conn:
        conn.execute(text('UPDATE workspaces SET account_id=99 WHERE id=2'))
    assert c.post(route + '?workspace_id=2', json={'keyword':'kw'}).status_code == 409
    assert c.post(route + '?workspace_id=999', json={'keyword':'kw'}).status_code == 404
    user.role = 'editor'
    user.account_id = 1
    user.workspace_ids = [1]
    assert c.post(route + '?workspace_id=2', json={'keyword':'kw'}).status_code in (403,404)
    assert seen == [7,1]


def test_explicit_replace_and_first_create_persist(client, monkeypatch):
    _, engine = client
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(content_ai, 'SessionLocal', factory)
    async def source(**kw):
        yield 'data: {"event":"complete","terminal":true,"success":true,"brief":{"title_suggestions":["AI"]}}\n\n'
    monkeypatch.setattr(content_ai, 'stream_brief', source)
    async def generate(payload):
        response = await content_ai.generate_brief_for_item(1, payload, 2)
        return [json.loads(x[6:]) async for x in response.body_iterator]
    events = run(generate(content_ai.BriefGenerateRequest(keyword='kw')))
    assert events[-1]['saved'] and events[-1]['success']
    with factory() as db:
        brief = db.query(ContentBrief).first()
        assert brief.title == 'AI'
        brief.title = 'Manual'
        db.commit()
        revision = content_ai._brief_revision(brief)
    events = run(generate(content_ai.BriefGenerateRequest(keyword='kw', overwrite_existing=True, expected_brief_revision=revision)))
    assert events[-1]['saved']
    with factory() as db:
        assert db.query(ContentBrief).count() == 1
        assert db.query(ContentBrief).first().title == 'AI'
