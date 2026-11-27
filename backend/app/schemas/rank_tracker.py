"""
GenSeo AI — Rank Tracker Schemas  ★  Module 8 v6.0
=====================================================
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ── Response Models ──────────────────────────────────────────────────

class TrackedKeywordResponse(BaseModel):
    id: int
    workspace_id: int
    keyword: str
    cluster_id: Optional[int] = None
    cluster_name: Optional[str] = None
    is_pillar: bool = False
    current_position: Optional[int] = None
    previous_position: Optional[int] = None
    best_position: Optional[int] = None
    change_7d: int = 0
    change_30d: int = 0
    search_volume: int = 0
    device: str = "desktop"
    ranking_url: Optional[str] = None
    has_featured_snippet: bool = False
    featured_snippet_owner: Optional[str] = None
    has_paa: bool = False
    paa_count: int = 0
    has_image_pack: bool = False
    last_checked: Optional[datetime] = None

    class Config:
        from_attributes = True


class RankHistoryEntry(BaseModel):
    position: Optional[int] = None
    checked_at: Optional[datetime] = None
    ranking_url: Optional[str] = None
    serp_features: Optional[dict] = None


class RankHistoryResponse(BaseModel):
    keyword: str
    history: list[RankHistoryEntry] = []
    total_entries: int = 0


class CompetitorRankResponse(BaseModel):
    competitor_domain: str
    keyword: str
    position: Optional[int] = None
    ranking_url: Optional[str] = None

    class Config:
        from_attributes = True


class RankComparisonResponse(BaseModel):
    keyword: str
    your_position: Optional[int] = None
    competitors: list[CompetitorRankResponse] = []


class RankDashboardResponse(BaseModel):
    workspace_id: int
    total_tracked: int = 0
    top_3_count: int = 0
    top_10_count: int = 0
    top_20_count: int = 0
    outside_20: int = 0
    avg_position: float = 0.0
    improving_count: int = 0
    declining_count: int = 0
    stable_count: int = 0
    best_mover: Optional[TrackedKeywordResponse] = None
    worst_mover: Optional[TrackedKeywordResponse] = None
    keywords: list[TrackedKeywordResponse] = []


class SERPFeatureOpportunity(BaseModel):
    keyword: str
    feature_type: str
    status: str  # owned | competitor | unclaimed
    current_owner: Optional[str] = None
    action_suggestion: Optional[str] = None


class SERPFeaturesResponse(BaseModel):
    workspace_id: int
    opportunities: list[SERPFeatureOpportunity] = []
    total_owned: int = 0
    total_competitor: int = 0


# ── Request Models ───────────────────────────────────────────────────

class AddKeywordsRequest(BaseModel):
    workspace_id: int
    keywords: list[str] = []
    auto_import_pillars: bool = False
    device: str = "desktop"
    location: str = "Vietnam"
    # Service-group tags applied to ALL keywords in this request (manual add
    # with a chosen group).
    tags: list[str] = []
    # Per-keyword group map {keyword: ["group"]} — file import where each
    # keyword has its own "Nhóm Dịch vụ" column.
    keyword_tags: dict[str, list[str]] = {}


class CheckRanksRequest(BaseModel):
    workspace_id: int
    keyword_ids: list[int] = []

class CheckRanksManualRequest(BaseModel):
    site: str
    keywords: list[str] = []


class CompetitorCompareRequest(BaseModel):
    workspace_id: int
    competitor_domains: list[str] = []

class AddAnnotationRequest(BaseModel):
    workspace_id: int
    site: str
    keyword: Optional[str] = None
    annotation_date: datetime
    description: str
