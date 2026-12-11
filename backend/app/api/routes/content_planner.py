"""
GenSeo AI — Content Planner API  ★  Module 16 v1.0
=====================================================
CRUD plans + items + briefs + comments.
AI Brief Generator (Gemini streaming SSE).
Calendar view + Analytics + Bulk ops + Export.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.models.content_planner import (
    ContentPlan, CPItem, ContentBrief,
    CPComment, CPActivity,
)
from app.schemas.content_planner import (
    ContentPlanCreate, ContentPlanUpdate,
    ContentItemCreate as CPItemCreate,
    ContentItemUpdate as CPItemUpdate,
    ContentItemBulkUpdate as CPItemBulkUpdate,
    ContentBriefCreate, ContentBriefUpdate, GenerateBriefRequest,
    ContentCommentCreate as CPCommentCreate,
    ITEM_STATUSES, CONTENT_TYPES, PRIORITIES,
    FUNNEL_STAGES, SEARCH_INTENTS, PLAN_STATUSES,
    slugify,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ====================================================================
#  HELPERS
# ====================================================================

def _enrich_item(item: CPItem) -> dict:
    """Serialize CPItem with computed fields."""
    d = item.to_dict()
    # Status labels
    st = ITEM_STATUSES.get(item.status, {})
    d["status_label"] = st.get("label", item.status)
    d["status_color"] = st.get("color", "#6b7280")
    d["status_order"] = st.get("order", 0)
    # Content type labels
    ct = CONTENT_TYPES.get(item.content_type, {})
    d["content_type_label"] = ct.get("label", item.content_type)
    d["content_type_color"] = ct.get("color", "#6b7280")
    # Priority labels
    pr = PRIORITIES.get(item.priority, {})
    d["priority_label"] = pr.get("label", item.priority)
    d["priority_color"] = pr.get("color", "#6b7280")
    # Funnel
    if item.funnel_stage:
        fs = FUNNEL_STAGES.get(item.funnel_stage, {})
        d["funnel_stage_label"] = fs.get("label", item.funnel_stage)
    else:
        d["funnel_stage_label"] = ""
    # Search intent
    if item.search_intent:
        si = SEARCH_INTENTS.get(item.search_intent, {})
        d["search_intent_label"] = si.get("label", item.search_intent)
    else:
        d["search_intent_label"] = ""
    # Word count progress
    target = item.word_count_target or 1
    d["word_count_progress"] = round(
        min(100, (item.word_count_actual or 0) / target * 100), 1
    )
    # Overdue
    today = date.today()
    if item.deadline and item.status not in ("published", "archived"):
        d["is_overdue"] = item.deadline < today
        d["days_until_deadline"] = (item.deadline - today).days
    else:
        d["is_overdue"] = False
        d["days_until_deadline"] = None
    # Brief & comments
    d["has_brief"] = item.brief is not None
    d["comment_count"] = item.comments.count() if item.comments else 0

    # Article info — expose linked article status to frontend
    if getattr(item, "article_id", None):
        d["has_article"] = True
        try:
            from app.models.article import Article
            from app.models.database import SessionLocal
            _db = SessionLocal()
            try:
                article = _db.query(Article).filter(Article.id == item.article_id).first()
                if article:
                    d["article_status"] = article.status
                    d["article_word_count"] = article.word_count or 0
                    d["article_title"] = article.title
                else:
                    d["article_status"] = None
                    d["article_word_count"] = 0
                    d["article_title"] = None
            finally:
                _db.close()
        except Exception:
            d["article_status"] = None
            d["article_word_count"] = 0
            d["article_title"] = None
    else:
        d["has_article"] = False
        d["article_status"] = None
        d["article_word_count"] = 0
        d["article_title"] = None
    return d


def _log_activity(db: Session, item_id: int, action: str,
                  old_value: str = None, new_value: str = None,
                  user_id: int = None):
    """Record activity log for item."""
    act = CPActivity(
        item_id=item_id, user_id=user_id,
        action=action, old_value=old_value, new_value=new_value,
    )
    db.add(act)


# ====================================================================
#  1. CONTENT PLANS CRUD
# ====================================================================

@router.get("/plans")
def list_plans(
    workspace_id: int = Depends(require_workspace_access),
    status: Optional[str] = None,
    month: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(ContentPlan).filter(ContentPlan.workspace_id == workspace_id)
    if status:
        q = q.filter(ContentPlan.status == status)
    if month:
        q = q.filter(ContentPlan.month == month)
    q = q.order_by(ContentPlan.month.desc(), ContentPlan.created_at.desc())
    plans = q.all()

    result = []
    for p in plans:
        d = p.to_dict()
        items = db.query(CPItem).filter(CPItem.plan_id == p.id).all()
        d["total_items"] = len(items)
        d["items_by_status"] = {}
        for item in items:
            d["items_by_status"][item.status] = d["items_by_status"].get(item.status, 0) + 1
        result.append(d)
    return result


@router.post("/plans")
def create_plan(
    body: ContentPlanCreate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    plan = ContentPlan(
        workspace_id=workspace_id,
        name=body.name,
        description=body.description,
        month=body.month,
        target_posts=body.target_posts,
        status=body.status,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan.to_dict()


@router.get("/plans/{plan_id}")
def get_plan(plan_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    plan = db.query(ContentPlan).filter(ContentPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(404, "Plan not found")
    assert_workspace_access(plan.workspace_id, current_user)
    d = plan.to_dict()
    items = db.query(CPItem).filter(CPItem.plan_id == plan_id).all()
    d["total_items"] = len(items)
    d["items_by_status"] = {}
    for item in items:
        d["items_by_status"][item.status] = d["items_by_status"].get(item.status, 0) + 1
    return d


@router.patch("/plans/{plan_id}")
def update_plan(
    plan_id: int,
    body: ContentPlanUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    plan = db.query(ContentPlan).filter(ContentPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(404, "Plan not found")
    assert_workspace_access(plan.workspace_id, current_user)
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(plan, k, v)
    db.commit()
    db.refresh(plan)
    return plan.to_dict()


@router.delete("/plans/{plan_id}")
def delete_plan(plan_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    plan = db.query(ContentPlan).filter(ContentPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(404, "Plan not found")
    assert_workspace_access(plan.workspace_id, current_user)
    db.delete(plan)
    db.commit()
    return {"deleted": True, "id": plan_id}


# ====================================================================
#  2. CONTENT ITEMS CRUD
# ====================================================================

@router.get("/items")
def list_items(
    workspace_id: int = Depends(require_workspace_access),
    plan_id: Optional[int] = None,
    status: Optional[str] = None,
    assigned_to: Optional[int] = None,
    content_type: Optional[str] = None,
    funnel_stage: Optional[str] = None,
    search_intent: Optional[str] = None,
    priority: Optional[str] = None,
    deadline_from: Optional[str] = None,
    deadline_to: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = 1,
    per_page: int = 50,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    db: Session = Depends(get_db),
):
    try:
        q = db.query(CPItem).filter(CPItem.workspace_id == workspace_id)
        if plan_id:
            q = q.filter(CPItem.plan_id == plan_id)
        if status:
            q = q.filter(CPItem.status == status)
        if assigned_to:
            q = q.filter(CPItem.assigned_to == assigned_to)
        if content_type:
            q = q.filter(CPItem.content_type == content_type)
        if funnel_stage:
            q = q.filter(CPItem.funnel_stage == funnel_stage)
        if search_intent:
            q = q.filter(CPItem.search_intent == search_intent)
        if priority:
            q = q.filter(CPItem.priority == priority)
        if deadline_from:
            q = q.filter(CPItem.deadline >= date.fromisoformat(deadline_from))
        if deadline_to:
            q = q.filter(CPItem.deadline <= date.fromisoformat(deadline_to))
        if keyword:
            pat = f"%{keyword}%"
            q = q.filter(or_(
                CPItem.title.ilike(pat),
                CPItem.primary_keyword.ilike(pat),
                CPItem.notes.ilike(pat),
            ))

        # Sorting
        sort_col = getattr(CPItem, sort_by, CPItem.created_at)
        q = q.order_by(sort_col.desc() if sort_dir == "desc" else sort_col.asc())

        total = q.count()
        items = q.offset((page - 1) * per_page).limit(per_page).all()

        return {
            "items": [_enrich_item(i) for i in items],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": max(1, -(-total // per_page)),
        }
    except Exception as e:
        import traceback
        logger.error("list_items FAILED: %s\n%s", e, traceback.format_exc())
        raise HTTPException(500, detail=f"list_items error: {str(e)}")


@router.post("/items")
def create_item(
    body: CPItemCreate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    item = CPItem(
        workspace_id=workspace_id,
        plan_id=body.plan_id,
        title=body.title,
        slug=body.slug or slugify(body.title),
        content_type=body.content_type,
        status=body.status,
        priority=body.priority,
        assigned_to=body.assigned_to,
        target_url=body.target_url,
        primary_keyword=body.primary_keyword,
        target_keywords=body.target_keywords,
        word_count_target=body.word_count_target,
        publish_date=body.publish_date,
        deadline=body.deadline,
        funnel_stage=body.funnel_stage,
        search_intent=body.search_intent,
        notes=body.notes,
        tags=body.tags,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    _log_activity(db, item.id, "created", new_value=item.title)
    db.commit()
    return _enrich_item(item)


@router.get("/items/{item_id}")
def get_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    item = db.query(CPItem).filter(CPItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item not found")
    assert_workspace_access(item.workspace_id, current_user)
    d = _enrich_item(item)
    # Include activities
    activities = (
        db.query(CPActivity)
        .filter(CPActivity.item_id == item_id)
        .order_by(CPActivity.created_at.desc())
        .limit(20)
        .all()
    )
    d["activities"] = [a.to_dict() for a in activities]
    return d


@router.patch("/items/{item_id}")
def update_item(
    item_id: int,
    body: CPItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    item = db.query(CPItem).filter(CPItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item not found")
    assert_workspace_access(item.workspace_id, current_user)

    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        old_val = getattr(item, k, None)
        if old_val != v:
            if k == "status":
                _log_activity(db, item_id, "status_changed",
                              old_value=str(old_val), new_value=str(v))
            elif k == "assigned_to":
                _log_activity(db, item_id, "assigned",
                              old_value=str(old_val), new_value=str(v))
            elif k == "deadline":
                _log_activity(db, item_id, "deadline_set",
                              old_value=str(old_val), new_value=str(v))
            elif k == "word_count_actual":
                _log_activity(db, item_id, "word_count_updated",
                              old_value=str(old_val), new_value=str(v))
        setattr(item, k, v)

    # Auto-generate slug if title changed and no explicit slug
    if "title" in changes and "slug" not in changes:
        item.slug = slugify(changes["title"])

    db.commit()
    db.refresh(item)
    return _enrich_item(item)


@router.delete("/items/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    item = db.query(CPItem).filter(CPItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item not found")
    assert_workspace_access(item.workspace_id, current_user)
    db.delete(item)
    db.commit()
    return {"deleted": True, "id": item_id}


@router.patch("/items/bulk")
def bulk_update_items(
    body: CPItemBulkUpdate,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    items = db.query(CPItem).filter(
        CPItem.id.in_(body.item_ids),
        CPItem.workspace_id == workspace_id,
    ).all()
    updated = 0
    for item in items:
        if body.status and item.status != body.status:
            _log_activity(db, item.id, "status_changed",
                          old_value=item.status, new_value=body.status)
            item.status = body.status
        if body.assigned_to is not None:
            item.assigned_to = body.assigned_to
        if body.priority:
            item.priority = body.priority
        if body.deadline:
            item.deadline = body.deadline
        updated += 1
    db.commit()
    return {"updated": updated, "item_ids": body.item_ids}


@router.post("/items/smart-schedule")
async def smart_schedule_items(
    body: dict,
    db: Session = Depends(get_db),
):
    """Use AI to suggest schedule based on item priorities and relationships."""
    from app.services.smart_scheduler import generate_smart_schedule
    
    try:
        items = body.get("items", [])
        if not items:
            return {"success": True, "suggestions": []}
            
        suggestions = await generate_smart_schedule(items)
        return {"success": True, "suggestions": suggestions}
    except Exception as e:
        logger.error(f"Smart Scheduling error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ====================================================================
#  3. CONTENT BRIEFS
# ====================================================================

@router.get("/items/{item_id}/brief")
def get_brief(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    brief = db.query(ContentBrief).filter(ContentBrief.item_id == item_id).first()
    if not brief:
        raise HTTPException(404, "Brief not found — hãy tạo brief mới hoặc dùng AI generate")
    assert_workspace_access(brief.workspace_id, current_user)
    return brief.to_dict()


@router.post("/items/{item_id}/brief")
def create_or_update_brief(
    item_id: int,
    body: ContentBriefCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    item = db.query(CPItem).filter(CPItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item not found")
    assert_workspace_access(item.workspace_id, current_user)

    brief = db.query(ContentBrief).filter(ContentBrief.item_id == item_id).first()
    if brief:
        # Update existing
        for k, v in body.model_dump(exclude_unset=True).items():
            setattr(brief, k, v)
    else:
        # Create new
        brief = ContentBrief(
            item_id=item_id,
            workspace_id=item.workspace_id,
            **body.model_dump(),
        )
        db.add(brief)

    _log_activity(db, item_id, "brief_updated",
                  new_value=f"by={body.generated_by}")
    db.commit()
    db.refresh(brief)
    return brief.to_dict()


@router.post("/items/{item_id}/brief/generate-ai")
async def generate_ai_brief(
    item_id: int,
    body: GenerateBriefRequest,
    workspace_id: int = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """SSE streaming endpoint -- Gemini generates content brief."""
    from app.services.brief_generator import generate_brief_stream
    from app.config import get_settings

    item = db.query(CPItem).filter(CPItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item not found")
    assert_workspace_access(item.workspace_id, current_user)

    if not body.language:
        body.language = "vi"

    async def event_stream():
        import json as _json
        full_brief_data = None

        async for event in generate_brief_stream(body):
            yield event
            if event.startswith("data:"):
                try:
                    data = _json.loads(event[5:].strip())
                    if data.get("type") == "done":
                        full_brief_data = data.get("brief")
                except (ValueError, KeyError):
                    pass

        if full_brief_data:
            try:
                _save_ai_brief(db, item, item_id, full_brief_data, body)
            except Exception as e:
                logger.error("Failed to save AI brief: %s", str(e), exc_info=True)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


def _save_ai_brief(db, item, item_id, brief_data, request):
    """Upsert ContentBrief with data from Gemini."""
    from app.config import get_settings
    settings = get_settings()

    def clean_outline(nodes):
        result = []
        for node in nodes:
            clean = {"level": node.get("level", "h2"), "text": node.get("text", "")}
            children = node.get("children", [])
            if children:
                clean["children"] = clean_outline(children)
            result.append(clean)
        return result

    outline = clean_outline(brief_data.get("outline", []))
    faq_items = [
        {"question": f.get("question", ""), "answer": f.get("answer", "")}
        for f in brief_data.get("faq_items", [])
    ]
    internal_links = [
        f"{il.get('anchor', '')}: {il.get('topic', '')}"
        for il in brief_data.get("internal_link_suggestions", [])
    ]
    key_points = brief_data.get("key_points", []) + brief_data.get("writing_tips", [])

    brief = db.query(ContentBrief).filter(ContentBrief.item_id == item_id).first()
    if brief:
        brief.title = brief_data.get("title")
        brief.meta_description = brief_data.get("meta_description")
        brief.target_keyword = request.primary_keyword
        brief.secondary_keywords = brief_data.get("secondary_keywords", [])
        brief.outline = outline
        brief.competitor_urls = request.competitor_urls
        brief.word_count_target = request.word_count
        brief.tone_of_voice = request.tone_of_voice
        brief.target_audience = request.target_audience
        brief.key_points = key_points
        brief.internal_links = internal_links
        brief.faq_items = faq_items
        brief.generated_by = "ai"
        brief.ai_model = settings.GEMINI_MODEL
    else:
        brief = ContentBrief(
            item_id=item_id,
            workspace_id=item.workspace_id,
            title=brief_data.get("title"),
            meta_description=brief_data.get("meta_description"),
            target_keyword=request.primary_keyword,
            secondary_keywords=brief_data.get("secondary_keywords", []),
            outline=outline,
            competitor_urls=request.competitor_urls,
            word_count_target=request.word_count,
            tone_of_voice=request.tone_of_voice,
            target_audience=request.target_audience,
            key_points=key_points,
            internal_links=internal_links,
            faq_items=faq_items,
            generated_by="ai",
            ai_model=settings.GEMINI_MODEL,
        )
        db.add(brief)

    if item.status in ("idea", "researching"):
        old_status = item.status
        item.status = "briefing"
        _log_activity(db, item_id, "status_changed",
                      old_value=old_status, new_value="briefing")

    if not item.primary_keyword:
        item.primary_keyword = request.primary_keyword

    _log_activity(db, item_id, "brief_generated", new_value=settings.GEMINI_MODEL)
    db.commit()
    db.refresh(brief)
    return brief


# ====================================================================
#  4. COMMENTS

# ====================================================================

@router.get("/items/{item_id}/comments")
def list_comments(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    item = db.query(CPItem).filter(CPItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item not found")
    assert_workspace_access(item.workspace_id, current_user)
    comments = (
        db.query(CPComment)
        .filter(CPComment.item_id == item_id)
        .order_by(CPComment.created_at.desc())
        .all()
    )
    return [c.to_dict() for c in comments]


@router.post("/items/{item_id}/comments")
def create_comment(
    item_id: int,
    body: CPCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    item = db.query(CPItem).filter(CPItem.id == item_id).first()
    if not item:
        raise HTTPException(404, "Item not found")
    assert_workspace_access(item.workspace_id, current_user)
    comment = CPComment(
        item_id=item_id,
        user_id=body.user_id,
        comment=body.comment,
    )
    db.add(comment)
    _log_activity(db, item_id, "comment_added",
                  new_value=body.comment[:100])
    db.commit()
    db.refresh(comment)
    return comment.to_dict()


# ====================================================================
#  5. CALENDAR VIEW
# ====================================================================

@router.get("/calendar")
def get_calendar(
    workspace_id: int = Depends(require_workspace_access),
    month: str = Query(..., description="YYYY-MM"),
    db: Session = Depends(get_db),
):
    """Calendar data grouped by publish_date for a month."""
    try:
        year, mon = int(month.split("-")[0]), int(month.split("-")[1])
    except (ValueError, IndexError):
        raise HTTPException(400, "Invalid month format, use YYYY-MM")

    # Get first/last day
    first_day = date(year, mon, 1)
    if mon == 12:
        last_day = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last_day = date(year, mon + 1, 1) - timedelta(days=1)

    items = (
        db.query(CPItem)
        .filter(
            CPItem.workspace_id == workspace_id,
            CPItem.publish_date >= first_day,
            CPItem.publish_date <= last_day,
        )
        .order_by(CPItem.publish_date.asc(), CPItem.priority.desc())
        .all()
    )

    # Group by date
    days_map: dict[str, list] = {}
    for item in items:
        key = item.publish_date.isoformat()
        if key not in days_map:
            days_map[key] = []
        days_map[key].append(_enrich_item(item))

    # Build full calendar grid
    calendar_days = []
    current = first_day
    while current <= last_day:
        key = current.isoformat()
        calendar_days.append({
            "date": key,
            "day": current.day,
            "weekday": current.strftime("%a"),
            "is_today": current == date.today(),
            "is_weekend": current.weekday() >= 5,
            "items": days_map.get(key, []),
            "count": len(days_map.get(key, [])),
        })
        current += timedelta(days=1)

    # Status summary
    all_items = (
        db.query(CPItem)
        .filter(CPItem.workspace_id == workspace_id,
                CPItem.publish_date >= first_day,
                CPItem.publish_date <= last_day)
        .all()
    )
    status_counts = {}
    for i in all_items:
        status_counts[i.status] = status_counts.get(i.status, 0) + 1

    return {
        "month": month,
        "days": calendar_days,
        "total_items": len(all_items),
        "status_counts": status_counts,
    }


# ====================================================================
#  6. ANALYTICS
# ====================================================================

@router.get("/analytics")
def get_analytics(
    workspace_id: int = Depends(require_workspace_access),
    plan_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(CPItem).filter(CPItem.workspace_id == workspace_id)
    if plan_id:
        q = q.filter(CPItem.plan_id == plan_id)
    if date_from:
        q = q.filter(CPItem.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        q = q.filter(CPItem.created_at <= datetime.fromisoformat(date_to))

    items = q.all()
    today = date.today()

    # Status breakdown
    items_by_status = {}
    for i in items:
        st = ITEM_STATUSES.get(i.status, {})
        items_by_status[i.status] = {
            "count": items_by_status.get(i.status, {}).get("count", 0) + 1,
            "label": st.get("label", i.status),
            "color": st.get("color", "#6b7280"),
        }

    # Type breakdown
    items_by_type = {}
    for i in items:
        ct = CONTENT_TYPES.get(i.content_type, {})
        items_by_type[i.content_type] = {
            "count": items_by_type.get(i.content_type, {}).get("count", 0) + 1,
            "label": ct.get("label", i.content_type),
            "color": ct.get("color", "#6b7280"),
        }

    # Priority breakdown
    items_by_priority = {}
    for i in items:
        pr = PRIORITIES.get(i.priority, {})
        items_by_priority[i.priority] = {
            "count": items_by_priority.get(i.priority, {}).get("count", 0) + 1,
            "label": pr.get("label", i.priority),
            "color": pr.get("color", "#6b7280"),
        }

    # Funnel breakdown
    items_by_funnel = {}
    for i in items:
        if i.funnel_stage:
            fs = FUNNEL_STAGES.get(i.funnel_stage, {})
            items_by_funnel[i.funnel_stage] = {
                "count": items_by_funnel.get(i.funnel_stage, {}).get("count", 0) + 1,
                "label": fs.get("label", i.funnel_stage),
                "color": fs.get("color", "#6b7280"),
            }

    # On-time vs overdue
    on_time = 0
    overdue = 0
    for i in items:
        if i.deadline and i.status not in ("published", "archived"):
            if i.deadline < today:
                overdue += 1
            else:
                on_time += 1

    total_scheduled = on_time + overdue
    on_time_rate = round(on_time / max(total_scheduled, 1) * 100, 1)

    # Word count
    total_wc_target = sum(i.word_count_target or 0 for i in items)
    total_wc_actual = sum(i.word_count_actual or 0 for i in items)
    wc_progress = round(total_wc_actual / max(total_wc_target, 1) * 100, 1)

    # Productivity per assignee
    assignee_map: dict[int, dict] = {}
    for i in items:
        aid = i.assigned_to or 0
        if aid not in assignee_map:
            assignee_map[aid] = {"assigned_to": aid, "total": 0, "published": 0,
                                  "writing": 0, "overdue": 0, "word_count": 0}
        assignee_map[aid]["total"] += 1
        if i.status == "published":
            assignee_map[aid]["published"] += 1
        if i.status == "writing":
            assignee_map[aid]["writing"] += 1
        if i.deadline and i.deadline < today and i.status not in ("published", "archived"):
            assignee_map[aid]["overdue"] += 1
        assignee_map[aid]["word_count"] += i.word_count_actual or 0

    # Recent activities
    activities = (
        db.query(CPActivity)
        .filter(CPActivity.item_id.in_([i.id for i in items]))
        .order_by(CPActivity.created_at.desc())
        .limit(20)
        .all()
    )

    # Overdue items detail
    overdue_items = [
        _enrich_item(i) for i in items
        if i.deadline and i.deadline < today
        and i.status not in ("published", "archived")
    ]
    overdue_items.sort(key=lambda x: x.get("deadline", ""))

    # Velocity: real weekly publish data (last 12 weeks)
    velocity = []
    for w in range(11, -1, -1):
        week_start = today - timedelta(days=today.weekday() + 7 * w)
        week_end = week_start + timedelta(days=6)
        week_label = week_start.strftime("%d/%m")
        planned = db.query(func.count(CPItem.id)).filter(
            CPItem.workspace_id == workspace_id,
            CPItem.publish_date >= week_start,
            CPItem.publish_date <= week_end,
        ).scalar() or 0
        published = db.query(func.count(CPItem.id)).filter(
            CPItem.workspace_id == workspace_id,
            CPItem.publish_date >= week_start,
            CPItem.publish_date <= week_end,
            CPItem.status == "published",
        ).scalar() or 0
        velocity.append({"week": week_label, "planned": planned, "published": published})

    # Avg word count
    word_counts = [i.word_count_actual for i in items if i.word_count_actual]
    avg_word_count = round(sum(word_counts) / max(len(word_counts), 1))

    # Word count by status
    wc_by_status = {}
    for i in items:
        st = i.status
        if st not in wc_by_status:
            wc_by_status[st] = {"target": 0, "actual": 0, "count": 0}
        wc_by_status[st]["target"] += i.word_count_target or 0
        wc_by_status[st]["actual"] += i.word_count_actual or 0
        wc_by_status[st]["count"] += 1

    return {
        "total_items": len(items),
        "items_by_status": items_by_status,
        "items_by_type": items_by_type,
        "items_by_priority": items_by_priority,
        "items_by_funnel": items_by_funnel,
        "on_time_count": on_time,
        "overdue_count": overdue,
        "on_time_rate": on_time_rate,
        "total_word_count_target": total_wc_target,
        "total_word_count_actual": total_wc_actual,
        "word_count_progress": wc_progress,
        "avg_word_count": avg_word_count,
        "velocity": velocity,
        "word_count_by_status": wc_by_status,
        "productivity_by_assignee": list(assignee_map.values()),
        "recent_activities": [a.to_dict() for a in activities],
        "overdue_items": overdue_items,
    }


# ====================================================================
#  6B. AI CONTENT ADVISORY (Gemini)
# ====================================================================

@router.post("/analytics/ai-advisory")
async def ai_content_advisory(
    workspace_id: int = Depends(require_workspace_access),
    plan_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """Gemini analyses the content plan and returns strategic advice via SSE."""
    from google import genai
    from google.genai import types as genai_types
    from app.config import get_settings

    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise HTTPException(400, "GEMINI_API_KEY chưa được cấu hình")

    # Build data summary from real DB
    q = db.query(CPItem).filter(CPItem.workspace_id == workspace_id)
    if plan_id:
        q = q.filter(CPItem.plan_id == plan_id)
    items = q.all()
    today = date.today()

    # Build textual summary for Gemini
    status_summary = {}
    type_summary = {}
    overdue_list = []
    keyword_list = []
    for i in items:
        status_summary[i.status] = status_summary.get(i.status, 0) + 1
        type_summary[i.content_type] = type_summary.get(i.content_type, 0) + 1
        if i.primary_keyword:
            keyword_list.append(i.primary_keyword)
        if i.deadline and i.deadline < today and i.status not in ("published", "archived"):
            overdue_list.append(f"- {i.title} (deadline: {i.deadline}, status: {i.status})")

    data_text = f"""THỐNG KÊ CONTENT PLAN THỰC TẾ:
