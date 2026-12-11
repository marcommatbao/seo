"""Offline request-construction regressions; exercise real _post via MockTransport."""
import asyncio
import json
from unittest.mock import Mock

import httpx
import pytest

from app.infrastructure.circuit_breaker import CircuitBreaker
from app.services.dataforseo_service import DataForSEOService


@pytest.fixture
def outbound(monkeypatch):
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={'tasks': []})

    client_class = httpx.AsyncClient
    transport = httpx.MockTransport(handle)
    monkeypatch.setattr(httpx, 'AsyncClient',
                        lambda **kwargs: client_class(transport=transport, **kwargs))
    breaker = Mock()
    breaker.can_execute.return_value = True
    monkeypatch.setattr(CircuitBreaker, 'for_api', lambda *args: breaker)

    class FixtureService(DataForSEOService):
        @property
        def _configured(self):
            return True

        def _auth_header(self):
            return 'Basic offline-fixture-only'

    return FixtureService(), requests, breaker


def assert_request(request, payload):
    assert request.method == 'POST'
    assert str(request.url) == 'https://api.dataforseo.com/v3/serp/google/organic/live/advanced'
    assert request.url.path.split('/').count('v3') == 1
    assert json.loads(request.content) == payload


def test_advertiser_serp_request_url_and_payload(outbound):
    # The caller near the reported line 613 is get_keyword_advertisers.
    # get_serp_features is a DB-only route, not a DFS service method.
    service, requests, breaker = outbound
    asyncio.run(service.get_keyword_advertisers('fixture query', 2840, 'en'))
    assert len(requests) == 1
    assert_request(requests[0], [{
        'keyword': 'fixture query', 'location_code': 2840, 'language_code': 'en',
        'device': 'desktop', 'os': 'windows', 'depth': 20,
    }])
    breaker.record_success.assert_called_once()
    breaker.record_failure.assert_not_called()


@pytest.mark.parametrize('depth,expected_depth', [(0, 1), (23, 23), (99, 50)])
def test_aio_request_url_batch_payload_locale_depth_and_async(outbound, depth, expected_depth):
    service, requests, breaker = outbound
    keywords = [f'fixture query {i}' for i in range(101)]
    asyncio.run(service.check_serp_ai_overview(keywords, 2840, 'en', depth))
    assert len(requests) == 2
    assert [len(json.loads(request.content)) for request in requests] == [100, 1]
    for request, chunk in zip(requests, [keywords[:100], keywords[100:]]):
        assert_request(request, [{
            'keyword': kw, 'location_code': 2840, 'language_code': 'en',
            'device': 'desktop', 'os': 'windows', 'depth': expected_depth,
            'load_async_ai_overview': True,
        } for kw in chunk])
    assert breaker.record_success.call_count == 2
    breaker.record_failure.assert_not_called()


def test_aio_request_preserves_default_locale_and_depth(outbound):
    service, requests, _ = outbound
    asyncio.run(service.check_serp_ai_overview(['fixture query']))
    assert len(requests) == 1
    assert_request(requests[0], [{
        'keyword': 'fixture query', 'location_code': 2704, 'language_code': 'vi',
        'device': 'desktop', 'os': 'windows', 'depth': 50,
        'load_async_ai_overview': True,
    }])
