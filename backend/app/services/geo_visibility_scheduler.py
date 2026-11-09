"""
GenSeo AI — GEO Visibility Auto-Scan Scheduler
================================================
Tự động chạy AI Visibility scan định kỳ cho mọi workspace đã cấu hình.
Mục đích: build trend data để chart có nhiều điểm, enable Telegram alerts tự động.

Schedule mặc định: Thứ Hai + Thứ Năm lúc 08:00 (Asia/Ho_Chi_Minh)
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from app.services.scheduler_guard import SCHEDULER_TZ, should_run_schedulers

from app.models.database import SessionLocal

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=SCHEDULER_TZ)


async def _run_scan_for_workspace(workspace_id: int, engines: list[str] | None = None) -> None:
    """
    Re-run AI Visibility scan using last snapshot config.
    `engines`: optional subset of platforms (e.g. the daily quick-check passes
    ['ai_overview','gemini'] — the two cheapest engines — for cost control).
    """
    from app.models.ai_visibility import AIVisibilitySnapshot, AIVisibilityPromptConfig
    from app.services.ai_visibility_service import ai_visibility_service
    from sqlalchemy import desc
    _label = "quick" if engines else "full"
    _min_gap_hours = 20 if engines else 12  # quick-check daily → wider de-dup gap

    with SessionLocal() as db:
        # Lấy snapshot gần nhất để biết brand/domain
        snapshot = (
            db.query(AIVisibilitySnapshot)
            .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
            .order_by(desc(AIVisibilitySnapshot.scan_date))
            .first()
        )
        if not snapshot:
            logger.info(f"[GEO Scheduler] Workspace {workspace_id}: no prior scan found, skip")
            return

        # Không scan lại nếu đã scan trong vòng 12h (tránh trùng khi restart)
        if snapshot.scan_date:
            scan_dt = snapshot.scan_date
            if scan_dt.tzinfo is None:
                scan_dt = scan_dt.replace(tzinfo=timezone.utc)
            hours_since = (datetime.now(timezone.utc) - scan_dt).total_seconds() / 3600
            if hours_since < _min_gap_hours:
                logger.info(f"[GEO Scheduler] Workspace {workspace_id}: last scan {hours_since:.1f}h ago, skip ({_label})")
                return

        # Lấy prompts đã monitor (nếu có), còn lại auto-generate
        configs = db.query(AIVisibilityPromptConfig).filter(
            AIVisibilityPromptConfig.workspace_id == workspace_id,
            AIVisibilityPromptConfig.is_active == True,
        ).all()
        prompts = [c.prompt for c in configs]

        # Dùng competitors từ lần scan trước
        prev_competitors = [
            c.get("name", "") for c in (snapshot.competitors_detected or [])
            if c.get("name")
        ]

        logger.info(
            f"[GEO Scheduler] Auto-scan workspace {workspace_id}: "
            f"brand='{snapshot.brand_name}', {len(prompts)} monitored prompts, "
            f"{len(prev_competitors)} prev competitors"
        )

        try:
            await ai_visibility_service.scan_visibility(
                workspace_id=workspace_id,
                brand_name=snapshot.brand_name,
                domain=snapshot.domain,
                prompts=prompts,
                industry=None,
                competitors=prev_competitors,
                db=db,
                engines=engines,
            )
            logger.info(f"[GEO Scheduler] ✅ Workspace {workspace_id} {_label} scan completed")
        except Exception:
            raise  # run_all_workspace_scans → log_job_error (chưa cấu hình = INFO)


# Cheapest engines — used by the daily quick-check for fresh trend data at low cost.
QUICK_CHECK_ENGINES = ["ai_overview", "gemini"]

# Rough Gemini-call cost per workspace scan, used only for the daily budget
# guard below — not an exact count, just enough to stop a runaway day early.
_COST_PER_FULL_SCAN = 20
_COST_PER_QUICK_CHECK = 15


def _reserve_gemini_budget(cost: int, cap: int) -> bool:
    """Redis-backed daily counter (resets at midnight via key TTL). Returns
    True and reserves `cost` units if the day's cap hasn't been hit yet;
    False if it has (caller should stop scanning more workspaces today).
    Fails open (returns True) if Redis is unavailable — a missing safety
    net shouldn't take the whole feature down."""
    if not cap:
        return True  # 0 = no limit
    try:
        from app.infrastructure import get_redis
        from datetime import date

        redis = get_redis()
        key = f"geo_scan_gemini_budget:{date.today().isoformat()}"
        current = int(redis.get(key) or 0)
        if current + cost > cap:
            return False
        redis.incrby(key, cost)
        redis.expire(key, 90000)  # a little over 24h, harmless overlap
        return True
    except Exception as e:
        logger.warning("[GEO Scheduler] Budget guard unavailable (Redis?), failing open: %s", e)
        return True


