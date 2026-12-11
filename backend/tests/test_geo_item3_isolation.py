"""Real auth/workspace dependencies, isolated SQLite and service dispatch only.
Extract only the actual global middleware AST to avoid main's startup/import effects.
"""
import ast
from pathlib import Path
from unittest.mock import AsyncMock
import jwt
import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from app.models.account import Account, Plan
from app.models.auth import User
from app.models.workspace import Workspace
from app.models.ai_visibility import GEOSavedPromptSet, AIVisibilitySnapshot, AIVisibilityResult, AIVisibilityTopic
from app.models.database import get_db
from app.middleware import auth_middleware as auth
from app.api.routes import ai_visibility as routes

BASE = '/api/v1/geo/visibility'

@pytest.fixture
def isolated(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + str(tmp_path/'isolated.db'), connect_args={'check_same_thread': False})
    models = (Plan, Account, User, Workspace, GEOSavedPromptSet, AIVisibilitySnapshot, AIVisibilityResult, AIVisibilityTopic)
    for model in models:
        model.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    with sessions() as db:
        db.add(Account(id=1, name="Fixture internal", slug="fixture-internal", status="active", plan_code="internal"))
        db.add_all([Workspace(id=i, name=f'Fixture {i}', site_url=f'https://fixture{i}.test') for i in (1,2)])
        db.add_all([User(email=f'{role}@fixture.test', display_name=role, password_hash='fixture-only', role=role, workspace_ids=[1]) for role in ('viewer','editor','admin')])
        db.add(GEOSavedPromptSet(id='b-object', workspace_id=2, name='B private', prompts=['B']))
        db.commit()
    monkeypatch.setattr(auth, 'SECRET_KEY', 'isolated-item3-fixture-signing-key-only')
    import app.services.auth_service as service_auth
    monkeypatch.setattr(service_auth, 'SECRET_KEY', auth.SECRET_KEY)
    monkeypatch.setattr(service_auth, 'is_token_revoked', lambda _: False)
    import app.models.database as database
    monkeypatch.setattr(database, 'SessionLocal', sessions)
    app = FastAPI()
    tree = ast.parse(Path('backend/app/main.py').read_text())
    names = {'_WRITE_METHODS','_VIEWER_WRITE_ALLOWLIST','_VIEWER_WRITE_PREFIX_ALLOWLIST'}
    nodes = [n for n in tree.body if (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets)) or (isinstance(n, ast.AsyncFunctionDef) and n.name == 'enforce_viewer_readonly')]
    for n in nodes:
        if isinstance(n, ast.AsyncFunctionDef): n.decorator_list = []
    ns = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'actual-main-middleware', 'exec'), ns)
    app.middleware('http')(ns['enforce_viewer_readonly'])
    app.include_router(routes.router, dependencies=[Depends(auth.get_current_user_or_api_key)])
    def db_dep():
        with sessions() as db: yield db
    app.dependency_overrides[get_db] = db_dep
    dispatch = AsyncMock(return_value={'fixture': True})
    monkeypatch.setattr(routes.ai_visibility_service, 'scan_visibility', dispatch)
    def headers(role):
        return {} if role == 'anonymous' else {'Authorization': 'Bearer ' + jwt.encode({'sub':f'{role}@fixture.test','role':role}, auth.SECRET_KEY, algorithm=auth.ALGORITHM)}
    with TestClient(app) as client:
        yield client, sessions, dispatch, headers
    engine.dispose()

