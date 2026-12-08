"""Offline source admission and measured Google regressions; no app.main."""
import asyncio
from types import ModuleType, SimpleNamespace as NS
from unittest.mock import Mock
import sys

import httpx
import pytest
from test_matbao_index import no_network, client, bulk  # fixtures: socket/DB disabled
from app.services import sitemap_crawler as sitemap


@pytest.mark.parametrize('url', [
    'http://localhost:3002/a', 'http://localhost./a', 'http://x.localhost/a',
    'http://service.internal/a', 'http://box.local/a', 'http://intranet/a',
    'http://127.0.0.1/a', 'http://10.2.3.4/a', 'http://100.64.0.1/a',
    'http://[::1]/a', 'http://[::ffff:127.0.0.1]/a', 'http://2130706433/a',
    'file:///tmp/a', 'http://u:password@matbao.in/a', 'http://matbao.in:bad/a',
])
def test_lexical_rejections_without_dns(url):
    assert sitemap.source_rejection(url)


def test_bad_source_group_stops_before_any_article_fetch(monkeypatch):
    seen = []
    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, text='<urlset>' + ''.join(
            f'<url><loc>http://localhost:3002/articles/{i}?token=private</loc></url>' for i in range(500)) + '</urlset>')
    client(monkeypatch, handler)
    with pytest.raises(sitemap.SourceInvalid) as error:
        asyncio.run(sitemap.detect_and_get_urls('https://matbao.in'))
    report = error.value.report
    assert (report['found'], report['accepted'], report['rejected']) == (500, 0, 500)
    assert report['reason_counts'] == {'internal_host': 500}
    assert len(report['examples']) == 3
    assert 'private' not in str(report) and '?' not in str(report)
    assert seen == ['https://matbao.in/sitemap.xml']


def test_mixed_source_original_identity_and_nested_relative(monkeypatch):
    seen = []
    def handler(req):
        seen.append(str(req.url))
        if req.url.path == '/sitemap.xml':
            return httpx.Response(200, text='<sitemapindex><sitemap><loc>/maps/child.xml</loc></sitemap><sitemap><loc>http://localhost:3002/hidden.xml</loc></sitemap></sitemapindex>')
        return httpx.Response(200, text='<urlset><url><loc>../articles/a?lang=vi</loc></url><url><loc>http://u:password@localhost:3002/a?secret=value</loc></url><url><loc>http://[broken/a</loc></url></urlset>')
    client(monkeypatch, handler)
    rows = asyncio.run(sitemap.detect_and_get_urls('https://matbao.in'))
    assert [r['url'] for r in rows] == ['https://matbao.in/articles/a?lang=vi']
    r = rows.source_quality
    assert (r['found'], r['accepted'], r['rejected'], r['sitemaps_rejected']) == (3, 1, 2, 1)
    assert r['source_origin'] == 'https://matbao.in'
    assert 'password' not in str(r) and 'secret' not in str(r)
    assert seen == ['https://matbao.in/sitemap.xml', 'https://matbao.in/maps/child.xml']


def test_measured_google_failures_unknown_and_neutral():
    result = sitemap.google_measurement([
        ('gsc_api', 'PASS', 'indexed', 2), ('gsc_api', 'FAIL', 'not_indexed', 1),
        ('gsc_api', 'NEUTRAL', 'excluded', 35), ('gsc_api', 'PASS', 'error', 4),
        ('crawler', 'PASS', 'indexed', 8), (None, None, 'not_indexed', 5),
        ('gsc_api', 'VERDICT_UNSPECIFIED', 'pending', 1)])
    assert result == dict(measured_google_index_rate=5.3, google_checked_urls=38,
                          google_indexed_urls=2, unknown_urls=14, check_failed_urls=4)
    assert sitemap.google_measurement([('error', None, 'error', 500)])['measured_google_index_rate'] is None
    assert sitemap.google_measurement([('gsc_api', 'FAIL', 'not_indexed', 1)])['measured_google_index_rate'] == 0
    assert sitemap.google_measurement([])['measured_google_index_rate'] is None


