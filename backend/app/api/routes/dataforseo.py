"""
GenSeo AI — DataForSEO API Routes
===================================
Endpoints for keyword analysis, domain metrics, and balance check.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.core.credentials import resolve_field
from app.core.geo_scan_context import geo_scan_scope
from app.core.rate_limiter import limiter
from app.models.database import get_db
from app.services.aio_integrity import safe_url, reference_url_structure
from app.middleware.auth_middleware import (
    assert_workspace_access, require_admin, require_mfa_if_admin,
)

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


class AIODiagnosticRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workspace_id: int = Field(gt=0, strict=True)
    keyword: str = Field(min_length=1, max_length=200, strict=True)

    @field_validator("keyword")
    @classmethod
    def single_keyword(cls, value: str) -> str:
        value = value.strip()
        if not value or any(ord(c) < 32 for c in value) or "://" in value or value.lower().startswith("www."):
            raise ValueError("Provide one nonempty keyword, not a URL or keyword list")
        return value


@router.post("/aio-diagnostic")
@limiter.limit("1/minute")
async def aio_diagnostic(
    request: Request,
    payload: AIODiagnosticRequest,
    current_user=Depends(require_admin),
    _mfa=Depends(require_mfa_if_admin),
    db: Session = Depends(get_db),
):
    """One bounded paid task; no scan persistence or provider fallback."""
    assert_workspace_access(payload.workspace_id, current_user, db)
    with geo_scan_scope(payload.workspace_id, db):
        # None prevents env fallback even for internal accounts.
        if not all(resolve_field(field, None) for field in
                   ("DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD")):
            raise HTTPException(409, "Scoped DataForSEO credentials unavailable")
        try:
            result = await asyncio.wait_for(
                dataforseo_service.check_serp_ai_overview(
                    [payload.keyword], location_code=2704, language_code="vi", depth=10,
                    reference_diagnostics=True,
                ), timeout=25.0,
            )
        except asyncio.TimeoutError:
            raise HTTPException(504, "DataForSEO diagnostic timed out; do not automatically retry")
        except Exception:
            raise HTTPException(502, "DataForSEO diagnostic unavailable")

    observation = result.get(payload.keyword) if isinstance(result, dict) else None
    observed = (isinstance(observation, dict) and not observation.get("check_failed")
                and type(observation.get("has_ai_overview")) is bool)
    references = []
    if observed:
        raw_refs = observation.get("references")
        for ref in (raw_refs if isinstance(raw_refs, list) else [])[:100]:
            url = safe_url(ref.get("url")) if isinstance(ref, dict) else None
            if url:
                ordinal = ref.get("_source_ordinal")
                references.append({"url": url, "source_ordinal":
                    ordinal if type(ordinal) is int and ordinal > 0 else None})
    diagnostics = []
    raw_diagnostics = observation.get("reference_diagnostics") if observed else None
    for entry in (raw_diagnostics if isinstance(raw_diagnostics, list) else [])[:100]:
        if not isinstance(entry, dict):
            continue
        ordinal, kind = entry.get("source_ordinal"), entry.get("classification")
        hostname, present, keys = entry.get("hostname"), entry.get("query_present"), entry.get("query_keys")
        if (type(ordinal) is not int or not 1 <= ordinal <= 100 or
                type(kind) is not str or kind not in
                ("invalid", "google_intermediary", "other_google", "direct_candidate") or
                type(present) is not bool or type(keys) is not list or len(keys) > 2 or
                any(type(k) is not str or k not in ("q", "url") for k in keys) or
                len(set(keys)) != len(keys)):
            continue
        if kind == "invalid":
            if hostname is not None or present or keys:
                continue
        elif (type(hostname) is not str or len(hostname) > 253 or
              reference_url_structure("https://" + hostname)["hostname"] != hostname):
            continue
        diagnostic = dict(source_ordinal=ordinal, classification=kind,
                          hostname=hostname, query_present=present, query_keys=list(keys))
        resolution = entry.get("resolution_kind")
        if type(resolution) is str and resolution in (
                "invalid", "direct_reference", "unresolved_intermediary", "google_goto_url_candidate"):
            candidate = entry.get("candidate_url")
            is_candidate = resolution == "google_goto_url_candidate"
            if (type(entry.get("destination_candidate")) is bool and
                    entry["destination_candidate"] == is_candidate and
                    (not is_candidate or (type(candidate) is str and safe_url(candidate) == candidate and
                     reference_url_structure(candidate)["classification"] == "direct_candidate"))):
                diagnostic.update(resolution_kind=resolution, destination_candidate=is_candidate,
                                  candidate_url=candidate if is_candidate else None)
        diagnostics.append(diagnostic)
    return {
        "provider": "dataforseo",
        "observation_provenance": "dataforseo_serp_live/advanced",
        "measurement_status": "observed" if observed else "unknown",
        "has_ai_overview": observation["has_ai_overview"] if observed else None,
        "references": references,
        "reference_count": len(references),
        "reference_diagnostics": diagnostics,
        "references_complete": None,
        "limits": {"max_tasks": 1, "depth": 10, "language_code": "vi",
                   "location_code": 2704, "device": "desktop", "timeout_seconds": 25,
                   "monetary_cap_guaranteed": False},
    }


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
