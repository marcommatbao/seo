"""
GenSeo AI — Weekly SEO Summary API  ★  v1.0
==============================================
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from app.middleware.auth_middleware import require_workspace_access

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/weekly-summary", tags=["Weekly SEO Summary"])


@router.post("/generate/{workspace_id}")
async def generate(workspace_id: int = Depends(require_workspace_access)):
    """Generate weekly SEO summary report."""
    from app.services.weekly_summary import generate_weekly_summary
    result = await generate_weekly_summary(workspace_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.post("/send-telegram/{workspace_id}")
async def send_telegram(workspace_id: int = Depends(require_workspace_access)):
    """Generate and send weekly summary to Telegram."""
    from app.services.weekly_summary import send_weekly_telegram
    result = await send_weekly_telegram(workspace_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result
