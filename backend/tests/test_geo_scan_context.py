"""Manual GEO credential boundaries; isolated SQLite and stubbed providers."""
import asyncio
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.routes import ai_visibility, geo_score
from app.core.credentials import current_account_id, tenant_scope
from app.middleware.auth_middleware import get_current_active_user, get_current_user_or_api_key
from app.models.database import get_db
from app.schemas.ai_visibility import AIVisibilityScanRequest


@pytest.fixture
def setup(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + str(tmp_path / 'geo.db'), connect_args={'check_same_thread': False})
    with engine.begin() as c:
        c.execute(text('CREATE TABLE accounts (id INTEGER PRIMARY KEY, status TEXT)'))
        c.execute(text("INSERT INTO accounts VALUES (1, 'active'), (7, 'active'), (8, 'active')"))
        c.execute(text('CREATE TABLE workspaces (id INTEGER PRIMARY KEY, account_id INTEGER, name TEXT, site_url TEXT, industry TEXT)'))
        c.execute(text("INSERT INTO workspaces VALUES (1,7,'One','https://one.test',NULL), (2,8,'Two','https://two.test',NULL), (3,NULL,'Null','',NULL), (4,99,'Orphan','',NULL)"))
    from app.models.ai_visibility import AIVisibilityPromptConfig
    AIVisibilityPromptConfig.__table__.create(engine)
    factory = sessionmaker(bind=engine)
    import app.models.database as database
    monkeypatch.setattr(database, 'SessionLocal', factory)
    monkeypatch.setattr(geo_score, 'SessionLocal', factory)
    # These routes load Workspace ORM columns, so add the remaining nullable columns.
    from app.models.workspace import Workspace
    with engine.begin() as c:
        for col in Workspace.__table__.columns:
            if col.name not in {'id', 'account_id', 'name', 'site_url', 'industry'}:
                c.execute(text(f'ALTER TABLE workspaces ADD COLUMN "{col.name}" {col.type.compile(engine.dialect)}'))
    app = FastAPI()
    app.include_router(ai_visibility.router)
    app.include_router(geo_score.router)
    user = SimpleNamespace(role='superadmin', account_id=None, workspace_ids=[])
    app.dependency_overrides[get_current_active_user] = lambda: user
    app.dependency_overrides[get_current_user_or_api_key] = lambda: user
    def db():
        with factory() as s:
            yield s
    app.dependency_overrides[get_db] = db
    import app.infrastructure as infra
    monkeypatch.setattr(infra, 'get_redis', lambda: SimpleNamespace(set=lambda *a, **kw: True))
    with TestClient(app) as client:
        yield client, factory, user
    engine.dispose()


@pytest.mark.parametrize('route', ['scan', 'check-now'])
def test_selected_owner_and_reset(setup, monkeypatch, route):
    client, factory, _ = setup
    seen = []
    async def scan(**kwargs):
        seen.append(current_account_id())
        return {'ok': True}
    async def suggest(*args):
        seen.append(current_account_id())
        return ['prompt']
    monkeypatch.setattr(ai_visibility.ai_visibility_service, 'scan_visibility', scan)
    monkeypatch.setattr(ai_visibility.ai_visibility_service, 'suggest_prompts', suggest)
    for ws in [1, 2]:
        response = (client.post('/api/v1/geo/visibility/scan', json={'workspace_id': ws, 'brand_name': 'Test', 'prompts': ['prompt']})
                    if route == 'scan' else client.post(f'/api/v1/geo/score/check-now?workspace_id={ws}'))
        assert response.status_code == 200, response.text
    assert seen == ([7, 8] if route == 'scan' else [7, 7, 8, 8])
    assert current_account_id() is None


@pytest.mark.parametrize('route', ['scan', 'check-now'])
@pytest.mark.parametrize('ws,expected', [(999,404), (4,409)])
def test_missing_owner_never_scans(setup, monkeypatch, route, ws, expected):
    client, _, _ = setup
    async def forbidden(**kw):
        pytest.fail('must not scan')
    monkeypatch.setattr(ai_visibility.ai_visibility_service, 'scan_visibility', forbidden)
    r = (client.post('/api/v1/geo/visibility/scan', json={'workspace_id': ws, 'brand_name': 'Test'})
         if route == 'scan' else client.post(f'/api/v1/geo/score/check-now?workspace_id={ws}'))
    assert r.status_code == expected, r.text


