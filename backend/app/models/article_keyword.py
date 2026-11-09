"""
GenSeo AI — Article ↔ Keyword link
==================================
Closes the Publish → Track loop: links a published Article to a TrackedKeyword
so health/decay/rank can be computed per-article instead of fuzzy URL matching.

NOTE: articles.id is a String(36) UUID — article_id MUST be String(36), not
Integer (a common spec error). keyword_id → tracked_keywords.id (Integer).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint,
)

from app.models.database import Base


class ArticleKeyword(Base):
    __tablename__ = "article_keywords"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # articles.id is a UUID String(36) — match the type exactly.
    article_id = Column(String(36), ForeignKey("articles.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    keyword_id = Column(Integer, ForeignKey("tracked_keywords.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    is_primary = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        UniqueConstraint("article_id", "keyword_id", name="uq_article_keyword"),
        Index("idx_article_keywords_workspace", "workspace_id"),
    )
