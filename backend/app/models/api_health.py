"""
GenSeo AI — API Health Check Model  ★  v1.0
==============================================
Persisted history of third-party API connectivity/quota checks. Written by
the daily 08:30 ICT `auto_check_quotas` APScheduler job (see
app/services/quota_tracker_service.py + app/services/audit_scheduler.py),
read by GET /api/v1/health/quota-history for the Health Monitor dashboard's
proactive "API quota/connectivity" section.

One row per (service, run) — NOT upserted — so we keep a real history and
can diff "current run" vs "this service's own previous run" to detect
OK → NOT-OK transitions without alert-spam. Old rows are pruned by the same
job (30-day retention, see quota_tracker_service.RETENTION_DAYS).
"""

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Index

from app.models.database import Base


class ApiHealthCheck(Base):
    __tablename__ = "api_health_checks"

    id = Column(Integer, primary_key=True, index=True)

    service = Column(String(100), nullable=False, index=True)
    checked_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    configured = Column(Boolean, default=False, nullable=False)
    connected = Column(Boolean, default=False, nullable=False)
    message = Column(String(1000), nullable=True)
    detail = Column(String(1000), nullable=True)

    __table_args__ = (
        Index("ix_api_health_service_checked", "service", "checked_at"),
    )
