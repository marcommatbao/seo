"""Actual mounted routes, real JWT/session/SQLite, provider transport only mocked."""
import asyncio
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.routes import content, content_ai
from app.core.credentials import current_account_id
from app.models import database
from app.models.account import Account, Plan
from app.models.article import Article, SerpScoreHistory
from app.models.auth import User
from app.models.workspace import Workspace
from app.services.auth_service import AuthService
from app.services import web_scraper, content_scoring

PATH = '/api/v1/content/score?workspace_id=2'
HTML = (Path(__file__).parents[2] / 'docs/content-drafts/M3-01-DNS-POINTING.html').read_text()


@pytest.fixture
def http(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + str(tmp_path / 'workflow.db'), connect_args={'check_same_thread': False})
    for model in (Plan, Account, User, Workspace, Article, SerpScoreHistory):
        model.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(database, 'SessionLocal', sessions)
    monkeypatch.setattr(content_ai, 'SessionLocal', sessions)
    with sessions() as db:
        db.add(Plan(code='internal', name='Internal'))
        db.add_all([Account(id=i, name=f'Tenant {i}', slug=f'tenant-{i}', plan_code='internal', status='active') for i in (1, 2)])
        db.add_all([Workspace(id=2, name='Website', site_url='https://example.test', account_id=1), Workspace(id=3, name='Other', site_url='https://other.test', account_id=2)])
        db.add(User(id=1, email='staff@example.test', display_name='Test', password_hash='unused', role='superadmin', account_id=None, is_active=True))
        db.add(Article(id='draft', workspace_id=2, title='DNS: hướng dẫn trỏ tên miền về hosting', meta_title='DNS: hướng dẫn trỏ tên miền chính xác', meta_description='DNS ' + 'mô tả ' * 24, content_html=HTML, primary_keyword='DNS'))
        db.commit()
    def get_db():
        with sessions() as db:
            yield db
    app = FastAPI()
    app.dependency_overrides[database.get_db] = get_db
    app.include_router(content.router, prefix='/api/v1/content')
    app.include_router(content_ai.router, prefix='/api/content')
    c = TestClient(app)
    c.headers['Authorization'] = 'Bearer ' + AuthService.create_access_token({'sub': 'staff@example.test', 'pwv': AuthService.password_version('unused')})
    # JWT without JTI skips unrelated blacklist service; session claims still verified.
    import jwt
    from app.services.auth_service import SECRET_KEY, ALGORITHM
    claims = jwt.decode(c.headers['Authorization'][7:], SECRET_KEY, algorithms=[ALGORITHM])
    claims.pop('jti')
    c.headers['Authorization'] = 'Bearer ' + jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)
    yield c, sessions
    c.close()
    engine.dispose()


def body(**changes):
    return dict(html=HTML, keyword='DNS', language='vi', article_id='draft', **changes)


def test_real_scoring_and_nullable_serialization(http, monkeypatch):
    c, sessions = http
    seen = []
    async def serp(*args, **kwargs):
        seen.append((current_account_id(), kwargs))
        return {'organic_results': [{'url': 'https://example.test/dns', 'title': 'DNS hướng dẫn tên miền', 'description': 'DNS trỏ tên miền hosting'}], 'has_ai_overview': False}
    async def scrape(url, **kwargs):
        assert kwargs['max_content_chars'] is not None
        return {'scrape_status': 'done', 'word_count': 1200, 'headings': [{'text': 'DNS trỏ tên miền hosting'}], 'content_text': 'DNS trỏ tên miền hosting. Cấu hình máy chủ phân giải tên miền.'}
    monkeypatch.setattr(web_scraper, 'get_serp_data', serp)
    monkeypatch.setattr(web_scraper, 'scrape_url', scrape)
    r = c.post(PATH, json=body())
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['success'] and isinstance(data['total_score'], int)
    assert data['serp_benchmark']['avg_word_count'] == 1200
    assert data['serp_benchmark']['competitor_benchmark'][0]['estimated_word_count'] is None
    assert seen[0][0] == 1 and seen[0][1]['depth'] == 10
    assert '✓ Title' in data['breakdown'][0]['details']
    with sessions() as db:
        assert db.query(SerpScoreHistory).count() == 1
    r = c.post('/api/v1/content/rescore', json={'article_id': 'draft', 'workspace_id': 2})
    assert r.status_code == 200, r.text
    with sessions() as db:
        assert db.get(Article, 'draft').nlp_score_total is not None


@pytest.mark.parametrize('failure', ['missing', 'exception', 'timeout', 'scrape'])
def test_unavailable_has_no_fabricated_score(http, monkeypatch, failure):
    c, sessions = http
    async def serp(*a, **kw):
        assert current_account_id() == 1
        if failure == 'exception': raise RuntimeError('PRIVATE provider payload')
        if failure == 'timeout': await asyncio.sleep(.1)
        if failure == 'scrape': return {'organic_results': [{'url': 'https://example.test/dns'}]}
        return {'_no_provider': True}
    async def scrape(*a, **kw):
        raise RuntimeError('PRIVATE scrape payload')
    monkeypatch.setattr(content_scoring, 'SERP_TIMEOUT_SECONDS', .01)
    monkeypatch.setattr(web_scraper, 'get_serp_data', serp)
    monkeypatch.setattr(web_scraper, 'scrape_url', scrape)
    r = c.post(PATH, json=body())
    assert r.status_code == 200, r.text
    data = r.json()
    assert data['total_score'] is None and data['grade'] is None
    assert data['serp_benchmark']['provenance']['status'] == 'unavailable'
    assert isinstance(data['local_heuristic_score'], int)
    assert 'PRIVATE' not in r.text
    with sessions() as db: assert db.query(SerpScoreHistory).count() == 0


