"""
GenSeo AI — DataForSEO API Routes
===================================
Endpoints for keyword analysis, domain metrics, and balance check.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.middleware.auth_middleware import require_platform_admin
from app.services.dataforseo_service import dataforseo_service

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  Request Models
# ══════════════════════════════════════════════════════════════════════

class KeywordRequest(BaseModel):
    keywords: list[str]
    location_code: int = 2704   # Vietnam
    language_code: str = "vi"


class DomainRequest(BaseModel):
    domain: str


# ══════════════════════════════════════════════════════════════════════
#  Endpoints
# ══════════════════════════════════════════════════════════════════════

@router.post("/keyword-data")
async def get_keyword_data(req: KeywordRequest):
    """Batch keyword Volume + CPC + Competition."""
    try:
        data = await dataforseo_service.get_keyword_data(
            req.keywords, req.location_code, req.language_code,
        )
        return {"success": True, "count": len(data), "results": data}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("DataForSEO keyword-data: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/keyword-difficulty")
async def get_keyword_difficulty(req: KeywordRequest):
    """Keyword Difficulty (KD) 0-100."""
    try:
        data = await dataforseo_service.get_keyword_difficulty(
            req.keywords, req.location_code, req.language_code,
        )
        return {"success": True, "count": len(data), "results": data}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("DataForSEO keyword-difficulty: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/keyword-analysis")
async def get_full_keyword_analysis(req: KeywordRequest):
    """Combined: Volume + CPC + Competition + KD (2 API calls, merged)."""
    try:
        data = await dataforseo_service.get_full_keyword_analysis(
            req.keywords, req.location_code, req.language_code,
        )
        return {"success": True, "count": len(data), "results": data}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("DataForSEO full analysis: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/domain-metrics")
async def get_domain_metrics(req: DomainRequest):
    """Domain Authority, Backlinks, Referring Domains."""
    try:
        data = await dataforseo_service.get_domain_metrics(req.domain)
        return {"success": True, **data}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("DataForSEO domain-metrics: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/balance")
async def get_balance(_=Depends(require_platform_admin)):  # số dư tài khoản DataForSEO CỦA MẮT BÃO
    """Check DataForSEO account balance."""
    try:
        data = await dataforseo_service.get_balance()
        return {"success": True, **data}
    except Exception as e:
        logger.error("DataForSEO balance: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
