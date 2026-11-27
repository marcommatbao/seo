"""
GenSeo AI — Agent Monitor APScheduler  (Phase 5)
=================================================
Runs a single polling job every 30 minutes that finds all AgentMonitor rows
whose next_scan_at <= now and runs_monitor_scan() on each, then sends
Telegram regression alerts if configured.

This reuses the existing AsyncIOScheduler from rank_scheduler to avoid
spinning up a second scheduler process.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from app.models.database import SessionLocal

from app.services.scheduler_guard import should_run_schedulers

logger = logging.getLogger(__name__)


async def _poll_due_monitors() -> None:
    """Find all enabled monitors that are due and scan them."""
    from app.models.agent_monitor import AgentMonitor
    from app.models.workspace import Workspace
    from app.services.agent_monitor import run_monitor_scan, send_regression_alert

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        due: list[AgentMonitor] = (
            db.query(AgentMonitor)
            .filter(
                AgentMonitor.enabled == True,  # noqa: E712
                AgentMonitor.schedule != "manual",
                AgentMonitor.next_scan_at <= now,
            )
            .all()
        )
        if not due:
            return
        # SaaS Phase 5: monitor gắn website → chỉ khách đang hoạt động; monitor không gắn
        # website (công cụ nội bộ) chạy như job hệ thống.
        from app.services.tenant_jobs import active_workspace_ids, workspace_job
        active = active_workspace_ids(db, {m.workspace_id for m in due if m.workspace_id})
        due = [m for m in due if not m.workspace_id or m.workspace_id in active]
        if not due:
            return
        logger.info("[AgentMonitor] %d site(s) due for re-audit", len(due))

        for monitor in due:
            try:
                with workspace_job(monitor.workspace_id, "agent_monitor"):
                    scan = await run_monitor_scan(monitor, db)
                logger.info(
                    "[AgentMonitor] %s → score=%.1f regressions=%d",
                    monitor.site_url, scan["score"], len(scan["regressions"]),
                )
                # alert if there are regressions and workspace has Telegram configured
                if scan["regressions"] and monitor.alert_on_regression and monitor.workspace_id:
                    ws = db.query(Workspace).filter(
                        Workspace.id == monitor.workspace_id
                    ).first()
                    if ws and ws.telegram_bot_token and ws.telegram_chat_id:
                        await send_regression_alert(ws, monitor, scan)
            except Exception as exc:
                from app.services.tenant_jobs import log_job_error
                log_job_error(logger, f"agent_monitor {monitor.site_url}", monitor.workspace_id, exc)
    finally:
        db.close()


def setup_agent_monitor_scheduler() -> None:
    """Register the monitor poll job into the existing rank_scheduler AsyncIOScheduler."""
    # uvicorn --workers 2 → mỗi worker chạy lifespan riêng, không chặn thì mọi
    # job dưới đây chạy 2 lần/lịch và nhân đôi chi phí API. Xem scheduler_guard.
    if not should_run_schedulers():
        return
    from app.services.rank_scheduler import scheduler
    from apscheduler.triggers.interval import IntervalTrigger

    # Every 30 minutes — lightweight poll, only fetches sites that are actually due
    scheduler.add_job(
        _poll_due_monitors,
        trigger=IntervalTrigger(minutes=30),
        id="agent_monitor_poll",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    logger.info("[AgentMonitor] poll job registered (every 30 min)")
