"""
GenSeo AI — Google Trends API Routes  ★  Trend Intelligence
=============================================================
Endpoints for Google Trends data: keyword interest, related queries,
seasonal detection, and currently trending searches.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  SCHEMAS
# ══════════════════════════════════════════════════════════════════════

class TrendsRequest(BaseModel):
    keywords: list[str] = Field(..., min_length=1, max_length=25)
    timeframe: str = Field("today 3-m", description="Timeframe: today 3-m, today 12-m, today 5-y")
    geo: str = Field("VN", description="Country code")


class RelatedRequest(BaseModel):
    keyword: str
    geo: str = "VN"


class SeasonalRequest(BaseModel):
    keywords: list[str] = Field(..., min_length=1, max_length=25)
    geo: str = "VN"


# ══════════════════════════════════════════════════════════════════════
#  ENDPOINTS
# ══════════════════════════════════════════════════════════════════════

@router.post("/keyword-trends")
async def keyword_trends(request: TrendsRequest):
    """
    Lấy Google Trends interest-over-time cho danh sách keywords.
    Max 25 keywords, tự động chia batch 5.
    """
    try:
        from app.services.trends_service import trends_service
        data = await trends_service.get_keyword_trends(
            keywords=request.keywords,
            timeframe=request.timeframe,
            geo=request.geo,
        )
        return {
            "success": True,
            "total_keywords": len(data),
            "timeframe": request.timeframe,
            "geo": request.geo,
            "trends": data,
        }
    except Exception as e:
        logger.error("Keyword trends error: %s", e, exc_info=True)
        raise HTTPException(500, f"Lỗi lấy trends: {str(e)}")


@router.post("/related-queries")
async def related_queries(request: RelatedRequest):
    """
    Lấy từ khóa liên quan (Rising + Top) từ Google Trends.
    """
    try:
        from app.services.trends_service import trends_service
        data = await trends_service.get_related_queries(
            keyword=request.keyword,
            geo=request.geo,
        )
        return {"success": True, **data}
    except Exception as e:
        logger.error("Related queries error: %s", e, exc_info=True)
        raise HTTPException(500, f"Lỗi: {str(e)}")


@router.post("/seasonal-detection")
async def seasonal_detection(request: SeasonalRequest):
    """
    Phát hiện keywords seasonal (xu hướng theo mùa/sự kiện).
    """
    try:
        from app.services.trends_service import trends_service
        data = await trends_service.detect_seasonal_keywords(
            keywords=request.keywords,
            geo=request.geo,
        )
        seasonal_count = sum(1 for d in data if d.get("is_seasonal"))
        return {
            "success": True,
            "total_analyzed": len(data),
            "seasonal_count": seasonal_count,
            "keywords": data,
        }
    except Exception as e:
        logger.error("Seasonal detection error: %s", e, exc_info=True)
        raise HTTPException(500, f"Lỗi: {str(e)}")


@router.get("/trending-now")
async def trending_now(geo: str = "VN"):
    """
    Lấy danh sách từ khóa đang trending tại VN.
    """
    try:
        from app.services.trends_service import trends_service
        data = await trends_service.get_trending_now(geo=geo)
        return {"success": True, "geo": geo, "trending": data}
    except Exception as e:
        logger.error("Trending now error: %s", e, exc_info=True)
        raise HTTPException(500, f"Lỗi: {str(e)}")
