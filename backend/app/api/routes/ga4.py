"""
GenSeo AI — GA4 Analytics API Routes  ★  ROI Intelligence
============================================================
Endpoints for Google Analytics 4 integration: connection,
overview metrics, top pages, and traffic channels.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  SCHEMAS
# ══════════════════════════════════════════════════════════════════════

class ConnectGA4Request(BaseModel):
    workspace_id: int
    ga4_property_id: str = Field(..., description="GA4 Property ID (e.g. 123456789)")
    credentials_json: str = Field(..., description="Service account JSON string")


# ══════════════════════════════════════════════════════════════════════
#  ENDPOINTS
# ══════════════════════════════════════════════════════════════════════

@router.post("/connect")
async def connect_ga4(
    request: ConnectGA4Request,
    current_user: User = Depends(get_current_active_user),
):
    """Kết nối GA4 cho workspace — lưu credentials & test."""
    assert_workspace_access(request.workspace_id, current_user)
    # "__reuse_existing__" copies a service-account credential from another
    # workspace — only admins (who can access every workspace) may do that.
    if request.credentials_json == "__reuse_existing__" and current_user.role not in ("superadmin", "admin"):
        raise HTTPException(403, "Chỉ admin được dùng lại credentials GA4 của workspace khác. Vui lòng upload file service-account.json.")
    try:
        from app.services.ga4_service import ga4_service
        result = await ga4_service.connect_ga4(
            workspace_id=request.workspace_id,
            ga4_property_id=request.ga4_property_id,
            credentials_json=request.credentials_json,
        )
        return result
    except Exception as e:
        logger.error("GA4 connect error: %s", e, exc_info=True)
        raise HTTPException(500, "Kết nối GA4 thất bại")


@router.get("/test/{workspace_id}")
async def test_ga4(workspace_id: int = Depends(require_workspace_access)):
    """Test kết nối GA4."""
    try:
        from app.services.ga4_service import ga4_service
        return await ga4_service.test_connection(workspace_id)
    except Exception as e:
        raise HTTPException(500, f"Test GA4 thất bại: {str(e)}")


@router.get("/overview/{workspace_id}")
async def ga4_overview(
    workspace_id: int = Depends(require_workspace_access),
    start_date: str = "30daysAgo",
    end_date: str = "today",
):
    """
    Lấy GA4 overview metrics: sessions, users, pageviews,
    bounce rate, avg session duration, conversions.
    """
    try:
        from app.services.ga4_service import ga4_service
        return await ga4_service.get_overview(workspace_id, start_date, end_date)
    except Exception as e:
        logger.error("GA4 overview error: %s", e, exc_info=True)
        raise HTTPException(500, f"Lỗi: {str(e)}")


@router.get("/top-pages/{workspace_id}")
async def ga4_top_pages(
    workspace_id: int = Depends(require_workspace_access),
    start_date: str = "30daysAgo",
    end_date: str = "today",
    limit: int = 20,
):
    """Lấy top landing pages theo sessions + conversions."""
    try:
        from app.services.ga4_service import ga4_service
        return await ga4_service.get_top_pages(workspace_id, start_date, end_date, limit)
    except Exception as e:
        logger.error("GA4 top pages error: %s", e, exc_info=True)
        raise HTTPException(500, f"Lỗi: {str(e)}")


@router.get("/organic-conversions/{workspace_id}")
async def ga4_organic_conversions(
    workspace_id: int = Depends(require_workspace_access),
    start_date: str = "30daysAgo",
    end_date: str = "today",
):
    """
    Lấy Organic Search: sessions, conversions, conversion_rate, revenue từ GA4.
    Tương đương: Reports > Acquisition > Traffic acquisition > Organic Search row.
    """
    try:
        from app.services.ga4_service import ga4_service
        return await ga4_service.get_organic_conversions(workspace_id, start_date, end_date)
    except Exception as e:
        logger.error("GA4 organic conversions error: %s", e, exc_info=True)
        raise HTTPException(500, f"Lỗi: {str(e)}")


@router.get("/traffic-channels/{workspace_id}")
async def ga4_traffic_channels(
    workspace_id: int = Depends(require_workspace_access),
    start_date: str = "30daysAgo",
    end_date: str = "today",
):
    """Breakdown traffic theo channel group (Organic Search, Social, etc.)."""
    try:
        from app.services.ga4_service import ga4_service
        return await ga4_service.get_traffic_by_channel(workspace_id, start_date, end_date)
    except Exception as e:
        logger.error("GA4 traffic channels error: %s", e, exc_info=True)
        raise HTTPException(500, f"Lỗi: {str(e)}")
