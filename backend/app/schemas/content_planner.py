"""
GenSeo AI — Content Planner Schemas  ★  Module 16 v1.0
========================================================
Pydantic schemas for Content Planner:
  plans, items, briefs, comments, activities.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field


# ══════════════════════════════════════════════════════════════════════
#  CONSTANTS — Status pipeline, colors, labels
# ══════════════════════════════════════════════════════════════════════

PLAN_STATUSES = {
    "draft":     {"label": "Nháp",       "color": "#6b7280", "icon": "📝"},
    "active":    {"label": "Đang chạy",  "color": "#3b82f6", "icon": "🚀"},
    "completed": {"label": "Hoàn thành", "color": "#4ade80", "icon": "✅"},
}

ITEM_STATUSES = {
    "idea":       {"label": "Ý tưởng",     "color": "#a78bfa", "order": 0, "icon": "💡"},
    "researching":{"label": "Research",     "color": "#8b5cf6", "order": 1, "icon": "🔍"},
    "briefing":   {"label": "Tạo brief",   "color": "#60a5fa", "order": 2, "icon": "📋"},
    "writing":    {"label": "Đang viết",   "color": "#38bdf8", "order": 3, "icon": "✍️"},
    "reviewing":  {"label": "Chờ review",  "color": "#fbbf24", "order": 4, "icon": "👀"},
    "approved":   {"label": "Đã duyệt",   "color": "#f97316", "order": 5, "icon": "✔️"},
    "published":  {"label": "Đã đăng",    "color": "#4ade80", "order": 6, "icon": "🌐"},
    "archived":   {"label": "Lưu trữ",    "color": "#6b7280", "order": 7, "icon": "📦"},
}

CONTENT_TYPES = {
    "blog_post":       {"label": "Blog Post",       "color": "#4ade80"},
    "landing_page":    {"label": "Landing Page",     "color": "#60a5fa"},
    "product_page":    {"label": "Product Page",     "color": "#f97316"},
    "category_page":   {"label": "Category Page",    "color": "#a78bfa"},
    "comparison_page": {"label": "Comparison Page",  "color": "#f472b6"},
    "faq_page":        {"label": "FAQ Page",         "color": "#fbbf24"},
    "pillar_page":     {"label": "Pillar Page",      "color": "#2dd4bf"},
    "cluster_page":    {"label": "Cluster Page",     "color": "#818cf8"},
}

PRIORITIES = {
    "low":    {"label": "Low",    "color": "#6b7280"},
    "medium": {"label": "Medium", "color": "#3b82f6"},
    "high":   {"label": "High",   "color": "#f97316"},
    "urgent": {"label": "Urgent", "color": "#ef4444"},
}

FUNNEL_STAGES = {
    "tofu": {"label": "Top of Funnel",    "color": "#60a5fa"},
    "mofu": {"label": "Middle of Funnel", "color": "#f59e0b"},
    "bofu": {"label": "Bottom of Funnel", "color": "#4ade80"},
}

SEARCH_INTENTS = {
    "informational": {"label": "Informational", "color": "#60a5fa"},
    "navigational":  {"label": "Navigational",  "color": "#a78bfa"},
    "transactional": {"label": "Transactional", "color": "#4ade80"},
    "commercial":    {"label": "Commercial",    "color": "#f97316"},
}


# ── Helper: auto slug ─────────────────────────────────────────────────

def slugify(text: str) -> str:
    """Simple slug generator. Handles Vietnamese + English."""
    import re
    import unicodedata
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^\w\s-]", "", text.lower())
    text = re.sub(r"[-\s]+", "-", text).strip("-")
    return text[:500]


# ══════════════════════════════════════════════════════════════════════
#  CONTENT PLAN Schemas
# ══════════════════════════════════════════════════════════════════════

class ContentPlanCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=300)
    description: Optional[str] = None
    month: str = Field(..., pattern=r"^\d{4}-\d{2}$",
                       description="YYYY-MM format")
    target_posts: int = Field(default=10, ge=1, le=100)
    status: str = "draft"


class ContentPlanUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=300)
    description: Optional[str] = None
    month: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    target_posts: Optional[int] = Field(default=None, ge=1, le=100)
    status: Optional[str] = None


class ContentPlanOut(BaseModel):
    id: int
    workspace_id: int
    name: str
    description: Optional[str] = None
    month: str
    target_posts: int = 10
    status: str = "draft"
    # Computed fields (filled by route)
    total_items: int = 0
    items_by_status: dict = {}
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════
#  CONTENT ITEM Schemas
# ══════════════════════════════════════════════════════════════════════

class ContentItemCreate(BaseModel):
    plan_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=500)
    slug: Optional[str] = None
    content_type: str = "blog_post"
    status: str = "idea"
    priority: str = "medium"
    assigned_to: Optional[int] = None
    target_url: Optional[str] = None
    primary_keyword: Optional[str] = Field(default=None, max_length=200)
    target_keywords: list[str] = []
    word_count_target: int = Field(default=1500, ge=100, le=50000)
    publish_date: Optional[date] = None
    deadline: Optional[date] = None
    funnel_stage: Optional[str] = None
    search_intent: Optional[str] = None
    notes: Optional[str] = None
    tags: list[str] = []


class ContentItemUpdate(BaseModel):
    plan_id: Optional[int] = None
    title: Optional[str] = Field(default=None, max_length=500)
    slug: Optional[str] = None
    content_type: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_to: Optional[int] = None
    target_url: Optional[str] = None
    primary_keyword: Optional[str] = Field(default=None, max_length=200)
    target_keywords: Optional[list[str]] = None
    word_count_target: Optional[int] = Field(default=None, ge=100, le=50000)
    word_count_actual: Optional[int] = Field(default=None, ge=0)
    publish_date: Optional[date] = None
    deadline: Optional[date] = None
    funnel_stage: Optional[str] = None
    search_intent: Optional[str] = None
    notes: Optional[str] = None
    tags: Optional[list[str]] = None


class ContentItemBulkUpdate(BaseModel):
    """Bulk update multiple items at once."""
    item_ids: list[int] = Field(..., min_length=1)
    status: Optional[str] = None
    assigned_to: Optional[int] = None
    priority: Optional[str] = None
    deadline: Optional[date] = None

class SmartScheduleRequest(BaseModel):
    """Payload for AI Smart Scheduling."""
    workspace_id: int
    items: list[dict] = Field(..., description="List of unscheduled items")


class ContentItemOut(BaseModel):
    id: int
    plan_id: Optional[int] = None
    workspace_id: int
    title: str
    slug: Optional[str] = None
    content_type: str = "blog_post"
    content_type_label: str = ""
    content_type_color: str = ""
    status: str = "idea"
    status_label: str = ""
    status_color: str = ""
    status_order: int = 0
    priority: str = "medium"
    priority_label: str = ""
    priority_color: str = ""
    assigned_to: Optional[int] = None
    target_url: Optional[str] = None
    primary_keyword: Optional[str] = None
    target_keywords: list[str] = []
    word_count_target: int = 1500
    word_count_actual: int = 0
    word_count_progress: float = 0.0
    publish_date: Optional[date] = None
    deadline: Optional[date] = None
    is_overdue: bool = False
    days_until_deadline: Optional[int] = None
    funnel_stage: Optional[str] = None
    funnel_stage_label: str = ""
    search_intent: Optional[str] = None
    search_intent_label: str = ""
    notes: Optional[str] = None
    tags: list[str] = []
    has_brief: bool = False
    comment_count: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════
#  CONTENT BRIEF Schemas
# ══════════════════════════════════════════════════════════════════════

class OutlineNode(BaseModel):
    """Single outline node (H2/H3)."""
    level: str = "h2"
    text: str = ""
    children: list["OutlineNode"] = []


class FaqItem(BaseModel):
    """FAQ Q&A pair."""
    question: str = ""
    answer: str = ""


class InternalLinkSuggestion(BaseModel):
    """Internal link suggestion from AI."""
    anchor: str = ""
    topic: str = ""


class ContentBriefCreate(BaseModel):
    title: Optional[str] = None
    meta_description: Optional[str] = None
    target_keyword: Optional[str] = None
    secondary_keywords: list[str] = []
    outline: list[dict] = []
    competitor_urls: list[str] = []
    word_count_target: int = 1500
    tone_of_voice: Optional[str] = None
    target_audience: Optional[str] = None
    key_points: list[str] = []
    internal_links: list[str] = []
    faq_items: list[dict] = []
    generated_by: str = "manual"


class ContentBriefUpdate(BaseModel):
    title: Optional[str] = None
    meta_description: Optional[str] = None
    target_keyword: Optional[str] = None
    secondary_keywords: Optional[list[str]] = None
    outline: Optional[list[dict]] = None
    competitor_urls: Optional[list[str]] = None
    word_count_target: Optional[int] = None
    tone_of_voice: Optional[str] = None
    target_audience: Optional[str] = None
    key_points: Optional[list[str]] = None
    internal_links: Optional[list[str]] = None
    faq_items: Optional[list[dict]] = None


class ContentBriefOut(BaseModel):
    id: int
    item_id: int
    workspace_id: int
    title: Optional[str] = None
    meta_description: Optional[str] = None
    target_keyword: Optional[str] = None
    secondary_keywords: list[str] = []
    outline: list[dict] = []
    competitor_urls: list[str] = []
    word_count_target: int = 1500
    tone_of_voice: Optional[str] = None
    target_audience: Optional[str] = None
    key_points: list[str] = []
    internal_links: list[str] = []
    faq_items: list[dict] = []
    generated_by: str = "manual"
    ai_model: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class GenerateBriefRequest(BaseModel):
    """Request body for AI brief generation."""
    primary_keyword: str = Field(..., min_length=1)
    content_type: str = "blog_post"
    target_audience: Optional[str] = "SEO marketers và chủ doanh nghiệp"
    tone_of_voice: Optional[str] = "professional"
    word_count: int = Field(default=1500, ge=500, le=10000)
    competitor_urls: list[str] = []
    funnel_stage: Optional[str] = None
    search_intent: Optional[str] = None
    language: str = "vi"


# ══════════════════════════════════════════════════════════════════════
#  CONTENT COMMENT Schemas
# ══════════════════════════════════════════════════════════════════════

class ContentCommentCreate(BaseModel):
    comment: str = Field(..., min_length=1, max_length=5000)
    user_id: Optional[int] = None


class ContentCommentOut(BaseModel):
    id: int
    item_id: int
    user_id: Optional[int] = None
    comment: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════
#  CONTENT ACTIVITY Schemas
# ══════════════════════════════════════════════════════════════════════

class ContentActivityOut(BaseModel):
    id: int
    item_id: int
    user_id: Optional[int] = None
    action: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ══════════════════════════════════════════════════════════════════════
#  ANALYTICS Schemas
# ══════════════════════════════════════════════════════════════════════

class CalendarDayData(BaseModel):
    """Calendar data for a single day."""
    date: str
    items: list[ContentItemOut] = []
    count: int = 0


class ContentAnalytics(BaseModel):
    """Aggregated analytics for content planning."""
    total_items: int = 0
    items_by_status: dict = {}
    items_by_type: dict = {}
    items_by_priority: dict = {}
    items_by_funnel: dict = {}
    on_time_count: int = 0
    overdue_count: int = 0
    on_time_rate: float = 0.0
    total_word_count_target: int = 0
    total_word_count_actual: int = 0
    word_count_progress: float = 0.0
    productivity_by_assignee: list[dict] = []
    recent_activities: list[ContentActivityOut] = []


class KeywordSuggestion(BaseModel):
    """Keyword suggestion from keyword_rankings table."""
    keyword: str
    search_volume: int = 0
    difficulty: int = 0
    position: Optional[float] = None
    url: Optional[str] = None
    intent: Optional[str] = None


class ExportRequest(BaseModel):
    """Request body for CSV/Sheets export."""
    workspace_id: int
    plan_id: Optional[int] = None
    format: str = "csv"
    statuses: list[str] = []
    content_types: list[str] = []


# M2 internal evidence contract. Never reuse as provider/public content context.
import re
from typing import Literal
from urllib.parse import urlsplit, unquote
from pydantic import ConfigDict, field_validator, model_validator


class EvidenceStrict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator('*', mode='after')
    @classmethod
    def screen_text(cls, value, info):
        if isinstance(value, str):
            decoded = unquote(value)
            if (re.search(r'[\x00-\x1f<>@]', decoded) or
                    (re.search(r'\d[\d ()+.-]{7,}\d', decoded) and not
                     (info.field_name == 'reference' and re.fullmatch(r'[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}', decoded))) or
                    re.search(r'(?i)(/tmp/|/home/|bearer\s|password\s*[:=]|api[_-]?key\s*[:=])', decoded)):
                raise ValueError('Sensitive or unsupported text; use a short editorial summary without personal data')
        return value


class EvidenceSource(EvidenceStrict):
    kind: Literal['cdp_needs', 'cdp_issues', 'search_pages', 'search_queries', 'content_performance', 'geo_report', 'corpus_audit']
    reference: str = Field(min_length=1, max_length=120, pattern=r'^[A-Za-z0-9][A-Za-z0-9_.:#-]*$')
    status: Literal['ready', 'partial', 'unknown', 'blocked', 'stale'] = 'unknown'
    requested_start: Optional[date] = None
    requested_end: Optional[date] = None
    actual_start: Optional[date] = None
    actual_end: Optional[date] = None
    watermark: Optional[datetime] = None
    maximum_bytes_billed: Optional[int] = Field(default=None, strict=True, ge=0, le=52428800)
    row_limit: Optional[int] = Field(default=None, strict=True, ge=1, le=100)
    count: Optional[int] = Field(default=None, strict=True, ge=0, le=1000000)
    count_unit: Literal['source_rows', 'events', 'groups', 'observations', 'pages', 'unknown'] = 'unknown'
    completeness: Literal['partial', 'unknown', 'bounded_return'] = 'unknown'
    reason: Optional[str] = Field(default=None, max_length=240)

    @field_validator('watermark')
    @classmethod
    def timezone_required(cls, value):
        if value is not None and value.utcoffset() is None:
            raise ValueError('Watermark requires an explicit timezone')
        return value

    @model_validator(mode='after')
    def ordered(self):
        for a, b in [(self.requested_start, self.requested_end), (self.actual_start, self.actual_end)]:
            if (a is None) != (b is None) or (a and b and a > b):
                raise ValueError('Period needs both ordered dates or both null')
        if self.count is not None and self.count_unit == 'unknown':
            raise ValueError('Count requires a known unit')
        return self


class EvidenceReviewWrite(EvidenceStrict):
    version: int = Field(strict=True, ge=0)
    decision: Literal['update', 'create_candidate', 'consolidate_candidate', 'defer', 'technical_referral']
    confidence: Literal['observed', 'hypothesis', 'needs_review'] = 'needs_review'
    rationale: str = Field(min_length=1, max_length=800)
    priority_reason: str = Field(min_length=1, max_length=400)
    content_owner: Optional[str] = Field(default=None, max_length=100)
    effort_reason: Optional[str] = Field(default=None, max_length=240)
    sources: list[EvidenceSource] = Field(default_factory=list, max_length=12)
    public_urls: list[str] = Field(default_factory=list, max_length=12)

    @field_validator('public_urls')
    @classmethod
    def safe_links(cls, values):
        for value in values:
            u = urlsplit(value)
            if (len(value) > 600 or u.scheme != 'https' or u.hostname not in
                    {'matbao.net', 'www.matbao.net', 'wiki.matbao.net', 'matbao.in', 'www.matbao.in'} or
                    u.username or u.password or u.port or u.query or u.fragment or
                    re.search(r'[%@\x00-\x20\\<>]', unquote(value)) or
                    re.search(r'(?:\+?\d[\s().-]*){7,}', unquote(u.path))):
                raise ValueError('Use a public own-site HTTPS link without credentials, parameters or personal data')
        return values
