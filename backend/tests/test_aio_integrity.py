"""Offline integrity regression: fixture cache, SQLite memory, isolated router."""
import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.services.ai_visibility_service import AIVisibilityService
from app.services.aio_integrity import observation_fields, keyword_row


def check(data):
    return asyncio.run(AIVisibilityService()._check_google_aio(
        'query', 'Brand', 'matbao.net', ['competitor.test'], {} if data is None else {'query': data}))


@pytest.mark.parametrize('url', ['https://evilmatbao.net/', 'https://matbao.net.evil.test/',
    'https://evil.test/?q=matbao.net', 'https://matbao.net@evil.test/'])
def test_decoy_not_citation(url):
    r = check(dict(has_ai_overview=True, references=[{'url': url}], references_complete=True))
    assert r['has_ai_overview'] is True and r['is_cited'] is not True


def test_competitor_feature_not_brand():
    r = check(dict(has_ai_overview=True, references=[{'url': 'https://competitor.test/page'}],
        references_complete=True, aio_text='Other companies provide hosting.'))
    assert r['has_ai_overview'] is True
    assert r['is_cited'] is False and r['is_mentioned'] is False
    assert r['competitor_aio_domains'] == ['competitor.test']


@pytest.mark.parametrize('complete,expected', [(True, False), (False, None), (None, None)])
def test_empty_references(complete, expected):
    r = check(dict(has_ai_overview=True, references=[], references_complete=complete))
    assert r['has_ai_overview'] is True and r['is_cited'] is expected
    assert r['is_mentioned'] is None


def test_citation_is_not_mention_and_safe_storage():
    r = check(dict(has_ai_overview=True, references=[{'url':'https://www.matbao.net/page?token=secret#secret',
        'headers': 'secret'}], aio_text='Other answer.'))
    assert r['is_cited'] is True and r['is_mentioned'] is False
    assert 'secret' not in str(r)
    r = check(dict(has_ai_overview=True, references=[], aio_text='Brand is mentioned.'))
    assert r['is_mentioned'] is True and r['is_cited'] is None


def test_successful_absence():
    r = check(dict(has_ai_overview=False))
    assert r['measurement_status'] == 'observed' and r['has_ai_overview'] is False
    assert r['is_cited'] is False and r['real_call_verified'] is True


@pytest.mark.parametrize('data,reason', [(None,'missing_cache'),
    ({'check_failed':True,'error_reason':'quota_exhausted'},'quota_exhausted'),
    ({'check_failed':True,'error_reason':'password=secret'},'provider_check_failed')])
def test_unavailable_and_not_verified(data,reason):
    r = check(data)
    assert r['has_ai_overview'] is None and r['is_cited'] is None
    assert r['error_reason'] == reason and not r['real_call_verified']
    rows = asyncio.run(AIVisibilityService()._check_all_providers('query','Brand','matbao.net',
        aio_cache={} if data is None else {'query':data}, engines=['ai_overview']))
    assert len(rows) == 1 and rows[0]['real_call_verified'] is False


def test_reload_and_real_router_mapping():
    from app.models.ai_visibility import AIVisibilityResult, AIVisibilitySnapshot, AIVisibilityTopic
    from app.models.database import get_db
    from app.api.routes.ai_visibility import router
    from app.middleware.auth_middleware import get_current_user_or_api_key
    from fastapi import FastAPI
    from sqlalchemy.pool import StaticPool
    from app.models.account import Plan, Account
    from app.models.auth import User
    from app.models.workspace import Workspace
    engine = create_engine('sqlite:///:memory:', poolclass=StaticPool,
        connect_args={'check_same_thread': False})
    for model in (Plan, Account, User, Workspace, AIVisibilitySnapshot, AIVisibilityTopic, AIVisibilityResult):
        model.__table__.create(engine)
    with Session(engine) as db:
        snap = AIVisibilitySnapshot(workspace_id=1, brand_name='Brand')
        db.add(snap); db.flush()
        for data in (dict(has_ai_overview=True,references=[],references_complete=True), None):
            r = check(data)
            db.add(AIVisibilityResult(snapshot_id=snap.id,workspace_id=1,prompt=r['prompt'],
                platform='ai_overview',is_mentioned=r['is_mentioned'],is_cited=r['is_cited'],
                **observation_fields(r)))
        db.add(AIVisibilityResult(snapshot_id=snap.id,workspace_id=1,prompt='legacy',
            platform='ai_overview',is_mentioned=False,is_cited=False))
        db.commit(); db.expunge_all()
        stored = db.query(AIVisibilityResult).order_by(AIVisibilityResult.id).all()
        assert keyword_row(stored[0])['has_ai_overview'] is True
        assert stored[0].source_references == [] and stored[0].observed_at is not None
        assert stored[1].is_cited is None
        app = FastAPI(); app.include_router(router)
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_current_user_or_api_key] = lambda: SimpleNamespace(
            id=1, role='viewer', workspace_ids=[1], is_active=True)
        async def request():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
                return await client.get('/api/v1/geo/visibility/aio-keywords?workspace_id=1')
        response = asyncio.run(request())
        assert response.status_code == 200
        rows = response.json()
        assert rows[0]['has_ai_overview'] is True and rows[0]['is_cited'] is False
        legacy = next(r for r in rows if r['keyword']=='legacy')
        assert legacy['has_ai_overview'] is None and legacy['is_cited'] is None
        assert not legacy['feature_denominator_eligible'] and legacy['priority_score'] is None
        assert rows[0]['citation_denominator_eligible']
    engine.dispose()


