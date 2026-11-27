"""
GenSeo AI — Rank Tracker Models  ★  Module 8 v6.0
=====================================================
SQLAlchemy models for SERP Rank Tracking.
"""

from __future__ import annotations

from datetime import datetime, timezone
import enum

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, JSON, Enum
from app.models.database import Base


class TrackedKeyword(Base):
    """Keyword cần theo dõi ranking hàng ngày."""
    __tablename__ = "tracked_keywords"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    site = Column(String(255), nullable=True)

    keyword = Column(String(500), nullable=False)
    cluster_id = Column(Integer, nullable=True)
    cluster_name = Column(String(255), nullable=True)
    is_pillar = Column(Boolean, default=False)
    tags = Column(JSON, nullable=True)

    # Current rank
    current_position = Column(Integer, nullable=True)
    previous_position = Column(Integer, nullable=True)
    best_position = Column(Integer, nullable=True)
    change_7d = Column(Integer, default=0)
    change_30d = Column(Integer, default=0)

    # Search volume
    # Search volume & metrics
    search_volume = Column(Integer, default=0)
    competition = Column(String(20), nullable=True)   # LOW / MEDIUM / HIGH
    cpc = Column(Float, nullable=True)                # Cost per click
    keyword_difficulty = Column(Integer, nullable=True)  # KD 0-100
    search_intent = Column(String(20), nullable=True)    # informational/commercial/navigational/transactional
    search_location = Column(String(50), default="Vietnam")
    device = Column(String(20), default="desktop")
    volume_updated_at = Column(DateTime, nullable=True)

    # Ranking URL & Cannibalization
    ranking_url = Column(String(1000), nullable=True)
    is_cannibalized = Column(Boolean, default=False)
    cannibalized_urls = Column(JSON, nullable=True)

    # SERP features
    has_featured_snippet = Column(Boolean, default=False)
    featured_snippet_owner = Column(String(255), nullable=True)
    has_paa = Column(Boolean, default=False)
    paa_count = Column(Integer, default=0)
    has_image_pack = Column(Boolean, default=False)
    serp_features = Column(JSON, nullable=True)
    domain_featured = Column(Boolean, default=False)

    is_active = Column(Boolean, default=True)
    last_checked = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class RankHistory(Base):
    """Daily rank history entry."""
    __tablename__ = "rank_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tracked_keyword_id = Column(Integer, nullable=False, index=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    keyword = Column(String(500), nullable=False)
    position = Column(Integer, nullable=True)
    ranking_url = Column(String(1000), nullable=True)
    device = Column(String(20), default="desktop")

    # SERP features snapshot
    serp_features = Column(JSON, nullable=True)
    top_100 = Column(JSON, nullable=True)

    checked_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class RankingAnnotation(Base):
    """Note/Annotation (VD: Đổi title, Thêm backlink) hiển thị trên Trend Sparkline."""
    __tablename__ = "ranking_annotations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    site = Column(String(255), nullable=False)
    
    # Nếu Null -> Note chung áp dụng tất cả keywords của site
    keyword = Column(String(500), nullable=True)

    annotation_date = Column(DateTime, nullable=False)
    description = Column(Text, nullable=False)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class CompetitorRank(Base):
    """Competitor ranking data per keyword."""
    __tablename__ = "competitor_ranks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tracked_keyword_id = Column(Integer, nullable=False, index=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    competitor_domain = Column(String(255), nullable=False)
    keyword = Column(String(500), nullable=False)
    position = Column(Integer, nullable=True)
    ranking_url = Column(String(1000), nullable=True)

    checked_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class CheckFrequency(enum.Enum):
    daily = "daily"
    weekly = "weekly"
    smart = "smart"

class RankCheckSchedule(Base):
    """Lịch trình check rank cho một site cụ thể."""
    __tablename__ = "rank_check_schedules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    site = Column(String(255), nullable=False)
    frequency = Column(Enum(CheckFrequency), default=CheckFrequency.smart)
    is_active = Column(Boolean, default=True)
    last_run = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class RankAlert(Base):
    """Cảnh báo rớt / tăng hạng đột biến."""
    __tablename__ = "rank_alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    site = Column(String(255), nullable=False)
    keyword = Column(String(500), nullable=False)
    
    alert_type = Column(String(50), nullable=False) # lost_ranking, new_ranking, rank_drop, entered_top3...
    severity = Column(String(20), default="info")   # info, medium, high
    message = Column(Text, nullable=False)
    
    prev_position = Column(Integer, nullable=True)
    new_position = Column(Integer, nullable=True)
    
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
