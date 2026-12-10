"""
GenSeo AI — Article Management Routes  ★  Content Engine
==========================================================
Save Draft, Schedule, List Drafts, Delete — full article lifecycle.
"""

from __future__ import annotations

from app.services.publication_permission import PublicationHeld, HOLD_REASON, publication_check
import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, List
from uuid import uuid4

from fastapi import APIRouter, HTTPException, BackgroundTasks, Query, Depends
import pydantic
from pydantic import Field, validator

from app.models.database import SessionLocal
from app.models.article import Article
from app.models.auth import User
from app.middleware.auth_middleware import require_platform_admin, require_workspace_access, assert_workspace_access, get_current_active_user, require_admin
from app.core.audit import audit_action

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  Request / Response Models
# ══════════════════════════════════════════════════════════════════════

class SaveDraftRequest(pydantic.BaseModel):
    article_id: Optional[str] = Field(None, description="Existing article ID for update (null = create new)")
    workspace_id: int = Field(..., description="Workspace ID")
    planner_item_id: Optional[int] = Field(None, description="Link to Content Planner item")
    title: str = Field("", description="Tiêu đề bài viết")
    primary_keyword: str = Field("", description="Từ khóa chính")
    content_html: str = Field("", description="HTML nội dung")
    meta_title: str = Field("", description="Meta title SEO")
    meta_description: str = Field("", description="Meta description SEO")
    focus_keyword: str = Field("", description="Focus keyword")
    schema_json: str = Field("", description="JSON-LD schema")
    eeat_score: float = Field(0)
    originality_score: float = Field(0)
    readability_score: float = Field(0)
    word_count: int = Field(0)
    images_json: str = Field("[]", description="JSON images array")
    search_intent: str = Field("")
    target_audience: str = Field("")
    tone: str = Field("")


class ScheduleRequest(pydantic.BaseModel):
    article_id: str = Field(..., description="Article ID to schedule")
    scheduled_at: str = Field(..., description="ISO datetime string, e.g. 2026-04-01T08:00:00+07:00")

class ArticleScheduleRequest(pydantic.BaseModel):
    scheduled_at: datetime

class ArticleScheduleResponse(pydantic.BaseModel):
    article_id: str
    status: str
    scheduled_at: datetime
    celery_task_id: str
    message: str

class ArticleBulkActionRequest(pydantic.BaseModel):
    action: str
    article_ids: List[str]
    scheduled_at: Optional[datetime] = None

class ArticleRetryResponse(pydantic.BaseModel):
    article_id: str
    retry_count: int
    status: str
    message: str

class ArticlePreviewResponse(pydantic.BaseModel):
    article_id: str
    title: str
    meta_title: str = ""
    meta_description: str = ""
    html_content: str
    word_count: int
    eeat_score: float
    primary_keyword: str
    status: str
    scheduled_at: Optional[datetime] = None
    brief_data: Optional[dict] = None

class BulkSmartScheduleRequest(pydantic.BaseModel):
    article_ids: List[str]
    start_date: str = Field(..., description="YYYY-MM-DD")
    # posts_per_week=0 hoặc preferred_days=[] làm vòng chọn ngày quay vô hạn
    # (treo cả event loop) → chặn ngay ở schema.
    posts_per_week: int = Field(3, gt=0, le=100, description="Number of posts per week")
    preferred_days: List[int] = Field([0, 1, 2, 3, 4], min_length=1, description="0=Mon, 6=Sun")
    preferred_time: str = Field("08:00", description="HH:MM in UTC or local timezone (we assume UTC based on frontend)")

    @pydantic.field_validator("preferred_days")
    @classmethod
    def _validate_preferred_days(cls, v):
        if not all(0 <= d <= 6 for d in v):
            raise ValueError("preferred_days values must each be between 0 and 6")
        return v

class BulkSmartScheduleResponse(pydantic.BaseModel):
    success: bool
    scheduled_count: int
    message: str


# ══════════════════════════════════════════════════════════════════════
#  SAVE DRAFT (create or update)
# ══════════════════════════════════════════════════════════════════════

@router.post("/save-draft")
@audit_action("CREATE_ARTICLE", "article",
              get_entity_id=lambda r, **kw: str(r.get("id", "")) if isinstance(r, dict) else None,
              get_entity_name=lambda r, **kw: r.get("title") if isinstance(r, dict) else None)
async def save_draft(request: SaveDraftRequest, current_user: User = Depends(get_current_active_user)):
    """
    Save or update a draft article.
    If article_id is provided, updates existing.
    Otherwise creates a new draft.
    """
    assert_workspace_access(request.workspace_id, current_user)
    db = SessionLocal()
    try:
        if request.article_id:
            # Update existing
            article = db.query(Article).filter(
                Article.id == request.article_id,
            ).first()
            if not article:
                raise HTTPException(404, "Article không tồn tại")
            if article.workspace_id != request.workspace_id:
                raise HTTPException(403, "Article không thuộc workspace này")

            # Omitted metadata must survive content-only/featured-image updates.
            for field in request.model_fields_set - {"article_id", "workspace_id", "planner_item_id"}:
                setattr(article, field, getattr(request, field))
            article.updated_at = datetime.now(timezone.utc)

            db.commit()
            db.refresh(article)

            logger.info("Draft updated: id=%s title='%s'", article.id, article.title[:50])
            return {
                "success": True,
                "article_id": article.id,
                "status": article.status,
                "updated_at": article.updated_at.isoformat() if article.updated_at else None,
                "is_new": False,
            }
        else:
            # Create new
            if request.planner_item_id:
                from app.models.content_planner import CPItem
                planner = db.query(CPItem).filter(
                    CPItem.id == request.planner_item_id,
                    CPItem.workspace_id == request.workspace_id,
                ).with_for_update().first()
                if not planner:
                    raise HTTPException(404, "Planner item không thuộc workspace này")
                linked = db.query(Article).filter(
                    Article.planner_item_id == planner.id,
                    Article.workspace_id == request.workspace_id,
                ).first()
                existing_id = linked.id if linked else None
                if not existing_id and planner.article_id:
                    existing = db.query(Article).filter(Article.id == planner.article_id, Article.workspace_id == request.workspace_id).first()
                    existing_id = existing.id if existing else None
                if existing_id or planner.article_id:
                    raise HTTPException(409, detail={"code": "PLANNER_ARTICLE_EXISTS", "existing_article_id": existing_id, "message": "Planner item đã liên kết bài viết. Hãy mở bài hiện tại."})
            article = Article(
                id=str(uuid4()),
                workspace_id=request.workspace_id,
                planner_item_id=request.planner_item_id,
                title=request.title,
                primary_keyword=request.primary_keyword,
                content_html=request.content_html,
                meta_title=request.meta_title,
                meta_description=request.meta_description,
                focus_keyword=request.focus_keyword,
                schema_json=request.schema_json,
                eeat_score=request.eeat_score,
                originality_score=request.originality_score,
                readability_score=request.readability_score,
                word_count=request.word_count,
                images_json=request.images_json,
                search_intent=request.search_intent,
                target_audience=request.target_audience,
                tone=request.tone,
                status="draft",
            )
            # Inherit the workspace's default schema mode for new articles.
            try:
                from app.models.workspace import Workspace as _WS
                _ws_def = db.query(_WS.schema_mode_default).filter(
                    _WS.id == request.workspace_id).scalar()
                if _ws_def:
                    article.schema_mode = _ws_def
            except Exception:
                pass
            db.add(article)
            db.flush()  # Get article.id early

            # Auto-sync Planner status → "writing" + set bi-directional link
            if request.planner_item_id:
                _sync_planner_status(db, request.planner_item_id, "writing", article_id=article.id, word_count=article.word_count, workspace_id=article.workspace_id)
            else:
                # Use SAVEPOINT so a CPItem flush failure doesn't abort the outer
                # article transaction (PostgreSQL marks the whole tx as aborted on
                # any statement failure, making the subsequent db.commit() fail too).
                try:
                    with db.begin_nested():
                        from app.models.content_planner import CPItem
                        new_cp_item = CPItem(
                            workspace_id=article.workspace_id,
                            plan_id=None,
                            title=article.title or article.primary_keyword or "Untitled Draft",
                            content_type="blog_post",
                            status="writing",
                            priority="medium",
                            primary_keyword=article.primary_keyword,
                            word_count_target=article.word_count or 1500,
                            word_count_actual=article.word_count,
                            article_id=article.id,
                            deadline=datetime.now(timezone.utc).date()
                        )
                        db.add(new_cp_item)
                        db.flush()
                        article.planner_item_id = new_cp_item.id
                        logger.info("Auto-created standalone CPItem %d for new draft %s", new_cp_item.id, article.id)
                except Exception as ce:
                    logger.warning("Failed to auto-create CPItem for standalone draft: %s", ce)

            db.commit()
            db.refresh(article)

            logger.info("New draft saved: id=%s title='%s'", article.id, article.title[:50])
            return {
                "success": True,
                "article_id": article.id,
                "status": "draft",
                "created_at": article.created_at.isoformat() if article.created_at else None,
                "is_new": True,
            }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error("Save draft failed: %s", e, exc_info=True)
        raise HTTPException(500, f"Lưu draft thất bại: {str(e)}")
    finally:
        db.close()


