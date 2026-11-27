"""
GenSeo AI — Internal Link Opportunity Model  ★  v2.0
=======================================================
Persists site-wide internal link suggestions found by
the automated keyword-based discovery engine.
v2.0: Added apply_note, wp_post_id, category_match for
      1-click apply + anti-spam + relevance tracking.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Column, DateTime, Float, Integer, String, Text, Boolean, Index,
)
from app.models.database import Base


class InternalLinkOpportunity(Base):
    """A single discovered internal-link opportunity."""

    __tablename__ = "internal_link_opportunities"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    # Target = the page we want to push (receives the link)
    target_url = Column(String(2048), nullable=False, comment="Page that needs more internal links")
    target_keyword = Column(String(500), nullable=True, comment="Top GSC keyword for target page")

    # Source = the page where the link will be inserted
    source_url = Column(String(2048), nullable=False, comment="Page that contains matching text")
    source_title = Column(String(500), nullable=True)
    wp_post_id = Column(Integer, nullable=True, comment="WordPress post ID of source page")
    # The headless CMS keys articles by a 24-char ObjectId, which will not fit
    # in wp_post_id. A row carries one or the other, never both.
    cms_post_id = Column(String(64), nullable=True, comment="CMS article _id of source page")
    source_slug = Column(String(300), nullable=True, comment="Slug of source page (CMS detail route is slug-keyed)")

    # Anchor & context
    anchor_text = Column(String(500), nullable=True, comment="Suggested anchor text")
    context_sentence = Column(Text, nullable=True, comment="The sentence where anchor was found")
    ai_rewrite = Column(Text, nullable=True, comment="AI-rewritten sentence with link")

    # Scoring & relevance
    relevance_score = Column(Float, default=0.0, comment="0.0-1.0 keyword relevance")
    category_match = Column(Boolean, default=True, comment="Source & target share same WP category")

    # Status
    status = Column(String(20), default="pending", comment="pending | approved | rejected | applied")
    approved_at = Column(DateTime, nullable=True)
    applied_at = Column(DateTime, nullable=True)
    apply_note = Column(Text, nullable=True, comment="Result note: success / spam-blocked / error")

    # Timestamps
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("ix_ilo_ws_status", "workspace_id", "status"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "target_url": self.target_url,
            "target_keyword": self.target_keyword,
            "source_url": self.source_url,
            "source_title": self.source_title,
            "wp_post_id": self.wp_post_id,
            "cms_post_id": self.cms_post_id,
            "anchor_text": self.anchor_text,
            "context_sentence": self.context_sentence,
            "ai_rewrite": self.ai_rewrite,
            "relevance_score": self.relevance_score,
            "category_match": self.category_match,
            "status": self.status,
            "apply_note": self.apply_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
