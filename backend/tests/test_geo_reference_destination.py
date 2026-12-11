"""Synthetic-only destination candidates; no network or provider query fixtures."""
import json
from urllib.parse import quote
import pytest
from app.services.aio_integrity import safe_reference_url, safe_url, observe
from test_geo_aio_parser_patch import dfs_cache

@pytest.mark.parametrize('destination', [
    'https://publisher.com/article?token=SECRET#SECRET',
    quote('https://publisher.com/article?token=SECRET#SECRET', safe=''),
])
def test_one_decode_candidate(destination):
    raw = 'https://google.com/goto?url=' + destination
    assert safe_reference_url(raw) == ('https://publisher.com/article', 'google_goto_url_candidate')
    assert safe_url(raw) == 'https://google.com/goto'
    assert safe_url(safe_reference_url(raw)[0]) == 'https://publisher.com/article'

@pytest.mark.parametrize('destination', [
    'https://127.0.0.1/a', 'http://[::1]/a', 'https://10.0.0.1/a',
    'https://localhost/a', 'https://service.internal/a', 'https://singlelabel/a',
    'https://user:SECRET@publisher.com/a', 'https://publisher.com:444/a',
    'https://publisher.com:99999/a', 'https://publisher.com/a\\b',
    'https://publisher.com/%ZZ', 'https://router.home.arpa/a',
    'https://publisher.com/a\x7f', 'https://publisher.com/a\n',
    'https://google.com/goto?url=https://publisher.com',
    'https://google.com/url?q=https://publisher.com',
    'https://publisher.com/redirect?url=https://other.com',
    'https%3A%2F%2Fpublisher.com/a', 'opaqueSECRET', '',
])
def test_unsafe_or_opaque_remains_unresolved(destination):
    assert safe_reference_url('https://google.com/goto?url=' + quote(destination, safe='')) == (
        'https://google.com/goto', 'unresolved_intermediary')

@pytest.mark.parametrize('query', [
    'url=https://publisher.com&url=https://other.com',
    'url=https://publisher.com&%75rl=https://other.com',
    'url=https://publisher.com&' + '&'.join('x=SECRET' for _ in range(16)),
    'url=https://publisher.com&broken', 'url=%ZZSECRET',
    'q=https://publisher.com', 'url=',
])
def test_bounded_unambiguous_query(query):
    assert safe_reference_url('https://google.com/goto?' + query)[1] == 'unresolved_intermediary'

@pytest.mark.parametrize('prefix', ['http://google.com/goto', 'https://google.com/url',
    'https://www.google.com/url', 'https://google.com:443/goto'])
def test_no_expansion_beyond_observed_shape(prefix):
    assert safe_reference_url(prefix + '?url=https://publisher.com')[1] == 'unresolved_intermediary'


def test_www_observed_alias():
    assert safe_reference_url('https://www.google.com/goto?url=https://publisher.com/a')[0] == 'https://publisher.com/a'


def test_distinct_destinations_raw_ordinals_and_safe_persisted_evidence():
    refs = [{'url': 'javascript:bad'}] + [
        {'url': 'https://google.com/goto?url=' + quote(
            f'https://publisher.com/page{i}?token=SECRET#SECRET', safe=''), 'domain': 'declared.com'}
        for i in range(27)]
    refs.append(refs[1])
    cache = dfs_cache({'type': 'ai_overview', 'references': refs}, reference_diagnostics=True)
    references = cache['query']['references']
    assert len(references) == 27
    assert [r['_source_ordinal'] for r in references] == list(range(2, 29))
    row = observe('query', 'Brand', 'publisher.com', [], cache)
    assert row['is_cited'] is True and row['citation_position'] == 2
    assert row['references_complete'] is None
    assert row['source_references'][0]['resolution_kind'] == 'google_goto_url_candidate'
    assert 'SECRET' not in json.dumps(cache)
    assert 'SECRET' not in json.dumps(row, default=str)
    diagnostic = cache['query']['reference_diagnostics'][1]
    assert diagnostic == dict(source_ordinal=2, classification='google_intermediary',
        hostname='google.com', query_present=True, query_keys=['url'],
        candidate_url='https://publisher.com/page0', resolution_kind='google_goto_url_candidate',
        destination_candidate=True)


def test_unknown_not_google_citation_or_false_completeness():
    cache = dfs_cache({'type': 'ai_overview', 'references': [
        {'url': 'https://google.com/goto?url=SECRET', 'domain': 'publisher.com'}]})
    for domain in ('google.com', 'publisher.com'):
        row = observe('query', 'Brand', domain, ['google.com'], cache)
        assert row['is_cited'] is None and row['references_complete'] is None
        assert row['competitor_aio_domains'] == []
    assert cache['query']['references'][0]['resolution_kind'] == 'unresolved_intermediary'


def test_overlong_raw_reference_is_invalid():
    assert safe_reference_url('https://google.com/goto?url=https://publisher.com/' + 'a'*2050) == (None, 'invalid')
