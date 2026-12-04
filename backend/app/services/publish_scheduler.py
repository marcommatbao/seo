"""
GenSeo AI — Publish Scheduler  ★  Auto-publish Scheduled Articles
==================================================================
Runs every 2 minutes via APScheduler. Finds articles whose
scheduled_at <= now and status == "scheduled", then publishes them
via the same _direct_publish path used by the immediate-publish flow.

Works for BOTH WordPress and matbao.net News workspaces — no Celery needed.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.models.database import SessionLocal
from app.models.article import Article

from app.services.scheduler_guard import should_run_schedulers

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def _run_due_publishes() -> None:
    """Find and publish all articles that are due."""
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        due = (
            db.query(Article)
            .filter(
                Article.status == "scheduled",
                Article.scheduled_at <= now,
                Article.scheduled_at.isnot(None),
            )
            .all()
        )

        if not due:
            return

        # SaaS Phase 5: khách tạm ngưng/hết hạn → bài giữ trạng thái "scheduled",
        # mở lại gói thì đăng tiếp (không đăng hộ khách đã ngưng dịch vụ).
        from app.services.tenant_jobs import active_workspace_ids, workspace_job
        active = active_workspace_ids(db, {a.workspace_id for a in due})
        due = [a for a in due if a.workspace_id in active]
        if not due:
            return

        logger.info("Publish scheduler: %d article(s) due", len(due))

        for article in due:
            from app.services.publication_permission import publication_check, PublicationHeld, HOLD_REASON
            try:
                publication_check(db, article.workspace_id)()
            except PublicationHeld:
                article.error_message = HOLD_REASON
                db.commit()
                continue
            try:
                # Atomic claim against the CURRENT row, not the snapshot above:
                # publishing earlier articles takes a while, and meanwhile an
                # article may be cancelled, rescheduled or taken by the Celery task.
                claimed = db.query(Article).filter(
                    Article.id == article.id,
                    Article.status == "scheduled",
                    Article.scheduled_at.isnot(None),
                    Article.scheduled_at <= datetime.now(timezone.utc),
                ).update({Article.status: "publishing"}, synchronize_session=False)
                db.commit()
            except Exception:
                db.rollback()
                continue
            if claimed != 1:
                continue

            try:
                from app.api.routes.articles import _direct_publish
                with workspace_job(article.workspace_id, "publish"):
                    outcome = await _direct_publish(
                        str(article.id),
                        article.workspace_id,
                        category_id=None,
                        hienthi=None,
                    )
                if isinstance(outcome, dict) and outcome.get("held"):
                    logger.info("Publish scheduler: held article %s", article.id)
                else:
                    logger.info("Publish scheduler: completed attempt for article %s", article.id)
            except Exception as exc:
                from app.services.tenant_jobs import log_job_error
                log_job_error(logger, f"publish article {article.id}", article.workspace_id, exc)
                # Revert to scheduled so it retries next cycle
                try:
                    db_retry = SessionLocal()
                    a = db_retry.query(Article).filter(Article.id == article.id).first()
                    if a and a.status == "publishing":
                        a.status = "scheduled"
                        db_retry.commit()
                    db_retry.close()
                except Exception:
                    pass
    finally:
        db.close()


def setup_publish_scheduler() -> None:
    """Start the publish scheduler — call once on app startup."""
    # uvicorn --workers 2 → mỗi worker chạy lifespan riêng, không chặn thì mọi
    # job dưới đây chạy 2 lần/lịch và nhân đôi chi phí API. Xem scheduler_guard.
    if not should_run_schedulers():
        return
    global _scheduler
    if _scheduler and _scheduler.running:
        return

    _scheduler = AsyncIOScheduler(timezone="Asia/Ho_Chi_Minh")
    _scheduler.add_job(
        _run_due_publishes,
        "interval",
        minutes=2,
        id="publish_due_articles",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("✅ Publish scheduler started (every 2 min)")
