"""
GenSeo AI — Content Calendar API  ★  v8.0
============================================
CRUD + drag-drop + auto-populate + overdue detection.
Pipeline: idea → outline → writing → review → scheduled → published.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, extract

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.models.content_calendar import (
    ContentItem,
    ContentStatusHistory,
    ContentComment,
    ContentCalendarSettings,
)
from app.schemas.content_calendar import (
    ContentItemCreate,
    ContentItemUpdate,
    ContentItemResponse,
    DragDropUpdate,
    BulkStatusUpdate,
    BulkAssignUpdate,
    CommentCreate,
    CommentResponse,
    StatusHistoryResponse,
    CalendarSettingsUpdate,
    CalendarSettingsResponse,
    AutoPopulateRequest,
    VALID_STATUSES,
    STATUS_LABELS,
    STATUS_COLORS,
    STATUS_ICONS,
    PAGE_TYPE_COLORS,
    PRIORITY_COLORS,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════

def _serialize(item: ContentItem) -> dict:
    """Convert model to response dict with computed fields."""
    d = item.to_dict()
    d["status_label"] = STATUS_LABELS.get(item.status, item.status)
    d["status_color"] = STATUS_COLORS.get(item.status, "#6b7280")
    d["status_icon"] = STATUS_ICONS.get(item.status, "Lightbulb")
    d["page_type_color"] = PAGE_TYPE_COLORS.get(item.page_type, "#6b7280")
    d["priority_color"] = PRIORITY_COLORS.get(item.priority, "#3b82f6")
    return d


def _get_or_create_settings(db: Session, workspace_id: int) -> ContentCalendarSettings:
    """Get settings, create with defaults if not exists."""
    s = db.query(ContentCalendarSettings).filter(
        ContentCalendarSettings.workspace_id == workspace_id
    ).first()
    if not s:
        s = ContentCalendarSettings(workspace_id=workspace_id)
        db.add(s)
        db.commit()
        db.refresh(s)
    return s


def _get_working_days(year: int, month: int, working_days: list) -> list:
    """Get all working dates in a month."""
    result = []
    d = date(year, month, 1)
    while d.month == month:
        if (d.weekday() + 1) in working_days:
            result.append(d)
        d += timedelta(1)
    return result


def _estimate_traffic(search_volume: int, difficulty: int) -> int:
    """Estimate monthly traffic based on keyword metrics."""
    ctr = 0.30 if difficulty < 30 else 0.15 if difficulty < 60 else 0.05
    return int(search_volume * ctr)


VN_DAY_NAMES = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
VN_MONTH_NAMES = [
    "", "Tháng 1", "Tháng 2", "Tháng 3", "Tháng 4", "Tháng 5", "Tháng 6",
    "Tháng 7", "Tháng 8", "Tháng 9", "Tháng 10", "Tháng 11", "Tháng 12",
]


# ══════════════════════════════════════════════════════════════════════
#  1. MONTHLY VIEW
# ══════════════════════════════════════════════════════════════════════

@router.get("/month/{year}/{month}")
def get_month_view(
    year: int,
    month: int,
    workspace_id: int = Depends(require_workspace_access),
    assigned_to: Optional[int] = None,
    page_type: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Lấy toàn bộ data cho Monthly calendar view."""
    settings = _get_or_create_settings(db, workspace_id)

    # Calculate calendar range (full weeks)
    first_day = date(year, month, 1)
    if month == 12:
        last_day = date(year + 1, 1, 1) - timedelta(1)
    else:
        last_day = date(year, month + 1, 1) - timedelta(1)

    # Extend to cover full weeks (Mon-Sun)
    cal_start = first_day - timedelta(days=first_day.weekday())
    cal_end = last_day + timedelta(days=(6 - last_day.weekday()))

    # Query items in calendar range
    query = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.scheduled_date >= cal_start,
        ContentItem.scheduled_date <= cal_end,
        ContentItem.status != "cancelled",
    )
    if assigned_to:
        query = query.filter(ContentItem.assigned_to == assigned_to)
    if page_type:
        query = query.filter(ContentItem.page_type == page_type)
    if status:
        query = query.filter(ContentItem.status == status)
    if priority:
        query = query.filter(ContentItem.priority == priority)

    items = query.order_by(
        ContentItem.scheduled_date, ContentItem.priority.desc()
    ).all()

    # Group by date
    items_by_date = {}
    for item in items:
        key = item.scheduled_date.isoformat() if item.scheduled_date else ""
        items_by_date.setdefault(key, []).append(item)

    # Build weeks
    today = date.today()
    working_days = settings.working_days or [1, 2, 3, 4, 5]
    weeks = []
    cursor = cal_start

    while cursor <= cal_end:
        week = []
        for _ in range(7):
            day_items = items_by_date.get(cursor.isoformat(), [])
            week.append({
                "date": cursor.isoformat(),
                "day_name": VN_DAY_NAMES[cursor.weekday()],
                "is_current_month": cursor.month == month,
                "is_today": cursor == today,
                "is_working_day": (cursor.weekday() + 1) in working_days,
                "items": [_serialize(i) for i in day_items],
                "overdue_count": sum(1 for i in day_items if i.is_overdue),
            })
            cursor += timedelta(1)
        weeks.append(week)

    # Month stats
    month_items = [i for i in items if i.scheduled_date and i.scheduled_date.month == month]
    target = (settings.target_per_week or 3) * len(weeks)

    stats = {
        "total": len(month_items),
        "idea": sum(1 for i in month_items if i.status == "idea"),
        "outline": sum(1 for i in month_items if i.status == "outline"),
        "writing": sum(1 for i in month_items if i.status == "writing"),
        "review": sum(1 for i in month_items if i.status == "review"),
        "scheduled": sum(1 for i in month_items if i.status == "scheduled"),
        "published": sum(1 for i in month_items if i.status == "published"),
        "overdue": sum(1 for i in month_items if i.is_overdue),
        "target": target,
    }

    return {
        "workspace_id": workspace_id,
        "year": year,
        "month": month,
        "month_label": f"{VN_MONTH_NAMES[month]} {year}",
        "weeks": weeks,
        "stats": stats,
    }


