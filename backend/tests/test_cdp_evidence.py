"""Offline synthetic fixtures; no provider calls."""
from datetime import date
from types import SimpleNamespace as NS
from unittest.mock import Mock
import pytest
from app.cdp import service as s
from test_cdp_bigquery import sdk, isolated_credential_env


def prepared(table, rows):
    c = Mock()
    c.get_table.return_value = NS(location=s.LOCATION, schema=[
        NS(name=k, field_type=sorted(v)[0], mode='NULLABLE') for k,v in s.SPECS[table].items()])
    job = Mock(); job.result.return_value = rows
    c.query.side_effect = [NS(total_bytes_processed=12), job]
    return c, job


def row(table):
    out = dict.fromkeys(s.SPECS[table])
    out['website' if table in s.TABLES[:2] else 'site'] = 'matbao.net'
    return out


@pytest.mark.parametrize('index,operation', [(1,s.issues),(2,s.search_queries),(3,s.search_pages),(4,s.content_performance)])
def test_bounds_nulls_schema(sdk,index,operation):
    table=s.TABLES[index]; c,job=prepared(table,[row(table)])
    out=operation(c,2)
    assert out['status']=='ready' and out['internal_only']
    assert out['freshness']['period_start'] is None
    assert all(v is None for k,v in out['rows'][0].items() if k not in ('website','site'))
    for call in c.query.call_args_list:
        sql=call.args[0]; cfg=call.kwargs['job_config']
        assert 'SELECT *' not in sql and 'LIMIT 100' in sql and '@sites' in sql
        assert f'`{s.PROJECT}.{s.DATASET}.{table}`' in sql and 'matbao.net' not in sql
        assert cfg.query_parameters[0][2]==list(s.site_variants(2))
        assert cfg.maximum_bytes_billed==50*1024*1024
        assert call.kwargs['timeout']==s.TIMEOUT
    assert job.result.call_args.kwargs['max_results']==100
    c,_=prepared(table,[]); c.get_table.return_value.schema[0].field_type='TIMESTAMP'
    with pytest.raises(s.CDPError): operation(c,2)
    c.query.assert_not_called()


@pytest.mark.parametrize('index',[1,2,3,4])
def test_no_fake_period_or_arbitrary_source(index):
    c=Mock()
    for table,ws,start,end in [(s.TABLES[index],2,date(2026,1,1),date(2026,1,2)),
                              ('injected; SELECT *',2,None,None),(s.TABLES[index],3,None,None)]:
        with pytest.raises(s.CDPError): s.read_rows(c,table,ws,start,end)
    assert not c.mock_calls


@pytest.mark.parametrize('value',[-1,float('nan'),float('inf'),True,'1'])
def test_invalid_metrics(sdk,value):
    r=row(s.TABLES[2]); r['click']=value; c,job=prepared(s.TABLES[2],[r])
    with pytest.raises(s.CDPError): s.search_queries(c,2)
    job.cancel.assert_called_once()


@pytest.mark.parametrize('url,expected',[
 ('https://matbao.net/a?q=secret#private','https://matbao.net/a'),
 ('https://www.matbao.net/a','https://www.matbao.net/a'),
 ('https://matbao.in/a','[redacted]'),('https://matbao.net.evil.org/a','[redacted]'),
 ('https://user:pass@matbao.net/a','[redacted]'),('https://matbao.net:443/a','[redacted]'),
 ('https://matbao.net/a%40b.com','[redacted]'),('https://matbao.net/0912345678','[redacted]'),
 ('//matbao.net/a','[redacted]')])
def test_urls(url,expected):
    assert s.safe_page_url(url,2)==expected


def test_watermark_redaction(sdk):
    table=s.TABLES[4]; a=row(table)
    a.update(du_lieu_den=date(2026,1,2),tieu_de='email@example.com',url='https://matbao.net/a?id=1')
    c,_=prepared(table,[a,row(table)]); out=s.content_performance(c,2)
    assert out['freshness']==dict(period_start=None,period_end=None,data_watermark='2026-01-02',scope='returned_rows_only',partial=True)
    assert out['rows'][0]['tieu_de']=='[redacted]' and out['rows'][0]['url']=='https://matbao.net/a'


def test_caps_empty_budget_site(sdk):
    table=s.TABLES[1]; c,_=prepared(table,[row(table)]*101); out=s.issues(c,2)
    assert out['status']=='partial' and len(out['rows'])==100
    c,_=prepared(table,[]); assert s.issues(c,2)['status']=='empty'
    c,_=prepared(table,[]); c.query.side_effect=[NS(total_bytes_processed=s.MAX_BYTES+1)]
    with pytest.raises(s.CDPError): s.issues(c,2)
    assert c.query.call_count==1
    a=row(table); a['website']='matbao.in'; c,_=prepared(table,[a])
    with pytest.raises(s.CDPError): s.issues(c,2)


