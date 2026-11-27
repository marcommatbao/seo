"""seo_intelligence.py — Phase 9 Intelligence API routes.

Endpoints for recommendations, tier progress, queue-state management,
portfolio analysis, and tier definitions.
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import assert_workspace_access, get_current_active_user
from app.models.seo_audit import AuditSession, AuditIssue
from app.services.intelligence_service import (
    TIER_DEFS,
    VALID_STATES,
    compute_recommendations,
    compute_portfolio,
    get_tier_progress,
    update_queue_state,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------

class RecommendationsRequest(BaseModel):
    site_url: str
    workspace_id: int
    session_id: Optional[int] = None


class TierProgressRequest(BaseModel):
    site_url: str
    workspace_id: int
    session_id: Optional[int] = None


class QueueStateBody(BaseModel):
    state: str
    notes: Optional[str] = None


class PortfolioRequest(BaseModel):
    site_urls: List[str]
    workspace_id: int
    period_days: int = 30


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_session_and_issues(
    workspace_id: int,
    site_url: str,
    session_id: Optional[int],
    db: Session,
) -> tuple[Optional[AuditSession], List[AuditIssue]]:
    """Load AuditSession and its issues. Falls back to most recent completed session."""
    audit_session: Optional[AuditSession] = None

    if session_id is not None:
        audit_session = (
            db.query(AuditSession)
            .filter(AuditSession.id == session_id, AuditSession.workspace_id == workspace_id)
            .first()
        )
    else:
        audit_session = (
            db.query(AuditSession)
            .filter(
                AuditSession.workspace_id == workspace_id,
                AuditSession.site_url == site_url,
                AuditSession.status == "completed",
            )
            .order_by(AuditSession.completed_at.desc())
            .first()
        )

    if audit_session is None:
        return None, []

    issues: List[AuditIssue] = (
        db.query(AuditIssue)
        .filter(AuditIssue.session_id == audit_session.id)
        .all()
    )
    return audit_session, issues


# ---------------------------------------------------------------------------
# POST /recommendations
# ---------------------------------------------------------------------------

@router.post("/recommendations")
def get_recommendations(
    body: RecommendationsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Return ranked recommendations for unfixed issues in a given audit session."""
    assert_workspace_access(body.workspace_id, current_user)
    audit_session, issues = _load_session_and_issues(
        workspace_id=body.workspace_id,
        site_url=body.site_url,
        session_id=body.session_id,
        db=db,
    )

    if audit_session is None:
        return {
            "status": "no_data",
            "message": (
                f"No completed audit session found for site_url='{body.site_url}' "
                f"in workspace {body.workspace_id}."
            ),
        }

    score = float(audit_session.score_agent_readiness or 0.0)
    recommendations = compute_recommendations(
        issues=issues,
        workspace_id=body.workspace_id,
        site_url=body.site_url,
        current_score=score,
        db=db,
    )

    return {
        "status": "ok",
        "site_url": body.site_url,
        "session_id": audit_session.id,
        "score": score,
        "recommendations": recommendations,
    }


# ---------------------------------------------------------------------------
# POST /tier-progress
# ---------------------------------------------------------------------------

@router.post("/tier-progress")
def get_tier_progress_endpoint(
    body: TierProgressRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Return tier progress, blockers, and fastest path to the next tier."""
    assert_workspace_access(body.workspace_id, current_user)
    audit_session, issues = _load_session_and_issues(
        workspace_id=body.workspace_id,
        site_url=body.site_url,
        session_id=body.session_id,
        db=db,
    )

    if audit_session is None:
        return {
            "status": "no_data",
            "message": (
                f"No completed audit session found for site_url='{body.site_url}' "
                f"in workspace {body.workspace_id}."
            ),
        }

    score = float(audit_session.score_agent_readiness or 0.0)
    tier_progress = get_tier_progress(
        issues=issues,
        score=score,
        workspace_id=body.workspace_id,
        site_url=body.site_url,
        db=db,
    )

    return {
        "status": "ok",
        "site_url": body.site_url,
        "session_id": audit_session.id,
        **tier_progress,
    }


# ---------------------------------------------------------------------------
# PATCH /issue/{issue_id}/queue-state
# ---------------------------------------------------------------------------

@router.patch("/issue/{issue_id}/queue-state")
def patch_queue_state(
    issue_id: int,
    body: QueueStateBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Update the queue_state field in an AuditIssue's remediation_meta."""
    issue = db.query(AuditIssue).filter(AuditIssue.id == issue_id).first()
    if issue is None:
        raise HTTPException(status_code=404, detail=f"Issue {issue_id} not found.")
    assert_workspace_access(issue.workspace_id, current_user)

    if body.state not in VALID_STATES:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Invalid state '{body.state}'. "
                f"Must be one of: {', '.join(sorted(VALID_STATES))}."
            ),
        )

    success = update_queue_state(
        issue_id=issue_id,
        state=body.state,
        notes=body.notes,
        db=db,
    )
    return {"success": success}


# ---------------------------------------------------------------------------
# POST /portfolio
# ---------------------------------------------------------------------------

@router.post("/portfolio")
def get_portfolio(
    body: PortfolioRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Return cross-site portfolio intelligence for a workspace."""
    assert_workspace_access(body.workspace_id, current_user)
    result = compute_portfolio(
        site_urls=body.site_urls,
        workspace_id=body.workspace_id,
        period_days=body.period_days,
        db=db,
    )
    return result


# ---------------------------------------------------------------------------
# GET /tier-definitions
# ---------------------------------------------------------------------------

@router.get("/tier-definitions")
def get_tier_definitions() -> dict:
    """Return the full tier definition table."""
    return {
        "tiers": [{"tier": k, **v} for k, v in TIER_DEFS.items()]
    }
