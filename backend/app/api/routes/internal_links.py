"""
GenSeo AI — Internal Link Automation API  ★  v2.0
=====================================================
Endpoints for discovering, reviewing, and applying internal links.
v2.0: Added approve-apply 1-click + scan progress polling.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel

from app.services.publication_permission import assert_publication_admin_mfa, publication_check
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/internal-links", tags=["Internal Link Automation"])


class DiscoverRequest(BaseModel):
    workspace_id: int
    target_url: str


# ── Discover for a single target URL ────────────────────────────────

@router.post("/discover")
async def discover_links(req: DiscoverRequest, current_user: User = Depends(get_current_active_user)):
    """Discover internal link opportunities for a target URL."""
    assert_workspace_access(req.workspace_id, current_user)
    from app.services.internal_link_discovery import link_discovery
    result = await link_discovery.discover_for_target(req.workspace_id, req.target_url)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


# ── Discover for ALL top pages ──────────────────────────────────────

@router.post("/discover-all/{workspace_id}")
async def discover_all(workspace_id: int = Depends(require_workspace_access)):
    """Start a scan of the top 10 pages. Returns immediately; poll scan-progress.

    Running it inline meant the proxy closed the connection after ~60s and the
    scan was cancelled half-finished, leaving the UI spinning forever.
    """
    from app.services.internal_link_discovery import link_discovery
    return link_discovery.start_scan(workspace_id)


# ── Get scan progress (for progress bar polling) ───────────────────

@router.get("/scan-progress/{workspace_id}")
async def scan_progress(workspace_id: int = Depends(require_workspace_access)):
    """Get current scan progress from Redis for real-time UI."""
    from app.services.internal_link_discovery import link_discovery
    return link_discovery.get_scan_progress(workspace_id)


# ── List opportunities ──────────────────────────────────────────────

@router.get("/list/{workspace_id}")
async def list_opportunities(
    workspace_id: int = Depends(require_workspace_access),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=5, le=100),
):
    from app.services.internal_link_discovery import link_discovery
    return await link_discovery.get_opportunities(workspace_id, status, page, per_page)


# ── Update status (approve / reject / apply) ────────────────────────

ALLOWED_STATUSES = {"pending", "approved", "rejected", "applied"}


@router.post("/update/{opp_id}")
async def update_status(opp_id: int, status: str = Query("approved"), current_user: User = Depends(get_current_active_user)):
    assert_publication_admin_mfa(current_user)
    # Unvalidated, this wrote any string into the status column, which then
    # never matched a dashboard filter and silently skewed the summary counts.
    if status == "applied":
        # Không cho endpoint status-only tuyên bố đã áp dụng. Việc ghi link thật
        # phải đi qua /approve-apply, nơi WordPress được gọi và kết quả được ghi.
        raise HTTPException(status_code=409, detail="Không thể đặt trạng thái applied trực tiếp; dùng approve-apply để ghi link thật vào CMS")
    if status not in ALLOWED_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Trạng thái không hợp lệ: '{status}'. Chỉ nhận: {', '.join(sorted(ALLOWED_STATUSES))}",
        )
    from app.models.database import SessionLocal
    from app.models.internal_link import InternalLinkOpportunity
    db = SessionLocal()
    try:
        opp = db.query(InternalLinkOpportunity).filter(InternalLinkOpportunity.id == opp_id).first()
        if not opp:
            raise HTTPException(status_code=404, detail="Opportunity not found")
        assert_workspace_access(opp.workspace_id, current_user)
    finally:
        db.close()

    from app.services.internal_link_discovery import link_discovery
    result = await link_discovery.update_status(opp_id, status)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result


# ── Broken internal link repair ──────────────────────────────────────

class LinkRepairRequest(BaseModel):
    slugs: list[str]


def _repair_workspace(workspace_id: int):
    """Load the workspace for a repair call, or 404."""
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace
    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace không tồn tại")
        db.expunge(ws)
        return ws
    finally:
        db.close()


@router.post("/link-repair/scan/{workspace_id}")
async def link_repair_scan(workspace_id: int = Depends(require_workspace_access)):
    """Preview only — lists the dead internal links and what they would become.

    This endpoint never writes. Applying is a separate, explicit call.
    """
    from app.services.cms_link_repair import scan_broken_links
    result = await scan_broken_links(_repair_workspace(workspace_id))
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.post("/link-repair/apply/{workspace_id}")
async def link_repair_apply(
    req: LinkRepairRequest,
    workspace_id: int = Depends(require_workspace_access),
    current_user: User = Depends(get_current_active_user),
):
    """Start rewriting the dead hrefs in the named articles. This WRITES.

    Returns immediately — writing 300 articles takes minutes, and an inline
    request would be cut off by the proxy partway through. Poll
    /link-repair/progress for the outcome.
    """
    assert_publication_admin_mfa(current_user)
    assert_workspace_access(workspace_id, current_user)
    from app.models.database import SessionLocal
    with SessionLocal() as db:
        publication_check(db, workspace_id)()
    if not req.slugs:
        raise HTTPException(status_code=400, detail="Chưa chọn bài viết nào để sửa.")
    from app.services.cms_link_repair import start_repair
    logger.info("INTERNAL_LINK_REPAIR actor=%s workspace=%s", current_user.id, workspace_id)
    result = start_repair(workspace_id, req.slugs)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error"))
    return result


@router.get("/link-repair/progress/{workspace_id}")
async def link_repair_progress(workspace_id: int = Depends(require_workspace_access)):
    """Progress of the running (or last) repair run."""
    from app.services.cms_link_repair import get_repair_progress
    return get_repair_progress(workspace_id)


# ── Approve & Apply — 1-click link insertion ─────────────────────────

@router.post("/approve-apply/{opp_id}")
async def approve_and_apply(opp_id: int, current_user: User = Depends(get_current_active_user)):
    """
    1-click: Approve the opportunity AND insert the link into WordPress.
    Returns result with apply_note explaining what happened.
    """
    assert_publication_admin_mfa(current_user)
    from app.models.database import SessionLocal
    from app.models.internal_link import InternalLinkOpportunity
    db = SessionLocal()
    try:
        opp = db.query(InternalLinkOpportunity).filter(InternalLinkOpportunity.id == opp_id).first()
        if not opp:
            raise HTTPException(status_code=404, detail="Opportunity not found")
        assert_workspace_access(opp.workspace_id, current_user)
    finally:
        db.close()

    from app.services.internal_link_discovery import link_discovery
    try:
        result = await link_discovery.approve_and_apply(opp_id, workspace_id=opp.workspace_id)
    except HTTPException as exc:
        logger.info("INTERNAL_LINK_APPLY_BLOCKED actor=%s workspace=%s opportunity=%s http=%s",
                    current_user.id, opp.workspace_id, opp_id, exc.status_code)
        raise
    logger.info("INTERNAL_LINK_APPLY actor=%s workspace=%s opportunity=%s success=%s",
                current_user.id, opp.workspace_id, opp_id, bool(result.get("success")))
    if not result.get("success"):
        raise HTTPException(409, "internal_link_not_applied")
    return result
