"""
Content Health API — Publish → Track → Decay → Refresh loop, surfaced.
=====================================================================
Thin views over content_health_service (DB-only, bounded). Mounted at
/api/v1/content-health.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.article import Article
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.services.content_health_service import (
    compute_workspace_health,
    calculate_article_health,
    MAX_SUMMARY_ARTICLES,
)

router = APIRouter(prefix="/api/v1/content-health", tags=["Content Health Loop"])

_STATUSES = ("healthy", "declining", "at_risk", "critical")


@router.get("/summary")
def health_summary(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Status counts + top articles needing attention (bounded scan)."""
    results = compute_workspace_health(workspace_id, db)
    counts = {s: 0 for s in _STATUSES}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1

    needs = sorted(
        [r for r in results if r["recommended_action"] != "none"],
        key=lambda x: x["health_score"],  # worst first
    )[:10]

    return {
        "workspace_id": workspace_id,
        "total": len(results),
        "scanned_cap": MAX_SUMMARY_ARTICLES,
        "truncated": len(results) >= MAX_SUMMARY_ARTICLES,
        "counts": counts,
        "needs_attention": needs,
    }


@router.get("/articles")
def health_articles(
    workspace_id: int = Depends(require_workspace_access),
    status: str = Query(None, description="healthy|declining|at_risk|critical"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Paginated list of articles with their health scores."""
    results = compute_workspace_health(workspace_id, db)
    if status:
        results = [r for r in results if r["status"] == status]
    results.sort(key=lambda x: x["health_score"])  # worst first
    total = len(results)
    start = (page - 1) * limit
    return {
        "workspace_id": workspace_id,
        "total": total,
        "page": page,
        "limit": limit,
        "items": results[start:start + limit],
    }


@router.get("/article/{article_id}")
def health_article_detail(
    article_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Health breakdown for a single article."""
    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    assert_workspace_access(article.workspace_id, current_user)
    return calculate_article_health(article, db)
