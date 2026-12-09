"""Isolated SQLite; no application startup or provider calls."""
from types import SimpleNamespace
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pydantic import ValidationError
from app.models.ai_visibility import GEOSavedPromptSet
from app.schemas.geo_prompt_sets import SavedPromptSetCreate
from app.schemas.ai_visibility import AIVisibilityScanRequest
from app.api.routes.ai_visibility import router
from app.models.database import get_db
from app.middleware.auth_middleware import get_current_user_or_api_key

@pytest.fixture
def client(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + str(tmp_path / 'library.db'), connect_args={'check_same_thread': False})
    GEOSavedPromptSet.__table__.create(engine)
    # Tenant guard opens its own short session: point it at this isolated DB too.
    from sqlalchemy import text
    from sqlalchemy.orm import sessionmaker
    import app.models.database as database
    monkeypatch.setattr(database, 'SessionLocal', sessionmaker(bind=engine))
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE accounts (id INTEGER PRIMARY KEY, status TEXT)'))
        connection.execute(text('CREATE TABLE workspaces (id INTEGER PRIMARY KEY, account_id INTEGER)'))
        connection.execute(text('INSERT INTO workspaces (id, account_id) VALUES (1, NULL), (2, NULL), (3, NULL)'))
    app = FastAPI()
    app.include_router(router)
    def db():
        with Session(engine) as session:
            yield session
    app.dependency_overrides[get_db] = db
    app.dependency_overrides[get_current_user_or_api_key] = lambda: SimpleNamespace(role='editor', workspace_ids=[1])
    with TestClient(app) as c:
        yield c, engine
    engine.dispose()

BASE = '/api/v1/geo/visibility/prompt-sets'

def test_persist_readback_isolation_delete(client):
    c, engine = client
    payload = {'name': ' Hosting ', 'prompts': [' best hosting ', 'domain']}
    created = c.post(BASE + '?workspace_id=1', json=payload)
    assert created.status_code == 201, created.text
    data = created.json()
    assert data['name'] == 'Hosting' and data['prompts'] == ['best hosting', 'domain']
    with Session(engine) as session:
        assert session.get(GEOSavedPromptSet, data['id']).prompts == data['prompts']
    assert c.get(BASE + '?workspace_id=1').json() == [data]
    for method in ['get', 'post', 'delete']:
        url = BASE + (('/' + data['id']) if method == 'delete' else '') + '?workspace_id=2'
        response = getattr(c, method)(url, **({'json': payload} if method == 'post' else {}))
        assert response.status_code == 403
    with Session(engine) as session:
        session.add(GEOSavedPromptSet(id='other', workspace_id=3, name='Other', prompts=['other']))
        session.commit()
    assert c.delete(BASE + '/other?workspace_id=1').status_code == 404
    assert c.delete(BASE + '/' + data['id'] + '?workspace_id=1').status_code == 200
    assert c.get(BASE + '?workspace_id=1').json() == []
    with Session(engine) as session:
        assert session.get(GEOSavedPromptSet, data['id']) is None
        assert session.get(GEOSavedPromptSet, 'other') is not None

@pytest.mark.parametrize('change', [
    {'name': ''}, {'name': 'x'*101}, {'name': 'a\nb'}, {'prompts': []},
    {'prompts': ['x']*51}, {'prompts': [' ']}, {'prompts': ['x'*2001]},
    {'prompts': ['a,b']}, {'prompts': ['a\nb']}, {'unknown': True},
])
def test_validation(client, change):
    c, _ = client
    assert c.post(BASE + '?workspace_id=1', json={'name': 'Set', 'prompts': ['one'], **change}).status_code == 422
    assert c.get(BASE + '?workspace_id=1').json() == []

def test_scan_bounds_match_without_truncation():
    for prompts in [['x']*16, ['x'*2001], [' ']]:
        with pytest.raises(ValidationError):
            AIVisibilityScanRequest(workspace_id=1, brand_name='test', prompts=prompts)
    assert AIVisibilityScanRequest(workspace_id=1, brand_name='test', prompts=[]).prompts == []
    assert len(SavedPromptSetCreate(name='valid', prompts=['x']*15).prompts) == 15


def test_anonymous_and_invalid_admin_workspace(client):
    c, _ = client
    app = c.app
    app.dependency_overrides.pop(get_current_user_or_api_key)
    assert c.get(BASE + '?workspace_id=1').status_code == 401
    app.dependency_overrides[get_current_user_or_api_key] = lambda: SimpleNamespace(role='admin', workspace_ids=[])
    for method in ['get', 'post', 'delete']:
        url = BASE + ('/id' if method == 'delete' else '') + '?workspace_id=0'
        response = getattr(c, method)(url, **({'json': {'name': 'test', 'prompts': ['one']}} if method == 'post' else {}))
        assert response.status_code == 422


@pytest.mark.parametrize('count', [20, 50])
def test_save_large_set_without_truncation(client, count):
    c, engine = client
    prompts = [f'Prompt {i}' for i in range(count)]
    assert SavedPromptSetCreate(name='Full set', prompts=prompts).prompts == prompts
    created = c.post(BASE + '?workspace_id=1', json={'name': 'Full set', 'prompts': prompts})
    assert created.status_code == 201, created.text
    assert created.json()['prompts'] == prompts
    assert c.get(BASE + '?workspace_id=1').json()[0]['prompts'] == prompts
    with Session(engine) as session:
        assert session.get(GEOSavedPromptSet, created.json()['id']).prompts == prompts


def test_saved_schema_rejects_51():
    with pytest.raises(ValidationError):
        SavedPromptSetCreate(name='Too many', prompts=['x'] * 51)
