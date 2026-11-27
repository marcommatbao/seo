"""
GenSeo AI — Social Backlink Hub API Routes  ★  v2.0
=====================================================
Dashboard, CRUD, Platform Stats, Top Pages, Anchor Analysis, Crawl Now.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from typing import Optional

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.services.social_backlink_service import SocialBacklinkService

logger = logging.getLogger(__name__)
router = APIRouter()


# ══════════════════════════════════════════════════
#  Tab 1: Dashboard (Tổng quan)
# ══════════════════════════════════════════════════

@router.get("/dashboard/{workspace_id}")
def get_dashboard(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """6 KPI cards + trend chart + platform donut + recent activity."""
    return SocialBacklinkService.get_dashboard(db, workspace_id)


# ══════════════════════════════════════════════════
#  Tab 2: Backlinks CRUD
# ══════════════════════════════════════════════════

@router.get("/backlinks")
def list_backlinks(
    workspace_id: int = Depends(require_workspace_access),
    platform_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    da_min: Optional[int] = None,
    da_max: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """Full table with search, filter, sort."""
    return SocialBacklinkService.list_backlinks(
        db, workspace_id,
        platform_id=platform_id, status=status,
        search=search, da_min=da_min, da_max=da_max,
    )


@router.post("/backlinks")
def create_backlink(
    workspace_id: int = Depends(require_workspace_access),
    platform_id: int = Query(...),
    profile_url: str = Query(...),
    target_url: str = Query("/"),
    anchor_text: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Add a new social backlink."""
    link = SocialBacklinkService.create_backlink(
        db, workspace_id, platform_id, profile_url, target_url, anchor_text
    )
    return {"success": True, "id": link.id}


@router.delete("/backlinks/{link_id}")
def delete_backlink(link_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    from app.models.social_backlink import SocialBacklink
    link = db.query(SocialBacklink).filter(SocialBacklink.id == link_id).first()
    if link:
        assert_workspace_access(link.workspace_id, current_user)
    return SocialBacklinkService.delete_backlink(db, link_id)


# ══════════════════════════════════════════════════
#  Tab 3: Platforms
# ══════════════════════════════════════════════════

@router.get("/platforms")
def get_platforms(db: Session = Depends(get_db)):
    """All supported social platforms."""
    platforms = SocialBacklinkService.get_platforms(db)
    return [
        {
            "id": p.id, "name": p.name, "domain": p.domain,
            "default_da": p.default_da, "link_type": p.link_type,
            "category": p.category, "icon_name": p.icon_name,
            "market": p.market, "is_active": p.is_active,
        }
        for p in platforms
    ]


@router.get("/platform-stats/{workspace_id}")
def get_platform_stats(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Per-platform KPI cards + chart data."""
    return SocialBacklinkService.get_platform_stats(db, workspace_id)


# ══════════════════════════════════════════════════
#  Tab 4: Top Pages
# ══════════════════════════════════════════════════

@router.get("/top-pages/{workspace_id}")
def get_top_pages(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Pages with most social backlinks + delta %."""
    return SocialBacklinkService.get_top_pages(db, workspace_id)


# ══════════════════════════════════════════════════
#  Tab 5: Anchor Text Analysis
# ══════════════════════════════════════════════════

@router.get("/anchor-analysis/{workspace_id}")
def get_anchor_analysis(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Anchor text distribution + type mix."""
    return SocialBacklinkService.get_anchor_analysis(db, workspace_id)


# ══════════════════════════════════════════════════
#  Crawl Now
# ══════════════════════════════════════════════════

@router.post("/crawl-now/{workspace_id}")
async def crawl_now(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Trigger synchronous index check for all social backlinks."""
    return await SocialBacklinkService.crawl_now(db, workspace_id)


@router.get("/index-doctor/{workspace_id}")
def get_index_diagnostics(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Diagnose non-indexed URLs and provide actionable solutions."""
    return SocialBacklinkService.diagnose_not_indexed(db, workspace_id)


# ══════════════════════════════════════════════════
#  Auto-Post

# ══════════════════════════════════════════════════

from pydantic import BaseModel

class AutoPostRequest(BaseModel):
    platform: str
    title: str
    content: str
    oauth_token: Optional[str] = None
    blog_identifier: Optional[str] = "genseo-ai.tumblr.com"

@router.post("/auto-post")
async def auto_post(req: AutoPostRequest):
    """Publish content directly to Blogger, Tumblr, etc."""
    from app.services.social_publisher import SocialPublisherService
    
    try:
        platform_lower = req.platform.lower()
        if platform_lower == "blogger":
            if not req.oauth_token:
                raise HTTPException(status_code=400, detail="Thiếu Blogger OAuth token")
            result = await SocialPublisherService.post_to_blogger(req.title, req.content, req.oauth_token)
            return result
        elif platform_lower == "tumblr":
            result = await SocialPublisherService.post_to_tumblr(req.title, req.content, req.blog_identifier)
            return result
        else:
            raise HTTPException(status_code=400, detail=f"Platform {req.platform} chưa hỗ trợ")
    except Exception as e:
        logger.error(f"Auto-post failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
