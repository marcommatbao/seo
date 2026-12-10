"""Offline only: no SDK installation, credentials, ADC or provider calls."""
import sys
import json
from datetime import date
from types import SimpleNamespace as NS, ModuleType
from unittest.mock import Mock
import pytest
from fastapi import HTTPException
from app.cdp import service as s


@pytest.fixture(autouse=True)
def isolated_credential_env(monkeypatch):
    for name in ('CDP_GOOGLE_SERVICE_ACCOUNT_JSON',
                 'CDP_GOOGLE_APPLICATION_CREDENTIALS', 'GOOGLE_APPLICATION_CREDENTIALS'):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def credential_sdk(monkeypatch, sdk):
    oauth = ModuleType('google.oauth2')
    oauth.service_account = NS(Credentials=Mock())
    auth = ModuleType('google.auth')
    auth.default = Mock(side_effect=AssertionError('ADC must not be used'))
    monkeypatch.setitem(sys.modules, 'google.oauth2', oauth)
    monkeypatch.setitem(sys.modules, 'google.oauth2.service_account', oauth.service_account)
    monkeypatch.setitem(sys.modules, 'google.auth', auth)
    sdk.Client = Mock()
    yield oauth.service_account.Credentials, sdk.Client
    auth.default.assert_not_called()


def credential_info():
    # Fabricated metadata only; no real private key and no SDK calls.
    return dict(type='service_account', project_id=s.PROJECT,
                client_email=s.EMAIL, token_uri='https://oauth2.googleapis.com/token')


def test_json_credentials_in_memory(monkeypatch, credential_sdk):
    credentials, bq_client = credential_sdk
    info = credential_info()
    monkeypatch.setenv('CDP_GOOGLE_SERVICE_ACCOUNT_JSON', json.dumps(info))
    monkeypatch.setenv('GOOGLE_APPLICATION_CREDENTIALS', '/unused/generic.json')
    check = Mock(side_effect=AssertionError('No file access'))
    monkeypatch.setattr(s.Path, 'is_file', check)
    monkeypatch.setattr(s.Path, 'read_text', check)
    assert s.connect() is bq_client.return_value
    check.assert_not_called()
    credentials.from_service_account_info.assert_called_once_with(
        info, scopes=['https://www.googleapis.com/auth/bigquery'])
    bq_client.assert_called_once_with(project=s.PROJECT,
        credentials=credentials.from_service_account_info.return_value, location=s.LOCATION)


@pytest.mark.parametrize('raw', ['', '{broken', 'null', '[]', '"text"', ' ' * 32769,
                                  'é' * 16385])
def test_invalid_json_no_fallback(monkeypatch, credential_sdk, raw):
    credentials, bq_client = credential_sdk
    monkeypatch.setenv('CDP_GOOGLE_SERVICE_ACCOUNT_JSON', raw)
    monkeypatch.setenv('GOOGLE_APPLICATION_CREDENTIALS', '/unused/generic.json')
    check = Mock(side_effect=AssertionError('No fallback file access'))
    monkeypatch.setattr(s.Path, 'is_file', check)
    with pytest.raises(s.CDPError, match='not_configured'):
        s.connect()
    check.assert_not_called()
    credentials.from_service_account_info.assert_not_called()
    bq_client.assert_not_called()


@pytest.mark.parametrize('field,value', [('type', 'authorized_user'),
    ('project_id', 'other-project'), ('client_email', 'other@example.com'),
    ('token_uri', 'https://example.com/token')])
def test_json_wrong_identity(monkeypatch, credential_sdk, field, value):
    credentials, bq_client = credential_sdk
    info = credential_info()
    info[field] = value
    monkeypatch.setenv('CDP_GOOGLE_SERVICE_ACCOUNT_JSON', json.dumps(info))
    with pytest.raises(s.CDPError, match='not_configured'):
        s.connect()
    credentials.from_service_account_info.assert_not_called()
    bq_client.assert_not_called()


