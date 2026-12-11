"""ITEM2: real scan writes and independent SQLite readback; fixture providers only."""
import asyncio
from datetime import datetime
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock
import sys

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models.ai_visibility import (AIVisibilitySnapshot, AIVisibilityResult, AIVisibilityTopic)
from app.services import ai_visibility_service as module
from app.services.aio_integrity import observe, enrichment_origin


@pytest.fixture
def isolated(monkeypatch):
    engine = create_engine('sqlite:///:memory:')
    for model in (AIVisibilitySnapshot, AIVisibilityResult, AIVisibilityTopic):
        model.__table__.create(engine)
    redis = SimpleNamespace(get=Mock(return_value=None), setex=Mock())
    infra = ModuleType('app.infrastructure'); infra.get_redis = lambda: redis
    data = ModuleType('app.services.dataforseo_service')
    data.dataforseo_service = SimpleNamespace(_configured=False)
    monkeypatch.setitem(sys.modules, infra.__name__, infra)
    monkeypatch.setitem(sys.modules, data.__name__, data)
    monkeypatch.setattr(module, 'get_settings', lambda: SimpleNamespace(SERPAPI_KEY=''))
    service = module.AIVisibilityService()
    service._cluster_topics = AsyncMock(return_value=[])
    service._analyze_sentiment = AsyncMock(return_value={'overall_sentiment': 'neutral'})
    service._detect_competitors = AsyncMock(return_value={'competitors_detected': []})
    service._send_change_alert = AsyncMock()
    with Session(engine) as db:
        yield service, db, redis
    engine.dispose()


def run_scan(service, db, rows, engines=('ai_overview', 'gemini')):
    service._check_all_providers = AsyncMock(return_value=rows)
    return asyncio.run(service.scan_visibility(1, 'Brand', 'brand.test', ['query'],
                                               db=db, engines=list(engines) if engines else None))


def aio(data):
    return observe('query', 'Brand', 'brand.test', [], {'query': data} if data else {})


@pytest.mark.parametrize('rows,valid,missing,errors', [
    ([aio({'has_ai_overview': True, 'references': []}),
      dict(prompt='query', platform='gemini', is_mentioned=True, is_cited=False)], 1, 1, 0),
    ([aio({'has_ai_overview': True, 'references': []})], 0, 1, 0),
    ([aio({'check_failed': True, 'error_reason': 'quota_exhausted'})], 0, 0, 1),
    ([aio({'has_ai_overview': False})], 1, 0, 0),
    ([aio({'has_ai_overview': True, 'aio_text': 'Brand answer'})], 0, 1, 0),
    ([dict(prompt='query', platform='ai_overview', is_mentioned=False, is_cited=False)], 0, 1, 0),
    ([aio({'has_ai_overview': True, 'references_complete': True, 'references': [],
           'aio_text': 'Other answer'})], 1, 0, 0),
    ([aio({'has_ai_overview': True, 'references': [{'url': 'https://brand.test/page'}]})], 1, 0, 0),
])
def test_scan_and_independent_readback(isolated, rows, valid, missing, errors):
    service, db, _ = isolated
    scanned = run_scan(service, db, rows)
    db.expunge_all()
    loaded = service.get_latest_overview(1, db)
    for key in ('measurement_coverage', 'scores_available', 'measurement_complete',
                'visibility_score', 'geo_score', 'enrichment_carried_forward', 'enrichment_measured_at'):
        assert loaded[key] == scanned[key]
    coverage = loaded['measurement_coverage']
    assert (coverage['valid_count'], coverage['missing_count'], coverage['error_count']) == (valid, missing, errors)
    assert loaded['scores_available'] is bool(valid)
    assert loaded['measurement_complete'] is (valid == len(rows))
    if not coverage['citation_valid_count']:
        assert loaded['geo_score'] is None
        assert db.query(AIVisibilitySnapshot).one().geo_score is None
    if not valid:
        assert loaded['visibility_score'] is None
        assert db.query(AIVisibilitySnapshot).one().visibility_score is None
    from app.schemas.ai_visibility import AIVisibilityHistoryPoint, AIVisibilityOverview
    AIVisibilityOverview.model_validate(loaded)
    for point in service.get_history(1, 7, db):
        AIVisibilityHistoryPoint.model_validate(point)
    for original, persisted in zip(rows, loaded['results']):
        for field in ('is_mentioned', 'is_cited', 'references_complete', 'source_references', 'has_ai_overview'):
            assert persisted[field] == original.get(field)


