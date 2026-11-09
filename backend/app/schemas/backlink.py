"""
GenSeo AI — Backlink Schemas  ★  Module 7 v6.0
=================================================
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ── Response Models ──────────────────────────────────────────────────

class BacklinkProfileResponse(BaseModel):
    workspace_id: int
    total_backlinks: int = 0
    referring_domains: int = 0
    new_links_7d: int = 0
    lost_links_7d: int = 0
    dofollow_pct: float = 0
    nofollow_pct: float = 0
    dr_0_20_pct: float = 0
    dr_21_50_pct: float = 0
    dr_51_80_pct: float = 0
    dr_81_plus_pct: float = 0
    anchor_branded_pct: float = 0
    anchor_naked_url_pct: float = 0
    anchor_generic_pct: float = 0
    health_score: int = 0
    link_diversity_score: int = 0
    anchor_score: int = 0
    dr_quality_score: int = 0
    ratio_score: int = 0
    scanned_at: Optional[datetime] = None
    next_scan_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BacklinkEntryResponse(BaseModel):
    id: int
    source_url: str
    source_domain: str
    target_url: str
    anchor_text: Optional[str] = None
    domain_rating: int = 0
    link_type: str = "dofollow"
    entry_type: str = "existing"
    lost_reason: Optional[str] = None
    ai_quality_label: Optional[str] = None  # A | B | C | D
    ai_analysis: Optional[str] = None
    ai_scored: bool = False  # False = hạng suy từ Domain Rating, không phải đánh giá AI
    first_seen: Optional[datetime] = None
    lost_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ToxicLinkResponse(BaseModel):
    id: int
    source_url: str
    source_domain: str
    target_url: str
    domain_rating: int = 0
    spam_score: int = 0
    toxic_reason: Optional[str] = None
    disavow_recommended: bool = False
    detected_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BacklinkDashboardResponse(BaseModel):
    profile: Optional[BacklinkProfileResponse] = None
    new_links: list[BacklinkEntryResponse] = []
    lost_links: list[BacklinkEntryResponse] = []
    toxic_links: list[ToxicLinkResponse] = []
    total_new: int = 0
    total_lost: int = 0
    total_toxic: int = 0


class CompetitorGapEntry(BaseModel):
    source_domain: str
    domain_rating: int = 0
    links_to_competitors: list[str] = []
    opportunity_level: str = "medium"


class CompetitorGapResponse(BaseModel):
    workspace_id: int
    gaps: list[CompetitorGapEntry] = []
    total_opportunities: int = 0


class DisavowFileResponse(BaseModel):
    workspace_id: int
    content: str
    total_domains: int = 0
    total_urls: int = 0


class OutreachEmailResponse(BaseModel):
    subject: str
    body: str
    target_domain: str
    lost_link_url: str


# ── Request Models ───────────────────────────────────────────────────

class ScanBacklinksRequest(BaseModel):
    workspace_id: int


class CompetitorGapRequest(BaseModel):
    workspace_id: int
    competitor_domains: list[str] = []


class OutreachRequest(BaseModel):
    workspace_id: int
    source_domain: str
    target_url: str
    lost_link_url: str
