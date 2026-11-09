"""
GenSeo AI — AI Co-Pilot Pydantic Schemas  ★  Module 2B v3.0
=============================================================
Request / Response models for AI SEO Co-Pilot Auto-Fix Engine.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class FixType(str, Enum):
    """Loại issue cần AI fix."""
    TITLE = "title"
    META_DESCRIPTION = "meta_description"
    HEADINGS = "headings"
    IMAGE_ALT = "image_alt"
    SCHEMA_MARKUP = "schema_markup"
    INTERNAL_LINKS = "internal_links"
    CORE_WEB_VITALS = "cwv"


class IssuePriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------

class CoPilotFixRequest(BaseModel):
    """Request cho AI Co-Pilot fix."""
    fix_type: FixType
    url: str = Field(..., description="URL đang audit")
    primary_keyword: Optional[str] = Field(None, description="Từ khóa chính")
    search_intent: Optional[str] = Field(None, description="Search intent")

    # Title fix context
    current_title: Optional[str] = None
    brand_name: Optional[str] = None

    # Meta desc fix context
    current_meta_desc: Optional[str] = None

    # Heading fix context
    current_headings: Optional[list[dict]] = Field(
        None, description="[{level: 'h1', text: '...'}]"
    )

    # Image alt fix context
    images: Optional[list[dict]] = Field(
        None, description="[{src: '...', current_alt: '...', filename: '...'}]"
    )
    page_context: Optional[str] = Field(None, description="Tóm tắt nội dung trang")

    # Schema fix context
    page_type: Optional[str] = Field(None, description="article/product/service/homepage")
    existing_schemas: Optional[list[str]] = None
    page_title: Optional[str] = None
    author_name: Optional[str] = None

    # Internal links fix context
    sitemap_urls: Optional[list[str]] = Field(
        None, description="Danh sách URL nội bộ hiện có"
    )

    # CWV fix context
    cwv_data: Optional[dict] = Field(
        None, description="Data từ PageSpeed API"
    )


# ---------------------------------------------------------------------------
# Fix Results — khác nhau cho từng loại issue
# ---------------------------------------------------------------------------

class TitleOption(BaseModel):
    """Một phương án title."""
    label: str = Field(..., description="Keyword-first / Question-based / Power word")
    title: str
    char_count: int
    is_valid_length: bool = True


class TitleFixResult(BaseModel):
    options: list[TitleOption] = Field(default_factory=list)
    current_score: int = Field(0, description="Điểm hiện tại /8")
    predicted_score: int = Field(8, description="Mức điểm điển hình sau khi fix /8 (rubric theo loại fix)")
    explanation: str = ""


class MetaDescOption(BaseModel):
    label: str = Field(..., description="Benefit-led / Problem-solution")
    description: str
    char_count: int
    is_valid_length: bool = True


class MetaDescFixResult(BaseModel):
    options: list[MetaDescOption] = Field(default_factory=list)
    current_score: int = Field(0, description="Điểm hiện tại /7")
    predicted_score: int = Field(7, description="Mức điểm điển hình sau khi fix /7 (rubric theo loại fix)")
    explanation: str = ""


class HeadingFixResult(BaseModel):
    restructured: list[dict] = Field(
        default_factory=list,
        description="[{level: 'h1', text: '...'}, {level: 'h2', text: '...'}]"
    )
    current_score: int = 0
    predicted_score: int = 8
    explanation: str = ""


class AltTextSuggestion(BaseModel):
    filename: str
    src: str = ""
    current_alt: str = ""
    suggested_alt: str = ""


class AltTextFixResult(BaseModel):
    suggestions: list[AltTextSuggestion] = Field(default_factory=list)
    current_score: int = 0
    predicted_score: int = 4
    explanation: str = ""


class SchemaFixResult(BaseModel):
    schema_json_ld: str = Field("", description="JSON-LD code hoàn chỉnh")
    schema_type: str = ""
    includes_faq: bool = False
    faq_schema: Optional[str] = Field(None, description="FAQ Schema riêng")
    current_score: int = 0
    predicted_score: int = 10
    explanation: str = ""


class InternalLinkSuggestion(BaseModel):
    anchor_text: str
    target_url: str
    placement: str = Field("", description="Vị trí đặt link trong bài")


class InternalLinkFixResult(BaseModel):
    suggestions: list[InternalLinkSuggestion] = Field(default_factory=list)
    current_score: int = 0
    predicted_score: int = 3
    explanation: str = ""


class CWVFixItem(BaseModel):
    priority: IssuePriority
    title: str
    description: str
    code_snippet: Optional[str] = None
    impact: str = ""
    effort: str = ""


class CWVFixResult(BaseModel):
    fixes: list[CWVFixItem] = Field(default_factory=list)
    current_score: int = 0
    predicted_score: int = 25
    explanation: str = ""


# ---------------------------------------------------------------------------
# Score Simulator
# ---------------------------------------------------------------------------

class LayerScore(BaseModel):
    """Điểm một tầng."""
    layer: str
    label: str
    current: int
    predicted: int
    max_score: int
    delta: int = 0


class ScoreSimulatorRequest(BaseModel):
    url: str
    layer_scores: dict[str, int] = Field(
        ..., description="{crawlability: 20, on_page: 15, cwv: 18, schema: 5}"
    )
    fixes_applied: list[FixType] = Field(
        default_factory=list,
        description="Loại fix đã áp dụng"
    )


class ScoreSimulatorResult(BaseModel):
    layers: list[LayerScore] = Field(default_factory=list)
    current_total: int = 0
    predicted_total: int = 0
    delta: int = 0
    grade_before: str = "F"
    grade_after: str = "F"


# ---------------------------------------------------------------------------
# Unified Response
# ---------------------------------------------------------------------------

class CoPilotFixResponse(BaseModel):
    """Unified response cho mọi loại fix."""
    success: bool = True
    fix_type: FixType
    url: str = ""

    # Specific results — chỉ 1 trong số này sẽ có data
    title_fix: Optional[TitleFixResult] = None
    meta_desc_fix: Optional[MetaDescFixResult] = None
    heading_fix: Optional[HeadingFixResult] = None
    alt_text_fix: Optional[AltTextFixResult] = None
    schema_fix: Optional[SchemaFixResult] = None
    internal_link_fix: Optional[InternalLinkFixResult] = None
    cwv_fix: Optional[CWVFixResult] = None

    # Score impact
    score_before: int = 0
    score_after: int = 0
    score_delta: int = Field(
        0,
        description="Mức cải thiện điểm ĐIỂN HÌNH của loại fix này (rubric cố định "
                    "theo fix_type), KHÔNG phải số đo riêng cho trang này. "
                    "Xem is_typical_estimate.",
    )
    # True = score_delta là hằng số theo loại fix, không được tính từ dữ liệu
    # thật của trang đang xử lý. UI phải hiển thị là "mức điển hình", không
    # phải "dự đoán cho trang này". Khi nào tính được delta thật theo trang
    # (vd từ dữ liệu Lighthouse/CWV thật), set False.
    is_typical_estimate: bool = Field(
        True,
        description="True = con số là mức điển hình theo loại fix, không phải đo riêng cho trang này",
    )

    error: Optional[str] = None
