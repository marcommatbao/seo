"""
GenSeo AI — AI Overview Defense Schemas  ★  Module 11
======================================================
Pydantic schemas for 11A-11D.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════════
# 11A — AI Overview Impact Detector
# ═══════════════════════════════════════════════════════════════

class AIOverviewImpactOut(BaseModel):
    id: int
    keyword: str
    url: Optional[str] = None
    impressions_current: int = 0
    impressions_previous: int = 0
    clicks_current: int = 0
    clicks_previous: int = 0
    ctr_current: float = 0.0
    ctr_previous: float = 0.0
    ctr_drop_pct: float = 0.0
    position_current: Optional[float] = None
    position_previous: Optional[float] = None
    has_ai_overview: bool = False
    ai_overview_source_count: int = 0
    is_brand_cited: bool = False
    ai_overview_references: Optional[list] = None
    data_source: str = "gemini_estimate"
    traffic_lost_estimate: int = 0
    revenue_impact_estimate: float = 0.0
    severity: str = "low"
    analyzed_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class AIOverviewAnalysisRequest(BaseModel):
    workspace_id: int
    date_range_days: int = Field(default=28, ge=7, le=90)
    min_impressions: int = Field(default=100, ge=0)

class AIOverviewSummary(BaseModel):
    total_keywords_analyzed: int = 0
    keywords_with_ai_overview: int = 0
    keywords_with_ctr_drop: int = 0
    total_traffic_lost: int = 0
    total_revenue_impact: float = 0.0
    severity_breakdown: dict = {}
    top_impacted: list[AIOverviewImpactOut] = []


# ═══════════════════════════════════════════════════════════════
# 11B — AI Citation Optimizer
# ═══════════════════════════════════════════════════════════════

class CitationOptimizationOut(BaseModel):
    id: int
    url: str
    keyword: Optional[str] = None
    page_title: Optional[str] = None
    has_direct_answer: bool = False
    has_faq_schema: bool = False
    has_definition_box: bool = False
    has_authoritative_sources: bool = False
    has_eeat_signals: bool = False
    has_table_data: bool = False
    has_list_format: bool = False
    has_recent_update: bool = False
    citation_readiness_score: float = 0.0
    currently_cited: bool = False
    cited_competitors: Optional[list] = None
    auto_fix_applied: bool = False
    analyzed_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class CitationAnalyzeRequest(BaseModel):
    workspace_id: int
    url: str
    keyword: str

class CitationAutoFixRequest(BaseModel):
    optimization_id: int
    fix_types: list[str] = ["faq_schema", "definition_box"]

class CitationChecklistItem(BaseModel):
    check: str
    label: str
    passed: bool
    weight: int  # importance 1-10
    fix_action: Optional[str] = None


# ═══════════════════════════════════════════════════════════════
# 11C — Zero-Click Strategy Builder
# ═══════════════════════════════════════════════════════════════

class ZeroClickKeywordOut(BaseModel):
    id: int
    keyword: str
    search_volume: Optional[int] = None
    current_position: Optional[float] = None
    intent_type: Optional[str] = None
    has_ai_overview: bool = False
    has_featured_snippet: bool = False
    has_knowledge_panel: bool = False
    has_paa: bool = False
    data_source: str = "gemini_estimate"
    zero_click_risk: Optional[str] = None
    estimated_ctr: Optional[float] = None
    recommended_action: Optional[str] = None
    pivot_suggestion: Optional[str] = None
    cluster_name: Optional[str] = None
    opportunity_score: Optional[float] = None
    class Config:
        from_attributes = True

class ZeroClickAnalyzeRequest(BaseModel):
    workspace_id: int
    keywords: list[str] = []

class ZeroClickSummary(BaseModel):
    total_analyzed: int = 0
    risk_extreme: int = 0
    risk_high: int = 0
    risk_medium: int = 0
    risk_low: int = 0
    avg_estimated_ctr: Optional[float] = None
    recommended_pivots: int = 0
    strategy: list[ZeroClickKeywordOut] = []
    cluster_recommendations: list[dict] = []


# ═══════════════════════════════════════════════════════════════
# 11D — Entity & Brand Authority Builder
# ═══════════════════════════════════════════════════════════════

class EntityAuthorityOut(BaseModel):
    id: int
    entity_name: str
    entity_type: str = "Organization"
    gemini_mentions: int = 0
    chatgpt_mentions: int = 0
    perplexity_mentions: int = 0
    ai_overview_mentions: int = 0
    total_mentions: int = 0
    mention_sentiment: str = "neutral"
    has_about_page: bool = False
    has_author_bios: bool = False
    has_org_schema: bool = False
    has_person_schema: bool = False
    has_wikipedia_entry: bool = False
    has_knowledge_panel: bool = False
    authority_score: float = 0.0
    recommendations: Optional[list] = None
    generated_schema: Optional[str] = None
    last_checked_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class EntityCreateRequest(BaseModel):
    workspace_id: int
    entity_name: str
    entity_type: str = "Organization"

class EntityCheckRequest(BaseModel):
    entity_id: int
    platforms: list[str] = ["gemini", "chatgpt", "perplexity", "ai_overview"]
