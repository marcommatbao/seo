"""
GenSeo AI — Technical SEO Audit Pydantic Schemas
==================================================
Request / Response models for Module 1: Technical SEO Auditor.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, HttpUrl


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AuditPriority(str, Enum):
    CRITICAL = "critical"
    WARNING = "warning"
    OPPORTUNITY = "opportunity"
    PASSED = "passed"


class GSCOpportunityType(str, Enum):
    QUICK_WIN = "quick_win"
    CONTENT_GAP = "content_gap"
    CANNIBALIZATION = "cannibalization"
    FEATURED_SNIPPET = "featured_snippet"


# ---------------------------------------------------------------------------
# Sub-models — Tầng kiểm tra
# ---------------------------------------------------------------------------

class CrawlabilityResult(BaseModel):
    """Tầng 1 — Crawlability & Indexability."""
    robots_txt_status: str = Field(default="unknown", description="allow / disallow / not_found")
    robots_txt_content: Optional[str] = None
    meta_robots: Optional[str] = Field(None, description="index,follow / noindex,nofollow / etc.")
    canonical_url: Optional[str] = None
    canonical_is_self: bool = False
    canonical_conflict: bool = False
    redirect_chain: list[str] = Field(default_factory=list, description="Chuỗi redirect (3xx)")
    redirect_count: int = 0
    is_soft_404: bool = False
    final_status_code: int = 0
    # v2: Hreflang
    hreflang_tags: list[dict] = Field(default_factory=list, description="[{lang: 'vi', href: '...'}]")
    has_hreflang: bool = False
    hreflang_errors: list[str] = Field(default_factory=list)


class OnPageResult(BaseModel):
    """Tầng 2 — On-Page Optimization."""
    title: Optional[str] = None
    title_length: int = 0
    title_has_keyword: bool = False
    title_is_unique: bool = True
    meta_description: Optional[str] = None
    meta_desc_length: int = 0
    meta_desc_has_keyword: bool = False
    meta_desc_has_cta: bool = False
    h1_tags: list[str] = Field(default_factory=list)
    h1_count: int = 0
    heading_hierarchy: list[dict] = Field(default_factory=list, description="[{level: 'h2', text: '...'}]")
    heading_has_keyword: bool = False
    images_total: int = 0
    images_without_alt: int = 0
    images_with_keyword_alt: int = 0
    # v2: Internal & Outbound Links
    internal_links_count: int = 0
    internal_links_anchors: list[str] = Field(default_factory=list, description="Anchor texts of internal links")
    outbound_links_count: int = 0
    outbound_nofollow_count: int = 0
    outbound_dofollow_count: int = 0


class CoreWebVitalsResult(BaseModel):
    """Tầng 3 — Core Web Vitals & UX."""
    lcp_seconds: Optional[float] = Field(None, description="Largest Contentful Paint (< 2.5s)")
    lcp_status: str = "unknown"  # good / needs_improvement / poor
    cls_score: Optional[float] = Field(None, description="Cumulative Layout Shift (< 0.1)")
    cls_status: str = "unknown"
    inp_ms: Optional[float] = Field(None, description="Interaction to Next Paint (< 200ms)")
    inp_status: str = "unknown"
    is_mobile_friendly: Optional[bool] = None
    performance_score: Optional[int] = Field(None, ge=0, le=100)


class SchemaAuditResult(BaseModel):
    """Tầng 4 — Structured Data & Schema."""
    existing_schemas: list[str] = Field(default_factory=list, description="VD: ['Article', 'FAQ']")
    schema_details: list[dict] = Field(default_factory=list)
    recommended_schemas: list[str] = Field(default_factory=list)
    schema_errors: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Audit Issue
# ---------------------------------------------------------------------------

class AuditIssue(BaseModel):
    """Một issue được phát hiện trong audit."""
    priority: AuditPriority
    layer: str = Field(..., description="crawlability / on_page / cwv / schema")
    title: str
    description: str
    current_value: Optional[str] = None
    expected_value: Optional[str] = None
    action_item: str = Field(..., description="Hành động cụ thể cần thực hiện")


# ---------------------------------------------------------------------------
# Request / Response — Single URL Audit
# ---------------------------------------------------------------------------

class URLAuditRequest(BaseModel):
    """Request: Audit 1 URL."""
    url: str = Field(..., description="URL cần phân tích", min_length=5)
    target_keyword: Optional[str] = Field(None, description="Từ khóa chính (nếu có)")
    check_cwv: bool = Field(True, description="Có kiểm tra Core Web Vitals không")
    check_schema: bool = Field(True, description="Có kiểm tra Schema Markup không")


class URLAuditResponse(BaseModel):
    """Response: Kết quả audit hoàn chỉnh."""
    success: bool = True
    url: str
    overall_score: int = Field(..., ge=0, le=100)
    grade: str = Field(..., description="A+ / A / B / C / D / F")

    crawlability: CrawlabilityResult = Field(default_factory=CrawlabilityResult)
    on_page: OnPageResult = Field(default_factory=OnPageResult)
    core_web_vitals: CoreWebVitalsResult = Field(default_factory=CoreWebVitalsResult)
    schema_audit: SchemaAuditResult = Field(default_factory=SchemaAuditResult)

    issues: list[AuditIssue] = Field(default_factory=list)
    summary: list[str] = Field(default_factory=list, description="3 bullet points quan trọng nhất")
    scan_duration_ms: int = 0


# ---------------------------------------------------------------------------
# Request / Response — GSC Opportunity Analyzer
# ---------------------------------------------------------------------------

class GSCRow(BaseModel):
    """Một dòng dữ liệu từ GSC."""
    url: str
    query: str
    clicks: int = 0
    impressions: int = 0
    ctr: float = 0.0
    position: float = 0.0


class GSCOpportunity(BaseModel):
    """Một cơ hội được phát hiện từ GSC data."""
    type: GSCOpportunityType
    url: str
    query: str
    impressions: int
    current_ctr: float
    current_position: float
    traffic_potential_score: float = Field(..., description="Impressions × CTR Gap")
    action: str = Field(..., description="Hành động cụ thể")


class GSCAnalysisRequest(BaseModel):
    """Request: Phân tích dữ liệu GSC."""
    data: list[GSCRow] = Field(..., min_length=1, description="Danh sách GSC rows")
    ctr_benchmarks: Optional[dict[int, float]] = Field(
        None,
        description="CTR benchmark theo position: {1: 0.28, 2: 0.15, ...}"
    )


class GSCAnalysisResponse(BaseModel):
    """Response: Kết quả phân tích GSC."""
    success: bool = True
    total_rows_analyzed: int = 0
    opportunities: list[GSCOpportunity] = Field(default_factory=list)
    summary: list[str] = Field(default_factory=list)
    quick_wins_count: int = 0
    content_gaps_count: int = 0
    cannibalization_count: int = 0
    snippet_opportunities_count: int = 0