@pytest.mark.parametrize('path', ['', '/unused/dedicated.json'])
def test_json_dedicated_path_conflict(monkeypatch, credential_sdk, path):
    credentials, bq_client = credential_sdk
    monkeypatch.setenv('CDP_GOOGLE_SERVICE_ACCOUNT_JSON', json.dumps(credential_info()))
    monkeypatch.setenv('CDP_GOOGLE_APPLICATION_CREDENTIALS', path)
    with pytest.raises(s.CDPError, match='not_configured'):
        s.connect()
    credentials.from_service_account_info.assert_not_called()
    bq_client.assert_not_called()


@pytest.mark.parametrize('variable', ['CDP_GOOGLE_APPLICATION_CREDENTIALS',
                                     'GOOGLE_APPLICATION_CREDENTIALS'])
def test_path_credentials_preserved(monkeypatch, tmp_path, credential_sdk, variable):
    credentials, bq_client = credential_sdk
    info = credential_info()
    p = tmp_path / 'fabricated.json'
    p.write_text(json.dumps(info))
    monkeypatch.setenv(variable, str(p))
    assert s.connect() is bq_client.return_value
    credentials.from_service_account_info.assert_called_once_with(
        info, scopes=['https://www.googleapis.com/auth/bigquery'])


@pytest.mark.parametrize('size,accepted', [(32768, True), (32769, False)])
def test_json_size_boundary(monkeypatch, credential_sdk, size, accepted):
    credentials, bq_client = credential_sdk
    raw = json.dumps(credential_info())
    monkeypatch.setenv('CDP_GOOGLE_SERVICE_ACCOUNT_JSON', raw + ' ' * (size - len(raw)))
    if accepted:
        assert s.connect() is bq_client.return_value
        credentials.from_service_account_info.assert_called_once()
    else:
        with pytest.raises(s.CDPError, match='not_configured'):
            s.connect()
        credentials.from_service_account_info.assert_not_called()
        bq_client.assert_not_called()


def test_no_credentials_never_uses_adc(credential_sdk):
    credentials, bq_client = credential_sdk
    with pytest.raises(s.CDPError, match='not_configured'):
        s.connect()
    credentials.from_service_account_info.assert_not_called()
    bq_client.assert_not_called()


@pytest.fixture
def sdk(monkeypatch):
    bq = ModuleType('google.cloud.bigquery')
    bq.QueryJobConfig = lambda **kw: NS(**kw)
    bq.ArrayQueryParameter = lambda *args: args
    bq.ScalarQueryParameter = lambda *args: args
    cloud = ModuleType('google.cloud')
    cloud.bigquery = bq
    monkeypatch.setitem(sys.modules, 'google.cloud', cloud)
    monkeypatch.setitem(sys.modules, 'google.cloud.bigquery', bq)
    return bq


def client():
    c = Mock()
    c.get_table.return_value = NS(location=s.LOCATION, schema=[
        NS(name=k, field_type=sorted(v)[0], mode='NULLABLE') for k, v in s.SPECS[s.TABLES[0]].items()])
    return c


@pytest.mark.parametrize('host', ['matbao.in.evil.org', 'https://matbao.in@evil.org',
    'https://matbao.in.evil.org', 'https://matbao.in:443', 'https://matbao.in/?id=1',
    'https://evil.org/matbao.in', 'https://www.matbao.in', 'sc-domain:matbao.in'])
def test_bad_site(host):
    assert not s.valid_site(host)


@pytest.mark.parametrize('host', ['matbao.in', 'https://matbao.in/', 'http://matbao.in'])
def test_site(host):
    assert s.valid_site(host)


def test_missing_credentials_no_adc(monkeypatch):
    monkeypatch.delenv('CDP_GOOGLE_APPLICATION_CREDENTIALS', raising=False)
    monkeypatch.delenv('GOOGLE_APPLICATION_CREDENTIALS', raising=False)
    with pytest.raises(s.CDPError, match='not_configured'):
        s.connect()


