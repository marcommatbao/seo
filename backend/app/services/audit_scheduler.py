"""
GenSeo AI — Audit Scheduler  ★  Auto Weekly Audit
=====================================================
Uses APScheduler (CronTrigger) to:
  1. Check every hour for due schedules → run audit
  2. Weekly cleanup of sessions older than 90 days
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.models.database import SessionLocal
from app.models.seo_audit import AuditSession, AuditSchedule
from app.services.scheduler_guard import SCHEDULER_TZ, should_run_schedulers

logger = logging.getLogger(__name__)

DAYS_MAP = {
    "monday": 0, "tuesday": 1, "wednesday": 2,
    "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
}


def _bounded_crawl_limit(value) -> int:
    """Existing schedules may predate MAX_SCHEDULED_CRAWL_PAGES; clamp at run time."""
    from app.config import get_settings
    cap = int(getattr(get_settings(), "MAX_SCHEDULED_CRAWL_PAGES", 0) or 0)
    v = int(value or 0) or 100
    return min(v, cap) if cap > 0 else v


class AuditSchedulerService:
    """
    Manages automatic weekly/monthly SEO audit runs.
    Each workspace can have its own schedule.
    """

    def __init__(self):
        self.scheduler = AsyncIOScheduler(timezone=SCHEDULER_TZ)

    def start(self):
        """Start scheduler on app startup — only in the elected process."""
        if not should_run_schedulers():
            return
        # Job 1: Check every hour for due schedules
        self.scheduler.add_job(
            func=self._run_due_schedules,
            trigger=CronTrigger(minute=0, timezone=SCHEDULER_TZ),
            id="check_audit_schedules",
            replace_existing=True,
        )

        # Job 2: Clean up old sessions (Sunday 3 AM)
        self.scheduler.add_job(
            func=self._cleanup_old_sessions,
            trigger=CronTrigger(day_of_week="sun", hour=3, timezone=SCHEDULER_TZ),
            id="cleanup_audit_sessions",
            replace_existing=True,
        )

        # Job 3: Calendar — Deadline warnings (daily 8:00 AM)
        self.scheduler.add_job(
            func=self._warn_all_deadlines,
            trigger=CronTrigger(hour=8, minute=0, timezone=SCHEDULER_TZ),
            id="calendar_deadline_warning",
            replace_existing=True,
        )

        # Job 4: Calendar — Overdue detection + notify (daily 00:05)
        self.scheduler.add_job(
            func=self._notify_all_overdues,
            trigger=CronTrigger(hour=0, minute=5, timezone=SCHEDULER_TZ),
            id="calendar_overdue_notify",
            replace_existing=True,
        )

        # Job 5: Link Building — Weekly health check (Sunday 02:00)
        self.scheduler.add_job(
            func=self._weekly_link_health_check,
            trigger=CronTrigger(day_of_week="sun", hour=2, minute=0, timezone=SCHEDULER_TZ),
            id="weekly_link_health",
            replace_existing=True,
        )

        # Job 6: Link Building — Weekly velocity snapshot (Monday 01:00)
        self.scheduler.add_job(
            func=self._weekly_velocity_snapshot,
            trigger=CronTrigger(day_of_week="mon", hour=1, minute=0, timezone=SCHEDULER_TZ),
            id="weekly_velocity",
            replace_existing=True,
        )

        # Job 7: Link Building — Daily outreach follow-up check (09:00)
        self.scheduler.add_job(
            func=self._daily_followup_check,
            trigger=CronTrigger(hour=9, minute=0, timezone=SCHEDULER_TZ),
            id="daily_followup_check",
            replace_existing=True,
        )

        # Job 8: Auto Quota Tracker — Check Daily at 08:30 AM
        self.scheduler.add_job(
            func=self._auto_check_quotas,
            trigger=CronTrigger(hour=8, minute=30, timezone=SCHEDULER_TZ),
            id="auto_check_quotas",
            replace_existing=True,
        )

        # Nhịp tim APScheduler (Phase 7: /api/v1/health/self) — mỗi 5 phút
        from apscheduler.triggers.interval import IntervalTrigger
        from app.services.heartbeat import beat as _hb
        _hb("scheduler")
        self.scheduler.add_job(
            func=lambda: _hb("scheduler"),
            trigger=IntervalTrigger(minutes=5),
            id="system_heartbeat",
            replace_existing=True,
        )

        # Job 9: Weekly App Health Audit — Every Monday 08:00 AM
        self.scheduler.add_job(
            func=self._weekly_app_health_audit,
            trigger=CronTrigger(day_of_week="mon", hour=8, minute=0, timezone=SCHEDULER_TZ),
            id="weekly_app_health_audit",
            replace_existing=True,
        )

        self.scheduler.start()
        logger.info("Audit scheduler started — 9 jobs registered")

    def shutdown(self):
        """Graceful shutdown."""
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Audit scheduler stopped")

    # ── Core: Run due schedules ────────────────────────

    async def _run_due_schedules(self):
        """Find all active schedules that are due and run audits."""
        db = SessionLocal()
        try:
            now = datetime.now(timezone.utc)
            due = (
                db.query(AuditSchedule)
                .filter(
                    AuditSchedule.is_active == True,
                    AuditSchedule.next_run_at <= now,
                )
                .all()
            )

            if not due:
                return

            # SaaS Phase 5: chỉ khách đang hoạt động; khách tạm ngưng giữ nguyên lịch,
            # mở lại thì chạy tiếp.
            from app.services.tenant_jobs import active_workspace_ids
            active = active_workspace_ids(db, {x.workspace_id for x in due})
            due = [x for x in due if x.workspace_id in active]
            if not due:
                return

            logger.info("Found %d due audit schedules", len(due))

            # Fairness: at most one scheduled audit per workspace per tick.
            # The rest stay due and run on later ticks, so one tenant with
            # many schedules cannot hold the job for everyone else.
            picked, seen_ws = [], set()
            for schedule in sorted(due, key=lambda x: x.next_run_at or now):
                if schedule.workspace_id in seen_ws:
                    continue
                seen_ws.add(schedule.workspace_id)
                picked.append(schedule)

            from app.services.tenant_jobs import workspace_job
            for schedule in picked:
                try:
                    with workspace_job(schedule.workspace_id, "scheduled_audit"):
                        await self._run_scheduled_audit(db, schedule)
                except Exception as e:
                    from app.services.tenant_jobs import log_job_error
                    log_job_error(logger, "scheduled_audit", schedule.workspace_id, e)
        finally:
            db.close()

    async def _run_scheduled_audit(self, db, schedule: AuditSchedule):
        """Run a single scheduled audit."""
        logger.info(
            "Running scheduled audit for %s (workspace %d)",
            schedule.site_url, schedule.workspace_id,
        )

        # Giới hạn trang: trần hệ thống (MAX_SCHEDULED_CRAWL_PAGES) và trần theo gói khách
        from app.services.plan_limits import crawl_page_cap
        limit = _bounded_crawl_limit(schedule.crawl_limit)
        plan_cap = crawl_page_cap(db, schedule.workspace_id)
        if plan_cap is not None:
            limit = min(limit, plan_cap)

        # Create session
        session = AuditSession(
            workspace_id=schedule.workspace_id,
            site_url=schedule.site_url,
            crawl_limit=limit,
            check_speed=schedule.check_speed,
            check_links=schedule.check_links,
            status="pending",
            trigger="scheduled",
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        # Run crawler
        try:
            from app.services.seo_audit_crawler import SEOAuditCrawler

            crawler = SEOAuditCrawler(
                session_id=session.id,
                workspace_id=schedule.workspace_id,
                site_url=schedule.site_url,
                crawl_limit=limit,
                check_speed=schedule.check_speed,
                check_links=schedule.check_links,
                db=db,
            )
            await crawler.run()
        except Exception as e:
            session.status = "failed"
            db.commit()
            raise

        # Update schedule: last_run + next_run
        schedule.last_run_at = datetime.now(timezone.utc)
        schedule.next_run_at = calc_next_run(schedule.day_of_week, schedule.hour)
        db.commit()

        logger.info(
            "Scheduled audit completed: %s — score %s, next run %s",
            schedule.site_url,
            session.overall_score,
            schedule.next_run_at,
        )

    # ── Cleanup ───────────────────────────────────────

    async def _cleanup_old_sessions(self):
        """Delete sessions older than 90 days (keep storage clean)."""
        db = SessionLocal()
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(days=90)
            old = (
                db.query(AuditSession)
                .filter(AuditSession.created_at < cutoff)
                .all()
            )
            count = len(old)
            if count > 0:
                for s in old:
                    db.delete(s)  # cascade deletes pages + issues
                db.commit()
                logger.info("Cleaned up %d old audit sessions", count)
        except Exception as e:
            logger.error("Cleanup failed: %s", e, exc_info=True)
        finally:
            db.close()

    # ── Calendar Notifications ────────────────────────

    async def _warn_all_deadlines(self):
        """Send deadline warnings for all active workspaces."""
        from app.services.calendar_notifications import send_deadline_warnings
        db = SessionLocal()
        try:
            from app.services.tenant_jobs import iter_active_workspaces, workspace_job
            workspaces = iter_active_workspaces(db)
            for ws in workspaces:
                try:
                    with workspace_job(ws.id, "deadline_warnings"):
                        send_deadline_warnings(ws.id)
                except Exception as e:
                    logger.error("Deadline warning failed for ws %d: %s", ws.id, e)
            logger.info("Deadline warnings sent for %d workspaces", len(workspaces))
        except Exception as e:
            logger.error("Deadline warning job failed: %s", e, exc_info=True)
        finally:
            db.close()

    async def _notify_all_overdues(self):
        """Detect and notify overdue items for all active workspaces."""
        from app.services.calendar_notifications import send_overdue_notifications
        db = SessionLocal()
        try:
            from app.services.tenant_jobs import iter_active_workspaces, workspace_job
            workspaces = iter_active_workspaces(db)
            for ws in workspaces:
                try:
                    with workspace_job(ws.id, "overdue_notifications"):
                        send_overdue_notifications(ws.id)
                except Exception as e:
                    logger.error("Overdue notify failed for ws %d: %s", ws.id, e)
            logger.info("Overdue notifications sent for %d workspaces", len(workspaces))
        except Exception as e:
            logger.error("Overdue notify job failed: %s", e, exc_info=True)
        finally:
            db.close()

    # ── Link Building Jobs ─────────────────────────────────

    async def _weekly_link_health_check(self):
        """Check all active backlinks for each workspace (Sunday 2AM)."""
        db = SessionLocal()
        try:
            from app.models.link_building import Backlink
            from app.api.routes.link_building import _bg_check_batch
            from app.services.tenant_jobs import iter_active_workspaces, workspace_job
            workspaces = iter_active_workspaces(db)
            for ws in workspaces:
                try:
                    ids = [l.id for l in db.query(Backlink.id).filter(
                        Backlink.workspace_id == ws.id,
                        Backlink.status.in_(["active", "pending"]),
                    ).all()]
                    if ids:
                        with workspace_job(ws.id, "link_health"):
                            _bg_check_batch(ids, ws.id)
                        logger.info("Health check: %d links for ws %d", len(ids), ws.id)
                except Exception as e:
                    logger.error("Health check failed for ws %d: %s", ws.id, e)
        except Exception as e:
            logger.error("Weekly health check failed: %s", e, exc_info=True)
        finally:
            db.close()

    async def _weekly_velocity_snapshot(self):
        """Take velocity snapshot for each workspace (Monday 1AM)."""
        db = SessionLocal()
        try:
            from app.api.routes.link_building import _take_velocity_snapshot_sync
            from app.services.tenant_jobs import iter_active_workspaces, workspace_job
            workspaces = iter_active_workspaces(db)
            for ws in workspaces:
                try:
                    with workspace_job(ws.id, "velocity_snapshot"):
                        _take_velocity_snapshot_sync(ws.id, db)
                    logger.info("Velocity snapshot taken for ws %d", ws.id)
                except Exception as e:
                    logger.error("Velocity snapshot failed for ws %d: %s", ws.id, e)
        except Exception as e:
            logger.error("Weekly velocity snapshot failed: %s", e, exc_info=True)
        finally:
            db.close()

    async def _daily_followup_check(self):
        """Check for due follow-ups and log them (daily 9AM)."""
        db = SessionLocal()
        try:
            from app.models.link_building import OutreachProspect
            from app.services.tenant_jobs import iter_active_workspaces
            workspaces = iter_active_workspaces(db)
            now = datetime.now(timezone.utc)
            total_due = 0
            for ws in workspaces:
                try:
                    due = db.query(OutreachProspect).filter(
                        OutreachProspect.workspace_id == ws.id,
                        OutreachProspect.status.in_(["contacted", "followed_up"]),
                        OutreachProspect.next_followup_at <= now,
                        OutreachProspect.emails_sent < 3,
                    ).count()
                    total_due += due
                    if due:
                        logger.info("Follow-up due: %d prospects for ws %d", due, ws.id)
                except Exception as e:
                    logger.error("Follow-up check failed for ws %d: %s", ws.id, e)
            logger.info("Daily follow-up check: %d total due", total_due)
        except Exception as e:
            logger.error("Daily follow-up check failed: %s", e, exc_info=True)
        finally:
            db.close()

    # ── Auto Quota Tracker ─────────────────────────────────

    async def _auto_check_quotas(self):
        """Auto check API quotas and notify if low (daily 08:30)."""
        from app.services.quota_tracker_service import QuotaTrackerService
        try:
            await QuotaTrackerService.auto_check_and_notify()
            logger.info("Auto quota tracker completed successfully")
        except Exception as e:
            logger.error(f"Auto quota tracker failed: {e}", exc_info=True)

    # ── Weekly App Health Audit ────────────────────────────

    async def _weekly_app_health_audit(self):
        """Full app health check every Monday 08:00 — DB, Gemini, DataForSEO, workspace configs."""
        import httpx
        import base64
        from app.config import get_settings
        from app.services.telegram_service import send_ops_alert

        results: list[str] = []
        overall_ok = True

        # 1. DB connectivity
        try:
            db = SessionLocal()
            db.execute(__import__("sqlalchemy").text("SELECT 1"))
            db.close()
            results.append("✅ <b>Database</b>: kết nối tốt")
        except Exception as e:
            overall_ok = False
            results.append(f"❌ <b>Database</b>: lỗi kết nối — {e}")

        s = get_settings()

        # 2. Gemini API
        try:
            if not s.GEMINI_API_KEY:
                raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY chưa cấu hình")
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.get(
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    headers={"x-goog-api-key": s.GEMINI_API_KEY},  # không để khoá trong URL
                )
            if r.status_code == 200:
                results.append("✅ <b>Gemini API</b>: key hợp lệ")
            else:
                raise ValueError(f"HTTP {r.status_code}")
        except Exception as e:
            overall_ok = False
            results.append(f"❌ <b>Gemini API</b>: {e}")

        # 3. DataForSEO credentials
        if s.DATAFORSEO_LOGIN and s.DATAFORSEO_PASSWORD:
            try:
                creds = base64.b64encode(f"{s.DATAFORSEO_LOGIN}:{s.DATAFORSEO_PASSWORD}".encode()).decode()
                async with httpx.AsyncClient(timeout=10) as client:
                    r = await client.get(
                        "https://api.dataforseo.com/v3/appendix/user_data",
                        headers={"Authorization": f"Basic {creds}"},
                    )
                if r.status_code == 200:
                    results.append("✅ <b>DataForSEO</b>: credentials hợp lệ")
                else:
                    raise ValueError(f"HTTP {r.status_code}")
            except Exception as e:
                overall_ok = False
                results.append(f"❌ <b>DataForSEO</b>: {e}")
        else:
            results.append("⚠️ <b>DataForSEO</b>: chưa cấu hình (bỏ qua)")

        # 4. Workspace config audit
        try:
            from app.models.account import INTERNAL_ACCOUNT_ID
            from app.models.workspace import Workspace
            from sqlalchemy import or_
            db = SessionLocal()
            # Chỉ website nội bộ Mắt Bão: không đưa tên website của khách lên kênh ops
            workspaces = db.query(Workspace).filter(
                Workspace.is_active == True,  # noqa: E712
                or_(Workspace.account_id == INTERNAL_ACCOUNT_ID, Workspace.account_id.is_(None)),
            ).all()
            db.close()
            ws_issues: list[str] = []
            for ws in workspaces:
                missing: list[str] = []
                if not getattr(ws, "gsc_credentials_json", None):
                    missing.append("GSC")
                if not getattr(ws, "telegram_bot_token", None):
                    missing.append("Telegram")
                if missing:
                    ws_issues.append(f"  • #{ws.id} {ws.name}: thiếu {', '.join(missing)}")
            if ws_issues:
                results.append(f"⚠️ <b>Workspaces</b> ({len(workspaces)} active) — {len(ws_issues)} chưa đầy đủ config:\n" + "\n".join(ws_issues))
            else:
                results.append(f"✅ <b>Workspaces</b>: {len(workspaces)} active, tất cả có đủ config cơ bản")
        except Exception as e:
            overall_ok = False
            results.append(f"❌ <b>Workspaces</b>: không đọc được danh sách — {e}")

        # 5. Send Telegram report
        status_icon = "✅" if overall_ok else "🚨"
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        message = (
            f"{status_icon} <b>GenSeo Weekly Health Audit</b>\n"
            f"📅 {now_str}\n\n"
            + "\n".join(results)
            + "\n\n<i>Audit tự động chạy mỗi thứ Hai 08:00 ICT</i>"
        )
        await send_ops_alert(message)
        logger.info("Weekly app health audit completed — overall_ok=%s", overall_ok)


# ── Helper function (also used by router) ──────────────

def calc_next_run(day_of_week: str, hour: int) -> datetime:
    """Calculate next run datetime from day-of-week and hour."""
    target_dow = DAYS_MAP.get(day_of_week.lower(), 0)
    now = datetime.now(timezone.utc)
    days_ahead = (target_dow - now.weekday() + 7) % 7
    if days_ahead == 0:
        days_ahead = 7  # Always schedule for next week
    next_run = (now + timedelta(days=days_ahead)).replace(
        hour=hour, minute=0, second=0, microsecond=0,
    )
    return next_run


# Singleton instance
audit_scheduler = AuditSchedulerService()
