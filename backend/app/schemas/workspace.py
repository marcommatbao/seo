"""
GenSeo AI — Workspace Schemas  ★  v5.0
========================================
Pydantic models for Workspace CRUD and dashboard.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StrictBool


# ══════════════════════════════════════════════════════════════════════
#  Request Models
# ══════════════════════════════════════════════════════════════════════

class WorkspaceCreate(BaseModel):
    """Tạo Workspace mới."""
    name: str = Field(..., min_length=1, max_length=255, description="Tên site")
    site_url: str = Field(..., description="URL website (https://domain.vn)")

    # Platform
    platform_type: str = Field("wordpress", description="wordpress | nextjs | matbao_news | cms_headless")
    nextjs_api_url: Optional[str] = None
    nextjs_api_key: Optional[str] = None
    public_url_pattern: Optional[str] = Field(
        None, description="Mẫu URL công khai của bài viết, VD: https://matbao.in/articles/{slug}"
    )
    wp_api_url: Optional[str] = Field(
        None, description="Base URL WordPress REST nếu khác site_url (site headless)"
    )

    # Headless CMS (platform_type = cms_headless) — this CMS has no API-key
    # mechanism, so publishing needs a real account to log in as.
    cms_username: Optional[str] = None
    cms_password: Optional[str] = None
    cms_default_category_id: Optional[str] = None

    # matbao.net News (Tin tức)
    news_api_url: Optional[str] = None
    news_api_key: Optional[str] = None
    news_default_machuyenmuc: Optional[int] = None
    news_default_servicetype: Optional[int] = None

    # WordPress
    wp_username: Optional[str] = None
    wp_app_password: Optional[str] = None
    seo_plugin: str = Field("rankmath", description="rankmath | yoast")

    # GSC
    gsc_property: Optional[str] = None

    # Metadata
    niche: Optional[str] = None
    language: str = "vi"
    timezone: str = "Asia/Ho_Chi_Minh"
    brand_colors: Optional[str] = None

    # Telegram
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None

    # Image Generation (legacy fields — kept for DB compatibility)
    nano_banana_api_key: Optional[str] = None
    nano_banana_project_id: Optional[str] = None

    monthly_target: int = 0


class WorkspaceUpdate(BaseModel):
    """Cập nhật Workspace (partial update)."""
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = None
    site_url: Optional[str] = None
    platform_type: Optional[str] = None
    nextjs_api_url: Optional[str] = None
    nextjs_api_key: Optional[str] = None
    public_url_pattern: Optional[str] = None
    wp_api_url: Optional[str] = None

    # Headless CMS (platform_type = cms_headless) — this CMS has no API-key
    # mechanism, so publishing needs a real account to log in as.
    cms_username: Optional[str] = None
    cms_password: Optional[str] = None
    cms_default_category_id: Optional[str] = None
    news_api_url: Optional[str] = None
    news_api_key: Optional[str] = None
    news_default_machuyenmuc: Optional[int] = None
    news_default_servicetype: Optional[int] = None
    wp_username: Optional[str] = None
    wp_app_password: Optional[str] = None
    seo_plugin: Optional[str] = None
    gsc_property: Optional[str] = None
    niche: Optional[str] = None
    language: Optional[str] = None
    timezone: Optional[str] = None
    brand_colors: Optional[str] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    nano_banana_api_key: Optional[str] = None
    nano_banana_project_id: Optional[str] = None
    monthly_target: Optional[int] = None
    is_active: Optional[bool] = None
    # Alert thresholds (Rank Tracker + Traffic Anomaly)
    anomaly_click_drop_threshold: Optional[float] = None
    anomaly_position_drop_threshold: Optional[float] = None
    anomaly_ctr_drop_threshold: Optional[float] = None
    anomaly_impression_drop_threshold: Optional[float] = None
    anomaly_notify_telegram: Optional[bool] = None
    serp_alert_notify_telegram: Optional[bool] = None
    geo_scan_enabled: Optional[bool] = None


# ══════════════════════════════════════════════════════════════════════
#  Response Models
# ══════════════════════════════════════════════════════════════════════

class PublishingPermissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool
    expected_enabled: StrictBool
    confirmed_site_url: str = Field(min_length=1, max_length=500)
    confirmation: str = Field(min_length=1, max_length=32)


class WorkspaceResponse(BaseModel):
    """Response cho 1 workspace."""
    id: int
    name: str
    site_url: str

    # Platform
    platform_type: str = "wordpress"
    nextjs_configured: bool = False
    # The base URL itself is not a secret and the form has to be able to show
    # what is stored — without it the field rendered empty on every reopen and
    # looked like the save had failed.
    nextjs_api_url: Optional[str] = None
    public_url_pattern: Optional[str] = None
    wp_api_url: Optional[str] = None

    # matbao.net News (Tin tức) — key masked, only a configured flag exposed
    news_api_url: Optional[str] = None
    news_configured: bool = False
    news_default_machuyenmuc: Optional[int] = None
    news_default_servicetype: Optional[int] = None

    # WordPress (mask password)
    wp_username: Optional[str] = None
    wp_connected: bool = False
    wp_app_password_set: bool = False
    cms_username: Optional[str] = None
    cms_password_set: bool = False
    cms_default_category_id: Optional[str] = None
    seo_plugin: str = "rankmath"

    # GSC
    gsc_property: Optional[str] = None

    # Metadata
    niche: Optional[str] = None
    language: str = "vi"
    timezone: str = "Asia/Ho_Chi_Minh"
    brand_colors: Optional[str] = None

    # Telegram
    telegram_configured: bool = False

    # Gemini Image
    gemini_image_configured: bool = False

    # GA4
    ga4_property_id: Optional[str] = None
    ga4_credentials_json: Optional[str] = None
    # SaaS Phase 3: kết nối Google (OAuth chỉ đọc) website đang dùng
    google_connection_id: Optional[int] = None

    # Revenue Config
    revenue_config: Optional[str] = None
    industry: Optional[str] = None

    # Stats
    monthly_target: int = 0
    published_count: int = 0
    pending_count: int = 0
    avg_seo_score: int = 0

    # Alert thresholds (Rank Tracker + Traffic Anomaly)
    anomaly_click_drop_threshold: Optional[float] = None
    anomaly_position_drop_threshold: Optional[float] = None
    anomaly_ctr_drop_threshold: Optional[float] = None
    anomaly_impression_drop_threshold: Optional[float] = None
    anomaly_notify_telegram: bool = False
    serp_alert_notify_telegram: bool = False
    geo_scan_enabled: bool = False

    # Meta
    publishing_enabled: bool = False
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class WorkspaceDashboard(BaseModel):
    """Dashboard tổng hợp tất cả workspaces."""
    total_workspaces: int = 0
    active_workspaces: int = 0
    total_published_month: int = 0
    total_pending: int = 0
    workspaces: list[WorkspaceResponse] = []


class WorkspaceTestConnection(BaseModel):
    """Kết quả test connection."""
    workspace_id: int
    platform_type: str = "wordpress"
    wp_connected: bool = False
    wp_user: Optional[str] = None
    wp_error: Optional[str] = None
    nextjs_connected: bool = False
    nextjs_error: Optional[str] = None
    news_connected: bool = False
    news_error: Optional[str] = None
    telegram_connected: bool = False
    telegram_error: Optional[str] = None
