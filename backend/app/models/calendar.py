"""
GenSeo AI — Calendar Models  ★  Module 6 v5.0
================================================
SQLAlchemy models for Content Calendar entries and publish logs.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey,
    Integer, String, Text, JSON,
)
from app.models.database import Base


class CalendarEntry(Base):
    """Một bài viết trong lịch đăng bài tháng."""

    __tablename__ = "calendar_entries"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)

    # ── Content Info ──────────────────────────────────────────────────
    title = Column(String(500), nullable=False)
    keyword = Column(String(255), nullable=False)
    cluster_id = Column(Integer, nullable=True, comment="Cluster ID từ Module 5")
    cluster_name = Column(String(255), nullable=True)
    content_type = Column(String(50), default="thong_tin", comment="guide_101/thong_tin/...")
    is_pillar = Column(Boolean, default=False)
    word_count_target = Column(Integer, default=1500)

    # ── Schedule ──────────────────────────────────────────────────────
    scheduled_date = Column(DateTime, nullable=False, comment="Ngày giờ đăng bài")
    month = Column(String(7), nullable=False, comment="YYYY-MM for filtering")

    # ── Status ────────────────────────────────────────────────────────
    # draft → generating → generated → approved → publishing → published → error
    status = Column(String(30), default="draft", index=True)

    # ── Generated Content ─────────────────────────────────────────────
    content_html = Column(Text, nullable=True, comment="HTML nội dung bài viết")
    meta_title = Column(String(255), nullable=True)
    meta_description = Column(Text, nullable=True)
    focus_keyword = Column(String(255), nullable=True)
    schema_jsonld = Column(Text, nullable=True)
    rank_math_meta = Column(JSON, nullable=True, comment="Full Rank Math meta fields")

    # ── Images ────────────────────────────────────────────────────────
    featured_image_url = Column(String(500), nullable=True)
    featured_image_wp_id = Column(Integer, nullable=True)
    in_content_images = Column(JSON, nullable=True, comment="[{url, alt, wp_id, position}]")

    # ── Internal Links ────────────────────────────────────────────────
    internal_links = Column(JSON, nullable=True, comment="[{anchor, target_url, position}]")

    # ── SEO Score ─────────────────────────────────────────────────────
    seo_score = Column(Integer, nullable=True)
    eeat_score = Column(Integer, nullable=True)
    readability_score = Column(Integer, nullable=True)

    # ── Publishing ────────────────────────────────────────────────────
    wp_post_id = Column(Integer, nullable=True, comment="WordPress post ID after publish")
    wp_post_url = Column(String(500), nullable=True)
    published_at = Column(DateTime, nullable=True)

    # ── Error Handling ────────────────────────────────────────────────
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)

    # ── Timestamps ────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self) -> str:
        return f"<CalendarEntry {self.id}: {self.title} ({self.status})>"


class PublishLog(Base):
    """Log mỗi lần publish/retry."""

    __tablename__ = "publish_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    entry_id = Column(Integer, ForeignKey("calendar_entries.id"), nullable=False, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    action = Column(String(50), nullable=False, comment="publish/retry/index_submit/index_check")
    success = Column(Boolean, default=False)
    wp_post_id = Column(Integer, nullable=True)
    wp_post_url = Column(String(500), nullable=True)

    # Index tracking
    index_submitted = Column(Boolean, default=False)
    index_status = Column(String(30), nullable=True, comment="submitted/indexed/not_indexed")
    index_checked_at = Column(DateTime, nullable=True)

    # Error
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self) -> str:
        return f"<PublishLog {self.id}: entry={self.entry_id} action={self.action}>"
