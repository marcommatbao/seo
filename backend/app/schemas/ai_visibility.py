"""
GenSeo AI — AI Visibility Schemas
===================================
Pydantic schemas for AI Visibility endpoints.
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, field_validator
from app.schemas.geo_prompt_sets import validate_scan_prompts


# ── Request ───────────────────────────────────────────────────────────

class AIVisibilityScanRequest(BaseModel):
    workspace_id: int
    brand_name: str
    domain: Optional[str] = None
    prompts: list[str] = []           # Custom prompts to check
    auto_generate_prompts: bool = False  # Explicit expansion opt-in; empty input always generates
    industry: Optional[str] = None
    competitors: list[str] = []
    # Cost control: default scan hits only the CHEAP engines (AI Overview +
    # Gemini). Set full_scan=true to ALSO query OpenAI (ChatGPT) + Perplexity
    # (~2× the API calls/cost).
    full_scan: bool = False

    _validate_custom_prompts = field_validator("prompts")(validate_scan_prompts)


# ── Response ──────────────────────────────────────────────────────────

class LLMDistribution(BaseModel):
    platform: str       # openai, gemini, ai_overview, perplexity
    mentions: int = 0
    citations: int = 0
    mention_pct: float = 0.0

class TopicItem(BaseModel):
    topic_name: str
    topic_name_vi: Optional[str] = None
    visibility_score: float = 0.0
    your_mentions: int = 0
    ai_volume: int = 0
    prompts_count: int = 0
    intent_distribution: Optional[dict] = None

class PromptResult(BaseModel):
    prompt: str
    platform: str
    is_mentioned: Optional[bool] = None
    is_cited: Optional[bool] = None
    citation_url: Optional[str] = None
    citation_position: Optional[int] = None
    response_snippet: Optional[str] = None
    has_ai_overview: Optional[bool] = None
    measurement_status: Optional[str] = None
    error_reason: Optional[str] = None
    observation_provenance: Optional[str] = None
    observed_at: Optional[datetime] = None
    references_complete: Optional[bool] = None
    source_references: Optional[list[dict]] = None
    real_call_verified: Optional[bool] = None

class AIVisibilityOverview(BaseModel):
    workspace_id: int
    brand_name: str
    domain: Optional[str] = None
    
    # Available scores may use only a measured subset; completeness is separate.
    measurement_coverage: Optional[dict[str, int]] = None
    scores_available: bool = False
    measurement_complete: bool = False
    geo_score: Optional[float] = None
    enrichment_carried_forward: bool = False
    enrichment_measured_at: Optional[datetime] = None
    # Core metrics
    visibility_score: Optional[float] = None
    total_mentions: int = 0
    total_citations: int = 0
    cited_pages_count: int = 0
    
    # Change metrics (vs previous scan)
    mentions_change_pct: float = 0.0
    citations_change_pct: float = 0.0
    
    # Distribution
    distribution_by_llm: list[LLMDistribution] = []
    
    # Topics
    topics: list[TopicItem] = []
    
    # Results detail
    results: list[PromptResult] = []
    
    # Meta
    total_prompts_scanned: int = 0
    scan_date: Optional[str] = None
    error: Optional[str] = None


class AIVisibilityHistoryPoint(BaseModel):
    date: str
    mentions: int = 0
    citations: int = 0
    cited_pages: int = 0
    visibility_score: Optional[float] = None