def test_map(sdk):
    table=s.TABLES[0]; a=row(table)
    a.update(tuan=date(2026,1,1),san_pham='Hosting',nhu_cau='source label',so_cuoc_chat=2,so_nong=None,so_am=0)
    b=dict(a,tuan=date(2026,1,8),so_cuoc_chat=3)
    c,_=prepared(table,[a,b]); out=s.needs_map(c,date(2026,1,1),date(2026,1,31),2)
    assert out['groups'][0]['totals']==dict(so_cuoc_chat=5,so_nong=None,so_am=0)
    assert not out['groups'][0]['totals_complete'] and not out['priorities_inferred']
    c,_=prepared(table,[a,a,b]); out=s.needs_map(c,date(2026,1,1),date(2026,1,31),2)
    assert out['status']=='partial' and out['duplicate_weekly_keys']
    assert out['groups'][0]['weekly_rows']==2
    assert all(v is None for v in out['groups'][0]['totals'].values())


@pytest.mark.parametrize('path',['issues','search-queries','search-pages','content-performance','needs-map'])
def test_new_routes_guard_and_period_rejection(monkeypatch,path):
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from app.cdp import routes as r
    from app.middleware.auth_middleware import get_current_active_user
    app=FastAPI(); app.include_router(r.router)
    db=Mock(); ws=NS(account_id=1,site_url='matbao.net')
    db.query.return_value.filter.return_value.first.return_value=ws
    user=NS(role='admin',account_id=1)
    app.dependency_overrides[r.get_db]=lambda: db
    connect=Mock(side_effect=s.CDPError('not_configured')); monkeypatch.setattr(s,'connect',connect)
    guard=Mock(); monkeypatch.setattr(r,'assert_workspace_access',guard)
    suffix='&start=2026-01-01&end=2026-01-31' if path=='needs-map' else ''
    url=f'/cdp/{path}?workspace_id=2'+suffix
    with TestClient(app) as api:
        assert api.get(url).status_code==401
        app.dependency_overrides[get_current_active_user]=lambda: user
        user.role='editor'; assert api.get(url).status_code==403
        user.role='admin'
        if path!='needs-map':
            for period in ('start=2026-01-01','end=2026-01-31','period=28days','sql=SELECT'):
                assert api.get(url+'&'+period).status_code==422
        else:
            assert api.get('/cdp/needs-map?workspace_id=2&start=2026-02-01&end=2026-01-01').status_code==422
        connect.assert_not_called()
        assert api.get(url).json()==dict(status='not_configured',reason_code='not_configured',workspace_id=2,site='matbao.net')
        guard.assert_called_with(2,user,db)
        for account,site in [(2,'matbao.net'),(1,'matbao.in'),(1,'https://matbao.net.evil.org')]:
            ws.account_id,ws.site_url=account,site
            connect.reset_mock(); assert api.get(url).status_code==403; connect.assert_not_called()
        ws.account_id,ws.site_url=1,'matbao.net'; guard.side_effect=HTTPException(404)
        assert api.get(url).status_code==404


def test_map_capped_and_redacted_totals(sdk):
    table=s.TABLES[0]; a=row(table)
    a.update(tuan=date(2026,1,1),san_pham='Hosting',nhu_cau='contact@example.com',so_cuoc_chat=1,so_nong=0,so_am=0)
    for rows in ([a],[dict(a,nhu_cau='source label')]*100):
        c,_=prepared(table,rows); out=s.needs_map(c,date(2026,1,1),date(2026,1,31),2)
        assert out['status']=='partial'
        assert not out['groups'][0]['totals_complete']
        assert all(v is None for v in out['groups'][0]['totals'].values())


def test_reviewed_schema_contract():
    # Independent transcription of saved schema (no live or /tmp dependency).
    expected = {
        1: 'website san_pham nhu_cau van_de so_lan',
        2: 'site tu_khoa trang click hien_thi ctr vi_tri_tb',
        3: 'site trang click hien_thi ctr vi_tri_tb',
        4: ('site url tieu_de chu_de nhom_dich_vu tu_khoa_chinh ngay_dang nguon '
            'so_ngay_tu_khi_dang click_truoc click_sau hien_thi_sau vi_tri_tb_sau '
            'click_28_ngay_qua so_tu_khoa tu_khoa_nhieu_nhat du_lieu_den'),
    }
    for index, names in expected.items():
        assert list(s.SPECS[s.TABLES[index]]) == names.split()
    assert s.SPECS[s.TABLES[4]]['du_lieu_den'] == {'DATE'}
    assert s.SPECS[s.TABLES[2]]['ctr'] == {'FLOAT', 'FLOAT64'}
    assert s.SPECS[s.TABLES[1]]['so_lan'] == {'INTEGER', 'INT64'}


