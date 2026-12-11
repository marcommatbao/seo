"""Execute actual scan/route bodies offline; no config, DB, Redis or providers imported."""
import ast
import asyncio
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from typing import Optional
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError
from fastapi import HTTPException
from contextlib import nullcontext
from app.schemas.ai_visibility import AIVisibilityScanRequest

ROOT = Path(__file__).resolve().parents[1]


def load_function(path, name, namespace, *, method=False):
    tree = ast.parse(path.read_text())
    parent = next(n for n in tree.body if isinstance(n, ast.ClassDef)) if method else tree
    node = next(n for n in parent.body if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
    node.decorator_list = []
    if not method:
        node.args.defaults = []
        for arg in node.args.args:
            arg.annotation = None
        node.returns = None
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), str(path), 'exec'), namespace)
    return namespace[name]


@pytest.fixture
def offline_scan(monkeypatch):
    # Stub all lazy import boundaries before executing the real service method.
    models = ModuleType('app.models.ai_visibility')
    for name in ['AIVisibilitySnapshot', 'AIVisibilityResult', 'AIVisibilityTopic']:
        setattr(models, name, object)
    redis = SimpleNamespace(get=Mock(return_value=None), setex=Mock())
    infrastructure = ModuleType('app.infrastructure')
    infrastructure.get_redis = lambda: redis
    data = ModuleType('app.services.dataforseo_service')
    data.dataforseo_service = SimpleNamespace(_configured=False)
    for module in [models, infrastructure, data]:
        monkeypatch.setitem(sys.modules, module.__name__, module)
    ns = dict(Optional=Optional, asyncio=asyncio, hashlib=hashlib, json=json,
              datetime=datetime, logger=Mock(), get_settings=lambda: SimpleNamespace(SERPAPI_KEY=''),
              keyword_row=lambda row: row, _apply_topic_volumes=lambda topics, volumes: None)
    scan = load_function(ROOT / 'app/services/ai_visibility_service.py', 'scan_visibility', ns, method=True)
    async def providers(prompt, brand, domain, competitors, cache, engines):
        return [dict(prompt=prompt, platform=engine, is_mentioned=False, is_cited=False)
                for engine in sorted(engines or {'ai_overview', 'gemini', 'openai', 'perplexity', 'deepseek', 'grok'})]
    service = SimpleNamespace(
        _generate_prompts=AsyncMock(return_value=['generated B', 'generated A', 'generated B']),
        _check_all_providers=AsyncMock(side_effect=providers),
        _calculate_metrics=Mock(return_value=defaultdict(int, distribution=[], measurement_coverage={}, scores_available=True)),
        _analyze_cited_pages=Mock(return_value=[]),
        _cluster_topics=AsyncMock(return_value=[]),
        _analyze_sentiment=AsyncMock(return_value={}),
        _detect_competitors=AsyncMock(return_value={}))
    return scan, service, redis


@pytest.mark.parametrize('count', [1, 2, 3, 15])
@pytest.mark.parametrize('flag', [None, False])
def test_supplied_list_exact_scope(offline_scan, count, flag):
    scan, service, _ = offline_scan
    # Deliberately unsorted; include duplicates to detect set-based rewriting.
    prompts = ['z last', 'a first', 'z last'][:count] if count <= 3 else [f'p {i}' for i in range(14, -1, -1)]
    original = list(prompts)
    options = {} if flag is None else {'auto_generate_prompts': flag}
    result = asyncio.run(scan(service, 1, 'Fixture', 'example.test', prompts,
                              engines=['ai_overview', 'gemini'], **options))
    service._generate_prompts.assert_not_awaited()
    assert prompts == original
    assert [call.args[0] for call in service._check_all_providers.await_args_list] == original
    assert all(call.args[-1] == {'ai_overview', 'gemini'} for call in service._check_all_providers.await_args_list)
    assert service._check_all_providers.await_count == count
    assert [row['prompt'] for row in result['results']] == [p for p in original for _ in range(2)]
    assert len(result['results']) == count * 2
    assert result['total_prompts_scanned'] == count
    assert service._calculate_metrics.call_args.args[1] == original


