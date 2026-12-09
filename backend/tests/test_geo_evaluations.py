"""Isolated SQLite API tests. Never starts main application or provider clients."""
from types import SimpleNamespace
from copy import deepcopy
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.api.routes.ai_visibility import router
from app.models.database import get_db
from app.middleware.auth_middleware import get_current_active_user
from app.geo_evaluations.models import GEOEvaluation, GEOEvaluationBatch
from app.geo_evaluations.prepare_import import convert

BASE = '/api/v1/geo/visibility/evaluations'


def payload(workspaces=(1, 2)):
    return {'name': 'Evaluation', 'batches': [
        {'source_id': f'batch-{wid}', 'workspace_id': wid, 'brand_name': 'Brand', 'domain': 'example.org',
         'expected_platforms': ['gemini', 'ai_overview'], 'observations': [
             {'prompt': f'question-{wid}', 'platform': 'gemini', 'is_mentioned': False, 'is_cited': True,
              'model': 'test', 'checked_at': '2026-12-09T09:00:00+00:00'},
             {'prompt': f'question-{wid}', 'platform': 'ai_overview', 'measurement_status': 'observed',
              'has_ai_overview': True, 'is_mentioned': None, 'is_cited': None}]}
        for wid in workspaces]}


@pytest.fixture
def client(tmp_path):
    engine = create_engine('sqlite:///' + str(tmp_path / 'reports.db'), connect_args={'check_same_thread': False})
    GEOEvaluation.__table__.create(engine)
    GEOEvaluationBatch.__table__.create(engine)
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE accounts (id INTEGER PRIMARY KEY, status TEXT)'))
        conn.execute(text("INSERT INTO accounts VALUES (1, 'active'), (2, 'active')"))
        conn.execute(text('CREATE TABLE workspaces (id INTEGER PRIMARY KEY, account_id INTEGER)'))
        conn.execute(text('INSERT INTO workspaces VALUES (1, 1), (2, 1), (3, 2)'))
    app = FastAPI()
    app.include_router(router)
    def db():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_db] = db
    app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(role='editor', workspace_ids=[1, 2], account_id=1)
    with TestClient(app) as c:
        yield c, engine
    engine.dispose()


def test_readback_sessions_and_null_denominators(client):
    c, engine = client
    p = payload()
    preview = c.post(BASE + '/preview', json=p)
    assert preview.status_code == 200, preview.text
    assert preview.json()['summary'][0]['dimensions']['is_cited'] == {'positive': 0, 'measured': 0, 'unknown': 2, 'rate': None}
    created = c.post(BASE, json=p)
    assert created.status_code == 201, created.text
    data = created.json()
    assert data['batches'][0]['source'] == 'imported_scan_response'
    with Session(engine) as db:
        assert db.get(GEOEvaluation, data['id']).dataset['batches'][0]['observations'][0]['checked_at'] == '2026-12-09T09:00:00Z'
    assert c.get(BASE + '/' + data['id'] + '?workspace_id=1').json() == data
    assert c.get(BASE + '?workspace_id=2').json()[0]['id'] == data['id']
    assert c.patch(BASE + '/' + data['id'], json=p).status_code == 405
    assert c.delete(BASE + '/' + data['id']).status_code == 405


def test_duplicate_atomic_and_renamed(client):
    c, engine = client
    p = payload()
    first = c.post(BASE, json=p).json()
    p['name'] = 'renamed'
    p['batches'].reverse()
    for b in p['batches']:
        b['source_id'] += '-renamed'
        b['observations'].reverse()
    assert c.post(BASE, json=p).json()['id'] == first['id']
    p['batches'] = p['batches'][:1]
    assert c.post(BASE, json=p).status_code == 409
    with Session(engine) as db:
        assert db.query(GEOEvaluation).count() == 1
        assert db.query(GEOEvaluationBatch).count() == 2


def test_access_every_workspace_and_list_filter(client):
    c, _ = client
    data = c.post(BASE, json=payload()).json()
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(role='editor', workspace_ids=[1], account_id=1)
    assert c.get(BASE + '?workspace_id=1').json() == []
    assert c.get(BASE + '/' + data['id'] + '?workspace_id=1').status_code == 403
    assert c.post(BASE, json=payload()).status_code == 403
    assert c.post(BASE + '/preview', json=payload()).status_code == 403
    assert c.get(BASE + '?workspace_id=2').status_code == 403
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(role='admin', workspace_ids=[], account_id=2)
    assert c.get(BASE + '/' + data['id'] + '?workspace_id=3').status_code == 404
    assert c.get(BASE + '?workspace_id=1').status_code == 404
    c.app.dependency_overrides.pop(get_current_active_user)
    assert c.get(BASE + '?workspace_id=1').status_code == 401


