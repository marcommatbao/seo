"""Bounded offline DFS parsing and provider provenance regressions."""
import asyncio

import pytest

from app.services.dataforseo_service import DataForSEOService
from app.services.ai_visibility_service import AIVisibilityService
from app.services.aio_integrity import observe


def dfs_cache(item, **options):
    class FixtureProvider(DataForSEOService):
        @property
        def _configured(self):
            return True
    provider = object.__new__(FixtureProvider)

    async def post(*args):
        return {'tasks': [{'data': {'keyword': 'query'}, 'status_code': 20000,
                           'result': [{'items': [item]}]}]}
    provider._post = post
    return asyncio.run(provider.check_serp_ai_overview(['query'], **options))


@pytest.mark.parametrize('nested', [False, True])
def test_missing_domain_distinct_pages_and_duplicate_url(nested):
    refs = [{'url': 'https://brand.test/one'},
            {'domain': 'brand.test', 'url': 'https://brand.test/two'},
            {'domain': 'wrong.test', 'url': 'https://brand.test/one'}]
    item = {'type': 'ai_overview'}
    item.update({'items': [{'references': refs}]} if nested else {'references': refs})
    cache = dfs_cache(item)
    assert cache['query']['references'] == [
        {'domain': 'brand.test', 'url': 'https://brand.test/one', '_source_ordinal': 1},
        {'domain': 'brand.test', 'url': 'https://brand.test/two', '_source_ordinal': 2}]
    row = observe('query', 'Brand', 'brand.test', [], cache)
    assert row['is_cited'] is True
    assert row['references_complete'] is None
    assert row['model'] == 'google_aio_dataforseo'


@pytest.mark.parametrize('url', [None, '', 'javascript:alert(1)', 'file:///tmp/a',
    'https://user:password@brand.test/a', 'https://brand.test:99999/a',
    'https://[broken', 'https://brand.test/\nunsafe', 'https://brand.test\\evil/a'])
def test_unsafe_reference_does_not_become_negative(url):
    cache = dfs_cache({'type': 'ai_overview', 'references': [{'domain': 'brand.test', 'url': url}]})
    assert cache['query']['references'] == []
    row = observe('query', 'Brand', 'brand.test', [], cache)
    assert row['is_cited'] is None and row['references_complete'] is None


@pytest.mark.parametrize('fields', [{}, {'references': []}, {'references': None}])
def test_missing_or_empty_references_unknown(fields):
    cache = dfs_cache({'type': 'ai_overview', **fields})
    row = observe('query', 'Brand', 'brand.test', [], cache)
    assert row['is_cited'] is None and row['references_complete'] is None


def test_top_and_nested_combined_without_inventing_deeper_shapes():
    cache = dfs_cache({'type': 'ai_overview', 'references': [{'url': 'https://brand.test/top'}],
        'items': [{'references': [{'url': 'https://brand.test/nested'}]},
                  {'items': [{'references': [{'url': 'https://brand.test/unsupported'}]}]}]})
    assert {r['url'] for r in cache['query']['references']} == {
        'https://brand.test/top', 'https://brand.test/nested'}


@pytest.mark.parametrize('provider', ['serpapi', 'dataforseo', None, 'untrusted'])
def test_provider_identity_not_guessed(provider):
    row = asyncio.run(AIVisibilityService()._check_google_aio('query', 'Brand', 'brand.test', [],
        {'query': {'has_ai_overview': True, 'references': [], 'provider': provider}}))
    known = provider in ('serpapi', 'dataforseo')
    assert row['model'] == (f'google_aio_{provider}' if known else None)
    assert row['observation_provenance'] == (f'{provider}_serp_cache/v1' if known else None)


def test_serpapi_adapter_marks_provider_without_network(monkeypatch):
    from app.services import web_scraper

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {'ai_overview': {'references': [{'link': 'https://brand.test/page'}]}}

    class Client:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(web_scraper.httpx, 'AsyncClient', Client)
    payload = asyncio.run(web_scraper.serp_via_serpapi('query', api_key='fixture-only'))
    assert payload['provider'] == 'serpapi'
    row = observe('query', 'Brand', 'brand.test', [], {'query': payload})
    assert row['model'] == 'google_aio_serpapi'
    assert row['is_cited'] is True and row['references_complete'] is None


