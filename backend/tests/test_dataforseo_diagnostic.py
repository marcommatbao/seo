"""Real route guards and SQLite scope; provider and auth identity are dummy."""
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.api.routes import dataforseo as route
from app.core.credentials import current_account_id
from app.middleware.auth_middleware import get_current_active_user
from app.models.database import get_db

@pytest.fixture
def setup(monkeypatch):
    engine = create_engine('sqlite://', poolclass=StaticPool, connect_args={'check_same_thread': False})
    with engine.begin() as c:
        c.execute(text('CREATE TABLE accounts (id INTEGER PRIMARY KEY, status TEXT)'))
        c.execute(text("INSERT INTO accounts VALUES (7,'active'),(8,'active')"))
        c.execute(text('CREATE TABLE workspaces (id INTEGER PRIMARY KEY, account_id INTEGER)'))
        c.execute(text('INSERT INTO workspaces VALUES (1,7),(2,8)'))
    factory = sessionmaker(bind=engine)
    app = FastAPI()
    app.include_router(route.router, prefix='/api/v1/dataforseo')
    monkeypatch.setattr(route.limiter, 'enabled', False)
    def db():
        with factory() as s:
            yield s
    app.dependency_overrides[get_db] = db
    user = SimpleNamespace(role='admin', account_id=7, workspace_ids=[], mfa_enabled=True, _session_amr=('otp',))
    import app.core.tenant as tenant
    monkeypatch.setattr(tenant, 'is_platform_admin', lambda u, db=None: u.role == 'superadmin')
    import app.config as config
    monkeypatch.setattr(config, 'get_settings', lambda: SimpleNamespace(is_template=False))
    seen = []
    def credential(field, fallback):
        seen.append((current_account_id(), field, fallback))
        return 'offline-placeholder'
    monkeypatch.setattr(route, 'resolve_field', credential)
    service = AsyncMock(return_value={'query': {'has_ai_overview': True, 'references': [
        {'url': 'https://example.test/path?secret=hidden#fragment', '_source_ordinal': 3},
        {'url': 'https://user:password@example.test/private'}], 'aio_text': 'private snippet'}})
    monkeypatch.setattr(route.dataforseo_service, 'check_serp_ai_overview', service)
    with TestClient(app) as client:
        yield client, app, user, service, seen
    engine.dispose()

def post(client, **changes):
    return client.post('/api/v1/dataforseo/aio-diagnostic', json={'workspace_id': 1, 'keyword': 'query', **changes})

def auth(app, user):
    app.dependency_overrides[get_current_active_user] = lambda: user

def test_anonymous(setup):
    client, _, _, service, seen = setup
    assert post(client).status_code == 401
    service.assert_not_called()
    assert not seen

@pytest.mark.parametrize('role', ['viewer','editor'])
def test_roles(setup, role):
    client, app, user, service, seen = setup
    user.role = role
    auth(app,user)
    assert post(client).status_code == 403
    service.assert_not_called()
    assert not seen

def test_workspace_denied(setup):
    client, app, user, service, seen = setup
    auth(app,user)
    assert post(client,workspace_id=2).status_code == 404
    service.assert_not_called()
    assert not seen

@pytest.mark.parametrize('enabled,amr', [(False,('otp',)),(True,('pwd',))])
def test_mfa(setup, enabled, amr):
    client, app, user, service, seen = setup
    user.role, user.mfa_enabled, user._session_amr = 'superadmin', enabled, amr
    auth(app,user)
    assert post(client).status_code == 403
    service.assert_not_called()
    assert not seen

