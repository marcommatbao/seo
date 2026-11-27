"""
GenSeo AI — Link Building Scheduler  ★  v1.0
=================================================
APScheduler jobs for automated backlink health checks.
- Daily 3:30 AM → VIP links only
- Weekly Monday 4:00 AM → all links
"""

from __future__ import annotations
import asyncio, logging
from datetime import datetime, timezone, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.models.link_building import (
    Backlink, BacklinkHistory, BacklinkAlert,
    LinkStatus, AlertType, AlertSeverity,
)
from app.services.link_spider import check_backlinks_batch

from app.services.scheduler_guard import should_run_schedulers

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler(timezone="Asia/Ho_Chi_Minh")

DR_HIGH_THRESHOLD = 60   # Alert nếu mất link DR >= 60
SPAM_THRESHOLD = 0.5     # Spam nếu spam_score >= 0.5


async def run_backlink_check(
    workspace_id: int,
    vip_only: bool = False,
    db: Session = None,
) -> dict:
    """
    Main check job.
    vip_only=True  → chỉ check VIP links (daily)
    vip_only=False → check tất cả (weekly)
    """
    own_db = db is None
    if own_db:
        db = SessionLocal()

    try:
        q = db.query(Backlink).filter(
            Backlink.workspace_id == workspace_id,
            Backlink.is_disavowed == False,
        )
        if vip_only:
            q = q.filter(Backlink.is_vip == True)

        backlinks = q.all()
        if not backlinks:
            return {"checked": 0}

        # Chuẩn bị batch
        batch = [
            {
                "id": bl.id,
                "source_url": bl.source_url,
                "target_url": bl.target_url,
            }
            for bl in backlinks
        ]

        results = await check_backlinks_batch(batch)
        result_map = {r["id"]: r for r in results}

        alerts_created = 0
        now = datetime.now(timezone.utc)

        for bl in backlinks:
            r = result_map.get(bl.id)
            if not r:
                continue

            old_status = bl.status
            new_status = r["status"]

            # Lưu history
            history = BacklinkHistory(
                backlink_id=bl.id,
                workspace_id=workspace_id,
                status=new_status,
                http_status=r.get("http_status"),
                response_ms=r.get("response_ms"),
                anchor_text=r.get("anchor_text"),
                checked_at=now,
            )
            db.add(history)

            # Cập nhật backlink
            bl.status = new_status
            if r.get("anchor_text"):
                bl.anchor_text = r["anchor_text"]

            if new_status in ("active", "nofollow"):
                bl.last_seen_at = now
                bl.lost_at = None
                bl.is_live = True
            elif new_status in ("lost", "broken") and old_status == "active":
                bl.lost_at = now
                bl.is_live = False

            bl.http_status = r.get("http_status")
            bl.last_checked_at = now

            # ── Tạo alerts ─────────────────────
            alert = _evaluate_alert(bl, old_status, new_status)
            if alert:
                db.add(BacklinkAlert(
                    workspace_id=workspace_id,
                    backlink_id=bl.id,
                    **alert,
                    created_at=now,
                ))
                alerts_created += 1

        db.commit()
        logger.info(
            f"[LinkScheduler] ws={workspace_id}: "
            f"{len(backlinks)} checked, "
            f"{alerts_created} alerts"
        )
        return {
            "checked": len(backlinks),
            "alerts_created": alerts_created,
        }

    except Exception as e:
        logger.error(f"[LinkScheduler] Error: {e}")
        db.rollback()
        return {"checked": 0, "error": str(e)}
    finally:
        if own_db:
            db.close()


