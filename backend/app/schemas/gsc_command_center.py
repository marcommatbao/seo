"""
GenSeo AI — GSC Command Center Schemas  ★  Module 15
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ═══════════ OAuth ═══════════

class GSCAccountOut(BaseModel):
    id: int
    alias: str
    email: Optional[str] = None
    site_url: Optional[str] = None
    is_active: bool = True
    last_sync_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class ConnectGSCRequest(BaseModel):
    workspace_id: int
    alias: str
    site_url: str = ""


# ═══════════ Snapshot (Dashboard) ═══════════

class GSCSnapshotOut(BaseModel):
    id: int
    workspace_id: int
    total_clicks: int = 0
    total_impressions: int = 0
    avg_ctr: float = 0.0
    avg_position: float = 0.0
    clicks_delta_pct: float = 0.0
    impressions_delta_pct: float = 0.0
    position_delta: float = 0.0
    indexed_urls: int = 0
    error_count: int = 0
    warning_count: int = 0
    decay_count: int = 0
    decay_critical: int = 0
    top_keywords: Optional[list] = None
    top_pages: Optional[list] = None
    coverage_errors: Optional[list] = None
    health_status: str = "healthy"
    class Config:
        from_attributes = True

class RefreshSnapshotRequest(BaseModel):
    workspace_id: int


# ═══════════ Keyword Rankings ═══════════

class KeywordRankingOut(BaseModel):
    id: int
    keyword: str
    url: Optional[str] = None
    clicks: int = 0
    impressions: int = 0
    ctr: float = 0.0
    position: float = 0.0
    position_delta: float = 0.0
    clicks_delta_pct: float = 0.0
    class Config:
        from_attributes = True


# ═══════════ Content Decay ═══════════

class ContentDecayOut(BaseModel):
    id: int
    url: str
    keyword: Optional[str] = None
    page_title: Optional[str] = None
    page_type: str = "other"
    clicks_current: int = 0
    clicks_previous: int = 0
    clicks_drop_pct: float = 0.0
    position_current: float = 0.0
    position_previous: float = 0.0
    position_drop: float = 0.0
    decay_score: float = 0.0
    severity: str = "medium"
    recommendation: Optional[str] = None
    is_resolved: bool = False
    class Config:
        from_attributes = True

class DetectDecayRequest(BaseModel):
    workspace_id: int
    site_url: str

class ResolveDecayRequest(BaseModel):
    decay_id: int
    action: str = "update"   # rewrite | update | redirect | ignore


# ═══════════ Index Submission ═══════════

class IndexSubmissionOut(BaseModel):
    id: int
    url: str
    submission_type: str = "URL_UPDATED"
    status: str = "submitted"
    daily_quota_used: int = 0
    daily_quota_limit: int = 200
    submitted_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class SubmitURLRequest(BaseModel):
    workspace_id: int
    url: str

class BulkSubmitRequest(BaseModel):
    workspace_id: int
    urls: list[str] = []

class SubmitSitemapRequest(BaseModel):
    workspace_id: int
    sitemap_url: str = ""
