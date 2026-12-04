"""
GenSeo AI — Celery Application  ★  v7.0
=========================================
Celery config with 3 queue pools + Beat schedule.
Works independently — import this module to get the celery app.
"""

from __future__ import annotations

try:
    from celery import Celery
    from celery.schedules import crontab
except ImportError:
    # Celery not installed — create stub for dev mode
    Celery = None
    crontab = None

import logging

logger = logging.getLogger(__name__)


def create_celery_app():
    """Create & configure Celery app. Returns None if Celery not installed."""
    if Celery is None:
        logger.warning("⚠️ Celery not installed — running without task queue")
        return None

    from app.config import get_settings
    s = get_settings()

    app = Celery(
        "antigravity_seo",
        broker=s.CELERY_BROKER_URL,
        backend=s.CELERY_RESULT_BACKEND,
        # Worker entrypoint is `celery -A app.celery_app:celery_app worker`,
        # which imports THIS module only — nothing in it pulls in app.tasks, and
        # there is no autodiscover_tasks() call, so without `include` a worker
        # starts with an empty [tasks] list and answers every dispatch with
        # "Received unregistered task of type app.tasks.*". The API process never
        # noticed because it imports app.tasks itself when dispatching.
        # Imported lazily at worker finalization, so no circular import with
        # app.tasks (which imports celery_app from here at module level).
        include=["app.tasks"],
    )

    app.conf.update(
        # Concurrency
        worker_concurrency=5,
        worker_prefetch_multiplier=1,

        # Task limits
        task_soft_time_limit=1800,   # 30 min
        task_time_limit=2100,        # 35 min hard limit
        task_max_retries=3,
        task_default_retry_delay=60,

        # Routing: 3 priority queues
        task_routes={
            # Was "app.tasks.publish_article" — no such task exists (real name
            # is publish_scheduled_article below); this route was dead and the
            # actual scheduled-publish task fell through to the unconsumed
            # "celery" queue until this fix. Discovered when task registration
            # itself turned out to be broken app-wide (see `include=` above) —
            # the workers had never picked up ANY task, so this dead route had
            # zero visible effect until that was fixed too.
            "app.tasks.publish_scheduled_article": {"queue": "critical"},
            "app.tasks.process_publish_queue": {"queue": "critical"},
            "app.tasks.generate_content": {"queue": "default"},
            # SEO Automation workflow runs: minutes-long, and they write fixes to
            # a customer's live site. Routed explicitly (an unrouted task lands on
            # Celery's built-in "celery" queue, which no worker in
            # docker-compose.yml consumes). "default" = the 5-worker / 4g / 3cpu
            # pool; keeping them off "critical" leaves its 2 workers free for the
            # publish path they exist for.
            "app.tasks.run_workflow_task": {"queue": "default"},
            "app.tasks.generate_featured_image_task": {"queue": "default"},
            "app.tasks.pre_publish_warning_task": {"queue": "default"},
            "app.tasks.check_index": {"queue": "low_priority"},
            "app.tasks.backlink_scan": {"queue": "low_priority"},
            "app.tasks.rank_check": {"queue": "low_priority"},
            "app.tasks.process_dead_letter_queue": {"queue": "default"},
            "app.tasks.system_heartbeat": {"queue": "default"},
            "app.tasks.generate_monthly_reports": {"queue": "default"},
            "app.tasks.check_content_decay": {"queue": "low_priority"},
            "app.tasks.bulk_index_scan": {"queue": "low_priority"},
            "app.tasks.scheduled_bulk_scan": {"queue": "low_priority"},
            "app.tasks.daily_traffic_anomaly_check": {"queue": "low_priority"},
            "app.tasks.weekly_traffic_anomaly_report": {"queue": "low_priority"},
            # These 6 had no route at all — same "unrouted = lands on the unconsumed
            # built-in 'celery' queue" issue as run_workflow_task above. 4 of them
            # are Beat cron entries, so those jobs were enqueuing into a queue no
            # worker reads. Queued low_priority to match their existing siblings
            # (rank_check/backlink_scan/daily_traffic_anomaly_check are the
            # per-site or per-day version of the same job, already low_priority).
            "app.tasks.rank_check_all_sites": {"queue": "low_priority"},
            "app.tasks.backlink_scan_all_sites": {"queue": "low_priority"},
            "app.tasks.weekly_competitor_scan_all": {"queue": "low_priority"},
            "app.tasks.daily_keyword_alert_check": {"queue": "low_priority"},
            "app.tasks.daily_infrastructure_health_check": {"queue": "low_priority"},
            "app.tasks.knowledge_ingest_daily": {"queue": "low_priority"},
        },

        # Serialization
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="Asia/Ho_Chi_Minh",
        enable_utc=True,
    )

    # Celery Beat schedule — 24/7 cron jobs
    if crontab:
        app.conf.beat_schedule = {
            # 6:00 AM daily — Rank check all sites
            "daily-rank-check": {
                "task": "app.tasks.rank_check_all_sites",
                "schedule": crontab(hour=6, minute=0),
            },
            # Every 5 min — nhịp tim beat + worker (Phase 7: /api/v1/health/self đọc lại)
            "system-heartbeat": {
                "task": "app.tasks.system_heartbeat",
                "schedule": crontab(minute="*/5"),
            },
            # Every 5 min — Process publish queue
            "publish-scheduler": {
                "task": "app.tasks.process_publish_queue",
                "schedule": crontab(minute="*/5"),
            },
            # Every 15 min — Pre-publish warnings
            "pre-publish-warnings": {
                "task": "app.tasks.pre_publish_warning_task",
                "schedule": crontab(minute="*/15"),
            },
            # Monday 2 AM — Weekly backlink scan
            "weekly-backlink-scan": {
                "task": "app.tasks.backlink_scan_all_sites",
                "schedule": crontab(day_of_week=1, hour=2),
            },
            # 1st of month 7 AM — Monthly report
            "monthly-report": {
                "task": "app.tasks.generate_monthly_reports",
                "schedule": crontab(day_of_month=1, hour=7),
            },
            # Mon 04:00 — weekly content-decay detection (Detect step of the
            # Publish→Track→Decay→Refresh loop). 04:00 avoids the 02:00 backlink,
            # 03:00 competitor, and 06:00 daily-rank slots. Detect-only (no
            # auto-rewrite); acting on decay stays user-triggered.
            "content-decay-check": {
                "task": "app.tasks.check_content_decay",
                "schedule": crontab(hour=4, minute=0, day_of_week=1),
            },
            # Every 15 min — Process dead letter queue
            "dlq-processor": {
                "task": "app.tasks.process_dead_letter_queue",
                "schedule": crontab(minute="*/15"),
            },
            # 8:00 AM daily — Bulk index scan rotation
            "scheduled-bulk-index-scan": {
                "task": "app.tasks.scheduled_bulk_scan",
                "schedule": crontab(hour=8, minute=0),
            },
            # 6:30 AM daily — Keyword alert check (after rank check)
            "daily-keyword-alert-check": {
                "task": "app.tasks.daily_keyword_alert_check",
                "schedule": crontab(hour=6, minute=30),
            },
            # 7:00 AM daily — Traffic anomaly detection (after rank + keyword checks)
            "daily-traffic-anomaly-check": {
                "task": "app.tasks.daily_traffic_anomaly_check",
                "schedule": crontab(hour=7, minute=0),
            },
            # Monday 3 AM — Weekly competitor radar scan
            "weekly-competitor-scan": {
                "task": "app.tasks.weekly_competitor_scan_all",
                "schedule": crontab(day_of_week=1, hour=3, minute=0),
            },
            # Sunday 8:00 AM — Weekly traffic anomaly Telegram digest
            "weekly-traffic-anomaly-report": {
                "task": "app.tasks.weekly_traffic_anomaly_report",
                "schedule": crontab(hour=8, minute=0, day_of_week=0),
            },
            # 09:00 daily — infra health check (Telegram ops alert only on issues).
            # 09:00 avoids the 06:00/06:30/07:00/08:00 daily slots.
            "daily-infra-health-check": {
                "task": "app.tasks.daily_infrastructure_health_check",
                "schedule": crontab(hour=9, minute=0),
            },
            # 09:30 daily — SEO Intelligence OS knowledge ingest (RSS, no AI).
            "daily-knowledge-ingest": {
                "task": "app.tasks.knowledge_ingest_daily",
                "schedule": crontab(hour=9, minute=30),
            },
        }

    # Explicit evidence jobs only; no Beat entry or automatic site scan.
    from app.backlink_catalog.fetch_worker import register_tasks
    register_tasks(app)
    return app


# Module-level celery app instance
# Celery workers never import app.main, so install secret masking here too.
from app.core.log_filter import install_global_masking as _install_masking  # noqa: E402
_install_masking()

celery_app = create_celery_app()

# Phase 7: worker vừa sẵn sàng → ghi nhịp tim ngay (không đợi lượt beat 5 phút đầu tiên),
# để /api/v1/health/self của bản cài mới không báo "degraded" oan trong vài phút đầu.
try:
    from celery.signals import worker_ready as _worker_ready

    @_worker_ready.connect
    def _heartbeat_on_ready(**_kw):
        from app.services.heartbeat import beat
        beat("worker")
except Exception:  # celery không cài (môi trường test tối giản)
    pass
