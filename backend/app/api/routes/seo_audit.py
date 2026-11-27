"""
GenSeo AI — SEO Audit API Routes  ★  Module 1 (Full Audit)
=============================================================
Endpoints for site-wide SEO audit:
  - Start audit (background task)
  - Poll progress
  - Get results (issues, pages, history)
  - Compare audits over time
  - Mark issues as fixed
  - Schedule automated audits
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from math import ceil
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import case, desc, func
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.database import SessionLocal
from app.models.seo_audit import AuditSession, AuditPageResult, AuditIssue, AuditSchedule
from app.middleware.auth_middleware import (
    assert_workspace_access, get_current_active_user, require_admin, require_editor, require_workspace_access,
)
from app.schemas.seo_audit import (
    AuditStartRequest,
    AuditSessionResponse,
    AuditSessionSummary,
    AuditPageResultResponse,
    AuditIssueResponse,
    AuditIssueGrouped,
    AuditScheduleRequest,
    AuditScheduleResponse,
    AuditComparisonResponse,
    AuditDashboardResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _verify_session_workspace(session: AuditSession, current_user: User) -> None:
    """Raise 403 unless current_user has access to this session's real workspace.
    Always enforced from the session's own workspace_id — not a client-supplied
    query param, which could simply be omitted to bypass the check."""
    assert_workspace_access(session.workspace_id, current_user)


def _verify_issue_workspace(session: AuditSession, current_user: User) -> None:
    """Raise 403 unless current_user has access to this issue's session workspace."""
    assert_workspace_access(session.workspace_id, current_user)


# ══════════════════════════════════════════════════════════════════
#  START AUDIT (background task)
# ══════════════════════════════════════════════════════════════════

