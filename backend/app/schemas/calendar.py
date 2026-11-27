"""
GenSeo AI — Calendar Schemas  ★  Module 6 v5.0
=================================================
Pydantic models for Content Calendar.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ══════════════════════════════════════════════════════════════════════
#  Request Models
# ══════════════════════════════════════════════════════════════════════

class CalendarTopicInput(BaseModel):
    """Một topic trong lịch tháng."""
    keyword: str
    cluster_id: Optional[int] = None
    cluster_name: Optional[str] = None
    content_type: str = "thong_tin"
    is_pillar: bool = False
    word_count_target: int = 1500
    preferred_date: Optional[str] = None  # YYYY-MM-DD nếu muốn chọn ngày


class CalendarCreateMonth(BaseModel):
    """Khởi tạo lịch đăng bài cho 1 tháng."""
    workspace_id: int
    month: str = Field(..., description="YYYY-MM, e.g. 2026-04", pattern=r"^\d{4}-\d{2}$")
    topics: list[CalendarTopicInput] = Field(
        default=[], description="Danh sách topics/keywords muốn đăng",
    )
    auto_schedule: bool = Field(True, description="AI tự phân bổ ngày giờ")


class BatchGenerateRequest(BaseModel):
    """Yêu cầu batch generate nội dung cho các entries."""
    workspace_id: int
    entry_ids: list[int] = Field(
        default=[], description="IDs của entries cần generate. Rỗng = tất cả entries chưa generate",
    )
    generate_images: bool = True
    inject_internal_links: bool = True


class ApproveEntriesRequest(BaseModel):
    """Approve entries để vào queue publish."""
    entry_ids: list[int] = Field(default=[], description="IDs cần approve. Rỗng = approve tất cả")
    workspace_id: int
    month: Optional[str] = None  # YYYY-MM, dùng khi approve all


class SmartFrequencyRequest(BaseModel):
    """AI đề xuất tần suất đăng bài."""
    workspace_id: int
    niche: Optional[str] = None
    competitor_domains: list[str] = []


class EntryUpdateRequest(BaseModel):
    """Chỉnh sửa nhanh 1 entry."""
    title: Optional[str] = None
    keyword: Optional[str] = None
    scheduled_date: Optional[str] = None
    content_html: Optional[str] = None
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    status: Optional[str] = None


# ══════════════════════════════════════════════════════════════════════
#  Response Models
# ══════════════════════════════════════════════════════════════════════

class InternalLinkItem(BaseModel):
    anchor_text: str
    target_url: str
    position: str = ""


class CalendarEntryResponse(BaseModel):
    """1 bài trong lịch."""
    id: int
    workspace_id: int
    title: str
    keyword: str
    cluster_id: Optional[int] = None
    cluster_name: Optional[str] = None
    content_type: str = "thong_tin"
    is_pillar: bool = False
    word_count_target: int = 1500

    scheduled_date: Optional[datetime] = None
    month: str = ""
    status: str = "draft"

    # Content (truncated in list view)
    has_content: bool = False
    meta_title: Optional[str] = None
    meta_description: Optional[str] = None
    focus_keyword: Optional[str] = None

    # Images
    featured_image_url: Optional[str] = None
    in_content_images: Optional[list] = None

    # Internal Links
    internal_links: Optional[list[InternalLinkItem]] = None

    # Scores
    seo_score: Optional[int] = None
    eeat_score: Optional[int] = None

    # Publish
    wp_post_id: Optional[int] = None
    wp_post_url: Optional[str] = None
    published_at: Optional[datetime] = None
    error_message: Optional[str] = None
    retry_count: int = 0

    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CalendarMonthResponse(BaseModel):
    """Tổng hợp lịch 1 tháng."""
    workspace_id: int
    month: str
    total_entries: int = 0
    draft_count: int = 0
    generated_count: int = 0
    approved_count: int = 0
    published_count: int = 0
    error_count: int = 0
    entries: list[CalendarEntryResponse] = []


class BatchGenerateResponse(BaseModel):
    """Kết quả batch generate."""
    success: bool = True
    total_requested: int = 0
    generated: int = 0
    failed: int = 0
    entries: list[CalendarEntryResponse] = []
    errors: list[str] = []


class FrequencyRecommendation(BaseModel):
    """AI đề xuất tần suất đăng bài."""
    workspace_id: int
    niche_competition: str = "medium"  # low/medium/high
    site_authority: str = "medium"
    recommended_posts_per_month: int = 15
    recommended_posts_per_week: int = 4
    pillar_ratio: str = "30%"
    supporting_ratio: str = "70%"
    best_publish_days: list[str] = ["Thứ 3", "Thứ 4", "Thứ 5"]
    best_publish_time: str = "08:00-10:00"
    reasoning: str = ""
    cluster_priorities: list[str] = []


class PublishQueueStatus(BaseModel):
    """Trạng thái queue publish."""
    workspace_id: int
    total_in_queue: int = 0
    next_publish: Optional[datetime] = None
    next_title: Optional[str] = None
    published_today: int = 0
    errors_today: int = 0
