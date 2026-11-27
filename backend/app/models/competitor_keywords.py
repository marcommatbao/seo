"""
GenSeo AI — Competitor Keyword Snapshot Model
==============================================
Lưu snapshot keyword organic của đối thủ mỗi lần scan.
So sánh giữa các lần scan → phát hiện keyword mới/mất/tăng/giảm.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column, DateTime, Float, Integer, String, Text, JSON,
)

from app.models.database import Base


class CompetitorKeywordSnapshot(Base):
    """Snapshot keyword organic của 1 đối thủ tại 1 thời điểm."""
    __tablename__ = "competitor_keyword_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    scan_id = Column(String(64), nullable=False, index=True)  # UUID grouping 1 scan session

    competitor_domain = Column(String(255), nullable=False, index=True)
    keyword = Column(String(500), nullable=False)
    position = Column(Integer, nullable=False)
    search_volume = Column(Integer, default=0)
    etv = Column(Float, default=0.0)  # Estimated Traffic Volume
    url = Column(Text, default="")
    keyword_difficulty = Column(Float, nullable=True)
    cpc = Column(Float, nullable=True)
    competition = Column(Float, nullable=True)
    competition_level = Column(String(20), nullable=True)
    search_intent = Column(String(50), nullable=True)
    serp_features = Column(JSON, default=list)

    scanned_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), index=True
    )


class CompetitorAdsSnapshot(Base):
    """Snapshot keyword quảng cáo (Google Ads) của 1 đối thủ tại 1 thời điểm."""
    __tablename__ = "competitor_ads_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    scan_id = Column(String(64), nullable=False, index=True)

    competitor_domain = Column(String(255), nullable=False, index=True)
    keyword = Column(String(500), nullable=False)
    ad_position = Column(Integer, nullable=False)
    search_volume = Column(Integer, default=0)
    cpc = Column(Float, nullable=True)
    search_intent = Column(String(50), nullable=True)
    
    # Ad Copy data
    title = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    landing_url = Column(Text, nullable=True)

    scanned_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), index=True
    )
