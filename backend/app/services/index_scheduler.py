"""
GenSeo AI — Index Lifecycle Scheduler  ★  v1.0
=================================================
APScheduler jobs for automated index monitoring:
- Job 1: Weekly re-scan not_indexed URLs (every 7 days)
- Job 2: Daily auto-submit not_indexed URLs via Google Indexing API
- Job 3: Deindex detection — alert when previously indexed URLs lose index
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from app.services.scheduler_guard import SCHEDULER_TZ, should_run_schedulers

from app.models.database import SessionLocal

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=SCHEDULER_TZ)


# ══════════════════════════════════════════════════════════════════════
#  JOB 1: Weekly Re-Scan — Check not_indexed URLs
# ══════════════════════════════════════════════════════════════════════

async def job_weekly_rescan():
    """
    Mỗi 7 ngày: Lấy tất cả URLs có status not_indexed/pending/error
    → re-check lại bằng hybrid method (GSC API first).
    Nếu URL đã index → update status.
    """
    from app.models.index_status import UrlIndexStatus
    from app.models.workspace import Workspace
    from app.services.index_manager import _manager

    db = SessionLocal()
    try:
        # SaaS Phase 5: chỉ website của khách đang hoạt động, chạy trong ngữ cảnh khách
        from app.services.tenant_jobs import iter_active_workspaces, log_job_error, workspace_job
        workspaces = iter_active_workspaces(db, only_enabled=False)
        total_rechecked = 0
        total_newly_indexed = 0

        for ws in workspaces:
            try:
                with workspace_job(ws.id, "index_rescan"):
                    # Lấy URLs chưa index (checked > 3 ngày trước)
                    cutoff = datetime.now(timezone.utc) - timedelta(days=3)
                    stale_urls = (
                        db.query(UrlIndexStatus)
                        .filter(
                            UrlIndexStatus.workspace_id == ws.id,
                            UrlIndexStatus.status.in_(["not_indexed", "pending", "error"]),
                            UrlIndexStatus.checked_at < cutoff,
                        )
                        .limit(100)  # Max 100 per workspace per run
                        .all()
                    )

                    if not stale_urls:
                        continue

                    logger.info(
                        "🔄 [Index Scheduler] Re-scanning %d URLs for %s",
                        len(stale_urls), ws.name
                    )

                    for record in stale_urls:
                        try:
                            result = await _manager.check_single_url_hybrid(
                                record.url, getattr(ws, "gsc_property", None) or ws.site_url, ws.id
                            )
                            old_status = record.status
                            new_status = result.get("status", "error")

                            # Update record
                            record.status = new_status
                            record.verdict = result.get("verdict", "")
                            record.coverage_state = result.get("coverage_state", "")
                            record.robots_txt_state = result.get("robots_txt_state", "")
                            record.indexing_state = result.get("indexing_state", "")
                            record.page_fetch_state = result.get("page_fetch_state", "")
                            record.last_crawl_time = result.get("last_crawl_time", "")
                            # Provenance: check_single_url_hybrid() always reports which
                            # layer answered (gsc_api | google_search | crawler). Dropping
                            # it left check_method NULL, so genuinely GSC-verified rows
                            # from this cron displayed as "Không rõ" in the UI.
                            record.check_method = result.get("check_method")
                            record.checked_at = datetime.now(timezone.utc)

                            total_rechecked += 1

                            # Track newly indexed
                            if old_status != "indexed" and new_status == "indexed":
                                total_newly_indexed += 1
                                logger.info("✅ Newly indexed: %s", record.url)

                            # Rate limit
                            await asyncio.sleep(2)

                        except Exception as exc:
                            logger.warning("Re-scan failed for %s: %s", record.url, exc)

                    db.commit()
            except Exception as exc:  # một website lỗi không chặn website sau (kể cả nội bộ)
                log_job_error(logger, "index_rescan", ws.id, exc)
                db.rollback()

        logger.info(
            "✅ [Index Scheduler] Weekly re-scan done: "
            "%d URLs re-checked, %d newly indexed",
            total_rechecked, total_newly_indexed
        )

    except Exception as exc:
        logger.error("❌ Weekly re-scan job failed: %s", exc, exc_info=True)
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  JOB 2: Daily Auto-Submit — Push not_indexed URLs to Google
# ══════════════════════════════════════════════════════════════════════

async def job_daily_auto_submit():
    """
    Mỗi ngày: Tự động submit URLs chưa index lên Google Indexing API.
    Quota: 200 requests/ngày/project.
    Ưu tiên: URLs mới nhất (checked gần đây) + never submitted.
    """
    from app.models.index_status import UrlIndexStatus
    from app.models.workspace import Workspace
    from app.services.index_manager import _manager

    if not _manager.has_service_account():
        logger.info("⏭️ [Index Scheduler] Skip auto-submit: No Service Account")
        return

    db = SessionLocal()
    try:
        # Indexing API chạy bằng service account Mắt Bão → chỉ website được dùng tài nguyên
        # Mắt Bão (khách nội bộ, allow_env_fallback) và còn hoạt động. Website khách: bỏ qua.
        from app.core.credentials import workspace_allows_platform
        from app.services.tenant_jobs import iter_active_workspaces
        workspaces = [w for w in iter_active_workspaces(db, only_enabled=False)
                      if workspace_allows_platform(w.id)]
        daily_quota = 200
        submitted_today = 0

        for ws in workspaces:
            if submitted_today >= daily_quota:
                break

            # URLs chưa index + chưa submit hoặc submit > 3 ngày trước
            cutoff = datetime.now(timezone.utc) - timedelta(days=3)
            candidates = (
                db.query(UrlIndexStatus)
                .filter(
                    UrlIndexStatus.workspace_id == ws.id,
                    UrlIndexStatus.status.in_(["not_indexed", "pending"]),
                )
                .filter(
                    (UrlIndexStatus.submitted_at.is_(None)) |
                    (UrlIndexStatus.submitted_at < cutoff)
                )
                .order_by(UrlIndexStatus.checked_at.desc())
                .limit(min(50, daily_quota - submitted_today))
                .all()
            )

            if not candidates:
                continue

            logger.info(
                "📤 [Index Scheduler] Auto-submitting %d URLs for %s",
                len(candidates), ws.name
            )

            for record in candidates:
                try:
                    success = await _manager._submit_google_indexing_api(record.url)
                    if success:
                        record.submitted_at = datetime.now(timezone.utc)
                        record.submission_status = "submitted"
                        submitted_today += 1
                        logger.info("📤 Submitted: %s", record.url)
                    else:
                        record.submission_status = "failed"

                    # Rate limit: 1 req/sec
                    await asyncio.sleep(1)

                except Exception as exc:
                    logger.warning("Submit failed for %s: %s", record.url, exc)

                if submitted_today >= daily_quota:
                    break

            db.commit()

        logger.info(
            "✅ [Index Scheduler] Daily submit done: %d/%d quota used",
            submitted_today, daily_quota
        )

    except Exception as exc:
        logger.error("❌ Daily auto-submit failed: %s", exc, exc_info=True)
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  JOB 3: Deindex Detection — Alert on index loss
# ══════════════════════════════════════════════════════════════════════

async def job_deindex_detection():
    """
    Mỗi 3 ngày: Kiểm tra URLs đã indexed trước đó.
    Nếu phát hiện URL bị mất index → gửi Telegram alert.
    """
    from app.models.index_status import UrlIndexStatus
    from app.models.workspace import Workspace
    from app.services.index_manager import _manager
    from app.services.telegram_service import notify_index_status

    db = SessionLocal()
    try:
        from app.services.tenant_jobs import iter_active_workspaces, log_job_error, workspace_job
        workspaces = iter_active_workspaces(db, only_enabled=False)
        total_deindexed = 0

        for ws in workspaces:
            try:
                with workspace_job(ws.id, "deindex_detection"):
                    # Lấy URLs đã indexed, checked > 5 ngày trước
                    cutoff = datetime.now(timezone.utc) - timedelta(days=5)
                    indexed_urls = (
                        db.query(UrlIndexStatus)
                        .filter(
                            UrlIndexStatus.workspace_id == ws.id,
                            UrlIndexStatus.status == "indexed",
                            UrlIndexStatus.checked_at < cutoff,
                        )
                        .limit(30)  # Sample 30 URLs per workspace
                        .all()
                    )

                    if not indexed_urls:
                        continue

                    logger.info(
                        "🔍 [Index Scheduler] Deindex check: %d URLs for %s",
                        len(indexed_urls), ws.name
                    )

                    deindexed_urls = []

                    for record in indexed_urls:
                        try:
                            result = await _manager.check_single_url_hybrid(
                                record.url, getattr(ws, "gsc_property", None) or ws.site_url, ws.id
                            )
                            new_status = result.get("status", "error")

                            # Update check time regardless
                            record.checked_at = datetime.now(timezone.utc)
                            record.verdict = result.get("verdict", "")
                            # Same provenance flag as the weekly re-scan above — without
                            # it a real GSC-verified deindex check persisted as NULL.
                            record.check_method = result.get("check_method")

                            if new_status != "indexed":
                                # URL lost index!
                                record.status = new_status
                                deindexed_urls.append(record.url)
                                total_deindexed += 1
                                logger.warning("🚨 Deindexed: %s → %s", record.url, new_status)

                            await asyncio.sleep(2)

                        except Exception as exc:
                            logger.warning("Deindex check failed for %s: %s", record.url, exc)

                    db.commit()

                    # Send Telegram alert if deindexed URLs found
                    if deindexed_urls:
                        try:
                            url_list = "\n".join(f"  • {u}" for u in deindexed_urls[:10])
                            msg = (
                                f"🚨 <b>[{ws.name}]</b> Phát hiện URL mất index!\n\n"
                                f"❌ <b>{len(deindexed_urls)} URLs</b> bị deindex:\n"
                                f"{url_list}\n\n"
                                f"💡 Đề xuất: Kiểm tra robots.txt, canonical, noindex\n"
                                f"🔄 Auto re-submit sẽ chạy vào ngày mai"
                            )
                            from app.services.telegram_service import send_from_workspace
                            await send_from_workspace(ws, msg)
                        except Exception:
                            pass
            except Exception as exc:  # một website lỗi không chặn website sau (kể cả nội bộ)
                log_job_error(logger, "deindex_detection", ws.id, exc)
                db.rollback()

        logger.info(
            "✅ [Index Scheduler] Deindex detection done: %d URLs lost index",
            total_deindexed
        )

    except Exception as exc:
        logger.error("❌ Deindex detection failed: %s", exc, exc_info=True)
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  JOB 4: Ép index — kiểm lại URL đã tới hạn (ngày 2/5/10/14)
# ══════════════════════════════════════════════════════════════════════

async def job_index_boost_recheck():
    from app.services import index_boost
    from app.services.tenant_jobs import iter_active_workspaces, log_job_error, workspace_job
    db = SessionLocal()
    try:
        total = 0
        for ws in iter_active_workspaces(db, only_enabled=False):
            try:
                with workspace_job(ws.id, "index_boost_recheck"):
                    total += await index_boost.recheck_due(db, ws)
            except Exception as exc:
                log_job_error(logger, "index_boost_recheck", ws.id, exc)
                db.rollback()
        logger.info("✅ [Index Scheduler] Ép index: kiểm lại %d URL", total)
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  SCHEDULER SETUP
# ══════════════════════════════════════════════════════════════════════

def setup_index_scheduler():
    """Register all index lifecycle jobs with APScheduler."""

    # Job 1: Weekly re-scan — Every Monday 3:00 AM
    scheduler.add_job(
        job_weekly_rescan,
        trigger=CronTrigger(day_of_week="mon", hour=3, minute=0, timezone=SCHEDULER_TZ),
        id="index_weekly_rescan",
        name="Index Weekly Re-Scan",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 2: Daily auto-submit — Every day 4:00 AM
    scheduler.add_job(
        job_daily_auto_submit,
        trigger=CronTrigger(hour=4, minute=0, timezone=SCHEDULER_TZ),
        id="index_daily_submit",
        name="Index Daily Auto-Submit",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 3: Deindex detection — Every Wed & Sat 5:00 AM
    scheduler.add_job(
        job_deindex_detection,
        trigger=CronTrigger(day_of_week="wed,sat", hour=5, minute=0, timezone=SCHEDULER_TZ),
        id="index_deindex_detection",
        name="Index Deindex Detection",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 4: Ép index — kiểm lại URL tới hạn, mỗi ngày 06:00
    scheduler.add_job(
        job_index_boost_recheck,
        trigger=CronTrigger(hour=6, minute=0, timezone=SCHEDULER_TZ),
        id="index_boost_recheck",
        name="Index Boost Recheck",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    logger.info(
        "📅 [Index Scheduler] Registered 3 jobs:\n"
        "  • Weekly re-scan: Mon 03:00\n"
        "  • Daily auto-submit: Daily 04:00\n"
        "  • Deindex detection: Wed,Sat 05:00"
    )


def start_index_scheduler():
    """Start the scheduler if not already running."""
    # uvicorn --workers 2 → mỗi worker chạy lifespan riêng, không chặn thì mọi
    # job dưới đây chạy 2 lần/lịch và nhân đôi chi phí API. Xem scheduler_guard.
    if not should_run_schedulers():
        return
    if not scheduler.running:
        setup_index_scheduler()
        scheduler.start()
        logger.info("🚀 Index Lifecycle Scheduler started")
    else:
        logger.info("Index Scheduler already running")
