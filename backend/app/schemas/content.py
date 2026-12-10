"""
GenSeo AI — Content Engine Pydantic Schemas
==============================================
Request / Response models for Module 4: E-E-A-T Content Engine.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ContentIntent(str, Enum):
    INFORMATIONAL = "informational"
    COMMERCIAL = "commercial"
    TRANSACTIONAL = "transactional"
    NAVIGATIONAL = "navigational"


class ContentLength(str, Enum):
    SHORT = "short"       # ~800 words
    MEDIUM = "medium"     # ~1500 words
    LONG = "long"         # ~2500 words
    PILLAR = "pillar"     # ~4000+ words


# ---------------------------------------------------------------------------
# Sub-models — Pipeline Steps
# ---------------------------------------------------------------------------

class SERPAnalysis(BaseModel):
    """Step 1 — SERP & Intent Analysis."""
    search_intent: str = ""
    top_competitors: list[dict] = Field(
        default_factory=list,
        description="[{url: '...', title: '...', word_count: N}]"
    )
    avg_word_count: int = 0
    common_topics: list[str] = Field(default_factory=list)
    content_gaps: list[str] = Field(default_factory=list)


class KeywordMap(BaseModel):
    """Step 2 — Semantic Keyword Mapping."""
    primary_keyword: str = ""
    secondary_keywords: list[str] = Field(default_factory=list)
    lsi_keywords: list[str] = Field(default_factory=list)
    nlp_entities: list[str] = Field(default_factory=list)
    paa_questions: list[str] = Field(default_factory=list, description="People Also Ask")


class ContentOutline(BaseModel):
    """Step 3 — AI Outline Generation."""
    title: str = ""
    meta_description: str = ""
    sections: list[dict] = Field(
        default_factory=list,
        description="[{heading: '...', level: 'h2', sub_points: ['...']}]"
    )
    estimated_word_count: int = 0


class SEOScorecard(BaseModel):
    """Step 7 — On-Page SEO Finalization."""
    title_optimized: bool = False
    meta_desc_optimized: bool = False
    keyword_density: float = 0.0
    readability_score: float = 0.0  # Flesch Reading Ease
    internal_link_suggestions: list[str] = Field(default_factory=list)
    schema_type: str = ""
    schema_json: Optional[str] = None


# ---------------------------------------------------------------------------
# Request / Response — Content Generation
# ---------------------------------------------------------------------------

class ContentRequest(BaseModel):
    """Request: Tạo nội dung E-E-A-T."""
    keyword: str = Field(..., min_length=2, description="Từ khóa chính")
    intent: ContentIntent = Field(ContentIntent.INFORMATIONAL, description="Search intent")
    language: str = Field("vi", description="Ngôn ngữ (vi/en)")
    target_audience: Optional[str] = Field(None, description="Đối tượng mục tiêu")
    brand_voice: Optional[str] = Field(None, description="VD: professional, friendly, casual")
    content_length: ContentLength = Field(ContentLength.MEDIUM, description="Độ dài mong muốn")
    competitors: list[str] = Field(default_factory=list, description="URLs đối thủ làm tham chiếu")
    additional_instructions: Optional[str] = Field(None, description="Yêu cầu bổ sung")


# ---------------------------------------------------------------------------
# NLP Content Score (v2.0)
# ---------------------------------------------------------------------------

class NLPScoreBreakdown(BaseModel):
    """Single metric row in the NLP content score breakdown."""
    metric: str = ""
    score: Optional[int] = None
    max: int = 0
    details: str = ""
    status: str = "error"  # "good" | "warning" | "error"


class NLPTopicCoverage(BaseModel):
    status: str = "unavailable"
    source: Optional[str] = None
    score: Optional[int] = None
    covered: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    score_pct: Optional[float] = None
    max: int = 15


class NLPLSICoverage(BaseModel):
    status: str = "unavailable"
    source: Optional[str] = None
    score: Optional[int] = None
    present: list[str] = Field(default_factory=list)
    missing_suggestions: list[str] = Field(default_factory=list)
    score_pct: Optional[float] = None
    max: int = 10


class NLPContentScore(BaseModel):
    """Full NLP content score result returned by score_content()."""
    total_score: Optional[int] = None
    grade: Optional[str] = None
    score_kind: str = "local_heuristic_only"
    local_heuristic_score: Optional[int] = None
    local_heuristic_max: int = 85
    serp_benchmark: dict = Field(default_factory=dict)
    body_h1: dict = Field(default_factory=dict)
    breakdown: list[NLPScoreBreakdown] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    topic_coverage: NLPTopicCoverage = Field(default_factory=NLPTopicCoverage)
    lsi_coverage: NLPLSICoverage = Field(default_factory=NLPLSICoverage)
    word_count: int = 0
    keyword: str = ""


# ---------------------------------------------------------------------------
# Request / Response — Content Generation
# ---------------------------------------------------------------------------

class ContentResponse(BaseModel):
    """Response: Nội dung hoàn chỉnh + meta data."""
    success: bool = True
    keyword: str

    # Pipeline outputs
    serp_analysis: SERPAnalysis = Field(default_factory=SERPAnalysis)
    keyword_map: KeywordMap = Field(default_factory=KeywordMap)
    outline: ContentOutline = Field(default_factory=ContentOutline)

    # Main content
    title: str = ""
    meta_description: str = ""
    html_content: str = Field("", description="Bài viết HTML hoàn chỉnh")
    word_count: int = 0

    # Quality scores
    seo_scorecard: SEOScorecard = Field(default_factory=SEOScorecard)
    eeat_score: int = Field(0, ge=0, le=100, description="Điểm E-E-A-T")
    plagiarism_score: float = Field(0.0, ge=0, le=100, description="% originality")

    # NLP Content Score (v2.0 — Topic Coverage + LSI)
    nlp_content_score: Optional[NLPContentScore] = None

    summary: list[str] = Field(default_factory=list)
    error: Optional[str] = None
