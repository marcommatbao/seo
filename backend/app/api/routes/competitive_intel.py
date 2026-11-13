"""
GenSeo AI — Competitive Intelligence Routes  ★  Module 14
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

from app.models.database import SessionLocal
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.models.competitive_intel import (
    CompetitorWatch, SerpShareOfVoice, KeywordTrend, ContentGap,
)
from app.schemas.competitive_intel import (
    AddCompetitorRequest, ScanCompetitorRequest,
    CalculateSOVRequest, ScanTrendsRequest,
    FindGapsRequest, QueueGapRequest,
)
from app.services.competitive_intel_service import (
    CompetitorRadarService, SerpSOVService,
    PredictiveKeywordService, ContentGapService,
)

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ═══════════ 14A — Competitor Radar ═══════════

@router.post("/radar/add-competitor")
async def add_competitor(data: AddCompetitorRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    return await CompetitorRadarService.add_competitor(
        data.workspace_id, data.competitor_domain, data.competitor_name,
        data.rss_url, data.sitemap_url, db
    )


@router.post("/radar/scan")
async def scan_competitors(data: ScanCompetitorRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    return await CompetitorRadarService.scan_competitors(data.workspace_id, db)


@router.get("/radar/competitors")
def list_competitors(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Danh sách đối thủ ĐANG THEO DÕI (dòng cấu hình, chưa có bài phát hiện).

    Trước đây không có endpoint nào trả về danh sách này: /radar/detections lọc
    content_title IS NOT NULL nên chỉ hiện bài đã phát hiện. Thêm đối thủ xong
    màn hình vẫn trống trơn, người dùng tưởng là không lưu được.
    """
    from app.services.competitive_intel_service import normalize_competitor_domain
    rows = db.query(CompetitorWatch).filter(
        CompetitorWatch.workspace_id == workspace_id,
        CompetitorWatch.content_title.is_(None),
    ).order_by(CompetitorWatch.id.desc()).all()
    return [{
        "id": r.id,
        "competitor_domain": r.competitor_domain,
        "competitor_name": r.competitor_name,
        "rss_url": r.rss_url,
        "sitemap_url": r.sitemap_url,
        # Dòng lưu trước bản vá có thể là cả URL — đánh dấu để giao diện nói được.
        "malformed": normalize_competitor_domain(r.competitor_domain) != (r.competitor_domain or ""),
    } for r in rows]


@router.delete("/radar/competitors/{competitor_id}")
def delete_competitor(competitor_id: int, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Bỏ theo dõi một đối thủ."""
    row = db.query(CompetitorWatch).filter(
        CompetitorWatch.id == competitor_id,
        CompetitorWatch.workspace_id == workspace_id,
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Không tìm thấy đối thủ này")
    db.delete(row)
    db.commit()
    return {"deleted": competitor_id}


@router.get("/radar/detections")
def list_detections(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(CompetitorWatch).filter(
        CompetitorWatch.workspace_id == workspace_id,
        CompetitorWatch.content_title.isnot(None),
    ).order_by(CompetitorWatch.detected_at.desc()).all()


# ═══════════ 14B — SERP Share of Voice ═══════════

@router.post("/sov/calculate")
async def calculate_sov(data: CalculateSOVRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    return await SerpSOVService.calculate_sov(data.workspace_id, data.period, db)


@router.get("/sov/history")
def sov_history(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(SerpShareOfVoice).filter(
        SerpShareOfVoice.workspace_id == workspace_id
    ).order_by(SerpShareOfVoice.created_at.desc()).all()


# ═══════════ 14C — Keyword Trends ═══════════

@router.post("/trends/scan")
async def scan_trends(data: ScanTrendsRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    return await PredictiveKeywordService.scan_trends(data.workspace_id, data.keywords, db)


@router.get("/trends/list")
def list_trends(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(KeywordTrend).filter(
        KeywordTrend.workspace_id == workspace_id
    ).order_by(KeywordTrend.volume_change_pct.desc()).all()


# ═══════════ 14D — Content Gap ═══════════

@router.post("/gaps/find")
async def find_gaps(data: FindGapsRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    import traceback
    try:
        return await ContentGapService.find_gaps(data.workspace_id, data.competitor_domain, db)
    except Exception as e:
        logger.error("find_gaps error ws=%s: %s\n%s", data.workspace_id, e, traceback.format_exc())
        return {"gaps_found": 0, "gaps": [], "error": str(e)}


@router.post("/gaps/queue")
async def queue_gap(data: QueueGapRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    gap = db.query(ContentGap).filter(ContentGap.id == data.gap_id).first()
    if not gap:
        raise HTTPException(status_code=404, detail="Gap not found")
    assert_workspace_access(gap.workspace_id, current_user)
    result = await ContentGapService.queue_to_calendar(data.gap_id, db)
    if result.get("code") == "not_implemented":
        raise HTTPException(status_code=501, detail=result["error"])
    return result


@router.get("/gaps/list")
def list_gaps(workspace_id: int = Depends(require_workspace_access), status: str = "", db: Session = Depends(get_db)):
    q = db.query(ContentGap).filter(ContentGap.workspace_id == workspace_id)
    if status:
        q = q.filter(ContentGap.status == status)
    return q.order_by(ContentGap.priority_score.desc()).all()