@pytest.mark.parametrize('dated', [True, False])
def test_repeated_quick_scans_do_not_refresh_enrichment_date(isolated, dated):
    service, db, _ = isolated
    origin = datetime(2026, 12, 9, 8)
    db.add(AIVisibilitySnapshot(workspace_id=1, brand_name='Brand',
        created_at=datetime(2026, 12, 10, 8), scan_date=datetime(2026, 12, 10, 8),
        enrichment_carried_forward=True, enrichment_measured_at=origin if dated else None,
        sentiment_overall='neutral'))
    db.commit()
    for _ in range(2):
        scanned = run_scan(service, db, [aio({'has_ai_overview': False})])
        db.expunge_all()
        loaded = service.get_latest_overview(1, db)
        assert loaded['enrichment_carried_forward'] is True
        assert loaded['enrichment_measured_at'] == scanned['enrichment_measured_at'] == (origin.isoformat() if dated else None)
        service._analyze_sentiment.assert_not_awaited()


def test_full_scan_dates_and_quick_scan_preserves_origin(isolated):
    service, db, _ = isolated
    full = run_scan(service, db, [aio({'has_ai_overview': False})], engines=None)
    assert full['enrichment_carried_forward'] is False
    assert full['enrichment_measured_at'] is not None
    quick = run_scan(service, db, [aio({'has_ai_overview': False})])
    assert quick['enrichment_carried_forward'] is True
    assert quick['enrichment_measured_at'] == full['enrichment_measured_at']


def test_legacy_date_fallback():
    date = datetime(2026, 12, 9)
    assert enrichment_origin(SimpleNamespace(created_at=date)) == date
    assert enrichment_origin(SimpleNamespace(created_at=date, enrichment_carried_forward=True)) is None


def test_failed_write_is_not_success_or_cached(isolated, monkeypatch):
    service, db, redis = isolated
    monkeypatch.setattr(db, 'commit', Mock(side_effect=RuntimeError('fixture write failed')))
    with pytest.raises(RuntimeError, match='fixture write failed'):
        run_scan(service, db, [aio({'has_ai_overview': False})])
    redis.setex.assert_not_called()
    assert db.query(AIVisibilitySnapshot).count() == 0


def test_no_snapshot_has_explicit_unavailable_contract(isolated):
    from app.api.routes.ai_visibility import get_overview
    _, db, _ = isolated
    loaded = asyncio.run(get_overview(workspace_id=1, db=db))
    assert loaded['visibility_score'] is loaded['geo_score'] is None
    assert loaded['scores_available'] is loaded['measurement_complete'] is False
    assert set(loaded['measurement_coverage'].values()) == {0}


def test_equal_snapshot_dates_choose_latest_evidence(isolated):
    service, db, _ = isolated
    when = datetime(2026, 12, 9)
    old = AIVisibilitySnapshot(workspace_id=1, brand_name='Brand', scan_date=when, created_at=when)
    latest = AIVisibilitySnapshot(workspace_id=1, brand_name='Brand', scan_date=when, created_at=when)
    db.add(old); db.flush(); db.add(latest); db.flush()
    db.add(AIVisibilityResult(workspace_id=1, snapshot_id=latest.id, prompt='query',
        platform='gemini', is_mentioned=False, is_cited=False))
    db.commit(); db.expunge_all()
    overview = service.get_latest_overview(1, db)
    assert overview['measurement_coverage']['valid_count'] == 1


