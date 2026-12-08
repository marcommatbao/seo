"""Offline regressions: no app.main, credentials, provider, DB or DNS access."""
import asyncio
import sys
from types import ModuleType, SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from app.services import sitemap_crawler as sitemap
from app.services import index_manager as im

URL = 'https://matbao.in/articles/fixture'


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    import socket
    monkeypatch.setattr(socket, 'getaddrinfo', Mock(side_effect=AssertionError('real DNS forbidden')))
    monkeypatch.setattr(socket.socket, 'connect', Mock(side_effect=AssertionError('real network forbidden')))


def client(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    from app.utils import url_validator
    monkeypatch.setattr(url_validator, 'host_is_blocked', lambda host: host != 'matbao.in')


def test_relative_nested_and_document_location(monkeypatch):
    seen = []
    def handler(req):
        seen.append(str(req.url))
        if req.url.path == '/sitemap.xml':
            return httpx.Response(200, text='<sitemapindex><sitemap><loc>/maps/child.xml</loc></sitemap></sitemapindex>')
        return httpx.Response(200, text='<urlset><url><loc>../articles/fixture</loc></url><url><loc>javascript:bad</loc></url></urlset>')
    client(monkeypatch, handler)
    rows = asyncio.run(sitemap.detect_and_get_urls('https://matbao.in'))
    assert [r['url'] for r in rows] == [URL]
    assert seen == ['https://matbao.in/sitemap.xml', 'https://matbao.in/maps/child.xml']


def test_absolute_localhost_not_rewritten():
    assert sitemap._resolve_location('https://matbao.in/sitemap.xml', 'http://localhost:3000/articles/x') == 'http://localhost:3000/articles/x'
    assert sitemap._resolve_location('https://matbao.in/sitemap.xml', '/articles') == 'https://matbao.in/articles'


def test_redirect_to_localhost_blocked_by_actual_hook(monkeypatch):
    seen = []
    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(302, headers={'Location': 'http://localhost:3000/articles/fixture'})
    client(monkeypatch, handler)
    result = asyncio.run(im.IndexManager()._check_single_url(URL, im.URLType.FRIENDLY, {URL}, 'fixture'))
    assert result.status == im.IndexStatus.ERROR
    assert "Blocked fetch target 'localhost'" in result.reason
    assert seen == [URL]


def gsc_module(monkeypatch):
    # Token loading mocked before entry; no import of config/key manager.
    module = ModuleType('app.integrations.gsc_client')
    module._property_candidates = lambda value: [value]
    module.load_credentials = Mock(return_value=None)
    monkeypatch.setitem(sys.modules, module.__name__, module)
    return module


@pytest.mark.parametrize('verdict,status', [('PASS', 'indexed'), ('NEUTRAL', 'excluded'), ('VERDICT_UNSPECIFIED', 'pending')])
def test_inspection_workspace_property_url(monkeypatch, verdict, status):
    gsc_module(monkeypatch)
    sent = []
    def handler(req):
        import json
        sent.append((str(req.url), json.loads(req.content)))
        return httpx.Response(200, json={'inspectionResult': {'indexStatusResult': {'verdict': verdict}}})
    client(monkeypatch, handler)
    manager = im.IndexManager()
    manager._access_token_for = AsyncMock(return_value='fixture-token')
    result = asyncio.run(manager.inspect_url_via_gsc(URL, 'sc-domain:matbao.in', workspace_id=77))
    manager._access_token_for.assert_awaited_once_with(77)
    assert sent[0][1] == {'inspectionUrl': URL, 'siteUrl': 'sc-domain:matbao.in'}
    assert result['status'] == status


def test_missing_workspace_credentials_never_borrows_global(monkeypatch):
    module = gsc_module(monkeypatch)
    manager = im.IndexManager()
    manager._get_google_access_token_searchconsole = AsyncMock(side_effect=AssertionError('global forbidden'))
    assert asyncio.run(manager._access_token_for(77)) is None
    module.load_credentials.assert_called_once_with(77)
    manager._get_google_access_token_searchconsole.assert_not_called()


@pytest.fixture
def bulk(monkeypatch):
    from sqlalchemy.orm import declarative_base
    package = ModuleType('app.models')
    package.__path__ = [str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/models')]
    monkeypatch.setitem(sys.modules, 'app.models', package)
    module = ModuleType('app.models.database')
    module.Base = declarative_base()
    module.SessionLocal = Mock(side_effect=AssertionError('real DB forbidden'))
    monkeypatch.setitem(sys.modules, module.__name__, module)
    from app.services import bulk_index_checker
    return bulk_index_checker


def test_gsc_error_not_negative_or_crawler(monkeypatch, bulk):
    manager = im.IndexManager
    monkeypatch.setattr(manager, 'inspect_url_via_gsc', AsyncMock(return_value={'success': False, 'error': 'GSC API 429'}))
    result = asyncio.run(bulk.BulkIndexChecker()._call_gsc_inspection_api(URL, NS(id=77, gsc_property='sc-domain:matbao.in', site_url='https://matbao.in')))
    assert result == {'status': 'error', 'check_method': 'error', 'coverage_state': 'GSC API 429'}
    manager.inspect_url_via_gsc.assert_awaited_once_with(URL, 'sc-domain:matbao.in', workspace_id=77)


@pytest.mark.parametrize('raises', [False, True])
def test_failed_retry_preserves_google_observation(monkeypatch, bulk, raises):
    from app.models.index_status import UrlIndexStatus, BulkScanSession
    row = NS(status='indexed', verdict='PASS', check_method='gsc_api', checked_at='old', session_id='old')
    query = Mock()
    query.filter.return_value = query
    query.first.return_value = row
    db = Mock()
    db.query.side_effect = lambda model: NS(filter=lambda *args: NS(first=lambda: None)) if model is BulkScanSession else query
    monkeypatch.setattr(bulk, 'SessionLocal', lambda: db)
    from app.infrastructure import InMemoryRedis
    redis = InMemoryRedis()
    monkeypatch.setattr(bulk, 'get_redis', lambda: redis)
    monkeypatch.setattr(im.IndexManager, 'can_inspect', lambda self, workspace_id: False)
    monkeypatch.setattr(bulk.asyncio, 'sleep', AsyncMock())
    checker = bulk.BulkIndexChecker()
    checker._inspect_url_via_gsc = AsyncMock(side_effect=RuntimeError('blocked') if raises else None, return_value={'status': 'error', 'check_method': 'error', 'coverage_state': 'blocked'})
    result = asyncio.run(checker.run_scan_session('new', 77, [{'url': URL}]))
    assert result['errors'] == 1
    assert vars(row) == dict(status='indexed', verdict='PASS', check_method='gsc_api', checked_at='old', session_id='old')
    db.add.assert_not_called()


@pytest.mark.parametrize('code', [403, 429, 500])
def test_google_http_failure_is_unknown(monkeypatch, code):
    gsc_module(monkeypatch)
    client(monkeypatch, lambda req: httpx.Response(code, text='fixture failure'))
    manager = im.IndexManager()
    manager._access_token_for = AsyncMock(return_value='fixture')
    result = asyncio.run(manager.inspect_url_via_gsc(URL, 'sc-domain:matbao.in', 77))
    assert result['success'] is False
    assert 'status' not in result


def test_no_token_does_not_send_http(monkeypatch):
    gsc_module(monkeypatch)
    client(monkeypatch, lambda req: pytest.fail('no credentials must not call HTTP'))
    manager = im.IndexManager()
    manager._access_token_for = AsyncMock(return_value=None)
    assert asyncio.run(manager.inspect_url_via_gsc(URL, 'sc-domain:matbao.in', 77)) == {'success': False, 'error': 'No GSC access token'}
