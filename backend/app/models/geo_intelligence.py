"""
GenSeo AI — GEO Intelligence Models  ★  Module 11E (AIO Tấn Công)
==================================================================
11E: AIO Citation Discovery + Competitor Analysis + Gemini GEO Insights

Tables:
  geo_analyses   — one analysis per keyword (orchestration record)
  geo_citations  — competitor URLs cited in AI Overview + scraped content
"""

from __future__ import annotations

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean,
    DateTime, ForeignKey, JSON, func,
)
from app.models.database import Base


class GEOAnalysis(Base):
    """AIO Intelligence — orchestration record for one keyword analysis."""
    __tablename__ = "geo_analyses"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    keyword = Column(String(500), nullable=False)
    location_code = Column(Integer, default=2704)   # 2704 = Vietnam
    language_code = Column(String(10), default="vi")

    # Pipeline status
    status = Column(String(30), default="pending")  # pending|running|completed|failed

    # DataForSEO result
    has_ai_overview = Column(Boolean, default=False)
    citation_count = Column(Integer, default=0)
    serp_features = Column(JSON)                    # raw list of SERP features
    aio_text = Column(Text, nullable=True)   # Raw Google AI Overview text

    # Gemini AI analysis output
    search_intent_analysis = Column(Text)           # string: AI hiểu intent này là gì
    common_entities = Column(JSON)                  # list[str]: 5-7 entities lặp lại
    content_structure = Column(Text)                # string: điểm chung về cấu trúc
    information_gap = Column(Text)                  # string: khoảng trống thông tin
    actionable_advice = Column(JSON)                # list[str]: 3 bước cụ thể

    # AI provider used
    ai_provider = Column(String(50), default="gemini")   # gemini|perplexity

    error_message = Column(Text)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime)


class GEOCitation(Base):
    """One competitor URL cited in AI Overview for a GEOAnalysis."""
    __tablename__ = "geo_citations"

    id = Column(Integer, primary_key=True, index=True)
    analysis_id = Column(Integer, ForeignKey("geo_analyses.id"), nullable=False)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    domain = Column(String(500))
    url = Column(String(2000))
    citation_position = Column(Integer, default=0)  # 1-based position in AIO

    # Scraped content
    page_title = Column(String(500))
    content_text = Column(Text)                     # cleaned body text
    headings = Column(JSON)                         # list[{tag, text}]
    has_tables = Column(Boolean, default=False)
    has_lists = Column(Boolean, default=False)
    word_count = Column(Integer, default=0)
    scrape_status = Column(String(20), default="pending")  # pending|done|failed
    scrape_error = Column(Text)

    created_at = Column(DateTime, server_default=func.now())


class GEOOptimizeResult(Base):
    """Compare target article vs competitor citations — gap analysis."""
    __tablename__ = "geo_optimize_results"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    analysis_id = Column(Integer, ForeignKey("geo_analyses.id"), nullable=True)

    keyword = Column(String(500), nullable=False)
    target_url = Column(String(2000), nullable=True)
    article_id = Column(String(36), nullable=True)

    gap_checklist = Column(JSON)
    improvement_plan = Column(Text)
    missing_entities = Column(JSON)
    missing_h2_topics = Column(JSON)
    schema_suggestions = Column(JSON)
    faq_suggestions = Column(JSON)

    status = Column(String(20), default="pending")
    error_message = Column(Text)

    created_at = Column(DateTime, server_default=func.now())
    completed_at = Column(DateTime)
