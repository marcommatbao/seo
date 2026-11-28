"""Offline landing fixtures; no database, browser or live provider."""
import json
import httpx
import pytest
from bs4 import BeautifulSoup
from app.schemas.geo import AuditReadinessResponse
from app.services.landing_readiness import landing_checks
from test_geo_audit_evidence import run

URL = 'https://example.com/page?token=private#private'


def check(html, complete=True):
    return {f.rule: f.model_dump() for f in landing_checks(
        BeautifulSoup(html, 'html.parser'), URL, complete=complete)}


def test_seven_static_observations_with_relative_links():
    checks = check('<title>Landing</title><h1>One</h1><h1>Two</h1>'
        '<meta name="description" content="Summary"><link rel="canonical" href="/canonical?token=private">'
        '<a href="/docs?token=private">Docs</a><a role="button" href="/buy">Buy</a>'
        '<script type="application/ld+json">{"offers":{"price":"unverified"}}</script>')
    assert len(checks) == 7
    assert checks['h1']['evidence'].startswith('Fetched HTML matches: 2;')
    assert checks['canonical']['observed_status'] == 'present'
    assert checks['internal_links']['evidence'].startswith('Fetched HTML matches: 2;')
    assert checks['cta_candidate']['observed_status'] == 'candidate'
    assert all(c['rule_version'] == '1' and c['location'] for c in checks.values())
    encoded = json.dumps(checks)
    assert 'private' not in encoded and 'unverified' not in encoded
    assert all(len(c['evidence']) <= 160 for c in checks.values())


@pytest.mark.parametrize('html', ['', '<div id="app"></div><script>render("<h1>secret</h1>")</script>'])
def test_empty_js_rendered_missing_title(html):
    checks = check(html)
    assert checks['title']['observed_status'] == 'absent'
    assert checks['cta_candidate']['observed_status'] == 'unknown'
    assert 'rendered DOM' in checks['h1']['evidence']
    assert 'secret' not in json.dumps(checks)


def test_partial_html():
    checks = check('<h1>Partial', complete=False)
    assert checks['h1']['observed_status'] == 'present'
    assert checks['title']['observed_status'] == 'unknown'
    assert checks['description']['observed_status'] == 'unknown'


@pytest.mark.parametrize('schema', ['oops', '{"@type":', '{"@type":"Product"}'])
def test_schema_presence_independent_of_validity(schema):
    checks = check('<script type="application/ld+json">' + schema + '</script>')
    assert checks['structured_data_presence']['observed_status'] == 'present'
    assert 'validity and eligibility untested' in checks['structured_data_presence']['evidence']


@pytest.mark.parametrize('uri', ['javascript:alert(1)', 'data:text/html,secret',
    'https://user:secret@example.com/', 'http://[malformed', 'https://example.com:bad/'])
def test_unsafe_uri(uri):
    checks = check(f'<a role="button" href="{uri}">Buy</a><link rel="canonical" href="{uri}">')
    assert checks['canonical']['observed_status'] == 'unknown'
    assert checks['internal_links']['observed_status'] == 'absent'
    assert checks['cta_candidate']['observed_status'] == 'unknown'
    assert 'secret' not in json.dumps(checks)


def test_inert_markup_and_plain_links_not_cta():
    checks = check('<template><h1>Ignore</h1><button>Buy</button></template>'
        '<noscript><h1>Fallback</h1></noscript><a href="/docs">Docs</a>'
        '<button disabled>Buy</button><script>"<button>Buy</button>"</script>')
    assert checks['h1']['observed_status'] == 'absent'
    assert checks['cta_candidate']['observed_status'] == 'unknown'
    assert checks['internal_links']['observed_status'] == 'present'


def test_microdata_and_rdfa():
    checks = check('<div itemscope></div><div typeof="Service"></div>')
    assert checks['structured_data_presence']['evidence'].startswith('Static declarations: 2;')


@pytest.mark.parametrize('html', ['<i></i>' * 10001, '<div>' * 66 + '</div>' * 66])
def test_parser_budgets(html):
    checks = check(html)
    assert all(c['observed_status'] == 'unknown' for c in checks.values())
    assert len(json.dumps(checks)) < 4000


@pytest.mark.parametrize('provider', ['not JSON', httpx.ReadTimeout('private')])
def test_response_preserves_landing_when_advice_fails(monkeypatch, provider):
    result, fetch, generate = run(monkeypatch,
        '<html><head><link rel="canonical" href="/home"></head><body><h1>Page</h1>'
        '<button>Contact</button></body></html>', provider=provider)
    response = AuditReadinessResponse.model_validate(result)
    assert response.status == 'partial' and response.error == 'advice_unavailable'
    checks = {c.rule: c for c in response.landing_checks}
    assert checks['title'].observed_status == 'absent'
    assert checks['cta_candidate'].observed_status == 'candidate'
    assert checks['canonical'].observed_status == 'present'
    assert 'headers/selection untested' in checks['canonical'].evidence
    fetch.assert_awaited_once()
    generate.assert_awaited_once()


def test_audit_partial_and_failed_source(monkeypatch):
    result, _, _ = run(monkeypatch, '<h1>Partial')
    assert result['landing_checks'][0]['observed_status'] == 'unknown'
    result, fetch, generate = run(monkeypatch, fetch_error=httpx.ReadTimeout('private'))
    assert result['landing_checks'] == [] and result['source_status'] == 'unavailable'
    fetch.assert_awaited_once()
    generate.assert_not_awaited()


def test_base_url_is_used_without_fetching():
    checks = check('<base href="https://elsewhere.example/"><a href="/docs">Docs</a>'
        '<link rel="canonical" href="/landing">')
    assert checks['internal_links']['observed_status'] == 'absent'
    assert checks['canonical']['observed_status'] == 'present'
    checks = check('<base href="javascript:bad"><a href="/docs">Docs</a>')
    assert checks['internal_links']['observed_status'] == 'unknown'


def test_json_ld_recursion_failure_retains_landing(monkeypatch):
    from app.services import geo_audit
    def exhausted_parser(_):
        raise RecursionError('fixture parser limit')
    monkeypatch.setattr(geo_audit.json, 'loads', exhausted_parser)
    result, fetch, generate = run(monkeypatch, '<html><body><h1>Page</h1>'
        '<script type="application/ld+json">[]</script></body></html>', provider='not JSON')
    assert result['source_status'] == 'observed'
    assert result['findings'][2]['observed_status'] == 'unknown'
    assert result['landing_checks'][6]['observed_status'] == 'present'
    fetch.assert_awaited_once()
    generate.assert_awaited_once()
