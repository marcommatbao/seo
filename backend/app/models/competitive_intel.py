"""
GenSeo AI — Competitive Intelligence Models  ★  Module 14
==========================================================
14A: Competitor Content Radar   |  14B: SERP Share of Voice
14C: Predictive Keyword Trend   |  14D: Content Gap Auto-Queue
"""

from __future__ import annotations

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean,
    DateTime, ForeignKey, JSON, func,
)
from app.models.database import Base
import enum


# ── Enums ─────────────────────────────────────────────────────

class AlertPriority(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class TrendDirection(str, enum.Enum):
    rising = "rising"
    stable = "stable"
    declining = "declining"
    breakout = "breakout"


class GapStatus(str, enum.Enum):
    discovered = "discovered"
    queued = "queued"
    in_progress = "in_progress"
    published = "published"
    ignored = "ignored"


# ═══════════════════════════════════════════════════════════════
# 14A — Competitor Watch (Content Radar)
# ═══════════════════════════════════════════════════════════════

class CompetitorWatch(Base):
    """Monitor competitor content via RSS/Sitemap."""
    __tablename__ = "competitor_watches"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # Competitor info
    competitor_domain = Column(String(300), nullable=False)
    competitor_name = Column(String(200))
    rss_url = Column(String(500))
    sitemap_url = Column(String(500))
    # Published content detected
    content_title = Column(String(500))
    content_url = Column(String(500))
    matched_cluster = Column(String(200))          # Which of your clusters it matches
    matched_keyword = Column(String(200))
    # AI Analysis
    strengths = Column(JSON, default=[])            # Điểm mạnh
    weaknesses = Column(JSON, default=[])           # Điểm yếu
    gap_opportunities = Column(JSON, default=[])    # Gap opportunity
    word_count = Column(Integer, default=0)
    # Alert
    alert_sent = Column(Boolean, default=False)
    alert_priority = Column(String(20), default="medium")
    # Timestamps
    published_at = Column(DateTime)
    detected_at = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 14B — SERP Share of Voice
# ═══════════════════════════════════════════════════════════════

class SerpShareOfVoice(Base):
    """Track SERP share of voice percentage across tracked keywords."""
    __tablename__ = "serp_share_of_voice"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # Period
    period = Column(String(20))                     # e.g. "2026-03"
    # Site metrics
    total_keywords = Column(Integer, default=0)
    your_rankings = Column(Integer, default=0)      # Keywords where you rank
    your_sov_percent = Column(Float, default=0.0)   # Your share of voice %
    # Competitor metrics (JSON array of {name, domain, rankings, sov_percent})
    competitors = Column(JSON, default=[])
    # Keyword breakdown
    keyword_breakdown = Column(JSON, default=[])    # {keyword, your_rank, comp1_rank, ...}
    # Trend
    sov_change = Column(Float, default=0.0)         # Change vs previous period
    trend_direction = Column(String(20), default="stable")
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 14C — Predictive Keyword Trend
# ═══════════════════════════════════════════════════════════════

class KeywordTrend(Base):
    """Track trending keywords before competition increases."""
    __tablename__ = "keyword_trends"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # Keyword
    keyword = Column(String(300), nullable=False)
    cluster = Column(String(200))
    # Volume
    current_volume = Column(Integer, nullable=True)
    previous_volume = Column(Integer, nullable=True)
    volume_change_pct = Column(Float, default=0.0)  # e.g. +340%
    # Trend
    google_trends_score = Column(Integer, default=0)  # 0-100
    trend_direction = Column(String(20), default="stable")
    # Competition
    current_kd = Column(Integer, nullable=True)          # Keyword Difficulty
    predicted_kd_30d = Column(Integer, nullable=True)    # Predicted KD in 30 days
    # Alert
    alert_sent = Column(Boolean, default=False)
    opportunity_window = Column(String(50))          # e.g. "2-4 tuần"
    # Timestamps
    detected_at = Column(DateTime, server_default=func.now())
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 14D — Content Gap
# ═══════════════════════════════════════════════════════════════

class ContentGap(Base):
    """Competitor has ranking content, you don't."""
    __tablename__ = "content_gaps"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # Gap info
    keyword = Column(String(300), nullable=False)
    # NULL = chưa lấy được số thật. Trước đây hai cột này luôn có số: volume bị
    # gán cứng 1000 và KD do Gemini đoán — người dùng không cách nào phân biệt
    # với số đo. Nay thà để trống còn hơn hiện một con số trông như đã đo.
    search_volume = Column(Integer, nullable=True)
    keyword_difficulty = Column(Integer, nullable=True)
    # "dataforseo" khi volume/KD lấy từ API thật; "unavailable" khi gọi hỏng.
    data_source = Column(String(20))
    # Competitor data
    competitor_domain = Column(String(300))
    competitor_url = Column(String(500))
    competitor_rank = Column(Integer, default=0)
    competitor_dr = Column(Integer, default=0)
    # Your status
    your_rank = Column(Integer, default=0)           # 0 = not ranking
    # Priority scoring
    priority_score = Column(Float, default=0.0)      # Volume × DR gap × Traffic potential
    # KHÔNG default=0: SQLAlchemy áp default khi giá trị là None lúc ghi, nên
    # "chưa ước tính được" sẽ biến thành 0 — trông y hệt "ước tính ra 0 lượt".
    traffic_potential = Column(Integer, nullable=True)
    # Status
    status = Column(String(20), default="discovered")
    queued_to_calendar = Column(Boolean, default=False)
    calendar_id = Column(Integer)                    # FK to content calendar
    created_at = Column(DateTime, server_default=func.now())
