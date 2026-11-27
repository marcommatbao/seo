"""
GenSeo AI — AI Analysis Pydantic Schemas
==========================================
Defines the structured output models for AI-powered SEO analysis.
These schemas match the exact JSON structure requested by the user.
"""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------

class ContentAnalysis(BaseModel):
    """Analysis of the content based on Google's E-E-A-T and Search Intent."""
    intent: str = Field(..., description="Phân loại: Informational / Transactional / Navigational / Commercial")
    audience: str = Field(..., description="Mô tả ngắn gọn đối tượng mục tiêu")
    evaluation: str = Field(..., description="Nhận xét tổng quan (khoảng 2-3 câu về cấu trúc và chiều sâu)")
    strengths: list[str] = Field(..., description="Danh sách các điểm mạnh")
    gaps: list[str] = Field(..., description="Danh sách các lỗ hổng")
    recommended_sections: list[str] = Field(..., description="Danh sách các Heading (H2/H3) nên bổ sung")
    keyword_opportunities: list[str] = Field(..., description="Danh sách các từ khóa cơ hội")

class AutoFix(BaseModel):
    """Automated fixes and suggestions for meta tags."""
    suggested_h1: str = Field(..., description="Đề xuất 1 thẻ H1 mới tối ưu hơn, chứa từ khóa")
    suggested_title: str = Field(..., description="Đề xuất Title mới dưới 60 ký tự, giật tít, tăng CTR")
    expected_impact: str = Field(..., description="Dự báo tác động")

# ---------------------------------------------------------------------------
# Top-level AI Response
# ---------------------------------------------------------------------------

class AIAnalysisRequest(BaseModel):
    """Request payload for AI analysis."""
    content: str = Field(
        ..., min_length=1, description="The page content (text or HTML) to analyze"
    )
    target_keyword: Optional[str] = Field(
        None, description="Primary keyword to optimise for"
    )
    current_title: Optional[str] = Field(
        None, description="Current <title> tag"
    )
    language: str = Field(
        default="vi", description="Content language code (vi, en, etc.)"
    )

class AIAnalysisResponse(BaseModel):
    """Complete AI analysis result — the JSON contract for the frontend."""
    success: bool = True
    analysis: ContentAnalysis
    auto_fix: AutoFix