def test_invalid_admission_never_creates_session_or_changes_history(monkeypatch, bulk):
    from app.models.index_status import UrlIndexStatus
    module = ModuleType('app.models.workspace')
    module.Workspace = NS(id=UrlIndexStatus.workspace_id)
    monkeypatch.setitem(sys.modules, module.__name__, module)
    query = Mock()
    query.filter.return_value = query
    query.first.return_value = NS(site_url='https://matbao.in')
    db = Mock()
    db.query.return_value = query
    monkeypatch.setattr(bulk, 'SessionLocal', lambda: db)
    client(monkeypatch, lambda req: httpx.Response(200, text='<urlset><url><loc>http://localhost:3002/a</loc></url></urlset>'))
    with pytest.raises(sitemap.SourceInvalid):
        asyncio.run(bulk.BulkIndexChecker().start_bulk_scan(77))
    assert db.query.call_count == 1  # workspace only; never touch existing URL/session rows
    db.add.assert_not_called()
    db.commit.assert_not_called()
    db.close.assert_called_once()


def route_function(name):
    """Execute the actual route body without importing API startup/dependencies."""
    import ast
    from pathlib import Path
    from fastapi import HTTPException
    tree = ast.parse((Path(__file__).parents[1] / 'app/api/routes/index_mgr.py').read_text())
    node = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
    node.decorator_list = []
    node.args.defaults = [ast.Constant(None) for _ in node.args.defaults]
    module = ast.Module(body=[ast.ImportFrom(module='__future__', names=[ast.alias(name='annotations')], level=0), node], type_ignores=[])
    env = {'HTTPException': HTTPException, 'logger': Mock(), 'assert_workspace_access': Mock()}
    exec(compile(ast.fix_missing_locations(module), '<actual-index-route>', 'exec'), env)
    return env[name], env


def test_actual_start_route_controlled_422_scoped_before_admission(monkeypatch, bulk):
    from unittest.mock import AsyncMock
    from fastapi import HTTPException
    quota = ModuleType('app.core.rate_limiter')
    quota.enforce_account_quota = Mock()
    monkeypatch.setitem(sys.modules, quota.__name__, quota)
    workspace = ModuleType('app.models.workspace')
    workspace.Workspace = NS()
    monkeypatch.setitem(sys.modules, workspace.__name__, workspace)
    report = {'source_origin': 'https://matbao.in', 'found': 500, 'accepted': 0, 'rejected': 500,
              'sitemaps_found': 0, 'sitemaps_accepted': 0, 'sitemaps_rejected': 0,
              'reason_counts': {'internal_host': 500}, 'examples': []}
    prepare = AsyncMock(side_effect=sitemap.SourceInvalid(report))
    monkeypatch.setattr(bulk, 'start_bulk_scan', prepare)
    fn, env = route_function('bulk_scan_start')
    env['_dispatch_or_run_inline'] = AsyncMock()
    with pytest.raises(HTTPException) as error:
        asyncio.run(fn(NS(scan_all_sites=False, workspace_id=77, limit=500), NS(role='user')))
    assert error.value.status_code == 422
    assert error.value.detail == {'code': 'source_invalid', 'message': 'Cần sửa sitemap nguồn', 'report': report}
    env['assert_workspace_access'].assert_called_once()
    env['_dispatch_or_run_inline'].assert_not_called()
    env['assert_workspace_access'].side_effect = HTTPException(403)
    prepare.reset_mock()
    with pytest.raises(HTTPException) as error:
        asyncio.run(fn(NS(scan_all_sites=False, workspace_id=78), NS(role='user')))
    assert error.value.status_code == 403
    prepare.assert_not_called()


