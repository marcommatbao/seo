"""
GenSeo AI — Link Building Tracker Schemas  ★  v2.0
=====================================================
Pydantic schemas for all Link Building models:
backlinks, outreach, broken links, competitor, velocity, import.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field


# ══════════════════════════════════════════════════════════════════════
#  CONSTANTS — Statuses, Colors, Labels
# ══════════════════════════════════════════════════════════════════════

LINK_STATUSES = {
    "active":   {"label": "Active",   "color": "#4ade80", "icon": "check-circle"},
    "lost":     {"label": "Lost",     "color": "#ef4444", "icon": "x-circle"},
    "broken":   {"label": "Broken",   "color": "#f97316", "icon": "alert-triangle"},
    "redirect": {"label": "Redirect", "color": "#f59e0b", "icon": "corner-up-right"},
    "pending":  {"label": "Pending",  "color": "#6b7280", "icon": "clock"},
}

OUTREACH_STATUSES = {
    "new":         {"label": "Mới",         "color": "#6b7280", "order": 0, "icon": "📋"},
    "researching": {"label": "Research",    "color": "#8b5cf6", "order": 1, "icon": "🔍"},
    "contacted":   {"label": "Đã liên hệ", "color": "#3b82f6", "order": 2, "icon": "📧"},
    "followed_up": {"label": "Follow-up",  "color": "#60a5fa", "order": 3, "icon": "↩️"},
    "replied":     {"label": "Đã reply",   "color": "#f59e0b", "order": 4, "icon": "💬"},
    "negotiating": {"label": "Đàm phán",   "color": "#f97316", "order": 5, "icon": "🤝"},
    "won":         {"label": "Thành công",  "color": "#4ade80", "order": 6, "icon": "✅"},
    "lost":        {"label": "Thất bại",   "color": "#ef4444", "order": 7, "icon": "❌"},
    "skipped":     {"label": "Bỏ qua",     "color": "#9ca3af", "order": 8, "icon": "⏭️"},
}

LINK_CATEGORIES = {
    "guest_post": {"label": "Guest Post",    "color": "#4ade80"},
    "directory":  {"label": "Directory",      "color": "#60a5fa"},
    "forum":      {"label": "Forum",          "color": "#a78bfa"},
    "social":     {"label": "Social",         "color": "#f472b6"},
    "news":       {"label": "News/Press",     "color": "#fbbf24"},
    "sponsor":    {"label": "Sponsored",      "color": "#f97316"},
    "resource":   {"label": "Resource Page",  "color": "#2dd4bf"},
    "niche_edit": {"label": "Niche Edit",     "color": "#818cf8"},
    "other":      {"label": "Other",          "color": "#6b7280"},
}

LINK_TYPES = {
    "dofollow":  {"label": "Dofollow",  "color": "#4ade80"},
    "nofollow":  {"label": "Nofollow",  "color": "#f59e0b"},
    "ugc":       {"label": "UGC",       "color": "#a78bfa"},
    "sponsored": {"label": "Sponsored", "color": "#f97316"},
}

FIX_STATUSES = {
    "unfixed":     {"label": "Chưa fix",   "color": "#ef4444"},
    "in_progress": {"label": "Đang xử lý", "color": "#f59e0b"},
    "fixed":       {"label": "Đã fix",     "color": "#4ade80"},
    "ignored":     {"label": "Bỏ qua",     "color": "#6b7280"},
}

VELOCITY_RISKS = {
    "safe":    {"label": "An toàn",  "color": "#4ade80"},
    "warning": {"label": "Cảnh báo", "color": "#f59e0b"},
    "danger":  {"label": "Nguy hiểm", "color": "#ef4444"},
}


# ── Helper ────────────────────────────────────────────────────────────

def calc_tier(dr: int) -> int:
    """Tính tier dựa trên Domain Rating."""
    if dr >= 50:
        return 1
    if dr >= 20:
        return 2
    return 3


# ══════════════════════════════════════════════════════════════════════
#  BACKLINK Schemas
# ══════════════════════════════════════════════════════════════════════

class BacklinkCreate(BaseModel):
    target_domain: str
    target_url: str
    source_url: str
    source_domain: str
    source_page_title: Optional[str] = None
    anchor_text: Optional[str] = None
    link_type: str = "unknown"
    status: str = "pending"
    domain_rating: int = 0
    domain_authority: int = 0
    spam_score: float = 0.0
    ref_domain_traffic: int = 0
    dr_tier: str = "low"
    is_vip: bool = False
    is_disavowed: bool = False
    is_spam: bool = False
    tags: list = []
    data_source: str = "manual"
    category: Optional[str] = None
    notes: Optional[str] = None
    first_seen_at: Optional[datetime] = None
    last_seen_at: Optional[datetime] = None

class BacklinkUpdate(BaseModel):
    target_domain: Optional[str] = None
    target_url: Optional[str] = None
    source_url: Optional[str] = None
    source_domain: Optional[str] = None
    source_page_title: Optional[str] = None
    anchor_text: Optional[str] = None
    link_type: Optional[str] = None
    status: Optional[str] = None
    domain_rating: Optional[int] = None
    domain_authority: Optional[int] = None
    spam_score: Optional[float] = None
    ref_domain_traffic: Optional[int] = None
    dr_tier: Optional[str] = None
    is_vip: Optional[bool] = None
    is_disavowed: Optional[bool] = None
    is_spam: Optional[bool] = None
    tags: Optional[list] = None
    data_source: Optional[str] = None
    category: Optional[str] = None
    notes: Optional[str] = None

class BacklinkOut(BaseModel):
    id: int
    workspace_id: int
    target_domain: str
    target_url: str
    source_url: str
    source_domain: str
    source_page_title: Optional[str] = None
    anchor_text: Optional[str] = None
    link_type: str
    status: str
    domain_rating: int = 0
    domain_authority: int = 0
    spam_score: float = 0.0
    ref_domain_traffic: int = 0
    dr_tier: str
    is_vip: bool = False
    is_disavowed: bool = False
    is_spam: bool = False
    tags: list = []
    data_source: str
    category: Optional[str] = None
    notes: Optional[str] = None
    first_seen_at: Optional[datetime] = None
    last_seen_at: Optional[datetime] = None
    lost_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class BacklinkHistoryOut(BaseModel):
    id: int
    backlink_id: int
    status: str
    link_type: str
    http_status: Optional[int] = None
    response_ms: Optional[int] = None
    anchor_text: Optional[str] = None
    checked_at: datetime
    check_source: Optional[str] = None

    class Config:
        from_attributes = True

class BacklinkAlertOut(BaseModel):
    id: int
    backlink_id: int
    alert_type: str
    severity: str
    message: str
    meta_data: dict = {}
    is_read: bool = False
    created_at: datetime

    class Config:
        from_attributes = True

class BulkBacklinkUpdate(BaseModel):
    link_ids: list[int]
    status: Optional[str] = None
    is_vip: Optional[bool] = None
    is_disavowed: Optional[bool] = None
    tags_add: Optional[list[str]] = None
    tags_remove: Optional[list[str]] = None

class ScheduleUpdate(BaseModel):
    weekly_enabled: bool = True
    daily_vip: bool = True

# ══════════════════════════════════════════════════════════════════════
#  OUTREACH CAMPAIGN Schemas
# ══════════════════════════════════════════════════════════════════════

class CampaignCreate(BaseModel):
    name: str
    description: Optional[str] = None
    goal: str = "backlink"
    target_keyword: Optional[str] = None
    target_niche: Optional[str] = None
    target_links: int = 10
    email_template_subject: Optional[str] = None
    email_template_body: Optional[str] = None
    followup_template_subject: Optional[str] = None
    followup_template_body: Optional[str] = None
    followup_days: int = 7
    max_followups: int = 2
    auto_followup: bool = True


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    goal: Optional[str] = None
    status: Optional[str] = None
    target_links: Optional[int] = None
    email_template_subject: Optional[str] = None
    email_template_body: Optional[str] = None
    followup_template_subject: Optional[str] = None
    followup_template_body: Optional[str] = None
    followup_days: Optional[int] = None
    max_followups: Optional[int] = None
    auto_followup: Optional[bool] = None


class CampaignOut(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    goal: str = "backlink"
    status: str = "active"
    target_keyword: Optional[str] = None
    target_niche: Optional[str] = None
    target_links: int = 10
    followup_days: int = 7
    max_followups: int = 2
    auto_followup: bool = True
    total_prospects: int = 0
    contacted_count: int = 0
    replied_count: int = 0
    won_count: int = 0
    lost_count: int = 0
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CampaignStatsOut(BaseModel):
    total_campaigns: int = 0
    active_campaigns: int = 0
    total_prospects: int = 0
    total_sent: int = 0
    total_opened: int = 0
    total_replied: int = 0
    total_won: int = 0
    open_rate: float = 0.0
    reply_rate: float = 0.0
    win_rate: float = 0.0


# ══════════════════════════════════════════════════════════════════════
#  OUTREACH PROSPECT Schemas
# ══════════════════════════════════════════════════════════════════════

class ProspectCreate(BaseModel):
    prospect_url: str
    prospect_domain: Optional[str] = None
    page_title: Optional[str] = None
    prospect_type: str = "guest_post"
    domain_rating: int = 0
    domain_authority: int = 0
    organic_traffic: int = 0
    traffic_estimate: int = 0
    spam_score: float = 0
    niche_relevance: float = 0.0
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_twitter: Optional[str] = None
    contact_linkedin: Optional[str] = None
    contact_source: Optional[str] = None
    broken_link_url: Optional[str] = None
    replacement_url: Optional[str] = None
    priority: str = "medium"
    notes: Optional[str] = None
    tags: list[str] = []
    assigned_to: Optional[int] = None


class ProspectUpdate(BaseModel):
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_twitter: Optional[str] = None
    contact_linkedin: Optional[str] = None
    priority: Optional[str] = None
    notes: Optional[str] = None
    tags: Optional[list[str]] = None
    assigned_to: Optional[int] = None


class ProspectStatusUpdate(BaseModel):
    status: str
    notes: Optional[str] = None
    link_url: Optional[str] = None
    link_type: Optional[str] = None


class ProspectSearchRequest(BaseModel):
    workspace_id: int
    keyword: str = ""
    competitor_domain: str = ""
    niche: str = ""
    dr_min: float = Field(default=20, ge=0, le=100)
    dr_max: float = Field(default=100, ge=0, le=100)
    min_traffic: int = 0
    limit: int = Field(default=20, ge=1, le=100)


class ProspectOut(BaseModel):
    id: int
    workspace_id: int
    campaign_id: int
    prospect_url: str
    prospect_domain: str
    page_title: Optional[str] = None
    prospect_type: str = "guest_post"
    domain_rating: int = 0
    domain_authority: int = 0
    organic_traffic: int = 0
    spam_score: float = 0
    niche_relevance: float = 0.0
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    status: str = "new"
    priority: str = "medium"
    emails_sent: int = 0
    link_url: Optional[str] = None
    link_type: Optional[str] = None
    notes: Optional[str] = None
    tags: list[str] = []
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════
#  OUTREACH EMAIL Schemas
# ══════════════════════════════════════════════════════════════════════

class SendEmailPayload(BaseModel):
    prospect_id: int
    subject: str
    body: str
    email_type: str = "initial"


class GenerateEmailRequest(BaseModel):
    prospect_id: int
    template_type: str = "guest_post"
    custom_value_prop: str = ""


class OutreachEmailOut(BaseModel):
    id: int
    prospect_id: int
    template_type: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    direction: str = "sent"
    email_type: str = "initial"
    sequence_step: int = 1
    status: str = "draft"
    is_opened: bool = False
    open_count: int = 0
    click_count: int = 0
    sent_at: Optional[datetime] = None
    opened_at: Optional[datetime] = None
    replied_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════
#  BROKEN LINK Schemas
# ══════════════════════════════════════════════════════════════════════

class BrokenLinkCreate(BaseModel):
    source_url: str
    broken_url: str
    anchor_text: Optional[str] = None
    link_type: str = "internal"
    http_status: Optional[int] = None
    error_type: Optional[str] = None
    fix_suggestion: Optional[str] = None
    notes: Optional[str] = None


class BrokenLinkUpdate(BaseModel):
    fix_status: Optional[str] = None
    fix_suggestion: Optional[str] = None
    assigned_to: Optional[int] = None
    notes: Optional[str] = None


class BrokenLinkOut(BaseModel):
    id: int
    workspace_id: int
    source_url: str
    broken_url: str
    anchor_text: Optional[str] = None
    link_type: str = "internal"
    http_status: Optional[int] = None
    error_type: Optional[str] = None
    fix_status: str = "unfixed"
    fix_suggestion: Optional[str] = None
    fixed_at: Optional[datetime] = None
    assigned_to: Optional[int] = None
    notes: Optional[str] = None
    first_found_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════
#  COMPETITOR Schemas
# ══════════════════════════════════════════════════════════════════════

class CompetitorCreate(BaseModel):
    domain: str
    label: Optional[str] = None
    domain_rating: int = 0
    domain_authority: int = 0


class CompetitorOut(BaseModel):
    id: int
    workspace_id: int
    domain: str
    label: Optional[str] = None
    domain_rating: int = 0
    domain_authority: int = 0
    total_backlinks: int = 0
    referring_domains: int = 0
    organic_traffic: int = 0
    last_synced_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CompetitorBacklinkOut(BaseModel):
    id: int
    competitor_id: int
    source_domain: str
    source_url: Optional[str] = None
    target_url: Optional[str] = None
    anchor_text: Optional[str] = None
    domain_rating: int = 0
    link_type: str = "dofollow"
    we_have_link: bool = False
    in_outreach: bool = False
    first_seen: Optional[date] = None

    class Config:
        from_attributes = True


class GapAnalysisOut(BaseModel):
    """
    Domains mà competitor có link nhưng mình chưa có.
    """
    source_domain: str
    competitors_with_link: int = 0
    avg_dr: float = 0.0
    our_link: bool = False
    in_outreach: bool = False


# ══════════════════════════════════════════════════════════════════════
#  LINK VELOCITY Schemas
# ══════════════════════════════════════════════════════════════════════

class LinkVelocityOut(BaseModel):
    id: int
    snapshot_date: Optional[date] = None
    period_type: str = "weekly"
    total_backlinks: int = 0
    referring_domains: int = 0
    dofollow_count: int = 0
    nofollow_count: int = 0
    gained_this_period: int = 0
    lost_this_period: int = 0
    net_links: int = 0
    velocity_per_day: float = 0.0
    avg_dr: float = 0.0
    tier1_count: int = 0
    tier2_count: int = 0
    tier3_count: int = 0
    velocity_risk: str = "safe"
    is_natural: bool = True
    spam_spike_detected: bool = False
    links_spam: int = 0

    class Config:
        from_attributes = True


class VelocitySummary(BaseModel):
    avg_links_per_week: float = 0.0
    current_velocity: float = 0.0
    risk_level: str = "safe"
    total_new_links_30d: int = 0
    total_lost_links_30d: int = 0
    net_30d: int = 0
    spam_alerts: int = 0
    history: list[LinkVelocityOut] = []


# ══════════════════════════════════════════════════════════════════════
#  IMPORT Schemas
# ══════════════════════════════════════════════════════════════════════

class ImportMapping(BaseModel):
    """
    Mapping CSV columns → model fields.
    User tự map khi upload.
    """
    source_url: Optional[str] = "Source URL"
    target_url: Optional[str] = "Target URL"
    anchor_text: Optional[str] = "Anchor"
    domain_rating: Optional[str] = "DR"
    link_type: Optional[str] = "Link type"
    first_seen_date: Optional[str] = "First seen"


class ImportJobOut(BaseModel):
    id: int
    source: Optional[str] = None
    status: str = "pending"
    total_rows: int = 0
    imported_count: int = 0
    skipped_count: int = 0
    error_count: int = 0
    file_name: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── CSV Import Format (Ahrefs) ────────────────────────────────────────

AHREFS_CSV_COLUMNS = {
    "Referring page URL": "source_url",
    "Referring page title": None,
    "Referring domains": None,
    "URL to": "target_url",
    "Anchor": "anchor_text",
    "Type": "link_type",
    "DR": "domain_rating",
    "UR": None,
    "Traffic": "referring_traffic",
    "First seen": "first_seen_date",
    "Lost": "lost_date",
    "Link type": "link_type",
}

MOZ_CSV_COLUMNS = {
    "Source URL": "source_url",
    "Target URL": "target_url",
    "Anchor Text": "anchor_text",
    "Domain Authority": "domain_authority",
    "Spam Score": "spam_score",
    "Link Type": "link_type",
}


# ══════════════════════════════════════════════════════════════════════
#  DASHBOARD SUMMARY — Aggregated stats for overview
# ══════════════════════════════════════════════════════════════════════

class LinkBuildingDashboard(BaseModel):
    """Top-level dashboard stats for Link Building page."""
    total_backlinks: int = 0
    active_links: int = 0
    lost_links: int = 0
    broken_links: int = 0
    referring_domains: int = 0
    avg_dr: float = 0.0
    dofollow_pct: float = 0.0
    tier1_count: int = 0
    tier2_count: int = 0
    tier3_count: int = 0
    gained_30d: int = 0
    lost_30d: int = 0
    velocity_risk: str = "safe"
    active_campaigns: int = 0
    total_prospects: int = 0
    won_prospects: int = 0
    unfixed_broken: int = 0
