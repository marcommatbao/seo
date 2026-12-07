"""Private SQLite HTTP harness. Run with --confcutdir=acceptance_tests only."""
import ast
import socket
import sys
import types
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Bypass initializer side effects, not the individual implementations under test.
for name, directory in [('app.models', 'models'), ('app.services', 'services')]:
    package = types.ModuleType(name)
    package.__path__ = [str(ROOT / 'app' / directory)]
    sys.modules[name] = package

database = types.ModuleType('app.models.database')
database.Base = declarative_base()
sys.modules[database.__name__] = database
config = types.ModuleType('app.config')
def forbidden_settings(*args, **kwargs):
    raise AssertionError('Settings forbidden: no environment/configuration reads')
config.get_settings = forbidden_settings
sys.modules[config.__name__] = config


def source_function(relative, name, namespace):
    path = ROOT / 'app' / relative
    tree = ast.parse(path.read_text())
    node = next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    node.decorator_list = []
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), namespace)
    return namespace[name]


@pytest.fixture
def env(tmp_path, monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError('External network forbidden')
    monkeypatch.setattr(socket.socket, 'connect', deny)
    monkeypatch.setattr(socket, 'create_connection', deny)
    monkeypatch.setattr(socket, 'getaddrinfo', deny)
    from app.models.workspace import Workspace
    from app.models.account import Account, Plan
    from app.backlink_catalog.models import metadata as catalog
    from app.backlink_catalog.brand_models import metadata as brand
    from app.backlink_catalog.draft_models import metadata as drafts, TABLES
    from app.backlink_catalog.router import create_router
    engine = create_engine(f'sqlite:///{tmp_path}/TESTONLY.sqlite', connect_args={'check_same_thread': False})
    @event.listens_for(engine, 'connect')
    def foreign_keys(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
    database.Base.metadata.create_all(engine)
    catalog.create_all(engine)
    brand.create_all(engine)
    drafts.create_all(engine, tables=TABLES)
    sessions = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(database, 'SessionLocal', sessions, raising=False)
    with sessions.begin() as db:
        db.add(Plan(code='testonly', name='TESTONLY plan'))
        db.flush()
        db.add(Account(id=91001, name='TESTONLY account', slug='testonly-account', status='active', plan_code='testonly'))
        db.flush()
        for wid in (92001, 92002):
            db.add(Workspace(id=wid, account_id=91001, name=f'TESTONLY {wid}',
                site_url=f'https://testonly-{wid}.example.test/', is_active=True, publishing_enabled=False))
    state = NS(user=NS(id=93001, account_id=91001, role='admin', workspace_ids=[92001, 92002],
                      is_active=True, mfa_enabled=True, _session_amr=('pwd', 'otp')))
    def get_db():
        with sessions() as db:
            yield db
    def principal():
        raise HTTPException(401, 'not_authenticated')
    def actor():
        if state.user is None:
            raise HTTPException(401, 'not_authenticated')
        return state.user
    guard = source_function('middleware/auth_middleware.py', 'assert_workspace_access',
                            dict(User=object, HTTPException=HTTPException, status=NS(HTTP_403_FORBIDDEN=403)))
    def scoped_guard(wid, user):
        with sessions() as db:
            guard(wid, user, db)
    app = FastAPI()
    app.include_router(create_router(get_db, principal, scoped_guard))
    app.dependency_overrides[principal] = actor
    try:
        with TestClient(app) as client:
            yield NS(client=client, state=state, sessions=sessions)
    finally:
        engine.dispose()