- Tổng số bài: {len(items)}
- Phân bố trạng thái: {json.dumps(status_summary, ensure_ascii=False)}
- Phân bố loại content: {json.dumps(type_summary, ensure_ascii=False)}
- Số bài overdue: {len(overdue_list)}
{chr(10).join(overdue_list[:10]) if overdue_list else '(Không có bài nào overdue)'}
- Từ khóa đang target: {', '.join(set(keyword_list[:20])) or '(Chưa có keyword nào)'}
- Tổng word count target: {sum(i.word_count_target or 0 for i in items):,}
- Tổng word count actual: {sum(i.word_count_actual or 0 for i in items):,}
"""

    prompt = f"""Bạn là Giám đốc Content Strategy cao cấp. Hãy phân tích dữ liệu content plan thực tế sau và đưa ra tư vấn chiến lược.

{data_text}

Hãy trả lời bằng tiếng Việt, chia thành các phần:
1. 📊 ĐÁNH GIÁ TỔNG QUAN (2-3 câu tóm tắt tình hình)
2. ✅ ĐIỂM MẠNH (liệt kê những gì đang làm tốt)
3. ⚠️ ĐIỂM YẾU & RỦI RO (những vấn đề cần chú ý)
4. 💡 GỢI Ý CẢI THIỆN (hành động cụ thể, có thể thực hiện ngay)
5. 🎯 KẾ HOẠCH ĐỀ XUẤT (ưu tiên content nào trong 7-14 ngày tới)
6. 📈 DỰ BÁO (nếu thực hiện đúng, kết quả mong đợi trong 30 ngày)

