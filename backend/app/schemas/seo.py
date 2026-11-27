"""
GenSeo AI — SEO Analysis Pydantic Schemas
==========================================
Defines request / response models and enums used throughout the SEO
analysis pipeline.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class IssueSeverity(str, Enum):
    """Classification levels for detected SEO issues."""
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


class IssueCategory(str, Enum):
    """High-level grouping for scoring weight."""
    TITLE = "title"
    CONTENT = "content"
    TECHNICAL = "technical"


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------

class SEOAnalysisRequest(BaseModel):
    """Payload sent by the client to trigger an analysis."""
    url: Optional[HttpUrl] = Field(None, description="URL of the page being analyzed")
    html: str = Field(..., description="Raw HTML content to analyze", min_length=1)
    target_keyword: Optional[str] = Field(
        None,
        description="Primary keyword to evaluate on-page optimisation",
    )


# ---------------------------------------------------------------------------
# Response building blocks
# ---------------------------------------------------------------------------

class SEOIssue(BaseModel):
    """A single issue discovered during analysis."""
    severity: IssueSeverity
    category: IssueCategory
    rule: str = Field(..., description="Machine-readable rule identifier, e.g. 'title_too_long'")
    message: str = Field(..., description="Human-readable issue description")
    current_value: Optional[str] = Field(None, description="The problematic value found")
    expected_value: Optional[str] = Field(None, description="What the value should ideally be")


class SEORecommendation(BaseModel):
    """An actionable recommendation to improve the SEO score."""
    priority: int = Field(..., ge=1, le=10, description="1 = highest priority")
    category: IssueCategory
    title: str
    description: str


class SEOScoreBreakdown(BaseModel):
    """Weighted score breakdown per category."""
    title_score: float = Field(..., ge=0, le=100, description="Score for Title criteria (weight 30%)")
    content_score: float = Field(..., ge=0, le=100, description="Score for Content criteria (weight 40%)")
    technical_score: float = Field(..., ge=0, le=100, description="Score for Technical criteria (weight 30%)")

    title_weight: float = Field(default=0.30)
    content_weight: float = Field(default=0.40)
    technical_weight: float = Field(default=0.30)


class LinkInfo(BaseModel):
    """Summary of link analysis."""
    internal_links_count: int = 0
    outbound_links_count: int = 0
    nofollow_links_count: int = 0
    broken_anchor_count: int = 0
    internal_links: list[str] = Field(default_factory=list)
    outbound_links: list[str] = Field(default_factory=list)


class MetaInfo(BaseModel):
    """Extracted meta tag information."""
    title: Optional[str] = None
    title_length: int = 0
    meta_description: Optional[str] = None
    meta_description_length: int = 0
    canonical_url: Optional[str] = None
    robots: Optional[str] = None
    og_title: Optional[str] = None
    og_description: Optional[str] = None
    og_image: Optional[str] = None


class HeadingInfo(BaseModel):
    """Heading structure extracted from the page."""
    h1_tags: list[str] = Field(default_factory=list)
    h2_tags: list[str] = Field(default_factory=list)
    h3_tags: list[str] = Field(default_factory=list)
    h1_count: int = 0


class SchemaInfo(BaseModel):
    """JSON-LD structured data summary."""
    has_schema: bool = False
    schema_types: list[str] = Field(default_factory=list)
    raw_schemas: list[dict] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Top-level Response
# ---------------------------------------------------------------------------

class SEOAnalysisResponse(BaseModel):
    """Complete result returned by the SEO Analyzer."""
    url: Optional[str] = None
    total_score: float = Field(..., ge=0, le=100, description="Weighted aggregate score")
    grade: str = Field(..., description="Letter grade: A+ / A / B / C / D / F")
    score_breakdown: SEOScoreBreakdown
    issues: list[SEOIssue] = Field(default_factory=list)
    recommendations: list[SEORecommendation] = Field(default_factory=list)
    meta_info: MetaInfo = Field(default_factory=MetaInfo)
    heading_info: HeadingInfo = Field(default_factory=HeadingInfo)
    link_info: LinkInfo = Field(default_factory=LinkInfo)
    schema_info: SchemaInfo = Field(default_factory=SchemaInfo)
    word_count: int = 0
    image_count: int = 0
    images_without_alt: int = 0
