"""Fixed-source BigQuery reader. SDK imports are lazy; never use ambient ADC."""
import json
import math
import os
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, unquote

PROJECT = 'tough-anagram-490809-k3'
DATASET = 'cdp_share_seo'
LOCATION = 'asia-southeast1'
EMAIL = f'genseo-reader@{PROJECT}.iam.gserviceaccount.com'
MAX_BYTES = 50 * 1024 * 1024  # per job; dry run AND execution checked
TIMEOUT = 15
ROW_CAP = 100
TABLES = (
    'nhu_cau_chat_theo_tuan', 'van_de_khach_hay_gap',
    'tu_khoa_search_console_28_ngay', 'trang_search_console_28_ngay',
    'hieu_qua_bai_viet', 'ai_visibility_theo_ngay',
)
# Accepted types are checked against metadata, never inferred from values.
STRING = {'STRING'}
INTEGER = {'INTEGER', 'INT64'}
FLOAT = {'FLOAT', 'FLOAT64'}
# Confirmed against saved metadata; aliases follow the BigQuery SDK.
SPECS = {
    TABLES[0]: {'tuan': {'DATE'}, 'website': STRING, 'nhu_cau': STRING,
                'san_pham': STRING, 'so_cuoc_chat': INTEGER, 'so_nong': INTEGER,
                'so_am': INTEGER},
    TABLES[1]: {'website': STRING, 'san_pham': STRING, 'nhu_cau': STRING,
                'van_de': STRING, 'so_lan': INTEGER},
    TABLES[2]: {'site': STRING, 'tu_khoa': STRING, 'trang': STRING,
                'click': INTEGER, 'hien_thi': INTEGER, 'ctr': FLOAT, 'vi_tri_tb': FLOAT},
    TABLES[3]: {'site': STRING, 'trang': STRING, 'click': INTEGER,
                'hien_thi': INTEGER, 'ctr': FLOAT, 'vi_tri_tb': FLOAT},
    TABLES[4]: {'site': STRING, 'url': STRING, 'tieu_de': STRING, 'chu_de': STRING,
                'nhom_dich_vu': STRING, 'tu_khoa_chinh': STRING, 'ngay_dang': {'DATE'},
                'nguon': STRING, 'so_ngay_tu_khi_dang': INTEGER, 'click_truoc': INTEGER,
                'click_sau': INTEGER, 'hien_thi_sau': INTEGER, 'vi_tri_tb_sau': FLOAT,
                'click_28_ngay_qua': INTEGER, 'so_tu_khoa': INTEGER,
                'tu_khoa_nhieu_nhat': STRING, 'du_lieu_den': {'DATE'}},
}
# Only confirmed pairs; never derive hosts from caller input or DB values.
WORKSPACE_SITES = {1: 'matbao.in', 2: 'matbao.net'}


def site_variants(workspace_id=1):
    if type(workspace_id) is not int or workspace_id not in WORKSPACE_SITES:
        raise CDPError('schema_mismatch')
    host = WORKSPACE_SITES[workspace_id]
    return (host, f'https://{host}', f'https://{host}/',
            f'http://{host}', f'http://{host}/', f'sc-domain:{host}')


PII = re.compile(r'@|(?:\+?\d[\s().-]*){7,}|\b(?:user[_ -]?id|cookie|session[_ -]?id)\b', re.I)


class CDPError(Exception):
    def __init__(self, status, reason_code=None):
        super().__init__(status)
        self.status = status
        self.reason_code = reason_code or status


def valid_site(value, workspace_id=1):
    if type(workspace_id) is not int or workspace_id not in WORKSPACE_SITES:
        return False
    return isinstance(value, str) and value in site_variants(workspace_id)[:-1]


