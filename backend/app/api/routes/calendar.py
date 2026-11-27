"""
GenSeo AI — Calendar API Routes  ★  Module 6 v5.0
=====================================================
Endpoints for Content Calendar management.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import require_platform_admin, require_workspace_access, assert_workspace_access, get_current_active_user, require_admin
from app.models.calendar import CalendarEntry, PublishLog
from app.models.workspace import Workspace
from app.schemas.calendar import (
    ApproveEntriesRequest,
    BatchGenerateRequest,
    BatchGenerateResponse,
    CalendarCreateMonth,
    CalendarEntryResponse,
    CalendarMonthResponse,
    EntryUpdateRequest,
    FrequencyRecommendation,
    PublishQueueStatus,
    SmartFrequencyRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════

def _entry_to_response(e: CalendarEntry) -> CalendarEntryResponse:
    return CalendarEntryResponse(
        id=e.id,
        workspace_id=e.workspace_id,
        title=e.title,
        keyword=e.keyword,
        cluster_id=e.cluster_id,
        cluster_name=e.cluster_name,
        content_type=e.content_type or "thong_tin",
        is_pillar=e.is_pillar or False,
        word_count_target=e.word_count_target or 1500,
        scheduled_date=e.scheduled_date,
        month=e.month or "",
        status=e.status or "draft",
        has_content=bool(e.content_html),
        meta_title=e.meta_title,
        meta_description=e.meta_description,
        focus_keyword=e.focus_keyword,
        featured_image_url=e.featured_image_url,
        in_content_images=e.in_content_images,
        internal_links=e.internal_links,
        seo_score=e.seo_score,
        eeat_score=e.eeat_score,
        wp_post_id=e.wp_post_id,
        wp_post_url=e.wp_post_url,
        published_at=e.published_at,
        error_message=e.error_message,
        retry_count=e.retry_count or 0,
        created_at=e.created_at,
    )


# ══════════════════════════════════════════════════════════════════════
#  Endpoints
# ══════════════════════════════════════════════════════════════════════

@router.post("/create-month", response_model=CalendarMonthResponse)
async def create_monthly_calendar(data: CalendarCreateMonth, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Tạo lịch đăng bài cho 1 tháng."""
    assert_workspace_access(data.workspace_id, current_user)
    from app.services.calendar_service import create_monthly_calendar as svc_create

    topics = [t.model_dump() for t in data.topics]
    try:
        entries = await svc_create(db, data.workspace_id, data.month, topics, data.auto_schedule)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    entry_responses = [_entry_to_response(e) for e in entries]
    return CalendarMonthResponse(
        workspace_id=data.workspace_id,
        month=data.month,
        total_entries=len(entry_responses),
        draft_count=sum(1 for e in entry_responses if e.status == "draft"),
        entries=entry_responses,
    )


@router.get("/{workspace_id}/{month}", response_model=CalendarMonthResponse)
def get_monthly_calendar(workspace_id: int = Depends(require_workspace_access), month: str = "", db: Session = Depends(get_db)):
    """Lấy lịch tháng."""
    entries = (
        db.query(CalendarEntry)
        .filter(CalendarEntry.workspace_id == workspace_id, CalendarEntry.month == month)
        .order_by(CalendarEntry.scheduled_date)
        .all()
    )
    responses = [_entry_to_response(e) for e in entries]
    return CalendarMonthResponse(
        workspace_id=workspace_id,
        month=month,
        total_entries=len(responses),
        draft_count=sum(1 for e in responses if e.status == "draft"),
        generated_count=sum(1 for e in responses if e.status == "generated"),
        approved_count=sum(1 for e in responses if e.status == "approved"),
        published_count=sum(1 for e in responses if e.status == "published"),
        error_count=sum(1 for e in responses if e.status == "error"),
        entries=responses,
    )