# ══════════════════════════════════════════════════════════════════════
#  2. WEEKLY VIEW
# ══════════════════════════════════════════════════════════════════════

@router.get("/week")
def get_week_view(
    workspace_id: int = Depends(require_workspace_access),
    start_date: str = Query(..., description="YYYY-MM-DD (Monday)"),
    assigned_to: Optional[int] = None,
    page_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Lấy data cho Weekly view — 7 ngày chi tiết."""
    start = date.fromisoformat(start_date)
    end = start + timedelta(days=6)

    query = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.scheduled_date >= start,
        ContentItem.scheduled_date <= end,
        ContentItem.status != "cancelled",
    )
    if assigned_to:
        query = query.filter(ContentItem.assigned_to == assigned_to)
    if page_type:
        query = query.filter(ContentItem.page_type == page_type)

    items = query.order_by(ContentItem.scheduled_date, ContentItem.scheduled_time).all()

    days = []
    for i in range(7):
        d = start + timedelta(i)
        day_items = [item for item in items if item.scheduled_date == d]
        days.append({
            "date": d.isoformat(),
            "day_name": VN_DAY_NAMES[d.weekday()],
            "is_today": d == date.today(),
            "is_weekend": d.weekday() >= 5,
            "items": [_serialize(i) for i in day_items],
        })

    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "days": days,
        "stats": {
            "total": len(items),
            "published": sum(1 for i in items if i.status == "published"),
            "overdue": sum(1 for i in items if i.is_overdue),
        },
    }


# ══════════════════════════════════════════════════════════════════════
#  3. LIST VIEW
# ══════════════════════════════════════════════════════════════════════

@router.get("/list")
def get_list_view(
    workspace_id: int = Depends(require_workspace_access),
    status: Optional[str] = None,
    page_type: Optional[str] = None,
    assigned_to: Optional[int] = None,
    priority: Optional[str] = None,
    search: Optional[str] = None,
    overdue_only: bool = False,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    page: int = 1,
    per_page: int = 30,
    sort_by: str = "scheduled_date",
    sort_dir: str = "asc",
    db: Session = Depends(get_db),
):
    """List view với đầy đủ filter + sort + search + pagination."""
    query = db.query(ContentItem).filter(ContentItem.workspace_id == workspace_id)

    if status:
        query = query.filter(ContentItem.status == status)
    if page_type:
        query = query.filter(ContentItem.page_type == page_type)
    if assigned_to:
        query = query.filter(ContentItem.assigned_to == assigned_to)
    if priority:
        query = query.filter(ContentItem.priority == priority)
    if overdue_only:
        query = query.filter(ContentItem.is_overdue == True)  # noqa: E712
    if search:
        query = query.filter(or_(
            ContentItem.title.ilike(f"%{search}%"),
            ContentItem.target_keyword.ilike(f"%{search}%"),
        ))
    if date_from:
        query = query.filter(ContentItem.scheduled_date >= date.fromisoformat(date_from))
    if date_to:
        query = query.filter(ContentItem.scheduled_date <= date.fromisoformat(date_to))

    # Sort
    sort_col = getattr(ContentItem, sort_by, ContentItem.scheduled_date)
    if sort_dir == "desc":
        query = query.order_by(sort_col.desc())
    else:
        query = query.order_by(sort_col.asc())

    total = query.count()
    items = query.offset((page - 1) * per_page).limit(per_page).all()

    return {
        "items": [_serialize(i) for i in items],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": max(1, -(-total // per_page)),
    }


# ══════════════════════════════════════════════════════════════════════
#  4. PIPELINE / KANBAN VIEW
# ══════════════════════════════════════════════════════════════════════

@router.get("/pipeline")
def get_pipeline_view(
    workspace_id: int = Depends(require_workspace_access),
    assigned_to: Optional[int] = None,
    page_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Kanban pipeline — group items by status stage."""
    query = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.status != "cancelled",
    )
    if assigned_to:
        query = query.filter(ContentItem.assigned_to == assigned_to)
    if page_type:
        query = query.filter(ContentItem.page_type == page_type)

    items = query.order_by(ContentItem.priority.desc(), ContentItem.scheduled_date).all()

    # Group by status
    stages = []
    for status in VALID_STATUSES:
        if status == "cancelled":
            continue
        stage_items = [i for i in items if i.status == status]
        stages.append({
            "status": status,
            "label": STATUS_LABELS.get(status, status),
            "color": STATUS_COLORS.get(status, "#6b7280"),
            "icon": STATUS_ICONS.get(status, "Lightbulb"),
            "count": len(stage_items),
            "items": [_serialize(i) for i in stage_items],
        })

    return {
        "workspace_id": workspace_id,
        "stages": stages,
        "total": len(items),
    }


