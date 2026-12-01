"""Execute route function ASTs against private SQLite, without app.main/config secrets."""
import ast
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.models.database import Base
from app.models.workspace import Workspace
from app.core.tenant import account_workspace_filter
from app.schemas.workspace import WorkspaceDashboard, WorkspaceResponse, WorkspaceUpdate

ROOT = Path(__file__).resolve().parents[2]


def routes():
    tree = ast.parse((ROOT / 'backend/app/api/routes/workspace.py').read_text())
    names = {'list_workspaces', '_ws_to_response', 'update_workspace', '_normalize_url_field'}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    for node in nodes:
        node.decorator_list = []
        node.returns = None
        node.args.defaults = []
        for arg in node.args.args:
            arg.annotation = None
    env = dict(Workspace=Workspace, WorkspaceDashboard=WorkspaceDashboard,
               WorkspaceResponse=WorkspaceResponse, HTTPException=HTTPException,
               account_workspace_filter=account_workspace_filter,
               get_settings=lambda: SimpleNamespace(GEMINI_API_KEY=''),
               URL_FIELDS=('site_url', 'wp_api_url', 'nextjs_api_url', 'news_api_url'),
               logger=SimpleNamespace(info=lambda *a: None))
    exec(compile(ast.Module(body=nodes, type_ignores=[]), '<workspace routes>', 'exec'), env)
    return env


@pytest.fixture
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'private.sqlite'}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([Workspace(id=i, name=f'TEST {i}', site_url=f'https://{i}.example.test',
                                  account_id=account, is_active=active, published_count=i, pending_count=i)
                         for i, account, active in [(1,2,True),(2,2,False),(3,3,False),(4,2,True)]])
        session.commit()
        yield session
    engine.dispose()


def actor(role='admin', assigned=None):
    return SimpleNamespace(role=role, account_id=2, workspace_ids=assigned or [])


def test_defaults_and_signature(db):
    tree = ast.parse((ROOT / 'backend/app/api/routes/workspace.py').read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'list_workspaces')
    assert fn.args.args[-1].arg == 'include_inactive'
    assert fn.args.defaults[-1].value is False
    result = routes()['list_workspaces'](db, actor(), False)
    assert [w.id for w in result.workspaces] == [1,4]
    assert result.total_workspaces == result.active_workspaces == 2


@pytest.mark.parametrize('role,ids', [('admin',[1,2,4]),('superadmin',[1,2,3,4])])
def test_inclusive_counts_and_scope(db, role, ids):
    result = routes()['list_workspaces'](db, actor(role), True)
    assert [w.id for w in result.workspaces] == ids
    assert result.total_workspaces == len(ids)
    assert result.active_workspaces == 2
    assert result.total_published_month == result.total_pending == sum(ids)


@pytest.mark.parametrize('role', ['editor','viewer'])
def test_non_admin_forbidden_and_assignment(db, role):
    call = routes()['list_workspaces']
    with pytest.raises(HTTPException) as exc:
        call(db, actor(role), True)
    assert exc.value.status_code == 403
    assert [w.id for w in call(db, actor(role,[4,3]), False).workspaces] == [4]


def test_inactive_settings_patch_preserves_state_and_masks_secrets(db):
    env = routes()
    ws = db.get(Workspace,2)
    # No stored credentials: imported metadata remains disabled on readback.
    before = env['_ws_to_response'](ws)
    assert not before.is_active and not before.geo_scan_enabled
    result = env['update_workspace'](WorkspaceUpdate(name='Restored settings', wp_api_url='https://cms.example.test'), 2, db)
    assert result.name == 'Restored settings' and not result.is_active
    assert db.get(Workspace,2).is_active is False
    # Synthetic in-memory secrets only: serializer must expose markers, never values.
    ws.wp_app_password = ws.cms_password = ws.nextjs_api_key = ws.news_api_key = 'TEST ONLY SECRET'
    ws.ga4_credentials_json = 'TEST ONLY SECRET'
    payload = env['_ws_to_response'](ws).model_dump_json()
    assert 'TEST ONLY SECRET' not in payload
    assert env['_ws_to_response'](ws).ga4_credentials_json == 'configured'
