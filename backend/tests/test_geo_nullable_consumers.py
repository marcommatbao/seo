"""Nullable persisted scores must survive release-facing read models."""
from datetime import datetime
import pytest
from sqlalchemy import create_engine, null
from sqlalchemy.orm import Session
from app.models.ai_visibility import AIVisibilitySnapshot, AIVisibilityResult
from app.api.routes.geo_score import geo_summary
from app.services.weekly_summary import _fetch_geo_score
from app.schemas.geo import GEOMonitorResponse

@pytest.mark.parametrize('score', [None, 0.0, 24.5])
def test_summary_trend_and_weekly_preserve_unknown_and_real_zero(score):
    engine = create_engine('sqlite:///:memory:')
    for model in (AIVisibilitySnapshot, AIVisibilityResult): model.__table__.create(engine)
    with Session(engine) as db:
        db.add(AIVisibilitySnapshot(workspace_id=1, brand_name='Fixture', scan_date=datetime(2026,1,1), total_prompts_scanned=1,
                                    visibility_score=null(), geo_score=null()))
        db.add(AIVisibilitySnapshot(workspace_id=1, brand_name='Fixture', scan_date=datetime(2026,1,2), total_prompts_scanned=1,
                                    visibility_score=score if score is not None else null(), geo_score=score if score is not None else null()))
        db.commit()
        summary = geo_summary(1, db)
        assert summary['geo_score'] == score
        assert summary['visibility_score'] == score
        assert summary['geo_score_change'] is None
        assert summary['trend'][0]['geo_score'] is None
        assert summary['trend'][1]['visibility_score'] == score
        weekly = _fetch_geo_score(db, 1)
        assert weekly['has_data'] is (score is not None)
        if score is not None:
            assert weekly['geo_score'] == score
            assert weekly['geo_score_change'] is None
    engine.dispose()

def test_monitor_response_score_contract_allows_unknown():
    assert GEOMonitorResponse.model_fields['geo_score'].is_required() is False
    assert GEOMonitorResponse.model_fields['geo_score'].default is None

@pytest.mark.parametrize('score', [None, 0, 24])
def test_monitor_build_response_with_mock_advisory(score):
    import asyncio
    from unittest.mock import AsyncMock
    from app.services.geo_monitor import GEOMonitor
    from app.schemas.geo import GEOMonitorRequest
    service = GEOMonitor()
    service._generate_advisory = AsyncMock(return_value={})
    response = asyncio.run(service._build_response_from_real_data(
        GEOMonitorRequest(brand_name='Fixture'), {'geo_score':score}))
    assert response.geo_score == score
    assert service._build_fallback('Fixture', 'fixture provider unavailable').geo_score is None

@pytest.mark.parametrize('overview', [
    {'visibility_score':None,'geo_score':None,'measurement_complete':False},
    {'visibility_score':0.0,'geo_score':0.0,'measurement_complete':True},
    {'visibility_score':24.5,'geo_score':20.0,'measurement_complete':False},
    {'measurement_complete':False},
])
def test_dashboard_actual_projection_does_not_default_missing_scores(monkeypatch, overview):
    import ast
    from pathlib import Path
    from unittest.mock import Mock
    from app.services.ai_visibility_service import ai_visibility_service
    monkeypatch.setattr(ai_visibility_service, 'get_latest_overview', lambda *_: overview)
    tree = ast.parse(Path('backend/app/api/routes/dashboard_overview.py').read_text())
    block = next(n for n in ast.walk(tree) if isinstance(n, ast.Try) and n.body and
                 isinstance(n.body[0], ast.ImportFrom) and n.body[0].module == 'app.services.ai_visibility_service')
    ns = {'workspace_id':1, 'db':None, 'summary':{}, 'availability':{}, 'logger':Mock()}
    exec(compile(ast.Module(body=[block], type_ignores=[]), 'actual-dashboard-projection', 'exec'), ns)
    assert ns['summary']['ai_visibility_score'] == overview.get('visibility_score')
    assert ns['summary']['geo_score'] == overview.get('geo_score')
    ns['logger'].warning.assert_not_called()