def test_permissions_and_safe_unexpected_error(http, monkeypatch, caplog):
    c, sessions = http
    async def explode(*a, **kw): raise RuntimeError('PRIVATE provider key')
    monkeypatch.setattr(content_scoring, 'score_content', explode)
    r = c.post(PATH, json=body())
    assert r.status_code == 500 and r.json()['detail']['code'] == 'CONTENT_SCORING_FAILED'
    assert 'PRIVATE' not in r.text + caplog.text
    assert c.post('/api/v1/content/score?workspace_id=3', json=body()).status_code == 404
    assert c.post('/api/v1/content/score', json={'html': HTML, 'keyword': 'DNS'}).status_code == 400
    with sessions() as db:
        user = db.get(User, 1); user.role = 'editor'; user.account_id = 2; db.commit()
    assert c.post(PATH, json=body()).status_code == 404
    c.headers.pop('Authorization')
    assert c.post(PATH, json=body()).status_code == 401


def test_writing_uses_workspace_scope_during_stream(http, monkeypatch):
    c, _ = http
    seen = []
    async def stream(**kwargs):
        seen.append(current_account_id())
        yield 'data: {"event":"chunk","text":"DNS"}\n\n'
        await asyncio.sleep(0)
        seen.append(current_account_id())
        yield 'data: {"event":"complete"}\n\n'
    monkeypatch.setattr(content_ai, 'stream_full_article', stream)
    r = c.post('/api/content/article/generate-ai?workspace_id=2', json={'title': 'DNS', 'primary_keyword': 'DNS'})
    assert r.status_code == 200, r.text
    assert 'complete' in r.text and seen == [1, 1]
    assert c.post('/api/content/article/generate-ai', json={'title': 'DNS', 'primary_keyword': 'DNS'}).status_code in (400, 422)


def test_pipeline_writing_complete_without_images_or_publish(http, monkeypatch):
    import json
    c, sessions = http
    seen = []
    async def stream(**kwargs):
        seen.append(current_account_id())
        yield 'data: ' + json.dumps({'event': 'complete', 'markdown': '# DNS\n\nNội dung hướng dẫn DNS.', 'image_prompts': [], 'links': {}, 'word_count': 8, 'h1_count': 1, 'h2_count': 0}) + '\n\n'
    monkeypatch.setattr(content_ai, 'stream_full_article', stream)
    r = c.post('/api/content/ai/generate-article?workspace_id=2', json={'title': 'DNS', 'primary_keyword': 'DNS', 'generate_images': False, 'upload_to_wp': False})
    assert r.status_code == 200, r.text
    events = [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith('data: ')]
    assert events[-1]['event'] == 'article_ready'
    assert seen == [1]
    # Generating content does not publish or persist a second article.
    with sessions() as db: assert db.query(Article).count() == 1


def test_scrape_deadline_and_top_ten(http, monkeypatch):
    c, _ = http
    calls = []
    async def serp(*a, **kw):
        return {'organic_results': [{'url': f'https://example.test/{i}'} for i in range(30)]}
    async def scrape(url, **kw):
        calls.append((url, kw['max_content_chars']))
        await asyncio.sleep(.1)
    monkeypatch.setattr(web_scraper, 'get_serp_data', serp)
    monkeypatch.setattr(web_scraper, 'scrape_url', scrape)
    monkeypatch.setattr(content_scoring, 'PAGE_TIMEOUT_SECONDS', .001)
    r = c.post(PATH, json=body(include_topic_coverage=False))
    assert r.status_code == 200, r.text
    assert len(calls) == 10 and all(cap == 50000 for _, cap in calls)
    assert r.json()['total_score'] is None


def test_editor_payload_metadata_and_localized_language(http, monkeypatch):
    c, _ = http
    languages = []
    async def serp(*a, **kw):
        languages.append(kw['language_code'])
        return {'_no_provider': True}
    monkeypatch.setattr(web_scraper, 'get_serp_data', serp)
    # Exact editorQuality shape, including null fields and metadata extras.
    payload = {'html': HTML, 'keyword': 'DNS', 'language': 'Tiếng Việt', 'site_url': None,
               'include_topic_coverage': True, 'article_id': None,
               'title': 'DNS hướng dẫn metadata chưa lưu', 'meta_title': 'DNS metadata từ editor', 'meta_description': ''}
    r = c.post(PATH, json=payload)
    assert r.status_code == 200, r.text
    assert '✓ Title' in r.json()['breakdown'][0]['details']
    payload['title'] = payload['meta_title'] = None
    assert c.post(PATH, json=payload).status_code == 200

    assert languages == ['vi', 'vi']


def test_image_alt_regex_does_not_crash_score(http, monkeypatch):
    c, _ = http
    async def serp(*a, **kw):
        return {'_no_provider': True}
    monkeypatch.setattr(web_scraper, 'get_serp_data', serp)
    for image in ['<img src="https://example.test/a.png" alt="DNS hướng dẫn">', '<img src="x" alt="Ảnh minh họa">', '<img src="x">']:
        payload = body(include_topic_coverage=False)
        payload['html'] += image
        response = c.post(PATH, json=payload)
        assert response.status_code == 200, response.text
        assert response.json()['success'] is True
