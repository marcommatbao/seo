"""
GenSeo AI — GSC Command Center Models  ★  Module 15
=====================================================
OAuth Accounts | Snapshots | Content Decay | Index Submissions
"""

from __future__ import annotations

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean,
    DateTime, ForeignKey, JSON, func,
)
from app.models.database import Base
import enum


# ── Enums ─────────────────────────────────────────────────────

class IndexStatus(str, enum.Enum):
    indexed = "indexed"
    not_indexed = "not_indexed"
    pending = "pending"
    error = "error"
    deindexed = "deindexed"


class DecaySeverity(str, enum.Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class SubmissionStatus(str, enum.Enum):
    submitted = "submitted"
    success = "success"
    failed = "failed"
    rate_limited = "rate_limited"


class HealthStatus(str, enum.Enum):
    healthy = "healthy"
    warning = "warning"
    critical = "critical"


# ═══════════════════════════════════════════════════════════════
# GSC OAuth Account (Multi-Account)
# ═══════════════════════════════════════════════════════════════

class GSCAccount(Base):
    """Store encrypted OAuth credentials per GSC account."""
    __tablename__ = "gsc_accounts"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    alias = Column(String(100), nullable=False)           # "Agency Main", "Client X"
    email = Column(String(200))
    site_url = Column(String(500))                        # https://example.com/
    # Encrypted tokens
    refresh_token_encrypted = Column(Text)
    scopes = Column(JSON, default=[])
    # Status
    is_active = Column(Boolean, default=True)
    last_sync_at = Column(DateTime)
    token_expires_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# GSC Performance Snapshot (Unified Dashboard)
# ═══════════════════════════════════════════════════════════════

class GSCSnapshot(Base):
    """Cached performance data per workspace — refreshed every 6h."""
    __tablename__ = "gsc_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # Performance metrics
    total_clicks = Column(Integer, default=0)
    total_impressions = Column(Integer, default=0)
    avg_ctr = Column(Float, default=0.0)
    avg_position = Column(Float, default=0.0)
    # Deltas vs previous period
    clicks_delta_pct = Column(Float, default=0.0)
    impressions_delta_pct = Column(Float, default=0.0)
    position_delta = Column(Float, default=0.0)
    # Coverage
    indexed_urls = Column(Integer, default=0)
    error_count = Column(Integer, default=0)
    warning_count = Column(Integer, default=0)
    # Decay
    decay_count = Column(Integer, default=0)
    decay_critical = Column(Integer, default=0)
    # Top data (JSON arrays)
    top_keywords = Column(JSON, default=[])
    top_pages = Column(JSON, default=[])
    coverage_errors = Column(JSON, default=[])
    # Health
    health_status = Column(String(20), default="healthy")
    # Timestamps
    period_start = Column(DateTime)
    period_end = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# Content Decay Detection
# ═══════════════════════════════════════════════════════════════

class ContentDecay(Base):
    """Track content that is losing rankings/traffic over time."""
    __tablename__ = "content_decays"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # Article info
    url = Column(String(500), nullable=False)
    keyword = Column(String(300))
    page_title = Column(String(500))
    page_type = Column(String(50), default="other")     # blog | service | product | landing | tool | homepage
    # Metrics
    clicks_current = Column(Integer, default=0)
    clicks_previous = Column(Integer, default=0)
    clicks_drop_pct = Column(Float, default=0.0)
    position_current = Column(Float, default=0.0)
    position_previous = Column(Float, default=0.0)
    position_drop = Column(Float, default=0.0)
    # Decay scoring
    decay_score = Column(Float, default=0.0)
    severity = Column(String(20), default="medium")
    # AI recommendation
    recommendation = Column(Text)
    ai_analysis = Column(JSON, default={})             # Gemini analysis output
    # Status
    is_resolved = Column(Boolean, default=False)
    resolved_action = Column(String(50))               # "rewrite", "update", "redirect"
    detected_at = Column(DateTime, server_default=func.now())
    resolved_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# Index Submission Log
# ═══════════════════════════════════════════════════════════════

class IndexSubmission(Base):
    """Log all URL submission requests to Google Indexing API."""
    __tablename__ = "index_submissions"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # URL
    url = Column(String(500), nullable=False)
    submission_type = Column(String(30), default="URL_UPDATED")   # URL_UPDATED | URL_DELETED
    # Status
    status = Column(String(20), default="submitted")
    response_data = Column(JSON, default={})
    error_message = Column(Text)
    # Rate limit tracking
    daily_quota_used = Column(Integer, default=0)
    daily_quota_limit = Column(Integer, default=200)
    # Timestamps
    submitted_at = Column(DateTime, server_default=func.now())
    verified_at = Column(DateTime)                     # When confirmed indexed
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# Keyword Ranking Snapshot (for delta comparison)
# ═══════════════════════════════════════════════════════════════

class KeywordSnapshot(Base):
    """Historical keyword ranking data for trend analysis."""
    __tablename__ = "keyword_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    keyword = Column(String(300), nullable=False)
    url = Column(String(500))
    clicks = Column(Integer, default=0)
    impressions = Column(Integer, default=0)
    ctr = Column(Float, default=0.0)
    position = Column(Float, default=0.0)
    # Deltas
    position_delta = Column(Float, default=0.0)
    clicks_delta_pct = Column(Float, default=0.0)
    snapshot_date = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())
