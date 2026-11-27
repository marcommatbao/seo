"""
GenSeo AI — Keyword Monitor Service  ★  Alert System
=======================================================
Compares RankHistory data (today vs 7 days ago) to detect
significant keyword ranking changes and generate alerts.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.models.rank_tracker import TrackedKeyword, RankHistory
from app.models.keyword_alert import KeywordAlert
from app.models.workspace import Workspace

logger = logging.getLogger(__name__)


class KeywordMonitor:
    """Detects keyword ranking changes and creates alerts."""

    ALERT_THRESHOLDS = {
        "position_drop": 5,       # Tụt ≥5 hạng → alert
        "position_gain": 5,       # Tăng ≥5 hạng → alert
        "ctr_drop_pct": 30,       # CTR giảm ≥30% → alert
        "impression_drop_pct": 40, # Impression giảm ≥40% → alert
        "new_ranking_top": 20,    # Từ khóa mới vào top 20 → alert
        "lost_ranking": 100,      # Rớt khỏi top 100 → alert
    }

    def __init__(self, db: Session):
        self.db = db

    async def run_daily_check(self, workspace_id: int) -> list[dict]:
        """
        So sánh RankHistory data gần nhất vs 7 ngày trước.
        Phát hiện biến động và tạo alerts.
        """
        now = datetime.now(timezone.utc)
        recent_cutoff = now - timedelta(days=2)    # Last 2 days
        prev_cutoff_start = now - timedelta(days=9)  # 7-9 days ago
        prev_cutoff_end = now - timedelta(days=6)

        # Get tracked keywords
        tracked = (
            self.db.query(TrackedKeyword)
            .filter(
                TrackedKeyword.workspace_id == workspace_id,
                TrackedKeyword.is_active == True,
            )
            .all()
        )

        if not tracked:
            logger.info("No tracked keywords for workspace %s", workspace_id)
            return []

        alerts: list[dict] = []

        for tk in tracked:
            # Get most recent rank entry
            current_entry = (
                self.db.query(RankHistory)
                .filter(
                    RankHistory.tracked_keyword_id == tk.id,
                    RankHistory.checked_at >= recent_cutoff,
                )
                .order_by(RankHistory.checked_at.desc())
                .first()
            )

            # Get previous rank entry (7 days ago)
            prev_entry = (
                self.db.query(RankHistory)
                .filter(
                    RankHistory.tracked_keyword_id == tk.id,
                    RankHistory.checked_at >= prev_cutoff_start,
                    RankHistory.checked_at <= prev_cutoff_end,
                )
                .order_by(RankHistory.checked_at.desc())
                .first()
            )

            if not current_entry:
                continue

            current_pos = current_entry.position
            prev_pos = prev_entry.position if prev_entry else None

            # ── Case 1: New ranking (no previous data) ──
            if prev_pos is None and current_pos is not None:
                if current_pos <= self.ALERT_THRESHOLDS["new_ranking_top"]:
                    alerts.append({
                        "keyword": tk.keyword,
                        "tracked_keyword_id": tk.id,
                        "alert_type": "new_ranking",
                        "severity": "success",
                        "old_value": None,
                        "new_value": current_pos,
                        "change_value": None,
                        "change_pct": None,
                        "message": f"🆕 Mới vào top {current_pos}: \"{tk.keyword}\"",
                    })
                continue

            # ── Case 2: Lost ranking ──
            if prev_pos is not None and current_pos is None:
                alerts.append({
                    "keyword": tk.keyword,
                    "tracked_keyword_id": tk.id,
                    "alert_type": "lost_ranking",
                    "severity": "critical",
                    "old_value": prev_pos,
                    "new_value": None,
                    "change_value": None,
                    "change_pct": None,
                    "message": f"🚫 Mất ranking: \"{tk.keyword}\" (trước #{prev_pos})",
                })
                continue

            if prev_pos is None or current_pos is None:
                continue

            # ── Case 3: Position change ──
            pos_change = prev_pos - current_pos  # positive = improvement

            if pos_change <= -self.ALERT_THRESHOLDS["position_drop"]:
                # Ranking dropped
                severity = "critical" if abs(pos_change) >= 10 else "warning"
                alerts.append({
                    "keyword": tk.keyword,
                    "tracked_keyword_id": tk.id,
                    "alert_type": "position_drop",
                    "severity": severity,
                    "old_value": prev_pos,
                    "new_value": current_pos,
                    "change_value": pos_change,
                    "change_pct": None,
                    "message": f"📉 Tụt {abs(pos_change)} hạng: \"{tk.keyword}\" #{prev_pos} → #{current_pos}",
                })

            elif pos_change >= self.ALERT_THRESHOLDS["position_gain"]:
                # Ranking improved
                severity = "success"
                alerts.append({
                    "keyword": tk.keyword,
                    "tracked_keyword_id": tk.id,
                    "alert_type": "position_gain",
                    "severity": severity,
                    "old_value": prev_pos,
                    "new_value": current_pos,
                    "change_value": pos_change,
                    "change_pct": None,
                    "message": f"📈 Tăng {pos_change} hạng: \"{tk.keyword}\" #{prev_pos} → #{current_pos}",
                })

        # Save alerts to DB
        saved_count = self._save_alerts(workspace_id, alerts)
        logger.info(
            "Keyword monitor: workspace=%s, tracked=%d, alerts=%d, saved=%d",
            workspace_id, len(tracked), len(alerts), saved_count,
        )

        # Send Telegram notification
        if alerts:
            await self._send_telegram_report(workspace_id, alerts)

        return alerts

    def _save_alerts(self, workspace_id: int, alerts: list[dict]) -> int:
        """Insert alerts into keyword_alerts table."""
        count = 0
        for a in alerts:
            alert = KeywordAlert(
                workspace_id=workspace_id,
                keyword=a["keyword"],
                tracked_keyword_id=a.get("tracked_keyword_id"),
                alert_type=a["alert_type"],
                severity=a["severity"],
                old_value=a.get("old_value"),
                new_value=a.get("new_value"),
                change_value=a.get("change_value"),
                change_pct=a.get("change_pct"),
                message=a["message"],
            )
            self.db.add(alert)
            count += 1

        try:
            self.db.commit()
        except Exception as e:
            self.db.rollback()
            logger.error("Failed to save keyword alerts: %s", e)
            count = 0

        return count

    async def _send_telegram_report(self, workspace_id: int, alerts: list[dict]):
        """Format and send Telegram notification."""
        try:
            from app.services import telegram_service

            workspace = self.db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not workspace or not workspace.telegram_bot_token:
                logger.info("Workspace %s has no Telegram config, skipping notification", workspace_id)
                return

            await telegram_service.notify_keyword_alerts(workspace, alerts)

        except Exception as e:
            logger.error("Failed to send keyword alert Telegram: %s", e)


# ── Module-level convenience function ────────────────────────────────

async def run_keyword_alert_check(workspace_id: int) -> list[dict]:
    """
    Convenience function for manual & Celery triggers.
    Falls back to DataForSEO live check if no TrackedKeyword/RankHistory exists.
    """
    db = SessionLocal()
    try:
        monitor = KeywordMonitor(db)

        # First try native rank-history based check
        tracked = (
            db.query(TrackedKeyword)
            .filter(
                TrackedKeyword.workspace_id == workspace_id,
                TrackedKeyword.is_active == True,
            )
            .all()
        )

        if tracked:
            return await monitor.run_daily_check(workspace_id)

        # ── FALLBACK: No tracked keywords → use DataForSEO live check ──
        logger.info("No tracked keywords for workspace %s — using DataForSEO live check", workspace_id)

        # Get workspace domain
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws or not ws.site_url:
            return []

        domain = ws.site_url.replace("https://", "").replace("http://", "").rstrip("/")

        # Collect keywords from existing alert history or GSC
        existing_keywords = set()
        existing_alerts = (
            db.query(KeywordAlert)
            .filter(KeywordAlert.workspace_id == workspace_id)
            .all()
        )
        for a in existing_alerts:
            existing_keywords.add(a.keyword)

        # If no existing keywords, try GSC
        if not existing_keywords:
            try:
                from app.services.gsc_service import gsc_service
                gsc_data = await gsc_service.get_keyword_data(workspace_id, days=30, limit=50)
                for item in gsc_data:
                    existing_keywords.add(item.get("keyword", ""))
            except Exception:
                pass

        if not existing_keywords:
            logger.info("No keywords to check for workspace %s", workspace_id)
            return []

        # Use DataForSEO to get live ranking data
        try:
            from app.services.dataforseo_service import dataforseo_service
            if not dataforseo_service._configured:
                logger.warning("DataForSEO not configured for live check")
                return []

            kw_list = list(existing_keywords)[:50]
            real_data = await dataforseo_service.get_full_keyword_analysis(
                kw_list, location_code=2704, language_code="vi"
            )

            alerts: list[dict] = []
            for item in real_data:
                kw = item["keyword"]
                vol = item.get("search_volume", 0) or 0
                kd = item.get("difficulty", 0) or 0
                cpc = item.get("cpc", 0) or 0

                # Generate info alerts with live data
                if vol > 0:
                    severity = "info"
                    if kd >= 70:
                        severity = "warning"
                        msg = f"⚠️ Từ khóa khó: \"{kw}\" — KD={kd}, Vol={vol:,}"
                    elif vol >= 1000:
                        severity = "success"
                        msg = f"💡 Cơ hội: \"{kw}\" — Vol={vol:,}, KD={kd}"
                    else:
                        msg = f"📊 \"{kw}\" — Vol={vol:,}, KD={kd}, CPC=${cpc:.2f}"

                    alerts.append({
                        "keyword": kw,
                        "alert_type": "keyword_analysis",
                        "severity": severity,
                        "old_value": None,
                        "new_value": vol,
                        "change_value": kd,
                        "change_pct": None,
                        "message": msg,
                    })

            if alerts:
                monitor._save_alerts(workspace_id, alerts)

            return alerts

        except Exception as e:
            logger.error("DataForSEO live check failed: %s", e)
            return []

    finally:
        db.close()
