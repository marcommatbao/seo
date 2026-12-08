"""Offline source/route contracts: no app.main, configured DB or real DNS."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace as NS, ModuleType
from unittest.mock import AsyncMock, Mock
import sys

import httpx
import pytest
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError
from app.services import index_cms_source as source


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    import socket
    monkeypatch.setattr(socket, 'getaddrinfo', Mock(side_effect=AssertionError('DNS forbidden')))
    monkeypatch.setattr(socket.socket, 'connect', Mock(side_effect=AssertionError('network forbidden')))


def workspace(**kw):
    return NS(**{'id': 7, 'site_url': 'https://example.com', 'is_active': True,
        'platform_type': 'cms_headless', 'public_url_pattern': 'https://example.com/articles/{slug}',
        'nextjs_api_url': 'https://cms.example.com', 'nextjs_api_key': 'synthetic-key',
        'gsc_property': 'sc-domain:example.com', **kw})


def routes(monkeypatch, ws=None):
    tree = ast.parse((Path(__file__).resolve().parents[1] / 'app/api/routes/index_mgr.py').read_text())
    names = {'CmsUrlPreviewRequest', 'InspectBulkRequest', '_cms_source_workspace', 'cms_url_preview', '_inspect_gsc_only', 'inspect_bulk_urls'}
    nodes = [n for n in tree.body if getattr(n, 'name', '') in names]
    model = ModuleType('app.models.workspace'); model.Workspace = NS(id=Mock())
    monkeypatch.setitem(sys.modules, 'app.models.workspace', model)
    rate = ModuleType('app.core.rate_limiter'); rate.enforce_account_quota = Mock()
    monkeypatch.setitem(sys.modules, 'app.core.rate_limiter', rate)
    auth = Mock()
    ns = dict(BaseModel=BaseModel, Field=Field, Optional=__import__('typing').Optional,
        Depends=Depends, User=object, require_platform_admin=auth, get_db=Mock(),
        HTTPException=HTTPException, assert_workspace_access=Mock(), router=APIRouter(), asyncio=asyncio)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'index_mgr_routes', 'exec'), ns)
    db = Mock(); db.query.return_value.filter.return_value.first.return_value = ws or workspace()
    return NS(**ns), db


@pytest.mark.parametrize('slug', ['', ' ', '../x', 'a/../b', '//evil.com', 'x?y', 'x#y', 'a%2fb', 'a%252fb', 'a\\b', 'a:b', 'a//b'])
def test_bad_slug(slug):
    with pytest.raises(ValueError): source.pattern_url(workspace().public_url_pattern, slug, workspace().site_url)


def test_case_unicode_paths_and_dedup():
    rows = [{'slug': 'News/Việt-Nam', 'status': 'published'}, {'slug': 'News/Việt-Nam'},
        {'url': 'https://EXAMPLE.com:443/articles/Case#one'},
        {'url': 'https://example.com/articles/Case#two'}, {'slug': 'draft', 'status': 'draft'},
        {'slug': 'review'}]
    r = source.preview_rows(workspace(), rows)
    assert (r['fetched'], r['accepted'], r['rejected'], r['duplicates']) == (6, 3, 1, 2)
    assert r['urls'][0]['url'] == 'https://example.com/articles/News/Vi%E1%BB%87t-Nam'
    assert r['urls'][-1]['publication_status'] == 'unknown'
    assert 'sitemap_not_repaired' in r['warnings']


@pytest.mark.parametrize('url', ['http://localhost/a', 'https://127.0.0.1/a', 'https://example.com.evil.com/a', 'https://www.example.com/a', 'https://example.com/a?q=1', 'https://user@example.com/a', 'https://example.com/%2fetc', 'https://example.com/%252fetc', 'https://example.com/../a', 'https://example.com:444/a'])
def test_origin_guard(url):
    with pytest.raises(ValueError): source.public_url(url, workspace().site_url)


@pytest.mark.parametrize('pattern', ['', 'http://localhost/{slug}', 'https://evil.com/{slug}', 'https://{slug}.example.com/x', 'https://example.com/{slug}/{slug}', 'https://example.com/{slug}?x=1'])
def test_pattern_not_guessed(pattern):
    r = source.preview_rows(workspace(public_url_pattern=pattern), [{'slug': 'safe'}])
    assert r['accepted'] == 0 and r['rejected'] == 1


def test_one_safe_page(monkeypatch):
    import app.utils.url_validator as validator
    monkeypatch.setattr(validator, 'host_is_blocked', lambda host: host != 'cms.example.com')
    # Local imports in read_page reuse only endpoint/header helpers.
    helper = ModuleType('app.services.cms_headless_service')
    helper._endpoint = lambda base, path: base + '/api/v1/' + path
    helper._headers = lambda key: {'X-API-Key': key}
    monkeypatch.setitem(sys.modules, helper.__name__, helper)
    calls = []
    def handle(req):
        calls.append(req)
        return httpx.Response(200, json={'data': [{'slug': 'one', 'content': 'private-body'}] * 30})
    original = httpx.AsyncClient
    monkeypatch.setattr(source.httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(handle), **kw))
    rows = asyncio.run(source.read_page(workspace(), 1, 20))
    assert len(rows) == 20 and len(calls) == 1
    assert dict(calls[0].url.params) == {'page': '1', 'limit': '20'}
    assert 'private-body' not in str(source.preview_rows(workspace(), rows))


def test_redirect_and_dns_guard(monkeypatch):
    monkeypatch.setattr(source, 'validate_external_url', lambda *a: None)
    helper = ModuleType('app.services.cms_headless_service')
    helper._endpoint = lambda base, path: base + '/api/v1/' + path
    helper._headers = lambda key: {}
    monkeypatch.setitem(sys.modules, helper.__name__, helper)
    import app.utils.url_validator as validator
    monkeypatch.setattr(validator, 'host_is_blocked', lambda host: host != 'cms.example.com')
    calls = []
    def handle(req):
        calls.append(req)
        return httpx.Response(302, headers={'Location': 'http://localhost/secret'})
    original = httpx.AsyncClient
    monkeypatch.setattr(source.httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(handle), **kw))
    with pytest.raises(HTTPException) as e: asyncio.run(source.read_page(workspace(), 1, 20))
    assert e.value.status_code == 502 and len(calls) == 1


def test_preview_no_gsc_and_guards(monkeypatch):
    r, db = routes(monkeypatch)
    read = AsyncMock(return_value=[{'slug': 'one'}]); monkeypatch.setattr(source, 'read_page', read)
    response = asyncio.run(r.cms_url_preview(r.CmsUrlPreviewRequest(workspace_id=7), object(), db))
    assert response['accepted'] == 1 and response['requests_used'] == 1
    read.assert_awaited_once()
    r.assert_workspace_access.assert_called_once()
    for kw in [{'workspace_id': 0}, {'workspace_id': True}, {'workspace_id': 7, 'limit': 21}, {'workspace_id': 7, 'page': 101}]:
        with pytest.raises(ValidationError): r.CmsUrlPreviewRequest(**kw)
    r.assert_workspace_access.side_effect = HTTPException(403)
    with pytest.raises(HTTPException): asyncio.run(r.cms_url_preview(r.CmsUrlPreviewRequest(workspace_id=7), object(), db))
    assert read.await_count == 1


@pytest.mark.parametrize('changes,code', [({'is_active': False},409), ({'platform_type':'wordpress'},422), ({'platform_type':'matbao_news'},422), ({'platform_type':'nextjs'},422)])
def test_disabled_preview(monkeypatch, changes, code):
    r, db = routes(monkeypatch, workspace(**changes))
    read = AsyncMock(); monkeypatch.setattr(source, 'read_page', read)
    with pytest.raises(HTTPException) as e: asyncio.run(r.cms_url_preview(r.CmsUrlPreviewRequest(workspace_id=7), object(), db))
    assert e.value.status_code == code
    read.assert_not_awaited()


def test_strict_inspection_actual_property_no_fallback(monkeypatch):
    r, db = routes(monkeypatch)
    manager = NS(inspect_url_via_gsc=AsyncMock(return_value={'success': True, 'url': 'https://example.com/a', 'status':'indexed', 'check_method':'gsc_api'}), check_single_url_hybrid=AsyncMock(side_effect=AssertionError('fallback forbidden')))
    module = ModuleType('app.services.index_manager'); module._manager = manager
    monkeypatch.setitem(sys.modules, module.__name__, module)
    req = r.InspectBulkRequest(urls=['https://example.com/a'], site_url='https://evil.com', workspace_id=7, require_gsc=True)
    result = asyncio.run(r.inspect_bulk_urls(req, object(), db))
    assert result['results'][0]['status'] == 'indexed'
    manager.inspect_url_via_gsc.assert_awaited_once_with('https://example.com/a', 'sc-domain:example.com', 7)
    manager.inspect_url_via_gsc.return_value = {'success':False, 'error':'No GSC access token'}
    result = asyncio.run(r.inspect_bulk_urls(req, object(), db))
    assert result['results'][0]['measurement_status'] == 'unavailable'
    assert 'index_rate' not in result and result['crawler_fallback'] == 0
    manager.check_single_url_hybrid.assert_not_awaited()


@pytest.mark.parametrize('urls,ws_id,prop', [([],7,'sc-domain:example.com'), (['https://example.com/a']*11,7,'x'), (['https://evil.com/a'],7,'x'), (['https://example.com/a'],None,'x'), (['https://example.com/a'],7,None)])
def test_invalid_inspection_before_provider(monkeypatch, urls, ws_id, prop):
    r, db = routes(monkeypatch, workspace(gsc_property=prop))
    module = ModuleType('app.services.index_manager'); module._manager = NS(inspect_url_via_gsc=AsyncMock())
    monkeypatch.setitem(sys.modules, module.__name__, module)
    req = r.InspectBulkRequest(urls=urls, workspace_id=ws_id, require_gsc=True)
    with pytest.raises(HTTPException): asyncio.run(r.inspect_bulk_urls(req, object(), db))
    module._manager.inspect_url_via_gsc.assert_not_awaited()


def test_publication_boolean_and_safe_absolute():
    r = source.preview_rows(workspace(), [{'slug': 'hidden', 'isPublished': False},
        {'url':'https://example.com/ActualCase', 'slug':'ignored'},
        {'url':'https://wrong.example.com/no', 'slug':'safe'}])
    assert r['rejected'] == 1
    assert r['urls'][0]['source'] == 'cms_list'
    assert r['urls'][0]['url'].endswith('/ActualCase')
    assert r['urls'][1]['url'].endswith('/articles/safe')


def test_admin_dependency_and_router_prefix(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    r, db = routes(monkeypatch)
    app = FastAPI()
    app.include_router(r.router, prefix='/api/v1/index')
    def denied(): raise HTTPException(403, detail='fixture admin denied')
    app.dependency_overrides[r.require_platform_admin] = denied
    with TestClient(app) as client:
        res = client.post('/api/v1/index/cms-url-preview', json={'workspace_id':7})
        assert res.status_code == 403
        res = client.post('/api/v1/index/inspect-bulk', json={'workspace_id':7, 'urls':['https://example.com/a'], 'require_gsc':True})
        assert res.status_code == 403
    r.assert_workspace_access.assert_not_called()
    main_tree = ast.parse((Path(__file__).resolve().parents[1] / 'app/main.py').read_text())
    assert any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'include_router'
        and n.args and ast.unparse(n.args[0]) == 'index_mgr.router'
        and any(k.arg == 'prefix' and isinstance(k.value, ast.Constant) and k.value.value == '/api/v1/index' for k in n.keywords)
        for n in ast.walk(main_tree))


def test_strict_mode_not_coerced(monkeypatch):
    r, _ = routes(monkeypatch)
    with pytest.raises(ValidationError): r.InspectBulkRequest(urls=[], require_gsc='true')
    assert r.InspectBulkRequest(urls=[]).require_gsc is False
