from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal as D
import pytest
from sqlalchemy import create_engine
from app.models.aio_pilot_budget import metadata
from app.services.aio_pilot_budget import configure, reserve, reconcile, read, micro_usd, month_at

@pytest.fixture
def engine(tmp_path):
    e = create_engine('sqlite:///' + str(tmp_path / 'pilot.db'), connect_args={'timeout': 10})
    metadata.create_all(e)
    with e.begin() as c:
        configure(c, 1, '2026-11', role='admin', cap=D('10'), fixed=D('2'))
    yield e
    e.dispose()

def test_lifecycle(engine):
    with engine.begin() as c:
        a = reserve(c, 1, '2026-11', 'a', D('6'), role='editor')
        assert reserve(c, 1, '2026-11', 'a', D('6'), role='editor') == a
        with pytest.raises(ValueError): reserve(c, 1, '2026-11', 'a', D('5'), role='editor')
        reconcile(c, 1, 'a', role='editor', outcome='uncertain')
        reconcile(c, 1, 'a', role='editor', outcome='uncertain')
        assert read(c, 1, '2026-11')['reserved'] == 6000000
        with pytest.raises(ValueError): reserve(c, 1, '2026-11', 'b', D('3'), role='editor')
        with pytest.raises(ValueError): reconcile(c, 1, 'a', role='editor', outcome='settled', billed=D('7'))
        reconcile(c, 1, 'a', role='editor', outcome='settled', billed=D('4.000001'))
        reconcile(c, 1, 'a', role='editor', outcome='settled', billed=D('4.000001'))
        with pytest.raises(ValueError): reconcile(c, 1, 'a', role='editor', outcome='released')
        configure(c, 1, '2026-11', role='admin', cap=D('10'), fixed=D('2'))
        assert read(c, 1, '2026-11')['settled'] == 4000001
        assert read(c, 1, '2026-11')['reserved'] == 0
        with pytest.raises(ValueError): configure(c, 1, '2026-11', role='admin', cap=D('1'))

@pytest.mark.parametrize('keys,expected', [(['a','b'], [False,True]), (['same','same'], [True,True])])
def test_concurrency(engine, keys, expected):
    def attempt(key):
        try:
            with engine.begin() as c:
                reserve(c, 1, '2026-11', key, D('6'), role='editor')
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, keys)) == expected
    with engine.connect() as c:
        assert read(c, 1, '2026-11')['reserved'] == 6000000

def test_tenants_months_and_permissions(engine):
    with engine.begin() as c:
        configure(c, 2, '2026-11', role='admin')
        configure(c, 1, '2026-12', role='admin')
        reserve(c, 1, '2026-11', 'a', D('1'), role='editor')
        assert read(c, 2, '2026-11')['reserved'] == 0
        with pytest.raises(ValueError): reconcile(c, 2, 'a', role='editor', outcome='released')
        with pytest.raises(ValueError): reserve(c, 1, '2026-12', 'a', D('1'), role='editor')
        reserve(c, 2, '2026-11', 'a', D('1'), role='editor')
        reconcile(c, 1, 'a', role='editor', outcome='released')
        reconcile(c, 1, 'a', role='editor', outcome='released')
        assert read(c, 1, '2026-11')['reserved'] == 0
        assert read(c, 2, '2026-11')['reserved'] == 1000000
        for role in ('viewer','client',''):
            with pytest.raises(PermissionError): reserve(c, 1, '2026-11', 'x', D('1'), role=role)
        with pytest.raises(PermissionError): configure(c, 1, '2026-11', role='editor')
        assert read(c, 3, '2026-11') is None

@pytest.mark.parametrize('value', [D('-1'), D('NaN'), D('Infinity'), D('0.0000001'), 0.1, True])
def test_invalid_money(value):
    with pytest.raises(ValueError): micro_usd(value)

def test_zero_calendar_and_rollback(engine):
    assert micro_usd(D('0.000001')) == 1
    assert month_at(datetime(2026,11,30,17,tzinfo=timezone.utc)) == '2026-12'
    with pytest.raises(ValueError): month_at(datetime(2026,11,1))
    with engine.begin() as c:
        configure(c, 2, '2026-11', role='admin', cap=D('0'))
        with pytest.raises(ValueError): reserve(c, 2, '2026-11', 'z', D('0.000001'), role='editor')
        with pytest.raises(ValueError): reserve(c, 1, '2026-11', 'z', D('0'), role='editor')
    with pytest.raises(RuntimeError):
        with engine.begin() as c:
            reserve(c, 1, '2026-11', 'rollback', D('6'), role='editor')
            raise RuntimeError('abort')
    with engine.connect() as c:
        assert read(c, 1, '2026-11')['reserved'] == 0

def test_budget_http_auth_tenant_and_privacy(engine):
    import asyncio
    from types import SimpleNamespace
    import httpx
    from fastapi import FastAPI
    from sqlalchemy.orm import Session
    from app.api.routes.ai_visibility import router
    from app.models.database import get_db
    from app.middleware.auth_middleware import get_current_user_or_api_key
    # Ownership lookup is part of main's fail-closed auth contract.
    from app.models.account import Plan, Account
    from app.models.auth import User
    from app.models.workspace import Workspace
    for model in (Plan, Account, User, Workspace):
        model.__table__.create(engine)
    app = FastAPI()
    app.include_router(router)
    def isolated_db():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_db] = isolated_db
    async def request(workspace):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            return await client.get('/api/v1/geo/visibility/pilot/budget', params={'workspace_id': workspace})
    assert asyncio.run(request(1)).status_code == 401
    app.dependency_overrides[get_current_user_or_api_key] = lambda: SimpleNamespace(
        id=99, role='viewer', workspace_ids=[1], is_active=True, email='private@example.test')
    assert asyncio.run(request(2)).status_code == 403
    response = asyncio.run(request(1))
    assert response.status_code == 200
    assert response.json()['paid_execution_available'] is False
    assert response.json()['legacy_scans_protected'] is False
    assert response.json()['timezone'] == 'Asia/Ho_Chi_Minh'
    assert 'private@example.test' not in response.text
