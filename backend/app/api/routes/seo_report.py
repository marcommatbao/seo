"""
Phase 8 — SEO Readiness Report API
Endpoints at /api/v1/seo-reports/*
"""

from __future__ import annotations

import base64
import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.services.reporting_service import generate_report, generate_multi_site_report

router = APIRouter()


# ── Request / Response models ─────────────────────────────────────────────────

class ReportRequest(BaseModel):
    site_url: str
    workspace_id: int
    period_days: int = 30
    audience: str = "operator"       # executive | operator | client
    include_appendix: bool = False
    include_optional: bool = False


class MultiSiteReportRequest(BaseModel):
    site_urls: List[str]
    workspace_id: int
    period_days: int = 30
    audience: str = "operator"


class ShareableLinkRequest(BaseModel):
    site_url: str
    workspace_id: int
    period_days: int = 30
    audience: str = "client"
    include_optional: bool = False


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/generate")
def generate_readiness_report(
    req: ReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Dict[str, Any]:
    """Generate a readiness report for a single site."""
    assert_workspace_access(req.workspace_id, current_user)
    if req.audience not in ("executive", "operator", "client"):
        raise HTTPException(status_code=400, detail="audience must be executive | operator | client")
    if req.period_days < 1 or req.period_days > 365:
        raise HTTPException(status_code=400, detail="period_days must be 1–365")

    return generate_report(
        site_url=req.site_url,
        workspace_id=req.workspace_id,
        period_days=req.period_days,
        audience=req.audience,
        include_appendix=req.include_appendix,
        include_optional=req.include_optional,
        db=db,
    )


@router.post("/multi-site")
def generate_portfolio_report(
    req: MultiSiteReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Dict[str, Any]:
    """Portfolio summary across multiple sites."""
    # NOTE: MultiSiteReportRequest carries a single workspace_id (all site_urls
    # belong to that one workspace/tenant) — not a list of workspace_ids — so a
    # single access check is correct here.
    assert_workspace_access(req.workspace_id, current_user)
    if not req.site_urls:
        raise HTTPException(status_code=400, detail="site_urls cannot be empty")
    if len(req.site_urls) > 50:
        raise HTTPException(status_code=400, detail="Maximum 50 sites per portfolio report")
    if req.audience not in ("executive", "operator", "client"):
        raise HTTPException(status_code=400, detail="audience must be executive | operator | client")

    return generate_multi_site_report(
        site_urls=req.site_urls,
        workspace_id=req.workspace_id,
        period_days=req.period_days,
        audience=req.audience,
        db=db,
    )


@router.post("/shareable-link")
def create_shareable_link(req: ShareableLinkRequest) -> Dict[str, Any]:
    """
    Encode a report config into an opaque-looking string.

    NOTE — public sharing is NOT implemented. This endpoint does not create a
    shareable link and the returned value cannot be given to an external client:

      * No viewer page exists. This used to return
        `path="/seo-audit/report/view?c=..."`, but there is no route at that
        path in the frontend, so every "shared" link 404s. `path` is now null
        rather than a dead URL the caller would present as working.
      * Nothing is persisted. There is no share-token row and no report id —
        `encoded` is just the request echoed back as base64. It identifies a
        *query* (workspace + site + window), not a specific saved report.
      * `encoded` is NOT a credential. base64 is encoding, not signing, so it
        is trivially forgeable. It must never be accepted by an unauthenticated
        endpoint: anyone could mint `{"workspace_id": N, ...}` and read another
        tenant's audit data. A real implementation needs a persisted, signed,
        expiring token plus a public viewer route.

    This whole router is mounted with `dependencies=_auth` (see main.py), so
    this endpoint requires an internal staff JWT / API key like every other one.
    """
    config = {
        "site_url": req.site_url,
        "workspace_id": req.workspace_id,
        "period_days": req.period_days,
        "audience": req.audience,
        "include_optional": req.include_optional,
    }
    encoded = base64.urlsafe_b64encode(json.dumps(config).encode()).decode()
    return {
        "encoded": encoded,
        # No viewer page exists yet — do not hand back a URL that 404s.
        "path": None,
        "available": False,
        "detail": "Public report sharing is not implemented yet: no viewer page exists "
                  "and this token is unsigned. Use the PDF/Print export to send a "
                  "report to a client.",
    }


@router.get("/decode-link")
def decode_shareable_link(c: str = Query(..., description="Base64 config from shareable link")) -> Dict[str, Any]:
    """
    Decode a config produced by /shareable-link.

    NOTE — this has no callers. It was written for a "public report view page"
    that does not exist, and it is not public anyway: the router is mounted with
    `dependencies=_auth` (see main.py), so an external client could not reach it.
    Decoding is not authorization — `c` is unsigned and forgeable, so the
    returned workspace_id must never be trusted to grant access to report data.
    """
    try:
        decoded = base64.urlsafe_b64decode(c.encode()).decode()
        config = json.loads(decoded)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid shareable link token")

    required = {"site_url", "workspace_id", "period_days", "audience"}
    if not required.issubset(config.keys()):
        raise HTTPException(status_code=400, detail="Malformed link config")

    return config


@router.get("/history")
def get_report_history(
    site_url: str = Query(...),
    workspace_id: int = Depends(require_workspace_access),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """List past audit sessions for a site so the user can pick a comparison range."""
    from app.models.seo_audit import AuditSession
    from sqlalchemy import desc

    sessions = (
        db.query(AuditSession)
        .filter(
            AuditSession.workspace_id == workspace_id,
            AuditSession.site_url == site_url,
            AuditSession.status == "completed",
        )
        .order_by(desc(AuditSession.completed_at))
        .limit(limit)
        .all()
    )
    return {
        "site_url": site_url,
        "sessions": [
            {
                "id": s.id,
                "score_agent_readiness": s.score_agent_readiness,
                "overall_score": s.overall_score,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
                "critical_count": s.critical_count,
                "high_count": s.high_count,
            }
            for s in sessions
        ],
    }