@pytest.mark.parametrize('route', ['scan', 'check-now'])
def test_legacy_internal_workspace_uses_internal_keys(setup, monkeypatch, route):
    client, _, _ = setup
    seen = []
    async def scan(**kwargs):
        seen.append(current_account_id())
        return {'ok': True}
    async def suggest(*args):
        seen.append(current_account_id())
        return ['prompt']
    monkeypatch.setattr(ai_visibility.ai_visibility_service, 'scan_visibility', scan)
    monkeypatch.setattr(ai_visibility.ai_visibility_service, 'suggest_prompts', suggest)
    response = (client.post('/api/v1/geo/visibility/scan', json={'workspace_id': 3, 'brand_name': 'Test', 'prompts': ['prompt']})
                if route == 'scan' else client.post('/api/v1/geo/score/check-now?workspace_id=3'))
    assert response.status_code == 200, response.text
    assert seen == ([1] if route == 'scan' else [1, 1])
    assert current_account_id() is None


@pytest.mark.parametrize('route', ['scan', 'check-now'])
def test_nonadmin_cross_account_denied(setup, route):
    client, _, user = setup
    user.role, user.account_id = 'admin', 7
    r = (client.post('/api/v1/geo/visibility/scan', json={'workspace_id': 2, 'brand_name': 'Test'})
         if route == 'scan' else client.post('/api/v1/geo/score/check-now?workspace_id=2'))
    assert r.status_code == 404


def test_concurrent_route_context_and_exception_reset(setup, monkeypatch):
    _, factory, user = setup
    arrived = 0
    async def run():
        event = asyncio.Event()
        async def scan(**kw):
            nonlocal arrived
            expected = {1: 7, 2: 8}[kw['workspace_id']]
            assert current_account_id() == expected
            arrived += 1
            if arrived == 2:
                event.set()
            await event.wait()
            await asyncio.sleep(0)
            assert current_account_id() == expected
            if expected == 8:
                raise RuntimeError('stub failure')
            return {'ok': True}
        monkeypatch.setattr(ai_visibility.ai_visibility_service, 'scan_visibility', scan)
        async def one(ws):
            with factory() as db, tenant_scope(account_id=42):
                try:
                    return await ai_visibility.scan_visibility(AIVisibilityScanRequest(workspace_id=ws, brand_name='Test', domain='example.test'), db, user)
                finally:
                    assert current_account_id() == 42
        result = await asyncio.gather(one(1), one(2), return_exceptions=True)
        assert result[0] == {'ok': True}
        assert isinstance(result[1], HTTPException) and result[1].status_code == 500
    asyncio.run(run())
    assert current_account_id() is None


def test_lookup_db_failure_closed(setup):
    from app.core.geo_scan_context import geo_scan_scope
    with tenant_scope(account_id=42):
        broken = SimpleNamespace(query=lambda *a: (_ for _ in ()).throw(RuntimeError('offline')))
        with pytest.raises(HTTPException) as exc:
            with geo_scan_scope(1, broken):
                pytest.fail('must not enter')
        assert exc.value.status_code == 503
        assert current_account_id() == 42


def test_background_error_resets_context(setup, monkeypatch):
    _, _, _ = setup
    async def fail(*args):
        assert current_account_id() == 7
        raise RuntimeError('stub failure')
    async def scan(**kw):
        assert current_account_id() == 7
        raise RuntimeError('scan failure')
    monkeypatch.setattr(ai_visibility.ai_visibility_service, 'suggest_prompts', fail)
    monkeypatch.setattr(ai_visibility.ai_visibility_service, 'scan_visibility', scan)
    with tenant_scope(account_id=42):
        with pytest.raises(RuntimeError, match='scan failure'):
            geo_score._run_scan_bg(1)
        assert current_account_id() == 42


def test_dedup_namespace_separates_context_and_engines(monkeypatch):
    import app.infrastructure as infra
    keys = []
    def get(key):
        keys.append(key)
        return '{"cached": true}'
    monkeypatch.setattr(infra, 'get_redis', lambda: SimpleNamespace(get=get))
    async def run():
        for account, engines in [(7, ['gemini']), (8, ['gemini']), (7, None)]:
            with tenant_scope(account_id=account):
                result = await ai_visibility.ai_visibility_service.scan_visibility(
                    workspace_id=1, brand_name='Test', domain='test.invalid',
                    prompts=['prompt'], engines=engines)
                assert result == {'cached': True}
    asyncio.run(run())
    assert len(set(keys)) == 3
    assert keys[0].startswith('cache:vis_scan:v2:a7:1:')
    assert keys[1].startswith('cache:vis_scan:v2:a8:1:')