def connect():
    # Explicit JSON is dedicated to CDP; its presence must never fall back.
    secret_json = os.environ.get('CDP_GOOGLE_SERVICE_ACCOUNT_JSON')
    dedicated_path = os.environ.get('CDP_GOOGLE_APPLICATION_CREDENTIALS')
    try:
        if secret_json is not None:
            if dedicated_path is not None or len(secret_json.encode('utf-8')) > 32768:
                raise ValueError()
            info = json.loads(secret_json)
        else:
            path = dedicated_path or os.environ.get('GOOGLE_APPLICATION_CREDENTIALS')
            if not path:
                raise ValueError()
            p = Path(path)
            if not p.is_file() or p.stat().st_size > 32768:
                raise ValueError()
            info = json.loads(p.read_text())
        if (info.get('type') != 'service_account' or info.get('project_id') != PROJECT
                or info.get('client_email') != EMAIL
                or info.get('token_uri') != 'https://oauth2.googleapis.com/token'):
            raise ValueError()
        from google.oauth2 import service_account
        from google.cloud import bigquery
        # jobs.insert requires the BigQuery scope even for SELECT/dry-run jobs.
        # Dataset IAM stays Data Viewer; fixed SELECT-only code limits operations.
        credentials = service_account.Credentials.from_service_account_info(
            info, scopes=['https://www.googleapis.com/auth/bigquery'])
        return bigquery.Client(project=PROJECT, credentials=credentials, location=LOCATION)
    except Exception:
        raise CDPError('not_configured') from None


def error_status(exc):
    if isinstance(exc, CDPError):
        return exc.status
    # Never serialize provider exceptions: may contain query/row/credential data.
    if type(exc).__name__ in ('Forbidden', 'Unauthorized', 'PermissionDenied'):
        return 'no_permission'
    return 'failed'


# Only static codes leave the service, never provider text, SQL, rows or credentials.
REASON_CODES = frozenset({
    'failed', 'not_configured', 'no_permission', 'schema_mismatch',
    'region_mismatch', 'budget_exceeded', 'estimate_unavailable',
    'row_metric_invalid', 'row_site_mismatch', 'row_date_invalid',
    'provider_bad_request', 'provider_invalid_query', 'provider_quota_exceeded',
    'provider_rate_limited', 'provider_timeout', 'provider_unavailable',
    'provider_not_found', 'provider_internal_error', 'provider_billing_limit_exceeded',
})
BAD_REQUEST_REASONS = {
    'invalidQuery': 'provider_invalid_query',
    'billingTierLimitExceeded': 'provider_billing_limit_exceeded',
    'quotaExceeded': 'provider_quota_exceeded',
    'rateLimitExceeded': 'provider_rate_limited',
    'jobRateLimitExceeded': 'provider_rate_limited',
    'resourcesExceeded': 'provider_quota_exceeded',
    'responseTooLarge': 'provider_quota_exceeded',
}
PROVIDER_REASONS = {
    'Forbidden': 'no_permission', 'Unauthorized': 'no_permission',
    'PermissionDenied': 'no_permission',
    'ResourceExhausted': 'provider_quota_exceeded',
    'TooManyRequests': 'provider_quota_exceeded',
    'DeadlineExceeded': 'provider_timeout', 'GatewayTimeout': 'provider_timeout',
    'ServiceUnavailable': 'provider_unavailable', 'NotFound': 'provider_not_found',
    'InternalServerError': 'provider_internal_error',
}


def error_details(exc):
    status = error_status(exc)
    if status not in {'failed', 'not_configured', 'no_permission',
                      'schema_mismatch', 'region_mismatch'}:
        status = 'failed'
    reason = 'failed'
    if isinstance(exc, CDPError):
        if isinstance(exc.reason_code, str) and exc.reason_code in REASON_CODES:
            reason = exc.reason_code
    elif isinstance(exc, TimeoutError):
        reason = 'provider_timeout'
    elif type(exc).__name__ == 'BadRequest':
        reason = 'provider_bad_request'
        errors = getattr(exc, 'errors', None)
        if isinstance(errors, (list, tuple)):
            for error in errors:
                code = error.get('reason') if isinstance(error, dict) else None
                if isinstance(code, str) and code in BAD_REQUEST_REASONS:
                    reason = BAD_REQUEST_REASONS[code]
                    break
    else:
        reason = PROVIDER_REASONS.get(type(exc).__name__, 'failed')
    return {'status': status, 'reason_code': reason}


