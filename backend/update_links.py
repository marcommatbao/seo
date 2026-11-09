import sys

with open('backend/app/models/link_building.py', 'r', encoding='utf-8') as f:
    text = f.read()

parts = text.split('# ══════════════════════════════════════════════════════════════════════')

new_models = """\"\"\"
GenSeo AI — Link Building Tracker Models  ★  v3.0
====================================================
Updated with comprehensive Backlink, Alerts, and schedules,
while retaining Old Outreach Campaign objects safely!
\"\"\"

from __future__ import annotations
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, Date, Float, Enum,
    ForeignKey, Index, Integer, String, Text, JSON,
    UniqueConstraint
)
from sqlalchemy.orm import relationship

from app.models.database import Base


# ══════════════════════════════════════════════════════════════════════
#  ENUMS CHO BACKLINK TRACKER
# ══════════════════════════════════════════════════════════════════════

class LinkStatus(str, enum.Enum):
    active   = \"active\"     # còn sống, dofollow
    nofollow = \"nofollow\"   # còn sống nhưng nofollow
    lost     = \"lost\"       # không còn link
    broken   = \"broken\"     # trang nguồn 404/5xx
    redirect = \"redirect\"   # bị redirect
    pending  = \"pending\"    # chưa check lần nào

class LinkType(str, enum.Enum):
    dofollow = \"dofollow\"
    nofollow = \"nofollow\"
    ugc      = \"ugc\"
    sponsored= \"sponsored\"
    unknown  = \"unknown\"

class LinkSource(str, enum.Enum):
    gsc       = \"gsc\"       # Google Search Console
    csv_import= \"csv_import\"# Manual import
    dataforseo= \"dataforseo\"# DataForSEO API
    moz       = \"moz\"       # Moz API
    manual    = \"manual\"    # User tự thêm
    ahrefs    = \"ahrefs\"

class DrTier(str, enum.Enum):
    low     = \"low\"     # DR 0-29
    medium  = \"medium\"  # DR 30-59
    high    = \"high\"    # DR 60-79
    premium = \"premium\" # DR 80+

class AlertType(str, enum.Enum):
    lost_high_dr  = \"lost_high_dr\"
    new_backlink  = \"new_backlink\"
    spam_detected = \"spam_detected\"
    link_broken   = \"link_broken\"
    nofollow_changed = \"nofollow_changed\"
    recovered     = \"recovered\"

class AlertSeverity(str, enum.Enum):
    info   = \"info\"
    medium = \"medium\"
    high   = \"high\"

# ══════════════════════════════════════════════════════════════════════
#  1. BACKLINK (Bản nâng cấp)
# ══════════════════════════════════════════════════════════════════════
class Backlink(Base):
    __tablename__ = \"backlinks\"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey(\"workspaces.id\"), nullable=False, index=True)

    # ── Target ──
    target_domain = Column(String(500), nullable=False, index=True)
    target_url = Column(Text, nullable=False)

    # ── Source ────────
    source_url = Column(Text, nullable=False)
    source_domain = Column(String(500), nullable=False, index=True)
    source_page_title = Column(Text)

    # ── Attributes ───────────────
    anchor_text = Column(Text)
    link_type = Column(Enum(LinkType), default=LinkType.unknown, nullable=False)
    status = Column(Enum(LinkStatus), default=LinkStatus.pending, nullable=False, index=True)

    # ── Metrics ───────────────────────
    domain_rating = Column(Integer, default=0)
    domain_authority = Column(Integer, default=0)
    spam_score = Column(Float, default=0.0)
    ref_domain_traffic = Column(Integer, default=0)

    # ── Classification ────────────────
    dr_tier = Column(Enum(DrTier), default=DrTier.low)
    is_vip = Column(Boolean, default=False, nullable=False)
    is_disavowed = Column(Boolean, default=False, nullable=False)
    is_spam = Column(Boolean, default=False, nullable=False)
    tags = Column(JSON, default=[])

    # ── Source ───────────────
    data_source = Column(Enum(LinkSource), default=LinkSource.manual, nullable=False)
    first_seen_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    last_seen_at = Column(DateTime(timezone=True))
    lost_at = Column(DateTime(timezone=True))

    # ── Timestamps ────────────────────
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # ── Relationships ──────────────────
    history = relationship(\"BacklinkHistory\", back_populates=\"backlink\", order_by=\"desc(BacklinkHistory.checked_at)\", cascade=\"all, delete-orphan\", lazy=\"dynamic\")
    alerts = relationship(\"BacklinkAlert\", back_populates=\"backlink\", cascade=\"all, delete-orphan\", lazy=\"dynamic\")

    __table_args__ = (
        UniqueConstraint(\"workspace_id\", \"source_url\", \"target_url\", name=\"uq_backlink_source_target\"),
        Index(\"ix_backlink_ws_domain\", \"workspace_id\", \"target_domain\"),
        Index(\"ix_backlink_ws_status\", \"workspace_id\", \"status\"),
    )

    @property
    def dr_tier_value(self) -> DrTier:
        if not self.domain_rating:
            return DrTier.low
        if self.domain_rating >= 80:
            return DrTier.premium
        if self.domain_rating >= 60:
            return DrTier.high
        if self.domain_rating >= 30:
            return DrTier.medium
        return DrTier.low

    def to_dict(self) -> dict:
        return {
            \"id\": self.id,
            \"workspace_id\": self.workspace_id,
            \"target_domain\": self.target_domain,
            \"target_url\": self.target_url,
            \"source_url\": self.source_url,
            \"source_domain\": self.source_domain,
            \"source_page_title\": self.source_page_title,
            \"anchor_text\": self.anchor_text,
            \"link_type\": self.link_type.value if self.link_type else None,
            \"status\": self.status.value if self.status else None,
            \"domain_rating\": self.domain_rating,
            \"domain_authority\": self.domain_authority,
            \"spam_score\": self.spam_score,
            \"dr_tier\": self.dr_tier.value if self.dr_tier else None,
            \"is_vip\": self.is_vip,
            \"data_source\": self.data_source.value if self.data_source else None,
            \"first_seen_at\": self.first_seen_at.isoformat() if self.first_seen_at else None,
            \"last_seen_at\": self.last_seen_at.isoformat() if self.last_seen_at else None,
        }

# ══════════════════════════════════════════════════════════════════════
#  2. BACKLINK HISTORY & ALERTS
# ══════════════════════════════════════════════════════════════════════
class BacklinkHistory(Base):
    __tablename__ = \"backlink_history\"
    id = Column(Integer, primary_key=True, autoincrement=True)
    backlink_id = Column(Integer, ForeignKey(\"backlinks.id\", ondelete=\"CASCADE\"), nullable=False, index=True)
    workspace_id = Column(Integer, nullable=False)

    status = Column(Enum(LinkStatus), nullable=False)
    link_type = Column(Enum(LinkType), default=LinkType.unknown)
    http_status = Column(Integer)
    response_ms = Column(Integer)
    anchor_text = Column(Text)

    checked_at = Column(DateTime(timezone=True), nullable=False, index=True, default=lambda: datetime.now(timezone.utc))
    check_source = Column(String(50))

    backlink = relationship(\"Backlink\", back_populates=\"history\")

    __table_args__ = (
        Index(\"ix_blhistory_backlink_date\", \"backlink_id\", \"checked_at\"),
    )

class BacklinkAlert(Base):
    __tablename__ = \"backlink_alerts\"
    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    backlink_id = Column(Integer, ForeignKey(\"backlinks.id\", ondelete=\"CASCADE\"), nullable=False, index=True)

    alert_type = Column(Enum(AlertType), nullable=False)
    severity = Column(Enum(AlertSeverity), nullable=False)
    message = Column(Text, nullable=False)
    meta_data = Column(JSON, default={})

    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    backlink = relationship(\"Backlink\", back_populates=\"alerts\")

class BacklinkCheckSchedule(Base):
    __tablename__ = \"backlink_check_schedules\"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False)
    target_domain = Column(String(500), nullable=False)

    weekly_enabled = Column(Boolean, default=True)
    daily_vip = Column(Boolean, default=True)

    last_weekly_check = Column(DateTime(timezone=True))
    last_daily_check = Column(DateTime(timezone=True))
    is_active = Column(Boolean, default=True)

    __table_args__ = (
        UniqueConstraint(\"workspace_id\", \"target_domain\", name=\"uq_bl_schedule_ws_domain\"),
    )
"""

index_of_3 = 0
for i, p in enumerate(parts):
    if "3. OUTREACH CAMPAIGN" in p:
        index_of_3 = i
        break

if index_of_3 > 0:
    final_text = new_models + '\n# ══════════════════════════════════════════════════════════════════════' + '# ══════════════════════════════════════════════════════════════════════'.join(parts[index_of_3:])
    with open('backend/app/models/link_building.py', 'w', encoding='utf-8') as f:
        f.write(final_text)
    print('SUCCESS')
else:
    print('COULD NOT FIND OUTREACH CAMPAIGN SECTION')
