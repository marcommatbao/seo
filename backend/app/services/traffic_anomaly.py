"""
GenSeo AI — Traffic Anomaly Detection Service  ★  v2.0
========================================================
Week-over-Week anomaly detection with hard-data diagnosis.
Zero AI guessing — all thresholds are math-based.

Algorithm:
  1. Fetch GSC page-level data for Week A (T-3..T-10) vs Week B (T-10..T-17)
     (GSC has a 3-day data lag)
  1b. Optionally enrich with GA4 sessions/bounce-rate if workspace has GA4
  2. Identify Top-20% pages by clicks (Pareto Watchlist)
  3. Flag pages with ≥25% negative click change
  4. Diagnose root cause via position → impressions → CTR cascade
  5. Persist anomalies to DB
  6. Generate AI summary text (async, fire-and-forget)
  7. Push Telegram alert
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlparse

from app.models.database import SessionLocal
from app.models.workspace import Workspace
from app.models.traffic_anomaly import TrafficAnomaly

logger = logging.getLogger(__name__)

# ── Thresholds (hard constants, no guessing) ─────────────────────────
CLICK_DROP_THRESHOLD = -25.0       # % drop to trigger alert
POSITION_DROP_THRESHOLD = 3.0      # positions lost to blame ranking
CTR_DROP_THRESHOLD = -20.0         # % CTR drop to blame SERP snippet
IMPRESSION_DROP_THRESHOLD = -20.0  # % impressions drop to blame trend
MIN_CLICKS_PREV_WEEK = 5           # Ignore pages with <5 clicks last week
PARETO_TOP_PCT = 0.20              # Top 20% pages (watchlist)

# Known Google Algorithm Update timeline (date = rollout start)
GOOGLE_ALGO_UPDATES: list[dict] = [
    {"name": "May 2025 Core Update",         "date": "2025-05-01"},
    {"name": "March 2025 Core Update",       "date": "2025-03-13"},
    {"name": "December 2024 Core Update",    "date": "2024-12-12"},
    {"name": "November 2024 Core Update",    "date": "2024-11-11"},
    {"name": "August 2024 Core Update",      "date": "2024-08-15"},
    {"name": "June 2024 Spam Update",        "date": "2024-06-20"},
    {"name": "March 2024 Core Update",       "date": "2024-03-05"},
    {"name": "November 2023 Core Update",    "date": "2023-11-02"},
    {"name": "October 2023 Core Update",     "date": "2023-10-05"},
    {"name": "August 2023 Core Update",      "date": "2023-08-22"},
    {"name": "March 2023 Core Update",       "date": "2023-03-15"},
    {"name": "September 2022 Core Update",   "date": "2022-09-12"},
]
ALGO_CORRELATION_WINDOW_DAYS = 14  # Drop within 14 days of update = likely correlated


def _correlate_algo_update(detection_date: datetime) -> str | None:
    """Return Google algo update name if detection date is within the correlation window."""
    for upd in GOOGLE_ALGO_UPDATES:
        upd_dt = datetime.strptime(upd["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if abs((detection_date - upd_dt).days) <= ALGO_CORRELATION_WINDOW_DAYS:
            return upd["name"]
    return None


def _get_gemini_key() -> str:
    """Return Gemini API key from env/settings, or empty string if not configured."""
    try:
        from app.config import get_settings
        return get_settings().GEMINI_API_KEY or ""
    except Exception:
        return ""  # không rơi về env thô — khoá theo khách (SaaS Phase 2)


def _normalize_to_path(full_url: str, site_url: str) -> str:
    """Strip domain from full GSC URL to get GA4-compatible path."""
    try:
        # Remove trailing slash from site_url for consistent stripping
        base = site_url.rstrip("/")
        if full_url.startswith(base):
            path = full_url[len(base):]
            return path or "/"
        # Fallback: parse and return path only
        parsed = urlparse(full_url)
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"
        return path
    except Exception:
        return "/"


class TrafficAnomalyDetector:
    """Detects traffic anomalies using GSC hard data."""

    # ══════════════════════════════════════════════════════════════════
    #  1. Run Detection for a Workspace
    # ══════════════════════════════════════════════════════════════════

    async def run_detection(self, workspace_id: int) -> dict:
        """
        Main entry point. Fetches GSC data, runs diagnosis, persists results.
        Returns summary of detected anomalies.
        """
        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws:
                return {"success": False, "error": f"Workspace {workspace_id} không tồn tại"}

            site_url = ws.gsc_property or ws.site_url
            if not site_url:
                return {"success": False, "error": "Workspace chưa cấu hình GSC property"}

            # ── Per-workspace thresholds (fallback to global defaults) ──
            click_threshold      = -(ws.anomaly_click_drop_threshold or abs(CLICK_DROP_THRESHOLD))
            pos_threshold        = ws.anomaly_position_drop_threshold or POSITION_DROP_THRESHOLD
            ctr_threshold        = -(ws.anomaly_ctr_drop_threshold or abs(CTR_DROP_THRESHOLD))
            impression_threshold = -(ws.anomaly_impression_drop_threshold or abs(IMPRESSION_DROP_THRESHOLD))
            notify_telegram      = ws.anomaly_notify_telegram if ws.anomaly_notify_telegram is not None else True

            # ── Step 1: Fetch Week-over-Week data from GSC ──
            logger.info("📊 Fetching GSC WoW data for ws=%d (%s)", workspace_id, site_url)
            now = datetime.now(timezone.utc)
            a_end   = now - timedelta(days=3)
            a_start = a_end - timedelta(days=7)
            b_end   = a_start - timedelta(days=1)
            b_start = b_end - timedelta(days=7)
            week_a, week_b, gsc_error = await self._fetch_wow_data(site_url, workspace_id)

            if not week_a:
                detail = f" ({gsc_error})" if gsc_error else ""
                return {"success": False, "error": f"Không lấy được dữ liệu GSC. Kiểm tra kết nối OAuth.{detail}"}

            # ── Step 1b: Enrich with GA4 data (optional) ──
            # Gate on property_id ONLY. Credentials are resolved downstream by
            # the shared ga4_service.get_ga4_client() (workspace JSON → shared
            # GOOGLE_SERVICE_ACCOUNT_PATH service account), so also requiring
            # ws.ga4_credentials_json here skipped enrichment entirely for
            # workspaces that read their property via the shared service
            # account — they silently got ga4_enriched=False forever.
            # If no credentials resolve anywhere, get_wow_page_metrics returns
            # {} and the try/except below keeps this non-fatal.
            ga4_data: dict = {}
            if ws.ga4_property_id:
                logger.info("📈 Fetching GA4 WoW metrics for ws=%d", workspace_id)
                try:
                    all_urls = set(week_a.keys()) | set(week_b.keys())
                    paths = [_normalize_to_path(u, site_url) for u in all_urls]
                    from app.services.ga4_service import ga4_service
                    ga4_data = await ga4_service.get_wow_page_metrics(
                        workspace_id=workspace_id,
                        page_paths=list(set(paths)),
                        current_start=a_start.strftime("%Y-%m-%d"),
                        current_end=a_end.strftime("%Y-%m-%d"),
                        previous_start=b_start.strftime("%Y-%m-%d"),
                        previous_end=b_end.strftime("%Y-%m-%d"),
                    )
                    logger.info("📈 GA4 data: %d paths returned", len(ga4_data))
                except Exception as ga4_err:
                    logger.warning("GA4 enrichment failed (non-fatal): %s", ga4_err)

            # ── Step 2: Build Pareto Watchlist (Top 20% pages) ──
            watchlist = self._build_watchlist(week_b)
            logger.info("📋 Watchlist: %d pages (from %d total)", len(watchlist), len(week_b))

            # ── Step 3: Compare & Detect ──
            anomalies = self._detect_anomalies(
                week_a, week_b, watchlist, workspace_id, ga4_data, site_url,
                click_threshold, pos_threshold, ctr_threshold, impression_threshold,
            )
            logger.info("🚨 Detected %d anomalies for ws=%d", len(anomalies), workspace_id)

            # ── Step 4: Persist to DB with dedup ──
            period_end   = a_end.strftime("%Y-%m-%d")
            period_start = a_start.strftime("%Y-%m-%d")

            saved_anomalies = []
            for a in anomalies:
                if self._save_with_dedup(db, a, period_start, period_end):
                    saved_anomalies.append(a)
            db.commit()

            # ── Step 4b: Auto-resolve pages that recovered ──
            auto_resolved = self._auto_resolve_recovered(db, workspace_id, week_a, week_b)

            # ── Step 5: Trigger AI summaries (fire-and-forget, cap at 10) ──
            gemini_key = _get_gemini_key()
            if gemini_key:
                critical_ids = [
                    a.id for a in saved_anomalies if a.severity in ("critical", "warning")
                ][:10]
                if critical_ids:
                    asyncio.create_task(self._generate_ai_summaries(critical_ids))

            # ── Step 6: Optionally push Telegram ──
            if notify_telegram and saved_anomalies and ws.telegram_bot_token and ws.telegram_chat_id:
                await self._send_telegram_alert(ws, saved_anomalies)

            # ── Step 7: Detect positive spikes too ──
            positive = self._detect_positive_spikes(week_a, week_b, watchlist, workspace_id)
            saved_positive = []
            for p in positive:
                if self._save_with_dedup(db, p, period_start, period_end):
                    saved_positive.append(p)
            db.commit()

            total_anomalies = saved_anomalies + saved_positive

            return {
                "success": True,
                "workspace_id": workspace_id,
                "total_detected": len(total_anomalies),
                "critical": sum(1 for a in total_anomalies if a.severity == "critical"),
                "warning": sum(1 for a in total_anomalies if a.severity == "warning"),
                "positive": sum(1 for a in total_anomalies if a.severity == "positive"),
                "watchlist_size": len(watchlist),
                "total_pages_analyzed": len(week_a),
                "ga4_enriched": len(ga4_data) > 0,
                "auto_resolved": auto_resolved,
                "period": f"{period_start} → {period_end}",
            }
        except Exception as exc:
            logger.error("Traffic anomaly detection failed for ws=%d: %s", workspace_id, exc, exc_info=True)
            return {"success": False, "error": str(exc)}
        finally:
            db.close()

    # ══════════════════════════════════════════════════════════════════
    #  2. Fetch GSC Week-over-Week Page Data
    # ══════════════════════════════════════════════════════════════════

    async def _fetch_wow_data(
        self, site_url: str, workspace_id: int
    ) -> tuple[dict, dict, Optional[str]]:
        """
        Fetch two periods from GSC:
          Week A (current):  T-3  to T-10  (7 days)
          Week B (previous): T-10 to T-17  (7 days)
        Returns two dicts: {page_url: {clicks, impr, ctr, position}}, plus an
        error detail string (None on success) — the caller surfaces this
        instead of a generic "check OAuth" message so the real cause (wrong
        GSC property format, empty date range, expired token, ...) is visible
        without needing server-log access.
        """
        from app.integrations.gsc_client import get_gsc_service, resolve_gsc_property

        service = get_gsc_service(workspace_id)
        if not service:
            return {}, {}, "No GSC OAuth token found for this workspace — connect Google Search Console first."

        now = datetime.now()
        # GSC has ~3 day data lag
        a_end = now - timedelta(days=3)
        a_start = a_end - timedelta(days=7)
        b_end = a_start - timedelta(days=1)
        b_start = b_end - timedelta(days=7)

        # Mọi call GSC phải đi qua resolve_gsc_property() (bare / trailing-slash /
        # sc-domain:) — hàm này trước đây tự dựng danh sách candidate rồi tự loop,
        # lặp lại đúng logic của helper dùng chung (docs/FEATURES.md: code gọi GSC
        # KHÔNG được tự viết logic retry riêng). Cùng pattern với content_decay.py
        # và /daily-report ở gsc_command_center.py.
        # KHÁC BIỆT CÓ CHỦ Ý so với bản cũ: resolve_gsc_property() chỉ loại
        # candidate khi bị 403, KHÔNG loại candidate "verify được nhưng trả 0 row".
        # Ca 0-row giờ được báo thẳng ra chuỗi lỗi ở cuối hàm (người dùng đọc được
        # tên property đã dùng) thay vì âm thầm nhảy sang biến thể khác.
        try:
            used_site = resolve_gsc_property(service, site_url)
        except Exception as e:
            logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
            return {}, {}, f"Không tìm thấy property GSC khớp với '{site_url}': {e}"

        # Thay cho log "Trying GSC property: %s" mỗi candidate của bản cũ — không
        # còn vòng lặp nên chỉ ghi property đã chốt (không nơi nào tiêu thụ log cũ).
        logger.info("GSC property resolved: %s → %s", site_url, used_site)

        try:
            # Week A (current)
            resp_a = service.searchanalytics().query(
                siteUrl=used_site,
                body={
                    "startDate": a_start.strftime("%Y-%m-%d"),
                    "endDate": a_end.strftime("%Y-%m-%d"),
                    "dimensions": ["page"],
                    "rowLimit": 5000,
                    "type": "web",
                },
            ).execute()

            # Week B (previous)
            resp_b = service.searchanalytics().query(
                siteUrl=used_site,
                body={
                    "startDate": b_start.strftime("%Y-%m-%d"),
                    "endDate": b_end.strftime("%Y-%m-%d"),
                    "dimensions": ["page"],
                    "rowLimit": 5000,
                    "type": "web",
                },
            ).execute()

            week_a = self._parse_gsc_rows(resp_a.get("rows", []))
            week_b = self._parse_gsc_rows(resp_b.get("rows", []))

            logger.info(
                "📊 GSC data logic (used: %s): Week A=%d pages, Week B=%d pages",
                used_site, len(week_a), len(week_b),
            )
            if not week_a and not week_b:
                return week_a, week_b, (
                    f"No GSC data for '{used_site}' (resolved from {site_url}) — "
                    "0 rows for both weeks"
                )
            return week_a, week_b, None

        except Exception as exc:
            logger.error("GSC WoW fetch failed: %s", exc)
            return {}, {}, str(exc)

    @staticmethod
    def _parse_gsc_rows(rows: list) -> dict:
        """Parse GSC API rows into {url: {clicks, impressions, ctr, position}}."""
        result = {}
        for row in rows:
            url = row["keys"][0]
            result[url] = {
                "clicks": row.get("clicks", 0),
                "impressions": row.get("impressions", 0),
                "ctr": round(row.get("ctr", 0) * 100, 2),
                "position": round(row.get("position", 0), 1),
            }
        return result

    # ══════════════════════════════════════════════════════════════════
    #  3. Build Pareto Watchlist (Top 20% by clicks)
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def _build_watchlist(week_b: dict) -> set:
        """
        Select Top 20% pages by clicks from previous week.
        These are pages worth monitoring (Pareto principle).
        """
        if not week_b:
            return set()

        # Sort pages by previous-week clicks descending
        sorted_pages = sorted(
            week_b.items(), key=lambda x: x[1]["clicks"], reverse=True
        )

        # Take top 20% (at least 5 pages)
        top_count = max(5, int(len(sorted_pages) * PARETO_TOP_PCT))
        watchlist = {url for url, _ in sorted_pages[:top_count]}
        return watchlist

    # ══════════════════════════════════════════════════════════════════
    #  4. Detect Negative Anomalies (The Core Algorithm)
    # ══════════════════════════════════════════════════════════════════

    def _detect_anomalies(
        self,
        week_a: dict,
        week_b: dict,
        watchlist: set,
        workspace_id: int,
        ga4_data: Optional[dict] = None,
        site_url: str = "",
        click_threshold: float = CLICK_DROP_THRESHOLD,
        pos_threshold: float = POSITION_DROP_THRESHOLD,
        ctr_threshold: float = CTR_DROP_THRESHOLD,
        impression_threshold: float = IMPRESSION_DROP_THRESHOLD,
    ) -> list[TrafficAnomaly]:
        """
        For each page in watchlist:
          1. Calculate clicks change %
          2. If drop ≥ threshold%, diagnose root cause:
             - Step 3.1: Position dropped > pos_threshold → "rank_drop"
             - Step 3.2: Position stable, impressions dropped > threshold → "trend_decline"
             - Step 3.3: Position & impressions stable, CTR dropped > threshold → "ctr_loss"
        """
        anomalies: list[TrafficAnomaly] = []
        ga4 = ga4_data or {}

        for url in watchlist:
            prev = week_b.get(url)
            curr = week_a.get(url)

            if not prev or prev["clicks"] < MIN_CLICKS_PREV_WEEK:
                continue

            # Current week data (page may have disappeared completely)
            if not curr:
                curr = {"clicks": 0, "impressions": 0, "ctr": 0, "position": 0}

            # ── Calculate deltas ──
            clicks_change = (
                ((curr["clicks"] - prev["clicks"]) / prev["clicks"] * 100)
                if prev["clicks"] > 0 else 0
            )
            impressions_change = (
                ((curr["impressions"] - prev["impressions"]) / prev["impressions"] * 100)
                if prev["impressions"] > 0 else 0
            )
            ctr_change = (
                ((curr["ctr"] - prev["ctr"]) / prev["ctr"] * 100)
                if prev["ctr"] > 0 else 0
            )
            position_change = curr["position"] - prev["position"]  # positive = worse

            # ── Check threshold ──
            if clicks_change > click_threshold:
                continue  # Not a drop, skip

            # ── Diagnose ──
            severity, code, reason = self._diagnose(
                clicks_change, impressions_change, ctr_change, position_change,
                pos_threshold=pos_threshold,
                ctr_threshold=ctr_threshold,
                impression_threshold=impression_threshold,
            )

            # ── Google Algorithm Update Correlation ──
            algo_update = _correlate_algo_update(datetime.now(timezone.utc))
            if algo_update:
                reason = f"{reason} | ⚠️ Trùng thời điểm '{algo_update}'"

            # ── GA4 enrichment ──
            path = _normalize_to_path(url, site_url) if site_url else url
            ga4_row = ga4.get(path, {})

            anomaly = TrafficAnomaly(
                workspace_id=workspace_id,
                page_url=url,
                clicks_current=curr["clicks"],
                impressions_current=curr["impressions"],
                ctr_current=curr["ctr"],
                position_current=curr["position"],
                clicks_previous=prev["clicks"],
                impressions_previous=prev["impressions"],
                ctr_previous=prev["ctr"],
                position_previous=prev["position"],
                clicks_change_pct=round(clicks_change, 1),
                impressions_change_pct=round(impressions_change, 1),
                ctr_change_pct=round(ctr_change, 1),
                position_change=round(position_change, 1),
                severity=severity,
                diagnosis_code=code,
                diagnosis_reason=reason,
                # GA4 fields (None if not available)
                sessions_current=ga4_row.get("sessions_current"),
                sessions_previous=ga4_row.get("sessions_previous"),
                users_current=ga4_row.get("users_current"),
                bounce_rate_current=ga4_row.get("bounce_rate_current"),
                bounce_rate_previous=ga4_row.get("bounce_rate_previous"),
                sessions_change_pct=ga4_row.get("sessions_change_pct"),
            )
            anomalies.append(anomaly)

        return anomalies

    @staticmethod
    def _diagnose(
        clicks_change: float,
        impressions_change: float,
        ctr_change: float,
        position_change: float,
        pos_threshold: float = POSITION_DROP_THRESHOLD,
        ctr_threshold: float = CTR_DROP_THRESHOLD,
        impression_threshold: float = IMPRESSION_DROP_THRESHOLD,
    ) -> tuple[str, str, str]:
        """
        3-step cascade diagnosis:
          Step 1: Position dropped > pos_threshold → rank_drop
          Step 2: Position ok, impressions dropped > threshold → trend_decline
          Step 3: Both ok, CTR dropped > threshold → ctr_loss
        """
        severity = "critical" if clicks_change <= -50 else "warning"

        # Step 3.1: Rank drop
        if position_change >= pos_threshold:
            return (
                severity,
                "rank_drop",
                f"Thứ hạng tụt {position_change:+.1f} vị trí. "
                f"Nguyên nhân: Đối thủ lên hoặc thuật toán Google thay đổi.",
            )

        # Step 3.2: Trend / seasonal decline
        if impressions_change <= -abs(impression_threshold):
            return (
                severity,
                "trend_decline",
                f"Lượt hiển thị giảm {impressions_change:+.1f}% nhưng thứ hạng ổn định. "
                f"Nguyên nhân: Xu hướng tìm kiếm giảm (mùa vụ / trend hết hot).",
            )

        # Step 3.3: CTR loss (someone has better snippet)
        if ctr_change <= -abs(ctr_threshold):
            return (
                severity,
                "ctr_loss",
                f"CTR giảm {ctr_change:+.1f}% dù thứ hạng & hiển thị ổn. "
                f"Nguyên nhân: Đối thủ có Title/Description hấp dẫn hơn trên SERP.",
            )

        # General traffic drop (no single clear cause)
        return (
            "warning",
            "general_drop",
            f"Traffic giảm {clicks_change:+.1f}% không xác định được nguyên nhân đơn lẻ. "
            f"Cần kiểm tra tổng hợp.",
        )

    # ══════════════════════════════════════════════════════════════════
    #  5. Detect Positive Spikes (Good news!)
    # ══════════════════════════════════════════════════════════════════

    def _detect_positive_spikes(
        self,
        week_a: dict,
        week_b: dict,
        watchlist: set,
        workspace_id: int,
    ) -> list[TrafficAnomaly]:
        """Detect pages with ≥50% traffic increase (positive anomaly)."""
        spikes: list[TrafficAnomaly] = []

        for url in watchlist:
            prev = week_b.get(url)
            curr = week_a.get(url)
            if not prev or not curr:
                continue
            if prev["clicks"] < MIN_CLICKS_PREV_WEEK:
                continue

            clicks_change = (
                ((curr["clicks"] - prev["clicks"]) / prev["clicks"] * 100)
                if prev["clicks"] > 0 else 0
            )

            if clicks_change < 30:  # Flag meaningful positive spikes (≥30%)
                continue

            position_change = curr["position"] - prev["position"]
            impressions_change = (
                ((curr["impressions"] - prev["impressions"]) / prev["impressions"] * 100)
                if prev["impressions"] > 0 else 0
            )
            ctr_change = (
                ((curr["ctr"] - prev["ctr"]) / prev["ctr"] * 100)
                if prev["ctr"] > 0 else 0
            )

            # Diagnose positive reason
            if position_change <= -POSITION_DROP_THRESHOLD:
                reason = f"Thứ hạng tăng {abs(position_change):.1f} vị trí → traffic tăng {clicks_change:+.1f}%"
                code = "rank_boost"
            elif impressions_change >= 30:
                reason = f"Lượt hiển thị tăng {impressions_change:+.1f}% → Trend đang hot"
                code = "trend_surge"
            else:
                reason = f"Traffic tăng {clicks_change:+.1f}% — tín hiệu tích cực"
                code = "traffic_spike"

            spike = TrafficAnomaly(
                workspace_id=workspace_id,
                page_url=url,
                clicks_current=curr["clicks"],
                impressions_current=curr["impressions"],
                ctr_current=curr["ctr"],
                position_current=curr["position"],
                clicks_previous=prev["clicks"],
                impressions_previous=prev["impressions"],
                ctr_previous=prev["ctr"],
                position_previous=prev["position"],
                clicks_change_pct=round(clicks_change, 1),
                impressions_change_pct=round(impressions_change, 1),
                ctr_change_pct=round(ctr_change, 1),
                position_change=round(position_change, 1),
                severity="positive",
                diagnosis_code=code,
                diagnosis_reason=reason,
            )
            spikes.append(spike)

        return spikes

    # ══════════════════════════════════════════════════════════════════
    #  5b. Save with Dedup + Recurrence Counting
    # ══════════════════════════════════════════════════════════════════

    def _save_with_dedup(
        self, db, anomaly: TrafficAnomaly, period_start: str, period_end: str
    ) -> bool:
        """
        Persist anomaly only if no record exists for same (workspace, page, period).
        For negative anomalies, sets recurrence_count = number of prior anomalies in last 28 days.
        Returns True if saved (new), False if skipped (duplicate).
        """
        anomaly.period_start = period_start
        anomaly.period_end = period_end

        existing = (
            db.query(TrafficAnomaly)
            .filter(
                TrafficAnomaly.workspace_id == anomaly.workspace_id,
                TrafficAnomaly.page_url == anomaly.page_url,
                TrafficAnomaly.period_start == period_start,
                TrafficAnomaly.period_end == period_end,
            )
            .first()
        )
        if existing:
            return False  # Duplicate — skip

        if anomaly.severity in ("critical", "warning"):
            cutoff = datetime.now(timezone.utc) - timedelta(days=28)
            prior = (
                db.query(TrafficAnomaly)
                .filter(
                    TrafficAnomaly.workspace_id == anomaly.workspace_id,
                    TrafficAnomaly.page_url == anomaly.page_url,
                    TrafficAnomaly.severity.in_(["critical", "warning"]),
                    TrafficAnomaly.detected_at >= cutoff,
                )
                .count()
            )
            anomaly.recurrence_count = prior

        db.add(anomaly)
        return True

    def _auto_resolve_recovered(
        self, db, workspace_id: int, week_a: dict, week_b: dict
    ) -> int:
        """
        Auto-resolve open anomalies whose pages have recovered (clicks positive WoW).
        Returns count of anomalies resolved.
        """
        open_anomalies = (
            db.query(TrafficAnomaly)
            .filter(
                TrafficAnomaly.workspace_id == workspace_id,
                TrafficAnomaly.is_resolved == False,
                TrafficAnomaly.severity.in_(["critical", "warning"]),
            )
            .all()
        )

        resolved = 0
        for anomaly in open_anomalies:
            curr = week_a.get(anomaly.page_url)
            prev = week_b.get(anomaly.page_url)
            if not curr or not prev or not prev["clicks"]:
                continue
            if curr["clicks"] > prev["clicks"]:
                anomaly.is_resolved = True
                anomaly.resolved_at = datetime.now(timezone.utc)
                resolved += 1

        if resolved:
            db.commit()
            logger.info("✅ Auto-resolved %d recovered pages for ws=%d", resolved, workspace_id)
        return resolved

    # ══════════════════════════════════════════════════════════════════
    #  6. AI Summary Generation (Gemini, async fire-and-forget)
    # ══════════════════════════════════════════════════════════════════

    async def _generate_ai_summaries(self, anomaly_ids: list[int]) -> None:
        """Generate Gemini AI summaries for a batch of anomaly IDs."""
        try:
            from google import genai
            from google.genai import types as genai_types
        except ImportError:
            logger.warning("google-genai not installed, skipping AI summaries")
            return

        api_key = _get_gemini_key()
        if not api_key:
            return

        from app.config import get_settings
        model = get_settings().GEMINI_MODEL or "gemini-3.5-flash"
        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(api_key, 45000)

        db = SessionLocal()
        try:
            for anomaly_id in anomaly_ids:
                try:
                    anomaly = db.query(TrafficAnomaly).filter(
                        TrafficAnomaly.id == anomaly_id
                    ).first()
                    if not anomaly:
                        continue

                    prompt = self._build_ai_summary_prompt(anomaly)

                    response = await asyncio.wait_for(
                        asyncio.get_event_loop().run_in_executor(
                            None,
                            lambda p=prompt: client.models.generate_content(
                                model=model,
                                contents=p,
                                config=genai_types.GenerateContentConfig(thinking_config=genai_types.ThinkingConfig(thinking_budget=0), 
                                    system_instruction=(
                                        "Bạn là SEO analyst. "
                                        "Phân tích bằng tiếng Việt. "
                                        "Đúng 3 câu liền mạch, không bullet, không tiêu đề."
                                    ),
                                    temperature=0.3,
                                    max_output_tokens=250,
                                ),
                            ),
                        ),
                        timeout=15.0,
                    )
                    summary_text = response.text.strip() if response.text else None
                    if summary_text:
                        anomaly.ai_summary = summary_text
                        db.commit()
                        logger.info("🤖 AI summary generated for anomaly %d", anomaly_id)

                except asyncio.TimeoutError:
                    logger.warning("⏱ AI summary timeout for anomaly %d", anomaly_id)
                except Exception as e:
                    logger.warning("AI summary failed for anomaly %d: %s", anomaly_id, e)
        finally:
            db.close()

    @staticmethod
    def _build_ai_summary_prompt(anomaly: TrafficAnomaly) -> str:
        """Build compact Gemini prompt for anomaly analysis (~180 input tokens)."""
        from urllib.parse import urlparse
        try:
            path = urlparse(anomaly.page_url).path or anomaly.page_url
        except Exception:
            path = anomaly.page_url

        ga4_block = ""
        if anomaly.sessions_current is not None:
            sess_chg = (
                f" ({anomaly.sessions_change_pct:+.0f}%)"
                if anomaly.sessions_change_pct is not None else ""
            )
            ga4_block = f" | GA4 sessions {anomaly.sessions_previous or 0}→{anomaly.sessions_current}{sess_chg}"
            if anomaly.bounce_rate_current is not None:
                ga4_block += f", bounce {anomaly.bounce_rate_current:.0f}%"

        recurrence_note = ""
        if (anomaly.recurrence_count or 0) >= 2:
            recurrence_note = f"\n⚠️ Vấn đề kéo dài {anomaly.recurrence_count + 1} tuần liên tiếp."

        return (
            f"Page: {path}\n"
            f"Tuần trước→nay: Clicks {anomaly.clicks_previous}→{anomaly.clicks_current}"
            f" ({anomaly.clicks_change_pct:+.0f}%),"
            f" Position #{anomaly.position_previous:.1f}→#{anomaly.position_current:.1f}"
            f" ({anomaly.position_change:+.1f}),"
            f" Impressions {anomaly.impressions_change_pct:+.0f}%,"
            f" CTR {anomaly.ctr_change_pct:+.0f}%"
            f"{ga4_block}\n"
            f"Chẩn đoán: {anomaly.diagnosis_reason}"
            f"{recurrence_note}\n\n"
            f"3 câu: 1)Điều gì xảy ra (dùng số liệu). "
            f"2)Nguyên nhân khả năng cao. "
            f"3)Hành động cụ thể cần làm ngay."
        )

    # ══════════════════════════════════════════════════════════════════
    #  7. Telegram Alert
    # ══════════════════════════════════════════════════════════════════

    async def _send_telegram_alert(
        self, workspace, anomalies: list[TrafficAnomaly]
    ) -> None:
        """Push anomaly digest to Telegram."""
        from app.services.telegram_service import send_from_workspace

        critical = [a for a in anomalies if a.severity == "critical"]
        warnings = [a for a in anomalies if a.severity == "warning"]

        msg = (
            f"🚨 <b>[{workspace.name}]</b> Phát hiện biến động Traffic!\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
        )

        if critical:
            msg += f"\n🔴 <b>NGHIÊM TRỌNG ({len(critical)}):</b>\n"
            for a in critical[:5]:
                short_url = a.page_url.replace(workspace.site_url, "")
                msg += (
                    f"  • {short_url}\n"
                    f"    📉 {a.clicks_change_pct:+.0f}% clicks "
                    f"({a.clicks_previous}→{a.clicks_current})\n"
                    f"    💡 {a.diagnosis_reason[:80]}\n"
                )

        if warnings:
            msg += f"\n⚠️ <b>CẢNH BÁO ({len(warnings)}):</b>\n"
            for a in warnings[:5]:
                short_url = a.page_url.replace(workspace.site_url, "")
                msg += (
                    f"  • {short_url}: {a.clicks_change_pct:+.0f}% clicks\n"
                )

        msg += (
            f"\n━━━━━━━━━━━━━━━━━━━━━━\n"
            f"👉 Xem chi tiết trong Traffic Anomaly Dashboard"
        )

        await send_from_workspace(workspace, msg)
        logger.info("📲 Telegram anomaly alert sent for ws=%d", workspace.id)

    # ══════════════════════════════════════════════════════════════════
    #  7. Get Anomaly History (for Dashboard API)
    # ══════════════════════════════════════════════════════════════════

    async def get_anomalies(
        self,
        workspace_id: int,
        severity: Optional[str] = None,
        days: int = 30,
        page: int = 1,
        per_page: int = 20,
    ) -> dict:
        """Fetch anomalies from DB for dashboard display."""
        db = SessionLocal()
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            query = (
                db.query(TrafficAnomaly)
                .filter(
                    TrafficAnomaly.workspace_id == workspace_id,
                    TrafficAnomaly.detected_at >= cutoff,
                )
            )
            if severity:
                query = query.filter(TrafficAnomaly.severity == severity)

            total = query.count()
            total_pages = max(1, (total + per_page - 1) // per_page)

            records = (
                query.order_by(TrafficAnomaly.detected_at.desc())
                .offset((page - 1) * per_page)
                .limit(per_page)
                .all()
            )

            # Summary counts
            all_in_period = (
                db.query(TrafficAnomaly)
                .filter(
                    TrafficAnomaly.workspace_id == workspace_id,
                    TrafficAnomaly.detected_at >= cutoff,
                )
                .all()
            )
            summary = {
                "critical": sum(1 for a in all_in_period if a.severity == "critical"),
                "warning": sum(1 for a in all_in_period if a.severity == "warning"),
                "info": sum(1 for a in all_in_period if a.severity == "info"),
                "positive": sum(1 for a in all_in_period if a.severity == "positive"),
                "total": len(all_in_period),
                "resolved": sum(1 for a in all_in_period if a.is_resolved),
            }

            return {
                "success": True,
                "anomalies": [r.to_dict() for r in records],
                "summary": summary,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total": total,
                    "total_pages": total_pages,
                },
            }
        finally:
            db.close()

    async def resolve_anomaly(self, anomaly_id: int) -> dict:
        """Mark an anomaly as resolved."""
        db = SessionLocal()
        try:
            anomaly = db.query(TrafficAnomaly).filter(TrafficAnomaly.id == anomaly_id).first()
            if not anomaly:
                return {"success": False, "error": "Anomaly not found"}
            anomaly.is_resolved = True
            anomaly.resolved_at = datetime.now(timezone.utc)
            db.commit()
            return {"success": True, "id": anomaly_id}
        finally:
            db.close()

    async def get_dashboard_summary(self, workspace_id: int) -> dict:
        """Get summary stats for the anomaly dashboard header."""
        db = SessionLocal()
        try:
            now = datetime.now(timezone.utc)
            week_cutoff = now - timedelta(days=7)
            month_cutoff = now - timedelta(days=30)

            week_anomalies = (
                db.query(TrafficAnomaly)
                .filter(
                    TrafficAnomaly.workspace_id == workspace_id,
                    TrafficAnomaly.detected_at >= week_cutoff,
                )
                .all()
            )
            month_anomalies = (
                db.query(TrafficAnomaly)
                .filter(
                    TrafficAnomaly.workspace_id == workspace_id,
                    TrafficAnomaly.detected_at >= month_cutoff,
                )
                .all()
            )

            # Last detection run
            last = (
                db.query(TrafficAnomaly)
                .filter(TrafficAnomaly.workspace_id == workspace_id)
                .order_by(TrafficAnomaly.detected_at.desc())
                .first()
            )

            return {
                "success": True,
                "this_week": {
                    "critical": sum(1 for a in week_anomalies if a.severity == "critical"),
                    "warning": sum(1 for a in week_anomalies if a.severity == "warning"),
                    "positive": sum(1 for a in week_anomalies if a.severity == "positive"),
                    "total": len(week_anomalies),
                },
                "this_month": {
                    "critical": sum(1 for a in month_anomalies if a.severity == "critical"),
                    "warning": sum(1 for a in month_anomalies if a.severity == "warning"),
                    "positive": sum(1 for a in month_anomalies if a.severity == "positive"),
                    "total": len(month_anomalies),
                    "resolved": sum(1 for a in month_anomalies if a.is_resolved),
                },
                "last_detection": last.detected_at.isoformat() if last else None,
            }
        finally:
            db.close()


    # ══════════════════════════════════════════════════════════════════
    #  8. Weekly Summary Report (Telegram digest, Sunday 8 AM)
    # ══════════════════════════════════════════════════════════════════

    async def generate_weekly_report(self, workspace_id: int) -> dict:
        """
        Build and send a weekly Telegram digest summarising the past 7 days of anomalies.
        Covers: totals, top-5 critical, wins, recurring pages.
        """
        from app.services.telegram_service import send_from_workspace

        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws:
                return {"success": False, "error": f"Workspace {workspace_id} not found"}

            notify = ws.anomaly_notify_telegram if ws.anomaly_notify_telegram is not None else True
            if not notify or not ws.telegram_bot_token or not ws.telegram_chat_id:
                return {"success": False, "error": "Telegram not configured / disabled"}

            now = datetime.now(timezone.utc)
            week_cutoff = now - timedelta(days=7)

            all_week = (
                db.query(TrafficAnomaly)
                .filter(
                    TrafficAnomaly.workspace_id == workspace_id,
                    TrafficAnomaly.detected_at >= week_cutoff,
                )
                .all()
            )

            if not all_week:
                return {"success": True, "message": "No anomalies this week — report skipped"}

            critical  = [a for a in all_week if a.severity == "critical" and not a.is_resolved]
            warnings  = [a for a in all_week if a.severity == "warning"  and not a.is_resolved]
            positive  = [a for a in all_week if a.severity == "positive"]
            recurring = [a for a in all_week if (a.recurrence_count or 0) >= 2 and not a.is_resolved]
            resolved  = [a for a in all_week if a.is_resolved]

            site = ws.site_url or ""
            week_str = f"{week_cutoff.strftime('%d/%m')} → {now.strftime('%d/%m/%Y')}"

            msg = (
                f"📊 <b>[{ws.name}] Báo cáo Traffic tuần</b>\n"
                f"📅 {week_str}\n"
                f"━━━━━━━━━━━━━━━━━━━━━━\n"
                f"\n📈 <b>TỔNG QUAN TUẦN</b>\n"
                f"  • Tổng anomaly: {len(all_week)}\n"
                f"  • 🔴 Nghiêm trọng: {len(critical)}\n"
                f"  • ⚠️ Cảnh báo: {len(warnings)}\n"
                f"  • 🟢 Tích cực: {len(positive)}\n"
                f"  • ✓ Đã xử lý: {len(resolved)}\n"
            )

            if critical:
                top = sorted(critical, key=lambda a: a.clicks_change_pct)[:5]
                msg += f"\n🔴 <b>TOP {len(top)} CẦN XỬ LÝ NGAY</b>\n"
                for i, a in enumerate(top, 1):
                    short = (a.page_url.replace(site, "").strip("/") or a.page_url)[:50]
                    msg += (
                        f"  {i}. {short}\n"
                        f"     📉 {a.clicks_change_pct:+.0f}% clicks • {a.diagnosis_code}\n"
                    )

            if positive:
                top_pos = sorted(positive, key=lambda a: a.clicks_change_pct, reverse=True)[:3]
                msg += f"\n🏆 <b>WIN TUẦN ({len(positive)} trang)</b>\n"
                for a in top_pos:
                    short = (a.page_url.replace(site, "").strip("/") or a.page_url)[:50]
                    msg += f"  🟢 {short}: {a.clicks_change_pct:+.0f}% clicks\n"

            if recurring:
                msg += f"\n⚠️ <b>VẤN ĐỀ KÉO DÀI ({len(recurring)} trang)</b>\n"
                for a in recurring[:5]:
                    short = (a.page_url.replace(site, "").strip("/") or a.page_url)[:50]
                    msg += f"  🔁 {short} ({(a.recurrence_count or 0) + 1} tuần)\n"

            msg += (
                f"\n━━━━━━━━━━━━━━━━━━━━━━\n"
                f"👉 Xem chi tiết tại Traffic Anomaly Dashboard"
            )

            await send_from_workspace(ws, msg)
            logger.info("📊 Weekly report sent for ws=%d (%d anomalies)", workspace_id, len(all_week))

            return {
                "success": True,
                "workspace_id": workspace_id,
                "anomalies_total": len(all_week),
                "critical": len(critical),
                "warning": len(warnings),
                "positive": len(positive),
                "recurring": len(recurring),
            }
        except Exception as exc:
            logger.error("Weekly report failed for ws=%d: %s", workspace_id, exc, exc_info=True)
            return {"success": False, "error": str(exc)}
        finally:
            db.close()


# ── Module-level singleton ──────────────────────────────────────────
detector = TrafficAnomalyDetector()


async def run_anomaly_detection(workspace_id: int) -> dict:
    return await detector.run_detection(workspace_id)


async def get_anomalies(workspace_id: int, **kwargs) -> dict:
    return await detector.get_anomalies(workspace_id, **kwargs)


async def resolve_anomaly(anomaly_id: int) -> dict:
    return await detector.resolve_anomaly(anomaly_id)


async def get_dashboard_summary(workspace_id: int) -> dict:
    return await detector.get_dashboard_summary(workspace_id)


async def generate_weekly_report(workspace_id: int) -> dict:
    return await detector.generate_weekly_report(workspace_id)


async def generate_ai_summary_for_anomaly(anomaly_id: int) -> dict:
    """On-demand AI summary generation for a single anomaly."""
    try:
        await detector._generate_ai_summaries([anomaly_id])
        return {"success": True, "anomaly_id": anomaly_id}
    except Exception as e:
        return {"success": False, "error": str(e)}
