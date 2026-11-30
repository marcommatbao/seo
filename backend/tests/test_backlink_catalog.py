"""TEST ONLY synthetic fixtures. No seed/live inventory, DB, provider or HTTP."""
import builtins
import copy
import importlib.util
import json
import socket
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas.backlink_catalog import CatalogEntry, ImportReport, MAX_BATCH, normalize_url

# Avoid the preexisting app.services initializer (imports AI engine/config).
SERVICE_PATH = Path(__file__).parents[1] / 'app/services/backlink_catalog.py'
spec = importlib.util.spec_from_file_location('_offline_backlink_catalog', SERVICE_PATH)
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)
preview_import = service.preview_import


@pytest.fixture(autouse=True)
def deny_network(monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError('network forbidden')
    monkeypatch.setattr(socket.socket, 'connect', deny)
    monkeypatch.setattr(socket, 'create_connection', deny)
    monkeypatch.setattr(socket, 'getaddrinfo', deny)


def review(status='approved'):
    return dict(status=status, evidence_url='https://test-only.example.test/Terms',
        reviewed_on='2026-11-29' if status != 'unknown' else None,
        reviewer='TEST ONLY reviewer' if status != 'unknown' else None,
        basis='TEST ONLY synthetic evidence' if status != 'unknown' else None)


def entry(platform_id='test-only-a', submit_url='https://test-only.example.test/Submit?Type=A'):
    return dict(schema_version='backlink-catalog/v1', platform_id=platform_id,
        name='TEST ONLY synthetic platform', submit_url=submit_url,
        provenance=dict(source_url='https://test-only.example.test/Source',
            source_name='TEST ONLY synthetic source', method='manual_review',
            sourced_on='2026-11-28', evidence='TEST ONLY invented fixture; never seed/live',
            software_license='MIT', dataset_rights=review()),
        imported_at='2026-11-30T00:00:00Z', last_reviewed_at='2026-11-29',
        category='TEST ONLY directory', platform='TEST ONLY website', niches=None,
        languages=['TEST ONLY vi'], regions=['TEST ONLY VN'],
        eligibility=dict(status='eligible', criteria='TEST ONLY synthetic criteria',
            source_url='https://test-only.example.test/Criteria', checked_on='2026-11-29'),
        requires_account=False,
        cost=dict(status='verified', amount_minor=0, currency='USD',
            source_url='https://test-only.example.test/Cost', checked_on='2026-11-29'),
        terms_review=review(),
        claimed_link_policy=dict(policy='nofollow', source_url='https://test-only.example.test/Policy',
            checked_on='2026-11-29', evidence='TEST ONLY claim'),
        observed_link_policy=dict(policy='unknown', source_url=None, checked_on=None, evidence=None),
        status='active', deprecation_reason=None)


def test_reviewed_contract_report_serialization_and_provenance():
    raw = entry()
    model = CatalogEntry.model_validate(raw)
    assert model.provenance.software_license == 'MIT'
    assert model.submit_url == raw['submit_url']
    report = preview_import([raw])
    assert (report.input_count, report.valid_count, report.ready_count) == (1, 1, 1)
    assert report.invalid_count == report.duplicate_count == report.unreviewed_count == 0
    assert not report.network_performed and not report.persistence_applied
    assert report.rows[0].warnings[0].code == 'observed_policy_unknown'
    assert ImportReport.model_validate_json(report.model_dump_json()) == report
    assert model.model_dump(mode='json')['normalized_source_url'].endswith('/Source')


@pytest.mark.parametrize('field', ['schema_version', 'platform_id', 'provenance', 'terms_review',
    'cost', 'eligibility', 'requires_account', 'category', 'languages', 'regions', 'last_reviewed_at'])
def test_required_contract_fields(field):
    raw = entry(); del raw[field]
    result = preview_import([raw])
    assert result.invalid_count == 1
    assert result.rows[0].errors


@pytest.mark.parametrize('path,value', [
    (('unexpected',), 'secret'), (('schema_version',), 'v2'),
    (('platform_id',), 'Upper'), (('platform_id',), 'a--b'),
    (('platform_id',), '../x'), (('platform_id',), 'a_1'),
    (('requires_account',), 1), (('cost', 'amount_minor'), True),
    (('cost', 'amount_minor'), 1.0), (('cost', 'amount_minor'), '0'),
    (('cost', 'amount_minor'), -1), (('cost', 'currency'), 'usd'),
    (('cost', 'status'), 'unknown'), (('terms_review', 'evidence_url'), None),
    (('terms_review', 'basis'), ''), (('provenance', 'dataset_rights'), None),
    (('provenance', 'dataset_rights', 'reviewed_on'), 'not-a-date'),
    (('imported_at',), '2026-11-30'), (('imported_at',), 1796000000),
    (('imported_at',), True), (('last_reviewed_at',), '2026-02-30'),
    (('last_reviewed_at',), '2026-11-29T00:00:00Z'),
    (('provenance', 'sourced_on'), '2026-12-01'),
    (('last_reviewed_at',), '2026-11-27'),
    (('status',), 'deprecated'), (('deprecation_reason',), 'TEST ONLY reason'),
    (('eligibility', 'criteria'), None), (('observed_link_policy', 'policy'), 'follow'),
])
def test_strict_rejection(path, value):
    raw = entry(); node = raw
    for key in path[:-1]: node = node[key]
    node[path[-1]] = value
    assert preview_import([raw]).invalid_count == 1
    with pytest.raises(ValidationError):
        CatalogEntry.model_validate(raw)


def test_unknown_not_free_and_mit_does_not_grant_dataset_rights():
    raw = entry()
    raw['cost'] = dict(status='unknown', amount_minor=None, currency=None, source_url=None, checked_on=None)
    raw['provenance']['dataset_rights'] = review('unknown')
    raw['terms_review'] = review('unknown')
    raw['eligibility'] = dict(status='unknown', criteria=None, source_url=None, checked_on=None)
    raw['requires_account'] = None
    report = preview_import([raw])
    assert report.valid_count == report.unreviewed_count == 1
    assert report.ready_count == 0
    assert {'dataset_rights_not_approved', 'terms_not_approved', 'cost_unknown',
        'eligibility_unknown', 'account_unknown'} <= {w.code for w in report.rows[0].warnings}
    assert CatalogEntry.model_validate(raw).cost.amount_minor is None
    assert preview_import([entry()]).ready_count == 1  # evidence-backed zero


@pytest.mark.parametrize('field', ['terms_review', 'dataset_rights', 'eligibility', 'status'])
def test_explicitly_excluded_is_valid_but_never_ready(field):
    raw = entry()
    if field == 'dataset_rights': raw['provenance'][field] = review('rejected')
    elif field == 'terms_review': raw[field] = review('rejected')
    elif field == 'eligibility': raw[field]['status'] = 'ineligible'
    else: raw.update(status='deprecated', deprecation_reason='TEST ONLY retired')
    report = preview_import([raw])
    assert report.valid_count == report.excluded_count == 1
    assert report.ready_count == 0


@pytest.mark.parametrize('url', [
    'ftp://example.test/a', 'javascript:alert(1)', '/relative', '//example.test/a',
    'https://user:secret@example.test/a', 'https://@example.test/a',
    'https://example.test:8443/a', 'https://example.test:80/a',
    'http://example.test:443/a', 'https://example.test:/a',
    'https://example.test\\evil/a', 'https://example.test/a\n',
    'https://example.test/a\x00', 'https://example.test/a b',
    'https://-bad.test/a', 'https://example..test/a', 'https://%65xample.test/a',
    'https://[::1]/a', 'https://example.test:bad/a',
])
def test_unsafe_urls_rejected_in_both_source_and_submit(url):
    with pytest.raises(ValueError): normalize_url(url)
    for source in (False, True):
        raw = entry()
        if source: raw['provenance']['source_url'] = url
        else: raw['submit_url'] = url
        assert preview_import([raw]).invalid_count == 1


@pytest.mark.parametrize('url,expected', [
    ('HTTPS://EXAMPLE.test:443/Path/?A=B#C', 'https://example.test/Path/?A=B#C'),
    ('http://EXAMPLE.test:80', 'http://example.test'),
    ('https://bücher.test/Ab?X=Y', 'https://xn--bcher-kva.test/Ab?X=Y'),
    ('https://example.test/a?', 'https://example.test/a?'),
    ('https://example.test/a?#', 'https://example.test/a?#'),
    ('https://example.test/a#', 'https://example.test/a#'),
])
def test_url_canonical_host_only_and_raw_evidence(url, expected):
    assert normalize_url(url) == expected
    model = CatalogEntry.model_validate(entry(submit_url=url))
    assert model.normalized_submit_url == expected
    assert model.submit_url == url


def test_duplicate_id_and_url_are_independent_and_snapshot_is_supported():
    base = entry()
    same_id = entry(submit_url='https://other.test/')
    same_url = entry('test-only-b', 'HTTPS://TEST-ONLY.EXAMPLE.TEST:443/Submit?Type=A')
    report = preview_import([base, same_id, same_url])
    assert report.valid_count == 3 and report.duplicate_count == 2 and report.ready_count == 1
    assert report.rows[1].errors[0].code == 'duplicate_id'
    assert report.rows[2].errors[0].code == 'duplicate_submit_url'
    snap = preview_import([base], existing=[base])
    assert snap.duplicate_count == 1 and len(snap.rows[0].errors) == 2
    assert preview_import([same_url], existing=[base]).duplicate_count == 1


@pytest.mark.parametrize('suffix', ['/submit?Type=A', '/Submit/?Type=A', '/Submit?type=A',
    '/Submit?Type=a', '/Submit?Type=A&x=1', '/Submit?x=1&Type=A'])
def test_meaningful_path_query_differences_not_merged(suffix):
    report = preview_import([entry(), entry('test-only-b', 'https://test-only.example.test' + suffix)])
    assert report.ready_count == 2 and report.duplicate_count == 0


def test_hash_determinism_order_policy_and_input_immutability():
    rows = [entry(), entry('test-only-b', 'https://other.test/Submit')]
    snapshot = [entry('test-only-c', 'https://third.test/'), entry('test-only-d', 'https://fourth.test/')]
    before = copy.deepcopy((rows, snapshot))
    result = preview_import(rows, existing=snapshot)
    assert (rows, snapshot) == before
    assert preview_import(rows, existing=snapshot) == result
    assert preview_import(rows, existing=list(reversed(snapshot))).content_hash == result.content_hash
    assert preview_import(list(reversed(rows)), existing=snapshot).content_hash != result.content_hash
    rows[0]['provenance']['evidence'] = 'TEST ONLY changed evidence'
    assert preview_import(rows, existing=snapshot).content_hash != result.content_hash
    rows[0] = dict(reversed(list(rows[0].items())))
    assert preview_import(rows).content_hash == preview_import(copy.deepcopy(rows)).content_hash


@pytest.mark.parametrize('raw', [None, True, 'secret', [], 42, {'x': {'y': {'z': {'a': {'b': {'c': {'d': 1}}}}}}}])
def test_malformed_rows_are_invalid_without_exceptions(raw):
    result = preview_import([raw])
    assert result.input_count == result.invalid_count == 1 and result.unvalidated_count == 0


@pytest.mark.parametrize('field,value', [('name', 'x' * 101), ('category', 'x' * 101),
    ('submit_url', 'https://example.test/' + 'x' * 2048), ('niches', ['TEST ONLY'] * 21),
    ('languages', ['TEST ONLY'] * 21), ('regions', ['TEST ONLY'] * 21),
    ('platform_id', 'a' * 65), ('name', ' '), ('name', '\x00')])
def test_field_and_collection_caps(field, value):
    raw = entry(); raw[field] = value
    assert preview_import([raw]).invalid_count == 1


def test_batch_boundary_counts_and_invalid_snapshot_fail_closed():
    oversized = preview_import([None] * (MAX_BATCH + 1))
    assert oversized.input_count == oversized.unvalidated_count == MAX_BATCH + 1
    assert oversized.invalid_count == oversized.valid_count == 0 and oversized.rows == []
    for shape in ({'rows': []}, '[]', None, (entry(),)):
        report = preview_import(shape)
        assert report.input_count is None and report.unvalidated_count is None
        assert report.errors[0].code == 'expected_list'
    for snapshot in ([{}], [entry(), entry()], {}, [None] * (MAX_BATCH + 1)):
        report = preview_import([entry()], existing=snapshot)
        assert report.unvalidated_count == 1 and report.valid_count == 0 and report.errors
    assert preview_import([None] * MAX_BATCH).invalid_count == MAX_BATCH


def test_no_raw_secret_exception_or_unknown_key_echo_in_report():
    secret = 'TEST_ONLY_SECRET_TOKEN_12345'
    raw = entry(); raw['submit_url'] = 'https://user:' + secret + '@example.test'
    raw[secret] = secret
    result = preview_import([raw])
    encoded = result.model_dump_json()
    assert secret not in encoded and 'https://' not in encoded
    assert 'input' not in json.dumps([e.model_dump() for e in result.rows[0].errors])
    assert preview_import([{'other': 'invalid'}]).rows[0].content_hash is None


def test_no_io_or_forbidden_imports_during_direct_load_and_execution(monkeypatch):
    # Guards dependencies/operations, never the subject implementation.
    original_import = builtins.__import__
    def guarded_import(name, *args, **kwargs):
        assert not name.startswith(('app.main', 'app.config', 'app.models', 'sqlalchemy',
            'httpx', 'requests', 'google', 'psycopg', 'sqlite3'))
        return original_import(name, *args, **kwargs)
    module_spec = importlib.util.spec_from_file_location('_offline_catalog_guarded', SERVICE_PATH)
    code = module_spec.loader.get_code(module_spec.name)  # Load code before file-access guard.
    module = importlib.util.module_from_spec(module_spec)
    def deny(*args, **kwargs): raise AssertionError('file access forbidden')
    monkeypatch.setattr(builtins, '__import__', guarded_import)
    monkeypatch.setattr(builtins, 'open', deny)
    exec(code, module.__dict__)
    assert module.preview_import([entry()]).ready_count == 1
    assert 'app.services.ai_engine' not in sys.modules


@pytest.mark.parametrize('value', ['20261130T000000Z', '2026-11-30 00:00:00+00:00',
    '2026-11-30T25:00:00Z', '2026-11-30T00:00:00', '2026-11-30T00:00:00+99:00'])
def test_timestamp_is_explicit_aware_iso_instant(value):
    raw = entry(); raw['imported_at'] = value
    assert preview_import([raw]).invalid_count == 1


@pytest.mark.parametrize('tail', ['%0a', '%00', '%5C', '%7f', '%xx', '%'])
def test_encoded_control_backslash_and_malformed_escapes(tail):
    assert preview_import([entry(submit_url='https://example.test/' + tail)]).invalid_count == 1


def test_report_provenance_summary_binds_source_without_raw_source_body():
    report = preview_import([entry()])
    summary = report.rows[0].provenance
    assert summary.dataset_rights == summary.terms_review == 'approved'
    assert summary.method == 'manual_review' and len(summary.source_url_hash) == 64
    assert 'invented fixture' not in report.model_dump_json()
    altered = report.model_dump(mode='python')
    altered['valid_count'] = 100
    with pytest.raises(ValidationError): ImportReport.model_validate(altered)


def test_invalid_rows_do_not_reserve_keys_and_snapshot_changes_bind_hash():
    bad = entry(); bad['cost']['amount_minor'] = True
    report = preview_import([bad, entry()])
    assert report.invalid_count == report.ready_count == 1 and report.duplicate_count == 0
    snapshot = entry('test-only-b', 'https://other.test/')
    first = preview_import([], existing=[snapshot])
    snapshot['provenance']['evidence'] = 'TEST ONLY changed evidence'
    assert preview_import([], existing=[snapshot]).content_hash != first.content_hash


def test_empty_batch_and_nested_caps():
    report = preview_import([])
    assert report.input_count == report.unvalidated_count == report.valid_count == 0
    raw = entry(); raw['provenance']['evidence'] = 'x' * 501
    assert preview_import([raw]).invalid_count == 1
    raw = entry(); raw['terms_review']['reviewer'] = 'x' * 101
    assert preview_import([raw]).invalid_count == 1
    raw = entry(); raw['provenance']['dataset_rights']['unknown_field'] = 'TEST ONLY'
    assert preview_import([raw]).invalid_count == 1
