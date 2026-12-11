"""Offline two-response SerpAPI evidence preservation; no provider calls."""
import asyncio

import httpx
import pytest

from app.services import web_scraper
from app.services.aio_integrity import observe


def fetch(monkeypatch, initial, followup=None, failure=None):
    calls = []
    timeouts = []

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            pass

        def json(self):
            return self.payload

    class Client:
        def __init__(self, **kwargs):
            timeouts.append(kwargs['timeout'])

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            calls.append(url)
            assert len(calls) <= 2
            if len(calls) == 2 and failure:
                raise failure
            return Response({'ai_overview': initial if len(calls) == 1 else followup})

    monkeypatch.setattr(web_scraper.httpx, 'AsyncClient', Client)
    payload = asyncio.run(web_scraper.serp_via_serpapi('query', api_key='fixture-only'))
    assert timeouts == [30] * len(calls)
    assert len(calls) == (2 if initial.get('serpapi_link') and not initial.get('text_blocks') else 1)
    return payload


@pytest.mark.parametrize('text_field', ['answer', 'input_text'])
def test_partial_response_preserves_initial_inline_text_and_both_reference_shapes(monkeypatch, text_field):
    initial = {'serpapi_link': 'https://serpapi.com/fixture', text_field: 'Brand inline text',
               'sources': [{'link': 'https://brand.test/initial'}],
               'references': [{'url': 'https://other.test/initial'}]}
    followup = {'text_blocks': [{'snippet': 'Fetched text', 'list': [{'snippet': 'List text'}]}],
                'references': [{'link': 'https://brand.test/fetched'}]}
    payload = fetch(monkeypatch, initial, followup)
    assert payload['aio_text'] == 'Brand inline text Fetched text List text'
    assert [r['url'] for r in payload['references']] == [
        'https://brand.test/initial', 'https://other.test/initial', 'https://brand.test/fetched']
    assert [r['_source_ordinal'] for r in payload['references']] == [1, 2, 3]
    row = observe('query', 'Brand', 'brand.test', [], {'query': payload})
    assert row['is_mentioned'] is True and row['is_cited'] is True
    assert row['references_complete'] is None


def test_ref_only_followup_retains_initial_text(monkeypatch):
    payload = fetch(monkeypatch, {'serpapi_link': 'https://serpapi.com/fixture',
                                 'answer': 'Brand inline text'},
                    {'references': [{'link': 'https://brand.test/ref'}]})
    assert payload['aio_text'] == 'Brand inline text'
    assert payload['references'][0]['url'] == 'https://brand.test/ref'
    assert observe('q', 'Brand', 'brand.test', [], {'q': payload})['references_complete'] is None


@pytest.mark.parametrize('failure', [httpx.ReadTimeout('fixture timeout'), RuntimeError('fixture failure')])
def test_followup_failure_preserves_initial_evidence(monkeypatch, failure):
    payload = fetch(monkeypatch, {'serpapi_link': 'https://serpapi.com/fixture',
        'input_text': 'Brand initial', 'sources': [{'link': 'https://brand.test/initial'}]}, failure=failure)
    assert payload['aio_text'] == 'Brand initial'
    assert payload['references'][0]['url'] == 'https://brand.test/initial'
    assert payload['has_ai_overview'] is True


def test_duplicates_and_unsafe_urls_keep_first_safe_url_and_raw_ordinal(monkeypatch):
    payload = fetch(monkeypatch, {'serpapi_link': 'https://serpapi.com/fixture', 'sources': [
        {'link': 'javascript:bad'}, {'link': 'https://other.test/a?key=fixture'},
        {'url': 'https://other.test/a#duplicate'}]}, {'references': [
        {'url': 'https://user:password@brand.test/a'}, {'url': 'https://brand.test:99999/a'},
        {'url': 'https://brand.test/\nunsafe'}, {'url': 'https://brand.test\\evil/a'},
        None, {'url': 'https://brand.test/page'}, {'url': 'https://brand.test/page?dup=1'}]})
    assert payload['references'] == [
        {'domain': 'other.test', 'url': 'https://other.test/a', '_source_ordinal': 2},
        {'domain': 'brand.test', 'url': 'https://brand.test/page', '_source_ordinal': 9}]
    row = observe('q', 'Brand', 'brand.test', [], {'q': payload})
    assert row['citation_position'] == 9
    assert row['references_complete'] is None


@pytest.mark.parametrize('initial', [
    {'page_token': 'fixture-only'},
    {'serpapi_link': 'https://serpapi.com/fixture', 'text_blocks': [{'snippet': 'Initial'}]},
])
def test_no_broadened_followup_condition(monkeypatch, initial):
    payload = fetch(monkeypatch, initial)
    assert payload['has_ai_overview'] is True


@pytest.mark.parametrize('followup', [None, {}, {'references': []}, {'answer': 'Brand initial'}])
def test_empty_or_repeated_followup_does_not_erase_or_duplicate_text(monkeypatch, followup):
    payload = fetch(monkeypatch, {'serpapi_link': 'https://serpapi.com/fixture',
        'answer': 'Brand initial', 'references': [{'url': 'https://brand.test/a'}]}, followup)
    assert payload['aio_text'] == 'Brand initial'
    assert len(payload['references']) == 1