# ── Helper: Sync Planner status ──────────────────────────────────────
# Maps article status → planner item status
ARTICLE_TO_PLANNER_STATUS = {
    "draft": "writing",
    "scheduled": "approved",
    "publishing": "approved",
    "published": "published",
    "failed": "writing",
}

def _sync_planner_status(db, planner_item_id: int, new_status: str,
                        article_id: str = None, word_count: int = None,
                        publish_date=None, workspace_id: int = None):
    """Sync Article status change → Content Planner item status.
    Also sets article_id for bi-directional linking, publish_date for calendar,
    and ensures workspace_id consistency."""
    try:
        from app.models.content_planner import CPItem, CPActivity
        q = db.query(CPItem).filter(CPItem.id == planner_item_id)
        if workspace_id is not None:
            q = q.filter(CPItem.workspace_id == workspace_id)
        item = q.first()
        if not item:
            return
        old_status = item.status

        # Set bi-directional link (article_id on CPItem)
        if article_id and not item.article_id:
            item.article_id = article_id
            logger.info("Planner item %d linked to article %s", planner_item_id, article_id)

        # ★ Fix workspace_id mismatch (ensures CPItem is in same workspace as article)
        # A planner item never moves workspace because an article points at
        # it — the lookup above is already scoped to the article's workspace.

        # Update word count if provided
        if word_count is not None:
            item.word_count_actual = word_count

        # ★ Sync publish_date to planner (ensures calendar visibility)
        if publish_date is not None:
            d = publish_date.date() if hasattr(publish_date, 'date') else publish_date
            item.publish_date = d
            item.deadline = d

        if old_status == new_status:
            return
        item.status = new_status
        item.updated_at = datetime.now(timezone.utc)
        # Log activity
        activity = CPActivity(
            item_id=planner_item_id,
            action="status_changed",
            old_value=old_status,
            new_value=new_status,
        )
        db.add(activity)
        logger.info("Planner item %d status synced: %s → %s", planner_item_id, old_status, new_status)
    except Exception as e:
        logger.warning("Planner sync failed: %s", e)



# ══════════════════════════════════════════════════════════════════════
#  SCHEDULE ARTICLE
# ══════════════════════════════════════════════════════════════════════

def _require_active_workspace(db, workspace_id) -> None:
    """Scheduling into a deactivated (soft-deleted) workspace would still
    publish to its live site later — refuse it up front."""
    from app.models.workspace import Workspace
    if not db.query(Workspace).filter(
        Workspace.id == workspace_id,
        Workspace.is_active == True,  # noqa: E712
    ).first():
        raise HTTPException(400, "Workspace không tồn tại hoặc đã bị tắt.")


