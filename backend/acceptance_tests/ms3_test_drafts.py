"""Private HTTP draft acceptance; AST loads real handlers without app.main/config."""
import ast
import json
import logging
import sys
import types
from datetime import datetime, timezone
from types import SimpleNamespace as NS
from typing import Optional
from uuid import uuid4

import pydantic
import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import Field

from conftest import ROOT, source_function


@pytest.fixture
def drafts(env, monkeypatch):
    from app.models.article import Article
    from app.models.content_planner import CPItem
    from app.models.auth import User
    from app.models.database import Base
    Base.metadata.create_all(env.sessions.kw['bind'])
    with env.sessions.begin() as db:
        db.add(User(email='testonly@example.test', display_name='TESTONLY', password_hash='not-a-credential',
                    role='viewer', account_id=91001))
    def actor():
        if env.state.user is None:
            raise HTTPException(401, 'not_authenticated')
        return env.state.user
    guard = source_function('middleware/auth_middleware.py', 'assert_workspace_access',
                            dict(User=object, HTTPException=HTTPException, status=NS(HTTP_403_FORBIDDEN=403)))
    def workspace(workspace_id: int, user=Depends(actor)):
        guard(workspace_id, user)
        return workspace_id
    ns = dict(pydantic=pydantic, Field=Field, Optional=Optional, Depends=Depends,
              get_current_active_user=actor, require_workspace_access=workspace,
              assert_workspace_access=guard, User=object, SessionLocal=env.sessions,
              Article=Article, HTTPException=HTTPException, datetime=datetime, timezone=timezone,
              uuid4=uuid4, logger=logging.getLogger('TESTONLY'))
    tree = ast.parse((ROOT/'app/api/routes/articles.py').read_text())
    for name in ('SaveDraftRequest', 'UpdateContentRequest'):
        node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
        exec(compile(ast.Module(body=[node], type_ignores=[]), '<real-request-schema>', 'exec'), ns)
    app = FastAPI()
    for name, method, route in [('save_draft', 'POST', '/save-draft'), ('get_article', 'GET', '/article/{article_id}'),
                                ('update_article_content', 'PATCH', '/{article_id}/content')]:
        handler = source_function('api/routes/articles.py', name, ns)
        app.add_api_route('/api/v1/articles'+route, handler, methods=[method])
    # Exercise the real viewer middleware body, with synthetic authentication only.
    auth = types.ModuleType('app.services.auth_service')
    auth.SECRET_KEY = 'TESTONLY'; auth.ALGORITHM = 'TESTONLY'
    auth.AuthService = NS(is_staff_access_claims=lambda claims: True)
    monkeypatch.setitem(sys.modules, auth.__name__, auth)
    import jwt
    monkeypatch.setattr(jwt, 'decode', lambda *a, **k: {'sub': 'testonly@example.test', 'role': 'admin'})
    middleware = source_function('main.py', 'enforce_viewer_readonly', dict(
        _WRITE_METHODS={'POST', 'PATCH', 'PUT', 'DELETE'}, _VIEWER_WRITE_ALLOWLIST=set(),
        _VIEWER_WRITE_PREFIX_ALLOWLIST=()))
    app.middleware('http')(middleware)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield NS(app=app, client=client, state=env.state, sessions=env.sessions, Article=Article)


BASE = '/api/v1/articles'
IMAGE = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jTQAAAABJRU5ErkJggg=='
HTML = f'<h2>Nội dung gốc</h2><p>Giữ nguyên &amp; nguồn đã nhập.</p><img src="{IMAGE}" alt="Ảnh gốc">'
META = dict(title='TESTONLY bài gốc', primary_keyword='bản nháp', content_html=HTML,
            meta_title='Tiêu đề SEO', meta_description='Mô tả gốc', focus_keyword='nháp',
            schema_json='{"@context":"https://schema.org","@type":"Article"}',
            images_json=json.dumps([dict(type='featured', url=IMAGE, alt='Ảnh gốc')]),
            search_intent='informational', target_audience='Độc giả', tone='Informative')


def create(e, **fields):
    r = e.client.post(BASE+'/save-draft', json=dict(workspace_id=92001, **META, **fields))
    assert r.status_code == 200, r.text
    return r.json()['article_id']


def read(e, aid):
    r = e.client.get(BASE+'/article/'+aid)
    assert r.status_code == 200, r.text
    return r.json()['article']


