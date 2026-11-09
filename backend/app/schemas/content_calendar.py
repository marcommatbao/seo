"""
GenSeo AI — Content Calendar Schemas  ★  v8.0
================================================
Pydantic schemas for Content Calendar API.
Status pipeline, team assignment, drag-drop, bulk ops.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional, List

from pydantic import BaseModel, Field


# ══════════════════════════════════════════════════════════════════════
#  CONSTANTS — Status & Color Maps
# ══════════════════════════════════════════════════════════════════════

VALID_STATUSES = [
    "idea", "outline", "writing",
    "review", "scheduled", "published",
    "cancelled",
]

STATUS_LABELS = {
    "idea":      "Ý tưởng",
    "outline":   "Outline",
    "writing":   "Đang viết",
    "review":    "Chờ review",
    "scheduled": "Đã lên lịch",
    "published": "Đã đăng",
    "cancelled": "Đã hủy",
}

STATUS_COLORS = {
    "idea":      "#6b7280",   # gray
    "outline":   "#8b5cf6",   # purple
    "writing":   "#3b82f6",   # blue
    "review":    "#f59e0b",   # amber
    "scheduled": "#10b981",   # emerald
    "published": "#4ade80",   # green
    "cancelled": "#ef4444",   # red
}

STATUS_ICONS = {
    "idea":      "Lightbulb",
    "outline":   "FileText",
    "writing":   "Pen",
    "review":    "Eye",
    "scheduled": "Calendar",
    "published": "Check",
    "cancelled": "X",
}

PAGE_TYPE_COLORS = {
    "blog":       "#4ade80",
    "service":    "#60a5fa",
    "product":    "#f97316",
    "landing":    "#a78bfa",
    "case_study": "#f472b6",
    "news":       "#fbbf24",
}

PRIORITY_COLORS = {
    "low":    "#6b7280",
    "medium": "#3b82f6",
    "high":   "#f97316",
    "urgent": "#ef4444",
}


# ══════════════════════════════════════════════════════════════════════
#  REQUEST SCHEMAS
# ══════════════════════════════════════════════════════════════════════

class ContentItemCreate(BaseModel):
    """Tạo bài mới trên Calendar."""
    title: str
    description: Optional[str] = None
    page_type: str = "blog"
    content_type: str = "article"
    status: str = "idea"
    priority: str = "medium"
    scheduled_date: Optional[date] = None
    scheduled_time: Optional[str] = None
    deadline_date: Optional[date] = None
    target_keyword: Optional[str] = None
    target_url: Optional[str] = None
    assigned_to: Optional[int] = None
    assigned_to_name: Optional[str] = None
    reviewer_id: Optional[int] = None
    reviewer_name: Optional[str] = None
    notes: Optional[str] = None
    tags: List[str] = []
    labels: List[str] = []
    word_count_target: int = 1000
    search_volume: int = 0
    difficulty: int = 0
    estimated_traffic: int = 0
    source: str = "manual"
    article_id: Optional[str] = None
    cluster_id: Optional[int] = None


class ContentItemUpdate(BaseModel):
    """Partial update bài viết."""
    title: Optional[str] = None
    description: Optional[str] = None
    slug: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    page_type: Optional[str] = None
    content_type: Optional[str] = None
    scheduled_date: Optional[date] = None
    scheduled_time: Optional[str] = None
    deadline_date: Optional[date] = None
    assigned_to: Optional[int] = None
    assigned_to_name: Optional[str] = None
    reviewer_id: Optional[int] = None
    reviewer_name: Optional[str] = None
    target_keyword: Optional[str] = None
    target_url: Optional[str] = None
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    labels: Optional[List[str]] = None
    word_count_target: Optional[int] = None
    word_count_actual: Optional[int] = None
    published_url: Optional[str] = None
    published_at: Optional[datetime] = None


class DragDropUpdate(BaseModel):
    """Khi user kéo thả bài sang ngày khác."""
    item_id: int
    new_date: date
    new_status: Optional[str] = None


class BulkStatusUpdate(BaseModel):
    """Cập nhật status nhiều bài cùng lúc."""
    item_ids: List[int]
    new_status: str


class BulkAssignUpdate(BaseModel):
    """Assign nhiều bài cho 1 writer."""
    item_ids: List[int]
    assigned_to: int
    assigned_to_name: Optional[str] = None


class CommentCreate(BaseModel):
    """Thêm comment vào bài viết."""
    content: str
    author_name: Optional[str] = None


class AutoPopulateRequest(BaseModel):
    """Tự động populate calendar từ Cluster Plan."""
    workspace_id: int
    month: str = Field(..., description="YYYY-MM", pattern=r"^\d{4}-\d{2}$")
    cluster_ids: List[int] = Field(default=[], description="Cluster IDs cần populate. Rỗng = tất cả")
    auto_schedule: bool = True
    auto_assign: bool = False


class CalendarSettingsUpdate(BaseModel):
    """Cập nhật settings calendar."""
    working_days: Optional[List[int]] = None
    target_per_week: Optional[int] = None
    default_publish_time: Optional[str] = None
    default_deadline_days: Optional[int] = None
    auto_populate: Optional[bool] = None
    color_blog: Optional[str] = None
    color_service: Optional[str] = None
    color_product: Optional[str] = None
    color_landing: Optional[str] = None
    color_case_study: Optional[str] = None
    color_news: Optional[str] = None


# ══════════════════════════════════════════════════════════════════════
#  RESPONSE SCHEMAS
# ══════════════════════════════════════════════════════════════════════

class ContentItemResponse(BaseModel):
    """Response cho 1 ContentItem."""
    id: int
    workspace_id: int
    title: str
    slug: Optional[str] = None
    description: Optional[str] = None
    source: str = "manual"
    article_id: Optional[str] = None
    cluster_id: Optional[int] = None
    target_keyword: Optional[str] = None

    page_type: str = "blog"
    content_type: str = "article"
    status: str = "idea"
    status_label: str = ""
    status_color: str = "#6b7280"
    status_icon: str = "Lightbulb"
    page_type_color: str = "#4ade80"
    priority: str = "medium"
    priority_color: str = "#3b82f6"

    scheduled_date: Optional[date] = None
    scheduled_time: Optional[str] = None
    published_at: Optional[datetime] = None
    deadline_date: Optional[date] = None
    is_overdue: bool = False

    created_by: Optional[int] = None
    assigned_to: Optional[int] = None
    assigned_to_name: Optional[str] = None
    reviewer_id: Optional[int] = None
    reviewer_name: Optional[str] = None

    target_url: Optional[str] = None
    estimated_traffic: int = 0
    difficulty: int = 0
    search_volume: int = 0

    notes: Optional[str] = None
    tags: List[str] = []
    labels: List[str] = []

    word_count_target: int = 1000
    word_count_actual: int = 0
    published_url: Optional[str] = None
    actual_clicks: int = 0
    actual_impr: int = 0
    actual_position: float = 0.0

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_model(cls, item) -> "ContentItemResponse":
        """Build response from SQLAlchemy model with computed fields."""
        d = item.to_dict()
        d["status_label"] = STATUS_LABELS.get(item.status, item.status)
        d["status_color"] = STATUS_COLORS.get(item.status, "#6b7280")
        d["status_icon"] = STATUS_ICONS.get(item.status, "Lightbulb")
        d["page_type_color"] = PAGE_TYPE_COLORS.get(item.page_type, "#6b7280")
        d["priority_color"] = PRIORITY_COLORS.get(item.priority, "#3b82f6")
        return cls(**d)


class CalendarDayResponse(BaseModel):
    """Response cho 1 ngày trên calendar."""
    date: date
    is_current_month: bool = True
    is_today: bool = False
    is_working_day: bool = True
    items: List[ContentItemResponse] = []
    overdue_count: int = 0


class CalendarMonthResponse(BaseModel):
    """Response cho Monthly view."""
    workspace_id: int
    year: int
    month: int
    month_label: str = ""
    weeks: List[List[CalendarDayResponse]] = []
    stats: "MonthStats"


class MonthStats(BaseModel):
    """Thống kê tháng."""
    total: int = 0
    idea: int = 0
    outline: int = 0
    writing: int = 0
    review: int = 0
    scheduled: int = 0
    published: int = 0
    cancelled: int = 0
    overdue: int = 0
    target: int = 0


class StatusHistoryResponse(BaseModel):
    """Response cho 1 lần thay đổi status."""
    id: int
    from_status: Optional[str] = None
    to_status: str
    from_label: Optional[str] = None
    to_label: str = ""
    changed_by: Optional[int] = None
    changed_at: Optional[datetime] = None
    note: Optional[str] = None

    class Config:
        from_attributes = True


class CommentResponse(BaseModel):
    """Response cho 1 comment."""
    id: int
    item_id: int
    author_id: Optional[int] = None
    author_name: Optional[str] = None
    content: str
    is_resolved: bool = False
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CalendarSettingsResponse(BaseModel):
    """Response cho settings."""
    id: int
    workspace_id: int
    working_days: List[int] = [1, 2, 3, 4, 5]
    target_per_week: int = 3
    default_publish_time: str = "09:00"
    default_deadline_days: int = 2
    auto_populate: bool = True

    color_blog: str = "#4ade80"
    color_service: str = "#60a5fa"
    color_product: str = "#f97316"
    color_landing: str = "#a78bfa"
    color_case_study: str = "#f472b6"
    color_news: str = "#fbbf24"

    class Config:
        from_attributes = True


class PipelineStageResponse(BaseModel):
    """Pipeline Kanban view — 1 column."""
    status: str
    label: str
    color: str
    icon: str
    count: int = 0
    items: List[ContentItemResponse] = []


class PipelineResponse(BaseModel):
    """Full Kanban pipeline."""
    workspace_id: int
    stages: List[PipelineStageResponse] = []
    total: int = 0