@router.post("/schedule")
async def schedule_article(request: ScheduleRequest, current_user: User = Depends(get_current_active_user)):
    """
    Schedule an article for auto-publish at a specific datetime.
    Dispatches a Celery task with eta=scheduled_at.
    """
    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == request.article_id,
        ).first()

        if not article:
            raise HTTPException(404, "Article không tồn tại")
        assert_workspace_access(article.workspace_id, current_user)
        _require_active_workspace(db, article.workspace_id)

        if article.status == "published":
            raise HTTPException(400, "Bài đã được publish, không thể schedule lại")

        # Parse scheduled_at
        try:
            scheduled_dt = datetime.fromisoformat(request.scheduled_at)
        except ValueError:
            raise HTTPException(400, f"Định dạng thời gian không hợp lệ: {request.scheduled_at}")

        # Update article
        article.status = "scheduled"
        article.scheduled_at = scheduled_dt
        article.updated_at = datetime.now(timezone.utc)

        # Dispatch Celery task
        celery_task_id = None
        try:
            from app.tasks import publish_scheduled_article
            if hasattr(publish_scheduled_article, "apply_async"):
                task = publish_scheduled_article.apply_async(
                    args=[article.id],
                    eta=scheduled_dt,
                )
                celery_task_id = task.id
                article.celery_task_id = celery_task_id
                logger.info(
                    "Celery task dispatched: task_id=%s article=%s eta=%s",
                    celery_task_id, article.id, scheduled_dt,
                )
        except Exception as ce:
            logger.warning("Celery dispatch failed (will rely on beat): %s", ce)

        # Sync Planner status → "approved" + set bi-directional link + sync publish_date + workspace
        if article.planner_item_id:
            _sync_planner_status(db, article.planner_item_id, "approved", article_id=article.id, word_count=article.word_count, publish_date=scheduled_dt, workspace_id=article.workspace_id)
        else:
            try:
                from app.models.content_planner import CPItem
                new_cp_item = CPItem(
                    workspace_id=article.workspace_id,
                    plan_id=None,
                    title=article.title or article.primary_keyword or "Untitled Scheduled Article",
                    content_type="blog_post",
                    status="approved",
                    priority="medium",
                    primary_keyword=article.primary_keyword,
                    word_count_target=article.word_count or 1500,
                    word_count_actual=article.word_count,
                    article_id=article.id,  # ← bi-directional link
                    publish_date=scheduled_dt.date(),
                    deadline=scheduled_dt.date(),
                )
                db.add(new_cp_item)
                db.flush()
                article.planner_item_id = new_cp_item.id
                logger.info("Auto-created standalone CPItem %d for article %s", new_cp_item.id, article.id)
            except Exception as ce:
                logger.warning("Failed to auto-create CPItem for standalone article: %s", ce)

        db.commit()
        db.refresh(article)

        logger.info(
            "Article scheduled: id=%s scheduled_at=%s",
            article.id, scheduled_dt,
        )

        return {
            "success": True,
            "article_id": article.id,
            "status": "scheduled",
            "scheduled_at": article.scheduled_at.isoformat(),
            "celery_task_id": celery_task_id,
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error("Schedule failed: %s", e, exc_info=True)
        raise HTTPException(500, f"Lên lịch thất bại: {str(e)}")
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  LIST DRAFTS / ARTICLES
# ══════════════════════════════════════════════════════════════════════

@router.get("/drafts/{workspace_id}")
async def list_drafts(
    workspace_id: int = Depends(require_workspace_access),
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    """
    List articles for a workspace.
    Optional filter: ?status=draft|scheduled|published|failed
    """
    db = SessionLocal()
    try:
        query = db.query(Article).filter(
            Article.workspace_id == workspace_id,
            Article.status != "deleted",
        )

        if status:
            query = query.filter(Article.status == status)

        total = query.count()

        articles = (
            query
            .order_by(Article.updated_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

        return {
            "success": True,
            "articles": [a.to_dict() for a in articles],
            "total": total,
            "limit": limit,
            "offset": offset,
        }
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  GET SINGLE ARTICLE (full content)
# ══════════════════════════════════════════════════════════════════════

@router.get("/article/{article_id}")
async def get_article(article_id: str, current_user: User = Depends(get_current_active_user)):
    """Get full article content by ID."""
    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id,
        ).first()

        if not article:
            raise HTTPException(404, "Article không tồn tại")
        assert_workspace_access(article.workspace_id, current_user)

        return {
            "success": True,
            "article": article.to_full_dict(),
        }
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  DELETE DRAFT (soft delete)
# ══════════════════════════════════════════════════════════════════════

@router.delete("/{article_id}")
@audit_action("DELETE_ARTICLE", "article",
              get_entity_id=lambda r, **kw: kw.get("article_id"))
async def delete_draft(article_id: str, workspace_id: Optional[int] = None, current_user: User = Depends(get_current_active_user)):
    """Soft delete: set status = 'deleted'."""
    db = SessionLocal()
    try:
        article = db.query(Article).filter(Article.id == article_id).first()
        if not article:
            raise HTTPException(404, "Article không tồn tại")
        assert_workspace_access(article.workspace_id, current_user)

        if article.status == "published":
            raise HTTPException(400, "Không thể xóa bài đã published. Hãy xóa trực tiếp trên WordPress.")

        # Cancel Celery task if scheduled
        if article.celery_task_id:
            try:
                from app.celery_app import celery_app
                if celery_app:
                    celery_app.control.revoke(article.celery_task_id, terminate=True)
                    logger.info("Revoked Celery task: %s", article.celery_task_id)
            except Exception:
                pass

        article.status = "deleted"
        article.updated_at = datetime.now(timezone.utc)

        # Cascade: also remove linked Content Planner item
        if article.planner_item_id:
            try:
                from app.models.content_planner import CPItem
                cp_item = db.query(CPItem).filter(CPItem.id == article.planner_item_id, CPItem.workspace_id == article.workspace_id).first()
                if cp_item:
                    db.delete(cp_item)
                    logger.info("Cascade deleted CPItem %d for article %s", article.planner_item_id, article_id)
            except Exception as ce:
                logger.warning("Cascade CPItem delete failed: %s", ce)

        db.commit()

        logger.info("Draft deleted: id=%s title='%s'", article.id, article.title[:50])
        return {"success": True, "article_id": article_id, "status": "deleted"}

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error("Delete draft failed: %s", e, exc_info=True)
        raise HTTPException(500, f"Xóa draft thất bại: {str(e)}")
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  CANCEL SCHEDULE
# ══════════════════════════════════════════════════════════════════════

@router.post("/cancel-schedule/{article_id}")
async def cancel_schedule(article_id: str, current_user: User = Depends(get_current_active_user)):
    """Cancel a scheduled article — revert to draft."""
    db = SessionLocal()
    try:
        article = db.query(Article).filter(Article.id == article_id).first()
        if not article:
            raise HTTPException(404, "Article không tồn tại")
        assert_workspace_access(article.workspace_id, current_user)

        if article.status != "scheduled":
            raise HTTPException(400, f"Article không ở trạng thái scheduled (hiện: {article.status})")

        # Cancel Celery task
        if article.celery_task_id:
            try:
                from app.celery_app import celery_app
                if celery_app:
                    celery_app.control.revoke(article.celery_task_id, terminate=True)
            except Exception:
                pass

        article.status = "draft"
        article.scheduled_at = None
        article.celery_task_id = None
        article.updated_at = datetime.now(timezone.utc)

        # Sync Planner status → "writing"
        if article.planner_item_id:
            _sync_planner_status(db, article.planner_item_id, "writing", workspace_id=article.workspace_id)

        db.commit()

        return {"success": True, "article_id": article_id, "status": "draft"}

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(500, f"Hủy lịch thất bại: {str(e)}")
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  UPDATE CONTENT (TipTap auto-save — called every 2 s by ContentEditor)
# ══════════════════════════════════════════════════════════════════════

class UpdateContentRequest(pydantic.BaseModel):
    content_json: dict = Field(default_factory=dict)
    content_html: Optional[str] = None  # if frontend already serialised HTML

@router.patch("/{article_id}/content")
@router.patch("/article/{article_id}/content")
async def update_article_content(
    article_id: str,
    request: UpdateContentRequest,
    workspace_id: int = Depends(require_workspace_access),
):
    """TipTap auto-save endpoint: persist content_json + derive content_html."""
    if article_id in ("new-draft", "", "undefined", "null"):
        return {"success": False, "reason": "unsaved_article"}

    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id,
            Article.workspace_id == workspace_id,
        ).first()
        if not article:
            raise HTTPException(404, "Article không tồn tại")

        # Derive HTML from TipTap JSON using a lightweight converter
        html = request.content_html or ""
        if not html and request.content_json:
            try:
                from app.services.tiptap_to_html import tiptap_json_to_html
                html = tiptap_json_to_html(request.content_json)
            except Exception:
                # Fallback: store JSON as-is, skip HTML update
                html = ""

        if html:
            article.content_html = html
            # Rough word count from text
            import re as _re
            article.word_count = len(_re.findall(r'\w+', html))

        article.updated_at = datetime.now(timezone.utc)
        db.commit()
        return {"success": True}
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  UPDATE STATUS (generic — with bi-directional Planner sync)
# ══════════════════════════════════════════════════════════════════════

class UpdateStatusRequest(pydantic.BaseModel):
    status: str = Field(..., description="New status: draft|scheduled|published|failed")

@router.patch("/article/{article_id}/status")
@audit_action("UPDATE_ARTICLE", "article",
              get_entity_id=lambda r, **kw: kw.get("article_id"))
async def update_article_status(article_id: str, request: UpdateStatusRequest, current_user: User = Depends(get_current_active_user)):
    """
    Update article status + automatically sync linked Content Planner item.
    Used when publishing via WP callback, Celery task completion, etc.
    """
    db = SessionLocal()
    try:
        article = db.query(Article).filter(Article.id == article_id).first()
        if not article:
            raise HTTPException(404, "Article không tồn tại")
        assert_workspace_access(article.workspace_id, current_user)

        old_status = article.status
        article.status = request.status
        article.updated_at = datetime.now(timezone.utc)

        if request.status == "published" and not article.published_at:
            article.published_at = datetime.now(timezone.utc)

        # Bi-directional sync with Content Planner
        planner_status = ARTICLE_TO_PLANNER_STATUS.get(request.status, "writing")
        if article.planner_item_id:
            _sync_planner_status(db, article.planner_item_id, planner_status, workspace_id=article.workspace_id)
        else:
            # Auto-create CPItem if missing
            from app.models.content_planner import CPItem
            cp_item = CPItem(
                workspace_id=article.workspace_id,
                article_id=article.id,
                title=article.title or article.primary_keyword or "Untitled Article",
                status=planner_status,
                publish_date=article.published_at.date() if article.published_at else (article.scheduled_at.date() if article.scheduled_at else None),
                content_type="blog_post",
                priority="medium",
                primary_keyword=article.primary_keyword,
                word_count_target=max(1500, article.word_count or 0),
                word_count_actual=article.word_count or 0,
            )
            db.add(cp_item)
            db.flush()
            article.planner_item_id = cp_item.id

        db.commit()
        db.refresh(article)

        logger.info(
            "Article status updated: id=%s %s → %s (planner_sync=%s)",
            article_id, old_status, request.status,
            bool(article.planner_item_id),
        )

        return {
            "success": True,
            "article_id": article_id,
            "old_status": old_status,
            "new_status": request.status,
            "planner_synced": bool(article.planner_item_id),
        }

    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error("Status update failed: %s", e, exc_info=True)
        raise HTTPException(500, f"Cập nhật status thất bại: {str(e)}")
    finally:
        db.close()

# ══════════════════════════════════════════════════════════════════════
#  CALENDAR VIEW — Articles grouped by date
# ══════════════════════════════════════════════════════════════════════

def _scope_to_account(query, user, db):
    """workspace_id=0 ("tất cả") chỉ gộp website CỦA KHÁCH người gọi (superadmin: mọi khách)."""
    from app.core.tenant import accessible_workspace_ids
    allowed = accessible_workspace_ids(user, db)
    if allowed is None:
        return query
    return query.filter(Article.workspace_id.in_(allowed or [-1]))


@router.get("/calendar/{workspace_id}")
async def get_article_calendar(
    workspace_id: int,
    month: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
):
    """
    Get articles for calendar view, grouped by date.
    month format: "2026-04" (defaults to current month).
    Use workspace_id=0 to get all workspaces.
    """
    if workspace_id > 0:
        assert_workspace_access(workspace_id, current_user)
    elif current_user.role not in ("admin", "superadmin"):
        raise HTTPException(403, "Chỉ admin mới được xem dữ liệu tổng hợp toàn bộ workspace")

    from collections import defaultdict
    import calendar as cal_mod

    db = SessionLocal()
    try:
        # Default to current month
        if not month:
            now = datetime.now(timezone.utc)
            month = f"{now.year}-{now.month:02d}"

        parts = month.split("-")
        year = int(parts[0])
        mo = int(parts[1])

        # Date range for the month
        _, last_day = cal_mod.monthrange(year, mo)
        start_date = datetime(year, mo, 1)
        end_date = datetime(year, mo, last_day, 23, 59, 59)

        # Query articles
        query = db.query(Article).filter(
            Article.status != "deleted",
        )
        if workspace_id > 0:
            query = query.filter(Article.workspace_id == workspace_id)
        else:
            query = _scope_to_account(query, current_user, db)

        # Include: scheduled in this month, published in this month, or created drafts
        articles = query.filter(
            db.query(Article).filter(
                (Article.scheduled_at >= start_date) & (Article.scheduled_at <= end_date)
                | (Article.published_at >= start_date) & (Article.published_at <= end_date)
                | (Article.status == "draft") & (Article.created_at >= start_date) & (Article.created_at <= end_date)
            ).exists()
        ).all()

        # Simpler approach: just get all articles that match
        articles = query.all()

        # Group by date
        articles_by_date: dict = defaultdict(list)
        for a in articles:
            # Determine the relevant date
            if a.scheduled_at and start_date <= a.scheduled_at <= end_date:
                date_key = a.scheduled_at.strftime("%Y-%m-%d")
            elif a.published_at and start_date <= a.published_at <= end_date:
                date_key = a.published_at.strftime("%Y-%m-%d")
            elif a.status == "draft" and a.created_at and start_date <= a.created_at <= end_date:
                date_key = a.created_at.strftime("%Y-%m-%d")
            else:
                continue  # Not in this month

            articles_by_date[date_key].append(a.to_dict())

        # Summary
        all_articles_this_month = []
        for date_articles in articles_by_date.values():
            all_articles_this_month.extend(date_articles)

        summary = {
            "total_scheduled": sum(1 for a in all_articles_this_month if a["status"] == "scheduled"),
            "total_published": sum(1 for a in all_articles_this_month if a["status"] == "published"),
            "total_draft": sum(1 for a in all_articles_this_month if a["status"] == "draft"),
            "total_failed": sum(1 for a in all_articles_this_month if a["status"] == "failed"),
            "publish_days": sorted(set(
                int(d.split("-")[2]) for d in articles_by_date.keys()
            )),
        }

        return {
            "success": True,
            "month": month,
            "workspace_id": workspace_id,
            "articles_by_date": dict(articles_by_date),
            "summary": summary,
        }
    finally:
        db.close()


@router.get("/upcoming/{workspace_id}")
async def get_upcoming_articles(workspace_id: int, days: int = 7, current_user: User = Depends(get_current_active_user)):
    """
    Get articles scheduled in the next N days.
    Used by Master Dashboard widget.
    """
    if workspace_id > 0:
        assert_workspace_access(workspace_id, current_user)
    elif current_user.role not in ("admin", "superadmin"):
        raise HTTPException(403, "Chỉ admin mới được xem dữ liệu tổng hợp toàn bộ workspace")

    db = SessionLocal()
    try:
        from datetime import timedelta

        now = datetime.now(timezone.utc)
        end = now + timedelta(days=days)

        query = db.query(Article).filter(
            Article.status.in_(["scheduled", "publishing"]),
            Article.scheduled_at >= now,
            Article.scheduled_at <= end,
        )
        if workspace_id > 0:
            query = query.filter(Article.workspace_id == workspace_id)
        else:
            query = _scope_to_account(query, current_user, db)

        articles = query.order_by(Article.scheduled_at.asc()).limit(20).all()

        return {
            "success": True,
            "upcoming": [a.to_dict() for a in articles],
            "total": len(articles),
        }
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  SEARCH ARTICLE BY KEYWORD
# ══════════════════════════════════════════════════════════════════════

@router.get("/search-by-keyword")
async def search_article_by_keyword(
    keyword: str,
    workspace_id: Optional[int] = None,
    current_user: User = Depends(get_current_active_user),
):
    """
    Find existing article matching a keyword.
    Used by Optimization Gap to find articles that need improvement.
    Returns the best match (most recent non-deleted article).
    """
    db = SessionLocal()
    try:
        from sqlalchemy import func

        query = db.query(Article).filter(
            Article.status != "deleted",
            func.lower(Article.primary_keyword).contains(keyword.lower()),
        )
        if workspace_id:
            assert_workspace_access(workspace_id, current_user)
            query = query.filter(Article.workspace_id == workspace_id)
        else:
            # Không chỉ định workspace (tìm chéo website) — vẫn chỉ trong các
            # website của khách người gọi, và trong workspace_ids nếu bị giới hạn.
            query = _scope_to_account(query, current_user, db)

        article = query.order_by(Article.updated_at.desc()).first()

        if article:
            return {
                "success": True,
                "found": True,
                "article": article.to_dict(),
            }
        else:
            return {
                "success": True,
                "found": False,
                "article": None,
            }
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  ARTICLE MANAGER V2 ADDITIONAL ENDPOINTS
# ══════════════════════════════════════════════════════════════════════

@router.get("/items")
async def get_article_items_v2(
    workspace_id: int = Depends(require_workspace_access),
    per_page: int = 100,
    page: int = 1,
    keyword: Optional[str] = None,
    status: Optional[str] = None,
    content_type: Optional[str] = None,
    assigned_to: Optional[str] = None,
    deadline_from: Optional[str] = None,
    deadline_to: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_dir: Optional[str] = None,
):
    """
    V2 Endpoint for listing filtering sorting articles
    """
    from sqlalchemy import func, desc, asc
    db = SessionLocal()
    try:
        query = db.query(Article).filter(
            Article.workspace_id == workspace_id,
            Article.status != "deleted"
        )
        
        if keyword:
            q = keyword.lower()
            query = query.filter(
                (func.lower(Article.title).contains(q)) | 
                (func.lower(Article.primary_keyword).contains(q))
            )
            
        if status and status != "all":
            query = query.filter(Article.status == status)
            
        # Ignore content_type & assigned_to (not mapped to Article model but matching ContentPlanner signatures for simplicity)
        
        # We map deadline to either created_at or scheduled_at depending on status/filters.
        # Use created_at broadly for creation filters.
        if deadline_from:
            try:
                dt_from = datetime.fromisoformat(deadline_from)
                query = query.filter(Article.created_at >= dt_from)
            except Exception:
                pass
            
        if deadline_to:
            try:
                dt_to = datetime.fromisoformat(deadline_to)
                query = query.filter(Article.created_at <= dt_to)
            except Exception:
                pass
            
        total = query.count()
        
        # Sort
        if sort_by and hasattr(Article, sort_by):
            col = getattr(Article, sort_by)
            if sort_dir == "asc":
                query = query.order_by(asc(col))
            else:
                query = query.order_by(desc(col))
        else:
            query = query.order_by(desc(Article.updated_at))
            
        offset = (page - 1) * per_page
        articles = query.offset(offset).limit(per_page).all()
        
        return {
            "success": True,
            "items": [a.to_dict() for a in articles],
            "total": total,
            "page": page,
            "per_page": per_page
        }
    except Exception as e:
        logger.error(f"Error fetching article items: {e}")
        raise HTTPException(500, detail=str(e))
    finally:
        db.close()


@router.get("/status-counts")
async def get_article_status_counts(
    workspace_id: int = Depends(require_workspace_access),
):
    """
    Per-status article counts for the Article Manager toolbar tabs.

    Article Manager used to derive these client-side by downloading up to 500
    full article rows every 8s while a publish was in flight. A GROUP BY here
    returns the same numbers in a few hundred bytes.
    """
    from sqlalchemy import func

    db = SessionLocal()
    try:
        rows = (
            db.query(Article.status, func.count(Article.id))
            .filter(
                Article.workspace_id == workspace_id,
                Article.status != "deleted",
            )
            .group_by(Article.status)
            .all()
        )
        counts = {status: count for status, count in rows}
        counts["all"] = sum(counts.values())
        return {"success": True, "counts": counts}
    except Exception as e:
        logger.error(f"Error fetching article status counts: {e}")
        raise HTTPException(500, detail=str(e))
    finally:
        db.close()


@router.post("/{article_id}/schedule", response_model=ArticleScheduleResponse)
async def schedule_article_v2(
    article_id: str,
    payload: ArticleScheduleRequest,
    workspace_id: int = Depends(require_workspace_access),
):
    """
    Đặt lịch publish article lên WordPress.
    scheduled_at phải là tương lai (UTC).
    """
    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id,
            Article.workspace_id == workspace_id,
        ).first()

        if not article:
            raise HTTPException(404, "Article không tồn tại")
        _require_active_workspace(db, workspace_id)

        if article.status not in ("draft", "failed"):
            raise HTTPException(
                status_code=400,
                detail=f"Không thể schedule article ở trạng thái '{article.status}'",
            )

        now = datetime.now(timezone.utc)
        if payload.scheduled_at is None:
            raise HTTPException(400, "Thiếu trường scheduled_at")
        scheduled_at = payload.scheduled_at
        
        if scheduled_at.tzinfo is None:
            scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)

        if scheduled_at <= now:
            raise HTTPException(
                status_code=400,
                detail="scheduled_at phải là thời điểm trong tương lai",
            )

        article.status = "scheduled"
        article.scheduled_at = scheduled_at

        # Sync with Content Planner
        from app.models.content_planner import CPItem
        if getattr(article, "planner_item_id", None):
            cp_item = db.query(CPItem).filter(CPItem.id == article.planner_item_id, CPItem.workspace_id == article.workspace_id).first()
            if cp_item:
                cp_item.status = "scheduled"
                cp_item.publish_date = scheduled_at.date()
        else:
            # Auto-create CPItem if it doesn't exist so it appears on planner
            cp_item = CPItem(
                workspace_id=workspace_id,
                article_id=article.id,
                title=article.title or article.primary_keyword or "Untitled Article",
                status="scheduled",
                publish_date=scheduled_at.date(),
                content_type="blog_post",
                priority="medium",
                primary_keyword=article.primary_keyword,
                word_count_target=max(1500, article.word_count or 0),
                word_count_actual=article.word_count or 0,
            )
            db.add(cp_item)
            db.flush() # flush to get the id
            article.planner_item_id = cp_item.id

        db.commit()
        db.refresh(article)

        delay_seconds = int((scheduled_at - now).total_seconds())

        task_id = None
        try:
            from app.tasks import publish_scheduled_article
            if hasattr(publish_scheduled_article, "apply_async"):
                task = publish_scheduled_article.apply_async(
                    args=[article.id],
                    countdown=delay_seconds,
                    task_id=f"wp-publish-{article.id}",
                )
                task_id = task.id
                article.celery_task_id = task_id
                db.commit()
        except Exception as e:
            logger.warning("Failed to dispatch schedule task: %s", e)

        return ArticleScheduleResponse(
            article_id=article_id,
            status="scheduled",
            scheduled_at=scheduled_at,
            celery_task_id=task_id or "",
            message=f"Đã lên lịch publish vào {scheduled_at.strftime('%d/%m/%Y %H:%M')} UTC",
        )
    finally:
        db.close()