def test_wrong_identity(monkeypatch, tmp_path):
    p = tmp_path / 'credential.json'
    p.write_text('{"type":"service_account","client_email":"other@example.com"}')
    monkeypatch.setenv('CDP_GOOGLE_APPLICATION_CREDENTIALS', str(p))
    with pytest.raises(s.CDPError, match='not_configured'):
        s.connect()


def test_allowlist_and_schema():
    c = client()
    with pytest.raises(s.CDPError):
        s.metadata(c, 'raw_ga4')
    c.get_table.assert_not_called()
    c.get_table.return_value.location = 'US'
    with pytest.raises(s.CDPError, match='region_mismatch'):
        s.metadata(c, s.TABLES[0])
    c.get_table.return_value.location = s.LOCATION
    c.get_table.return_value.schema[0].field_type = 'STRING'
    with pytest.raises(s.CDPError, match='schema_mismatch'):
        s.metadata(c, s.TABLES[0])
    c.query.assert_not_called()


def test_unknown_metadata_only():
    c = client()
    assert s.metadata(c, s.TABLES[5])['status'] == 'metadata_only'
    c.query.assert_not_called()


def test_budget_and_parameterized_select(sdk):
    c = client()
    dry = NS(total_bytes_processed=1000)
    job = Mock()
    job.result.return_value = [dict(tuan=date(2026, 11, 2), website='matbao.in',
        nhu_cau='email@example.com', san_pham='Hosting', so_cuoc_chat=2, so_nong=1, so_am=1)]
    c.query.side_effect = [dry, job]
    out = s.needs(c, date(2026, 11, 1), date(2026, 11, 30))
    assert out['status'] == 'ready'
    assert out['rows'][0]['nhu_cau'] == '[redacted]'
    for call in c.query.call_args_list:
        sql = call.args[0]
        cfg = call.kwargs['job_config']
        assert 'SELECT *' not in sql and 'raw_' not in sql
        assert '@start' in sql and '@sites' in sql and 'LIMIT 100' in sql
        assert cfg.maximum_bytes_billed == s.MAX_BYTES
        assert cfg.query_parameters[0][2] == list(s.site_variants())
        assert call.kwargs['job_retry'] is None
    assert c.query.call_args_list[0].kwargs['job_config'].dry_run
    assert job.result.call_args.kwargs['max_results'] == 100


def test_over_budget_no_execution(sdk):
    c = client()
    c.query.return_value.total_bytes_processed = s.MAX_BYTES + 1
    with pytest.raises(s.CDPError):
        s.needs(c, date(2026, 11, 1), date(2026, 11, 2))
    assert c.query.call_count == 1


def test_empty_timeout_and_period(sdk):
    c = client()
    job = Mock()
    job.result.return_value = []
    c.query.side_effect = [NS(total_bytes_processed=0), job]
    assert s.needs(c, date(2026, 11, 1), date(2026, 11, 2))['status'] == 'empty'
    c.query.side_effect = [NS(total_bytes_processed=0), job]
    job.result.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        s.needs(c, date(2026, 11, 1), date(2026, 11, 2))
    job.cancel.assert_called_once()
    c.reset_mock()
    with pytest.raises(s.CDPError):
        s.needs(c, date(2026, 11, 2), date(2026, 11, 1))
    c.get_table.assert_not_called()


@pytest.mark.parametrize('text', ['hi a@b.com', '+84 912 345 678', 'session_id xyz',
    'x'*241, 'https://matbao.in/private?id=7', 'hello\nworld'])
def test_redaction(text):
    assert s.safe_text(text) == '[redacted]'