def test_failed_provider_identity_is_preserved_without_verified_observation():
    row = observe('query', 'Brand', 'brand.test', [], {'query': {
        'provider': 'dataforseo', 'check_failed': True, 'error_reason': 'provider_task_failed'}})
    assert row['observation_provenance'] == 'dataforseo_serp_cache/v1'
    assert row['model'] == 'google_aio_dataforseo'
    assert not row['real_call_verified'] and row['is_cited'] is None


@pytest.mark.parametrize('nested', [False, True])
@pytest.mark.parametrize('prefix,expected', [
    ([{'url': 'javascript:bad'}], 2),
    ([{'url': 'https://other.test/a'}, {'url': 'https://other.test/a'}], 3),
])
def test_original_reference_ordinal_survives_filtering_and_dedup(nested, prefix, expected):
    refs = prefix + [{'url': 'https://brand.test/page', 'position': 999,
                      'rank_group': -1, '_source_ordinal': 99}]
    item = {'type': 'ai_overview'}
    item.update({'items': [{'references': refs}]} if nested else {'references': refs})
    cache = dfs_cache(item)
    assert cache['query']['references'][-1]['_source_ordinal'] == expected
    row = observe('query', 'Brand', 'brand.test', [], cache)
    assert row['citation_position'] == expected
    assert row['references_complete'] is None
    assert row['observation_provenance'] == 'dataforseo_serp_cache/v1'


@pytest.mark.parametrize('ordinal', [True, False, 0, -1, 101, 10**20, '2', 2.0, None, [], {}])
def test_internal_ordinal_is_bounded_integer(ordinal):
    row = observe('query', 'Brand', 'brand.test', [], {'query': {
        'has_ai_overview': True,
        'references': [{'url': 'https://brand.test/page', '_source_ordinal': ordinal}]}})
    assert row['is_cited'] is True
    assert row['citation_position'] is None


def test_legacy_cache_enumerates_without_trusting_external_numeric_fields():
    row = observe('query', 'Brand', 'brand.test', [], {'query': {
        'has_ai_overview': True, 'references': [{'url': 'javascript:bad'},
            {'url': 'https://brand.test/page', 'position': 999, 'rank_group': -1}]}})
    assert row['citation_position'] == 2


def test_adapter_ordinal_beyond_observation_bound_has_no_position():
    cache = dfs_cache({'type': 'ai_overview', 'references':
        [{'url': 'javascript:bad'}] * 100 + [{'url': 'https://brand.test/page'}]})
    row = observe('query', 'Brand', 'brand.test', [], cache)
    assert row['is_cited'] is True
    assert row['citation_position'] is None


def test_raw_structure_diagnostics_are_opt_in_bounded_and_before_dedup():
    import json
    item = {'type': 'ai_overview', 'references': [
        {'url': 'https://google.com/url?q=SECRET_ONE#SECRET_FRAGMENT'},
        {'url': 'https://google.com/url?url=SECRET_TWO'},
        {'url': 'https://google.com/url?q=%53ECRET_THREE'},
    ] + [{'url': 'https://example.test/page?q=SECRET_FOUR'}] * 102}
    ordinary = dfs_cache(item)['query']
    assert 'reference_diagnostics' not in ordinary
    diagnostic = dfs_cache(item, reference_diagnostics=True)['query']
    structures = diagnostic.pop('reference_diagnostics')
    assert diagnostic == ordinary
    assert len(structures) == 100
    assert [d['source_ordinal'] for d in structures] == list(range(1, 101))
    assert structures[0]['classification'] == structures[1]['classification'] == 'google_intermediary'
    assert structures[2]['classification'] == 'invalid'
    assert len(ordinary['references']) == 2
    assert 'SECRET' not in json.dumps(structures)