@router.delete("/{article_id}/schedule", response_model=dict)
async def cancel_schedule_v2(
    article_id: str,
    workspace_id: int = Depends(require_workspace_access),
):
    """Huỷ lịch publish đã đặt."""
    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id,
            Article.workspace_id == workspace_id,
        ).first()

        if not article:
            raise HTTPException(404, "Article không tồn tại")

        if article.status != "scheduled":
            raise HTTPException(400, "Article không ở trạng thái scheduled")

        if article.celery_task_id:
            try:
                from app.celery_app import celery_app
                if celery_app:
                    celery_app.control.revoke(article.celery_task_id, terminate=True)
            except Exception:
                pass

        article.status = "draft"
        article.scheduled_at = None
        article.celery_task_id = None

        # Sync with Content Planner
        if getattr(article, "planner_item_id", None):
            from app.models.content_planner import CPItem
            cp_item = db.query(CPItem).filter(CPItem.id == article.planner_item_id, CPItem.workspace_id == article.workspace_id).first()
            if cp_item:
                cp_item.status = "writing"  # fallback to writing/drafting 
                cp_item.publish_date = None

        db.commit()

        return {
            "success": True,
            "message": "Đã huỷ lịch publish",
            "article_id": str(article_id),
        }
    finally:
        db.close()


