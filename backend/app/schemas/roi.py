"""
GenSeo AI — ROI Intelligence Schemas  ★  Module 9 v6.0
========================================================
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ── Response Models ──────────────────────────────────────────────────

class TrafficOverview(BaseModel):
    workspace_id: int
    period: str = ""
    sessions: int = 0
    users: int = 0
    pageviews: int = 0
    avg_session_duration: float = 0.0
    bounce_rate: float = 0.0
    sessions_mom_pct: float = 0.0
    users_mom_pct: float = 0.0
    total_conversions: int = 0
    conversion_rate: float = 0.0
    total_revenue: float = 0.0
    revenue_mom_pct: float = 0.0


class ContentROIResponse(BaseModel):
    id: int
    url_path: str
    page_title: Optional[str] = None
    sessions_30d: int = 0
    users_30d: int = 0
    avg_time_on_page: float = 0.0
    scroll_depth_pct: float = 0.0
    conversions_30d: int = 0
    revenue_30d: float = 0.0
    seo_score: Optional[int] = None
    current_rank: Optional[int] = None
    backlinks_count: int = 0
    traffic_score: int = 0
    engagement_score: int = 0
    conversion_score: int = 0
    revenue_score: int = 0
    roi_score: int = 0
    roi_label: str = "average"

    class Config:
        from_attributes = True


class ClusterROIResponse(BaseModel):
    cluster_name: str
    total_sessions: int = 0
    total_conversions: int = 0
    conversion_rate: float = 0.0
    total_revenue: float = 0.0
    avg_seo_score: int = 0
    article_count: int = 0

    class Config:
        from_attributes = True


class ConversionFunnelResponse(BaseModel):
    workspace_id: int
    period: str = ""
    organic_sessions: int = 0
    engaged_sessions: int = 0
    engaged_rate: float = 0.0
    conversion_events: int = 0
    conversion_rate: float = 0.0
    estimated_revenue: float = 0.0


class KeywordROIResponse(BaseModel):
    keyword: str
    rank: Optional[int] = None
    sessions: int = 0
    revenue: float = 0.0
    rank_impact_estimate: Optional[str] = None


class ROIDashboardResponse(BaseModel):
    workspace_id: int
    traffic: Optional[TrafficOverview] = None
    funnel: Optional[ConversionFunnelResponse] = None
    top_content: list[ContentROIResponse] = []
    cluster_roi: list[ClusterROIResponse] = []
    keyword_roi: list[KeywordROIResponse] = []
    ai_insights: list[str] = []


class MonthlyReportResponse(BaseModel):
    workspace_id: int
    period: str = ""
    executive_summary: str = ""
    top_wins: list[str] = []
    improvements_needed: list[str] = []
    next_month_plan: list[str] = []


# ── Request Models ───────────────────────────────────────────────────

class FetchTrafficRequest(BaseModel):
    workspace_id: int
    period: Optional[str] = None  # YYYY-MM, defaults to current


class GenerateReportRequest(BaseModel):
    workspace_id: int
    period: Optional[str] = None