@router.get("/entry/{entry_id}", response_model=CalendarEntryResponse)
def get_entry(entry_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Lấy chi tiết 1 entry (bao gồm full content HTML)."""
    entry = db.query(CalendarEntry).filter(CalendarEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry không tồn tại")
    assert_workspace_access(entry.workspace_id, current_user)
    resp = _entry_to_response(entry)
    return resp


@router.get("/entry/{entry_id}/content")
def get_entry_content(entry_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Lấy nội dung HTML đầy đủ của entry."""
    entry = db.query(CalendarEntry).filter(CalendarEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry không tồn tại")
    assert_workspace_access(entry.workspace_id, current_user)
    return {
        "id": entry.id,
        "title": entry.title,
        "content_html": entry.content_html or "",
        "meta_title": entry.meta_title,
        "meta_description": entry.meta_description,
        "focus_keyword": entry.focus_keyword,
        "schema_jsonld": entry.schema_jsonld,
        "internal_links": entry.internal_links,
        "featured_image_url": entry.featured_image_url,
        "seo_score": entry.seo_score,
    }


@router.patch("/entry/{entry_id}", response_model=CalendarEntryResponse)
def update_entry(entry_id: int, data: EntryUpdateRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Chỉnh sửa 1 entry."""
    entry = db.query(CalendarEntry).filter(CalendarEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry không tồn tại")
    assert_workspace_access(entry.workspace_id, current_user)

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(entry, key, value)

    db.commit()
    db.refresh(entry)
    return _entry_to_response(entry)


@router.delete("/entry/{entry_id}")
def delete_entry(entry_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Xóa entry."""
    entry = db.query(CalendarEntry).filter(CalendarEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry không tồn tại")
    assert_workspace_access(entry.workspace_id, current_user)
    db.delete(entry)
    db.commit()
    return {"success": True, "message": f"Đã xóa entry '{entry.title}'"}


@router.post("/entry/{entry_id}/unpublish-remote")
async def unpublish_entry_remote(entry_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """
    Unpublish a published entry on the remote site. For Next.js workspaces it
    calls the custom-site contract POST /api/genseo/unpublish; for WordPress it
    only sets the local status (WP unpublish handled elsewhere). Non-destructive
    — keeps the entry, flips status to draft.
    """
    entry = db.query(CalendarEntry).filter(CalendarEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry không tồn tại")
    assert_workspace_access(entry.workspace_id, current_user)

    from app.models.workspace import Workspace
    ws = db.query(Workspace).filter(Workspace.id == entry.workspace_id).first()
    remote = {"attempted": False}
    if ws and (getattr(ws, "platform_type", "") == "nextjs") and ws.nextjs_api_url and ws.nextjs_api_key:
        from app.services.nextjs_publisher_service import unpublish_post_on_nextjs
        ext = str(getattr(entry, "article_id", None) or entry.id)
        remote = await unpublish_post_on_nextjs(
            api_url=ws.nextjs_api_url, api_key=ws.nextjs_api_key,
            external_id=ext, slug=entry.slug,
        )
        remote["attempted"] = True

    entry.status = "draft"
    db.commit()
    return {"success": True, "entry_id": entry_id, "status": "draft", "remote": remote}


@router.post("/batch-generate", response_model=BatchGenerateResponse)
async def batch_generate(data: BatchGenerateRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Batch generate nội dung cho các entries."""
    assert_workspace_access(data.workspace_id, current_user)
    from app.services.calendar_service import batch_generate_content

    result = await batch_generate_content(
        db, data.workspace_id, data.entry_ids or None,
        data.generate_images, data.inject_internal_links,
    )
    if not result.get("success", True):
        raise HTTPException(status_code=500, detail=result.get("error", "Unknown error"))

    # Re-fetch entries
    entries = db.query(CalendarEntry).filter(
        CalendarEntry.workspace_id == data.workspace_id,
    ).all()

    return BatchGenerateResponse(
        success=True,
        total_requested=result.get("total", 0),
        generated=result.get("generated", 0),
        failed=result.get("failed", 0),
        entries=[_entry_to_response(e) for e in entries if e.status in ("generated", "draft")],
        errors=result.get("errors", []),
    )


@router.post("/approve")
def approve_entries(data: ApproveEntriesRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Approve entries để vào queue publish."""
    assert_workspace_access(data.workspace_id, current_user)
    from app.services.calendar_service import approve_entries as svc_approve

    result = svc_approve(db, data.workspace_id, data.entry_ids or None, data.month)
    return result


@router.post("/smart-frequency", response_model=FrequencyRecommendation)
async def smart_frequency(data: SmartFrequencyRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """AI đề xuất tần suất đăng bài tối ưu."""
    assert_workspace_access(data.workspace_id, current_user)
    from app.services.calendar_service import smart_frequency_recommend

    result = await smart_frequency_recommend(
        db, data.workspace_id, data.niche, data.competitor_domains,
    )
    return FrequencyRecommendation(**result)


@router.post("/process-queue")
async def process_publish_queue(db: Session = Depends(get_db), _: User = Depends(require_platform_admin)):  # SaaS: thao tác toàn hệ thống → chỉ quản trị Mắt Bão
    """Manually trigger publish queue processing. Cross-workspace by design — admin only."""
    from app.services.publisher_service import process_publish_queue

    result = await process_publish_queue(db)
    return result


@router.post("/retry/{entry_id}")
async def retry_entry(entry_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Retry lại entry bị lỗi."""
    entry = db.query(CalendarEntry).filter(CalendarEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Entry không tồn tại")
    assert_workspace_access(entry.workspace_id, current_user)

    from app.services.publisher_service import retry_failed_entry

    result = await retry_failed_entry(db, entry_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", ""))
    return result


@router.get("/queue/{workspace_id}", response_model=PublishQueueStatus)
def get_queue_status(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Trạng thái publish queue."""
    approved = (
        db.query(CalendarEntry)
        .filter(CalendarEntry.workspace_id == workspace_id, CalendarEntry.status == "approved")
        .order_by(CalendarEntry.scheduled_date)
        .all()
    )

    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).date()
    published_today = (
        db.query(CalendarEntry)
        .filter(
            CalendarEntry.workspace_id == workspace_id,
            CalendarEntry.status == "published",
        )
        .all()
    )
    pub_today = sum(1 for e in published_today if e.published_at and e.published_at.date() == today)

    errors_today = (
        db.query(CalendarEntry)
        .filter(
            CalendarEntry.workspace_id == workspace_id,
            CalendarEntry.status == "error",
        )
        .count()
    )

    return PublishQueueStatus(
        workspace_id=workspace_id,
        total_in_queue=len(approved),
        next_publish=approved[0].scheduled_date if approved else None,
        next_title=approved[0].title if approved else None,
        published_today=pub_today,
        errors_today=errors_today,
    )