@router.post("/{article_id}/unpublish-cms", response_model=dict)
async def unpublish_article_cms(
    article_id: str,
    workspace_id: int = Depends(require_workspace_access),
):
    """
    Remove a published article from a headless CMS and return it to draft.

    Publishing to the CMS was one-way: once a post was live there was no way to
    take it down from GenSeo, which also made a publish impossible to test
    without leaving something behind on the live site.
    """
    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id, Article.workspace_id == workspace_id,
        ).first()
        if not article:
            raise HTTPException(404, "Article không tồn tại")

        from app.models.workspace import Workspace

        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        platform = getattr(workspace, "platform_type", "wordpress") or "wordpress"
        if platform != "cms_headless":
            raise HTTPException(400, "Chỉ áp dụng cho workspace dùng CMS headless.")

        post_id = getattr(article, "cms_post_id", None)
        if not post_id:
            raise HTTPException(400, "Bài này chưa từng được đăng lên CMS.")

        from app.services.cms_headless_service import unpublish_article_from_cms
        res = await unpublish_article_from_cms(
            (getattr(workspace, "nextjs_api_url", "") or "").strip(),
            (getattr(workspace, "cms_username", "") or "").strip(),
            (getattr(workspace, "cms_password", "") or "").strip(),
            str(post_id),
        )
        if not res.get("success"):
            raise HTTPException(502, res.get("error") or "Gỡ bài trên CMS thất bại")

        article.status = "draft"
        article.cms_post_id = None
        article.cms_post_url = None
        article.published_at = None
        db.commit()
        return {
            "success": True,
            "message": "Đã gỡ bài khỏi CMS và trả về nháp",
            "article_id": str(article_id),
        }
    finally:
        db.close()


@router.post("/{article_id}/publish", response_model=dict)
@audit_action("PUBLISH_ARTICLE", "article",
              get_entity_id=lambda r, **kw: kw.get("article_id"))
async def publish_now(
    article_id: str,
    workspace_id: int = Depends(require_workspace_access),
    category_id: Optional[int] = Query(None),
    hienthi: Optional[bool] = Query(None),  # News only: hiển thị công khai (None→mặc định hiện)
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """Publish ngay lập tức lên WordPress. Fallback trực tiếp nếu không có Celery."""
    from app.models.workspace import Workspace

    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id,
            Article.workspace_id == workspace_id,
        ).first()

        if not article:
            raise HTTPException(404, "Article không tồn tại")

        if article.status not in ("draft", "failed", "scheduled", "publishing"):
            raise HTTPException(
                400, f"Không thể publish article ở trạng thái '{article.status}'"
            )

        publication_check(db, workspace_id)()

        # Validate publish credentials per platform
        workspace = db.query(Workspace).filter(
            Workspace.id == workspace_id, Workspace.is_active == True,
        ).first()
        if not workspace:
            raise HTTPException(400, "Workspace không tồn tại hoặc đã bị tắt.")
        platform = getattr(workspace, "platform_type", "wordpress") or "wordpress"
        if platform == "matbao_news":
            if not getattr(workspace, "news_api_key", None):
                raise HTTPException(
                    400,
                    "matbao.net News chưa được kết nối. Vào Workspaces → matbao.net News → "
                    "dán API key (liên hệ dev matbao.net cấp khi go-live)."
                )
        elif platform == "cms_headless":
            if not getattr(workspace, "nextjs_api_url", None):
                raise HTTPException(
                    400,
                    "CMS chưa được kết nối. Vào Workspaces → CMS headless → nhập CMS API base URL."
                )
            if not getattr(workspace, "cms_username", None) or not getattr(workspace, "cms_password", None):
                raise HTTPException(
                    400,
                    "Chưa cấu hình tài khoản đăng bài của CMS. Vào Workspaces → CMS headless → "
                    "nhập email + mật khẩu (CMS này không có API key, chỉ đăng nhập được bằng tài khoản)."
                )
        elif not workspace.wp_username or not workspace.wp_app_password:
            raise HTTPException(
                400,
                "WordPress chưa được kết nối. Vào Settings → Workspaces → điền WP Username + App Password."
            )

        article.status = "publishing"
        article.celery_task_id = None
        db.commit()

        # Bỏ qua Celery trong môi trường dev hiện tại vì worker chưa chạy
        celery_dispatched = False
        task_id = None

        # Fallback: direct publish via BackgroundTasks (no Celery needed)
        if not celery_dispatched:
            background_tasks.add_task(
                _direct_publish, str(article.id), workspace_id, category_id, hienthi
            )

        _dest = {
            "matbao_news": "matbao.net News",
            "cms_headless": "CMS của site",
        }.get(platform, "WordPress")
        return {
            "success": True,
            "message": f"Đang publish lên {_dest}...",
            "article_id": str(article_id),
            "celery_task_id": task_id or "",
            "mode": "celery" if celery_dispatched else "direct",
        }
    finally:
        db.close()


