"""Fixed-source BigQuery reader. SDK imports are lazy; never use ambient ADC."""
import json
import os
import re
from datetime import date
from pathlib import Path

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
NUMBER = {'INTEGER', 'INT64', 'FLOAT', 'FLOAT64', 'NUMERIC', 'BIGNUMERIC'}
SPECS = {
    TABLES[0]: {'tuan': {'DATE'}, 'website': STRING, 'nhu_cau': STRING,
                'san_pham': STRING, 'so_cuoc_chat': NUMBER, 'so_nong': NUMBER, 'so_am': NUMBER},
    TABLES[1]: {'website': STRING, 'san_pham': STRING, 'nhu_cau': STRING,
                'van_de': STRING, 'so_lan': NUMBER},
    TABLES[2]: {'site': STRING, 'tu_khoa': STRING, 'trang': STRING,
                'click': NUMBER, 'hien_thi': NUMBER, 'ctr': NUMBER, 'vi_tri_tb': NUMBER},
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
    def __init__(self, status):
        self.status = status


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
            result[table] = {'status': error_status(exc)}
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
    from google.cloud import bigquery
    table = TABLES[0]
    metadata(client, table)  # Never SELECT before actual schema validation.
    columns = ', '.join(f'`{c}`' for c in SPECS[table])
    sql = (f'SELECT {columns} FROM `{PROJECT}.{DATASET}.{table}` '
           'WHERE website IN UNNEST(@sites) AND tuan BETWEEN @start AND @end '
           'ORDER BY tuan DESC LIMIT 100')
    parameters = [bigquery.ArrayQueryParameter('sites', 'STRING', list(sites)),
                  bigquery.ScalarQueryParameter('start', 'DATE', start),
                  bigquery.ScalarQueryParameter('end', 'DATE', end)]
    def config(dry):
        return bigquery.QueryJobConfig(dry_run=dry, use_query_cache=False,
                                      maximum_bytes_billed=MAX_BYTES, query_parameters=parameters)
    estimate = client.query(sql, job_config=config(True), location=LOCATION, timeout=TIMEOUT, retry=None, job_retry=None)
    if estimate.total_bytes_processed is None or estimate.total_bytes_processed > MAX_BYTES:
        raise CDPError('failed')
    job = client.query(sql, job_config=config(False), location=LOCATION, timeout=TIMEOUT, retry=None, job_retry=None)
    try:
        rows = job.result(timeout=TIMEOUT, max_results=ROW_CAP, page_size=ROW_CAP, retry=None, job_retry=None)
        output = []
        for row in rows:
            if len(output) >= ROW_CAP:
                break
            output.append({k: safe_text(row[k]) if k in ('website', 'nhu_cau', 'san_pham')
                           else row[k] for k in SPECS[table]})
    except Exception:
        try:
            job.cancel(timeout=TIMEOUT, retry=None)
        except Exception:
            pass
        raise
    return {'status': 'ready' if output else 'empty', 'internal_only': True,
            'period': {'start': start.isoformat(), 'end': end.isoformat()},
            'rows': output, 'row_cap': ROW_CAP, 'possibly_truncated': len(output) == ROW_CAP}
