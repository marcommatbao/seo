"""
GenSeo AI — ROI Intelligence Models  ★  Module 9 v6.0
=======================================================
SQLAlchemy models for GA4 ROI tracking.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, Integer, String, Text
from app.models.database import Base


class TrafficSnapshot(Base):
    """Monthly organic traffic snapshot from GA4."""
    __tablename__ = "traffic_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    period = Column(String(20), nullable=False, comment="YYYY-MM")
    sessions = Column(Integer, default=0)
    users = Column(Integer, default=0)
    pageviews = Column(Integer, default=0)
    avg_session_duration = Column(Float, default=0.0)
    bounce_rate = Column(Float, default=0.0)

    # MoM changes
    sessions_mom_pct = Column(Float, default=0.0)
    users_mom_pct = Column(Float, default=0.0)

    # Conversions
    total_conversions = Column(Integer, default=0)
    conversion_rate = Column(Float, default=0.0)
    total_revenue = Column(Float, default=0.0)
    revenue_mom_pct = Column(Float, default=0.0)

    captured_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ContentROI(Base):
    """Per-article ROI data from GA4."""
    __tablename__ = "content_roi"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    url_path = Column(String(1000), nullable=False)
    page_title = Column(String(500), nullable=True)
    calendar_entry_id = Column(Integer, nullable=True, comment="Link to CalendarEntry")

    # GA4 metrics (30-day window)
    sessions_30d = Column(Integer, default=0)
    users_30d = Column(Integer, default=0)
    avg_time_on_page = Column(Float, default=0.0, comment="Seconds")
    scroll_depth_pct = Column(Float, default=0.0)
    conversions_30d = Column(Integer, default=0)
    revenue_30d = Column(Float, default=0.0)

    # SEO correlation (cross-module data)
    seo_score = Column(Integer, nullable=True)
    current_rank = Column(Integer, nullable=True)
    backlinks_count = Column(Integer, default=0)

    # Content ROI Score
    traffic_score = Column(Integer, default=0, comment="/25")
    engagement_score = Column(Integer, default=0, comment="/25")
    conversion_score = Column(Integer, default=0, comment="/25")
    revenue_score = Column(Integer, default=0, comment="/25")
    roi_score = Column(Integer, default=0, comment="/100")

    roi_label = Column(String(50), default="average", comment="top_performer | good | average | underperforming")

    last_updated = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ClusterROI(Base):
    """Per-cluster aggregated ROI data."""
    __tablename__ = "cluster_roi"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    cluster_name = Column(String(255), nullable=False)

    total_sessions = Column(Integer, default=0)
    total_conversions = Column(Integer, default=0)
    conversion_rate = Column(Float, default=0.0)
    total_revenue = Column(Float, default=0.0)
    avg_seo_score = Column(Integer, default=0)
    article_count = Column(Integer, default=0)

    period = Column(String(20), nullable=False, comment="YYYY-MM")
    last_updated = Column(DateTime, default=lambda: datetime.now(timezone.utc))