async def _direct_publish(article_id: str, workspace_id: int, category_id: Optional[int] = None, hienthi: Optional[bool] = None):
    """Direct publish fallback — no Celery required."""
    import json as _json

    db = SessionLocal()
    try:
        article = db.query(Article).filter(Article.id == article_id, Article.workspace_id == workspace_id).first()
        if not article:
            return

        check = publication_check(db, workspace_id)
        check()

        from app.models.workspace import Workspace
        workspace = db.query(Workspace).filter(
            Workspace.id == workspace_id,
        ).first()
        if not workspace:
            raise PublicationHeld()

        # ── matbao.net News (Tin tức) path — separate CMS, not WordPress ──
        platform = getattr(workspace, "platform_type", "wordpress") or "wordpress"
        if platform == "matbao_news":
            from app.services.news_publisher_service import publish_article_to_news
            news_res = await publish_article_to_news(article, workspace, category_id, hienthi, publication_check=check)
            if news_res.get("success"):
                article.status = "published"
                article.news_post_id = news_res.get("post_id") or article.news_post_id
                article.news_post_url = news_res.get("post_url") or article.news_post_url
                article.published_at = datetime.now(timezone.utc)
                article.error_message = None
            else:
                article.status = "failed"
                article.error_message = (news_res.get("error") or "Publish News thất bại")[:500]
            db.commit()
            return

        if platform == "cms_headless":
            from app.services.cms_headless_service import publish_article_to_cms
            cms_res = await publish_article_to_cms(article, workspace, publication_check=check)
            if cms_res.get("success"):
                article.status = "published"
                article.cms_post_id = cms_res.get("post_id") or article.cms_post_id
                article.cms_post_url = cms_res.get("post_url") or article.cms_post_url
                article.published_at = datetime.now(timezone.utc)
                article.error_message = None
            else:
                article.status = "failed"
                article.error_message = (cms_res.get("error") or "Publish CMS thất bại")[:500]
            db.commit()
            return

        if not workspace.wp_username:
            article.status = "failed"
            article.error_message = "Workspace chưa kết nối WordPress"
            db.commit()
            return

        from app.services.wp_publisher import publish_to_wordpress, fetch_wp_categories, upload_media_to_wp
        from app.utils.url_validator import safe_fetch
        import httpx
        import base64
        import re as _re
        import os as _os
        from urllib.parse import urlparse as _urlparse

        images = _json.loads(article.images_json or "[]")

        # ── PRE-PROCESS: Download backend images and upload to WP ──
        wp_site_host = _urlparse(workspace.wp_base_url).netloc.lower()

        async def _fetch_bytes(url: str) -> bytes | None:
            try:
                async with httpx.AsyncClient(timeout=30, verify=False) as hc:
                    r = await safe_fetch(hc, url, field_name="image_url")
                    if r.status_code == 200:
                        return r.content
            except Exception as exc:
                logger.warning("Cannot download image %s: %s", url, exc)
            return None

        # Collect backend img URLs from content_html
        content_html = article.content_html or ""
        raw_src_urls = _re.findall(r'src="(https?://[^"]+)"', content_html, _re.I)
        content_img_urls = [
            u for u in raw_src_urls
            if _urlparse(u).netloc.lower() != wp_site_host
            and _re.search(r'\.(jpg|jpeg|png|gif|webp)', u, _re.I)
        ]

        # Collect backend URLs from images_json
        json_img_entries = [(img.get("url", ""), img) for img in images if img.get("url") and not img.get("image_base64")]

        # Upload all unique backend images to WP
        url_to_media: dict = {}
        all_urls = list(dict.fromkeys(content_img_urls + [u for u, _ in json_img_entries]))
        for img_url in all_urls:
            if not img_url:
                continue
            img_bytes = await _fetch_bytes(img_url)
            if not img_bytes:
                continue
            filename = _os.path.basename(_urlparse(img_url).path.split("?")[0]) or "image.jpg"
            try:
                media = await upload_media_to_wp(
                    site_url=workspace.wp_base_url,
                    wp_username=workspace.wp_username,
                    wp_app_password=workspace.wp_app_password,
                    image_bytes=img_bytes,
                    filename=filename,
                    alt_text="",
                )
                url_to_media[img_url] = media
                logger.info("Pre-uploaded image %s → WP id=%d", filename, media["id"])
                await asyncio.sleep(1.0)
            except Exception as exc:
                logger.warning("Failed to pre-upload image %s: %s", img_url, exc)

        # Replace backend URLs in content_html with WP media URLs
        for backend_url, media_info in url_to_media.items():
            content_html = content_html.replace(backend_url, media_info["source_url"])

        # Find featured_media_id from images_json
        override_featured_media_id = 0
        for img_url, img_meta in json_img_entries:
            if img_meta.get("type") == "featured" and img_url in url_to_media:
                override_featured_media_id = url_to_media[img_url]["id"]
                break

        # ── CATEGORY MAPPING: use manual selection or AI fallback ──
        matched_cat_id: Optional[int] = category_id if category_id else None
        if not matched_cat_id:
            try:
                wp_cats = await fetch_wp_categories(
                    site_url=workspace.wp_base_url,
                    wp_username=workspace.wp_username,
                    wp_app_password=workspace.wp_app_password
                )
                if wp_cats:
                    from google import genai
                    from google.genai import types
                    from app.config import get_settings
                    import re
                    settings = get_settings()
                    if settings.GEMINI_API_KEY:
                        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)
                        cats_str = _json.dumps(wp_cats, ensure_ascii=False)
                        prompt = (
                            f"You are an SEO categorizer. Assign the best WordPress category ID for an article titled '{article.title}'. "
                            f"Available categories: {cats_str}. "
                            "Reply ONLY with the integer ID of the best match. If none fit well, reply with 0."
                        )
                        res = client.models.generate_content(
                            model=settings.GEMINI_MODEL,
                            contents=prompt,
                        )
                        match = re.search(r'\d+', res.text)
                        if match:
                            cat_id = int(match.group())
                            if cat_id > 0 and any(c["id"] == cat_id for c in wp_cats):
                                matched_cat_id = cat_id
                                logger.info(f"Auto-categorized article '{article.title}' to WP Category ID: {cat_id}")
            except Exception as e:
                logger.warning(f"Failed to auto-categorize: {e}")

        # ── Schema markup (mode-aware, de-dupe, idempotent) ──────────────
        # Build per schema_mode + whether the site runs RankMath/Yoast (they
        # already emit Article — so auto_safe suppresses ours). Inject as a
        # <script type=ld+json> INTO the content (renders on any theme/plugin;
        # markers make re-publish replace, not duplicate). We no longer rely on
        # rank_math_schema meta (RankMath stores its own format there).
        _schema_meta = None  # method='meta' → _genseo_schema_* dict for WP helper
        try:
            from app.services.schema_generator_service import (
                build_schema, build_schema_meta, inject_schema_script, strip_schema_block)
            _method = getattr(workspace, "schema_inject_method", "content") or "content"
            _schema_str = ""
            _mode = getattr(article, "schema_mode", None) or "auto_safe"
            if getattr(workspace, "schema_enabled", True):
                _has_plugin = (workspace.seo_plugin or "").lower() in ("rankmath", "yoast")
                if getattr(article, "schema_auto_generated", True):
                    _schema_str = build_schema(article, workspace, schema_mode=_mode,
                                               has_seo_plugin=_has_plugin)["schema_json"]
                else:
                    _schema_str = article.schema_json or ""  # user override
                if _schema_str and getattr(workspace, "schema_auto_validate", True):
                    from app.services.schema_validation_service import assess
                    if not assess(_schema_str, has_seo_plugin=_has_plugin)["valid"]:
                        logger.warning("Schema invalid — skip injection")
                        _schema_str = ""
            if _method == "meta":
                # Schema goes to post meta (WP helper renders it in <head>); make
                # sure it is NOT also in the body.
                content_html = strip_schema_block(content_html)
                if _schema_str:
                    _hint = {"rankmath": "rank_math", "yoast": "yoast"}.get(
                        (workspace.seo_plugin or "").lower(), "none")
                    _schema_meta = build_schema_meta(_schema_str, _mode, _hint)
            else:  # content (default)
                content_html = inject_schema_script(content_html, _schema_str)
        except Exception as _e:
            logger.warning("schema handling failed (non-blocking): %s", _e)

        result = await publish_to_wordpress(
            site_url=workspace.wp_base_url,
            wp_username=workspace.wp_username,
            wp_app_password=workspace.wp_app_password,
            title=article.title,
            html_content=content_html,
            meta_title=article.meta_title or "",
            meta_description=article.meta_description or "",
            slug=None,
            categories=[matched_cat_id] if matched_cat_id else None,
            publish_now=True,
            seo_plugin=workspace.seo_plugin or "rankmath",
            focus_keyword=article.focus_keyword or "",
            schema_json="",  # schema is in content (<script>) or post meta, not rank_math_schema
            images=[],
            override_featured_media_id=override_featured_media_id,
            schema_meta=_schema_meta,
            publication_check=check,
        )

        if result.success:
            article.status = "published"
            article.wp_post_id = result.post_id
            article.wp_post_url = result.post_url
            article.published_at = datetime.now(timezone.utc)
            article.error_message = None
            article.schema_meta_sync = getattr(result, "schema_meta_sync", "") or ""
            logger.info("✅ Direct publish OK: id=%s url=%s schema_meta=%s",
                        article_id, result.post_url, article.schema_meta_sync or "n/a")
        else:
            article.status = "failed"
            article.error_message = result.error
            logger.error("❌ Direct publish failed: %s — %s", article_id, result.error)

        db.commit()

        # Close the Publish→Track loop (non-blocking; after publish commit).
        if result.success:
            from app.services.content_loop import link_published_article
            link_published_article(db, article)
    except PublicationHeld:
        db.rollback()
        article = db.query(Article).filter(Article.id == article_id, Article.workspace_id == workspace_id).first()
        if article and article.status in ("publishing", "scheduled"):
            article.status = "scheduled" if article.scheduled_at else "draft"
            article.error_message = HOLD_REASON
            db.commit()
        return {"held": True, "reason": HOLD_REASON}
    except Exception as e:
        logger.error("❌ _direct_publish exception: %s", e, exc_info=True)
        try:
            article = db.query(Article).filter(Article.id == article_id, Article.workspace_id == workspace_id).first()
            if article and article.status == "publishing":
                article.status = "failed"
                article.error_message = str(e)[:500]
                db.commit()
        except Exception:
            pass
    finally:
        db.close()