def test_cross_account_even_superadmin_and_nonexistent(client):
    c, _ = client
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(role='superadmin', workspace_ids=[])
    assert c.post(BASE, json=payload((1, 3))).status_code == 422
    assert c.post(BASE, json=payload((99,))).status_code == 404
    assert c.get(BASE + '?workspace_id=0').status_code == 422


@pytest.mark.parametrize('change', ['extra', 'bool', 'unknown_platform', 'duplicate', 'failed', 'huge', 'native', 'name'])
def test_validation(client, change):
    c, _ = client
    p = payload()
    row = p['batches'][0]['observations'][0]
    if change == 'extra': p['total_mentions'] = 100
    if change == 'bool': row['is_cited'] = 'true'
    if change == 'unknown_platform': row['platform'] = 'other'
    if change == 'duplicate': p['batches'].append(deepcopy(p['batches'][0]))
    if change == 'failed': row['measurement_status'] = 'error'
    if change == 'huge': row['snippet'] = 'x' * 10001
    if change == 'native': p['batches'][0]['source'] = 'db_snapshot'
    if change == 'name': p['name'] = 'a\nb'
    assert c.post(BASE, json=p).status_code == 422
    assert c.get(BASE + '?workspace_id=1').json() == []


def test_missing_platform_and_unknown_vs_absent(client):
    c, _ = client
    p = payload((1,))
    p['batches'][0]['observations'] = p['batches'][0]['observations'][:1]
    s = c.post(BASE, json=p).json()['summary']
    assert s[0]['records'] == 0 and s[0]['expected'] == 1
    assert s[0]['dimensions']['has_ai_overview']['rate'] is None
    assert s[1]['dimensions']['is_mentioned']['measured'] == 1
    assert s[1]['dimensions']['is_mentioned']['rate'] == 0


def test_native_sources_completeness_and_readback(client):
    from app.models.ai_visibility import AIVisibilitySnapshot, AIVisibilityResult
    c, engine = client
    AIVisibilitySnapshot.__table__.create(engine)
    AIVisibilityResult.__table__.create(engine)
    with Session(engine) as db:
        db.add_all([AIVisibilitySnapshot(id=1, workspace_id=1, brand_name='Brand', total_prompts_scanned=1),
                    AIVisibilitySnapshot(id=2, workspace_id=1, brand_name='Brand', total_prompts_scanned=2),
                    AIVisibilitySnapshot(id=3, workspace_id=2, brand_name='Brand', total_prompts_scanned=1)])
        db.add(AIVisibilityResult(snapshot_id=1, workspace_id=1, prompt='native', platform='gemini', is_mentioned=None, is_cited=None))
        db.commit()
    data = c.get(BASE + '/sources?workspace_id=1').json()
    assert [(x['id'], x['eligible']) for x in data] == [(2, False), (1, True)]
    assert c.post(BASE + '/from-snapshots', json={'name': 'native', 'snapshot_ids': [2]}).status_code == 422
    response = c.post(BASE + '/from-snapshots', json={'name': 'native', 'snapshot_ids': [1]})
    assert response.status_code == 201, response.text
    assert response.json()['batches'][0]['source'] == 'db_snapshot'
    assert c.get(BASE + '/' + response.json()['id'] + '?workspace_id=1').json() == response.json()
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(role='editor', workspace_ids=[1], account_id=1)
    assert c.post(BASE + '/from-snapshots', json={'name': 'native', 'snapshot_ids': [3]}).status_code == 403


def test_workspace_account_transfer_does_not_expose_old_dataset(client):
    c, engine = client
    created = c.post(BASE, json=payload((1,))).json()
    with engine.begin() as connection:
        connection.execute(text('UPDATE workspaces SET account_id=2 WHERE id=1'))
    c.app.dependency_overrides[get_current_active_user] = lambda: SimpleNamespace(role='admin', account_id=2)
    assert c.get(BASE + '?workspace_id=1').json() == []
    assert c.get(BASE + '/' + created['id'] + '?workspace_id=1').status_code == 404


def test_historical_import_converter_preserves_nulls_and_date(tmp_path):
    import json
    raw = {'workspace_id': 1, 'brand_name': 'Brand', 'scan_date': '2026-12-01T00:00:00Z',
           'total_mentions': 999, 'results': [{'prompt': 'question', 'platform': 'gemini',
               'is_mentioned': None, 'is_cited': False, 'checked_at': '2026-12-01T01:00:00Z',
               'snippet': '<script>untrusted text</script>', 'citation_position': None}]}
    path = tmp_path / 'response.json'
    path.write_text(json.dumps(raw))
    dataset = convert([path], 'historical')
    assert dataset.batches[0].source == 'imported_scan_response'
    assert dataset.batches[0].scan_date.year == 2026
    assert dataset.batches[0].observations[0].is_mentioned is None
    assert dataset.batches[0].observations[0].is_cited is False
