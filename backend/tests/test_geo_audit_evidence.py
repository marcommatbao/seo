"""Offline E1 fixtures: no app.main, database or live provider import path."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from pydantic import ValidationError
from app.services import geo_audit as audit
from app.schemas.geo import AuditReadinessResponse
from app.utils import url_validator

URL = 'https://example.com/page?token=secret#secret'
ADVICE = json.dumps(dict(readiness_score=70, checklist=[], action_plan=['Review content']))


def run(monkeypatch, html='<title>Example</title><h1>Title</h1>', provider=ADVICE, fetch_error=None):
    fetch = AsyncMock(side_effect=fetch_error, return_value=httpx.Response(200,
        headers={'content-type': 'text/html'}, text=html, request=httpx.Request('GET', URL)))
    generate = AsyncMock(side_effect=provider if isinstance(provider, Exception) else None,
        return_value=SimpleNamespace(text=provider))
    monkeypatch.setattr(audit, 'safe_fetch', fetch)
    monkeypatch.setattr(audit, 'get_settings', lambda: SimpleNamespace(GEMINI_API_KEY='fixture', GEMINI_MODEL='fixture'))
    from app.core import gemini
    monkeypatch.setattr(gemini, 'gemini_client', lambda *args: SimpleNamespace(
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate))))
    result = asyncio.run(audit.audit_url_readiness(URL))
    AuditReadinessResponse.model_validate(result)
    return result, fetch, generate


def test_success_and_untrusted_source(monkeypatch):
    result, fetch, generate = run(monkeypatch, '<title>Example</title><h1>Title</h1>'
        '<script>secret embedded command</script><script type="application/ld+json">{"@type":"Article"}</script>')
    assert result['status'] == 'available' and result['readiness_score'] == 70
    assert result['url_details']['schema_count'] == 1
    assert [f['observed_status'] for f in result['findings']] == ['present'] * 3
    assert all(f['rule_version'] == '1' for f in result['findings'])
    assert result['platform_scope'] == 'unknown'
    assert 'secret' not in json.dumps(result) and '<script' not in json.dumps(result)
    assert 'embedded command' not in generate.call_args.kwargs['contents']
    fetch.assert_awaited_once()
    generate.assert_awaited_once()


@pytest.mark.parametrize('provider', ['not JSON', '{}', '{"readiness_score":101}',
    '{"readiness_score":true,"checklist":[],"action_plan":[]}',
    json.dumps(dict(readiness_score=70, checklist=[], action_plan=['<script>secret</script>'])),
    httpx.ReadTimeout('secret'), httpx.HTTPStatusError('429 secret',
        request=httpx.Request('GET', URL), response=httpx.Response(429))])
def test_bad_provider_preserves_facts(monkeypatch, provider):
    result, _, generate = run(monkeypatch, provider=provider)
    assert result['status'] == 'partial' and result['source_status'] == 'observed'
    assert result['readiness_score'] is None and result['checklist'] == []
    assert result['error'] == 'advice_unavailable' and len(result['findings']) == 3
    assert 'secret' not in json.dumps(result)
    generate.assert_awaited_once()


def test_missing_and_malformed_source_evidence(monkeypatch):
    result, _, _ = run(monkeypatch, '<p>No headings</p><script type="application/ld+json">oops</script>')
    assert [f['observed_status'] for f in result['findings']] == ['absent', 'absent', 'invalid']
    assert result['url_details']['schema_count'] == 0


def test_fetch_failure_is_not_zero(monkeypatch):
    result, _, generate = run(monkeypatch, fetch_error=httpx.ReadTimeout('secret'))
    assert result['status'] == 'unavailable' and result['readiness_score'] is None
    assert result['findings'] == [] and result['error'] == 'source_unavailable'
    generate.assert_not_awaited()
    assert 'secret' not in json.dumps(result)


def test_source_redirect_boundary(monkeypatch):
    monkeypatch.setattr(url_validator, 'host_is_blocked', lambda host: host != 'example.com')
    client = SimpleNamespace(request=AsyncMock(return_value=httpx.Response(302,
        headers={'location': 'http://127.0.0.1/private'}, request=httpx.Request('GET', URL))))
    with pytest.raises(Exception) as exc:
        asyncio.run(url_validator.safe_fetch(client, URL))
    assert exc.value.status_code == 422
    client.request.assert_awaited_once()
    source = Path(audit.__file__).read_text().split('# ═')[0]
    assert 'verify=False' not in source and 'await safe_fetch' in source


def test_route_contract_and_inherited_auth():
    root = Path(__file__).resolve().parents[1] / 'app'
    main = (root / 'main.py').read_text()
    line = next(line for line in main.splitlines() if 'geo.router' in line)
    assert 'dependencies=_auth' in line
    assert '_auth = [Depends(get_current_user_or_api_key)]' in main
    route = (root / 'api/routes/geo.py').read_text()
    assert '@router.post("/audit-readiness", response_model=AuditReadinessResponse)' in route
    with pytest.raises(ValidationError):
        AuditReadinessResponse.model_validate({'status': 'invented'})