@pytest.mark.parametrize('role', ['anonymous','viewer','editor','admin'])
@pytest.mark.parametrize('workspace', [1,2,0,-1,999])
def test_access_and_denied_scan_no_dispatch_or_db_change(isolated, role, workspace):
    c, sessions, dispatch, headers = isolated
    h = headers(role)
    allowed = role == 'admin' or (role in ('viewer','editor') and workspace == 1)
    for path in ('prompt-sets','overview','history'):
        response = c.get(f'{BASE}/{path}?workspace_id={workspace}', headers=h)
        expected = 401 if role == 'anonymous' else (422 if role == 'admin' and workspace <= 0 and path == 'prompt-sets' else (200 if allowed else 403))
        if role == 'admin' and workspace == 999 and path == 'prompt-sets': expected = 404
        assert response.status_code == expected, (path, response.text)
        if workspace == 1 and path == 'prompt-sets' and response.status_code == 200: assert response.json() == []
    response = c.post(BASE+'/scan', headers=h, json={'workspace_id':workspace,'brand_name':'Fixture','domain':'fixture.test','prompts':['one']})
    expected = 401 if role == 'anonymous' else 403 if role == 'viewer' or not allowed else 422 if workspace <= 0 else 404 if workspace == 999 else 200
    assert response.status_code == expected, response.text
    assert dispatch.await_count == (1 if expected == 200 else 0)
    with sessions() as db:
        assert db.query(AIVisibilitySnapshot).count() == 0
        assert db.query(GEOSavedPromptSet).count() == 1

@pytest.mark.parametrize('role', ['anonymous','viewer','editor','admin'])
def test_library_write_policy_and_cross_object(isolated, role):
    c, sessions, dispatch, headers = isolated
    h = headers(role)
    response = c.post(BASE+'/prompt-sets?workspace_id=1', headers=h, json={'name':'A fixture','prompts':['A']})
    expected = 401 if role == 'anonymous' else 403 if role == 'viewer' else 201
    assert response.status_code == expected
    response = c.delete(BASE+'/prompt-sets/b-object?workspace_id=1', headers=h)
    assert response.status_code == (401 if role == 'anonymous' else 403 if role == 'viewer' else 404)
    with sessions() as db:
        assert db.get(GEOSavedPromptSet,'b-object').workspace_id == 2
        assert db.query(GEOSavedPromptSet).count() == (2 if expected == 201 else 1)
    dispatch.assert_not_called()


def test_persisted_overview_history_are_tenant_filtered(isolated):
    from datetime import datetime, timezone
    c, sessions, _, headers = isolated
    with sessions() as db:
        db.add_all([AIVisibilitySnapshot(workspace_id=i, brand_name=f'Private-{i}', scan_date=datetime.now(timezone.utc),
                                         visibility_score=i*10, geo_score=i*10, total_prompts_scanned=1)
                    for i in (1,2)])
        db.commit()
    for role in ('viewer','editor','admin'):
        for path in ('overview','history'):
            response = c.get(f'{BASE}/{path}?workspace_id=1', headers=headers(role))
            assert response.status_code == 200
            assert 'Private-2' not in response.text
            data = response.json()
            if path == 'overview':
                assert data['brand_name'] == 'Private-1'
            else:
                assert len(data) == 1 and data[0]['visibility_score'] == 10


@pytest.mark.parametrize('method', ['post','delete'])
def test_editor_denied_library_writes_leave_db_unchanged(isolated, method):
    c, sessions, dispatch, headers = isolated
    suffix = '/b-object' if method == 'delete' else ''
    kwargs = {'json':{'name':'Denied','prompts':['bad']}} if method == 'post' else {}
    response = getattr(c, method)(BASE+'/prompt-sets'+suffix+'?workspace_id=2', headers=headers('editor'), **kwargs)
    assert response.status_code == 403
    with sessions() as db:
        assert db.query(GEOSavedPromptSet).count() == 1
        assert db.get(GEOSavedPromptSet,'b-object').name == 'B private'
    dispatch.assert_not_called()


def test_admin_nonexistent_workspace_cannot_create_orphan_set(isolated):
    c, sessions, dispatch, headers = isolated
    response = c.post(BASE+'/prompt-sets?workspace_id=999', headers=headers('admin'), json={'name':'Orphan','prompts':['one']})
    assert response.status_code == 404
    with sessions() as db: assert db.query(GEOSavedPromptSet).count() == 1
    dispatch.assert_not_called()
