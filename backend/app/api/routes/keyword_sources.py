"""
API routes for keyword sources: Google Autocomplete + Serper PAA
"""
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Keyword Sources"])


class AutocompleteRequest(BaseModel):
    seed_keyword: str
    lang: str = "vi"
    country: str = "vn"
    include_alphabet: bool = True


class PAARequest(BaseModel):
    seed_keyword: str
    country: str = "vn"
    lang: str = "vi"


@router.post("/autocomplete")
async def autocomplete_keywords(req: AutocompleteRequest):
    """Get Google Autocomplete (Suggest) keywords using alphabet soup technique."""
    try:
        from app.services.keyword_sources.google_autocomplete import get_autocomplete_keywords

        results = await get_autocomplete_keywords(
            seed_keyword=req.seed_keyword,
            lang=req.lang,
            country=req.country,
            include_alphabet=req.include_alphabet,
        )

        return {
            "success": True,
            "seed_keyword": req.seed_keyword,
            "total": len(results),
            "keywords": results,
            "source": "suggest",
        }

    except Exception as e:
        logger.error("Autocomplete failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/paa")
async def paa_keywords(req: PAARequest):
    """Get People Also Ask + Related Searches from Serper.dev."""
    try:
        from app.services.keyword_sources.serper_service import get_paa_keywords

        result = await get_paa_keywords(
            seed_keyword=req.seed_keyword,
            country=req.country,
            lang=req.lang,
        )

        return {
            "success": True,
            **result,
        }

    except Exception as e:
        logger.error("PAA keywords failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
