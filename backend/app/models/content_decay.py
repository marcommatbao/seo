"""
GenSeo AI — Content Decay Model  ★  v1.0
============================================
Tracks pages with declining organic performance
detected through GSC 90-day trend analysis.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Column, DateTime, Float, Integer, String, Text, Boolean,
)
from app.models.database import Base


class ContentDecay(Base):
    """A single content-decay detection record."""

    __tablename__ = "content_decay"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    page_url = Column(String(2048), nullable=False)
    page_title = Column(String(500), nullable=True)

    # ── 90-day Trend Metrics ──
    # Period 1 = oldest 30 days, Period 3 = newest 30 days
    clicks_p1 = Column(Integer, default=0, comment="Clicks in oldest 30 days")
    clicks_p2 = Column(Integer, default=0, comment="Clicks in middle 30 days")
    clicks_p3 = Column(Integer, default=0, comment="Clicks in newest 30 days")

    impressions_p1 = Column(Integer, default=0)
    impressions_p2 = Column(Integer, default=0)
    impressions_p3 = Column(Integer, default=0)

    avg_position_p1 = Column(Float, default=0.0)
    avg_position_p3 = Column(Float, default=0.0)

    avg_ctr_p1 = Column(Float, default=0.0)
    avg_ctr_p3 = Column(Float, default=0.0)

    # ── Decay Analysis ──
    clicks_trend_pct = Column(Float, default=0.0, comment="% change P1→P3")
    impressions_trend_pct = Column(Float, default=0.0)
    decay_score = Column(Float, default=0.0, comment="0-100, higher = worse decay")
    severity = Column(String(20), default="moderate", comment="critical|warning|moderate|healthy")
    diagnosis = Column(Text, nullable=True, comment="Human-readable diagnosis")
    top_keyword = Column(String(500), nullable=True)

    # ── Status ──
    status = Column(String(20), default="needs_review", comment="needs_review|rewriting|refreshed|ignored")
    is_resolved = Column(Boolean, default=False)

    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    resolved_at = Column(DateTime, nullable=True)

    # ── Post-Optimize Tracking ──
    recovery_status = Column(String(20), default="pending", comment="pending|tracking|success|failed")
    recovery_data = Column(Text, nullable=True, comment="JSON holding post-refresh metrics")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "page_url": self.page_url,
            "page_title": self.page_title,
            "clicks_p1": self.clicks_p1,
            "clicks_p2": self.clicks_p2,
            "clicks_p3": self.clicks_p3,
            "impressions_p1": self.impressions_p1,
            "impressions_p2": self.impressions_p2,
            "impressions_p3": self.impressions_p3,
            "avg_position_p1": self.avg_position_p1,
            "avg_position_p3": self.avg_position_p3,
            "avg_ctr_p1": self.avg_ctr_p1,
            "avg_ctr_p3": self.avg_ctr_p3,
            "clicks_trend_pct": self.clicks_trend_pct,
            "impressions_trend_pct": self.impressions_trend_pct,
            "decay_score": self.decay_score,
            "severity": self.severity,
            "diagnosis": self.diagnosis,
            "top_keyword": self.top_keyword,
            "status": self.status,
            "is_resolved": self.is_resolved,
            "detected_at": self.detected_at.isoformat() if self.detected_at else None,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "recovery_status": self.recovery_status,
            "recovery_data": self.recovery_data,
        }