def test_scope_db_and_principal(monkeypatch):
    from app.cdp import routes as r
    guard = Mock()
    monkeypatch.setattr(r, 'assert_workspace_access', guard)
    db = Mock()
    ws = NS(account_id=1, site_url='https://matbao.in/')
    db.query.return_value.filter.return_value.first.return_value = ws
    user = NS(account_id=1)
    r.scope(db, user)
    # Existing internal workspaces and superadmin have legacy NULL account IDs.
    ws.account_id = None
    r.scope(db, NS(role='superadmin', account_id=None))
    ws.account_id = 1
    r.scope(db, user)
    guard.assert_called_with(1, user, db)
    for account, site, principal in [(2, 'matbao.in', 1), (1, 'matbao.in', 2),
                                      (1, 'https://matbao.in.evil', 1)]:
        ws.account_id, ws.site_url = account, site
        with pytest.raises(HTTPException):
            r.scope(db, NS(account_id=principal))
    guard.side_effect = HTTPException(404)
    with pytest.raises(HTTPException):
        r.scope(db, user)


def test_partial_and_error_sanitization():
    c = client()
    c.get_table.side_effect = [RuntimeError('secret row')] * 6
    result = s.discover(c)
    assert result['status'] == 'failed' and 'secret' not in str(result)
    c.get_table.side_effect = [NS(location='US')] + [RuntimeError()] * 5
    assert s.discover(c)['status'] == 'partial'
    Forbidden = type('Forbidden', (Exception,), {})
    assert s.error_status(Forbidden('secret')) == 'no_permission'


