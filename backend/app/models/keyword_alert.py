"""
GenSeo AI — Keyword Alert Model  ★  Keyword Monitor
======================================================
Stores keyword ranking change alerts detected by daily monitor.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Index
from app.models.database import Base


class KeywordAlert(Base):
    """Alert khi từ khóa có biến động đáng kể."""

    __tablename__ = "keyword_alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    # ── Keyword Info ──────────────────────────────────────────────────
    keyword = Column(String(500), nullable=False)
    tracked_keyword_id = Column(Integer, nullable=True)

    # ── Alert Classification ──────────────────────────────────────────
    alert_type = Column(
        String(50), nullable=False,
        comment="position_drop | position_gain | ctr_drop | impression_drop | new_ranking | lost_ranking",
    )
    severity = Column(
        String(20), nullable=False, default="info",
        comment="critical | warning | success | info",
    )

    # ── Change Data ───────────────────────────────────────────────────
    old_value = Column(Float, nullable=True, comment="Previous value (position, CTR, etc.)")
    new_value = Column(Float, nullable=True, comment="Current value")
    change_value = Column(Float, nullable=True, comment="Delta (negative = drop)")
    change_pct = Column(Float, nullable=True, comment="Percentage change")

    # ── Display ───────────────────────────────────────────────────────
    message = Column(String(500), nullable=False, default="")

    # ── State ─────────────────────────────────────────────────────────
    is_read = Column(Boolean, default=False, nullable=False)

    # ── Timestamps ────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_kw_alerts_ws_created", "workspace_id", "created_at"),
        Index("ix_kw_alerts_ws_severity", "workspace_id", "severity"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "keyword": self.keyword,
            "tracked_keyword_id": self.tracked_keyword_id,
            "alert_type": self.alert_type,
            "severity": self.severity,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "change_value": self.change_value,
            "change_pct": self.change_pct,
            "message": self.message,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