def metadata(client, table):
    if table not in TABLES:
        raise CDPError('schema_mismatch')
    t = client.get_table(f'{PROJECT}.{DATASET}.{table}', timeout=TIMEOUT, retry=None)
    if (t.location or '').lower() != LOCATION:
        raise CDPError('region_mismatch')
    fields = {f.name: f for f in t.schema}
    expected = SPECS.get(table)
    if expected and any(k not in fields or fields[k].field_type not in types
                        or fields[k].mode not in ('NULLABLE', 'REQUIRED') for k, types in expected.items()):
        raise CDPError('schema_mismatch')
    # Unknown schemas remain metadata-only even after discovery, pending review.
    return {'status': 'ready' if expected else 'metadata_only',
            'fields': [{'name': f.name, 'type': f.field_type, 'mode': f.mode} for f in t.schema]}


def discover(client):
    result = {}
    for table in TABLES:
        try:
            result[table] = metadata(client, table)
        except Exception as exc:
            result[table] = error_details(exc)
    statuses = {x['status'] for x in result.values()}
    return {'status': 'ready' if statuses <= {'ready', 'metadata_only'} else
            (next(iter(statuses)) if len(statuses) == 1 else 'partial'), 'tables': result}


def safe_text(value, url=False):
    if not isinstance(value, str) or len(value) > 240 or PII.search(value) or any(ord(c) < 32 for c in value):
        return '[redacted]'
    # URLs can carry identifiers in path/query; do not expose them as evidence.
    if url or '://' in value:
        return '[redacted]'
    return value


def needs(client, start, end, workspace_id=1):
    sites = site_variants(workspace_id)  # Validate before provider operations.
    if not isinstance(start, date) or not isinstance(end, date) or not 0 <= (end-start).days <= 90:
        raise CDPError('schema_mismatch')
    result = read_rows(client, TABLES[0], workspace_id, start, end)
    result['period'] = {'start': start.isoformat(), 'end': end.isoformat()}
    return result


def safe_page_url(value, workspace_id):
    site_variants(workspace_id)
    if not isinstance(value, str) or len(value) > 2048 or any(ord(c) < 32 for c in value):
        return '[redacted]'
    try:
        parsed = urlsplit(value)
        host = WORKSPACE_SITES[workspace_id]
        if (parsed.scheme not in ('https', 'http') or parsed.hostname not in (host, 'www.' + host)
                or parsed.username is not None or parsed.password is not None or parsed.port is not None
                or '\\' in value or PII.search(unquote(parsed.path))):
            return '[redacted]'
        return urlunsplit((parsed.scheme, parsed.hostname, parsed.path, '', ''))
    except ValueError:
        return '[redacted]'


def metric(value, integer=False):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CDPError('failed', 'row_metric_invalid')
    if not math.isfinite(value) or value < 0 or (integer and not isinstance(value, int)):
        raise CDPError('failed', 'row_metric_invalid')
    return value


