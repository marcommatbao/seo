"""
GenSeo AI — Weekly Ops Scheduler  ★  Phase 6B/6C
===================================================
Two lightweight weekly jobs that used to require a human to trigger them
manually (or depended on Celery Beat, which has no confirmed-running worker
on this deployment): content-decay detection + Telegram alert, and the
weekly SEO summary send. Both loop over active workspaces individually so
one workspace's failure (no GSC, no Telegram configured, API error) never
blocks the rest.

Reuses the existing AsyncIOScheduler from rank_scheduler to avoid spinning
up a second scheduler process (same pattern as agent_monitor_scheduler.py).
"""
from __future__ import annotations

import logging

from app.models.database import SessionLocal
from app.models.workspace import Workspace

from app.services.scheduler_guard import should_run_schedulers

logger = logging.getLogger(__name__)


async def _run_content_decay_detection_all() -> None:
    """Weekly: detect decay for every active workspace, alert on Telegram
    with a single combined summary per workspace. Detection-only — does NOT
    auto-rewrite; rewriting an article still requires a human to trigger
    /content-decay/auto-rewrite/{workspace_id} (cost + content-quality control)."""
    from app.services.content_decay import run_decay_detection
    from app.models.content_decay import ContentDecay
    from app.services.telegram_service import send_from_workspace

    from app.services.tenant_jobs import iter_active_workspaces, log_job_error, workspace_job
    db = SessionLocal()
    try:
        workspaces = iter_active_workspaces(db)  # SaaS Phase 5: chỉ khách đang hoạt động
    finally:
        db.close()

    for ws in workspaces:
        try:
            with workspace_job(ws.id, "content_decay"):
                result = await run_decay_detection(ws.id)
            if not result.get("success") or not result.get("total_detected"):
                continue

            if not ws.telegram_bot_token or not ws.telegram_chat_id:
                continue

            db = SessionLocal()
            try:
                top = (
                    db.query(ContentDecay)
                    .filter(ContentDecay.workspace_id == ws.id, ContentDecay.is_resolved == False)  # noqa: E712
                    .order_by(ContentDecay.decay_score.desc())
                    .limit(5)
                    .all()
                )
            finally:
                db.close()

            lines = [
                f"⚠️ <b>[{ws.name}]</b> Content Decay — phát hiện {result['total_detected']} bài "
                f"({result.get('critical', 0)} critical, {result.get('warning', 0)} warning)",
                "",
            ]
            for d in top:
                label = d.page_title or d.page_url
                lines.append(f"📉 <b>{label}</b>: {d.clicks_trend_pct}% clicks (90 ngày) — {d.severity}")
            lines.append("")
            lines.append("💡 Vào Content Decay để xem chi tiết và quyết định bài nào cần viết lại.")

            await send_from_workspace(ws, "\n".join(lines))
        except Exception as exc:
            log_job_error(logger, "content_decay", ws.id, exc)


async def _run_weekly_summary_send_all() -> None:
    """Weekly: generate + send the weekly SEO summary for every active
    workspace that has Telegram configured."""
    from app.services.weekly_summary import send_weekly_telegram

    db = SessionLocal()
    try:
        workspaces = (
            db.query(Workspace)
            .filter(
                Workspace.is_active == True,  # noqa: E712
                Workspace.telegram_bot_token.isnot(None),
                Workspace.telegram_chat_id.isnot(None),
            )
            .all()
        )
        from app.services.tenant_jobs import active_workspace_ids, log_job_error, workspace_job
        active = active_workspace_ids(db, [w.id for w in workspaces])
        workspaces = [w for w in workspaces if w.id in active]
    finally:
        db.close()

    for ws in workspaces:
        try:
            with workspace_job(ws.id, "weekly_summary"):
                result = await send_weekly_telegram(ws.id)
            if not result.get("success"):
                logger.info("[OpsWeekly] weekly summary send skipped for workspace %s: %s", ws.id, result.get("error"))
        except Exception as exc:
            log_job_error(logger, "weekly_summary", ws.id, exc)


def setup_ops_weekly_scheduler() -> None:
    """Register both weekly jobs into the existing rank_scheduler AsyncIOScheduler."""
    # uvicorn --workers 2 → mỗi worker chạy lifespan riêng, không chặn thì mọi
    # job dưới đây chạy 2 lần/lịch và nhân đôi chi phí API. Xem scheduler_guard.
    if not should_run_schedulers():
        return
    from app.services.rank_scheduler import scheduler
    from apscheduler.triggers.cron import CronTrigger

    scheduler.add_job(
        _run_content_decay_detection_all,
        trigger=CronTrigger(day_of_week="mon", hour=4, minute=0, timezone="Asia/Ho_Chi_Minh"),
        id="content_decay_detection_weekly",
        name="Content Decay Detection (Mon 04:00)",
        replace_existing=True,
    )
    scheduler.add_job(
        _run_weekly_summary_send_all,
        trigger=CronTrigger(day_of_week="sun", hour=20, minute=0, timezone="Asia/Ho_Chi_Minh"),
        id="weekly_summary_send",
        name="Weekly Summary Send (Sun 20:00)",
        replace_existing=True,
    )
    logger.info("[OpsWeekly] content-decay detection (Mon 04:00) + weekly summary send (Sun 20:00) registered")
