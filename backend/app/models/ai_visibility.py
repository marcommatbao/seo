"""
GenSeo AI — AI Visibility Models
=================================
Database models for tracking brand visibility across AI platforms.
"""

from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, JSON, Text, ForeignKey
from sqlalchemy.sql import func
from app.models.database import Base


class AIVisibilitySnapshot(Base):
    """Daily snapshot of AI Visibility metrics."""
    __tablename__ = "ai_visibility_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    brand_name = Column(String(255), nullable=False)
    domain = Column(String(255))

    # Core metrics
    visibility_score = Column(Float, default=0.0)        # 0-100
    geo_score = Column(Float, default=0.0)               # 0-100, weighted multi-engine citation coverage (geo_engines.compute_geo_score)
    total_mentions = Column(Integer, default=0)
    total_citations = Column(Integer, default=0)
    cited_pages_count = Column(Integer, default=0)

    # Distribution by LLM
    openai_mentions = Column(Integer, default=0)
    openai_citations = Column(Integer, default=0)
    gemini_mentions = Column(Integer, default=0)
    gemini_citations = Column(Integer, default=0)
    perplexity_mentions = Column(Integer, default=0)      # Phase 2
    perplexity_citations = Column(Integer, default=0)     # Phase 2
    ai_overview_mentions = Column(Integer, default=0)
    ai_overview_citations = Column(Integer, default=0)

    # Mentions by Country (JSON: {"US": 5, "VN": 3, ...})
    mentions_by_country = Column(JSON)

    # Prompts scanned
    total_prompts_scanned = Column(Integer, default=0)

    # Phase 1 Features
    sentiment_overall = Column(String(50))               # positive, neutral, negative
    sentiment_score = Column(Float, nullable=True)       # -1.0 to 1.0; NULL = chưa đo
    brand_attributes = Column(JSON)                      # ["uy tín", "giá rẻ"]
    competitors_detected = Column(JSON)                  # [{"name": "X", "mentions": 5}]
    share_of_voice = Column(Float, default=0.0)          # % brand mentions vs competitors
    cited_pages_detail = Column(JSON)                    # [{"url": "/page", "count": 3}]

    # Enrichment provenance — a quick/partial scan (full_scan=false) skips the
    # 3 Gemini enrichment calls and carries sentiment/competitors/share_of_voice
    # forward from the last full scan. Persisted so the GET /overview read path
    # can show the same "not measured in this scan" label the POST /scan
    # response already carries (it used to be transient only).
    enrichment_carried_forward = Column(Boolean, default=False)   # True = values below are NOT from this scan
    enrichment_measured_at = Column(DateTime)                     # when those carried-forward values were actually measured

    scan_date = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())


class AIVisibilityResult(Base):
    """Per-prompt per-platform result."""
    __tablename__ = "ai_visibility_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("ai_visibility_snapshots.id"), nullable=False)
    workspace_id = Column(Integer, nullable=False, index=True)

    prompt = Column(Text, nullable=False)
    platform = Column(String(50), nullable=False)   # openai, gemini, perplexity, ai_overview
    
    # Results
    is_mentioned = Column(Boolean, nullable=True)
    is_cited = Column(Boolean, nullable=True)
    citation_url = Column(Text)                      # URL cited if any
    citation_position = Column(Integer)              # Position in references (1st, 2nd...)
    response_snippet = Column(Text)                  # Relevant snippet from AI response
    search_volume = Column(Integer, nullable=True)    # DataForSEO; NULL = chưa đo
    competitor_aio_domains = Column(JSON)             # Competitor domains also cited in AIO

    # Measurement provenance
    model = Column(String(100))
    checked_at = Column(DateTime)
    location_code = Column(Integer)
    language_code = Column(String(10))
    # Nullable observations: old rows remain unknown; never backfill from citation.
    has_ai_overview = Column(Boolean, nullable=True)
    measurement_status = Column(String(32), nullable=True)
    error_reason = Column(String(64), nullable=True)
    observation_provenance = Column(String(64), nullable=True)
    observed_at = Column(DateTime(timezone=True), nullable=True)
    references_complete = Column(Boolean, nullable=True)
    source_references = Column(JSON, nullable=True)
    real_call_verified = Column(Boolean, nullable=True)

    # Topic
    topic_id = Column(Integer, ForeignKey("ai_visibility_topics.id"))

    created_at = Column(DateTime, server_default=func.now())


class AIVisibilityTopic(Base):
    """Clustered topic from prompts."""
    __tablename__ = "ai_visibility_topics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    snapshot_id = Column(Integer, ForeignKey("ai_visibility_snapshots.id"))

    topic_name = Column(String(255), nullable=False)
    topic_name_vi = Column(String(255))              # Vietnamese name
    
    # Metrics
    visibility_score = Column(Float, default=0.0)
    your_mentions = Column(Integer, default=0)
    competitor_mentions = Column(Integer, default=0) # Phase 2 new field
    ai_volume = Column(Integer, nullable=True)       # tổng lượt tìm thật (DataForSEO); NULL = chưa đo
    prompts_count = Column(Integer, default=0)
    topic_prompts = Column(JSON)             # List of prompt strings belonging to this topic

    # Intent distribution (JSON: {"informational": 0.6, "commercial": 0.3, "transactional": 0.1})
    intent_distribution = Column(JSON)

    created_at = Column(DateTime, server_default=func.now())


class AIVisibilityPromptConfig(Base):
    """User-configured prompts to monitor."""
    __tablename__ = "ai_visibility_prompt_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    prompt = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())


class AIVisibilityHeatmap(Base):
    """Persisted Domain Overlap Heatmap data per scan."""
    __tablename__ = "ai_visibility_heatmaps"

    id = Column(Integer, primary_key=True, autoincrement=True)
    snapshot_id = Column(Integer, ForeignKey("ai_visibility_snapshots.id"), nullable=False)
    workspace_id = Column(Integer, nullable=False, index=True)

    topic_name = Column(String(255), nullable=False)
    competitor_name = Column(String(255), nullable=False)
    overlap_count = Column(Integer, default=0)        # competitor mentions in topic snippets
    your_brand_count = Column(Integer, default=0)     # your brand mentions for this topic

    created_at = Column(DateTime, server_default=func.now())


class GEOSavedPromptSet(Base):
    """User-managed library only; never scheduled or scanned automatically."""
    __tablename__ = "geo_saved_prompt_sets"

    id = Column(String(36), primary_key=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    prompts = Column(JSON, nullable=False)
