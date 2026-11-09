"""
GenSeo AI — Backlink Monitor Routes  ★  Module 7 v6.0
=======================================================
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.services import backlink_service
from app.schemas.backlink import (
    BacklinkDashboardResponse, CompetitorGapRequest, CompetitorGapResponse,
    DisavowFileResponse, OutreachRequest, OutreachEmailResponse, ScanBacklinksRequest,
)
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/profile/{workspace_id}")
async def get_profile(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Lấy backlink profile overview."""
    from app.models.backlink import BacklinkProfile
    profile = db.query(BacklinkProfile).filter(
        BacklinkProfile.workspace_id == workspace_id
    ).first()
    if not profile:
        return {"workspace_id": workspace_id, "total_backlinks": 0, "health_score": 0,
                "note": "Chưa scan — Bấm 'Scan Backlinks' để bắt đầu"}
    return profile


@router.post("/scan")
async def scan_backlinks(req: ScanBacklinksRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Trigger full backlink scan via DataForSEO."""
    assert_workspace_access(req.workspace_id, current_user)
    return await backlink_service.scan_backlink_profile(db, req.workspace_id)


@router.get("/new/{workspace_id}")
async def get_new_links(workspace_id: int = Depends(require_workspace_access), days: int = 7, db: Session = Depends(get_db)):
    """Lấy backlinks mới trong N ngày."""
    return await backlink_service.get_new_links(db, workspace_id, days)


@router.get("/all/{workspace_id}")
async def get_all_links(workspace_id: int = Depends(require_workspace_access), limit: int = 300, db: Session = Depends(get_db)):
    """Toàn bộ backlink đã tải về (gồm cả link không mới/không mất)."""
    return await backlink_service.get_all_links(db, workspace_id, limit)


@router.get("/lost/{workspace_id}")
async def get_lost_links(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Lấy backlinks đã mất."""
    return await backlink_service.get_lost_links(db, workspace_id)


@router.get("/toxic/{workspace_id}")
async def get_toxic_links(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Lấy danh sách toxic links."""
    return await backlink_service.detect_toxic_links(db, workspace_id)


@router.get("/disavow/{workspace_id}")
def get_disavow_file(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Tạo file disavow.txt cho GSC."""
    content = backlink_service.generate_disavow_file(db, workspace_id)
    return {"workspace_id": workspace_id, "content": content}


@router.post("/outreach")
async def generate_outreach(req: OutreachRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """AI tạo email outreach phục hồi backlink."""
    assert_workspace_access(req.workspace_id, current_user)
    result = await backlink_service.generate_outreach_email(
        db, req.workspace_id, req.source_domain, req.target_url
    )
    return result


@router.post("/competitor-gap")
async def competitor_gap(req: CompetitorGapRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Phân tích backlink gap vs competitors."""
    assert_workspace_access(req.workspace_id, current_user)
    gaps = await backlink_service.analyze_competitor_gap(
        db, req.workspace_id, req.competitor_domains
    )
    return {"workspace_id": req.workspace_id, "gaps": gaps}


@router.get("/dashboard/{workspace_id}")
async def backlink_dashboard(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Tổng hợp dashboard Module 7."""
    from app.models.backlink import BacklinkProfile
    profile = db.query(BacklinkProfile).filter(
        BacklinkProfile.workspace_id == workspace_id
    ).first()
    new_links = await backlink_service.get_new_links(db, workspace_id)
    lost_links = await backlink_service.get_lost_links(db, workspace_id)
    toxic_links = await backlink_service.detect_toxic_links(db, workspace_id)

    return {
        "profile": profile,
        "new_links": new_links[:20],
        "lost_links": lost_links[:20],
        "toxic_links": toxic_links[:20],
        "total_new": len(new_links),
        "total_lost": len(lost_links),
        "total_toxic": len(toxic_links),
    }