def _evaluate_alert(bl, old_status, new_status) -> dict | None:
    """Đánh giá xem có cần tạo alert không."""
    old = old_status.value if hasattr(old_status, "value") else str(old_status)
    new = new_status if isinstance(new_status, str) else new_status.value
    dr = bl.domain_rating or 0

    # Mất link DR cao
    if old == "active" and new in ("lost", "broken") and dr >= DR_HIGH_THRESHOLD:
        return {
            "alert_type": AlertType.lost_high_dr.value,
            "severity": AlertSeverity.high.value,
            "title": f"⚠️ Mất backlink DR{dr}",
            "message": f"Mất backlink DR{dr} từ {bl.source_domain}",
        }

    # Link bị broken (404)
    if new == "broken" and old != "broken":
        return {
            "alert_type": AlertType.link_broken.value,
            "severity": AlertSeverity.medium.value,
            "title": f"🔗 Link broken",
            "message": f"Trang nguồn bị lỗi: {bl.source_domain}",
        }

    # Đổi từ dofollow → nofollow
    if old == "active" and new == "nofollow" and dr >= DR_HIGH_THRESHOLD:
        return {
            "alert_type": AlertType.nofollow_changed.value,
            "severity": AlertSeverity.medium.value,
            "title": f"🔄 NoFollow detected",
            "message": f"Link DR{dr} từ {bl.source_domain} đổi thành NoFollow",
        }

    # Spam domain
    if not bl.is_spam and bl.spam_score and bl.spam_score >= SPAM_THRESHOLD:
        return {
            "alert_type": AlertType.spam_detected.value,
            "severity": AlertSeverity.medium.value,
            "title": f"🚫 Spam detected",
            "message": f"Phát hiện spam link từ {bl.source_domain} (spam: {bl.spam_score:.0%})",
        }

    # Recovered (lost → active)
    if old in ("lost", "broken") and new == "active":
        return {
            "alert_type": AlertType.recovered.value,
            "severity": AlertSeverity.info.value,
            "title": f"✅ Link recovered",
            "message": f"Link DR{dr} từ {bl.source_domain} đã được khôi phục",
        }

    return None


# ── Scheduler jobs ─────────────────────

def setup_link_scheduler() -> None:
    """Khởi động scheduler cho link building checks."""
    # uvicorn --workers 2 → mỗi worker chạy lifespan riêng, không chặn thì mọi
    # job dưới đây chạy 2 lần/lịch và nhân đôi chi phí API. Xem scheduler_guard.
    if not should_run_schedulers():
        return
    try:
        # Daily 3:30 AM → chỉ VIP links
        scheduler.add_job(
            _daily_vip_job,
            CronTrigger(hour=3, minute=30, timezone="Asia/Ho_Chi_Minh"),
            id="backlink_check_daily_vip",
            replace_existing=True,
        )

        # Weekly Monday 4:00 AM → all links
        scheduler.add_job(
            _weekly_full_job,
            CronTrigger(day_of_week="mon", hour=4, minute=0, timezone="Asia/Ho_Chi_Minh"),
            id="backlink_check_weekly",
            replace_existing=True,
        )

        scheduler.start()
        logger.info("✅ Link Building scheduler started (daily VIP 3:30, weekly Mon 4:00)")
    except Exception as e:
        logger.warning(f"⚠️ Link scheduler failed to start: {e}")


async def _daily_vip_job():
    """Check VIP backlinks daily."""
    db = SessionLocal()
    try:
        from app.services.tenant_jobs import iter_active_workspaces, log_job_error, workspace_job
        for ws in iter_active_workspaces(db, only_enabled=False):  # chỉ khách đang hoạt động
            try:
                with workspace_job(ws.id, "backlink_daily_vip"):
                    await run_backlink_check(ws.id, vip_only=True, db=db)
            except Exception as e:  # một website lỗi không chặn các website sau
                log_job_error(logger, "backlink_daily_vip", ws.id, e)
                db.rollback()
    except Exception as e:
        logger.error(f"Daily VIP job error: {e}")
    finally:
        db.close()


async def _weekly_full_job():
    """Check all backlinks weekly."""
    db = SessionLocal()
    try:
        from app.services.tenant_jobs import iter_active_workspaces, log_job_error, workspace_job
        for ws in iter_active_workspaces(db, only_enabled=False):  # chỉ khách đang hoạt động
            try:
                with workspace_job(ws.id, "backlink_weekly_full"):
                    await run_backlink_check(ws.id, vip_only=False, db=db)
            except Exception as e:  # một website lỗi không chặn các website sau
                log_job_error(logger, "backlink_weekly_full", ws.id, e)
                db.rollback()
    except Exception as e:
        logger.error(f"Weekly full job error: {e}")
    finally:
        db.close()