def test_mixed_admission_keeps_identity_caps_batch_and_reports_skips(monkeypatch, bulk):
    from app.models.index_status import UrlIndexStatus
    workspace = ModuleType('app.models.workspace')
    workspace.Workspace = NS(id=UrlIndexStatus.workspace_id)
    monkeypatch.setitem(sys.modules, workspace.__name__, workspace)
    query = Mock()
    query.filter.return_value = query
    query.first.return_value = NS(site_url='https://matbao.in', name='fixture')
    query.all.return_value = []
    db = Mock()
    db.query.return_value = query
    monkeypatch.setattr(bulk, 'SessionLocal', lambda: db)
    client(monkeypatch, lambda req: httpx.Response(200, text='<urlset>' + ''.join(
        f'<url><loc>https://matbao.in/articles/{i}?lang=vi</loc></url>' for i in range(505)) +
        '<url><loc>http://localhost:3002/no</loc></url></urlset>'))
    result = asyncio.run(bulk.BulkIndexChecker().start_bulk_scan(77, limit=10000))
    assert result['scan_urls'] == 500
    assert result['source_quality']['rejected'] == 1
    assert result['source_quality']['accepted'] == 505
    assert result['urls_data'][0]['url'] == 'https://matbao.in/articles/0?lang=vi'
    assert db.add.call_count == 1  # queued session only, no URL-status inserts
    assert db.add.call_args.args[0].total_urls == 500


@pytest.mark.parametrize('groups,expected', [
    ([('error', None, 'error', 500)], dict(gsc_api=0, crawler=0, errors=500, unknown=0)),
    ([('crawler', None, 'error', 500)], dict(gsc_api=0, crawler=0, errors=500, unknown=0)),
    ([('gsc_api', 'PASS', 'error', 500)], dict(gsc_api=0, crawler=0, errors=500, unknown=0)),
    ([('crawler', None, 'pending', 200), (None, None, None, 300)], dict(gsc_api=0, crawler=0, errors=0, unknown=500)),
    ([('crawler', None, 'indexed', 100), ('gsc_api', 'NEUTRAL', 'excluded', 100),
      ('gsc_api', None, 'indexed', 100), ('crawler', None, 'error', 100),
      (None, None, 'not_indexed', 100)], dict(gsc_api=100, crawler=100, errors=100, unknown=200)),
])
def test_actual_dashboard_old_error_zero_is_unknown_and_query_scoped(monkeypatch, bulk, groups, expected):
    from app.models.index_status import UrlIndexStatus
    from app.services.index_manager import _manager
    workspace = ModuleType('app.models.workspace')
    workspace.Workspace = NS(id=UrlIndexStatus.workspace_id)
    monkeypatch.setitem(sys.modules, workspace.__name__, workspace)
    def query(first=None, rows=None):
        q = Mock()
        q.filter.return_value = q
        q.group_by.return_value = q
        q.order_by.return_value = q
        q.first.return_value = first
        q.all.return_value = rows
        return q
    status_counts = {}
    for _, _, status, count in groups:
        status_counts[status] = status_counts.get(status, 0) + count
    queries = [query(NS(name='fixture', site_url='https://matbao.in')),
               query(rows=list(status_counts.items())),
               query(rows=groups), query()]
    db = Mock()
    db.query.side_effect = queries
    monkeypatch.setattr(sys.modules['app.models.database'], 'SessionLocal', lambda: db)
    monkeypatch.setattr(_manager, 'has_service_account', lambda: False)
    fn, _ = route_function('workspace_index_status')
    result = asyncio.run(fn(77))
    assert result['index_rate'] == round(status_counts.get('indexed', 0) / 500 * 100, 1)  # legacy aggregate
    assert result['measured_google_index_rate'] == (0.0 if expected['gsc_api'] else None)
    assert result['method_breakdown'] == expected
    assert sum(result['method_breakdown'].values()) == result['total_urls'] == 500
    assert result['google_checked_urls'] == expected['gsc_api']
    assert result['check_failed_urls'] == expected['errors']
    for q in queries:
        assert 'workspace_id' in str(q.filter.call_args.args[0])
        assert q.filter.call_args.args[0].right.value == 77