Lưu ý: Chỉ dựa trên dữ liệu thật, KHÔNG bịa số liệu. Nếu data ít, hãy nói rõ."""

    _ADVISORY_TIMEOUT_SECONDS = 45
    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, _ADVISORY_TIMEOUT_SECONDS * 1000)

    async def event_stream():
        try:
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=prompt,
                    config=genai_types.GenerateContentConfig(thinking_config=genai_types.ThinkingConfig(thinking_budget=0),
                        temperature=0.7,
                        max_output_tokens=2048,
                    ),
                ),
                timeout=_ADVISORY_TIMEOUT_SECONDS,
            )
            # Send the complete response as a single SSE event
            text = response.text or "Không thể phân tích. Vui lòng thử lại."
            yield f"data: {json.dumps({'type': 'content', 'text': text}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except asyncio.TimeoutError:
            logger.error("AI Advisory timed out after %ss", _ADVISORY_TIMEOUT_SECONDS)
            yield f"data: {json.dumps({'type': 'error', 'text': 'AI phân tích quá thời gian chờ. Vui lòng thử lại.'}, ensure_ascii=False)}\n\n"
        except Exception as e:
            logger.error("AI Advisory error: %s", e, exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'text': str(e)}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ====================================================================
#  7. KEYWORD SUGGESTIONS
# ====================================================================

@router.get("/keyword-suggestions")
def keyword_suggestions(
    workspace_id: int = Depends(require_workspace_access),
    query: Optional[str] = "",
    intent: Optional[str] = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Pull keyword suggestions from keyword_rankings table."""
    try:
        from app.models.rank_tracker import KeywordRanking
        q = db.query(KeywordRanking).filter(
            KeywordRanking.workspace_id == workspace_id
        )
        if query:
            q = q.filter(KeywordRanking.keyword.ilike(f"%{query}%"))
        q = q.order_by(KeywordRanking.search_volume.desc())
        results = q.limit(limit).all()

        return [
            {
                "keyword": r.keyword,
                "search_volume": r.search_volume or 0,
                "difficulty": getattr(r, "difficulty", 0) or 0,
                "position": getattr(r, "position", None),
                "url": getattr(r, "url", None),
                "intent": intent,
            }
            for r in results
        ]
    except Exception as e:
        logger.warning(f"Keyword suggestions error: {e}")
        return []