def test_ms3_30_roundtrip_reload_partial_update_preserves_source(drafts):
    e = drafts; aid = create(e)
    original = read(e, aid)
    for key, value in META.items():
        assert original[key] == value
    # New HTTP client: no editor/cache state involved.
    with TestClient(e.app) as fresh:
        assert fresh.get(BASE+'/article/'+aid).json()['article'] == original
    r = e.client.post(BASE+'/save-draft', json=dict(workspace_id=92001, article_id=aid, images_json='[]'))
    assert r.status_code == 200
    reloaded = read(e, aid)
    assert reloaded['images_json'] == '[]'
    for key, value in META.items():
        if key != 'images_json': assert reloaded[key] == value
    assert reloaded['status'] == 'draft'
    assert reloaded['wp_post_id'] is None and reloaded['cms_post_id'] is None


def test_ms3_31_edit_html_and_inline_data_uri_exact_workspace(drafts):
    e = drafts; aid = create(e)
    edited = HTML.replace('Nội dung gốc', 'Nội dung đã sửa')
    r = e.client.patch(BASE+f'/{aid}/content?workspace_id=92001', json={'content_json': {}, 'content_html': edited})
    assert r.status_code == 200 and r.json() == {'success': True}
    result = read(e, aid)
    assert result['content_html'] == edited and IMAGE in result['content_html']
    for key in ('schema_json', 'images_json', 'meta_title'): assert result[key] == META[key]
    assert e.client.patch(BASE+f'/{aid}/content?workspace_id=92002', json={'content_html':'WRONG'}).status_code == 404
    assert read(e, aid)['content_html'] == edited
    # Real converter path, not only frontend-supplied HTML.
    doc = {'type':'doc','content':[{'type':'paragraph','content':[{'type':'text','text':'Gốc & sửa'}]},
                                 {'type':'image','attrs':{'src':IMAGE,'alt':'Ảnh gốc'}}]}
    assert e.client.patch(BASE+f'/{aid}/content?workspace_id=92001', json={'content_json':doc}).status_code == 200
    assert read(e, aid)['content_html'] == f'<p>Gốc &amp; sửa</p><img src="{IMAGE}" alt="Ảnh gốc">'


def test_ms3_32_foreign_account_and_unassigned_workspace_denied(drafts):
    e = drafts; aid = create(e)
    for account, role, workspaces, expected in [(91999,'admin',[],404),(91001,'editor',[92002],403)]:
        e.state.user = NS(account_id=account, role=role, workspace_ids=workspaces)
        assert e.client.get(BASE+'/article/'+aid).status_code == expected
        assert e.client.post(BASE+'/save-draft', json={'workspace_id':92001,'article_id':aid,'content_html':'WRONG'}).status_code == expected
        assert e.client.patch(BASE+f'/{aid}/content?workspace_id=92001', json={'content_html':'WRONG'}).status_code == expected
    with e.sessions() as db:
        assert db.get(e.Article, aid).content_html == HTML


def test_ms3_33_viewer_current_db_role_and_unauthenticated(drafts):
    e = drafts; aid = create(e)
    # JWT role says admin; current private-DB role is viewer.
    headers = {'Authorization':'Bearer TESTONLY'}
    assert e.client.get(BASE+'/article/'+aid, headers=headers).status_code == 200
    for path, method, body in [(BASE+'/save-draft','post',{'workspace_id':92001,'content_html':'WRONG'}),
                              (BASE+f'/{aid}/content?workspace_id=92001','patch',{'content_html':'WRONG'})]:
        assert getattr(e.client, method)(path, headers=headers, json=body).status_code == 403
    e.state.user = None
    assert e.client.get(BASE+'/article/'+aid).status_code == 401
    assert e.client.post(BASE+'/save-draft', json={'workspace_id':92001}).status_code == 401
    assert e.client.patch(BASE+f'/{aid}/content?workspace_id=92001', json={}).status_code == 401


def test_ms3_38_database_error_never_acknowledges_save(drafts):
    from sqlalchemy import event
    e = drafts; aid = create(e)
    engine = e.sessions.kw['bind']
    def fail_update(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith('UPDATE ARTICLES'):
            raise RuntimeError('TESTONLY database failure')
    event.listen(engine, 'before_cursor_execute', fail_update)
    try:
        response = e.client.patch(BASE+f'/{aid}/content?workspace_id=92001', json={'content_html':'WRONG'})
        assert response.status_code == 500
    finally:
        event.remove(engine, 'before_cursor_execute', fail_update)
    assert read(e, aid)['content_html'] == HTML
