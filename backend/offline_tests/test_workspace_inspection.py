"""Private SQLite + actual tenant guard body, without application startup/secrets."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import socket

import httpx
import pytest
from fastapi import FastAPI, HTTPException, status
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from app.models.database import Base
from app.models.workspace import Workspace
from app.workspace_inspection.router import build_router


def actual_guard():
    # Auth module imports services/config. Execute the unchanged guard function
    # with its normal local tenant import, while injecting only the principal.
    source = Path('app/middleware/auth_middleware.py').read_text()
    fn = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == 'assert_workspace_access')
    env = dict(User=object, HTTPException=HTTPException, status=status)
    exec(compile(ast.Module(body=[fn], type_ignores=[]), '<actual workspace guard>', 'exec'), env)
    return env['assert_workspace_access']


@pytest.fixture
def setup(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'inspection.sqlite'}", connect_args={'check_same_thread': False})
    Base.metadata.create_all(engine)
    with Session(engine) as seed:
        seed.add_all([Workspace(id=i, account_id=account, name=f'Site {i}', site_url=f'https://{i}.example.test', is_active=active)
                      for i, account, active in [(1, 2, False), (2, 3, False), (3, 2, True)]])
        seed.commit()
    statements = []
    @event.listens_for(engine, 'before_cursor_execute')
    def readonly(conn, cursor, statement, parameters, context, many):
        statements.append(statement)
        assert statement.lstrip().upper().startswith(('SELECT', 'PRAGMA'))
    monkeypatch.setattr(socket.socket, 'connect', lambda *a, **k: pytest.fail('Network/provider forbidden'))
    actor = SimpleNamespace(id=1, role='admin', account_id=2)
    def db_dep():
        with Session(engine) as db:
            db.execute(text('PRAGMA query_only=ON'))
            db.commit = lambda: pytest.fail('Commit forbidden')
            db.flush = lambda *a, **k: pytest.fail('Flush forbidden')
            yield db
    def principal():
        if actor.role == 'anonymous':
            raise HTTPException(401)
        return actor
    app = FastAPI()
    app.include_router(build_router(db_dep, principal, actual_guard()), prefix='/api/v1/workspace-inspection')
    yield app, actor, statements
    engine.dispose()


def get(app, path):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            return await client.get('/api/v1/workspace-inspection/' + path)
    return asyncio.run(run())


def test_allowlist_readonly_and_active(setup):
    app, actor, statements = setup
    for id, state in [(1, 'inactive'), (3, 'active')]:
        response = get(app, str(id))
        assert response.status_code == 200
        payload = response.json()
        assert payload['operational_state'] == state
        assert payload['mode'] == 'read_only'
        assert payload['gsc_availability'] == payload['ga4_availability'] == 'unknown'
        assert set(payload['workspace']) == {'id', 'name', 'site_url', 'is_active'}
        assert response.headers['cache-control'] == 'private, no-store'
    assert not any('wp_app_password' in sql or 'gsc_credentials_json' in sql for sql in statements)


@pytest.mark.parametrize('role,id,code', [('admin','2',404), ('admin','999',404), ('viewer','1',403), ('editor','1',403), ('anonymous','1',401), ('admin','0',422), ('admin','-1',422), ('admin','abc',422), ('superadmin','2',200), ('superadmin','999',404)])
def test_scope_roles_and_ids(setup, role, id, code):
    app, actor, _ = setup
    actor.role = role
    assert get(app, id).status_code == code
