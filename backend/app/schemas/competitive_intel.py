"""
GenSeo AI — Competitive Intelligence Schemas  ★  Module 14
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ═══════════ 14A — Competitor Watch ═══════════

class CompetitorWatchOut(BaseModel):
    id: int
    competitor_domain: str
    competitor_name: Optional[str] = None
    content_title: Optional[str] = None
    content_url: Optional[str] = None
    matched_cluster: Optional[str] = None
    matched_keyword: Optional[str] = None
    strengths: Optional[list] = None
    weaknesses: Optional[list] = None
    gap_opportunities: Optional[list] = None
    word_count: int = 0
    alert_priority: str = "medium"
    alert_sent: bool = False
    published_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class AddCompetitorRequest(BaseModel):
    workspace_id: int
    competitor_domain: str
    competitor_name: str = ""
    rss_url: str = ""
    sitemap_url: str = ""

class ScanCompetitorRequest(BaseModel):
    workspace_id: int
    competitor_domain: str = ""


# ═══════════ 14B — SERP Share of Voice ═══════════

class SerpSOVOut(BaseModel):
    id: int
    period: Optional[str] = None
    total_keywords: int = 0
    your_rankings: int = 0
    your_sov_percent: float = 0.0
    competitors: Optional[list] = None
    keyword_breakdown: Optional[list] = None
    sov_change: float = 0.0
    trend_direction: str = "stable"
    class Config:
        from_attributes = True

class CalculateSOVRequest(BaseModel):
    workspace_id: int
    period: str = ""


# ═══════════ 14C — Keyword Trends ═══════════

class KeywordTrendOut(BaseModel):
    id: int
    keyword: str
    cluster: Optional[str] = None
    current_volume: int | None = None
    previous_volume: int | None = None
    volume_change_pct: float = 0.0
    google_trends_score: int = 0
    trend_direction: str = "stable"
    current_kd: int | None = None
    predicted_kd_30d: int | None = None
    opportunity_window: Optional[str] = None
    class Config:
        from_attributes = True

class ScanTrendsRequest(BaseModel):
    workspace_id: int
    keywords: list[str] = []


# ═══════════ 14D — Content Gap ═══════════

class ContentGapOut(BaseModel):
    id: int
    keyword: str
    search_volume: int = 0
    keyword_difficulty: int = 0
    competitor_domain: Optional[str] = None
    competitor_url: Optional[str] = None
    competitor_rank: int = 0
    your_rank: int = 0
    priority_score: float = 0.0
    traffic_potential: int = 0
    status: str = "discovered"
    queued_to_calendar: bool = False
    class Config:
        from_attributes = True

class FindGapsRequest(BaseModel):
    workspace_id: int
    competitor_domain: str = ""

class QueueGapRequest(BaseModel):
    gap_id: int