@pytest.mark.parametrize('flag', [None, False, True])
def test_empty_still_generates(offline_scan, flag):
    scan, service, _ = offline_scan
    options = {} if flag is None else {'auto_generate_prompts': flag}
    result = asyncio.run(scan(service, 1, 'Fixture', None, [], engines=['gemini'], **options))
    service._generate_prompts.assert_awaited_once()
    assert [c.args[0] for c in service._check_all_providers.await_args_list] == ['generated B', 'generated A']
    assert result['total_prompts_scanned'] == 2


def test_explicit_opt_in_appends_without_reordering(offline_scan):
    scan, service, _ = offline_scan
    supplied = ['z', 'z', 'generated A']
    result = asyncio.run(scan(service, 1, 'Fixture', None, supplied, engines=['gemini'], auto_generate_prompts=True))
    service._generate_prompts.assert_awaited_once()
    assert supplied == ['z', 'z', 'generated A']
    assert [c.args[0] for c in service._check_all_providers.await_args_list] == supplied + ['generated B']
    assert result['total_prompts_scanned'] == 4


def test_generation_budget_and_cache_scope(offline_scan):
    scan, service, redis = offline_scan
    service._generate_prompts.return_value = [f'generated {i}' for i in range(30)]
    keys = []
    for prompts, flag, engines in [(['b', 'a'], False, ['gemini']),
                                    (['a', 'b'], False, ['gemini']),
                                    (['b', 'a'], True, ['gemini']),
                                    (['b', 'a'], False, ['ai_overview'])]:
        result = asyncio.run(scan(service, 1, 'Fixture', None, prompts, engines=engines, auto_generate_prompts=flag))
        keys.append(redis.get.call_args.args[0])
        assert result['total_prompts_scanned'] == (15 if flag else 2)
    assert len(set(keys)) == 4


@pytest.mark.parametrize('count', [0, 1, 2, 3, 15])
def test_schema_defaults_and_bounds(count):
    prompts = [f'prompt {i}' for i in range(count)]
    request = AIVisibilityScanRequest(workspace_id=1, brand_name='Fixture', prompts=prompts)
    assert request.prompts == prompts
    assert request.auto_generate_prompts is False
    with pytest.raises(ValidationError):
        AIVisibilityScanRequest(workspace_id=1, brand_name='Fixture', prompts=['x'] * 16)


@pytest.mark.parametrize('flag', [False, True])
@pytest.mark.parametrize('full', [False, True])
def test_route_forwards_opt_in_and_engine_scope(flag, full, monkeypatch):
    import app.core.geo_scan_context as context
    monkeypatch.setattr(context, "geo_scan_scope", lambda *args: nullcontext())
    service = SimpleNamespace(scan_visibility=AsyncMock(return_value={'ok': True}))
    route = load_function(ROOT / 'app/api/routes/ai_visibility.py', 'scan_visibility',
                          dict(ai_visibility_service=service, assert_workspace_access=Mock(), logger=Mock(), HTTPException=HTTPException))
    request = AIVisibilityScanRequest(workspace_id=1, brand_name='Fixture', domain='example.test',
                                      prompts=['only supplied'], auto_generate_prompts=flag, full_scan=full)
    assert asyncio.run(route(request, Mock(), object())) == {'ok': True}
    kwargs = service.scan_visibility.call_args.kwargs
    assert kwargs['auto_generate_prompts'] is flag
    assert kwargs['prompts'] == ['only supplied']
    assert kwargs['engines'] == (None if full else ['ai_overview', 'gemini'])


@pytest.mark.parametrize('count', [0, 1, 2, 3, 15])
def test_direct_caller_defaults_keep_empty_generation_only(offline_scan, count):
    scan, service, _ = offline_scan
    prompts = [f'prompt {i}' for i in range(count)]
    result = asyncio.run(scan(service, 1, 'Fixture', None, prompts))
    if count:
        service._generate_prompts.assert_not_awaited()
        expected = prompts
    else:
        service._generate_prompts.assert_awaited_once()
        expected = ['generated B', 'generated A']
    assert [c.args[0] for c in service._check_all_providers.await_args_list] == expected
    assert all(c.args[-1] is None for c in service._check_all_providers.await_args_list)
    assert result['total_prompts_scanned'] == len(expected)
    service._cluster_topics.assert_awaited_once()