def test_routes_auth_and_no_provider_on_invalid_requests(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.cdp import routes as r
    from app.middleware.auth_middleware import get_current_active_user
    app = FastAPI()
    app.include_router(r.router)
    db = Mock()
    db.query.return_value.filter.return_value.first.return_value = NS(account_id=1, site_url='matbao.in')
    app.dependency_overrides[r.get_db] = lambda: db
    monkeypatch.setattr(r, 'assert_workspace_access', Mock())
    connect = Mock(side_effect=s.CDPError('not_configured'))
    monkeypatch.setattr(s, 'connect', connect)
    with TestClient(app) as api:
        assert api.get('/cdp/status').status_code == 401
        app.dependency_overrides[get_current_active_user] = lambda: NS(role='editor', account_id=1)
        assert api.get('/cdp/status').status_code == 403
        connect.assert_not_called()
        app.dependency_overrides[get_current_active_user] = lambda: NS(role='admin', account_id=1)
        assert api.get('/cdp/needs?start=2026-12-01&end=2026-11-01').status_code == 422
        connect.assert_not_called()
        assert api.get('/cdp/status').json() == {'status': 'not_configured', 'reason_code': 'not_configured', 'workspace_id': 1, 'site': 'matbao.in'}
        assert api.get('/cdp/needs?start=invalid&end=2026-11-01').status_code == 422


def test_schema_failure_prevents_query_and_row_cap(sdk):
    c = client()
    c.get_table.return_value.schema = []
    with pytest.raises(s.CDPError):
        s.needs(c, date(2026, 11, 1), date(2026, 11, 2))
    c.query.assert_not_called()
    c = client()
    row = dict(tuan=date(2026, 11, 1), website='matbao.in', nhu_cau='Hosting',
               san_pham='Hosting', so_cuoc_chat=1, so_nong=0, so_am=1)
    job = Mock()
    job.result.return_value = [row] * 101
    c.query.side_effect = [NS(total_bytes_processed=100), job]
    result = s.needs(c, date(2026, 11, 1), date(2026, 11, 2))
    assert len(result['rows']) == 100 and result['possibly_truncated']


@pytest.mark.parametrize('workspace_id,host', [(1, 'matbao.in'), (2, 'matbao.net')])
def test_selected_site_query_isolation(sdk, workspace_id, host):
    c = client()
    job = Mock()
    job.result.return_value = []
    c.query.side_effect = [NS(total_bytes_processed=0), job]
    s.needs(c, date(2026, 11, 1), date(2026, 11, 30), workspace_id)
    expected = [host, f'https://{host}', f'https://{host}/',
                f'http://{host}', f'http://{host}/', f'sc-domain:{host}']
    for call in c.query.call_args_list:
        assert call.kwargs['job_config'].query_parameters[0][2] == expected
        assert host not in call.args[0]  # parameter values only
        assert call.kwargs['location'] == s.LOCATION
        assert call.kwargs['timeout'] == s.TIMEOUT
        assert call.kwargs['job_config'].maximum_bytes_billed == s.MAX_BYTES


@pytest.mark.parametrize('workspace_id', [0, -1, 3, 'matbao.net', True])
def test_service_invalid_workspace_no_provider(workspace_id):
    c = client()
    with pytest.raises(s.CDPError):
        s.needs(c, date(2026, 11, 1), date(2026, 11, 2), workspace_id)
    assert not c.mock_calls


@pytest.mark.parametrize('workspace_id,host', [(1, 'matbao.in'), (2, 'matbao.net')])
def test_exact_selected_db_root(workspace_id, host):
    for root in s.site_variants(workspace_id)[:-1]:
        assert s.valid_site(root, workspace_id)
    other = 'matbao.net' if workspace_id == 1 else 'matbao.in'
    for bad in [other, f'https://{other}/', f'sc-domain:{host}',
                f'https://www.{host}', f'https://{host}:443',
                f'https://{host}/path', f'https://{host}/?q=1',
                f'https://{host}/#a', f'https://{host}@evil.org',
                f'https://{host}.evil.org', f'\nhttps://{host}/']:
        assert not s.valid_site(bad, workspace_id)


def test_workspace_routes_metadata_and_denials(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.cdp import routes as r
    from app.middleware.auth_middleware import get_current_active_user
    app = FastAPI()
    app.include_router(r.router)
    db = Mock()
    ws = NS(account_id=None, site_url='https://matbao.net/')
    db.query.return_value.filter.return_value.first.return_value = ws
    user = NS(role='admin', account_id=None)
    app.dependency_overrides[r.get_db] = lambda: db
    app.dependency_overrides[get_current_active_user] = lambda: user
    guard = Mock()
    monkeypatch.setattr(r, 'assert_workspace_access', guard)
    c = client()
    connect = Mock(return_value=c)
    monkeypatch.setattr(s, 'connect', connect)
    monkeypatch.setattr(s, 'discover', Mock(return_value={'status': 'ready', 'tables': {}}))
    read = Mock(return_value={'status': 'empty', 'rows': []})
    monkeypatch.setattr(s, 'needs', read)
    with TestClient(app) as api:
        paths = ['/cdp/status', '/cdp/schema', '/cdp/needs?start=2026-11-01&end=2026-11-30']
        for path in paths:
            sep = '&' if '?' in path else '?'
            result = api.get(path + sep + 'workspace_id=2')
            assert result.status_code == 200
            assert result.json()['workspace_id'] == 2
            assert result.json()['site'] == 'matbao.net'
            guard.assert_called_with(2, user, db)
        read.assert_called_once_with(c, date(2026, 11, 1), date(2026, 11, 30), 2)
        for path in paths:
            sep = '&' if '?' in path else '?'
            for invalid in ['0', '-1', '3', 'bad']:
                connect.reset_mock()
                assert api.get(path + sep + 'workspace_id=' + invalid).status_code in (403, 422)
                connect.assert_not_called()
            for owner, principal, root in [(2, 1, 'matbao.net'),
                    (1, 2, 'matbao.net'), (1, 1, 'matbao.in'),
                    (1, 1, 'https://matbao.net.evil.org')]:
                ws.account_id, user.account_id, ws.site_url = owner, principal, root
                connect.reset_mock()
                assert api.get(path + sep + 'workspace_id=2').status_code == 403
                connect.assert_not_called()
        ws.account_id, user.account_id, ws.site_url = 1, 1, 'matbao.net'
        guard.side_effect = HTTPException(404)
        connect.reset_mock()
        assert api.get('/cdp/status?workspace_id=2').status_code == 404
        connect.assert_not_called()
