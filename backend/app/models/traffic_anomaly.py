"""
GenSeo AI — Traffic Anomaly Model  ★  v1.0
=============================================
SQLAlchemy model for persisting detected anomalies.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    Boolean,
    Index,
)
from app.models.database import Base


class TrafficAnomaly(Base):
    """Stores each detected traffic anomaly for a workspace."""

    __tablename__ = "traffic_anomalies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    # Anomaly target
    page_url = Column(String(2048), nullable=False)
    keyword = Column(String(500), nullable=True, comment="Primary keyword affected")

    # Metrics — current week (T-1 to T-7)
    clicks_current = Column(Integer, default=0)
    impressions_current = Column(Integer, default=0)
    ctr_current = Column(Float, default=0)
    position_current = Column(Float, default=0)

    # Metrics — previous week (T-8 to T-14)
    clicks_previous = Column(Integer, default=0)
    impressions_previous = Column(Integer, default=0)
    ctr_previous = Column(Float, default=0)
    position_previous = Column(Float, default=0)

    # Calculated deltas
    clicks_change_pct = Column(Float, default=0, comment="Negative = drop")
    impressions_change_pct = Column(Float, default=0)
    ctr_change_pct = Column(Float, default=0)
    position_change = Column(Float, default=0, comment="Positive = dropped rank")

    # Diagnosis (hard-data based, not AI)
    severity = Column(String(20), default="warning", comment="critical | warning | info | positive")
    diagnosis_code = Column(String(50), nullable=True, comment="rank_drop | trend_decline | ctr_loss | traffic_spike")
    diagnosis_reason = Column(String(500), nullable=True, comment="Human-readable reason from algorithm")

    # GA4 enrichment fields (optional, populated when GA4 is connected)
    sessions_current    = Column(Integer, nullable=True)
    sessions_previous   = Column(Integer, nullable=True)
    users_current       = Column(Integer, nullable=True)
    bounce_rate_current = Column(Float, nullable=True)
    bounce_rate_previous= Column(Float, nullable=True)
    sessions_change_pct = Column(Float, nullable=True)

    # AI summary (Gemini-generated text AFTER diagnosis)
    ai_summary = Column(Text, nullable=True, comment="AI-generated actionable summary")

    # Recurrence tracking
    recurrence_count = Column(Integer, default=0, comment="Number of previous weeks with anomaly on same page (last 28 days)")

    # Status
    is_resolved = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)

    # Timestamps
    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    period_start = Column(String(20), nullable=True, comment="YYYY-MM-DD start of current week")
    period_end = Column(String(20), nullable=True, comment="YYYY-MM-DD end of current week")

    __table_args__ = (
        Index("ix_anomaly_ws_severity", "workspace_id", "severity"),
        Index("ix_anomaly_ws_detected", "workspace_id", "detected_at"),
    )

    def __repr__(self) -> str:
        return f"<TrafficAnomaly {self.id}: {self.page_url[:60]} [{self.severity}]>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "page_url": self.page_url,
            "keyword": self.keyword,
            "clicks_current": self.clicks_current,
            "impressions_current": self.impressions_current,
            "ctr_current": self.ctr_current,
            "position_current": self.position_current,
            "clicks_previous": self.clicks_previous,
            "impressions_previous": self.impressions_previous,
            "ctr_previous": self.ctr_previous,
            "position_previous": self.position_previous,
            "clicks_change_pct": self.clicks_change_pct,
            "impressions_change_pct": self.impressions_change_pct,
            "ctr_change_pct": self.ctr_change_pct,
            "position_change": self.position_change,
            "severity": self.severity,
            "diagnosis_code": self.diagnosis_code,
            "diagnosis_reason": self.diagnosis_reason,
            "sessions_current": self.sessions_current,
            "sessions_previous": self.sessions_previous,
            "users_current": self.users_current,
            "bounce_rate_current": self.bounce_rate_current,
            "bounce_rate_previous": self.bounce_rate_previous,
            "sessions_change_pct": self.sessions_change_pct,
            "ai_summary": self.ai_summary,
            "recurrence_count": self.recurrence_count or 0,
            "is_resolved": self.is_resolved,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "detected_at": self.detected_at.isoformat() if self.detected_at else None,
            "period_start": self.period_start,
            "period_end": self.period_end,
        }