async def run_all_workspace_scans(engines: list[str] | None = None) -> None:
    """Scan mọi workspace đã bật geo_scan_enabled (opt-in — tốn Gemini quota)."""
    from app.models.ai_visibility import AIVisibilitySnapshot
    from app.models.workspace import Workspace
    from app.config import get_settings
    from sqlalchemy import distinct

    label = "quick" if engines else "full"
    cost_per_workspace = _COST_PER_QUICK_CHECK if engines else _COST_PER_FULL_SCAN
    cap = get_settings().GEO_SCAN_DAILY_GEMINI_CAP

    logger.info(f"[GEO Scheduler] Starting scheduled {label} scan for opted-in workspaces...")
    with SessionLocal() as db:
        workspace_ids = [
            row[0] for row in
            db.query(distinct(AIVisibilitySnapshot.workspace_id))
            .join(Workspace, Workspace.id == AIVisibilitySnapshot.workspace_id)
            .filter(Workspace.geo_scan_enabled == True, Workspace.is_active == True)  # noqa: E712
            .all()
        ]

        # SaaS Phase 5: chỉ khách đang hoạt động; trần Gemini (chi phí Mắt Bão) chỉ áp
        # cho website dùng khoá Mắt Bão — website khách chạy bằng khoá AI của khách.
        from app.core.credentials import workspace_allows_platform
        from app.services.tenant_jobs import active_workspace_ids
        active = active_workspace_ids(db, workspace_ids)
        workspace_ids = [w for w in workspace_ids if w in active]
    platform_ws = {w for w in workspace_ids if workspace_allows_platform(w)}

    logger.info(f"[GEO Scheduler] Found {len(workspace_ids)} opted-in workspace(s) to {label}-scan")
    from app.services.tenant_jobs import log_job_error, workspace_job
    for i, wid in enumerate(workspace_ids):
        if wid in platform_ws and not _reserve_gemini_budget(cost_per_workspace, cap):
            logger.warning(
                f"[GEO Scheduler] Daily Gemini budget cap ({cap}) reached — "
                f"skipping {label} scan for internal workspace {wid} (will retry tomorrow)"
            )
            continue
        try:
            with workspace_job(wid, "geo_scan"):
                await _run_scan_for_workspace(wid, engines=engines)
        except Exception as e:
            log_job_error(logger, "geo_scan", wid, e)


async def run_all_workspace_quick_checks() -> None:
    """Daily AIO+Gemini-only quick check (cost-controlled trend refresh)."""
    await run_all_workspace_scans(engines=QUICK_CHECK_ENGINES)


def setup_geo_visibility_scheduler() -> None:
    """Đăng ký scheduled jobs. Gọi từ startup_event trong main.py."""
    # uvicorn --workers 2 → mỗi worker chạy lifespan riêng, không chặn thì mọi
    # job dưới đây chạy 2 lần/lịch và nhân đôi chi phí API. Xem scheduler_guard.
    if not should_run_schedulers():
        return
    # Thứ Hai + Thứ Năm lúc 08:00 (2 lần/tuần = đủ để có trend data)
    scheduler.add_job(
        run_all_workspace_scans,
        CronTrigger(day_of_week="mon,thu", hour=8, minute=0, timezone=SCHEDULER_TZ),
        id="geo_visibility_auto_scan",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    # Daily quick-check (AIO+Gemini only) at 07:30 ICT — fresh trend at low cost.
    # Skips Mon/Thu (full scan already runs at 08:00, and the 20h de-dup guard
    # would skip it anyway).
    scheduler.add_job(
        run_all_workspace_quick_checks,
        CronTrigger(day_of_week="tue,wed,fri,sat,sun", hour=7, minute=30, timezone=SCHEDULER_TZ),
        id="geo_visibility_quick_check",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    if not scheduler.running:
        scheduler.start()
    logger.info("✅ GEO Visibility scheduler started (full Mon+Thu 08:00, quick AIO+Gemini daily 07:30 ICT)")
