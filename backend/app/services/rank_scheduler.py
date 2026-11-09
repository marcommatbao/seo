"""
GenSeo AI — Rank Scheduler Service ★ Module 8 v6.0
=====================================================
Background tasks for tracking keyword rankings periodically using APScheduler.
"""
from __future__ import annotations
import os, logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_

from app.config import get_settings
from app.models.database import SessionLocal
from app.models.rank_tracker import (
    TrackedKeyword, RankHistory,
    RankCheckSchedule, RankAlert, CheckFrequency
)
from app.services.serp_service import (
    check_keywords_batch,
    fetch_search_volumes,
)

from app.services.scheduler_guard import should_run_schedulers

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler(
    timezone="Asia/Ho_Chi_Minh"
)

# Only the high-value SERP-feature changes get a Telegram push (the rest are
# still recorded as RankAlert rows, visible in the UI). Keeps alerts low-noise.
_TELEGRAM_SERP_ALERTS = {
    "ai_overview_appeared", "ai_overview_disappeared",
    "won_featured_snippet", "lost_featured_snippet",
}


def _scan_key(workspace_id: int) -> str:
    return f"rank_scan:{workspace_id}:last"


def record_scan_outcome(
    workspace_id: int,
    *,
    ok: bool,
    provider: str,
    checked: int = 0,
    failed: int = 0,
    reason: Optional[str] = None,
    previous_error: Optional[str] = None,
) -> None:
    """Remember how the last rank scan went, so the UI can say WHY it is empty.

    Without this a provider outage looks exactly like "the site ranks nowhere":
    the dashboard showed 0/0/0 for a month with nothing to click on.
    """
    import json as _json
    from app.infrastructure import get_redis

    payload = {
        "ok": bool(ok),
        "provider": provider,
        "checked": checked,
        "failed": failed,
        "reason": (reason or "")[:300] or None,
        "previous_error": (previous_error or "")[:300] or None,
        "at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        # 30 days: long enough that a scan stuck since last month still says so.
        get_redis().set(_scan_key(workspace_id), _json.dumps(payload), ex=2592000)
    except Exception as exc:
        logger.debug("Không ghi được kết quả lượt quét rank: %s", exc)


def get_scan_outcome(workspace_id: int) -> dict:
    """Last recorded rank-scan outcome, or {} when nothing was recorded yet."""
    import json as _json
    from app.infrastructure import get_redis
    try:
        raw = get_redis().get(_scan_key(workspace_id))
        if raw:
            return _json.loads(raw)
    except Exception:
        pass
    return {}


def start_manual_scan(workspace_id: int) -> dict:
    """Chạy ngay một lượt quét đầy đủ, không chờ tới lịch.

    Chạy nền: 79 từ khoá mất hơn một phút và proxy sẽ cắt request giữa chừng,
    y như lỗi đã gặp ở Internal Links.
    """
    import asyncio

    current = get_scan_outcome(workspace_id)
    if current.get("running"):
        return {"success": True, "already_running": True, "progress": current}

    set_scan_running(workspace_id)
    asyncio.create_task(_run_manual_scan(workspace_id))
    return {"success": True, "started": True}


def set_scan_running(workspace_id: int) -> None:
    import json as _json
    from app.infrastructure import get_redis
    payload = {
        "running": True, "ok": None, "provider": "manual", "checked": 0,
        "failed": 0, "reason": None, "previous_error": None,
        "at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        get_redis().set(_scan_key(workspace_id), _json.dumps(payload), ex=3600)
    except Exception as exc:
        logger.debug("Không ghi được trạng thái đang quét: %s", exc)


async def _run_manual_scan(workspace_id: int) -> None:
    """Quét mọi site của workspace, ép full scan, luôn để lại trạng thái cuối."""
    from app.models.rank_tracker import RankCheckSchedule

    checked = 0
    sites: list[str] = []
    try:
        db = SessionLocal()
        try:
            rows = (
                db.query(RankCheckSchedule)
                .filter(
                    RankCheckSchedule.workspace_id == workspace_id,
                    RankCheckSchedule.is_active == True,  # noqa: E712
                )
                .all()
            )
            sites = [r.site for r in rows if r.site]
            if not sites:
                # Chưa có lịch nào — suy ra site từ chính các từ khoá đang theo dõi.
                sites = [
                    s for (s,) in db.query(TrackedKeyword.site)
                    .filter(
                        TrackedKeyword.workspace_id == workspace_id,
                        TrackedKeyword.is_active == True,  # noqa: E712
                        TrackedKeyword.site.isnot(None),
                    ).distinct().all()
                ]
        finally:
            db.close()

        if not sites:
            record_scan_outcome(
                workspace_id, ok=False, provider="manual", checked=0, failed=0,
                reason="Workspace chưa có từ khoá nào đang theo dõi.",
            )
            return

        for site in sites:
            db = SessionLocal()
            try:
                # weekly = bỏ qua bộ lọc thông minh, quét TẤT CẢ từ khoá đang bật
                res = await run_rank_check_for_site(
                    workspace_id=workspace_id, site=site,
                    frequency=CheckFrequency.weekly, db=db,
                )
                checked += res.get("checked", 0)
            finally:
                db.close()

        # run_rank_check_for_site đã tự ghi kết quả; chỉ ghi đè khi nó im lặng.
        if not get_scan_outcome(workspace_id).get("at"):
            record_scan_outcome(workspace_id, ok=checked > 0, provider="manual",
                                checked=checked, failed=0)
    except Exception as exc:
        logger.error("Quét thủ công hỏng (ws=%d): %s", workspace_id, exc, exc_info=True)
        record_scan_outcome(
            workspace_id, ok=False, provider="manual", checked=checked, failed=0,
            reason=f"Lượt quét dừng vì lỗi: {str(exc)[:200]}",
        )


async def _send_serp_feature_telegram(workspace_id: int, site: str, changes: list, db) -> None:
    """Telegram digest of high-value SERP-feature changes (opt-out per workspace)."""
    from app.models.workspace import Workspace
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        return
    # default-on: only skip when explicitly disabled
    if getattr(ws, "serp_alert_notify_telegram", True) is False:
        return
    if not (ws.telegram_bot_token and ws.telegram_chat_id):
        return

    lines = [f"🔔 SERP Feature Alert — {ws.name or site}", ""]
    for c in changes[:15]:
        rank = f" (#{c['rank']})" if c.get("rank") else ""
        lines.append(f"• {c['message']}{rank}")
    if len(changes) > 15:
        lines.append(f"… và {len(changes) - 15} thay đổi khác")
    msg = "\n".join(lines)
    try:
        from app.services.telegram_service import send_from_workspace
        await send_from_workspace(ws, msg)
        logger.info("[Scheduler] Sent %d SERP-feature alert(s) to ws=%d", len(changes), workspace_id)
    except Exception as e:
        logger.warning("[Scheduler] send_from_workspace failed: %s", e)


# ═══════════════════════════════════════
#  CORE — chạy check cho 1 site
# ═══════════════════════════════════════

async def run_rank_check_for_site(
    workspace_id: int,
    site:         str,
    frequency:    CheckFrequency,
    db:           Session,
    max_keywords: Optional[int] = None,
) -> dict:
    """
    Pull keywords → check SERP → lưu history → gửi alerts.
    """
    logger.info(
        f"[Scheduler] Checking {site} "
        f"({frequency.value})"
    )

    # ── 1. Lấy keywords cần check ─────────
    keywords_q = db.query(TrackedKeyword).filter(
        TrackedKeyword.workspace_id == workspace_id,
        TrackedKeyword.site         == site,
        TrackedKeyword.is_active    == True,
    )

    # Smart frequency: keyword trong top 30 check daily, ngoài top 30 check weekly
    if frequency == CheckFrequency.smart:
        now = datetime.now(timezone.utc)
        keywords_q = keywords_q.filter(
            or_(
                # Chưa check bao giờ → luôn check
                TrackedKeyword.last_checked.is_(None),
                # Keyword trong top 30 → check daily
                and_(
                    TrackedKeyword.current_position <= 30,
                    TrackedKeyword.current_position.isnot(None),
                    TrackedKeyword.last_checked
                        < now - timedelta(hours=23),
                ),
                # Keyword ngoài top 30 (hoặc chưa rank) → check weekly
                and_(
                    or_(
                        TrackedKeyword.current_position > 30,
                        TrackedKeyword.current_position.is_(None),
                    ),
                    TrackedKeyword.last_checked
                        < now - timedelta(days=6),
                ),
            )
        )

    if max_keywords is not None:
        # Respect the remaining daily budget: least recently checked first.
        if max_keywords <= 0:
            return {"checked": 0, "site": site}
        keywords_q = keywords_q.order_by(
            TrackedKeyword.last_checked.is_(None).desc(),
            TrackedKeyword.last_checked.asc(),
        ).limit(max_keywords)

    tracked = keywords_q.all()

    if not tracked:
        logger.info(
            f"[Scheduler] No keywords due for {site}"
        )
        return {"checked": 0, "site": site}

    keyword_strs = [t.keyword for t in tracked]

    # ── 2. Check SERP positions (ValueSERP → DataForSEO fallback) ──
    #
    # check_keywords_batch swallows per-keyword exceptions and returns
    # {"position": None, "error": "..."} — which is indistinguishable from
    # "not in the top 100" unless the error field is read. That is how an
    # invalid ValueSERP key ended up recorded as "this site ranks nowhere"
    # for every keyword, day after day: the batch never raised, so the
    # fallback below never fired either.
    results = None
    try:
        results = await check_keywords_batch(
            keywords=keyword_strs,
            domain=site,
        )
    except Exception as e:
        results = None
        provider_error = str(e)
    else:
        provider_error = None

    def _wants_fallback(err: str) -> bool:
        low = (err or "").lower()
        return any(x in low for x in (
            "credits", "top up", "subscribe", "quota",
            "not valid", "invalid", "unauthor", "forbidden", "circuit",
        ))

    if results is not None:
        failed = [r for r in results if r.get("error")]
        if failed and len(failed) == len(results):
            # Every keyword failed — that is a provider outage, not 79 sites
            # falling out of the top 100 on the same day.
            provider_error = failed[0].get("error") or "ValueSERP lỗi toàn bộ"
            logger.error(
                "[Scheduler] ValueSERP hỏng toàn bộ %d từ khoá: %s",
                len(failed), provider_error[:120],
            )
            results = None

    if results is None:
        no_key = not bool(__import__(
            "app.services.serp_service", fromlist=["get_valueserp_key"]
        ).get_valueserp_key())
        if _wants_fallback(provider_error) or no_key:
            logger.warning(
                "[Scheduler] ValueSERP không dùng được (%s) → chuyển sang DataForSEO",
                (provider_error or "thiếu API key")[:100],
            )
            from app.services.rank_tracker_service import check_ranks as dataforseo_check
            keyword_ids = [t.id for t in tracked]
            fallback = await dataforseo_check(db, workspace_id, keyword_ids)
            logger.info("[Scheduler] DataForSEO fallback: checked=%d", fallback.get("checked", 0))
            fb_errors = fallback.get("errors") or []
            record_scan_outcome(
                workspace_id,
                ok=fallback.get("checked", 0) > 0,
                provider="dataforseo",
                checked=fallback.get("checked", 0),
                failed=len(fb_errors),
                reason=(fb_errors[0] if fb_errors else None),
                previous_error=provider_error,
            )
            return {
                "site":    site,
                "checked": fallback.get("checked", 0),
                "alerts":  0,
                "provider": "dataforseo",
            }

        # Nothing usable and no fallback available — record WHY and change
        # nothing in the database. Stale positions beat invented ones.
        record_scan_outcome(
            workspace_id, ok=False, provider="valueserp", checked=0,
            failed=len(tracked), reason=provider_error or "Không rõ lỗi",
        )
        if provider_error:
            raise RuntimeError(provider_error)
        return {"checked": 0, "site": site}

    # ── 3. Fetch volumes (1 lần/tuần) ──────
    # Chỉ fetch volume nếu chưa có hoặc > 7 ngày
    # BUG FIX: column default is 0 (not None), so "is None" never matched and
    # volume was never fetched → all keywords stuck at 0 → UI showed "<10".
    # Fetch when never populated (None/0 + no timestamp) or stale (>7 days).
    needs_volume = [
        t.keyword for t in tracked
        if (t.search_volume in (None, 0) and t.volume_updated_at is None)
        or (
            t.volume_updated_at
            and t.volume_updated_at
                < datetime.now(timezone.utc)
                  - timedelta(days=7)
        )
    ]

    volumes = {}
    if needs_volume:
        volumes = await fetch_search_volumes(
            needs_volume
        )

    # ── 4. Lưu vào DB + gửi alerts ────────
    alerts_to_send = []
    serp_telegram_changes = []  # high-value SERP-feature changes to Telegram
    now = datetime.now(timezone.utc)

    result_map = {
        r["keyword"]: r for r in results
    }

    failed_checks = 0
    for tracked_kw in tracked:
        r = result_map.get(tracked_kw.keyword)
        if not r:
            continue
        if r.get("error"):
            # The provider failed for this keyword. position=None here means
            # "we could not look", not "not ranked" — writing it would erase a
            # real position and report the site as ranking nowhere.
            failed_checks += 1
            logger.warning(
                "[Scheduler] bỏ qua '%s' vì lỗi nhà cung cấp: %s",
                tracked_kw.keyword, str(r.get("error"))[:120],
            )
            continue

        new_pos  = r.get("position")    # None = >100
        prev_pos = tracked_kw.current_position
        prev_features = list(tracked_kw.serp_features or [])  # capture BEFORE overwrite

        # Lưu history
        history = RankHistory(
            tracked_keyword_id=tracked_kw.id,
            keyword       = tracked_kw.keyword,
            workspace_id  = workspace_id,
            position      = new_pos,
            serp_features = r.get("features", []),
            ranking_url   = r.get("url"),
            checked_at    = now,
        )
        db.add(history)

        # Cập nhật TrackedKeyword
        tracked_kw.previous_position = prev_pos
        tracked_kw.current_position  = new_pos
        tracked_kw.last_checked      = now
        tracked_kw.serp_features     = r.get("features", [])
        tracked_kw.ranking_url       = r.get("url")
        tracked_kw.domain_featured   = r.get("domain_featured", False)

        # Best position
        if new_pos and (
            not tracked_kw.best_position
            or new_pos < tracked_kw.best_position
        ):
            tracked_kw.best_position = new_pos

        # Volume update
        vol_data = volumes.get(tracked_kw.keyword)
        if vol_data:
            tracked_kw.search_volume  = vol_data.get("volume")
            tracked_kw.competition    = vol_data.get("competition")
            tracked_kw.cpc            = vol_data.get("cpc")
            tracked_kw.volume_updated_at = now

        # ── Check alerts ──────────────────
        alert = _check_alert_conditions(
            keyword  = tracked_kw.keyword,
            new_pos  = new_pos,
            prev_pos = prev_pos,
        )
        if alert:
            alerts_to_send.append({
                **alert,
                "workspace_id": workspace_id,
                "site":         site,
            })

        # ── SERP-feature change detection (reuse existing RankAlert logic) ──
        new_features = r.get("features", []) or []
        if prev_features:  # skip the first-ever check (no baseline)
            try:
                from app.services.rank_tracker_service import detect_serp_feature_changes
                _created = detect_serp_feature_changes(
                    db, workspace_id, tracked_kw.keyword, new_features, prev_features, site,
                ) or []
                for _al in _created:
                    if _al.alert_type in _TELEGRAM_SERP_ALERTS:
                        serp_telegram_changes.append({
                            "keyword": tracked_kw.keyword,
                            "rank": new_pos,
                            "message": _al.message,
                            "alert_type": _al.alert_type,
                        })
            except Exception as _e:
                logger.warning("[Scheduler] SERP-feature diff failed for '%s': %s", tracked_kw.keyword, _e)

    db.commit()

    # ── SERP-feature Telegram alerts (high-value only, opt-out per workspace) ──
    if serp_telegram_changes:
        try:
            await _send_serp_feature_telegram(workspace_id, site, serp_telegram_changes, db)
        except Exception as _e:
            logger.warning("[Scheduler] SERP feature Telegram failed: %s", _e)

    # ── 5. Gửi alerts ─────────────────────
    if alerts_to_send:
        await _dispatch_alerts(
            alerts_to_send, db
        )

    logger.info(
        f"[Scheduler] Done {site}: "
        f"{len(results)} keywords checked, "
        f"{len(alerts_to_send)} alerts sent"
    )

    record_scan_outcome(
        workspace_id,
        ok=failed_checks < len(results),
        provider="valueserp",
        checked=len(results) - failed_checks,
        failed=failed_checks,
        reason=None if failed_checks == 0 else f"{failed_checks} từ khoá lỗi, đã giữ nguyên vị trí cũ",
    )

    return {
        "site":    site,
        "checked": len(results),
        "failed":  failed_checks,
        "alerts":  len(alerts_to_send),
    }


def _check_alert_conditions(
    keyword:  str,
    new_pos:  Optional[int],
    prev_pos: Optional[int],
) -> Optional[dict]:
    """
    Trả về alert nếu đủ điều kiện.
    """
    # Chưa có previous → không alert
    if prev_pos is None:
        return None

    # Cả 2 đều không ranked
    if not new_pos and not prev_pos:
        return None

    # Vừa mất ranking
    if not new_pos and prev_pos:
        return {
            "type":     "lost_ranking",
            "keyword":  keyword,
            "prev_pos": prev_pos,
            "new_pos":  None,
            "severity": "high",
            "message":  f'"{keyword}" mất ranking (trước: #{prev_pos})',
        }

    # Vừa vào top
    if new_pos and not prev_pos:
        return {
            "type":     "new_ranking",
            "keyword":  keyword,
            "prev_pos": None,
            "new_pos":  new_pos,
            "severity": "info",
            "message":  f'"{keyword}" vào top → #{new_pos}',
        }

    diff = prev_pos - new_pos   # dương = tốt hơn

    # Tụt > 5 vị trí
    if diff <= -5:
        severity = "high" if diff <= -10 else "medium"
        return {
            "type":     "rank_drop",
            "keyword":  keyword,
            "prev_pos": prev_pos,
            "new_pos":  new_pos,
            "change":   diff,
            "severity": severity,
            "message":  f'"{keyword}" tụt {abs(diff)} vị (#{prev_pos} → #{new_pos})',
        }

    # Vào top 3 lần đầu
    if new_pos <= 3 and prev_pos > 3:
        return {
            "type":     "entered_top3",
            "keyword":  keyword,
            "prev_pos": prev_pos,
            "new_pos":  new_pos,
            "severity": "info",
            "message":  f'"{keyword}" vào Top 3! (#{prev_pos} → #{new_pos})',
        }

    # Vào top 10 lần đầu
    if new_pos <= 10 and prev_pos > 10:
        return {
            "type":     "entered_top10",
            "keyword":  keyword,
            "prev_pos": prev_pos,
            "new_pos":  new_pos,
            "severity": "info",
            "message":  f'"{keyword}" vào Top 10 (#{prev_pos} → #{new_pos})',
        }

    return None


async def _dispatch_alerts(
    alerts: list[dict],
    db:     Session,
) -> None:
    """Lưu alerts vào DB."""
    for a in alerts:
        alert = RankAlert(
            workspace_id = a["workspace_id"],
            site         = a["site"],
            keyword      = a["keyword"],
            alert_type   = a["type"],
            severity     = a["severity"],
            message      = a["message"],
            prev_position= a.get("prev_pos"),
            new_position = a.get("new_pos"),
            is_read      = False,
            created_at   = datetime.now(timezone.utc),
        )
        db.add(alert)

    db.commit()


# ═══════════════════════════════════════
#  SCHEDULER SETUP
# ═══════════════════════════════════════

def setup_rank_scheduler(app=None) -> None:
    """
    Gọi trong main.py khi startup.
    """
    # uvicorn --workers 2 → mỗi worker chạy lifespan riêng, không chặn thì mọi
    # job dưới đây chạy 2 lần/lịch và nhân đôi chi phí API. Xem scheduler_guard.
    if not should_run_schedulers():
        return
    # Rank check — 2×/tuần, full scan toàn bộ keyword mỗi lần (giờ khác nhau nên
    # tách 2 job riêng, 1 CronTrigger không gộp được 2 giờ khác nhau):
    #   • Chủ nhật 23:00 — chạy sau khi volume cache đã clear lúc CN 03:00,
    #     nên lần quét CN refresh luôn search volume cho cả tuần.
    #   • Thứ 5 08:00 sáng — vị trí mới đầu ngày.
    scheduler.add_job(
        _daily_check_job,
        trigger  = CronTrigger(
            day_of_week="sun",
            hour=23, minute=0,
            timezone="Asia/Ho_Chi_Minh"
        ),
        id       = "rank_check_sun",
        name     = "Rank Check (Sun 23:00, full scan)",
        replace_existing = True,
    )
    scheduler.add_job(
        _daily_check_job,
        trigger  = CronTrigger(
            day_of_week="thu",
            hour=8, minute=0,
            timezone="Asia/Ho_Chi_Minh"
        ),
        id       = "rank_check_thu",
        name     = "Rank Check (Thu 08:00, full scan)",
        replace_existing = True,
    )

    # Weekly volume refresh — Chủ nhật 3:00 AM
    scheduler.add_job(
        _weekly_volume_job,
        trigger  = CronTrigger(
            day_of_week="sun",
            hour=3, minute=0,
            timezone="Asia/Ho_Chi_Minh"
        ),
        id       = "volume_refresh_weekly",
        name     = "Weekly Volume Refresh",
        replace_existing = True,
    )

    scheduler.start()
    logger.info("[Scheduler] Started")


async def _daily_check_job() -> None:
    """Job quét rank 2×/tuần — full scan, có cap và ghi last_run.

    Lịch thật (giờ Asia/Ho_Chi_Minh, khai báo trên từng CronTrigger):
      • Chủ nhật 23:00  — id rank_check_sun
      • Thứ Năm  08:00  — id rank_check_thu
    Tên hàm mang chữ "daily" và biến RANK_DAILY_KEYWORD_CAP cũng vậy, nhưng cả
    hai đều tính theo LƯỢT CHẠY chứ không phải theo ngày. Chú thích cũ ghi
    "T5 23:00" là sai so với trigger thật (T5 08:00).
    """
    settings = get_settings()
    cap = settings.RANK_DAILY_KEYWORD_CAP  # 0 = không giới hạn

    db = SessionLocal()
    total_checked = 0
    total_cost_est = 0.0

    try:
        schedules = db.query(RankCheckSchedule).filter(
            RankCheckSchedule.is_active == True
        ).order_by(RankCheckSchedule.workspace_id).all()
        # SaaS Phase 5: chỉ khách đang hoạt động. Khách dùng khoá SERP của chính họ nên
        # trần RANK_DAILY_KEYWORD_CAP (chi phí của Mắt Bão) chỉ áp cho website dùng khoá
        # Mắt Bão; website khách bị giới hạn bởi hạn mức từ khoá của gói.
        from app.core.credentials import workspace_allows_platform
        from app.services.tenant_jobs import active_workspace_ids, log_job_error, workspace_job
        active = active_workspace_ids(db, {x.workspace_id for x in schedules})
        schedules = [x for x in schedules if x.workspace_id in active]
        platform_ws = {w for w in active if workspace_allows_platform(w)}
        # Rotate the starting site daily so the same workspace is not always
        # first (and others always cut off) when the cap is reached.
        if schedules:
            shift = datetime.now(timezone.utc).toordinal() % len(schedules)
            schedules = schedules[shift:] + schedules[:shift]

        logger.info("[Scheduler] Daily job bắt đầu: %d sites, cap=%s",
                    len(schedules), cap if cap > 0 else "unlimited")

        now = datetime.now(timezone.utc)

        for s in schedules:
            on_platform = s.workspace_id in platform_ws
            # ── Phase 4: Cost guard ──────────────
            if on_platform and cap > 0 and total_checked >= cap:
                # Hết ngân sách Mắt Bão: bỏ qua website nội bộ còn lại; website khách
                # vẫn chạy bằng khoá của khách.
                logger.warning("[Scheduler] Daily cap đạt %d keywords — bỏ qua %s", cap, s.site)
                continue

            try:
                # Ép full scan (weekly = quét TẤT CẢ keyword active), bỏ qua
                # smart-filter, để cả 2 lần/tuần đều "quét toàn từ khóa" như yêu cầu.
                remaining = None
                if on_platform and cap > 0:
                    left_sites = sum(1 for x in schedules[schedules.index(s):]
                                     if x.workspace_id in platform_ws)
                    # Fair share of what is left, so one large tenant cannot
                    # spend the whole day's budget.
                    remaining = max(1, (cap - total_checked) // max(1, left_sites))
                with workspace_job(s.workspace_id, "rank_check"):
                    result = await run_rank_check_for_site(
                        workspace_id=s.workspace_id,
                        site=s.site,
                        frequency=CheckFrequency.weekly,
                        db=db,
                        max_keywords=remaining,
                    )
                checked = result.get("checked", 0)
                if on_platform:
                    total_checked += checked

                # Cost estimate: DataForSEO ~$0.002/keyword
                site_cost = checked * 0.002
                total_cost_est += site_cost

                # Ghi last_run sau khi check xong
                s.last_run = now
                db.commit()

                logger.info("[Scheduler] %s: %d keywords, ~$%.3f", s.site, checked, site_cost)

            except Exception as site_err:
                log_job_error(logger, "rank_check", s.workspace_id, site_err)
                db.rollback()

        logger.info(
            "[Scheduler] Daily job xong: %d keywords checked, ~$%.3f estimated",
            total_checked, total_cost_est
        )

    except Exception as e:
        logger.error("[Scheduler] Daily job error: %s", e)
    finally:
        db.close()


async def _weekly_volume_job() -> None:
    """Force refresh toàn bộ volume mỗi tuần."""
    db = SessionLocal()
    try:
        # Reset volume_updated_at → force refetch
        db.query(TrackedKeyword).update(
            {"volume_updated_at": None}
        )
        db.commit()
        logger.info(
            "[Scheduler] Volume cache cleared "
            "→ will refetch on next check"
        )
    finally:
        db.close()