# ====================================================================
#  8. EXPORT
# ====================================================================

@router.get("/items/export")
def export_items(
    workspace_id: int = Depends(require_workspace_access),
    plan_id: Optional[int] = None,
    format: str = "csv",
    db: Session = Depends(get_db),
):
    """Export content items to CSV."""
    q = db.query(CPItem).filter(CPItem.workspace_id == workspace_id)
    if plan_id:
        q = q.filter(CPItem.plan_id == plan_id)
    items = q.order_by(CPItem.publish_date.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "Title", "Type", "Status", "Priority",
        "Primary Keyword", "Word Count Target", "Word Count Actual",
        "Publish Date", "Deadline", "Funnel Stage", "Search Intent",
        "Tags", "Notes",
    ])
    for item in items:
        writer.writerow([
            item.id, item.title, item.content_type, item.status, item.priority,
            item.primary_keyword, item.word_count_target, item.word_count_actual,
            item.publish_date, item.deadline, item.funnel_stage, item.search_intent,
            ", ".join(item.tags or []), item.notes or "",
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=content_plan_{workspace_id}.csv"},
    )


# ====================================================================
#  9. METADATA -- for frontend dropdowns
# ====================================================================

@router.get("/metadata")
def get_metadata():
    """Return all constants for frontend dropdowns."""
    return {
        "plan_statuses": PLAN_STATUSES,
        "item_statuses": ITEM_STATUSES,
        "content_types": CONTENT_TYPES,
        "priorities": PRIORITIES,
        "funnel_stages": FUNNEL_STAGES,
        "search_intents": SEARCH_INTENTS,
    }


# ====================================================================
#  11. QUALITY CHECK — AI Detection + Plagiarism
# ====================================================================

@router.post("/items/{item_id}/quality-check")
async def run_quality_check(
    item_id:      int,
    workspace_id: int = Depends(require_workspace_access),
    db:           Session = Depends(get_db),
):
    """
    Check local readability and workspace similarity for the linked Article.
    No provider calls or AI-origin inference; record a generic activity event.
    """
    from app.services.content_quality_free import run_full_quality_check

    item = db.query(CPItem).filter(
        CPItem.id == item_id,
        CPItem.workspace_id == workspace_id,
    ).first()
    if not item:
        raise HTTPException(404, "Item not found")

    from app.models.article import Article
    import hashlib
    import re
    from html import unescape

    def conflict():
        raise HTTPException(409, detail={
            "code": "ARTICLE_LINK_CONFLICT",
            "message": "Liên kết bài viết không khớp. Nhờ quản trị viên kiểm tra liên kết trước khi thử lại.",
        })

    if item.plan_id and not db.query(ContentPlan).filter(
        ContentPlan.id == item.plan_id, ContentPlan.workspace_id == workspace_id,
    ).first():
        conflict()
    reverse = db.query(Article).filter(Article.planner_item_id == item.id).limit(2).all()
    article = db.query(Article).filter(Article.id == item.article_id).first() if item.article_id else None
    if not article:
        if reverse:
            conflict()
        raise HTTPException(409, detail={
            "code": "ARTICLE_DRAFT_REQUIRED",
            "message": "Cần liên kết bản nháp bài viết trước khi kiểm tra. Mở bản nháp đã có để kiểm tra liên kết.",
        })
    if (article.workspace_id != workspace_id or article.planner_item_id != item.id
            or any(other.id != article.id for other in reverse)
            or db.query(CPItem).filter(CPItem.article_id == article.id, CPItem.id != item.id).first()):
        conflict()

    def plain_text(body):
        body = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', ' ', body or '', flags=re.I | re.S)
        return unescape(re.sub(r'<[^>]+>', ' ', body)).strip()

    content = article.content_html or ""
    clean_text = plain_text(content)
    if len(clean_text) < 50:
        raise HTTPException(422, detail={
            "code": "ARTICLE_CONTENT_TOO_SHORT",
            "message": "Mở bản nháp đã liên kết và bổ sung nội dung bài viết (ít nhất 50 ký tự) trước khi kiểm tra.",
        })

    # Compare published Article bodies only, never planner notes or briefs.
    corpus = db.query(Article).filter(
        Article.workspace_id == workspace_id, Article.id != article.id,
        Article.status == "published",
    ).order_by(Article.id).limit(50).all()
    existing_items = [
        {"id": other.id, "title": other.title, "content": plain_text(other.content_html)}
        for other in corpus if len(plain_text(other.content_html).split()) >= 5
    ]

    # Local deterministic checks only; the compatibility flag disables detectors.
    quality_result = await run_full_quality_check(
        clean_text,
        existing_items=existing_items,
        use_gptzero=False
    )

    checked_at = datetime.now(timezone.utc)
    # Current CPItem has no quality columns. Optional legacy NOT NULL columns
    # must not receive unavailable measurements or invented zero values.
    values = {
        "ai_score": quality_result["ai_score"],
        "human_score": quality_result["human_score"],
        "plagiarism_score": quality_result["internal_similarity"],
        "quality_verdict": quality_result["verdict"],
        "quality_checked_at": checked_at,
    }
    for name, value in values.items():
        column = item.__table__.columns.get(name)
        if column is not None and (value is not None or column.nullable):
            setattr(item, name, value)

    _log_activity(
        db, item_id, "quality_checked",
        new_value="Local readability/similarity checked; AI origin unavailable",
    )
    db.commit()

    return {
        "article_id": article.id,
        "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "checked_at": checked_at.isoformat(),
        "internal_similarity": quality_result["internal_similarity"],
        "ai_score":          quality_result["ai_score"],
        "human_score":       quality_result["human_score"],
        "plagiarism_score":  quality_result["internal_similarity"],
        "verdict":           quality_result["verdict"],
        "flagged_count":     len(quality_result["flagged_sentences"]),
        "flagged_sentences": quality_result["flagged_sentences"],
        "error":             quality_result["error"],
        "provenance": quality_result["provenance"],
        "readability": quality_result["readability"],
        "source": quality_result["source"],
    }


# ====================================================================
#  TOPICAL AUTHORITY MAP
# ====================================================================

@router.get("/topical-map")
def get_topical_map(
    workspace_id: int = Depends(require_workspace_access),
    plan_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Build topical authority map from Content Planner items.
    Returns hub-spoke hierarchy with gap analysis.
    """
    from app.services.topical_map import build_topical_map

    q = db.query(CPItem).filter(CPItem.workspace_id == workspace_id)
    if plan_id:
        q = q.filter(CPItem.plan_id == plan_id)

    items = q.all()
    enriched = [_enrich_item(i) for i in items]

    # Get workspace name
    ws_name = ""
    try:
        from app.models.database import Workspace
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if ws:
            ws_name = ws.name or ws.site_url or ""
    except Exception:
        pass

    result = build_topical_map(enriched, ws_name)
    return {"success": True, **result}


# Internal evidence: no provider calls and no projection into public serializers.
from app.models.content_planner import CPEvidenceReview
from app.schemas.content_planner import EvidenceReviewWrite
from sqlalchemy.exc import IntegrityError


def _evidence_item(db, user, workspace_id, item_id):
    from app.cdp.routes import scope
    from app.models.article import Article
    if user.role not in ('superadmin', 'admin', 'editor'):
        raise HTTPException(403, 'Internal evidence requires admin or editor')
    scope(db, user, workspace_id)
    item = db.query(CPItem).filter(CPItem.id == item_id, CPItem.workspace_id == workspace_id).first()
    if not item:
        raise HTTPException(404, 'Item not found')
    if item.plan_id and not db.query(ContentPlan).filter(
            ContentPlan.id == item.plan_id, ContentPlan.workspace_id == workspace_id).first():
        raise HTTPException(409, 'Item plan workspace mismatch')
    if item.article_id:
        article = db.query(Article).filter(Article.id == item.article_id).first()
        if not article or article.workspace_id != workspace_id or article.planner_item_id not in (None, item.id):
            raise HTTPException(409, 'Item article workspace mismatch')
    if db.query(Article).filter(Article.planner_item_id == item.id,
                                Article.workspace_id != workspace_id).first():
        raise HTTPException(409, 'Article workspace mismatch')
    return item


def _evidence_response(record, workspace_id, item_id):
    return {'workspace_id': workspace_id, 'item_id': item_id, 'internal_only': True,
            'review_status': 'pending', 'version': record.version if record else 0,
            'actor_id': record.actor_id if record else None,
            'updated_at': record.updated_at.isoformat() if record else None,
            'evidence': record.payload if record else None}


@router.get('/items/{item_id}/evidence-review')
def get_evidence_review(item_id: int, workspace_id: int = Query(..., gt=0),
                        db: Session = Depends(get_db), user: User = Depends(get_current_active_user)):
    _evidence_item(db, user, workspace_id, item_id)
    record = db.query(CPEvidenceReview).filter_by(item_id=item_id, workspace_id=workspace_id).first()
    return _evidence_response(record, workspace_id, item_id)


@router.put('/items/{item_id}/evidence-review')
def put_evidence_review(item_id: int, body: EvidenceReviewWrite, workspace_id: int = Query(..., gt=0),
                        db: Session = Depends(get_db), user: User = Depends(get_current_active_user)):
    _evidence_item(db, user, workspace_id, item_id)
    # Own-site links are references only; never fetch them.
    from urllib.parse import urlsplit
    hosts = {'matbao.net', 'www.matbao.net', 'wiki.matbao.net'} if workspace_id == 2 else {'matbao.in', 'www.matbao.in'}
    if any(urlsplit(url).hostname not in hosts for url in body.public_urls):
        raise HTTPException(422, 'Public link workspace mismatch')
    values = {'workspace_id': workspace_id, 'version': body.version + 1,
              'payload': body.model_dump(mode='json', exclude={'version'}),
              'actor_id': user.id, 'updated_at': datetime.now(timezone.utc)}
    try:
        if body.version == 0:
            db.add(CPEvidenceReview(item_id=item_id, **values))
            db.flush()
        else:
            changed = db.query(CPEvidenceReview).filter_by(
                item_id=item_id, workspace_id=workspace_id, version=body.version).update(values)
            if changed != 1:
                db.rollback()
                raise HTTPException(409, 'Evidence changed; reload before saving')
        # Generic event only: internal decisions/counts must not leak through planner activity.
        _log_activity(db, item_id, 'evidence_review_saved', user_id=user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Evidence changed; reload before saving')
    db.expire_all()
    return get_evidence_review(item_id, workspace_id, db, user)


# M3 pilot review is independent of legacy planner scheduling/publication status.
from app.models.content_planner import CPDraftReview
from app.schemas.draft_review import DraftReviewWrite
from app.services.draft_review import revision, review_state, public_sources_for_site


def _draft_review_item(db, user, workspace_id, item_id):
    from app.models.workspace import Workspace
    from app.models.account import Account, ACTIVE_STATUSES
    if user.role not in ('admin', 'superadmin'):
        raise HTTPException(403, 'Human review requires internal admin or superadmin')
    # This pilot is limited to confirmed workspace 2 (.net). In particular,
    # workspace 1's unverified headless CMS is not implicitly enabled.
    if workspace_id != 2:
        raise HTTPException(403, 'M3 review is enabled only for confirmed pilot workspace 2')
    # Preserve the established legacy NULL -> internal ownership convention.
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    account = db.query(Account.id, Account.status).filter(Account.id == 1).first()
    if (not workspace or (workspace.account_id or 1) != 1 or not workspace.is_active or
            not account or account.status not in ACTIVE_STATUSES or
            (user.role == 'admin' and getattr(user, 'account_id', None) != 1) or
            (user.role == 'superadmin' and getattr(user, 'account_id', None) not in (None, 1))):
        raise HTTPException(403, 'Verified active internal workspace ownership required')
    return _evidence_item(db, user, workspace_id, item_id)


@router.get('/items/{item_id}/review-state')
def get_draft_review(item_id: int, workspace_id: int = Query(..., gt=0),
                     db: Session = Depends(get_db), user: User = Depends(get_current_active_user)):
    item = _draft_review_item(db, user, workspace_id, item_id)
    _, _, digest = revision(db, item)
    return review_state(db, item, digest)


@router.post('/items/{item_id}/review')
def post_draft_review(item_id: int, body: DraftReviewWrite, workspace_id: int = Query(..., gt=0),
                      db: Session = Depends(get_db), user: User = Depends(get_current_active_user)):
    item = _draft_review_item(db, user, workspace_id, item_id)
    article, source, digest = revision(db, item)
    if body.expected_hash != digest:
        raise HTTPException(409, 'Revision changed; reload Article and review-state before reviewing')
    from app.models.workspace import Workspace
    public_sources_for_site(body.public_sources, db.get(Workspace, workspace_id).site_url)
    if body.decision == 'approved' and (not source or not source.payload.get('public_urls')):
        raise HTTPException(409, 'Selected source evidence version with public links is required')
    if body.decision == 'approved' and not set(source.payload['public_urls']).issubset(
            {s.url for s in body.public_sources}):
        raise HTTPException(422, 'Verify every selected public source')
    db.add(CPDraftReview(item_id=item.id, workspace_id=workspace_id, article_id=article.id,
                        content_hash=digest, source_version=source.version if source else 0,
                        actor_id=user.id, decision=body.decision,
                        payload=body.model_dump(mode='json', exclude={'expected_hash', 'decision'})))
    db.commit()
    return review_state(db, item, digest)


# M4a: internal persisted baseline only; no publication or provider calls.
from app.services.measurement_baseline import BaselineWrite


def _measurement_item(db, user, workspace_id, item_id):
    if workspace_id != 2:
        raise HTTPException(403, 'Measurement baseline is limited to workspace 2')
    return _evidence_item(db, user, workspace_id, item_id)


@router.get('/items/{item_id}/measurement-baseline')
def get_measurement_baseline(item_id: int, workspace_id: int = Query(..., gt=0),
                             db: Session = Depends(get_db), user: User = Depends(get_current_active_user)):
    from app.services.measurement_baseline import state
    return state(db, _measurement_item(db, user, workspace_id, item_id), user)


@router.post('/items/{item_id}/measurement-baseline')
def post_measurement_baseline(item_id: int, body: BaselineWrite, workspace_id: int = Query(..., gt=0),
                              db: Session = Depends(get_db), user: User = Depends(get_current_active_user)):
    from app.services.measurement_baseline import create
    return create(db, _measurement_item(db, user, workspace_id, item_id), user, body)