@pytest.mark.parametrize('index', [2, 4])
@pytest.mark.parametrize('failure,expected', [
    ('budget', 'budget_exceeded'), ('estimate', 'estimate_unavailable'),
    ('metric', 'row_metric_invalid'), ('site', 'row_site_mismatch'),
])
def test_failure_reason_through_actual_run(monkeypatch, sdk, index, failure, expected):
    from app.cdp import routes
    table = s.TABLES[index]
    data = row(table)
    c, job = prepared(table, [data])
    if failure in ('budget', 'estimate'):
        c.query.side_effect = [NS(total_bytes_processed=
            s.MAX_BYTES + 1 if failure == 'budget' else None)]
    elif failure == 'metric':
        data['click' if index == 2 else 'click_sau'] = 'secret-invalid-row'
    else:
        data['site'] = 'secret-other-site'
    monkeypatch.setattr(s, 'connect', lambda: c)
    result = routes.run(lambda client: s.read_rows(client, table, 2),
                        {'workspace_id': 2, 'site': 'matbao.net'})
    assert result == {'status': 'failed', 'reason_code': expected,
                      'workspace_id': 2, 'site': 'matbao.net'}
    c.close.assert_called_once()
    if failure in ('budget', 'estimate'):
        assert c.query.call_count == 1
        job.result.assert_not_called()
    else:
        job.cancel.assert_called_once()


@pytest.mark.parametrize('name,structured,expected,status', [
    ('BadRequest', [{'reason': 'invalidQuery', 'message': 'secret-sql'}], 'provider_invalid_query', 'failed'),
    ('BadRequest', [{'reason': 'secret-unknown'}], 'provider_bad_request', 'failed'),
    ('BadRequest', None, 'provider_bad_request', 'failed'),
    ('BadRequest', [{'reason': 'billingTierLimitExceeded'}], 'provider_billing_limit_exceeded', 'failed'),
    ('BadRequest', [{'reason': 'quotaExceeded'}], 'provider_quota_exceeded', 'failed'),
    ('BadRequest', [{'reason': 'rateLimitExceeded'}], 'provider_rate_limited', 'failed'),
    ('BadRequest', [{'reason': ['secret-malformed']}], 'provider_bad_request', 'failed'),
    ('ResourceExhausted', None, 'provider_quota_exceeded', 'failed'),
    ('DeadlineExceeded', None, 'provider_timeout', 'failed'),
    ('TimeoutError', None, 'provider_timeout', 'failed'),
    ('ServiceUnavailable', None, 'provider_unavailable', 'failed'),
    ('Forbidden', None, 'no_permission', 'no_permission'),
    ('RuntimeError', None, 'failed', 'failed'),
])
@pytest.mark.parametrize('stage', ['metadata', 'dry_run', 'execute', 'result'])
def test_provider_errors_sanitized_through_run(monkeypatch, sdk, name, structured, expected, status, stage):
    from app.cdp import routes
    # Fabricated provider classes: offline and compatible with lazy SDK imports.
    cls = TimeoutError if name == 'TimeoutError' else type(name, (Exception,), {})
    exc = cls('secret-sql SELECT private_row credential-token')
    exc.errors = structured
    c, job = prepared(s.TABLES[2], [])
    if stage == 'metadata':
        c.get_table.side_effect = exc
    elif stage == 'dry_run':
        c.query.side_effect = exc
    elif stage == 'execute':
        c.query.side_effect = [NS(total_bytes_processed=12), exc]
    else:
        job.result.side_effect = exc
        job.cancel.side_effect = RuntimeError('secret-cancel')
    monkeypatch.setattr(s, 'connect', lambda: c)
    assert routes.run(lambda client: s.search_queries(client, 2)) == {
        'status': status, 'reason_code': expected}
    c.close.assert_called_once()


def test_unknown_internal_diagnostics_are_allowlisted(monkeypatch):
    from app.cdp import routes
    c = Mock()
    monkeypatch.setattr(s, 'connect', lambda: c)
    def fail(_):
        raise s.CDPError('secret-status', 'secret-reason')
    assert routes.run(fail) == {'status': 'failed', 'reason_code': 'failed'}