def test_one_scoped_call(setup):
    client, app, user, service, seen = setup
    auth(app,user)
    r = post(client)
    assert r.status_code == 200, r.text
    service.assert_awaited_once_with(['query'],location_code=2704,language_code='vi',depth=10,reference_diagnostics=True)
    assert seen == [(7,'DATAFORSEO_LOGIN',None),(7,'DATAFORSEO_PASSWORD',None)]
    d = r.json()
    assert d['references'] == [{'url':'https://example.test/path','source_ordinal':3}]
    assert d['reference_count'] == 1 and d['references_complete'] is None
    assert d['measurement_status'] == 'observed' and d['provider'] == 'dataforseo'
    assert not d['limits']['monetary_cap_guaranteed']
    assert all(v not in r.text for v in ['hidden','private','password','snippet'])

@pytest.mark.parametrize('changes', [
    {'keyword':''},{'keyword':' '},{'keyword':'x'*201},{'keyword':['a','b']},
    {'keyword':'a\nb'},{'keywords':['a','b']},{'url':'https://example.test'},
    {'keyword':'https://example.test'},{'depth':100},{'workspace_id':0},{'workspace_id':True},
])
def test_invalid(setup, changes):
    client, app, user, service, seen = setup
    auth(app,user)
    assert post(client,**changes).status_code == 422
    service.assert_not_called()
    assert not seen

@pytest.mark.parametrize('value', [{},{'query':{'check_failed':True,'error_reason':'secret'}}])
def test_unknown(setup,value):
    client, app, user, service, _ = setup
    auth(app,user)
    service.return_value = value
    d = post(client).json()
    assert d['measurement_status'] == 'unknown' and d['has_ai_overview'] is None
    assert d['references'] == [] and 'secret' not in str(d)

@pytest.mark.parametrize('error,status',[(RuntimeError('secret-password'),502),(TimeoutError('secret'),504)])
def test_safe_errors(setup,error,status):
    client, app, user, service, _ = setup
    auth(app,user)
    service.side_effect = error
    r = post(client)
    assert r.status_code == status and 'secret' not in r.text
    service.assert_awaited_once()

def test_missing_credentials(setup,monkeypatch):
    client, app, user, service, _ = setup
    auth(app,user)
    monkeypatch.setattr(route,'resolve_field',lambda field,fallback: None)
    assert post(client).status_code == 409
    service.assert_not_called()


def test_env_only_account_is_rejected(setup, monkeypatch):
    from app.core import credentials
    client, app, user, service, _ = setup
    auth(app, user)
    # Exercise the real resolver: account allows env, but has no stored credentials.
    monkeypatch.setattr(route, 'resolve_field', credentials.resolve_field)
    def load(ctx):
        ctx.loaded, ctx.allow_env, ctx.creds = True, True, {}
    monkeypatch.setattr(credentials, '_load', load)
    assert post(client).status_code == 409
    service.assert_not_called()


def test_structure_filter_no_values(setup):
    client, app, user, service, _ = setup
    auth(app, user)
    good = dict(source_ordinal=2, classification='google_intermediary',
                hostname='google.com', query_present=True, query_keys=['q', 'url'])
    bad = [dict(good, source_ordinal=True), dict(good, hostname='google.com/?secret=x'),
           dict(good, classification='secret'), dict(good, query_keys=['secret']),
           dict(good, query_present=1), dict(good, hostname='127.0.0.1')]
    service.return_value['query']['reference_diagnostics'] = [dict(good, raw='SECRET'), *bad]
    response = post(client)
    assert response.json()['reference_diagnostics'] == [good]
    assert 'SECRET' not in response.text


def test_normalized_candidate_diagnostic_retains_original_structure(setup):
    client, app, user, service, _ = setup
    auth(app, user)
    entry = dict(source_ordinal=4, classification='google_intermediary',
        hostname='google.com', query_present=True, query_keys=['url'],
        candidate_url='https://publisher.com/article',
        resolution_kind='google_goto_url_candidate', destination_candidate=True)
    service.return_value['query']['reference_diagnostics'] = [dict(entry, raw='SECRET')]
    response = post(client)
    assert response.json()['reference_diagnostics'] == [entry]
    assert response.json()['limits']['max_tasks'] == 1
    assert 'SECRET' not in response.text