def test_migration_idempotent_and_no_backfill():
    spec = importlib.util.spec_from_file_location('migration', Path(__file__).parents[1]/'migrations/003_aio_integrity.py')
    migration = importlib.util.module_from_spec(spec); spec.loader.exec_module(migration)
    engine = create_engine('sqlite:///:memory:')
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE ai_visibility_results (id INTEGER PRIMARY KEY, is_cited BOOLEAN)'))
        conn.execute(text('INSERT INTO ai_visibility_results (id,is_cited) VALUES (1,0)'))
        migration.run_migration(conn); migration.run_migration(conn)
        assert conn.execute(text('SELECT has_ai_overview, measurement_status FROM ai_visibility_results')).one() == (None,None)
    engine.dispose()


@pytest.mark.parametrize('mode', ['quota', 'request', 'absent', 'present', 'malformed'])
def test_provider_adapter_without_paid_calls(mode):
    from app.services.dataforseo_service import DataForSEOService
    class FixtureProvider(DataForSEOService):
        @property
        def _configured(self):
            return True
    provider = object.__new__(FixtureProvider)
    async def fake_post(*args):
        if mode == 'request':
            raise RuntimeError('credential secret must not escape')
        if mode == 'quota':
            return {'tasks':[{'data':{'keyword':'query'},'status_code':40200,'result':None}]}
        items = [] if mode == 'absent' else [{'type':'ai_overview','references':[]}]
        return {'tasks':[{'data':{'keyword':'query'},'status_code':20000,
            'result':[{'items':items} if mode != 'malformed' else {}]}]}
    provider._post = fake_post
    cache = asyncio.run(provider.check_serp_ai_overview(['query']))
    r = asyncio.run(AIVisibilityService()._check_google_aio('query','Brand','matbao.net',[],cache))
    if mode in ('quota','request','malformed'):
        assert r['has_ai_overview'] is None and not r['real_call_verified']
        assert r['error_reason'] in ('provider_request_failed','provider_task_failed','provider_status_40200')
        assert 'secret' not in str(r)
    else:
        assert r['has_ai_overview'] is (mode == 'present')
        if mode == 'present':
            assert r['is_cited'] is None  # Existing parser cannot prove complete references.


def test_aggregate_citation_ratio_excludes_legacy_positive_from_numerator():
    measured = dict(platform='ai_overview', measurement_status='observed',
                    has_ai_overview=True, is_cited=False, is_mentioned=False)
    legacy = dict(platform='ai_overview', measurement_status='legacy_unknown',
                  has_ai_overview=None, is_cited=True, is_mentioned=True)
    baseline = AIVisibilityService._calculate_metrics([measured], ['query'])
    mixed = AIVisibilityService._calculate_metrics([measured, legacy], ['query'])
    assert mixed['geo_score'] == baseline['geo_score'] == 0
    assert mixed['total_citations'] == mixed['total_mentions'] == 0
    assert mixed['measurement_coverage']['citation_valid_count'] == 1


@pytest.mark.parametrize('value', [
    None, '', 'x' * 2049, 'https://google.com/url?bad',
    'https://google.com/url?q=%ZZ', 'https://google.com/url?%71=SECRET',
    'https://google.com/url?q=https%3A%2F%2Fsecret.test',
    'https://google.com/url?' + '&'.join('q=SECRET' for _ in range(17)),
    'https://google.com/url?q=SECRET+VALUE', 'https://google.com/url?=SECRET',
    'https://xn--invalid-.test/url',
    'https://google.com/url?q=x&&url=y', 'https://google.com/url?q=x;url=y',
    'https://user:SECRET@google.com/url?q=x', 'https://127.0.0.1/url',
    'https://[::1]/url', 'https://bad_host.test/url',
])
def test_structure_invalid_closed(value):
    from app.services.aio_integrity import reference_url_structure
    assert reference_url_structure(value) == dict(
        classification='invalid', hostname=None, query_present=False, query_keys=[])


@pytest.mark.parametrize('url,kind,hostname', [
    ('https://GOOGLE.com/url?q=SECRET&url=SECRET&private=SECRET#SECRET', 'google_intermediary', 'google.com'),
    ('https://www.google.com/goto?q=SECRET', 'google_intermediary', 'www.google.com'),
    ('https://google.com/url/','other_google','google.com'),
    ('https://google.com/search','other_google','google.com'),
    ('https://google.com.evil.test/url','direct_candidate','google.com.evil.test'),
    ('https://evilgoogle.com/url','direct_candidate','evilgoogle.com'),
    ('https://news.google.com/url','direct_candidate','news.google.com'),
    ('https://bücher.test/path','direct_candidate','xn--bcher-kva.test'),
])
def test_structure_fixed_schema_no_values(url, kind, hostname):
    import json
    from app.services.aio_integrity import reference_url_structure
    result = reference_url_structure(url)
    assert result['classification'] == kind and result['hostname'] == hostname
    assert set(result) == {'classification', 'hostname', 'query_present', 'query_keys'}
    assert 'SECRET' not in json.dumps(result)
    assert set(result['query_keys']) <= {'q', 'url'}


def test_structure_exact_bounds():
    from app.services.aio_integrity import reference_url_structure as structure
    assert structure('https://example.test/?' + '&'.join('q=x' for _ in range(16)))['classification'] == 'direct_candidate'
    prefix = 'https://example.test/'
    assert structure(prefix + 'x' * (2048-len(prefix)))['classification'] == 'direct_candidate'
    assert structure(prefix + 'x' * (2049-len(prefix)))['classification'] == 'invalid'