@router.post("/{article_id}/retry", response_model=ArticleRetryResponse)
async def retry_publish(
    article_id: str,
    workspace_id: int = Depends(require_workspace_access),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """Retry publish cho article bị Failed."""
    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id,
            Article.workspace_id == workspace_id,
        ).first()

        if not article:
            raise HTTPException(404, "Article không tồn tại")

        if article.status != "failed":
            raise HTTPException(400, "Chỉ retry được article ở trạng thái failed")

        publication_check(db, workspace_id)()
        article.status = "publishing"
        article.error_message = None
        # In current schema, retry_count might not exist. If not, fallback:
        retry_count = getattr(article, "retry_count", 0) + 1
        if hasattr(article, "retry_count"):
            article.retry_count = retry_count
        db.commit()

        task_id = None
        celery_dispatched = False
        
        # Bỏ qua Celery (local worker không chạy) -> Dùng direct fallback
        if not celery_dispatched:
            background_tasks.add_task(
                _direct_publish, str(article.id), workspace_id
            )

        return ArticleRetryResponse(
            article_id=article_id,
            retry_count=retry_count,
            status="publishing",
            message="Đang thử lại...",
        )
    finally:
        db.close()


@router.post("/bulk", response_model=dict)
async def bulk_action(
    payload: ArticleBulkActionRequest,
    workspace_id: int = Depends(require_workspace_access),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    """
    Bulk: publish_now | schedule | delete
    payload.action: 'publish_now' | 'delete' | 'schedule'
    """
    db = SessionLocal()
    try:
        articles = db.query(Article).filter(
            Article.id.in_(payload.article_ids),
            Article.workspace_id == workspace_id,
        ).all()

        if len(articles) != len(payload.article_ids):
            raise HTTPException(400, "Một số article không tồn tại hoặc không thuộc workspace này")
        if payload.action in ("schedule", "publish_now"):
            _require_active_workspace(db, workspace_id)

        results = {
            "success": [],
            "skipped": [],
            "errors": [],
        }

        now = datetime.now(timezone.utc)

        for article in articles:
            aid = str(article.id)
            try:
                if payload.action == "delete":
                    if article.status == "published":
                        results["skipped"].append({"id": aid, "reason": "Không xoá article đã published"})
                        continue
                    # Soft delete
                    article.status = "deleted"
                    results["success"].append(aid)

                elif payload.action == "publish_now":
                    if article.status not in ("draft", "failed"):
                        results["skipped"].append({"id": aid, "reason": f"Status '{article.status}' không publish được"})
                        continue
                    publication_check(db, workspace_id)()
                    article.status = "publishing"
                    
                    # Bypass Celery and use direct publish
                    background_tasks.add_task(
                        _direct_publish, aid, workspace_id
                    )
                    results["success"].append(aid)

                elif payload.action == "schedule":
                    if payload.scheduled_at is None:
                        raise ValueError("Thiếu scheduled_at cho action schedule")
                    scheduled_at = payload.scheduled_at
                    if scheduled_at.tzinfo is None:
                        # Fallback to UTC if timezone is missing
                        scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
                    if scheduled_at <= now:
                        results["skipped"].append({"id": aid, "reason": "scheduled_at phải là tương lai"})
                        continue

                    article.status = "scheduled"
                    article.scheduled_at = scheduled_at
                    delay = int((scheduled_at - now).total_seconds())
                    try:
                        from app.tasks import publish_scheduled_article
                        if hasattr(publish_scheduled_article, "apply_async"):
                            task = publish_scheduled_article.apply_async(
                                args=[aid], countdown=delay, task_id=f"wp-bulk-publish-{aid}"
                            )
                            article.celery_task_id = task.id
                    except Exception as _celery_err:
                        logger.warning("Celery dispatch failed for article %s: %s", aid, _celery_err)
                    results["success"].append(aid)

            except Exception as e:
                results["errors"].append({"id": aid, "error": str(e)})

        db.commit()
        return {
            "action": payload.action,
            "total": len(articles),
            "results": results,
        }
    finally:
        db.close()


@router.post("/bulk-smart-schedule", response_model=BulkSmartScheduleResponse)
async def bulk_smart_schedule(
    payload: BulkSmartScheduleRequest,
    workspace_id: int = Depends(require_workspace_access)
):
    """
    Bulk schedule articles automatically spreading them over the preferred days and times.
    """
    db = SessionLocal()
    try:
        _require_active_workspace(db, workspace_id)
        from app.models.content_planner import CPItem
        
        articles = db.query(Article).filter(
            Article.workspace_id == workspace_id,
            Article.id.in_(payload.article_ids)
        ).all()
        
        if not articles:
            return BulkSmartScheduleResponse(
                success=False,
                scheduled_count=0,
                message="Không tìm thấy bài viết nào"
            )
            
        start_date = datetime.strptime(payload.start_date, "%Y-%m-%d").date()
        preferred_days = set(payload.preferred_days)
        time_parts = payload.preferred_time.split(":")
        pref_hour = int(time_parts[0]) if len(time_parts) > 0 else 8
        pref_minute = int(time_parts[1]) if len(time_parts) > 1 else 0
        
        scheduled_count = 0
        errors: list[dict] = []
        current_date = start_date
        posts_scheduled_this_week = 0
        current_week = start_date.isocalendar()[1]

        for article in articles:
            try:
                # Find next available day
                for _ in range(3650):  # bounded ~10 years out; defense-in-depth alongside the schema validation above
                    week_of_year = current_date.isocalendar()[1]
                    if week_of_year != current_week:
                        current_week = week_of_year
                        posts_scheduled_this_week = 0

                    if current_date.weekday() in preferred_days and posts_scheduled_this_week < payload.posts_per_week:
                        break

                    current_date += timedelta(days=1)
                else:
                    raise ValueError("Could not find a valid schedule slot within 10 years")

                scheduled_dt = datetime(
                    current_date.year, current_date.month, current_date.day,
                    pref_hour, pref_minute, 0, tzinfo=timezone.utc
                )

                article.status = "scheduled"
                article.scheduled_at = scheduled_dt

                # Sync with Content Planner if needed
                if getattr(article, "planner_item_id", None):
                    cp_item = db.query(CPItem).filter(CPItem.id == article.planner_item_id, CPItem.workspace_id == article.workspace_id).first()
                    if cp_item:
                        cp_item.status = "scheduled"
                        cp_item.publish_date = scheduled_dt.date()

                scheduled_count += 1
                posts_scheduled_this_week += 1

                delay = int((scheduled_dt - datetime.now(timezone.utc)).total_seconds())
                if delay > 0:
                    try:
                        from app.tasks import publish_scheduled_article
                        if hasattr(publish_scheduled_article, "apply_async"):
                            task = publish_scheduled_article.apply_async(
                                args=[article.id], countdown=delay, task_id=f"wp-smart-bulk-publish-{article.id}"
                            )
                            article.celery_task_id = task.id
                    except Exception as _celery_err:
                        logger.warning("Celery smart-schedule failed for article %s: %s", article.id, _celery_err)
            except Exception as item_err:
                # Isolate per-article failures (giống endpoint /bulk) — một bài lỗi
                # không được làm mất những bài đã lên lịch thành công trong cùng batch.
                logger.warning("Smart-schedule failed for article %s: %s", getattr(article, "id", "?"), item_err)
                errors.append({"article_id": article.id, "error": str(item_err)})
                continue

        db.commit()
        msg = f"Đã lên lịch {scheduled_count} bài viết thành công"
        if errors:
            msg += f", {len(errors)} bài lỗi (đã bỏ qua)"
        return BulkSmartScheduleResponse(
            success=True,
            scheduled_count=scheduled_count,
            message=msg,
        )
    except Exception as e:
        logger.error(f"Bulk smart schedule error: {e}")
        raise HTTPException(500, detail=str(e))
    finally:
        db.close()




@router.get("/{article_id}/preview", response_model=ArticlePreviewResponse)
async def get_preview(
    article_id: str,
    workspace_id: int = Depends(require_workspace_access),
):
    """Trả về HTML content để render preview."""
    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id,
            Article.workspace_id == workspace_id,
        ).first()

        if not article:
            raise HTTPException(404, "Article không tồn tại")

        html_content = article.content_html or "<p>Chưa có nội dung</p>"

        brief_data = None
        if article.planner_item_id:
            from app.models.content_planner import ContentBrief
            cb = db.query(ContentBrief).filter(
                ContentBrief.item_id == article.planner_item_id,
                ContentBrief.workspace_id == article.workspace_id,
            ).first()
            if cb:
                brief_data = {
                    "article_id": str(article.id),
                    "primary_keyword": cb.target_keyword or article.primary_keyword or "",
                    "secondary_keywords": cb.secondary_keywords or [],
                    "title_suggestions": [cb.title or article.title or ""],
                    "target_word_count": cb.word_count_target or article.word_count or 1500,
                    "outline": cb.outline or [],
                    "key_points": cb.key_points or [],
                    "faq_items": cb.faq_items or [],
                    "tone": cb.tone_of_voice or "",
                    "target_audience": cb.target_audience or "",
                    "meta_description": cb.meta_description or "",
                }

        return ArticlePreviewResponse(
            article_id=str(article_id),
            title=article.title or "Chưa có tiêu đề",
            meta_title=article.meta_title or "",
            meta_description=article.meta_description or "",
            html_content=html_content,
            word_count=article.word_count or 0,
            eeat_score=article.eeat_score or 0,
            primary_keyword=article.primary_keyword or "",
            status=article.status,
            scheduled_at=article.scheduled_at,
            brief_data=brief_data,
        )
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  AIO Optimization Score — chấm điểm bài viết trước khi publish
# ══════════════════════════════════════════════════════════════════════

