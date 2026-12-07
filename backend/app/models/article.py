"""
GenSeo AI — Article Model  ★  Content Engine
================================================
Stores generated articles with full metadata,
images, SEO scores, scheduling, and WP publish status.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean, Column, DateTime, Float, Index,
    Integer, JSON, String, Text, ForeignKey,
)
from sqlalchemy.orm import relationship

from app.models.database import Base


class Article(Base):
    """Content Engine article — draft → scheduled → published."""

    __tablename__ = "articles"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    # Link to Content Planner item (bi-directional sync)
    planner_item_id = Column(Integer, ForeignKey("cp_items.id", ondelete="SET NULL"), nullable=True)

    # ── Content ───────────────────────────────────────────────────────
    title = Column(String(500), nullable=False, default="")
    primary_keyword = Column(String(255), nullable=False, default="")
    content_html = Column(Text, default="")
    meta_title = Column(String(500), default="")
    meta_description = Column(String(500), default="")
    focus_keyword = Column(String(255), default="")
    schema_json = Column(Text, default="")
    schema_type = Column(String(80), default="")            # e.g. "BlogPosting+FAQPage+HowTo"
    schema_auto_generated = Column(Boolean, default=True)   # inject schema on publish
    schema_mode = Column(String(30), default="auto_safe")   # disabled|auto_safe|custom_append_only|custom_override
    schema_meta_sync = Column(String(20), default="")       # last publish: ""|success|warning (meta method only)

    # ── SEO Scores ────────────────────────────────────────────────────
    eeat_score = Column(Float, default=0)
    originality_score = Column(Float, default=0)
    readability_score = Column(Float, default=0)
    word_count = Column(Integer, default=0)

    # ── NLP Content Score (v2.0 — Topic Coverage + LSI) ───────────────
    nlp_score_total = Column(Integer, nullable=True)
    nlp_score_grade = Column(String(5), nullable=True)
    nlp_score_breakdown = Column(JSON, nullable=True)
    nlp_topic_coverage = Column(JSON, nullable=True)
    nlp_lsi_coverage = Column(JSON, nullable=True)
    nlp_scored_at = Column(DateTime(timezone=True), nullable=True)

    # ── Images ────────────────────────────────────────────────────────
    images_json = Column(Text, default="[]")  # JSON list of image specs

    # ── Status Flow ───────────────────────────────────────────────────
    # draft → scheduled → publishing → published → failed
    status = Column(String(20), default="draft", nullable=False)

    # ── WordPress ─────────────────────────────────────────────────────
    wp_post_id = Column(Integer, nullable=True)
    wp_post_url = Column(String(500), nullable=True)
    wp_featured_media_id = Column(Integer, nullable=True)

    # ── matbao.net News (Tin tức) — id/link of the published News row ──
    news_post_id = Column(Integer, nullable=True)   # MB_TinTuc.id → upsert key for re-publish
    news_post_url = Column(String(500), nullable=True)

    # ── Headless CMS — id/link of the published row (Mongo ObjectId, so String)
    cms_post_id = Column(String(64), nullable=True)   # re-publish updates this row
    cms_post_url = Column(String(500), nullable=True)

    # ── Scheduling ────────────────────────────────────────────────────
    scheduled_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)
    celery_task_id = Column(String(100), nullable=True)

    # ── Metadata ──────────────────────────────────────────────────────
    search_intent = Column(String(50), default="")
    target_audience = Column(String(255), default="")
    tone = Column(String(50), default="")
    error_message = Column(Text, nullable=True)

    # ── Timestamps ────────────────────────────────────────────────────
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False,
    )
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # ── Indexes ───────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_articles_ws_status", "workspace_id", "status"),
        Index("ix_articles_ws_scheduled", "workspace_id", "scheduled_at"),
        Index("ix_articles_scheduled_at", "scheduled_at"),
    )

    def to_dict(self) -> dict:
        """Serialize for API response (exclude heavy fields)."""
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "planner_item_id": self.planner_item_id,
            "title": self.title,
            "primary_keyword": self.primary_keyword,
            "meta_title": self.meta_title,
            "meta_description": self.meta_description,
            "eeat_score": self.eeat_score,
            "originality_score": self.originality_score,
            "readability_score": self.readability_score,
            "word_count": self.word_count,
            "status": self.status,
            "wp_post_id": self.wp_post_id,
            "wp_post_url": self.wp_post_url,
            "cms_post_id": self.cms_post_id,
            "cms_post_url": self.cms_post_url,
            "schema_meta_sync": self.schema_meta_sync or "",
            "search_intent": self.search_intent,
            "tone": self.tone,
            # Append 'Z' to mark UTC — without it browsers treat bare ISO strings as LOCAL time
            "scheduled_at": (self.scheduled_at.isoformat() + "Z") if self.scheduled_at else None,
            "published_at": (self.published_at.isoformat() + "Z") if self.published_at else None,
            "created_at": (self.created_at.isoformat() + "Z") if self.created_at else None,
            "updated_at": (self.updated_at.isoformat() + "Z") if self.updated_at else None,
            "error_message": self.error_message,
        }

    def to_full_dict(self) -> dict:
        """Full serialization including content + images (for edit/detail)."""
        d = self.to_dict()
        d["content_html"] = self.content_html
        d["images_json"] = self.images_json
        d["focus_keyword"] = self.focus_keyword
        d["schema_json"] = self.schema_json
        d["target_audience"] = self.target_audience
        return d


class SerpScoreHistory(Base):
    """Tracks SERP/EEAT score progression over time."""
    __tablename__ = "serp_score_history"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(String(36), ForeignKey("articles.id", ondelete="CASCADE"), nullable=False)
    score = Column(Float, nullable=False)
    grade = Column(String(5), nullable=True)
    breakdown_json = Column(JSON, nullable=True)
    checked_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "article_id": self.article_id,
            "score": self.score,
            "grade": self.grade,
            "breakdown_json": self.breakdown_json,
            "checked_at": (self.checked_at.isoformat() + "Z") if self.checked_at else None,
        }