def read_rows(client, table, workspace_id=1, start=None, end=None):
    sites = site_variants(workspace_id)
    if table not in SPECS:
        raise CDPError('schema_mismatch')
    dated = table == TABLES[0]
    if dated:
        if not isinstance(start, date) or not isinstance(end, date) or not 0 <= (end-start).days <= 90:
            raise CDPError('schema_mismatch')
    elif start is not None or end is not None:
        raise CDPError('schema_mismatch')
    from google.cloud import bigquery
    metadata(client, table)
    columns = ', '.join(f'`{c}`' for c in SPECS[table])
    site_column = 'website' if table in TABLES[:2] else 'site'
    # All identifiers originate in reviewed constants, never request parameters.
    sql = (f'SELECT {columns} FROM `{PROJECT}.{DATASET}.{table}` '
           f'WHERE {site_column} IN UNNEST(@sites) ')
    parameters = [bigquery.ArrayQueryParameter('sites', 'STRING', list(sites))]
    if dated:
        sql += 'AND tuan BETWEEN @start AND @end '
        parameters += [bigquery.ScalarQueryParameter('start', 'DATE', start),
                       bigquery.ScalarQueryParameter('end', 'DATE', end)]
    sql += 'ORDER BY ' + ('tuan DESC, ' if dated else '') + columns + ' LIMIT 100'
    def config(dry):
        return bigquery.QueryJobConfig(dry_run=dry, use_query_cache=False,
                                      maximum_bytes_billed=MAX_BYTES, query_parameters=parameters)
    estimate = client.query(sql, job_config=config(True), location=LOCATION, timeout=TIMEOUT, retry=None, job_retry=None)
    if type(estimate.total_bytes_processed) is not int or estimate.total_bytes_processed < 0:
        raise CDPError('failed', 'estimate_unavailable')
    if estimate.total_bytes_processed > MAX_BYTES:
        raise CDPError('failed', 'budget_exceeded')
    job = client.query(sql, job_config=config(False), location=LOCATION, timeout=TIMEOUT, retry=None, job_retry=None)
    try:
        rows = job.result(timeout=TIMEOUT, max_results=ROW_CAP, page_size=ROW_CAP, retry=None, job_retry=None)
        output = []
        for row in rows:
            if len(output) >= ROW_CAP:
                break
            if row[site_column] not in sites:
                raise CDPError('failed', 'row_site_mismatch')
            cleaned = {}
            for key, types in SPECS[table].items():
                value = row[key]
                if key in ('trang', 'url'):
                    cleaned[key] = None if value is None else safe_page_url(value, workspace_id)
                elif types == STRING:
                    cleaned[key] = None if value is None else safe_text(value)
                elif types == {'DATE'}:
                    if value is not None and type(value) is not date:
                        raise CDPError('failed', 'row_date_invalid')
                    cleaned[key] = value
                else:
                    cleaned[key] = metric(value, 'INTEGER' in types)
            output.append(cleaned)
    except Exception:
        try:
            job.cancel(timeout=TIMEOUT, retry=None)
        except Exception:
            pass
        raise
    capped = len(output) == ROW_CAP
    result = {'status': 'partial' if capped else ('ready' if output else 'empty'),
              'internal_only': True, 'rows': output, 'row_cap': ROW_CAP,
              'possibly_truncated': capped,
              'freshness': {'period_start': None, 'period_end': None,
                            'data_watermark': None, 'scope': 'unknown'}}
    if table == TABLES[4]:
        dates = [r['du_lieu_den'] for r in output if r['du_lieu_den'] is not None]
        result['freshness'] = {'period_start': None, 'period_end': None,
            'data_watermark': max(dates).isoformat() if dates else None,
            'scope': 'returned_rows_only', 'partial': capped or len(dates) != len(output)}
    return result


def issues(client, workspace_id=1):
    return read_rows(client, TABLES[1], workspace_id)


def search_queries(client, workspace_id=1):
    return read_rows(client, TABLES[2], workspace_id)


def search_pages(client, workspace_id=1):
    return read_rows(client, TABLES[3], workspace_id)


def content_performance(client, workspace_id=1):
    return read_rows(client, TABLES[4], workspace_id)


def needs_map(client, start, end, workspace_id=1):
    result = needs(client, start, end, workspace_id)
    groups = {}
    seen = set()
    duplicate = False
    redacted_labels = False
    for row in result['rows']:
        key = (row['san_pham'], row['nhu_cau'])
        redacted_labels |= '[redacted]' in key
        weekly = (row['tuan'], *key)
        if weekly in seen:
            duplicate = True
            continue
        seen.add(weekly)
        group = groups.setdefault(key, {'san_pham': key[0], 'nhu_cau': key[1],
            'weekly_rows': 0, 'totals': {k: 0 for k in ('so_cuoc_chat', 'so_nong', 'so_am')}})
        group['weekly_rows'] += 1
        for k in group['totals']:
            v = row[k]
            group['totals'][k] = None if v is None or group['totals'][k] is None else group['totals'][k] + v
    complete = not result['possibly_truncated'] and not duplicate and not redacted_labels
    for group in groups.values():
        group['totals_complete'] = complete and all(v is not None for v in group['totals'].values())
        if not complete:
            group['totals'] = dict.fromkeys(group['totals'])
    result.pop('rows')
    if duplicate or redacted_labels:
        result['status'] = 'partial'
    result.update(groups=list(groups.values()), duplicate_weekly_keys=duplicate,
                  redacted_labels=redacted_labels, taxonomy='source_labels_only', count_unit='source_events_not_unique_users',
                  labels_interpretation='so_nong/so_am meaning unconfirmed',
                  priorities_inferred=False)
    return result