@router.get("/{article_id}/aio-score")
async def get_article_aio_score(article_id: str, workspace_id: int = Depends(require_workspace_access)):
    """
    Chấm điểm 7 tín hiệu AIO Optimization cho bài viết đang lưu trong DB.
    Không cần publish — chạy trực tiếp trên content_html.
    Trả về score 0-100 + danh sách fix theo độ ưu tiên.
    """
    from app.services.geo_audit import score_aio_signals_from_html

    db = SessionLocal()
    try:
        article = db.query(Article).filter(
            Article.id == article_id,
            Article.workspace_id == workspace_id,
        ).first()
        if not article:
            raise HTTPException(404, "Article không tồn tại")

        html = article.content_html or ""
        if not html.strip():
            return {
                "article_id": article_id,
                "title": article.title,
                "aio_score": 0,
                "grade": "Chưa có nội dung",
                "word_count": 0,
                "signals": [],
                "priority_fixes": ["Bài viết chưa có nội dung HTML."],
            }

        result = score_aio_signals_from_html(html, keyword=article.primary_keyword or "")
        return {"article_id": article_id, "title": article.title, **result}
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  REPAIR: Sync missing publish_date from articles → planner
# ══════════════════════════════════════════════════════════════════════

@router.post("/repair-planner-sync")
async def repair_planner_sync(_admin: User = Depends(require_platform_admin)):  # SaaS: thao tác toàn hệ thống → chỉ quản trị Mắt Bão
    """One-time repair: backfill publish_date + fix workspace_id mismatches on CPItems."""
    db = SessionLocal()
    try:
        from app.models.content_planner import CPItem
        # Find all scheduled articles with planner link
        articles = db.query(Article).filter(
            Article.status == "scheduled",
            Article.scheduled_at.isnot(None),
            Article.planner_item_id.isnot(None),
        ).all()

        fixed = 0
        details = []
        for art in articles:
            cp_item = db.query(CPItem).filter(CPItem.id == art.planner_item_id, CPItem.workspace_id == art.workspace_id).first()
            if not cp_item:
                continue

            changes = []

            # Fix missing publish_date
            if cp_item.publish_date is None and art.scheduled_at:
                d = art.scheduled_at.date() if hasattr(art.scheduled_at, 'date') else art.scheduled_at
                cp_item.publish_date = d
                cp_item.deadline = d
                cp_item.status = "approved"
                changes.append(f"publish_date→{d}")

            # Fix workspace_id mismatch
            if cp_item.workspace_id != art.workspace_id:
                changes.append(f"workspace_id: {cp_item.workspace_id}→{art.workspace_id}")
                cp_item.workspace_id = art.workspace_id

            if changes:
                fixed += 1
                detail = f"CPItem {cp_item.id} ({art.title[:40]}): {', '.join(changes)}"
                details.append(detail)
                logger.info("Repair: %s", detail)

        db.commit()
        return {
            "success": True,
            "fixed_count": fixed,
            "details": details,
            "message": f"Đã sửa {fixed} CPItem"
        }
    except Exception as e:
        db.rollback()
        logger.error("Repair failed: %s", e, exc_info=True)
        return {"success": False, "error": str(e)}
    finally:
        db.close()