# ══════════════════════════════════════════════════════════════════════
#  5. CRUD OPERATIONS
# ══════════════════════════════════════════════════════════════════════

@router.post("/items")
def create_item(
    body: ContentItemCreate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Tạo bài mới trên Calendar."""
    # Validate status
    if body.status not in VALID_STATUSES:
        raise HTTPException(400, f"Invalid status: {body.status}")

    # Auto-calculate deadline
    deadline = body.deadline_date
    if body.scheduled_date and not deadline:
        settings = _get_or_create_settings(db, workspace_id)
        deadline_days = settings.default_deadline_days or 2
        deadline = body.scheduled_date - timedelta(days=deadline_days)

    # Check overdue
    today = date.today()
    is_overdue = bool(
        deadline and deadline < today
        and body.status not in ("published", "cancelled")
    )

    item = ContentItem(
        workspace_id=workspace_id,
        title=body.title,
        description=body.description,
        slug=None,
        source=body.source,
        article_id=body.article_id,
        cluster_id=body.cluster_id,
        target_keyword=body.target_keyword,
        page_type=body.page_type,
        content_type=body.content_type,
        status=body.status,
        priority=body.priority,
        scheduled_date=body.scheduled_date,
        scheduled_time=body.scheduled_time,
        deadline_date=deadline,
        is_overdue=is_overdue,
        assigned_to=body.assigned_to,
        assigned_to_name=body.assigned_to_name,
        reviewer_id=body.reviewer_id,
        reviewer_name=body.reviewer_name,
        target_url=body.target_url,
        estimated_traffic=body.estimated_traffic,
        difficulty=body.difficulty,
        search_volume=body.search_volume,
        notes=body.notes,
        tags=body.tags,
        labels=body.labels,
        word_count_target=body.word_count_target,
    )
    db.add(item)
    db.flush()

    # Log initial status
    history = ContentStatusHistory(
        item_id=item.id,
        workspace_id=workspace_id,
        from_status=None,
        to_status=body.status,
        note="Tạo mới",
    )
    db.add(history)
    db.commit()
    db.refresh(item)

    return _serialize(item)


@router.get("/items/{item_id}")
def get_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Lấy chi tiết 1 bài viết."""
    item = db.query(ContentItem).filter(ContentItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Content item not found")
    assert_workspace_access(item.workspace_id, current_user)
    return _serialize(item)


@router.patch("/items/{item_id}")
def update_item(
    item_id: int,
    body: ContentItemUpdate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Cập nhật thông tin bài viết (partial update)."""
    item = db.query(ContentItem).filter(ContentItem.id == item_id, ContentItem.workspace_id == workspace_id).first()
    if not item:
        raise HTTPException(404, "Content item not found")

    old_status = item.status
    updates = body.model_dump(exclude_unset=True)

    for key, value in updates.items():
        setattr(item, key, value)

    # Log status change
    new_status = updates.get("status")
    if new_status and new_status != old_status:
        if new_status not in VALID_STATUSES:
            raise HTTPException(400, f"Invalid status: {new_status}")

        history = ContentStatusHistory(
            item_id=item_id,
            workspace_id=workspace_id,
            from_status=old_status,
            to_status=new_status,
        )
        db.add(history)

        # Auto-set published_at
        if new_status == "published" and not item.published_at:
            item.published_at = datetime.now(timezone.utc)

        # Send notification
        try:
            from app.services.calendar_notifications import send_status_change_notification
            send_status_change_notification(db, item, old_status, new_status)
        except Exception as e:
            logger.warning("Status change notification failed: %s", e)

    # Recalculate overdue
    if item.deadline_date:
        item.is_overdue = bool(
            item.deadline_date < date.today()
            and item.status not in ("published", "cancelled")
        )

    db.commit()
    db.refresh(item)
    return _serialize(item)


@router.delete("/items/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Soft delete → status cancelled."""
    item = db.query(ContentItem).filter(ContentItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Content item not found")
    assert_workspace_access(item.workspace_id, current_user)
    item.status = "cancelled"
    db.commit()
    return {"success": True, "message": f"Đã hủy: '{item.title}'"}


# ══════════════════════════════════════════════════════════════════════
#  6. DRAG & DROP
# ══════════════════════════════════════════════════════════════════════

@router.patch("/items/{item_id}/move")
def drag_drop_move(
    item_id: int,
    body: DragDropUpdate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Drag & drop bài sang ngày khác. Auto-update deadline + overdue."""
    item = db.query(ContentItem).filter(ContentItem.id == item_id, ContentItem.workspace_id == workspace_id).first()
    if not item:
        raise HTTPException(404, "Content item not found")

    settings = _get_or_create_settings(db, workspace_id)
    old_date = item.scheduled_date

    # Update date
    item.scheduled_date = body.new_date

    # Auto-update deadline
    deadline_days = settings.default_deadline_days or 2
    new_deadline = body.new_date - timedelta(days=deadline_days)
    item.deadline_date = new_deadline

    # Check overdue
    today = date.today()
    item.is_overdue = bool(
        new_deadline < today
        and item.status not in ("published", "cancelled")
    )

    # Smart status transitions
    old_status = item.status
    if body.new_status:
        item.status = body.new_status
    elif body.new_date < today and item.status == "scheduled":
        item.status = "review"
    elif body.new_date > today and item.status == "idea":
        item.status = "scheduled"

    # Log if status changed
    if item.status != old_status:
        history = ContentStatusHistory(
            item_id=item_id,
            workspace_id=workspace_id,
            from_status=old_status,
            to_status=item.status,
            note=f"Drag & drop: {old_date} → {body.new_date}",
        )
        db.add(history)

    db.commit()
    db.refresh(item)

    return {
        "success": True,
        "item": _serialize(item),
        "old_date": old_date.isoformat() if old_date else None,
        "new_date": body.new_date.isoformat(),
        "new_deadline": new_deadline.isoformat(),
    }


# ══════════════════════════════════════════════════════════════════════
#  7. BULK OPERATIONS
# ══════════════════════════════════════════════════════════════════════

@router.patch("/bulk/status")
def bulk_update_status(
    body: BulkStatusUpdate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Cập nhật status nhiều bài cùng lúc."""
    if body.new_status not in VALID_STATUSES:
        raise HTTPException(400, f"Invalid status: {body.new_status}")

    updated = 0
    for iid in body.item_ids:
        item = db.query(ContentItem).filter(ContentItem.id == iid, ContentItem.workspace_id == workspace_id).first()
        if not item:
            continue
        old_status = item.status
        item.status = body.new_status
        if body.new_status == "published" and not item.published_at:
            item.published_at = datetime.now(timezone.utc)
        # Recalculate overdue
        if item.deadline_date:
            item.is_overdue = bool(
                item.deadline_date < date.today()
                and body.new_status not in ("published", "cancelled")
            )
        db.add(ContentStatusHistory(
            item_id=iid, workspace_id=workspace_id,
            from_status=old_status, to_status=body.new_status,
            note="Bulk update",
        ))
        updated += 1

    db.commit()
    return {"success": True, "updated": updated}


@router.patch("/bulk/assign")
def bulk_assign(
    body: BulkAssignUpdate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Assign nhiều bài cho 1 writer."""
    updated = 0
    for iid in body.item_ids:
        item = db.query(ContentItem).filter(ContentItem.id == iid, ContentItem.workspace_id == workspace_id).first()
        if not item:
            continue
        item.assigned_to = body.assigned_to
        item.assigned_to_name = body.assigned_to_name
        updated += 1

    db.commit()
    return {"success": True, "updated": updated}


# ══════════════════════════════════════════════════════════════════════
#  8. AUTO-POPULATE FROM CLUSTER PLAN
# ══════════════════════════════════════════════════════════════════════

@router.post("/auto-populate")
def auto_populate(
    body: AutoPopulateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Tự động đề xuất bài viết từ Cluster Plan.
    Tìm keywords có volume cao chưa có content,
    phân bổ vào ngày làm việc trống trong tháng.
    """
    assert_workspace_access(body.workspace_id, current_user)
    workspace_id = body.workspace_id
    year = int(body.month.split("-")[0])
    month_num = int(body.month.split("-")[1])

    settings = _get_or_create_settings(db, workspace_id)
    working_days = settings.working_days or [1, 2, 3, 4, 5]

    # Get all working dates in target month
    work_dates = _get_working_days(year, month_num, working_days)

    # Get dates that already have items
    existing = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.scheduled_date >= date(year, month_num, 1),
        ContentItem.scheduled_date <= work_dates[-1] if work_dates else date(year, month_num, 28),
        ContentItem.status != "cancelled",
    ).all()

    existing_dates = {i.scheduled_date for i in existing if i.scheduled_date}
    existing_keywords = {(i.target_keyword or "").lower() for i in existing}

    # Find free dates
    free_dates = [d for d in work_dates if d not in existing_dates]

    # Try to get keywords from CalendarEntry (cluster plan articles)
    suggestions = []
    try:
        from app.models.calendar import CalendarEntry
        cluster_entries = db.query(CalendarEntry).filter(
            CalendarEntry.workspace_id == workspace_id,
            CalendarEntry.status == "draft",
        ).order_by(CalendarEntry.scheduled_date).limit(len(free_dates) * 2).all()

        for entry in cluster_entries:
            if entry.keyword.lower() in existing_keywords:
                continue
            if not free_dates:
                break

            target_date = free_dates.pop(0)
            deadline_days = settings.default_deadline_days or 2
            deadline = target_date - timedelta(days=deadline_days)

            suggestions.append({
                "title": entry.title or f"Bài viết: {entry.keyword}",
                "target_keyword": entry.keyword,
                "scheduled_date": target_date.isoformat(),
                "deadline_date": deadline.isoformat(),
                "search_volume": None,
                "difficulty": None,
                "estimated_traffic": None,
                "cluster_id": entry.cluster_id,
                "source": "cluster_plan",
                "page_type": "blog",
                "content_type": "article",
                "status": "idea",
                "priority": "medium",
                "word_count_target": entry.word_count_target or 1500,
            })
            existing_keywords.add(entry.keyword.lower())

    except Exception as e:
        logger.warning("Could not query CalendarEntry: %s", e)

    # Also try Article Manager drafts
    try:
        from app.models.article import Article
        draft_articles = db.query(Article).filter(
            Article.workspace_id == workspace_id,
            Article.status == "draft",
            Article.scheduled_at.is_(None),
        ).order_by(Article.created_at.desc()).limit(len(free_dates) * 2).all()

        for article in draft_articles:
            kw = (article.primary_keyword or "").lower()
            if kw in existing_keywords:
                continue
            if not free_dates:
                break

            target_date = free_dates.pop(0)
            deadline_days = settings.default_deadline_days or 2
            deadline = target_date - timedelta(days=deadline_days)

            suggestions.append({
                "title": article.title or f"Bài: {article.primary_keyword}",
                "target_keyword": article.primary_keyword,
                "scheduled_date": target_date.isoformat(),
                "deadline_date": deadline.isoformat(),
                "search_volume": None,
                "difficulty": None,
                "estimated_traffic": None,
                "article_id": article.id,
                "source": "article_manager",
                "page_type": "blog",
                "content_type": "article",
                "status": "idea",
                "priority": "medium",
                "word_count_target": article.word_count or 1500,
            })
            existing_keywords.add(kw)

    except Exception as e:
        logger.warning("Could not query Article: %s", e)

    return {
        "suggestions": suggestions,
        "total": len(suggestions),
        "free_days": len(free_dates) + len(suggestions),
        "used_days": len(work_dates) - len(free_dates) - len(suggestions),
        "message": f"Tìm thấy {len(suggestions)} bài có thể thêm vào {VN_MONTH_NAMES[month_num]} {year}",
    }


@router.post("/auto-populate/confirm")
def confirm_auto_populate(
    workspace_id: int = Depends(require_workspace_access),
    items: List[ContentItemCreate] = [],
    db: Session = Depends(get_db),
):
    """Confirm và tạo thật các bài đề xuất từ auto-populate."""
    created_ids = []
    for item_data in items:
        item = ContentItem(
            workspace_id=workspace_id,
            title=item_data.title,
            description=item_data.description,
            source=item_data.source,
            article_id=item_data.article_id,
            cluster_id=item_data.cluster_id,
            target_keyword=item_data.target_keyword,
            page_type=item_data.page_type,
            content_type=item_data.content_type,
            status=item_data.status,
            priority=item_data.priority,
            scheduled_date=item_data.scheduled_date,
            scheduled_time=item_data.scheduled_time,
            deadline_date=item_data.deadline_date,
            search_volume=item_data.search_volume,
            difficulty=item_data.difficulty,
            estimated_traffic=item_data.estimated_traffic,
            word_count_target=item_data.word_count_target,
            tags=item_data.tags,
            labels=item_data.labels,
        )
        db.add(item)
        db.flush()
        created_ids.append(item.id)

    db.commit()
    return {
        "success": True,
        "created": len(created_ids),
        "item_ids": created_ids,
        "message": f"Đã thêm {len(created_ids)} bài vào Content Calendar!",
    }


# ══════════════════════════════════════════════════════════════════════
#  9. OVERDUE DETECTION
# ══════════════════════════════════════════════════════════════════════

@router.post("/check-overdue")
def check_overdue(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Scan và update is_overdue flag cho tất cả items."""
    today = date.today()
    items = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.status.notin_(["published", "cancelled"]),
        ContentItem.deadline_date.isnot(None),
    ).all()

    overdue_count = 0
    for item in items:
        should_be_overdue = item.deadline_date < today
        if should_be_overdue != item.is_overdue:
            item.is_overdue = should_be_overdue
            if should_be_overdue:
                overdue_count += 1

    db.commit()
    return {"checked": len(items), "newly_overdue": overdue_count}


@router.get("/overdue")
def get_overdue_items(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Lấy tất cả bài đang quá deadline."""
    items = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.is_overdue == True,  # noqa: E712
        ContentItem.status.notin_(["published", "cancelled"]),
    ).order_by(ContentItem.deadline_date.asc()).all()

    return {
        "items": [_serialize(i) for i in items],
        "total": len(items),
    }


# ══════════════════════════════════════════════════════════════════════
#  10. COMMENTS
# ══════════════════════════════════════════════════════════════════════

@router.get("/items/{item_id}/comments")
def get_comments(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Lấy comments của bài viết."""
    item = db.query(ContentItem).filter(ContentItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Content item not found")
    assert_workspace_access(item.workspace_id, current_user)
    comments = db.query(ContentComment).filter(
        ContentComment.item_id == item_id
    ).order_by(ContentComment.created_at.asc()).all()

    return [
        CommentResponse(
            id=c.id, item_id=c.item_id,
            author_id=c.author_id, author_name=c.author_name,
            content=c.content, is_resolved=c.is_resolved,
            created_at=c.created_at,
        ) for c in comments
    ]


@router.post("/items/{item_id}/comments")
def add_comment(
    item_id: int,
    body: CommentCreate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Thêm comment vào bài viết."""
    item = db.query(ContentItem).filter(ContentItem.id == item_id, ContentItem.workspace_id == workspace_id).first()
    if not item:
        raise HTTPException(404, "Content item not found")

    comment = ContentComment(
        item_id=item_id,
        workspace_id=workspace_id,
        author_name=body.author_name,
        content=body.content,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    return CommentResponse(
        id=comment.id, item_id=comment.item_id,
        author_id=comment.author_id, author_name=comment.author_name,
        content=comment.content, is_resolved=comment.is_resolved,
        created_at=comment.created_at,
    )


@router.patch("/comments/{comment_id}/resolve")
def resolve_comment(comment_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Mark comment as resolved."""
    comment = db.query(ContentComment).filter(ContentComment.id == comment_id).first()
    if not comment:
        raise HTTPException(404, "Comment not found")
    assert_workspace_access(comment.workspace_id, current_user)
    comment.is_resolved = True
    db.commit()
    return {"success": True}


# ══════════════════════════════════════════════════════════════════════
#  11. STATUS HISTORY
# ══════════════════════════════════════════════════════════════════════

@router.get("/items/{item_id}/history")
def get_status_history(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Lấy lịch sử thay đổi status."""
    item = db.query(ContentItem).filter(ContentItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Content item not found")
    assert_workspace_access(item.workspace_id, current_user)
    history = db.query(ContentStatusHistory).filter(
        ContentStatusHistory.item_id == item_id
    ).order_by(ContentStatusHistory.changed_at.desc()).all()

    return [
        StatusHistoryResponse(
            id=h.id,
            from_status=h.from_status,
            to_status=h.to_status,
            from_label=STATUS_LABELS.get(h.from_status) if h.from_status else None,
            to_label=STATUS_LABELS.get(h.to_status, h.to_status),
            changed_by=h.changed_by,
            changed_at=h.changed_at,
            note=h.note,
        ) for h in history
    ]


# ══════════════════════════════════════════════════════════════════════
#  12. SETTINGS
# ══════════════════════════════════════════════════════════════════════

@router.get("/settings")
def get_settings(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Lấy calendar settings."""
    s = _get_or_create_settings(db, workspace_id)
    return CalendarSettingsResponse(
        id=s.id, workspace_id=s.workspace_id,
        working_days=s.working_days or [1, 2, 3, 4, 5],
        target_per_week=s.target_per_week or 3,
        default_publish_time=s.default_publish_time or "09:00",
        default_deadline_days=s.default_deadline_days or 2,
        auto_populate=s.auto_populate if s.auto_populate is not None else True,
        color_blog=s.color_blog or "#4ade80",
        color_service=s.color_service or "#60a5fa",
        color_product=s.color_product or "#f97316",
        color_landing=s.color_landing or "#a78bfa",
        color_case_study=s.color_case_study or "#f472b6",
        color_news=s.color_news or "#fbbf24",
    )


@router.patch("/settings")
def update_settings(
    body: CalendarSettingsUpdate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Cập nhật settings."""
    s = _get_or_create_settings(db, workspace_id)
    updates = body.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(s, key, value)
    db.commit()
    db.refresh(s)
    return {"success": True, "message": "Đã cập nhật cài đặt Calendar"}


# ══════════════════════════════════════════════════════════════════════
#  13. STATS DASHBOARD
# ══════════════════════════════════════════════════════════════════════

@router.get("/stats")
def get_stats(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Thống kê tổng hợp cho dashboard widget."""
    today = date.today()
    this_month_start = date(today.year, today.month, 1)
    if today.month == 12:
        next_month_start = date(today.year + 1, 1, 1)
    else:
        next_month_start = date(today.year, today.month + 1, 1)

    items = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.status != "cancelled",
    ).all()

    month_items = [
        i for i in items
        if i.scheduled_date and this_month_start <= i.scheduled_date < next_month_start
    ]

    overdue = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.is_overdue == True,  # noqa: E712
        ContentItem.status.notin_(["published", "cancelled"]),
    ).count()

    # Next deadline
    next_deadline_item = db.query(ContentItem).filter(
        ContentItem.workspace_id == workspace_id,
        ContentItem.deadline_date >= today,
        ContentItem.status.notin_(["published", "cancelled"]),
    ).order_by(ContentItem.deadline_date.asc()).first()

    return {
        "total_items": len(items),
        "this_month": {
            "total": len(month_items),
            "idea": sum(1 for i in month_items if i.status == "idea"),
            "writing": sum(1 for i in month_items if i.status in ("outline", "writing")),
            "review": sum(1 for i in month_items if i.status == "review"),
            "scheduled": sum(1 for i in month_items if i.status == "scheduled"),
            "published": sum(1 for i in month_items if i.status == "published"),
        },
        "overdue_count": overdue,
        "next_deadline": {
            "title": next_deadline_item.title if next_deadline_item else None,
            "date": next_deadline_item.deadline_date.isoformat() if next_deadline_item else None,
            "status": next_deadline_item.status if next_deadline_item else None,
        } if next_deadline_item else None,
    }
