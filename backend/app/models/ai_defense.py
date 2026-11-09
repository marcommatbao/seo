"""
GenSeo AI — AI Overview Defense Models  ★  Module 11
======================================================
11A: Impact Detector  |  11B: Citation Optimizer
11C: Zero-Click Strategy  |  11D: Entity Authority
"""

from __future__ import annotations

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean,
    DateTime, ForeignKey, JSON, func,
)
from app.models.database import Base


# ═══════════════════════════════════════════════════════════════
# 11A — AI Overview Impact Detector
# ═══════════════════════════════════════════════════════════════

class AIOverviewImpact(Base):
    """Track keywords affected by AI Overviews (CTR drop detection)."""
    __tablename__ = "ai_overview_impacts"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    keyword = Column(String(500), nullable=False)
    url = Column(String(1000))
    # GSC data comparison (previous period vs current)
    impressions_current = Column(Integer, default=0)
    impressions_previous = Column(Integer, default=0)
    clicks_current = Column(Integer, default=0)
    clicks_previous = Column(Integer, default=0)
    ctr_current = Column(Float, default=0.0)          # %
    ctr_previous = Column(Float, default=0.0)          # %
    ctr_drop_pct = Column(Float, default=0.0)           # negative = drop
    position_current = Column(Float)
    position_previous = Column(Float)
    # AI Overview detection
    has_ai_overview = Column(Boolean, default=False)
    ai_overview_source_count = Column(Integer, default=0)
    is_brand_cited = Column(Boolean, default=False)
    ai_overview_references = Column(JSON)               # list of domains/urls cited in AI Overview
    data_source = Column(String(50), default="gemini_estimate") # dataforseo or gemini_estimate
    # Traffic lost estimate
    traffic_lost_estimate = Column(Integer, default=0)  # estimated clicks lost per month
    revenue_impact_estimate = Column(Float, default=0.0)
    severity = Column(String(20), default="low")        # low, medium, high, critical
    # Metadata
    analyzed_at = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 11B — AI Citation Optimizer
# ═══════════════════════════════════════════════════════════════

class CitationOptimization(Base):
    """Per-URL optimization checklist to get cited in AI Overviews."""
    __tablename__ = "citation_optimizations"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    url = Column(String(1000), nullable=False)
    keyword = Column(String(500))
    page_title = Column(String(500))
    # Checklist scores (0-100)
    has_direct_answer = Column(Boolean, default=False)     # 40-60 word answer in first paragraph
    has_faq_schema = Column(Boolean, default=False)
    has_definition_box = Column(Boolean, default=False)     # "What is X" H2/H3 + concise answer
    has_authoritative_sources = Column(Boolean, default=False)  # cite reputable sources
    has_eeat_signals = Column(Boolean, default=False)       # author bio, credentials, experience
    has_table_data = Column(Boolean, default=False)         # structured data/tables
    has_list_format = Column(Boolean, default=False)        # numbered/bulleted lists
    has_recent_update = Column(Boolean, default=False)      # updated in last 90 days
    # Scores
    citation_readiness_score = Column(Float, default=0.0)   # 0-100 overall
    # Current AI Overview status
    currently_cited = Column(Boolean, default=False)
    cited_competitors = Column(JSON)                        # list of competitor URLs cited
    # Fix actions
    auto_fix_applied = Column(Boolean, default=False)
    fix_details = Column(JSON)                              # details of auto-fixes applied
    analyzed_at = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 11C — Zero-Click Strategy
# ═══════════════════════════════════════════════════════════════

class ZeroClickKeyword(Base):
    """Keywords classified by zero-click risk level."""
    __tablename__ = "zero_click_keywords"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    keyword = Column(String(500), nullable=False)
    search_volume = Column(Integer, default=0)
    current_position = Column(Float)
    intent_type = Column(String(30))          # informational, navigational, commercial, transactional
    # Zero-click analysis
    has_ai_overview = Column(Boolean, default=False)
    has_featured_snippet = Column(Boolean, default=False)
    has_knowledge_panel = Column(Boolean, default=False)
    has_paa = Column(Boolean, default=False)  # People Also Ask
    data_source = Column(String(50), default="gemini_estimate") # dataforseo or gemini_estimate
    # False = Gemini KHÔNG trả về ước tính cho keyword này (call lỗi / hết quota /
    # JSON thiếu keyword) → search_volume, zero_click_risk, estimated_ctr,
    # recommended_action, opportunity_score bên dưới là HẰNG SỐ mặc định, không
    # phải ước tính của AI. Mặc định True vì nhánh bình thường là gọi Gemini thật.
    # Cùng kiểu cờ tự khai với BacklinkEntry.ai_scored.
    ai_estimated = Column(Boolean, default=True)
    zero_click_risk = Column(String(20))      # low, medium, high, extreme
    estimated_ctr = Column(Float, default=0.0)
    # Strategy recommendation
    recommended_action = Column(String(30))   # keep, deprioritize, pivot, boost
    pivot_suggestion = Column(Text)           # alternative keyword suggestion
    cluster_name = Column(String(200))
    # Priority
    opportunity_score = Column(Float, default=0.0)  # 0-100, higher = more valuable
    analyzed_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 11D — Entity & Brand Authority Builder
# ═══════════════════════════════════════════════════════════════

class EntityAuthority(Base):
    """Track brand/entity mentions across AI platforms."""
    __tablename__ = "entity_authorities"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    entity_name = Column(String(300), nullable=False)      # Brand or person name
    entity_type = Column(String(50), default="Organization") # Organization, Person, Brand
    # Mention tracking
    gemini_mentions = Column(Integer, default=0)
    chatgpt_mentions = Column(Integer, default=0)
    perplexity_mentions = Column(Integer, default=0)
    ai_overview_mentions = Column(Integer, default=0)
    total_mentions = Column(Integer, default=0)
    mention_sentiment = Column(String(20), default="neutral")  # positive, neutral, negative
    # Authority signals
    has_about_page = Column(Boolean, default=False)
    has_author_bios = Column(Boolean, default=False)
    has_org_schema = Column(Boolean, default=False)
    has_person_schema = Column(Boolean, default=False)
    has_wikipedia_entry = Column(Boolean, default=False)
    has_knowledge_panel = Column(Boolean, default=False)
    authority_score = Column(Float, default=0.0)   # 0-100
    # Recommendations
    recommendations = Column(JSON)                  # list of improvement actions
    generated_schema = Column(Text)                 # Organization/Person JSON-LD
    last_checked_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
