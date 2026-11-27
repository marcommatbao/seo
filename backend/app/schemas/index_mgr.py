"""
GenSeo AI — Index Lifecycle Manager Pydantic Schemas  ★  v2.0
================================================================
Request / Response models for Module 1: Index Lifecycle Manager.
Supports Hybrid check (GSC API / Crawler), Google Indexing API,
URL type classification, and CSV export.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class IndexStatus(str, Enum):
    INDEXED = "indexed"
    NOT_INDEXED = "not_indexed"
    SOFT_404 = "soft_404"
    PENDING = "pending"
    EXCLUDED = "excluded"
    ERROR = "error"


class URLType(str, Enum):
    FRIENDLY = "friendly"        # /ten-san-pham/, /bai-viet/ → ~70% index
    NON_FRIENDLY = "non_friendly"  # ?id=123&cat=5 → ~20% index
    BACKLINK = "backlink"        # URL từ site ngoài


class AccelerationTier(str, Enum):
    TIER_1 = "tier_1"  # Direct Google Signals (Indexing API + Sitemap Ping)
    TIER_2 = "tier_2"  # Social & Crawl Trigger Signals
    TIER_3 = "tier_3"  # Tier-2 Backlink Automation


class CheckMethod(str, Enum):
    GSC_API = "gsc_api"           # Accuracy 100%
    CRAWLER = "custom_crawler"     # Fallback
    HYBRID = "hybrid"             # Auto-select


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------

class URLIndexResult(BaseModel):
    """Kết quả kiểm tra index cho 1 URL."""
    url: str
    url_type: URLType = URLType.FRIENDLY
    status: IndexStatus = IndexStatus.PENDING
    reason: str = ""
    is_friendly_url: bool = False
    has_sitemap_entry: bool = False
    suggestion: str = ""
    checked_at: Optional[str] = None
    check_method: CheckMethod = CheckMethod.CRAWLER


class AccelerationResult(BaseModel):
    """Kết quả ép index cho 1 URL."""
    url: str
    url_type: URLType = URLType.FRIENDLY
    tier_used: AccelerationTier = AccelerationTier.TIER_1
    actions_taken: list[str] = Field(default_factory=list)
    google_api_submitted: bool = False
    sitemap_pinged: bool = False
    bing_pinged: bool = False
    # Không có cơ sở đo → để trống (trước đây là số đặt sẵn 2/5/10 ngày, 90/70/45%)
    estimated_days_to_index: Optional[int] = Field(None, description="Không ước tính (không có dữ liệu đo)")
    success_probability: Optional[float] = Field(None, description="Không ước tính (không có dữ liệu đo)")
    status: str = "submitted"


# ---------------------------------------------------------------------------
# Request / Response — Bulk Index Check
# ---------------------------------------------------------------------------

class IndexCheckRequest(BaseModel):
    """Request: Kiểm tra index hàng loạt."""
    urls: list[str] = Field(
        ..., min_length=1, max_length=500,
        description="Danh sách URLs (tối đa 500)"
    )
    check_sitemap: bool = Field(True, description="Kiểm tra URL có trong sitemap không")
    domain_for_backlinks: Optional[str] = Field(
        None, description="Domain chính — URLs ngoài domain này được phân loại là backlink"
    )


class IndexCheckResponse(BaseModel):
    """Response: Kết quả kiểm tra index."""
    success: bool = True
    total_submitted: int = 0
    total_unique: int = 0
    duplicates_removed: int = 0
    results: list[URLIndexResult] = Field(default_factory=list)
    summary: dict = Field(
        default_factory=dict,
        description="{indexed: N, not_indexed: N, soft_404: N, ...}"
    )
    url_type_summary: dict = Field(
        default_factory=dict,
        description="{friendly: N, non_friendly: N, backlink: N}"
    )
    overall_index_rate: float = 0.0
    check_method_used: CheckMethod = CheckMethod.CRAWLER


# ---------------------------------------------------------------------------
# Request / Response — Index Acceleration
# ---------------------------------------------------------------------------

class IndexAccelerateRequest(BaseModel):
    """Request: Ép index URLs."""
    urls: list[str] = Field(
        ..., min_length=1, max_length=200,
        description="URLs cần đẩy index (tối đa 200)"
    )
    sitemap_url: Optional[str] = Field(None, description="URL sitemap chứa các trang này")
    priority_tier: Optional[AccelerationTier] = Field(
        None, description="Tier ưu tiên (mặc định: auto-select)"
    )
    use_google_api: bool = Field(
        True, description="Sử dụng Google Indexing API nếu có Service Account"
    )
    ping_bing: bool = Field(True, description="Ping Bing Webmaster")


class IndexAccelerateResponse(BaseModel):
    """Response: Kết quả ép index."""
    success: bool = True
    total_processed: int = 0
    google_api_submitted: int = 0
    sitemap_pinged: bool = False
    bing_pinged: bool = False
    results: list[AccelerationResult] = Field(default_factory=list)
    summary: list[str] = Field(default_factory=list)
    avg_success_probability: Optional[float] = None
    estimated_completion: str = ""
    action_plan: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Service Account Upload
# ---------------------------------------------------------------------------

class ServiceAccountUploadResponse(BaseModel):
    """Response: Upload Service Account JSON."""
    success: bool = True
    project_id: Optional[str] = None
    client_email: Optional[str] = None
    daily_quota: int = 200
    message: str = ""


# ---------------------------------------------------------------------------
# Bulk Index Checker — Production-grade scanning
# ---------------------------------------------------------------------------

class BulkScanStartRequest(BaseModel):
    """Request: Start bulk scan."""
    workspace_id: int
    scan_all_sites: bool = Field(False, description="Scan all workspaces")
    limit: int = Field(500, description="Max URLs per scan session")

class BulkScanStartResponse(BaseModel):
    """Response: Scan dispatch result."""
    task_ids: list[str] = Field(default_factory=list)
    session_ids: list[str] = Field(default_factory=list)
    message: str = ""

class BulkScanProgressResponse(BaseModel):
    """Response: Real-time scan progress (SSE)."""
    status: str = "running"
    progress_pct: float = 0.0
    current_url: str = ""
    eta_seconds: float = 0.0
    stats: dict = Field(default_factory=dict)
    checked: int = 0
    total: int = 0
    # {"gsc_api": n, "crawler": m} — how many URLs Google actually answered for
    # vs how many are crawler-heuristic guesses in this run.
    check_methods: dict = Field(default_factory=dict)

class BulkScanResultsResponse(BaseModel):
    """Response: Paginated scan results."""
    summary: dict = Field(default_factory=dict)
    urls: list[dict] = Field(default_factory=list)
    paginate: dict = Field(default_factory=dict)

class BulkScanPreviewResponse(BaseModel):
    """Response: Submit preview before confirmation."""
    urls_to_submit: list[dict] = Field(default_factory=list)
    total: int = 0
    daily_quota_remaining: int = 200
    warning: Optional[str] = None

class BulkScanConfirmRequest(BaseModel):
    """Request: Confirm submit."""
    workspace_id: int
    url_ids: list[int] = Field(default_factory=list, description="URL record IDs to submit")
    urls: list[str] = Field(default_factory=list, description="Or direct URLs to submit")

class BulkScanSubmitResponse(BaseModel):
    """Response: Submit result."""
    submitted: int = 0
    failed: int = 0
    failed_urls: list[str] = Field(default_factory=list)
    quota_remaining: int = 0