@pytest.mark.parametrize('provider', ['serpapi', 'dataforseo'])
def test_provider_cache_observe_persist_readback(isolated, monkeypatch, provider):
    service, db, _ = isolated
    payload = {'has_ai_overview': True, 'references': [{'url': 'https://brand.test/page'}],
               'provider': provider}
    if provider == 'serpapi':
        monkeypatch.setattr(module, 'get_settings', lambda: SimpleNamespace(SERPAPI_KEY='fixture-only'))
        from app.services import web_scraper
        monkeypatch.setattr(web_scraper, 'serp_via_serpapi', AsyncMock(return_value=payload))
    else:
        data = sys.modules['app.services.dataforseo_service']
        data.dataforseo_service = SimpleNamespace(_configured=True,
            check_serp_ai_overview=AsyncMock(return_value={'query': payload}))
    scanned = asyncio.run(service.scan_visibility(1, 'Brand', 'brand.test', ['query'],
        db=db, engines=['ai_overview']))
    db.expunge_all()
    loaded = service.get_latest_overview(1, db)
    stored = db.query(AIVisibilityResult).one()
    for row in (scanned['results'][0], loaded['results'][0]):
        assert row['model'] == f'google_aio_{provider}'
        assert row['observation_provenance'] == f'{provider}_serp_cache/v1'
        assert row['is_cited'] is True
    assert stored.model == f'google_aio_{provider}'
    assert stored.observation_provenance == f'{provider}_serp_cache/v1'


@pytest.mark.parametrize('prefix,expected', [
    ([{'url': 'javascript:bad'}], 2),
    ([{'url': 'https://other.test/a'}, {'url': 'https://other.test/a'}], 3),
])
def test_dfs_original_ordinal_persists_and_reads_back(isolated, prefix, expected):
    from test_geo_aio_parser_patch import dfs_cache
    service, db, _ = isolated
    cache = dfs_cache({'type': 'ai_overview',
                       'references': prefix + [{'url': 'https://brand.test/page'}]})
    row = observe('query', 'Brand', 'brand.test', [], cache)
    scanned = run_scan(service, db, [row], engines=('ai_overview',))
    db.expunge_all()
    loaded = service.get_latest_overview(1, db)
    stored = db.query(AIVisibilityResult).one()
    assert stored.citation_position == expected
    for result in (scanned['results'][0], loaded['results'][0]):
        assert result['citation_position'] == expected
        assert result['citation_url'] == 'https://brand.test/page'
        assert result['references_complete'] is None
        assert result['observation_provenance'] == 'dataforseo_serp_cache/v1'


def test_normalized_destination_provenance_survives_offline_readback(isolated):
    import json
    from test_geo_aio_parser_patch import dfs_cache
    service, db, _ = isolated
    cache = dfs_cache({'type': 'ai_overview', 'references': [
        {'url': 'javascript:bad'},
        {'url': 'https://google.com/goto?url=https%3A%2F%2Fpublisher.com%2Fa%3Ftoken%3DSECRET'},
        {'url': 'https://google.com/goto?url=opaqueSECRET'}]})
    row = observe('query', 'Brand', 'publisher.com', [], cache)
    run_scan(service, db, [row], engines=('ai_overview',))
    db.expunge_all()
    result = service.get_latest_overview(1, db)['results'][0]
    stored = db.query(AIVisibilityResult).one()
    assert result['citation_url'] == 'https://publisher.com/a'
    assert result['citation_position'] == 2 and result['is_cited'] is True
    assert result['references_complete'] is None
    assert result['source_references'] == stored.source_references == row['source_references']
    assert [r['resolution_kind'] for r in result['source_references']] == [
        'google_goto_url_candidate', 'unresolved_intermediary']
    assert 'SECRET' not in json.dumps(result, default=str)
