"""
GenSeo AI — Backlink Models  ★  Module 7 v6.0
=================================================
SQLAlchemy models for Backlink Monitor.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text
from app.models.database import Base


class BacklinkProfile(Base):
    """Snapshot hồ sơ backlink của 1 site — cập nhật weekly."""
    __tablename__ = "backlink_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    total_backlinks = Column(Integer, default=0)
    referring_domains = Column(Integer, default=0)
    new_links_7d = Column(Integer, default=0)
    lost_links_7d = Column(Integer, default=0)

    dofollow_pct = Column(Float, default=0.0)
    nofollow_pct = Column(Float, default=0.0)

    # DR distribution
    dr_0_20_pct = Column(Float, default=0)
    dr_21_50_pct = Column(Float, default=0)
    dr_51_80_pct = Column(Float, default=0)
    dr_81_plus_pct = Column(Float, default=0)

    # Anchor distribution
    anchor_branded_pct = Column(Float, default=0)
    anchor_naked_url_pct = Column(Float, default=0)
    anchor_generic_pct = Column(Float, default=0)

    # Health score
    health_score = Column(Integer, default=0)
    link_diversity_score = Column(Integer, default=0)
    anchor_score = Column(Integer, default=0)
    dr_quality_score = Column(Integer, default=0)
    ratio_score = Column(Integer, default=0)

    scanned_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    next_scan_at = Column(DateTime, nullable=True)


class BacklinkEntry(Base):
    """Individual backlink record — new or lost."""
    __tablename__ = "backlink_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    source_url = Column(String(1000), nullable=False)
    source_domain = Column(String(255), nullable=False)
    target_url = Column(String(1000), nullable=False)
    anchor_text = Column(String(500), nullable=True)

    domain_rating = Column(Integer, default=0)
    link_type = Column(String(20), default="dofollow")  # dofollow | nofollow
    entry_type = Column(String(20), default="existing")  # new | lost | existing

    # Lost link info
    lost_reason = Column(String(50), nullable=True)  # page_deleted | link_removed | redirect | noindex

    # AI analysis
    # Thang điểm chữ A/B/C/D — đúng vocabulary Gemini trả về trong
    # ai_score_backlink() ("grade": "A|B|C|D") và cùng hệ với các module khác
    # (content_scoring, audit, articles.nlp_score_grade đều dùng A+/A/B/C/D/F).
    # Comment cũ mô tả một thang điểm khác hẳn, chưa bao giờ được writer ghi
    # vào cột này — frontend đọc theo thang ma đó nên ô Quality luôn ra "—".
    ai_quality_label = Column(String(50), nullable=True)  # A | B | C | D
    ai_analysis = Column(Text, nullable=True)
    # True = nhận xét của Gemini thật; False = chỉ suy ra từ Domain Rating
    # (chưa gọi AI cho link này, hoặc gọi mà AI lỗi). Cùng kiểu cờ tự khai như
    # ai_visibility_snapshots.enrichment_carried_forward — để UI dán nhãn đúng
    # chứ không trình bày heuristic như thể là đánh giá AI.
    ai_scored = Column(Boolean, default=False)

    first_seen = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_seen = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    lost_at = Column(DateTime, nullable=True)


class ToxicLink(Base):
    """Detected toxic/spam backlinks."""
    __tablename__ = "toxic_links"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    source_url = Column(String(1000), nullable=False)
    source_domain = Column(String(255), nullable=False)
    target_url = Column(String(1000), nullable=False)

    domain_rating = Column(Integer, default=0)
    spam_score = Column(Integer, default=0)
    toxic_reason = Column(String(255), nullable=True)
    disavow_recommended = Column(Boolean, default=False)

    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
