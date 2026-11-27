"""
GenSeo AI — ROI Intelligence Routes  ★  Module 9 v6.0
=======================================================
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional

from app.models.database import SessionLocal
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.models.conversion_config import ConversionConfig
from app.services import roi_service
from app.services import content_roi_service
from app.schemas.roi import FetchTrafficRequest, GenerateReportRequest

router = APIRouter()


class ConversionConfigUpdate(BaseModel):
    value_per_lead: float | None = None
    value_per_sale: float | None = None
    value_per_signup: float | None = None
    value_per_pageview: float | None = None
    close_rate: float | None = None
    currency: str = "VND"


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/traffic/{workspace_id}")
async def get_traffic(workspace_id: int = Depends(require_workspace_access), period: str = None, db: Session = Depends(get_db)):
    """Organic traffic overview từ GA4."""
    return await roi_service.fetch_traffic_overview(db, workspace_id, period)


@router.get("/cluster-roi/{workspace_id}")
async def get_cluster_roi(workspace_id: int = Depends(require_workspace_access), period: str = None, db: Session = Depends(get_db)):
    """Per-cluster ROI aggregation."""
    return await roi_service.get_cluster_roi(db, workspace_id, period)


@router.get("/funnel/{workspace_id}")
async def get_funnel(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Conversion funnel: Sessions → Engaged → Convert → Revenue."""
    return await roi_service.get_conversion_funnel(db, workspace_id)


@router.post("/report")
async def generate_report(
    req: GenerateReportRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """AI-generate monthly SEO performance report."""
    assert_workspace_access(req.workspace_id, current_user)
    return await roi_service.generate_monthly_report(db, req.workspace_id, req.period)


@router.get("/dashboard/{workspace_id}")
async def roi_dashboard(workspace_id: int = Depends(require_workspace_access), period: str = None, db: Session = Depends(get_db)):
    """Tổng hợp dashboard Module 9."""
    traffic = await roi_service.fetch_traffic_overview(db, workspace_id, period)
    traffic["daily_series"] = await roi_service.fetch_traffic_daily_series(db, workspace_id, days=7)
    funnel = await roi_service.get_conversion_funnel(db, workspace_id)
    # Use new content_roi_service for real per-article data
    content_result = await content_roi_service.get_content_roi(db, workspace_id, period or "30d")
    content = content_result.get("articles", [])
    clusters = await roi_service.get_cluster_roi(db, workspace_id)

    return {
        "workspace_id": workspace_id,
        "traffic": traffic,
        "funnel": funnel,
        "top_content": content[:10],
        "content_total": content_result.get("total", 0),
        "content_summary": content_result.get("summary", {}),
        "cluster_roi": clusters,
    }


@router.get("/conversion-config/{workspace_id}")
async def get_conversion_config(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Get conversion config (or defaults) for workspace."""
    config = db.query(ConversionConfig).filter(
        ConversionConfig.workspace_id == workspace_id
    ).first()

    if config:
        return {
            "workspace_id": workspace_id,
            "value_per_lead": config.value_per_lead,
            "value_per_sale": config.value_per_sale,
            "value_per_signup": config.value_per_signup,
            "value_per_pageview": config.value_per_pageview,
            "close_rate": config.close_rate,
            "currency": config.currency,
            "config_set": True,
        }
    else:
        return {
            "workspace_id": workspace_id,
            "value_per_lead": None,
            "value_per_sale": None,
            "value_per_signup": None,
            "value_per_pageview": None,
            "close_rate": None,
            "currency": "VND",
            "config_set": False,
        }


@router.put("/conversion-config/{workspace_id}")
async def update_conversion_config(req: ConversionConfigUpdate, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Save or update conversion config for workspace."""
    config = db.query(ConversionConfig).filter(
        ConversionConfig.workspace_id == workspace_id
    ).first()

    if not config:
        config = ConversionConfig(workspace_id=workspace_id)
        db.add(config)

    config.value_per_lead = req.value_per_lead
    config.value_per_sale = req.value_per_sale
    config.value_per_signup = req.value_per_signup
    config.value_per_pageview = req.value_per_pageview
    config.close_rate = req.close_rate
    config.currency = req.currency
    db.commit()

    return {"status": "saved", "workspace_id": workspace_id}


@router.get("/estimated-revenue/{workspace_id}")
async def get_estimated_revenue(workspace_id: int = Depends(require_workspace_access), period: str = "30d", db: Session = Depends(get_db)):
    """Calculate estimated revenue from conversion config + traffic data."""
    return await roi_service.calculate_estimated_revenue(db, workspace_id, period)


@router.get('/content-roi/{workspace_id}')
async def get_content_roi_endpoint(
    workspace_id: int = Depends(require_workspace_access),
    period: str = '30d',
    sort_by: str = 'roi_score',
    limit: int = 100,
    db: Session = Depends(get_db),
):
    '''''Get per-article ROI data with GSC + GA4 real data.'''''
    result = await content_roi_service.get_content_roi(db, workspace_id, period)
    articles = result.get('articles', [])
    sort_fns = {
        'roi_score': lambda x: x['roi_score'],
        'revenue': lambda x: x['revenue'],
        'clicks': lambda x: x['clicks'],
        'sessions': lambda x: x['sessions'],
        'conv_rate': lambda x: x['conv_rate'],
        'improve': lambda x: x['roi_score'],
    }
    if sort_by in sort_fns:
        articles = sorted(articles, key=sort_fns[sort_by], reverse=(sort_by != 'improve'))
    return {'articles': articles[:limit], 'total': result.get('total', 0), 'summary': result.get('summary', {})}