@router.post("/start")
async def start_audit(
    request: AuditStartRequest,
    background_tasks: BackgroundTasks,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """
    Start a new SEO audit — runs in background.
    Returns session_id to poll progress.
    """
    from app.services.plan_limits import check_crawl_pages
    check_crawl_pages(db, workspace_id, request.crawl_limit)
    from app.core.rate_limiter import enforce_account_quota
    enforce_account_quota("audit_start", limit=20, window_seconds=3600)
    # Create new session
    session = AuditSession(
        workspace_id=workspace_id,
        site_url=request.site_url,
        crawl_limit=request.crawl_limit,
        crawl_scope=request.crawl_scope.value if hasattr(request.crawl_scope, 'value') else request.crawl_scope,
        custom_urls=request.custom_urls,
        check_speed=request.check_speed,
        check_links=request.check_links,
        status="pending",
        trigger="manual",
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    session_id = session.id

    # Run crawler in background
    background_tasks.add_task(
        _run_audit_background,
        session_id=session_id,
        workspace_id=workspace_id,
        site_url=request.site_url,
        crawl_limit=request.crawl_limit,
        check_speed=request.check_speed,
        check_links=request.check_links,
    )

    return {
        "session_id": session_id,
        "status": "pending",
        "message": "Audit đang chạy nền. Poll /status/{session_id} để theo dõi tiến độ.",
    }


async def _run_audit_background(
    session_id: int,
    workspace_id: int,
    site_url: str,
    crawl_limit: int,
    check_speed: bool,
    check_links: bool,
):
    """Background task that runs the crawler."""
    db = SessionLocal()
    try:
        from app.services.seo_audit_crawler import SEOAuditCrawler

        crawler = SEOAuditCrawler(
            session_id=session_id,
            workspace_id=workspace_id,
            site_url=site_url,
            crawl_limit=crawl_limit,
            check_speed=check_speed,
            check_links=check_links,
            db=db,
        )
        await crawler.run()
    except Exception as e:
        logger.error("Audit background task failed: %s", e, exc_info=True)
        try:
            session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
            if session:
                session.status = "failed"
                db.commit()
        except Exception:
            pass
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════
#  POLL PROGRESS
# ══════════════════════════════════════════════════════════════════

@router.get("/status/{session_id}")
async def get_audit_status(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Poll audit progress — frontend calls every 3 seconds."""
    session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Audit session not found")
    _verify_session_workspace(session, current_user)

    return {
        "session_id": session_id,
        "status": session.status,
        "progress": session.progress or 0,
        "pages_crawled": session.pages_crawled or 0,
        "total_pages": session.total_pages or 0,
        "overall_score": session.overall_score,
        "message": _progress_message(session.progress or 0, session.pages_crawled or 0),
    }


def _progress_message(progress: int, pages: int) -> str:
    if progress < 10:
        return "Đang thu thập danh sách URLs từ GSC và Sitemap..."
    if progress < 30:
        return f"Đang crawl trang... ({pages} trang đã kiểm tra)"
    if progress < 60:
        return f"Đang phân tích on-page SEO... ({pages} trang)"
    if progress < 80:
        return f"Đang kiểm tra links và tốc độ... ({pages} trang)"
    if progress < 100:
        return "Đang tổng hợp kết quả và tính điểm..."
    return "Hoàn thành!"


# ══════════════════════════════════════════════════════════════════
#  GET RESULTS
# ══════════════════════════════════════════════════════════════════

@router.get("/results/{session_id}")
async def get_audit_results(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None, description="onpage / technical / speed / links"),
    severity: Optional[str] = Query(None, description="critical / high / medium / low"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get full audit results with filtered issues."""
    session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Audit session not found")
    _verify_session_workspace(session, current_user)

    # Build issues query
    query = db.query(AuditIssue).filter(AuditIssue.session_id == session_id)
    if category:
        query = query.filter(AuditIssue.category == category)
    if severity:
        query = query.filter(AuditIssue.severity == severity)

    # Sort by severity priority
    severity_order = case(
        (AuditIssue.severity == "critical", 1),
        (AuditIssue.severity == "high", 2),
        (AuditIssue.severity == "medium", 3),
        (AuditIssue.severity == "low", 4),
        else_=5,
    )
    query = query.order_by(severity_order, AuditIssue.id)

    total = query.count()
    issues = query.offset((page - 1) * per_page).limit(per_page).all()

    # Get score change vs previous audit
    score_change = _get_score_change(db, session)

    return {
        "session": {
            "id": session.id,
            "site_url": session.site_url,
            "status": session.status,
            "progress": session.progress or 0,
            "overall_score": session.overall_score,
            "score_onpage": session.score_onpage,
            "score_technical": session.score_technical,
            "score_links": session.score_links,
            "score_speed": session.score_speed,
            "critical_count": session.critical_count or 0,
            "high_count": session.high_count or 0,
            "medium_count": session.medium_count or 0,
            "low_count": session.low_count or 0,
            "pages_crawled": session.pages_crawled or 0,
            "total_pages": session.total_pages or 0,
            "started_at": session.started_at,
            "completed_at": session.completed_at,
            "created_at": session.created_at,
            "score_change": score_change,
            "score_agent_readiness": getattr(session, "score_agent_readiness", None),
        },
        "issues": [
            {
                "id": i.id,
                "category": i.category,
                "issue_type": i.issue_type,
                "severity": i.severity,
                "title": i.title,
                "description": i.description,
                "fix_guide": i.fix_guide,
                "affected_url": i.affected_url,
                "affected_value": i.affected_value,
                "is_fixed": i.is_fixed,
                "fixed_at": i.fixed_at,
                # ── remediation metadata (null for non-agent-readiness issues) ──
                "fix_availability": getattr(i, "fix_availability", None),
                "fix_owner": getattr(i, "fix_owner", None),
                "fix_route": getattr(i, "fix_route", None),
                "fix_mode": getattr(i, "fix_mode", None),
                "next_action_cta": getattr(i, "next_action_cta", None),
                "priority_tier": getattr(i, "priority_tier", None),
                "why_it_matters": getattr(i, "why_it_matters", None),
                "generator_key": getattr(i, "generator_key", None),
                "remediation_meta": getattr(i, "remediation_meta", None),
            }
            for i in issues
        ],
        "pagination": {
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": ceil(total / per_page) if total > 0 else 0,
        },
    }


# ══════════════════════════════════════════════════════════════════
#  GET ISSUES GROUPED BY TYPE
# ══════════════════════════════════════════════════════════════════

@router.get("/results/{session_id}/grouped")
async def get_issues_grouped(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get issues grouped by type — for the main audit overview UI."""
    session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if session:
        _verify_session_workspace(session, current_user)
    query = db.query(AuditIssue).filter(
        AuditIssue.session_id == session_id,
        AuditIssue.is_fixed == False,
    )
    if category:
        query = query.filter(AuditIssue.category == category)

    issues = query.all()

    # Group by issue_type
    groups: dict[str, dict] = {}
    for issue in issues:
        itype = issue.issue_type
        if itype not in groups:
            groups[itype] = {
                "issue_type": itype,
                "title": issue.title,
                "severity": issue.severity,
                "category": issue.category,
                "fix_guide": issue.fix_guide,
                "count": 0,
                "affected_urls": [],
            }
        groups[itype]["count"] += 1
        if issue.affected_url and issue.affected_url not in groups[itype]["affected_urls"]:
            groups[itype]["affected_urls"].append(issue.affected_url)

    # Sort by severity, then by count
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    result = sorted(
        groups.values(),
        key=lambda g: (severity_order.get(g["severity"], 9), -g["count"]),
    )

    return {"grouped_issues": result, "total_types": len(result)}


# ══════════════════════════════════════════════════════════════════
#  GET PAGE RESULTS
# ══════════════════════════════════════════════════════════════════

@router.get("/results/{session_id}/pages")
async def get_page_results(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    sort_by: str = Query("score", description="score / url / status / clicks / impressions / position / inlinks / word_count"),
    order: str = Query("asc", description="asc / desc"),
    page_type: Optional[str] = Query(None),
    link_health: Optional[str] = Query(None, description="orphan / weak / good / pillar"),
    min_clicks: Optional[int] = Query(None, ge=0),
    position_range: Optional[str] = Query(None, description="top3 / page1 / page2 / outside20"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get per-page audit results — sortable and filterable with URL Health Map."""
    session_obj = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if session_obj:
        _verify_session_workspace(session_obj, current_user)
    query = db.query(AuditPageResult).filter(AuditPageResult.session_id == session_id)

    if page_type:
        query = query.filter(AuditPageResult.page_type == page_type)
    if link_health:
        query = query.filter(AuditPageResult.link_health == link_health)
    if min_clicks is not None:
        query = query.filter(AuditPageResult.gsc_clicks >= min_clicks)
    if position_range:
        if position_range == "top3":
            query = query.filter(AuditPageResult.gsc_position > 0, AuditPageResult.gsc_position <= 3)
        elif position_range == "page1":
            query = query.filter(AuditPageResult.gsc_position > 0, AuditPageResult.gsc_position <= 10)
        elif position_range == "page2":
            query = query.filter(AuditPageResult.gsc_position > 10, AuditPageResult.gsc_position <= 20)
        elif position_range == "outside20":
            query = query.filter(AuditPageResult.gsc_position > 20)

    # Sorting — extended columns
    sort_map = {
        "score": AuditPageResult.page_score,
        "status": AuditPageResult.http_status,
        "clicks": AuditPageResult.gsc_clicks,
        "impressions": AuditPageResult.gsc_impressions,
        "position": AuditPageResult.gsc_position,
        "inlinks": AuditPageResult.inlinks_count,
        "word_count": AuditPageResult.word_count,
        "url": AuditPageResult.url,
    }
    col = sort_map.get(sort_by, AuditPageResult.page_score)
    query = query.order_by(col.asc() if order == "asc" else col.desc())

    total = query.count()
    pages_list = query.offset((page - 1) * per_page).limit(per_page).all()

    # Link Health summary for this session
    health_counts = {}
    health_query = (
        db.query(AuditPageResult.link_health, func.count(AuditPageResult.id))
        .filter(AuditPageResult.session_id == session_id)
        .group_by(AuditPageResult.link_health)
        .all()
    )
    for h, c in health_query:
        health_counts[h or "unknown"] = c

    return {
        "pages": [
            {
                "id": p.id,
                "url": p.url,
                "page_type": p.page_type,
                "http_status": p.http_status,
                "page_score": p.page_score,
                "score_onpage": p.score_onpage,
                "score_technical": p.score_technical,
                "score_links": p.score_links,
                "title": p.title,
                "title_length": p.title_length,
                "meta_desc_length": p.meta_desc_length,
                "h1_count": p.h1_count,
                "word_count": p.word_count,
                "has_canonical": p.has_canonical,
                "has_schema": p.has_schema,
                "image_count": p.image_count,
                "images_missing_alt": p.images_missing_alt,
                "internal_links_count": p.internal_links_count,
                "inlinks_count": getattr(p, "inlinks_count", 0) or 0,
                "broken_links_count": p.broken_links_count,
                "page_size_kb": p.page_size_kb,
                "gsc_clicks": getattr(p, "gsc_clicks", 0) or 0,
                "gsc_impressions": getattr(p, "gsc_impressions", 0) or 0,
                "gsc_position": getattr(p, "gsc_position", 0) or 0,
                "gsc_ctr": getattr(p, "gsc_ctr", 0) or 0,
                "link_health": getattr(p, "link_health", "unknown") or "unknown",
            }
            for p in pages_list
        ],
        "link_health_summary": health_counts,
        "pagination": {
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": ceil(total / per_page) if total > 0 else 0,
        },
    }


# ══════════════════════════════════════════════════════════════════
#  AUDIT HISTORY
# ══════════════════════════════════════════════════════════════════

@router.get("/history")
async def get_audit_history(
    workspace_id: int = Depends(require_workspace_access),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Get audit history for comparison over time."""
    sessions = (
        db.query(AuditSession)
        .filter(AuditSession.workspace_id == workspace_id)
        .order_by(desc(AuditSession.created_at))
        .limit(limit)
        .all()
    )

    history = []
    for i, s in enumerate(sessions):
        score_change = None
        if i + 1 < len(sessions) and s.overall_score is not None:
            prev = sessions[i + 1]
            if prev.overall_score is not None:
                score_change = round(s.overall_score - prev.overall_score, 1)

        history.append({
            "id": s.id,
            "site_url": s.site_url,
            "status": s.status,
            "overall_score": s.overall_score,
            "score_onpage": s.score_onpage,
            "score_technical": s.score_technical,
            "score_links": s.score_links,
            "score_speed": s.score_speed,
            "critical_count": s.critical_count or 0,
            "high_count": s.high_count or 0,
            "pages_crawled": s.pages_crawled or 0,
            "created_at": s.created_at,
            "completed_at": s.completed_at,
            "score_change": score_change,
        })

    return {"history": history, "total": len(history)}


# ══════════════════════════════════════════════════════════════════
#  COMPARE TWO AUDITS
# ══════════════════════════════════════════════════════════════════

@router.get("/compare")
async def compare_audits(
    current_id: int = Query(...),
    previous_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Compare two audit sessions side by side."""
    current = db.query(AuditSession).filter(AuditSession.id == current_id).first()
    previous = db.query(AuditSession).filter(AuditSession.id == previous_id).first()

    if not current:
        raise HTTPException(status_code=404, detail="Current session not found")
    if not previous:
        raise HTTPException(status_code=404, detail="Previous session not found")
    # both sessions must belong to a workspace the caller can access — not
    # just one, otherwise a caller could pair their own session against
    # another tenant's to read its scores/issue-diff.
    _verify_session_workspace(current, current_user)
    _verify_session_workspace(previous, current_user)

    def delta(a, b):
        if a is not None and b is not None:
            return round(a - b, 1)
        return None

    # Count issues fixed since previous
    prev_issue_types = set(
        (i.issue_type, i.affected_url)
        for i in db.query(AuditIssue).filter(AuditIssue.session_id == previous_id).all()
    )
    curr_issue_types = set(
        (i.issue_type, i.affected_url)
        for i in db.query(AuditIssue).filter(AuditIssue.session_id == current_id).all()
    )

    issues_fixed = len(prev_issue_types - curr_issue_types)
    new_issues = len(curr_issue_types - prev_issue_types)

    return {
        "current": _session_to_dict(current),
        "previous": _session_to_dict(previous),
        "deltas": {
            "overall_score": delta(current.overall_score, previous.overall_score),
            "score_onpage": delta(current.score_onpage, previous.score_onpage),
            "score_technical": delta(current.score_technical, previous.score_technical),
            "score_links": delta(current.score_links, previous.score_links),
            "score_speed": delta(current.score_speed, previous.score_speed),
            "critical_count": (current.critical_count or 0) - (previous.critical_count or 0),
            "high_count": (current.high_count or 0) - (previous.high_count or 0),
        },
        "issues_fixed": issues_fixed,
        "new_issues": new_issues,
    }


@router.get("/compare/{session_id}")
async def compare_with_previous(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Compare one audit against the previous audit of the same workspace.

    The "So sánh" button only knows the session it is looking at, so it was
    calling this path while only GET /compare?current_id=&previous_id= existed
    — a 404 that the UI turned into an empty comparison panel. Resolving the
    previous session here keeps that one-id call working.
    """
    current = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if not current:
        raise HTTPException(status_code=404, detail="Audit session không tồn tại")
    _verify_session_workspace(current, current_user)

    previous = (
        db.query(AuditSession)
        .filter(
            AuditSession.workspace_id == current.workspace_id,
            AuditSession.id != current.id,
            AuditSession.created_at <= current.created_at,
        )
        .order_by(AuditSession.created_at.desc())
        .first()
    )
    if not previous:
        # First audit for this site — report that honestly instead of 404ing,
        # so the panel can say "chưa có lần quét trước để so sánh".
        return {
            "current": _session_to_dict(current),
            "previous": None,
            "deltas": {},
            "issues_fixed": 0,
            "new_issues": 0,
        }

    return await compare_audits(
        current_id=current.id, previous_id=previous.id,
        db=db, current_user=current_user,
    )


# ══════════════════════════════════════════════════════════════════
#  MARK ISSUE FIXED
# ══════════════════════════════════════════════════════════════════

@router.patch("/issues/{issue_id}/fix")
async def mark_issue_fixed(
    issue_id: int,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Mark an issue as fixed."""
    issue = db.query(AuditIssue).filter(AuditIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found")
    session = db.query(AuditSession).filter(AuditSession.id == issue.session_id).first()
    if session:
        _verify_issue_workspace(session, current_user)

    issue.is_fixed = True
    issue.fixed_at = datetime.now(timezone.utc)
    db.commit()

    return {"success": True, "issue_id": issue_id, "is_fixed": True}


@router.patch("/issues/{issue_id}/unfix")
async def unmark_issue_fixed(
    issue_id: int,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Unmark an issue as fixed (reopen)."""
    issue = db.query(AuditIssue).filter(AuditIssue.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found")
    session = db.query(AuditSession).filter(AuditSession.id == issue.session_id).first()
    if session:
        _verify_issue_workspace(session, current_user)

    issue.is_fixed = False
    issue.fixed_at = None
    db.commit()

    return {"success": True, "issue_id": issue_id, "is_fixed": False}


# ══════════════════════════════════════════════════════════════════
#  DASHBOARD OVERVIEW
# ══════════════════════════════════════════════════════════════════

@router.get("/dashboard")
async def get_audit_dashboard(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Get aggregated data for the SEO Audit dashboard."""
    # Latest completed session
    latest = (
        db.query(AuditSession)
        .filter(
            AuditSession.workspace_id == workspace_id,
            AuditSession.status == "completed",
        )
        .order_by(desc(AuditSession.created_at))
        .first()
    )

    if not latest:
        return {
            "latest_session": None,
            "history": [],
            "top_issues": [],
            "worst_pages": [],
            "schedule": None,
            "comparison": None,
        }

    # History (last 10)
    history = (
        db.query(AuditSession)
        .filter(AuditSession.workspace_id == workspace_id)
        .order_by(desc(AuditSession.created_at))
        .limit(10)
        .all()
    )

    # Top issues (grouped)
    issues = (
        db.query(AuditIssue)
        .filter(AuditIssue.session_id == latest.id, AuditIssue.is_fixed == False)
        .all()
    )
    from app.services.seo_audit_issues import IssueDetector
    issue_dicts = [
        {"issue_type": i.issue_type, "title": i.title, "severity": i.severity,
         "category": i.category, "fix_guide": i.fix_guide, "affected_url": i.affected_url}
        for i in issues
    ]
    top_issues = IssueDetector.group_issues_by_type(issue_dicts)[:10]

    # Worst pages (lowest score)
    worst_pages = (
        db.query(AuditPageResult)
        .filter(AuditPageResult.session_id == latest.id)
        .order_by(AuditPageResult.page_score.asc())
        .limit(10)
        .all()
    )

    # Schedule
    schedule = (
        db.query(AuditSchedule)
        .filter(AuditSchedule.workspace_id == workspace_id)
        .first()
    )

    # Score change vs previous
    score_change = _get_score_change(db, latest)

    return {
        "latest_session": {
            **_session_to_dict(latest),
            "score_change": score_change,
        },
        "history": [
            {
                "id": s.id,
                "overall_score": s.overall_score,
                "created_at": s.created_at,
                "pages_crawled": s.pages_crawled or 0,
                "critical_count": s.critical_count or 0,
            }
            for s in history
        ],
        "top_issues": top_issues,
        "worst_pages": [
            {
                "id": p.id,
                "url": p.url,
                "page_score": p.page_score,
                "page_type": p.page_type,
                "http_status": p.http_status,
                "title": p.title,
                "h1_count": p.h1_count,
                "word_count": p.word_count,
                "broken_links_count": p.broken_links_count,
            }
            for p in worst_pages
        ],
        "schedule": {
            "id": schedule.id,
            "frequency": schedule.frequency,
            "day_of_week": schedule.day_of_week,
            "hour": schedule.hour,
            "is_active": schedule.is_active,
            "last_run_at": schedule.last_run_at,
            "next_run_at": schedule.next_run_at,
        } if schedule else None,
    }


# ══════════════════════════════════════════════════════════════════
#  SCHEDULE MANAGEMENT
# ══════════════════════════════════════════════════════════════════

@router.post("/schedule")
async def create_or_update_schedule(
    request: AuditScheduleRequest,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Create or update audit schedule."""
    from app.services.audit_scheduler import calc_next_run
    from app.config import get_settings
    _s = get_settings()
    # Scheduled crawls run in a shared job: bound each one and the number a
    # workspace may have, so one tenant cannot monopolise it.
    max_pages = int(getattr(_s, "MAX_SCHEDULED_CRAWL_PAGES", 0) or 0)
    if max_pages > 0 and request.crawl_limit > max_pages:
        raise HTTPException(status_code=400, detail=f"crawl_limit cho lịch tự động tối đa {max_pages} trang")
    from app.services.plan_limits import check_crawl_pages
    check_crawl_pages(db, workspace_id, request.crawl_limit)
    next_run = calc_next_run(request.day_of_week, request.hour)

    existing = (
        db.query(AuditSchedule)
        .filter(
            AuditSchedule.workspace_id == workspace_id,
            AuditSchedule.site_url == request.site_url,
        )
        .first()
    )

    day_labels = {
        "monday": "Hai", "tuesday": "Ba", "wednesday": "Tư",
        "thursday": "Năm", "friday": "Sáu", "saturday": "Bảy", "sunday": "CN",
    }

    if existing:
        existing.frequency = request.frequency.value if hasattr(request.frequency, 'value') else request.frequency
        existing.day_of_week = request.day_of_week
        existing.hour = request.hour
        existing.crawl_limit = request.crawl_limit
        existing.check_speed = request.check_speed
        existing.check_links = request.check_links
        existing.is_active = request.is_active
        existing.next_run_at = next_run
        db.commit()
        db.refresh(existing)
        return {
            "success": True, "schedule_id": existing.id, "action": "updated",
            "next_run_at": next_run.isoformat(),
            "message": f"Audit tự động mỗi Thứ {day_labels.get(request.day_of_week, '?')} lúc {request.hour}:00",
        }
    else:
        # SaaS Phase 4: hạn mức lịch audit theo gói của khách (402 khi vượt)
        from app.services.plan_limits import check_or_raise as _plan_check
        from app.models.workspace import Workspace
        _acc = db.query(Workspace.account_id).filter(Workspace.id == workspace_id).scalar() or 1
        _plan_check(db, _acc, "audit_schedules")
        max_sched = int(getattr(_s, "MAX_AUDIT_SCHEDULES_PER_WORKSPACE", 0) or 0)
        if max_sched > 0 and db.query(AuditSchedule).filter(
            AuditSchedule.workspace_id == workspace_id,
        ).count() >= max_sched:
            raise HTTPException(status_code=400, detail=f"Mỗi workspace tối đa {max_sched} lịch audit")
        schedule = AuditSchedule(
            workspace_id=workspace_id,
            site_url=request.site_url,
            frequency=request.frequency.value if hasattr(request.frequency, 'value') else request.frequency,
            day_of_week=request.day_of_week,
            hour=request.hour,
            crawl_limit=request.crawl_limit,
            check_speed=request.check_speed,
            check_links=request.check_links,
            is_active=request.is_active,
            next_run_at=next_run,
        )
        db.add(schedule)
        db.commit()
        db.refresh(schedule)
        return {
            "success": True, "schedule_id": schedule.id, "action": "created",
            "next_run_at": next_run.isoformat(),
            "message": f"Audit tự động mỗi Thứ {day_labels.get(request.day_of_week, '?')} lúc {request.hour}:00",
        }


@router.delete("/schedule/{schedule_id}")
async def delete_schedule(
    schedule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete an audit schedule."""
    schedule = db.query(AuditSchedule).filter(AuditSchedule.id == schedule_id).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    # Always enforced from the schedule's own workspace_id — an optional
    # query param could simply be omitted to bypass the check.
    assert_workspace_access(schedule.workspace_id, current_user)

    db.delete(schedule)
    db.commit()
    return {"success": True}


# ══════════════════════════════════════════════════════════════════
#  ISSUE TYPES REFERENCE
# ══════════════════════════════════════════════════════════════════

@router.get("/issue-types")
async def get_issue_types():
    """Get all known issue types with metadata (for documentation / admin)."""
    from app.services.seo_audit_issues import IssueDetector
    return {"issue_types": IssueDetector.get_all_issue_types()}


# ══════════════════════════════════════════════════════════════════
#  EXPORT: CSV + PDF
# ══════════════════════════════════════════════════════════════════

@router.get("/export/{session_id}/csv")
async def export_csv(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Download all issues as CSV file."""
    session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    _verify_session_workspace(session, current_user)

    issues = (
        db.query(AuditIssue)
        .filter(AuditIssue.session_id == session_id)
        .order_by(AuditIssue.severity)
        .all()
    )

    from app.services.audit_export import AuditExporter
    exporter = AuditExporter()
    csv_bytes = exporter.export_csv(session, issues)

    site_clean = (session.site_url or "site").replace("https://", "").replace("http://", "").replace("/", "_")[:30]
    created_str = session.created_at.strftime("%Y%m%d") if session.created_at else "export"
    filename = f"seo-audit-{site_clean}-{created_str}.csv"

    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8-sig",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/{session_id}/pdf")
async def export_pdf(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Download professional PDF audit report."""
    session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    _verify_session_workspace(session, current_user)

    issues = (
        db.query(AuditIssue)
        .filter(AuditIssue.session_id == session_id, AuditIssue.is_fixed == False)
        .order_by(AuditIssue.severity)
        .all()
    )

    from app.services.audit_export import AuditExporter
    exporter = AuditExporter()
    pdf_bytes = exporter.export_pdf(
        session=session,
        issues=issues,
        site_url=session.site_url,
    )

    created_str = session.created_at.strftime("%Y%m%d") if session.created_at else "report"
    filename = f"seo-audit-report-{created_str}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ══════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════

def _session_to_dict(s: AuditSession) -> dict:
    return {
        "id": s.id,
        "workspace_id": s.workspace_id,
        "site_url": s.site_url,
        "status": s.status,
        "trigger": s.trigger,
        "progress": s.progress or 0,
        "overall_score": s.overall_score,
        "score_onpage": s.score_onpage,
        "score_technical": s.score_technical,
        "score_links": s.score_links,
        "score_speed": s.score_speed,
        "critical_count": s.critical_count or 0,
        "high_count": s.high_count or 0,
        "medium_count": s.medium_count or 0,
        "low_count": s.low_count or 0,
        "pages_crawled": s.pages_crawled or 0,
        "total_pages": s.total_pages or 0,
        "started_at": s.started_at,
        "completed_at": s.completed_at,
        "created_at": s.created_at,
    }


def _get_score_change(db: Session, current: AuditSession) -> Optional[float]:
    """Get score delta vs the previous completed audit for the same site."""
    if current.overall_score is None:
        return None

    previous = (
        db.query(AuditSession)
        .filter(
            AuditSession.workspace_id == current.workspace_id,
            AuditSession.site_url == current.site_url,
            AuditSession.status == "completed",
            AuditSession.id != current.id,
            AuditSession.created_at < current.created_at,
        )
        .order_by(desc(AuditSession.created_at))
        .first()
    )

    if previous and previous.overall_score is not None:
        return round(current.overall_score - previous.overall_score, 1)
    return None


# ═══════════════════════════════════════════════════════════════════
#  AI FIX SUGGESTION (Gemini)
# ═══════════════════════════════════════════════════════════════════

from pydantic import BaseModel as _BM


class AIFixRequest(_BM):
    issue_type: str
    affected_url: str = ""
    current_title: str = ""
    current_meta_desc: str = ""
    word_count: int = 0
    h1_text: str = ""


@router.post("/ai-fix")
async def ai_fix_suggestion(req: AIFixRequest):
    """Generate AI-powered fix suggestion using Gemini."""
    from app.config import get_settings
    settings = get_settings()

    if not settings.GEMINI_API_KEY:
        raise HTTPException(400, "GEMINI_API_KEY chưa được cấu hình")

    # Build context-aware prompt
    context_lines = [f"- Issue: {req.issue_type}"]
    if req.affected_url:
        context_lines.append(f"- URL: {req.affected_url}")
    if req.current_title:
        context_lines.append(f"- Title hiện tại: \"{req.current_title}\"")
    if req.current_meta_desc:
        context_lines.append(f"- Meta description hiện tại: \"{req.current_meta_desc}\"")
    if req.h1_text:
        context_lines.append(f"- H1 hiện tại: \"{req.h1_text}\"")
    if req.word_count > 0:
        context_lines.append(f"- Số từ: {req.word_count}")

    context = "\n".join(context_lines)

    prompt = f"""Bạn là SEO Specialist chuyên nghiệp. Phân tích vấn đề SEO sau và đưa ra giải pháp CỤ THỂ.

THÔNG TIN TRANG:
{context}

QUY TẮC QUAN TRỌNG:
1. CHỈ đưa giải pháp kỹ thuật chính xác, KHÔNG bịa thông tin
2. Nếu có title/meta desc hiện tại → đề xuất phiên bản cải thiện cụ thể
3. Giải pháp phải thực tế, áp dụng được ngay
4. Viết bằng tiếng Việt, ngắn gọn, rõ ràng
5. Nếu thiếu thông tin → nói rõ cần kiểm tra thêm gì
6. Format: 2-4 bước cụ thể, mỗi bước 1 dòng

TRẢ LỜI GIẢI PHÁP (text thuần, KHÔNG JSON):"""

    # Slice 3: enforced-policy guardrails for SEO Audit (additive, kill-switch aware)
    try:
        from app.services.policy_adapter_service import get_guardrails_block
        _gb = get_guardrails_block("seo_audit")
        if _gb:
            prompt = f"{prompt}\n\n{_gb}"
    except Exception:
        pass

    try:
        from google import genai

        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=2048,
            ),
        )
        suggestion = (response.text or "").strip()
        if not suggestion:
            suggestion = "Không thể tạo gợi ý. Vui lòng thử lại."

        return {"ai_suggestion": suggestion}

    except Exception as e:
        logger.error("AI fix suggestion failed: %s", e)
        raise HTTPException(500, f"AI suggestion error: {str(e)}")


# ══════════════════════════════════════════════════════════════════
#  CORE WEB VITALS (PSI API)
# ══════════════════════════════════════════════════════════════════

@router.post("/cwv")
async def get_core_web_vitals(
    url: str = Query(..., description="URL to analyze"),
    strategy: str = Query("mobile", description="mobile or desktop"),
):
    """
    [Legacy] Sync CWV fetch. PSI can take 60-180s which exceeds the
    30s Next.js rewrite proxy timeout — prefer /cwv/start + /cwv/result.
    Kept for backwards compat.
    """
    try:
        from app.services.cwv_service import fetch_cwv
        result = await fetch_cwv(url, strategy)
        return {"success": True, **result}
    except Exception as e:
        logger.error("CWV fetch failed: %s", e)
        raise HTTPException(500, f"CWV analysis failed: {str(e)}")


# ── Async CWV job pattern (avoids proxy 30s timeout) ─────────────────
@router.post("/cwv/start")
async def start_cwv_job(
    url: str = Query(..., description="URL to analyze"),
    strategy: str = Query("mobile", description="mobile or desktop"),
):
    """Start background CWV job. Returns job_id — poll /cwv/result/{job_id}."""
    import asyncio
    import json
    import uuid
    from app.infrastructure import get_redis
    from app.services.cwv_service import fetch_cwv

    from app.core.credentials import cache_scope
    job_id = str(uuid.uuid4())
    owner = cache_scope()  # SaaS Phase 6 (R6): chỉ khách tạo job mới đọc được kết quả
    r = get_redis()
    r.setex(
        f"cwv_job:{job_id}",
        3600,
        json.dumps({"status": "running", "url": url, "strategy": strategy, "owner": owner}),
    )

    async def _run():
        try:
            result = await fetch_cwv(url, strategy)
            get_redis().setex(
                f"cwv_job:{job_id}",
                3600,
                json.dumps({"status": "done", "result": result, "owner": owner}),
            )
        except Exception as e:
            logger.error("CWV async job failed: %s", e)
            get_redis().setex(
                f"cwv_job:{job_id}",
                3600,
                json.dumps({"status": "error", "error": str(e), "owner": owner}),
            )

    asyncio.create_task(_run())
    return {"job_id": job_id, "status": "running"}


@router.get("/cwv/result/{job_id}")
async def get_cwv_job_result(job_id: str):
    """Poll CWV job state. Returns {status: running|done|error, result?, error?}."""
    import json
    from app.infrastructure import get_redis
    raw = get_redis().get(f"cwv_job:{job_id}")
    if not raw:
        raise HTTPException(404, "Job not found or expired")
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode()
    from app.core.credentials import cache_scope
    data = json.loads(raw)
    if data.pop("owner", cache_scope()) != cache_scope():
        raise HTTPException(404, "Job not found or expired")  # job của khách khác: không lộ là có
    return data


class CWVAIAnalysisRequest(_BM):
    url: str
    strategy: str
    score: int
    metrics: dict
    opportunities: list
    diagnostics: list


@router.post("/cwv/ai-analyze")
async def ai_analyze_cwv(req: CWVAIAnalysisRequest):
    """Generate AI-powered Core Web Vitals analysis using Gemini."""
    from app.config import get_settings
    settings = get_settings()

    if not settings.GEMINI_API_KEY:
        raise HTTPException(400, "GEMINI_API_KEY chưa được cấu hình")

    import json
    
    # Send top 7 opportunities/diagnostics with descriptions to maximize context while keeping response fast
    ops_summary = [{"title": o.get("title", ""), "savings_ms": o.get("savings_ms", 0), "description": o.get("description", "")} for o in req.opportunities[:7]]
    diag_summary = [{"title": d.get("title", ""), "score": d.get("score", 0), "description": d.get("description", "")} for d in req.diagnostics[:7]]

    prompt = f"""Bạn là Chuyên gia Tối ưu Hiệu suất Website (Web Performance Expert).
Hãy phân tích dữ liệu Core Web Vitals (Google PageSpeed) sau và đưa ra chẩn đoán bằng tiếng Việt.

THÔNG TIN TRANG:
- URL: {req.url}
- Nền tảng: {req.strategy.upper()}
- Điểm tổng quan (0-100): {req.score}

CHỈ SỐ METRICS:
{json.dumps(req.metrics, indent=2, ensure_ascii=False)}

CƠ HỘI CẢI THIỆN (Opportunities):
{json.dumps(ops_summary, indent=2, ensure_ascii=False)}

CHẨN ĐOÁN (Diagnostics):
{json.dumps(diag_summary, indent=2, ensure_ascii=False)}

YÊU CẦU ĐẦU RA (Trả về định dạng JSON thuần hợp lệ, KHÔNG bọc trong markdown code block):
{{
    "overall_diagnosis": "Nhận xét tổng quan ngắn gọn (1-2 câu) về hiệu suất.",
    "priority_actions": [
        {{
            "title": "Tiêu đề hành động",
            "impact": "high / medium / low",
            "estimated_improvement": "Vd: Cải thiện ~0.5s LCP",
            "step_by_step": [
                "Bước 1 cụ thể",
                "Bước 2 cụ thể"
            ]
        }}
    ],
    "metric_analysis": [
        {{
            "metric": "LCP / FCP / CLS...",
            "status": "poor / needs_improvement / good",
            "issue": "Vấn đề kỹ thuật gây ra (ngắn gọn)",
            "how_to_fix": "Cách xử lý"
        }}
    ],
    "wordpress_tips": [
        "Tip cấu hình WordPress cụ thể (nếu dễ đoán là WordPress), nếu không có thể để trống."
    ]
}}
LƯU Ý QUAN TRỌNG: 
1. Trả về đúng cấu trúc JSON trên. KHÔNG có mã `json` hoặc text thừa.
2. Các bước xử lý phải CHUYÊN SÂU và CỤ THỂ, ví dụ: 'Cài plugin WP Rocket hoặc LiteSpeed Cache', 'Thêm thẻ rel=preload cho ảnh banner', 'Defer JS không quan trọng'.
"""

    try:
        from google import genai
        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=5120,
            ),
        )
        
        text = (response.text or "").strip()
        import re
        match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL | re.IGNORECASE)
        if match:
            text = match.group(1).strip()
        else:
            text = text.strip()
            
        try:
            parsed = json.loads(text)
            return {"success": True, "analysis": parsed}
        except json.JSONDecodeError as de:
            logger.error("JSON parse error: %s, Raw: %s", de, text)
            return {"success": False, "error": "AI trả về định dạng không đúng chuẩn JSON", "raw": text}


    except Exception as e:
        logger.error("CWV AI focus failed: %s", e)
        raise HTTPException(500, f"Lỗi phân tích AI: {str(e)}")


@router.get("/cwv/history")
def get_cwv_history(
    url: str = Query(...),
    strategy: str = Query("mobile"),
    limit: int = Query(10),
):
    """Lấy lịch sử CWV để vẽ biểu đồ"""
    from app.models.database import SessionLocal
    from app.models.seo_audit import CWVHistory
    from sqlalchemy import desc
    
    db = SessionLocal()
    try:
        history = db.query(CWVHistory).filter(
            CWVHistory.url == url, 
            CWVHistory.strategy == strategy
        ).order_by(desc(CWVHistory.created_at)).limit(limit).all()
        
        return {
            "success": True,
            "history": [
                {
                    "id": h.id,
                    "score": h.score,
                    "metrics": h.metrics,
                    "timestamp": h.created_at.isoformat() if h.created_at else None
                } for h in reversed(history)
            ]
        }
    except Exception as e:
        logger.error("Failed to get CWV history: %s", e)
        return {"success": False, "error": str(e)}
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════
#  AGENT READINESS — full checklist + Fix Center remediation
# ══════════════════════════════════════════════════════════════════

# Fix Center tab routing per fix_mode → which of the 4 tabs handles it
_FIX_MODE_TAB = {
    "auto_fix": "auto_fixes",
    "copy_snippet": "generated_files",
    "form_based_generate": "generated_files",
    "export_config": "developer_tasks",
    "external_instruction": "developer_tasks",
}


@router.get("/agent-readiness/{session_id}")
async def get_agent_readiness(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Full Agent Readiness checklist (incl. passes) for the category view."""
    session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Audit session not found")
    _verify_session_workspace(session, current_user)
    report = getattr(session, "agent_readiness_report", None)
    return {
        "session_id": session_id,
        "site_url": session.site_url,
        "score_agent_readiness": getattr(session, "score_agent_readiness", None),
        "report": report or {"checks": [], "summary": {}},
    }


@router.get("/remediation-summary/{session_id}")
async def get_remediation_summary(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Actionability summary for the Overview + Fix Center routing."""
    session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Audit session not found")
    _verify_session_workspace(session, current_user)

    issues = db.query(AuditIssue).filter(
        AuditIssue.session_id == session_id,
        AuditIssue.is_fixed == False,  # noqa: E712
    ).all()

    can_fix_in_tool = can_generate = needs_dev = optional = 0
    by_owner: dict = {}
    by_priority: dict = {}
    tab_counts = {"auto_fixes": 0, "generated_files": 0,
                  "developer_tasks": 0, "routing_map": 0}
    bucket_counts = {"quick_win": 0, "dev_required": 0,
                     "optional_advanced": 0, "not_relevant": 0}

    for i in issues:
        fa = getattr(i, "fix_availability", None)
        owner = getattr(i, "fix_owner", None) or "Unassigned"
        tier = getattr(i, "priority_tier", None) or "uncategorized"
        mode = getattr(i, "fix_mode", None)

        if fa == "can_fix_in_tool":
            can_fix_in_tool += 1
        elif fa == "can_generate_fix":
            can_generate += 1
        elif fa in ("guided_fix_only", "external_fix_required"):
            needs_dev += 1
        if tier in ("advanced_optional", "commerce_only"):
            optional += 1

        by_owner[owner] = by_owner.get(owner, 0) + 1
        by_priority[tier] = by_priority.get(tier, 0) + 1
        tab = _FIX_MODE_TAB.get(mode) if mode else None
        if tab:
            tab_counts[tab] += 1

        # Phase 2: bucket from remediation_meta classification
        rm = getattr(i, "remediation_meta", None) or {}
        b = rm.get("bucket")
        if b in bucket_counts:
            bucket_counts[b] += 1

    report = getattr(session, "agent_readiness_report", None) or {}
    fix_center_links = [
        {"tab": "quick_wins", "label": "Quick Wins", "count": bucket_counts["quick_win"]},
        {"tab": "generated_files", "label": "Generated Files", "count": tab_counts["generated_files"]},
        {"tab": "redirect_delivery", "label": "Redirect & Delivery", "count": tab_counts["developer_tasks"]},
        {"tab": "developer_tasks", "label": "Developer Tasks", "count": bucket_counts["dev_required"]},
        {"tab": "priority_map", "label": "Priority Map", "count": len(issues)},
    ]

    return {
        "total_issues": len(issues),
        "can_fix_in_tool": can_fix_in_tool,
        "can_generate_fix": can_generate,
        "needs_developer": needs_dev,
        "optional_for_site": optional,
        "by_owner": by_owner,
        "by_priority": by_priority,
        "buckets": bucket_counts,
        "site_type": report.get("site_type"),
        "site_flags": report.get("site_flags", {}),
        "fix_center_links": fix_center_links,
    }


@router.post("/generate-file")
async def generate_remediation_file(
    payload: dict,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """
    Generate a production-ready DRAFT file for the Fix Center.
    Body: {generator_key, site_url, opts?}
    """
    from app.services.agent_readiness_generators import generate, GENERATORS

    generator_key = payload.get("generator_key")
    site_url = payload.get("site_url")
    if not generator_key or not site_url:
        raise HTTPException(status_code=400, detail="generator_key và site_url là bắt buộc")
    if generator_key not in GENERATORS:
        raise HTTPException(status_code=400,
                            detail=f"Generator không hỗ trợ: {generator_key}")
    try:
        result = generate(generator_key, site_url, payload.get("opts"))
        from app.services.agent_readiness_generators import GENERATOR_FIELDS, GENERATOR_RELEVANCE
        # Phase 4: stack-aware deploy note + path validation when a stack is given
        stack = (payload.get("opts") or {}).get("stack") or payload.get("stack")
        stack_guidance = None
        if stack:
            from app.services.agent_readiness_stacks import guidance, assisted_note, STACK_LABELS
            if stack in STACK_LABELS:
                stack_guidance = guidance(stack, generator_key, site_url)
                result["deploy_note"] = assisted_note(stack, generator_key, site_url) + \
                    "\n" + result.get("deploy_note", "")
        return {
            "success": True,
            "file": result,
            "fields": GENERATOR_FIELDS.get(generator_key, []),
            "relevance_kind": GENERATOR_RELEVANCE.get(generator_key, "advanced"),
            "stack_guidance": stack_guidance,
        }
    except Exception as e:
        logger.error("generate-file failed (%s): %s", generator_key, e)
        raise HTTPException(status_code=500, detail=f"Lỗi tạo file: {e}")


@router.get("/generator-fields")
async def get_generator_fields():
    """Form-field metadata per generator (drives the form-based UI)."""
    from app.services.agent_readiness_generators import GENERATOR_FIELDS, GENERATOR_RELEVANCE
    return {"fields": GENERATOR_FIELDS, "relevance": GENERATOR_RELEVANCE}


@router.post("/redirect-config-hint")
async def get_redirect_config_hint(payload: dict):
    """Server-config review snippets for a redirect root-cause.
    Body: {cause, site_url}"""
    from app.services.agent_readiness_generators import redirect_config_hints
    cause = payload.get("cause") or "redirect_loop_generic"
    site_url = payload.get("site_url")
    if not site_url:
        raise HTTPException(status_code=400, detail="site_url là bắt buộc")
    return {"success": True, **redirect_config_hints(cause, site_url)}


# ══════════════════════════════════════════════════════════════════
#  PHASE 3 — Deployment Validation & Live Recheck
# ══════════════════════════════════════════════════════════════════

def _rmeta(issue: AuditIssue) -> dict:
    return dict(getattr(issue, "remediation_meta", None) or {})


def _save_rmeta(db: Session, issue: AuditIssue, meta: dict) -> None:
    # JSON column needs reassignment (not in-place) for SQLAlchemy to flag dirty
    issue.remediation_meta = meta
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(issue, "remediation_meta")
    db.commit()


# scope → which keys to recheck (category-specific + bulk modes)
_WELLKNOWN_KEYS = {"api_catalog", "openid_config", "oauth_as", "oauth_protected",
                   "auth_md", "agent_skills", "mcp_server_card", "http_msg_sig"}
_BOT_ACCESS_KEYS = {"robots_txt", "content_signal"}


@router.post("/mark-deployed")
async def mark_issue_deployed(
    payload: dict,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Record deployment target + flip stage to 'deployed' (pending recheck).
    Body: {issue_id, deployment_target?, owner?, note?, environment?}"""
    issue = db.query(AuditIssue).filter(AuditIssue.id == payload.get("issue_id")).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found")
    if issue.session:
        _verify_issue_workspace(issue.session, current_user)
    meta = _rmeta(issue)
    meta["stage"] = "deployed"
    meta["deployment"] = {
        "target": payload.get("deployment_target") or issue.affected_url,
        "owner": payload.get("owner") or issue.fix_owner,
        "note": payload.get("note", ""),
        "environment": payload.get("environment", "production"),
    }
    _save_rmeta(db, issue, meta)
    return {"success": True, "issue_id": issue.id, "stage": "deployed"}


@router.post("/mark-skipped")
async def mark_issue_skipped(
    payload: dict,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Mark an issue intentionally skipped (not relevant for this site)."""
    issue = db.query(AuditIssue).filter(AuditIssue.id == payload.get("issue_id")).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found")
    if issue.session:
        _verify_issue_workspace(issue.session, current_user)
    meta = _rmeta(issue)
    meta["stage"] = "skipped"
    _save_rmeta(db, issue, meta)
    return {"success": True, "issue_id": issue.id, "stage": "skipped"}


@router.post("/recheck")
async def recheck_fixes(
    payload: dict,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Live recheck + deployment validation. Body one of:
      {issue_id}                          → recheck one
      {session_id, issue_ids: [...]}      → recheck a set
      {session_id, scope: all|wellknown|bot_access|high_priority|deployed}
    Returns per-issue validation + batch summary.
    """
    from app.services.agent_readiness_recheck import (
        recheck_keys, compare, key_from_issue_type,
    )

    # ── resolve target issues ──
    issue_id = payload.get("issue_id")
    session_id = payload.get("session_id")
    issues: list[AuditIssue] = []
    session = None
    if issue_id:
        one = db.query(AuditIssue).filter(AuditIssue.id == issue_id).first()
        if not one:
            raise HTTPException(status_code=404, detail="Issue not found")
        issues = [one]
        session = one.session
    elif session_id:
        session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        q = db.query(AuditIssue).filter(
            AuditIssue.session_id == session_id,
            AuditIssue.category == "agent_readiness",
        )
        ids = payload.get("issue_ids")
        scope = payload.get("scope")
        all_issues = q.all()
        if ids:
            issues = [i for i in all_issues if i.id in set(ids)]
        elif scope == "wellknown":
            issues = [i for i in all_issues if key_from_issue_type(i.issue_type) in _WELLKNOWN_KEYS]
        elif scope == "bot_access":
            issues = [i for i in all_issues if key_from_issue_type(i.issue_type) in _BOT_ACCESS_KEYS]
        elif scope == "high_priority":
            issues = [i for i in all_issues if (_rmeta(i).get("score_impact") == "high"
                                                or i.severity in ("critical", "high"))]
        elif scope == "deployed":
            issues = [i for i in all_issues if _rmeta(i).get("stage") == "deployed"]
        else:  # all
            issues = all_issues
    else:
        raise HTTPException(status_code=400, detail="Cần issue_id hoặc session_id")

    if session:
        _verify_session_workspace(session, current_user)
    if not issues:
        return {"success": True, "results": [], "summary": {
            "passed": 0, "partial": 0, "failed": 0, "unchanged": 0, "total": 0}}

    site_url = session.site_url if session else (issues[0].affected_url or "")

    # ── recheck unique keys ──
    keys = list({key_from_issue_type(i.issue_type) for i in issues})
    validations = await recheck_keys(keys, site_url)

    results = []
    summary = {"passed": 0, "partial": 0, "failed": 0, "unchanged": 0, "total": len(issues)}
    for issue in issues:
        key = key_from_issue_type(issue.issue_type)
        v = validations.get(key) or {}
        meta = _rmeta(issue)
        # capture "before" snapshot once (from original audit data)
        before = meta.get("before")
        if not before:
            before = {
                "status": None,
                "redirect": meta.get("redirect"),
                "content_type": None,
                "response_summary": None,
                "valid": False,
            }
            meta["before"] = before
        diff = compare(before, v)

        outcome = v.get("outcome", "failed_validation")
        if v.get("valid"):
            stage = "validated"
            summary["passed"] += 1
        elif outcome == "partially_validated":
            stage = "partially_validated"
            summary["partial"] += 1
        else:
            stage = "failed_validation"
            summary["failed"] += 1
            before_redirect = before.get("redirect")
            before_loop = isinstance(before_redirect, dict) and before_redirect.get("loop")
            if not diff.get("improved") and before_loop and v.get("redirect_loop"):
                summary["unchanged"] += 1

        meta["stage"] = stage
        meta["recheck"] = {
            "validation": v,
            "diff": diff,
            "confidence": v.get("confidence"),
        }
        from datetime import datetime, timezone
        meta["recheck"]["at"] = datetime.now(timezone.utc).isoformat()
        _save_rmeta(db, issue, meta)

        # flip is_fixed when validated live
        if v.get("valid") and not issue.is_fixed:
            issue.is_fixed = True
            issue.fixed_at = datetime.now(timezone.utc)
            db.commit()
        elif not v.get("valid") and issue.is_fixed and meta.get("stage") == "failed_validation":
            # regression — reopen
            issue.is_fixed = False
            db.commit()

        results.append({
            "issue_id": issue.id,
            "issue_type": issue.issue_type,
            "title": issue.title,
            "stage": stage,
            "validation": v,
            "diff": diff,
        })

    return {"success": True, "results": results, "summary": summary}


@router.get("/recovery/{session_id}")
async def get_recovery_progress(
    session_id: int,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Score Recovery panel — validated/awaiting/still-failing + estimated score."""
    from app.services.agent_readiness_recheck import estimate_score, key_from_issue_type

    session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    _verify_session_workspace(session, current_user)

    issues = db.query(AuditIssue).filter(
        AuditIssue.session_id == session_id,
        AuditIssue.category == "agent_readiness",
    ).all()

    groups = {"validated": [], "partially_validated": [], "failed_validation": [],
              "awaiting_deployment": [], "skipped": [], "not_started": []}
    validated_keys: set[str] = set()
    for i in issues:
        meta = _rmeta(i)
        stage = meta.get("stage")
        if stage == "validated":
            validated_keys.add(key_from_issue_type(i.issue_type))
            groups["validated"].append(_recovery_item(i, meta))
        elif stage == "partially_validated":
            groups["partially_validated"].append(_recovery_item(i, meta))
        elif stage == "failed_validation":
            groups["failed_validation"].append(_recovery_item(i, meta))
        elif stage == "deployed":
            groups["awaiting_deployment"].append(_recovery_item(i, meta))
        elif stage == "skipped":
            groups["skipped"].append(_recovery_item(i, meta))
        else:
            groups["not_started"].append(_recovery_item(i, meta))

    report = getattr(session, "agent_readiness_report", None) or {}
    prev_score = getattr(session, "score_agent_readiness", None)
    est_score = estimate_score(report.get("checks", []), validated_keys) if report.get("checks") else prev_score

    # top recovery wins = validated high-impact; still blocking = failed high-impact
    top_wins = [g for g in groups["validated"]
                if g.get("score_impact") in ("high", "medium")][:5]
    still_blocking = [g for g in (groups["failed_validation"])
                      if g.get("score_impact") in ("high", "medium")][:5]

    has_recheck = any(_rmeta(i).get("recheck") for i in issues)
    return {
        "session_id": session_id,
        "previous_score": prev_score,
        "estimated_current_score": est_score,
        "score_label": "verified_partial" if has_recheck else "pending_validation",
        "total": len(issues),
        "validated": len(groups["validated"]),
        "partially_validated": len(groups["partially_validated"]),
        "still_failing": len(groups["failed_validation"]),
        "awaiting_deployment": len(groups["awaiting_deployment"]),
        "skipped": len(groups["skipped"]),
        "not_started": len(groups["not_started"]),
        "groups": groups,
        "top_recovery_wins": top_wins,
        "still_blocking": still_blocking,
    }


def _recovery_item(i: AuditIssue, meta: dict) -> dict:
    return {
        "issue_id": i.id,
        "title": i.title,
        "issue_type": i.issue_type,
        "score_impact": meta.get("score_impact"),
        "bucket": meta.get("bucket"),
        "confidence": (meta.get("recheck") or {}).get("confidence"),
        "summary": ((meta.get("recheck") or {}).get("validation") or {}).get("response_summary"),
    }


# ══════════════════════════════════════════════════════════════════
#  PHASE 4 — Stack-Specific Assisted Deployment
# ══════════════════════════════════════════════════════════════════

@router.post("/detect-stack")
async def detect_site_stack(payload: dict, workspace_id: int = Depends(require_workspace_access)):
    """Detect website stack from headers + HTML. Body: {site_url}"""
    from app.services.agent_readiness_stacks import detect_stack, STACK_LABELS
    site_url = payload.get("site_url")
    if not site_url:
        raise HTTPException(status_code=400, detail="site_url là bắt buộc")
    detection = await detect_stack(site_url)
    return {"success": True, "detection": detection,
            "available_stacks": [{"key": k, "label": v} for k, v in STACK_LABELS.items()]}


@router.post("/assisted-deployment")
async def assisted_deployment(
    payload: dict,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Stack-aware deployment guides for every agent-readiness issue in a session.
    Body: {session_id, stack? (override), site_url?}
    """
    from app.services.agent_readiness_stacks import (
        detect_stack, guidance, STACK_LABELS, issue_group,
    )
    from app.services.agent_readiness_recheck import key_from_issue_type

    session_id = payload.get("session_id")
    session = None
    site_url = payload.get("site_url")
    if session_id:
        session = db.query(AuditSession).filter(AuditSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        _verify_session_workspace(session, current_user)
        site_url = site_url or session.site_url
    if not site_url:
        raise HTTPException(status_code=400, detail="Cần session_id hoặc site_url")

    override = payload.get("stack")
    if override and override in STACK_LABELS:
        detection = {"stack": override, "label": STACK_LABELS[override],
                     "confidence": "user_confirmed", "cdn": payload.get("cdn"),
                     "signals": ["người dùng chọn thủ công"], "candidates": {}}
    else:
        detection = await detect_stack(site_url)
    stack = detection["stack"]

    guides = []
    if session:
        issues = db.query(AuditIssue).filter(
            AuditIssue.session_id == session_id,
            AuditIssue.category == "agent_readiness",
            AuditIssue.is_fixed == False,  # noqa: E712
        ).all()
        # one guide per distinct group (dedupe), but keep issue linkage
        seen_groups = set()
        for i in issues:
            key = key_from_issue_type(i.issue_type)
            grp = issue_group(key)
            g = guidance(stack, key, site_url)
            g.update({"issue_id": i.id, "issue_type": i.issue_type, "title": i.title,
                      "first_of_group": grp not in seen_groups})
            seen_groups.add(grp)
            guides.append(g)

    return {"success": True, "detection": detection, "guides": guides,
            "available_stacks": [{"key": k, "label": v} for k, v in STACK_LABELS.items()]}


@router.post("/robots-fix")
async def robots_fix_preview(
    payload: dict,
    workspace_id: int = Depends(require_workspace_access),
):
    """
    Robots.txt Content-Signal fixer: fetch current robots.txt, append
    Content-Signal directives (append-only), return before/after preview.
    Body: {site_url, ai_train?, search?, ai_input?}
    """
    import httpx
    from urllib.parse import urlparse
    from app.services.agent_readiness_generators import patch_robots_content_signal
    from app.services.web_scraper import block_private_targets

    site_url = payload.get("site_url")
    if not site_url:
        raise HTTPException(status_code=400, detail="site_url là bắt buộc")

    p = urlparse(site_url if "://" in site_url else f"https://{site_url}")
    if p.scheme not in ("http", "https") or not p.netloc:
        raise HTTPException(status_code=400, detail="site_url không hợp lệ")
    robots_url = f"{p.scheme}://{p.netloc}/robots.txt"
    current = ""
    fetch_ok = False
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(10.0, connect=6.0), verify=False,
            follow_redirects=True,
            event_hooks={"request": [block_private_targets]},
        ) as client:
            r = await client.get(robots_url, headers={
                "User-Agent": "Mozilla/5.0 (compatible; GenSeoBot/2.0)"})
            if r.status_code == 200:
                current = r.text[:8000]
                fetch_ok = True
    except Exception as e:
        logger.warning("robots-fix fetch failed: %s", e)

    result = patch_robots_content_signal(
        current,
        ai_train=payload.get("ai_train", "no"),
        search=payload.get("search", "yes"),
        ai_input=payload.get("ai_input", "yes"),
    )
    result["fetch_ok"] = fetch_ok
    result["robots_url"] = robots_url
    return {"success": True, **result}


@router.post("/redirect-trace")
async def redirect_trace(
    payload: dict,
    workspace_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Redirect diagnostics. Body: {issue_id?} reads the stored chain, OR
    {url} traces live. Returns the chain + likely cause + dev-task text.
    """
    from app.services.agent_readiness import (
        trace_redirects, REDIRECT_CAUSE_LABELS,
    )
    from app.services.web_scraper import block_private_targets
    import httpx

    issue_id = payload.get("issue_id")
    url = payload.get("url")
    if issue_id:
        issue = db.query(AuditIssue).filter(AuditIssue.id == issue_id).first()
        if not issue:
            raise HTTPException(status_code=404, detail="Issue not found")
        if issue.session:
            _verify_issue_workspace(issue.session, current_user)
        meta = getattr(issue, "remediation_meta", None) or {}
        stored = meta.get("redirect")
        if stored and stored.get("chain"):
            cause = stored.get("likely_cause", "")
            return {
                "success": True,
                "source": "stored",
                "redirect": stored,
                "likely_cause": cause,
                "likely_cause_label": REDIRECT_CAUSE_LABELS.get(cause, cause),
            }
        url = url or issue.affected_url

    if not url:
        raise HTTPException(status_code=400, detail="Cần issue_id (có chain) hoặc url")

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(12.0, connect=6.0), verify=False,
            event_hooks={"request": [block_private_targets]},
        ) as client:
            redirect = await trace_redirects(url, client)
        cause = redirect.get("likely_cause", "")
        return {
            "success": True,
            "source": "live",
            "redirect": redirect,
            "likely_cause": cause,
            "likely_cause_label": REDIRECT_CAUSE_LABELS.get(cause, cause),
        }
    except Exception as e:
        logger.error("redirect-trace failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Lỗi trace redirect: {e}")


# ══════════════════════════════════════════════════════════════════
#  PHASE 5 — Auto Re-Audit, Monitoring & Regression Alerts
# ══════════════════════════════════════════════════════════════════

def _get_or_create_monitor(site_url: str, workspace_id: Optional[int], db: Session):
    from app.models.agent_monitor import AgentMonitor
    m = db.query(AgentMonitor).filter(
        AgentMonitor.site_url == site_url,
        AgentMonitor.workspace_id == workspace_id,
    ).first()
    if not m:
        m = AgentMonitor(site_url=site_url, workspace_id=workspace_id)
        db.add(m); db.commit(); db.refresh(m)
    return m


@router.get("/monitor/overview")
async def monitor_overview(
    workspace_id: int = Depends(require_workspace_access),
    site_url: Optional[str] = Query(None),
    session_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    """Monitoring overview panel for the Fix Center. Resolves site_url from session if not given."""
    from app.models.agent_monitor import AgentMonitor
    from app.services.agent_monitor import monitoring_overview

    resolved_url = site_url
    if not resolved_url and session_id:
        sess = db.query(AuditSession).filter(AuditSession.id == session_id, AuditSession.workspace_id == workspace_id).first()
        if sess:
            resolved_url = sess.site_url
    if not resolved_url:
        raise HTTPException(status_code=400, detail="Cần site_url hoặc session_id")

    monitor = _get_or_create_monitor(resolved_url, workspace_id, db)
    return {"success": True, **monitoring_overview(monitor, db)}


@router.post("/monitor/config")
async def upsert_monitor_config(
    payload: dict,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Create or update monitoring config for a site.
    Body: {site_url, schedule?, enabled?, alert_on_regression?, alert_on_score_drop?,
           score_drop_threshold?, muted_categories?}"""
    from app.models.agent_monitor import AgentMonitor

    site_url = payload.get("site_url")
    if not site_url:
        raise HTTPException(status_code=400, detail="site_url là bắt buộc")

    monitor = _get_or_create_monitor(site_url, workspace_id, db)

    valid_schedules = {"daily", "every_3_days", "weekly", "manual"}
    if "schedule" in payload and payload["schedule"] in valid_schedules:
        monitor.schedule = payload["schedule"]
    if "enabled" in payload:
        monitor.enabled = bool(payload["enabled"])
    if "alert_on_regression" in payload:
        monitor.alert_on_regression = bool(payload["alert_on_regression"])
    if "alert_on_score_drop" in payload:
        monitor.alert_on_score_drop = bool(payload["alert_on_score_drop"])
    if "score_drop_threshold" in payload:
        monitor.score_drop_threshold = float(payload["score_drop_threshold"])
    if "muted_categories" in payload:
        monitor.muted_categories = payload["muted_categories"]

    # recompute next_scan_at when schedule changes
    if "schedule" in payload and monitor.schedule != "manual":
        from datetime import timedelta, timezone
        from app.services.agent_monitor import SCHEDULE_HOURS
        h = SCHEDULE_HOURS.get(monitor.schedule)
        if h:
            monitor.next_scan_at = datetime.now(timezone.utc) + timedelta(hours=h)

    db.add(monitor); db.commit(); db.refresh(monitor)
    return {"success": True, "monitor_id": monitor.id, "schedule": monitor.schedule,
            "enabled": monitor.enabled, "next_scan_at": monitor.next_scan_at.isoformat() if monitor.next_scan_at else None}


@router.post("/monitor/scan-now")
async def monitor_scan_now(
    payload: dict,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Trigger an immediate re-audit scan. Body: {site_url?, session_id?, keys?}"""
    from app.services.agent_monitor import run_monitor_scan

    site_url = payload.get("site_url")
    if not site_url and payload.get("session_id"):
        sess = db.query(AuditSession).filter(AuditSession.id == payload["session_id"], AuditSession.workspace_id == workspace_id).first()
        if sess:
            site_url = sess.site_url
    if not site_url:
        raise HTTPException(status_code=400, detail="Cần site_url hoặc session_id")

    monitor = _get_or_create_monitor(site_url, workspace_id, db)
    keys    = payload.get("keys") or None   # None → all keys
    scan    = await run_monitor_scan(monitor, db, keys_override=keys)
    return {"success": True, **scan}


@router.post("/monitor/baseline")
async def save_monitor_baseline(
    payload: dict,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Snapshot current validated state as baseline. Body: {site_url?, session_id?}"""
    from app.services.agent_monitor import save_baseline

    site_url = payload.get("site_url")
    if not site_url and payload.get("session_id"):
        sess = db.query(AuditSession).filter(AuditSession.id == payload["session_id"], AuditSession.workspace_id == workspace_id).first()
        if sess:
            site_url = sess.site_url
    if not site_url:
        raise HTTPException(status_code=400, detail="Cần site_url hoặc session_id")

    monitor = _get_or_create_monitor(site_url, workspace_id, db)
    result  = await save_baseline(monitor, db)
    return {"success": True, **result,
            "baseline_saved_at": monitor.baseline_saved_at.isoformat() if monitor.baseline_saved_at else None}


@router.get("/monitor/history/{monitor_id}")
async def monitor_history(
    monitor_id: int,
    key: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Timeline history for a key. If key omitted returns summary of last scan per key."""
    from app.models.agent_monitor import AgentMonitor, AgentMonitorEvent
    from app.services.agent_monitor import key_timeline

    monitor = db.query(AgentMonitor).filter(AgentMonitor.id == monitor_id).first()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    assert_workspace_access(monitor.workspace_id, current_user)

    if key:
        return {"success": True, "key": key, "timeline": key_timeline(monitor_id, key, db, limit)}

    # Summary mode — last event per key
    from sqlalchemy import func
    sub = (
        db.query(
            AgentMonitorEvent.check_key,
            func.max(AgentMonitorEvent.scanned_at).label("last_at"),
        )
        .filter(AgentMonitorEvent.monitor_id == monitor_id)
        .group_by(AgentMonitorEvent.check_key)
        .subquery()
    )
    rows = (
        db.query(AgentMonitorEvent)
        .join(sub, (AgentMonitorEvent.check_key == sub.c.check_key) &
              (AgentMonitorEvent.scanned_at == sub.c.last_at))
        .filter(AgentMonitorEvent.monitor_id == monitor_id)
        .all()
    )
    return {
        "success": True,
        "summary": [
            {
                "key": r.check_key,
                "outcome": r.outcome,
                "transition": r.transition,
                "scanned_at": r.scanned_at.isoformat() if r.scanned_at else None,
                "response_summary": r.response_summary,
                "regression_kind": r.regression_kind,
                "root_cause_hint": r.root_cause_hint,
                "score_snapshot": r.score_snapshot,
            }
            for r in rows
        ],
    }


@router.get("/monitor/bulk-status/{monitor_id}")
async def monitor_bulk_status(
    monitor_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Bulk status view: healthy / regressed / failing / recovered / unstable."""
    from app.models.agent_monitor import AgentMonitor
    from app.services.agent_monitor import bulk_status

    monitor = db.query(AgentMonitor).filter(AgentMonitor.id == monitor_id).first()
    if not monitor:
        raise HTTPException(status_code=404, detail="Monitor not found")
    assert_workspace_access(monitor.workspace_id, current_user)
    return {"success": True, "groups": bulk_status(monitor_id, db)}


# ─────────────────────────────────────────────────────────────────────────────
# Phase 6 — Connector endpoints
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/connector/stacks")
async def list_connector_stacks():
    """All supported CMS/hosting stacks with metadata."""
    from app.services.connectors.registry import ALL_STACKS, REGISTRY
    from app.services.connectors.base import CAPABILITIES
    result = []
    for s in ALL_STACKS:
        cls = REGISTRY.get(s["key"])
        result.append({
            **s,
            "supported_ops": cls.SUPPORTED_OPS if cls else [],
            "auth_fields":   cls.AUTH_FIELDS   if cls else [],
        })
    return {"success": True, "stacks": result, "capabilities": CAPABILITIES}


@router.post("/connector/connect")
async def connector_connect(payload: dict, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Upsert a ConnectorConfig for (workspace_id, site_url, stack)."""
    from app.models.connector import ConnectorConfig
    from datetime import datetime, timezone

    workspace_id = payload.get("workspace_id")
    assert_workspace_access(workspace_id, current_user)
    site_url     = (payload.get("site_url") or "").rstrip("/")
    stack        = payload.get("stack") or ""
    config_json  = payload.get("config", {})

    if not site_url or not stack:
        raise HTTPException(status_code=400, detail="site_url and stack required")

    existing = (
        db.query(ConnectorConfig)
        .filter(
            ConnectorConfig.workspace_id == workspace_id,
            ConnectorConfig.site_url == site_url,
            ConnectorConfig.stack == stack,
        )
        .first()
    )
    if existing:
        existing.config_json = config_json
        existing.enabled = True
    else:
        existing = ConnectorConfig(
            workspace_id=workspace_id,
            site_url=site_url,
            stack=stack,
            config_json=config_json,
            enabled=True,
        )
        db.add(existing)
    db.commit()
    db.refresh(existing)
    return {"success": True, "connector_id": existing.id, "stack": stack}


@router.post("/connector/test")
async def connector_test(payload: dict, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Live-test a connector and save last_test_at / last_test_ok / last_test_detail."""
    from app.models.connector import ConnectorConfig
    from app.services.connectors.registry import get_connector
    from datetime import datetime, timezone

    connector_id = payload.get("connector_id")
    workspace_id = payload.get("workspace_id")
    site_url     = (payload.get("site_url") or "").rstrip("/")
    stack        = payload.get("stack") or ""
    config_json  = payload.get("config") or {}

    # look up saved config if connector_id given
    row: Optional[ConnectorConfig] = None
    if connector_id:
        row = db.query(ConnectorConfig).filter(ConnectorConfig.id == connector_id).first()
    elif site_url and stack:
        row = (
            db.query(ConnectorConfig)
            .filter(
                ConnectorConfig.workspace_id == workspace_id,
                ConnectorConfig.site_url == site_url,
                ConnectorConfig.stack == stack,
            )
            .first()
        )
    # Check access using the row's real workspace_id when looked up by
    # connector_id — trusting the payload's workspace_id alone would let a
    # caller test/read another tenant's connector by guessing its id.
    assert_workspace_access(row.workspace_id if row else workspace_id, current_user)

    cfg = (row.config_json or {}) if row else config_json
    if row:
        stack = row.stack
        site_url = row.site_url

    connector = get_connector(stack, cfg)
    result    = await connector.test()

    if row:
        row.last_test_at     = datetime.now(timezone.utc)
        row.last_test_ok     = result.get("ok", False)
        row.last_test_detail = (result.get("detail") or "")[:300]
        row.available_ops    = result.get("capabilities", [])
        db.commit()

    return {"success": True, "result": result}


@router.get("/connector/list")
async def connector_list(
    workspace_id: int = Depends(require_workspace_access),
    site_url: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """List connectors for a workspace / site. workspace_id is required —
    omitting it used to list every tenant's connectors."""
    from app.models.connector import ConnectorConfig

    q = db.query(ConnectorConfig).filter(
        ConnectorConfig.enabled == True, ConnectorConfig.workspace_id == workspace_id
    )
    if site_url:
        q = q.filter(ConnectorConfig.site_url == site_url.rstrip("/"))
    rows = q.order_by(ConnectorConfig.stack).all()

    return {
        "success": True,
        "connectors": [
            {
                "id":              r.id,
                "stack":           r.stack,
                "site_url":        r.site_url,
                "last_test_ok":    r.last_test_ok,
                "last_test_at":    r.last_test_at.isoformat() if r.last_test_at else None,
                "last_test_detail":r.last_test_detail,
                "available_ops":   r.available_ops or [],
            }
            for r in rows
        ],
    }


@router.post("/connector/apply")
async def connector_apply(payload: dict, db: Session = Depends(get_db), current_user: User = Depends(require_editor)):
    """
    Assisted Apply — execute one connector operation.
    Always dry_run=True unless payload.confirm == True.
    After real apply: immediate recheck + audit log.
    Editor-or-above only — this writes real file/config changes to a
    customer's live site once confirm=True.
    """
    from app.models.connector import ConnectorConfig, ConnectorApplyLog
    from app.services.connectors.registry import get_connector
    from app.services.connectors.base import SAFE_OPS
    from app.services.agent_readiness_recheck import recheck_single_issue
    from datetime import datetime, timezone

    workspace_id = payload.get("workspace_id")
    assert_workspace_access(workspace_id, current_user)
    site_url     = (payload.get("site_url") or "").rstrip("/")
    stack        = payload.get("stack") or ""
    operation    = payload.get("operation") or ""
    issue_key    = payload.get("issue_key")
    content      = payload.get("content")
    target_path  = payload.get("target_path")
    dry_run      = not payload.get("confirm", False)
    triggered_by = payload.get("triggered_by", "ui")

    if operation not in SAFE_OPS:
        return {
            "success": False,
            "error": f"Operation '{operation}' is high-risk — use manual export instead",
            "fallback": "bundle_export",
        }

    # resolve connector
    row = (
        db.query(ConnectorConfig)
        .filter(
            ConnectorConfig.workspace_id == workspace_id,
            ConnectorConfig.site_url == site_url,
            ConnectorConfig.stack == stack,
            ConnectorConfig.enabled == True,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Connector not found — call /connector/connect first")

    connector = get_connector(stack, row.config_json or {})
    result    = await connector.apply(
        operation,
        site_url=site_url,
        issue_key=issue_key,
        content=content,
        target_path=target_path,
        dry_run=dry_run,
    )

    # recheck after real apply
    recheck_valid   = None
    recheck_summary = None
    if not dry_run and result.success and issue_key:
        try:
            rc = await recheck_single_issue(site_url, issue_key)
            recheck_valid   = rc.get("valid")
            recheck_summary = rc.get("detail", "")[:400]
        except Exception:
            pass

    # audit log
    log = ConnectorApplyLog(
        workspace_id=workspace_id,
        connector_id=row.id,
        site_url=site_url,
        stack=stack,
        operation=operation,
        issue_key=issue_key,
        target_path=result.target_path,
        content_preview=(result.content_preview or "")[:500],
        dry_run=dry_run,
        triggered_by=triggered_by,
        applied_at=datetime.now(timezone.utc),
        apply_success=result.success,
        apply_detail=(result.detail or "")[:500],
        recheck_valid=recheck_valid,
        recheck_summary=recheck_summary,
        recheck_at=datetime.now(timezone.utc) if recheck_valid is not None else None,
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    return {
        "success":         result.success,
        "dry_run":         dry_run,
        "operation":       operation,
        "detail":          result.detail,
        "content_preview": result.content_preview,
        "rollback_note":   result.rollback_note,
        "recheck_valid":   recheck_valid,
        "recheck_summary": recheck_summary,
        "log_id":          log.id,
    }


@router.get("/connector/logs")
async def connector_logs(
    workspace_id: int            = Depends(require_workspace_access),
    site_url: Optional[str]     = Query(None),
    stack: Optional[str]        = Query(None),
    issue_key: Optional[str]    = Query(None),
    limit: int                  = Query(50),
    db: Session = Depends(get_db),
):
    """Immutable audit log of all apply attempts for a workspace.
    workspace_id is required — omitting it used to return every tenant's logs."""
    from app.models.connector import ConnectorApplyLog

    q = db.query(ConnectorApplyLog).filter(ConnectorApplyLog.workspace_id == workspace_id)
    if site_url:
        q = q.filter(ConnectorApplyLog.site_url == site_url.rstrip("/"))
    if stack:
        q = q.filter(ConnectorApplyLog.stack == stack)
    if issue_key:
        q = q.filter(ConnectorApplyLog.issue_key == issue_key)
    rows = q.order_by(ConnectorApplyLog.applied_at.desc()).limit(limit).all()

    return {
        "success": True,
        "logs": [
            {
                "id":              r.id,
                "stack":           r.stack,
                "operation":       r.operation,
                "issue_key":       r.issue_key,
                "target_path":     r.target_path,
                "dry_run":         r.dry_run,
                "apply_success":   r.apply_success,
                "apply_detail":    r.apply_detail,
                "recheck_valid":   r.recheck_valid,
                "recheck_summary": r.recheck_summary,
                "applied_at":      r.applied_at.isoformat() if r.applied_at else None,
                "triggered_by":    r.triggered_by,
            }
            for r in rows
        ],
    }


@router.post("/connector/bundle")
async def connector_bundle(payload: dict):
    """
    Generate and return a deploy bundle ZIP as base64.
    The caller passes: site_url, stack, files (list of generated file dicts), checklist_by_key
    """
    import base64
    from app.services.connectors.bundle import build_bundle

    site_url         = (payload.get("site_url") or "").rstrip("/")
    stack            = payload.get("stack") or "generic"
    files            = payload.get("files") or []
    checklist_by_key = payload.get("checklist_by_key") or {}

    if not files:
        raise HTTPException(status_code=400, detail="No files provided for bundle")

    raw_zip  = build_bundle(site_url=site_url, stack=stack, files=files, checklist_by_key=checklist_by_key)
    b64_data = base64.b64encode(raw_zip).decode("ascii")
    filename = f"agent-readiness-bundle-{stack}.zip"

    return {
        "success":   True,
        "filename":  filename,
        "size_bytes": len(raw_zip),
        "data_base64": b64_data,
    }


@router.delete("/connector/{connector_id}")
async def connector_disconnect(
    connector_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Soft-delete (disable) a connector. Logs are preserved."""
    from app.models.connector import ConnectorConfig

    row = db.query(ConnectorConfig).filter(ConnectorConfig.id == connector_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Connector not found")
    assert_workspace_access(row.workspace_id, current_user)
    row.enabled = False
    db.commit()
    return {"success": True, "connector_id": connector_id}


# ─────────────────────────────────────────────────────────────────────────────
# Phase 7 — Workspace Templates, Policy Presets & Bulk Rollout
# ─────────────────────────────────────────────────────────────────────────────

# ── Presets ──────────────────────────────────────────────────────────────────

@router.get("/tpl/presets")
async def list_presets():
    """Return all built-in policy presets."""
    from app.services.preset_library import all_presets
    return {"success": True, "presets": all_presets()}


@router.post("/tpl/presets/suggest")
async def suggest_preset(payload: dict):
    """Suggest a preset based on current audit issues + stack."""
    from app.services.preset_library import suggest_preset as _suggest
    issues = payload.get("issues") or []
    stack  = payload.get("stack")
    return {"success": True, **_suggest(issues, stack)}


# ── Templates ─────────────────────────────────────────────────────────────────

@router.get("/tpl/list")
async def list_templates(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """List workspace templates (own + global). workspace_id is required —
    the underlying query returns every tenant's templates when it's omitted."""
    from app.services.template_service import list_templates as _list
    rows = _list(workspace_id, db)
    return {
        "success": True,
        "templates": [
            {
                "id":             r.id,
                "name":           r.name,
                "description":    r.description,
                "site_type":      r.site_type,
                "based_on_preset":r.based_on_preset,
                "version":        r.version,
                "policy":         r.policy,
                "rollout_notes":  r.rollout_notes,
                "updated_at":     r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ],
    }


def _assert_template_write(workspace_id, current_user: User) -> None:
    """Templates/overrides with workspace_id None are global: every workspace
    sees them, so only admins may create, change, clone or delete them."""
    if workspace_id is None:
        # Template dùng chung hiện cho MỌI khách → chỉ quản trị Mắt Bão được ghi
        # (trước: mọi admin, tức admin khách B ghi được template khách A sẽ rollout).
        from app.core.tenant import is_platform_admin
        if not is_platform_admin(current_user):
            raise HTTPException(status_code=403, detail="Chỉ quản trị Mắt Bão được sửa template dùng chung")
        return
    assert_workspace_access(workspace_id, current_user)


@router.post("/tpl/create")
async def create_template(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create a new workspace template."""
    _assert_template_write(payload.get("workspace_id"), current_user)
    from app.services.template_service import create_template as _create
    tpl = _create(
        workspace_id=payload.get("workspace_id"),
        name=payload.get("name") or "Untitled Template",
        description=payload.get("description"),
        site_type=payload.get("site_type"),
        policy=payload.get("policy") or {},
        based_on_preset=payload.get("based_on_preset"),
        rollout_notes=payload.get("rollout_notes"),
        db=db,
    )
    return {"success": True, "template_id": tpl.id, "version": tpl.version}


@router.get("/tpl/{template_id}")
async def get_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get a single template by ID."""
    from app.services.template_service import get_template as _get
    tpl = _get(template_id, db)
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    assert_workspace_access(tpl.workspace_id, current_user)
    return {
        "success": True,
        "template": {
            "id": tpl.id, "name": tpl.name, "description": tpl.description,
            "site_type": tpl.site_type, "based_on_preset": tpl.based_on_preset,
            "version": tpl.version, "policy": tpl.policy,
            "rollout_notes": tpl.rollout_notes,
            "created_at": tpl.created_at.isoformat() if tpl.created_at else None,
            "updated_at": tpl.updated_at.isoformat() if tpl.updated_at else None,
        },
    }


@router.put("/tpl/{template_id}")
async def update_template(
    template_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Update a template (increments version on policy change)."""
    from app.services.template_service import get_template as _get, update_template as _update
    existing = _get(template_id, db)
    if not existing:
        raise HTTPException(status_code=404, detail="Template not found")
    _assert_template_write(existing.workspace_id, current_user)
    try:
        tpl = _update(
            template_id,
            name=payload.get("name"),
            description=payload.get("description"),
            site_type=payload.get("site_type"),
            policy=payload.get("policy"),
            rollout_notes=payload.get("rollout_notes"),
            db=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True, "template_id": tpl.id, "version": tpl.version}


@router.post("/tpl/{template_id}/clone")
async def clone_template(
    template_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Clone a template with a new name."""
    from app.services.template_service import get_template as _get, clone_template as _clone
    src = _get(template_id, db)
    if not src:
        raise HTTPException(status_code=404, detail="Template not found")
    _assert_template_write(src.workspace_id, current_user)
    new_name = payload.get("name") or "Copy"
    try:
        tpl = _clone(template_id, new_name, db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True, "template_id": tpl.id}


@router.delete("/tpl/{template_id}")
async def delete_template(
    template_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Soft-delete a template (is_active=False)."""
    from app.services.template_service import get_template as _get, delete_template as _delete
    tpl = _get(template_id, db)
    if not tpl:
        raise HTTPException(status_code=404, detail="Template not found")
    _assert_template_write(tpl.workspace_id, current_user)
    _delete(template_id, db)
    return {"success": True}


@router.post("/tpl/preset/{preset_key}/materialize")
async def materialize_preset(
    preset_key: str,
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Materialize a built-in preset into a user-editable WorkspaceTemplate."""
    _assert_template_write(payload.get("workspace_id"), current_user)
    from app.services.template_service import materialize_preset as _mat
    try:
        tpl = _mat(
            preset_key,
            workspace_id=payload.get("workspace_id"),
            custom_name=payload.get("name"),
            db=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"success": True, "template_id": tpl.id, "name": tpl.name}


@router.post("/tpl/impact")
async def estimate_template_impact(payload: dict, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Estimate rollout impact for a policy against a site's open issues."""
    from app.services.template_service import estimate_impact
    from app.models.seo_audit import AuditSession, AuditIssue

    assert_workspace_access(payload.get("workspace_id"), current_user)
    policy   = payload.get("policy") or {}
    site_url = (payload.get("site_url") or "").rstrip("/")

    issues: list[dict] = []
    if site_url:
        session = (
            db.query(AuditSession)
            .filter(AuditSession.workspace_id == payload.get("workspace_id"))
            .filter(AuditSession.site_url.contains(
                site_url.replace("https://", "").replace("http://", "")))
            .order_by(AuditSession.completed_at.desc())
            .first()
        )
        if session:
            rows = db.query(AuditIssue).filter(
                AuditIssue.session_id == session.id,
                AuditIssue.category == "agent_readiness",
                AuditIssue.is_fixed == False,
            ).all()
            issues = [{"key": r.issue_type, "title": r.title,
                       "remediation_meta": r.remediation_meta} for r in rows]

    return {"success": True, "impact": estimate_impact(policy, issues)}


# ── Overrides ─────────────────────────────────────────────────────────────────

@router.get("/tpl/overrides/list")
async def list_overrides(
    workspace_id: int = Depends(require_workspace_access),
    site_url: Optional[str]     = Query(None),
    db: Session = Depends(get_db),
):
    from app.services.template_service import list_overrides as _list
    rows = _list(workspace_id, site_url, db)
    return {
        "success": True,
        "overrides": [
            {
                "id":             r.id,
                "site_url":       r.site_url,
                "template_id":    r.template_id,
                "override_fields":r.override_fields,
                "skip_checks":    r.skip_checks,
                "skip_reason":    r.skip_reason,
                "updated_at":     r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ],
    }


@router.post("/tpl/overrides/upsert")
async def upsert_override(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Create or update a workspace-level override for a site."""
    _assert_template_write(payload.get("workspace_id"), current_user)
    from app.services.template_service import upsert_override as _upsert
    row = _upsert(
        workspace_id=payload.get("workspace_id"),
        site_url=payload.get("site_url") or "",
        template_id=payload.get("template_id"),
        override_fields=payload.get("override_fields"),
        skip_checks=payload.get("skip_checks"),
        skip_reason=payload.get("skip_reason"),
        db=db,
    )
    return {"success": True, "override_id": row.id}


@router.get("/tpl/overrides/effective")
async def effective_policy(
    workspace_id: Optional[int] = Query(None),
    site_url: str                = Query(...),
    template_id: Optional[int]  = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Merged effective policy for a site (template + overrides)."""
    assert_workspace_access(workspace_id, current_user)
    if template_id:
        from app.services.template_service import get_template as _get
        tpl = _get(template_id, db)
        if tpl:
            assert_workspace_access(tpl.workspace_id, current_user)
    from app.services.template_service import get_effective_policy
    return {"success": True, **get_effective_policy(
        workspace_id=workspace_id, site_url=site_url,
        template_id=template_id, db=db,
    )}


@router.delete("/tpl/overrides/{override_id}")
async def delete_override(
    override_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    from app.models.template import WorkspaceOverride
    row = db.query(WorkspaceOverride).filter(WorkspaceOverride.id == override_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Override not found")
    _assert_template_write(row.workspace_id, current_user)
    db.delete(row)
    db.commit()
    return {"success": True}


# ── Rollout ───────────────────────────────────────────────────────────────────

@router.post("/tpl/rollout/plan")
async def rollout_plan(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Compute a dry-run rollout plan without writing anything.
    Returns per-site action list, apply-possible flags, impact estimate.
    """
    from app.services.rollout_engine import compute_plan
    from app.services.template_service import get_template

    template_id   = payload.get("template_id")
    preset_key    = payload.get("preset_key")
    target_sites  = payload.get("target_sites") or []
    mode          = payload.get("mode") or "dry_run"

    policy: dict = {}
    if template_id:
        tpl = get_template(template_id, db)
        if tpl:
            # a template belongs to a workspace (or is global/None) — a
            # caller must not be able to preview a rollout using another
            # tenant's private template just by guessing its id.
            assert_workspace_access(tpl.workspace_id, current_user)
            policy = tpl.policy or {}
    elif preset_key:
        from app.services.preset_library import get_preset
        p = get_preset(preset_key)
        if p:
            policy = p["policy"]

    if not policy:
        raise HTTPException(status_code=400, detail="template_id or preset_key with valid policy required")

    from app.core.tenant import accessible_workspace_ids
    plan = compute_plan(policy=policy, target_sites=target_sites, mode=mode, db=db,
                        allowed_workspace_ids=accessible_workspace_ids(current_user, db))
    return {"success": True, "plan": plan}


@router.post("/tpl/rollout/create")
async def rollout_create(
    payload: dict,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Create a rollout job and (if dry_run=False) start execution in background.
    Returns job_id immediately.
    """
    from app.models.template import RolloutJob
    from app.services.rollout_engine import compute_plan, execute_rollout
    from app.services.template_service import get_template
    from app.models.database import SessionLocal

    workspace_id  = payload.get("workspace_id")
    # gate before anything else — this can launch a real background job
    # that writes to live sites once dry_run=False.
    if workspace_id is None:
        # job không gắn website nào = rollout toàn hệ thống → chỉ quản trị Mắt Bão
        from app.core.tenant import is_platform_admin
        if not is_platform_admin(current_user, db):
            raise HTTPException(status_code=403, detail="Cần chọn website (workspace_id) cho rollout")
    assert_workspace_access(workspace_id, current_user, db)
    # Mỗi site trong target_sites mang workspace_id riêng mà rollout dùng khi áp
    # dụng thật — phải thuộc khách người gọi, không chỉ workspace_id của job.
    for _site in (payload.get("target_sites") or []):
        if isinstance(_site, dict) and _site.get("workspace_id") is not None:
            assert_workspace_access(_site.get("workspace_id"), current_user, db)
    template_id   = payload.get("template_id")
    preset_key    = payload.get("preset_key")
    name          = payload.get("name") or "Bulk Rollout"
    mode          = payload.get("mode") or "dry_run"
    target_sites  = payload.get("target_sites") or []
    excluded_sites= payload.get("excluded_sites") or []
    triggered_by  = payload.get("triggered_by", "ui")
    dry_run       = payload.get("dry_run", True)

    # Compute plan (always, for preview)
    policy: dict = {}
    if template_id:
        tpl = get_template(template_id, db)
        if tpl:
            # don't let a caller launch a live rollout using another
            # tenant's private template just by guessing its id.
            assert_workspace_access(tpl.workspace_id, current_user)
            policy = tpl.policy or {}
    elif preset_key:
        from app.services.preset_library import get_preset
        p = get_preset(preset_key)
        if p:
            policy = p["policy"]

    from app.core.tenant import accessible_workspace_ids
    plan = compute_plan(policy=policy, target_sites=target_sites, mode=mode, db=db,
                        allowed_workspace_ids=accessible_workspace_ids(current_user, db))

    job = RolloutJob(
        workspace_id=workspace_id,
        template_id=template_id,
        preset_key=preset_key,
        name=name,
        mode=mode,
        target_sites=target_sites,
        excluded_sites=excluded_sites,
        status="pending" if not dry_run else "completed",
        dry_run=dry_run,
        triggered_by=triggered_by,
        plan=plan,
        total_targets=len(target_sites),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    # For dry_run: plan is the result; for live: run in background
    if not dry_run:
        background_tasks.add_task(execute_rollout, job.id, SessionLocal)

    return {
        "success": True,
        "job_id":  job.id,
        "dry_run": dry_run,
        "plan":    plan if dry_run else None,
        "status":  job.status,
    }


@router.get("/tpl/rollout/{job_id}")
async def rollout_status(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Poll rollout job status + per-site results."""
    from app.models.template import RolloutJob
    job = db.query(RolloutJob).filter(RolloutJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Rollout job not found")
    assert_workspace_access(job.workspace_id, current_user)
    return {
        "success":      True,
        "job": {
            "id":            job.id,
            "name":          job.name,
            "mode":          job.mode,
            "status":        job.status,
            "dry_run":       job.dry_run,
            "template_id":   job.template_id,
            "preset_key":    job.preset_key,
            "total_targets": job.total_targets,
            "succeeded":     job.succeeded,
            "failed":        job.failed_count,
            "skipped":       job.skipped_count,
            "plan":          job.plan,
            "results":       job.results,
            "recheck_results": job.recheck_results,
            "started_at":    job.started_at.isoformat()   if job.started_at   else None,
            "completed_at":  job.completed_at.isoformat() if job.completed_at else None,
        },
    }


@router.get("/tpl/rollout/list/all")
async def rollout_list(
    workspace_id: Optional[int] = Query(None),
    limit: int                  = Query(30),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Admin-only cross-tenant rollout job listing (the /all suffix is
    intentional — optionally filter by workspace_id, but seeing every
    workspace's jobs requires admin/superadmin)."""
    from app.models.template import RolloutJob
    q = db.query(RolloutJob)
    if workspace_id is not None:
        assert_workspace_access(workspace_id, current_user, db)
        q = q.filter(RolloutJob.workspace_id == workspace_id)
    else:
        from app.core.tenant import accessible_workspace_ids
        allowed = accessible_workspace_ids(current_user, db)
        if allowed is not None:  # admin của khách: chỉ job của website khách mình
            q = q.filter(RolloutJob.workspace_id.in_(allowed or [-1]))
    rows = q.order_by(RolloutJob.created_at.desc()).limit(limit).all()
    return {
        "success": True,
        "jobs": [
            {
                "id":            r.id,
                "name":          r.name,
                "mode":          r.mode,
                "status":        r.status,
                "dry_run":       r.dry_run,
                "total_targets": r.total_targets,
                "succeeded":     r.succeeded,
                "failed":        r.failed_count,
                "created_at":    r.created_at.isoformat() if r.created_at else None,
                "completed_at":  r.completed_at.isoformat() if r.completed_at else None,
            }
            for r in rows
        ],
    }


@router.post("/tpl/rollout/{job_id}/cancel")
async def rollout_cancel(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    from app.models.template import RolloutJob
    job = db.query(RolloutJob).filter(RolloutJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    assert_workspace_access(job.workspace_id, current_user)
    if job.status in ("pending",):
        job.status = "cancelled"
        db.commit()
    return {"success": True, "status": job.status}


@router.get("/tpl/rollout/{job_id}/audit")
async def rollout_audit_log(
    job_id: int,
    limit: int = Query(200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Immutable audit trail for a rollout job."""
    from app.models.template import RolloutJob, RolloutAuditEntry
    job = db.query(RolloutJob).filter(RolloutJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Rollout job not found")
    assert_workspace_access(job.workspace_id, current_user)
    rows = (
        db.query(RolloutAuditEntry)
        .filter(RolloutAuditEntry.rollout_id == job_id)
        .order_by(RolloutAuditEntry.logged_at)
        .limit(limit)
        .all()
    )
    return {
        "success": True,
        "entries": [
            {
                "id":          r.id,
                "site_url":    r.site_url,
                "action":      r.action,
                "issue_key":   r.issue_key,
                "detail":      r.detail,
                "success":     r.success,
                "logged_at":   r.logged_at.isoformat() if r.logged_at else None,
            }
            for r in rows
        ],
    }


@router.get("/tpl/rollout/{job_id}/export")
async def rollout_export(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Download all generated files from a completed rollout as a ZIP (base64)."""
    import base64
    from app.models.template import RolloutJob
    from app.services.rollout_engine import export_rollout_bundle
    job = db.query(RolloutJob).filter(RolloutJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Rollout job not found")
    assert_workspace_access(job.workspace_id, current_user)
    try:
        raw = export_rollout_bundle(job_id, db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {
        "success":    True,
        "filename":   f"rollout-{job_id}-bundle.zip",
        "size_bytes": len(raw),
        "data_base64": base64.b64encode(raw).decode("ascii"),
    }
