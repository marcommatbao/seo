"""
GenSeo AI — SEO Audit Pydantic Schemas
=======================================
Request / Response models for the full SEO Audit system.
Supports session management, page results, issue tracking, and history comparison.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

from enum import Enum


# ── Enums ────────────────────────────────────────

class AuditStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AuditSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class AuditCategory(str, Enum):
    ONPAGE = "onpage"
    TECHNICAL = "technical"
    LINKS = "links"
    SPEED = "speed"
    AGENT_READINESS = "agent_readiness"


class CrawlScope(str, Enum):
    FULL = "full"
    BLOG = "blog"
    SERVICE = "service"
    CUSTOM = "custom"


class ScheduleFrequency(str, Enum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"


# ── Request: Start Audit ──────────────────────────

class AuditStartRequest(BaseModel):
    """Request body when user clicks 'Start Audit'."""
    site_url: str = Field(..., min_length=5, description="Site URL to audit")
    crawl_limit: int = Field(100, ge=1, le=25000, description="Max pages to crawl (100/500/2000)")
    crawl_scope: CrawlScope = CrawlScope.FULL
    check_speed: bool = Field(True, description="Run PageSpeed Insights checks")
    check_links: bool = Field(True, description="Validate internal/external links")
    custom_urls: List[str] = Field(default_factory=list, description="URLs for custom scope")


# ── Response: Audit Session ───────────────────────

class AuditSessionResponse(BaseModel):
    """Full audit session response with scores and issue counts."""
    id: int
    workspace_id: int
    site_url: str
    status: str
    trigger: str
    progress: int

    # Scores
    overall_score: Optional[float] = None
    score_onpage: Optional[float] = None
    score_technical: Optional[float] = None
    score_links: Optional[float] = None
    score_speed: Optional[float] = None

    # Issue counts
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0

    # Crawl progress
    pages_crawled: int = 0
    total_pages: int = 0

    # Timestamps
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    # Comparison with previous audit
    score_change: Optional[float] = None

    class Config:
        from_attributes = True


class AuditSessionSummary(BaseModel):
    """Simplified session for listing/history view."""
    id: int
    site_url: str
    status: str
    overall_score: Optional[float] = None
    critical_count: int = 0
    high_count: int = 0
    pages_crawled: int = 0
    created_at: Optional[datetime] = None
    score_change: Optional[float] = None

    class Config:
        from_attributes = True


# ── Response: Page Result ─────────────────────────

class AuditPageResultResponse(BaseModel):
    """Per-URL audit result."""
    id: int
    url: str
    page_type: str
    http_status: Optional[int] = None
    page_score: Optional[float] = None

    # On-page
    title: Optional[str] = None
    title_length: Optional[int] = None
    meta_desc_length: Optional[int] = None
    h1_count: int = 0
    word_count: int = 0
    has_canonical: bool = False
    has_schema: bool = False
    schema_types: list = []

    # Technical
    psi_mobile_score: Optional[int] = None
    psi_desktop_score: Optional[int] = None
    psi_lcp: Optional[float] = None
    psi_cls: Optional[float] = None
    is_mobile_friendly: Optional[bool] = None
    has_https: bool = True
    page_size_kb: Optional[int] = None
    image_count: int = 0
    images_missing_alt: int = 0

    # Links
    internal_links_count: int = 0
    external_links_count: int = 0
    broken_links_count: int = 0

    # Category scores
    score_onpage: Optional[float] = None
    score_technical: Optional[float] = None
    score_links: Optional[float] = None

    class Config:
        from_attributes = True


# ── Response: Audit Issue ─────────────────────────

class AuditIssueResponse(BaseModel):
    """Individual issue found during audit."""
    id: int
    category: str
    issue_type: str
    severity: str
    title: str
    description: Optional[str] = None
    fix_guide: Optional[str] = None
    affected_url: Optional[str] = None
    affected_value: Optional[str] = None
    is_fixed: bool = False
    fixed_at: Optional[datetime] = None
    # ── Remediation metadata (AUDIT → EXPLAIN → FIX ROUTE → EXECUTE) ──
    fix_availability: Optional[str] = None   # can_fix_in_tool | can_generate_fix | guided_fix_only | external_fix_required | informational_only
    fix_owner: Optional[str] = None          # SEO | Content | Developer | DevOps | Platform Admin
    fix_route: Optional[str] = None          # exact tab/panel path to open next
    fix_mode: Optional[str] = None           # auto_fix | form_based_generate | export_config | copy_snippet | external_instruction
    next_action_cta: Optional[str] = None    # e.g. "Fix robots.txt", "Generate API Catalog"
    priority_tier: Optional[str] = None      # high_value | api_dependent | advanced_optional | commerce_only
    why_it_matters: Optional[str] = None
    generator_key: Optional[str] = None      # key for /generate-file endpoint (api_catalog, oauth_as, auth_md, ...)
    remediation_meta: Optional[dict] = None  # dynamic per-issue data (redirect_chain, likely_cause, ...)

    class Config:
        from_attributes = True


class AuditRemediationSummary(BaseModel):
    """Actionability summary for the audit Overview."""
    total_issues: int = 0
    can_fix_in_tool: int = 0
    can_generate_fix: int = 0
    needs_developer: int = 0
    optional_for_site: int = 0
    by_owner: dict = {}
    by_priority: dict = {}
    fix_center_links: List[dict] = []


class AuditIssueGrouped(BaseModel):
    """Issues grouped by type for UI display."""
    issue_type: str
    category: str
    severity: str
    title: str
    fix_guide: Optional[str] = None
    count: int = 0
    affected_urls: List[str] = []


# ── Request: Schedule ─────────────────────────────

class AuditScheduleRequest(BaseModel):
    """Create or update an audit schedule."""
    site_url: str
    frequency: ScheduleFrequency = ScheduleFrequency.WEEKLY
    day_of_week: str = "monday"
    hour: int = Field(8, ge=0, le=23)
    crawl_limit: int = Field(500, ge=1, le=25000)
    check_speed: bool = True
    check_links: bool = True
    is_active: bool = True


class AuditScheduleResponse(BaseModel):
    """Schedule response."""
    id: int
    workspace_id: int
    site_url: str
    is_active: bool
    frequency: str
    day_of_week: str
    hour: int
    crawl_limit: int
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── Response: History Comparison ──────────────────

class AuditComparisonResponse(BaseModel):
    """Compare two audit sessions side by side."""
    current: AuditSessionResponse
    previous: Optional[AuditSessionResponse] = None

    # Deltas
    score_delta: Optional[float] = None
    onpage_delta: Optional[float] = None
    technical_delta: Optional[float] = None
    links_delta: Optional[float] = None
    speed_delta: Optional[float] = None

    critical_delta: int = 0
    high_delta: int = 0

    # Issues fixed since last audit
    issues_fixed: int = 0
    new_issues: int = 0


# ── Response: Dashboard Overview ──────────────────

class AuditDashboardResponse(BaseModel):
    """Aggregated data for the SEO Audit dashboard."""
    latest_session: Optional[AuditSessionResponse] = None
    history: List[AuditSessionSummary] = []
    top_issues: List[AuditIssueGrouped] = []
    worst_pages: List[AuditPageResultResponse] = []
    schedule: Optional[AuditScheduleResponse] = None
    comparison: Optional[AuditComparisonResponse] = None
