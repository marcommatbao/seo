"""Real ORM + FastAPI/JWT regression; all databases and transports are isolated."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import articles, content_planner
from app.models.database import Base, get_db
from app.models.account import Account, Plan
from app.models.auth import User
from app.models.workspace import Workspace
from app.models.article import Article
from app.models.content_planner import ContentPlan, CPItem, ContentBrief, CPComment, CPActivity
from app.services.auth_service import AuthService
from app.services import content_quality_free as quality, scheduling

BODY = '<p>Actual linked article body has enough words to measure local readability and compare with published articles.</p>'


@pytest.fixture
def api(monkeypatch):
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    tables = [Plan, Account, Workspace, User, ContentPlan, CPItem, ContentBrief, CPComment, CPActivity, Article]
    Base.metadata.create_all(engine, tables=[m.__table__ for m in tables])
    factory = sessionmaker(bind=engine)
    app = FastAPI()
    app.include_router(content_planner.router, prefix='/content-planner')
    app.include_router(articles.router, prefix='/articles')
    def db_dependency():
        with factory() as db:
            yield db
    app.dependency_overrides[get_db] = db_dependency
    monkeypatch.setattr(articles, 'SessionLocal', factory)
    def forbidden(*a, **kw):
        raise AssertionError('No provider/broker network allowed')
    monkeypatch.setattr(httpx.AsyncClient, 'send', forbidden)
    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', forbidden)
    monkeypatch.setattr(quality, 'check_with_gptzero', forbidden)
    monkeypatch.setattr(quality, 'check_with_gemini', forbidden)
    with factory() as db:
        db.add_all([Workspace(id=2, name='fixture', site_url='https://fixture.invalid', is_active=True, publishing_enabled=False),
                    Workspace(id=3, name='unassigned', site_url='https://other.invalid'),
                    Workspace(id=4, account_id=99, name='foreign', site_url='https://foreign.invalid')])
        user = User(id=1, email='fixture@example.invalid', display_name='Fixture', password_hash='fixture', role='editor', workspace_ids=[2])
        db.add(user)
        db.add(ContentPlan(id=1, workspace_id=2, name='fixture', month='2026-12'))
        db.add(CPItem(id=2, workspace_id=2, plan_id=1, article_id='actual', title='NOT BODY', notes='SECRET_NOTES ' * 20))
        db.add(ContentBrief(item_id=2, workspace_id=2, title='Actual model without content_html'))
        db.add(Article(id='actual', workspace_id=2, planner_item_id=2, title='Real draft', content_html=BODY))
        db.commit()
        token = AuthService.create_staff_token(user, ['pwd'])
    with TestClient(app) as client:
        client.headers['Authorization'] = 'Bearer ' + token
        yield client, factory
    engine.dispose()


def check(client, workspace=2, item=2):
    return client.post(f'/content-planner/items/{item}/quality-check?workspace_id={workspace}')


def test_real_brief_linked_body_and_exact_contract(api):
    client, factory = api
    with factory() as db:
        assert not hasattr(db.query(ContentBrief).first(), 'content_html')
    response = check(client)
    assert response.status_code == 200, response.text
    data = response.json()
    assert set(data) == {'article_id', 'content_hash', 'checked_at', 'internal_similarity', 'ai_score', 'human_score',
                         'plagiarism_score', 'verdict', 'flagged_count', 'flagged_sentences', 'error', 'provenance', 'readability', 'source'}
    assert data['article_id'] == 'actual'
    assert data['content_hash'] == hashlib.sha256(BODY.encode()).hexdigest()
    assert datetime.fromisoformat(data['checked_at']).tzinfo
    assert data['ai_score'] is data['human_score'] is data['plagiarism_score'] is data['internal_similarity'] is None
    assert data['verdict'] == 'unavailable' and data['source'] == 'local_deterministic'
    assert data['readability']['word_count'] == len(BODY.replace('<p>', '').replace('</p>', '').split())
    assert data['provenance']['similarity']['comparison_count'] == 0
    assert data['provenance']['similarity']['status'] == 'unavailable'
    assert data['flagged_sentences'] == [] and data['flagged_count'] == 0 and data['error'] is None
    with factory() as db:
        assert db.get(Article, 'actual').content_html == BODY
        activity = db.query(CPActivity).one()
        assert activity.action == 'quality_checked'
        assert 'SECRET' not in activity.new_value and BODY not in activity.new_value
        assert db.get(Workspace, 2).publishing_enabled is False
    # The browser regression consumes this exact endpoint response when requested.
    import os
    if os.environ.get('QUALITY_RESPONSE_FIXTURE'):
        Path(os.environ['QUALITY_RESPONSE_FIXTURE']).write_text(json.dumps(data))


@pytest.mark.parametrize('mode', ['plan', 'article_workspace', 'reverse', 'foreign_reverse', 'shared'])
def test_crosslinks_fail_closed(api, mode):
    client, factory = api
    with factory() as db:
        item, article = db.get(CPItem, 2), db.get(Article, 'actual')
        if mode == 'plan': db.get(ContentPlan, 1).workspace_id = 3
        if mode == 'article_workspace': article.workspace_id = 3
        if mode == 'reverse': article.planner_item_id = None
        if mode == 'foreign_reverse': db.add(Article(id='foreign', workspace_id=4, planner_item_id=2, content_html=BODY))
        if mode == 'shared': db.add(CPItem(id=8, workspace_id=3, article_id='actual', title='foreign item'))
        db.commit()
    response = check(client)
    assert response.status_code == 409
    assert response.json()['detail']['code'] == 'ARTICLE_LINK_CONFLICT'
    with factory() as db: assert db.query(CPActivity).count() == 0


@pytest.mark.parametrize('body', ['', None, '<p>tiny</p>', '<script>' + 'hidden ' * 50 + '</script>'])
def test_empty_short_does_not_fall_back_to_notes(api, body):
    client, factory = api
    with factory() as db:
        db.get(Article, 'actual').content_html = body
        db.commit()
    response = check(client)
    assert response.status_code == 422
    assert response.json()['detail']['code'] == 'ARTICLE_CONTENT_TOO_SHORT'


@pytest.mark.parametrize("link", [None, "absent"])
def test_unlinked_requires_draft(api, link):
    client, factory = api
    with factory() as db:
        db.get(CPItem, 2).article_id = link
        db.get(Article, 'actual').planner_item_id = None
        db.commit()
    response = check(client)
    assert response.status_code == 409
    assert response.json()['detail']['code'] == 'ARTICLE_DRAFT_REQUIRED'


def test_scope_and_auth(api):
    client, _ = api
    assert check(client, workspace=3).status_code == 403
    assert check(client, workspace=4).status_code == 404
    assert check(client, item=999).status_code == 404
    client.headers.pop('Authorization')
    assert check(client).status_code == 401
    assert client.get('/articles/scheduling-capability?workspace_id=2').status_code == 401


def test_corpus_actual_bodies_published_workspace_bounded(api):
    client, factory = api
    with factory() as db:
        db.add_all([Article(id=f'p{i:03}', workspace_id=2, status='published', content_html=BODY) for i in range(55)])
        db.add(Article(id='foreign', workspace_id=4, status='published', content_html=BODY))
        db.add(Article(id='draft', workspace_id=2, status='draft', content_html=BODY))
        db.commit()
    data = check(client).json()
    assert data['plagiarism_score'] == 100
    assert data['provenance']['similarity']['comparison_count'] == 50
    with factory() as db:
        for row in db.query(Article).filter(Article.status == 'published', Article.workspace_id == 2):
            row.content_html = 'Completely different corpus with unrelated vocabulary about gardening vegetables'
        db.commit()
    assert check(client).json()['plagiarism_score'] == 0


def test_capability_hold_structured_and_no_worker_inspection(api, monkeypatch):
    client, factory = api
    def forbidden(*a): raise AssertionError('held workspace must not inspect worker')
    monkeypatch.setattr(scheduling, 'capability', forbidden)
    response = client.get('/articles/scheduling-capability?workspace_id=2')
    assert response.status_code == 409
    assert response.json() == {'detail': {'ready': False, 'code': 'WORKSPACE_PUBLICATION_HELD', 'message': 'Workspace chưa được cho phép xuất bản'}}
    assert client.get('/articles/scheduling-capability?workspace_id=3').status_code == 403
    assert client.get('/articles/scheduling-capability?workspace_id=4').status_code == 404
    with factory() as db: assert db.get(Workspace, 2).publishing_enabled is False


def test_capability_worker_reason_distinct(api, monkeypatch):
    import sys
    client, factory = api
    with factory() as db:
        db.get(Workspace, 2).publishing_enabled = True
        db.commit()
    monkeypatch.setitem(sys.modules, 'app.celery_app', SimpleNamespace(celery_app=None))
    response = client.get('/articles/scheduling-capability?workspace_id=2')
    assert response.status_code == 200
    assert response.json()['ready'] is False
    assert response.json()['code'] == 'PUBLISH_WORKER_UNAVAILABLE'
