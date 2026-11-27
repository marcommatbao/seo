"""
GenSeo AI — Link Building Tracker Models  ★  v3.0
====================================================
Updated with comprehensive Backlink, Alerts, and schedules,
while retaining Old Outreach Campaign objects safely!
"""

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
    active   = "active"     # còn sống, dofollow
    nofollow = "nofollow"   # còn sống nhưng nofollow
    lost     = "lost"       # không còn link
    broken   = "broken"     # trang nguồn 404/5xx
    redirect = "redirect"   # bị redirect
    pending  = "pending"    # chưa check lần nào

class LinkType(str, enum.Enum):
    dofollow = "dofollow"
    nofollow = "nofollow"
    ugc      = "ugc"
    sponsored= "sponsored"
    unknown  = "unknown"

class LinkSource(str, enum.Enum):
    gsc       = "gsc"       # Google Search Console
    csv_import= "csv_import"# Manual import
    dataforseo= "dataforseo"# DataForSEO API
    moz       = "moz"       # Moz API
    manual    = "manual"    # User tự thêm
    ahrefs    = "ahrefs"
    outreach  = "outreach"  # Won via an outreach campaign prospect

class DrTier(str, enum.Enum):
    low     = "low"     # DR 0-29
    medium  = "medium"  # DR 30-59
    high    = "high"    # DR 60-79
    premium = "premium" # DR 80+

class AlertType(str, enum.Enum):
    lost_high_dr  = "lost_high_dr"
    new_backlink  = "new_backlink"
    spam_detected = "spam_detected"
    link_broken   = "link_broken"
    nofollow_changed = "nofollow_changed"
    recovered     = "recovered"

class AlertSeverity(str, enum.Enum):
    info   = "info"
    medium = "medium"
    high   = "high"

# ══════════════════════════════════════════════════════════════════════
#  1. BACKLINK (Bản nâng cấp)
# ══════════════════════════════════════════════════════════════════════
class Backlink(Base):
    __tablename__ = "backlinks"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)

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
    is_live = Column(Boolean, default=True)
    http_status = Column(Integer)
    tags = Column(JSON, default=[])
    category = Column(String(50), nullable=True)  # free-form editorial tag, e.g. "guest_post"
    notes = Column(Text, nullable=True)

    # ── Source ───────────────
    # native_enum=False: plain VARCHAR, not a Postgres native ENUM type — this
    # app has no Alembic, so a native enum can't gain new values without a
    # manual ALTER TYPE migration (see the "outreach" value incident this
    # column already caused). VARCHAR lets new LinkSource values ship with
    # just a Python-side change, matching how every other status/type column
    # in this codebase (severity, status, category, ...) is a plain String.
    data_source = Column(Enum(LinkSource, native_enum=False, length=20), default=LinkSource.manual, nullable=False)
    # Set when data_source="outreach" — links this won backlink back to the
    # OutreachProspect that produced it (was referenced by the "won" status
    # transition route but never actually existed as a column — the real
    # cause of that route's 500, not the data_source enum value above).
    outreach_prospect_id = Column(Integer, ForeignKey("outreach_prospects.id"), nullable=True)
    first_seen_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    last_seen_at = Column(DateTime(timezone=True))
    lost_at = Column(DateTime(timezone=True))

    # ── Timestamps ────────────────────
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    last_checked_at = Column(DateTime(timezone=True), nullable=True)
    is_indexed = Column(Boolean, nullable=True)
    index_checked_at = Column(DateTime(timezone=True), nullable=True)

    # ── Relationships ──────────────────
    history = relationship("BacklinkHistory", back_populates="backlink", order_by="desc(BacklinkHistory.checked_at)", cascade="all, delete-orphan", lazy="dynamic")
    alerts = relationship("BacklinkAlert", back_populates="backlink", cascade="all, delete-orphan", lazy="dynamic")

    __table_args__ = (
        UniqueConstraint("workspace_id", "source_url", "target_url", name="uq_backlink_source_target"),
        Index("ix_backlink_ws_domain", "workspace_id", "target_domain"),
        Index("ix_backlink_ws_status", "workspace_id", "status"),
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
            "id": self.id,
            "workspace_id": self.workspace_id,
            "target_domain": self.target_domain,
            "target_url": self.target_url,
            "source_url": self.source_url,
            "source_domain": self.source_domain,
            "source_page_title": self.source_page_title,
            "anchor_text": self.anchor_text,
            "link_type": self.link_type.value if self.link_type else None,
            "status": self.status.value if self.status else None,
            "domain_rating": self.domain_rating,
            "domain_authority": self.domain_authority,
            "spam_score": self.spam_score,
            "dr_tier": self.dr_tier.value if self.dr_tier else None,
            "is_vip": self.is_vip,
            "data_source": self.data_source.value if self.data_source else None,
            "first_seen_at": self.first_seen_at.isoformat() if self.first_seen_at else None,
            "last_seen_at": self.last_seen_at.isoformat() if self.last_seen_at else None,
            "is_indexed": self.is_indexed,
            "index_checked_at": self.index_checked_at.isoformat() if self.index_checked_at else None,
        }

# ══════════════════════════════════════════════════════════════════════
#  2. BACKLINK HISTORY & ALERTS
# ══════════════════════════════════════════════════════════════════════
class BacklinkHistory(Base):
    __tablename__ = "backlink_history"
    id = Column(Integer, primary_key=True, autoincrement=True)
    backlink_id = Column(Integer, ForeignKey("backlinks.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(Integer, nullable=False)

    status = Column(Enum(LinkStatus), nullable=False)
    link_type = Column(Enum(LinkType), default=LinkType.unknown)
    http_status = Column(Integer)
    response_ms = Column(Integer)
    anchor_text = Column(Text)

    checked_at = Column(DateTime(timezone=True), nullable=False, index=True, default=lambda: datetime.now(timezone.utc))
    check_source = Column(String(50))

    backlink = relationship("Backlink", back_populates="history")

    __table_args__ = (
        Index("ix_blhistory_backlink_date", "backlink_id", "checked_at"),
    )

class BacklinkAlert(Base):
    __tablename__ = "backlink_alerts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    backlink_id = Column(Integer, ForeignKey("backlinks.id", ondelete="CASCADE"), nullable=False, index=True)

    alert_type = Column(Enum(AlertType), nullable=False)
    severity = Column(Enum(AlertSeverity), nullable=False)
    message = Column(Text, nullable=False)
    meta_data = Column(JSON, default={})

    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    backlink = relationship("Backlink", back_populates="alerts")

class BacklinkCheckSchedule(Base):
    __tablename__ = "backlink_check_schedules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False)
    target_domain = Column(String(500), nullable=False)

    weekly_enabled = Column(Boolean, default=True)
    daily_vip = Column(Boolean, default=True)

    last_weekly_check = Column(DateTime(timezone=True))
    last_daily_check = Column(DateTime(timezone=True))
    is_active = Column(Boolean, default=True)

    __table_args__ = (
        UniqueConstraint("workspace_id", "target_domain", name="uq_bl_schedule_ws_domain"),
    )

# ══════════════════════════════════════════════════════════════════════
#  3. OUTREACH CAMPAIGN — Group prospects thành campaign
# ══════════════════════════════════════════════════════════════════════

class OutreachCampaign(Base):
    """
    Group các outreach prospects thành campaign.
    Mỗi campaign có mục tiêu, template riêng.
    """

    __tablename__ = "outreach_campaigns"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    name = Column(String(300), nullable=False,
                  comment="vd: Guest Post Campaign Q2 2026")
    description = Column(Text, nullable=True)
    goal = Column(String(50), default="backlink",
                  comment="backlink / guest_post / resource_link / broken_link_fix")
    status = Column(String(30), default="active",
                    comment="active / paused / completed")

    target_keyword = Column(String(300), nullable=True)
    target_niche = Column(String(200), nullable=True)
    target_links = Column(Integer, default=10, comment="Mục tiêu số link cần đạt")

    # ── Email templates ───────────────────────────────────────────────
    email_template_subject = Column(String(500), nullable=True)
    email_template_body = Column(Text, nullable=True,
                                 comment="Template: {{prospect_name}} {{site_name}} {{your_url}}")
    followup_template_subject = Column(String(500), nullable=True)
    followup_template_body = Column(Text, nullable=True)

    # Follow-up config
    followup_days = Column(Integer, default=7, comment="Số ngày sau lần đầu thì follow-up")
    max_followups = Column(Integer, default=2, comment="Tối đa bao nhiêu lần follow-up")
    auto_followup = Column(Boolean, default=True)

    # ── Stats (denormalized) ──────────────────────────────────────────
    total_prospects = Column(Integer, default=0)
    contacted_count = Column(Integer, default=0)
    replied_count = Column(Integer, default=0)
    won_count = Column(Integer, default=0)
    lost_count = Column(Integer, default=0)

    # ── Metadata ──────────────────────────────────────────────────────
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime,
                        default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # ── Relationships ─────────────────────────────────────────────────
    prospects = relationship(
        "OutreachProspect",
        back_populates="campaign",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def __repr__(self) -> str:
        return f"<Campaign {self.id}: {self.name} [{self.status}]>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "name": self.name,
            "description": self.description,
            "goal": self.goal,
            "status": self.status,
            "target_keyword": self.target_keyword,
            "target_niche": self.target_niche,
            "target_links": self.target_links,
            "followup_days": self.followup_days,
            "max_followups": self.max_followups,
            "auto_followup": self.auto_followup,
            "total_prospects": self.total_prospects,
            "contacted_count": self.contacted_count,
            "replied_count": self.replied_count,
            "won_count": self.won_count,
            "lost_count": self.lost_count,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  4. OUTREACH PROSPECT — Target site trong campaign
# ══════════════════════════════════════════════════════════════════════

class OutreachProspect(Base):
    """
    Mỗi target site trong outreach campaign.
    Track toàn bộ workflow liên lạc xin link.
    """

    __tablename__ = "outreach_prospects"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    campaign_id = Column(Integer, ForeignKey("outreach_campaigns.id", ondelete="CASCADE"),
                         nullable=False)

    # ── Target site ───────────────────────────────────────────────────
    prospect_url = Column(String(2000), nullable=False,
                          comment="URL trang muốn xin link")
    prospect_domain = Column(String(500), nullable=False)
    page_title = Column(String(500), nullable=True)
    prospect_type = Column(String(30), default="guest_post",
                           comment="guest_post / resource_page / broken_link / competitor_backlink / niche_edit / digital_pr")

    # ── Quality metrics ───────────────────────────────────────────────
    domain_rating = Column(Integer, default=0)
    domain_authority = Column(Integer, default=0)
    organic_traffic = Column(Integer, default=0)
    traffic_estimate = Column(Integer, default=0)
    spam_score = Column(Float, default=0)
    niche_relevance = Column(Float, default=0.0, comment="0-100 relevance score")

    # ── Contact info ──────────────────────────────────────────────────
    contact_name = Column(String(200), nullable=True)
    contact_email = Column(String(300), nullable=True)
    contact_twitter = Column(String(200), nullable=True)
    contact_linkedin = Column(String(500), nullable=True)
    contact_source = Column(String(100), nullable=True,
                            comment="scraped / hunter.io / manual")

    # ── Broken link specific ──────────────────────────────────────────
    broken_link_url = Column(String(1000), nullable=True,
                             comment="URL bị hỏng trên site prospect")
    replacement_url = Column(String(1000), nullable=True,
                             comment="URL mình gợi ý thay thế")

    # ── Outreach status pipeline ──────────────────────────────────────
    status = Column(String(50), default="new",
                    comment="new / researching / contacted / followed_up / replied / negotiating / won / lost / skipped")
    priority = Column(String(20), default="medium",
                      comment="low / medium / high")

    # ── Email tracking ────────────────────────────────────────────────
    emails_sent = Column(Integer, default=0)
    last_email_at = Column(DateTime, nullable=True)
    last_reply_at = Column(DateTime, nullable=True)
    next_followup_at = Column(DateTime, nullable=True)

    # ── Kết quả ───────────────────────────────────────────────────────
    link_url = Column(String(2000), nullable=True,
                      comment="URL link nhận được (nếu won)")
    link_type = Column(String(20), nullable=True)
    link_received_at = Column(DateTime, nullable=True)

    # ── Notes & Tags ──────────────────────────────────────────────────
    notes = Column(Text, nullable=True)
    tags = Column(JSON, default=[], comment='JSON array: ["guest","tech"]')

    # ── Assign ────────────────────────────────────────────────────────
    assigned_to = Column(Integer, nullable=True, comment="User ID")

    # ── Timestamps ────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime,
                        default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # ── Relationships ─────────────────────────────────────────────────
    campaign = relationship("OutreachCampaign", back_populates="prospects")
    emails = relationship(
        "OutreachEmail",
        back_populates="prospect",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    # ── Indexes ───────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_prospects_campaign_status", "campaign_id", "status"),
        Index("idx_prospects_followup", "workspace_id", "next_followup_at", "status"),
        Index("idx_prospects_ws_domain", "workspace_id", "prospect_domain"),
    )

    def __repr__(self) -> str:
        return f"<Prospect {self.id}: {self.prospect_domain} [{self.status}]>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "campaign_id": self.campaign_id,
            "prospect_url": self.prospect_url,
            "prospect_domain": self.prospect_domain,
            "page_title": self.page_title,
            "prospect_type": self.prospect_type,
            "domain_rating": self.domain_rating,
            "domain_authority": self.domain_authority,
            "organic_traffic": self.organic_traffic,
            "traffic_estimate": self.traffic_estimate,
            "spam_score": self.spam_score,
            "niche_relevance": self.niche_relevance,
            "contact_name": self.contact_name,
            "contact_email": self.contact_email,
            "status": self.status,
            "priority": self.priority,
            "emails_sent": self.emails_sent,
            "last_email_at": self.last_email_at.isoformat() if self.last_email_at else None,
            "last_reply_at": self.last_reply_at.isoformat() if self.last_reply_at else None,
            "next_followup_at": self.next_followup_at.isoformat() if self.next_followup_at else None,
            "link_url": self.link_url,
            "link_type": self.link_type,
            "notes": self.notes,
            "tags": self.tags or [],
            "assigned_to": self.assigned_to,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  5. OUTREACH EMAIL — Lịch sử emails gửi/nhận
# ══════════════════════════════════════════════════════════════════════

class OutreachEmail(Base):
    """
    Lịch sử emails gửi đi / nhận về cho từng prospect.
    """

    __tablename__ = "outreach_emails"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    prospect_id = Column(Integer, ForeignKey("outreach_prospects.id", ondelete="CASCADE"),
                         nullable=False)
    campaign_id = Column(Integer, ForeignKey("outreach_campaigns.id"), nullable=True)
    workspace_id = Column(Integer, nullable=False)

    # ── Email content ─────────────────────────────────────────────────
    direction = Column(String(10), default="sent",
                       comment="sent / received")
    template_type = Column(String(30), nullable=True,
                           comment="guest_post / broken_link / resource_page / digital_pr")
    subject = Column(String(500), nullable=True)
    body = Column(Text, nullable=True)

    # ── Personalization ───────────────────────────────────────────────
    personalization_vars = Column(JSON, nullable=True,
                                 comment="{first_name, site_name, article_title, ...}")

    # ── Sequence tracking ─────────────────────────────────────────────
    email_type = Column(String(30), default="initial",
                        comment="initial / followup_1 / followup_2 / reply")
    sequence_step = Column(Integer, default=1,
                           comment="1=initial, 2=follow-up#1, 3=follow-up#2")

    # ── Status & tracking ─────────────────────────────────────────────
    status = Column(String(20), default="draft",
                    comment="draft / scheduled / sent / opened / replied / bounced")
    scheduled_at = Column(DateTime, nullable=True)
    sent_at = Column(DateTime, nullable=True)
    is_opened = Column(Boolean, default=False)
    opened_at = Column(DateTime, nullable=True)
    replied_at = Column(DateTime, nullable=True)

    open_count = Column(Integer, default=0)
    click_count = Column(Integer, default=0)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # ── Relationship ──────────────────────────────────────────────────
    prospect = relationship("OutreachProspect", back_populates="emails")

    # ── Indexes ───────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_emails_prospect", "prospect_id", "sent_at"),
    )

    def __repr__(self) -> str:
        return f"<Email {self.id}: prospect={self.prospect_id} [{self.status}]>"


# ══════════════════════════════════════════════════════════════════════
#  6. BROKEN LINK — Links bị hỏng trên site mình
# ══════════════════════════════════════════════════════════════════════

class BrokenLink(Base):
    """
    Các broken links phát hiện trên site mình.
    Internal links (404) + External links dead.
    """

    __tablename__ = "broken_links"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    # ── Link info ─────────────────────────────────────────────────────
    source_url = Column(String(2000), nullable=False,
                        comment="Trang chứa link bị hỏng")
    broken_url = Column(String(2000), nullable=False,
                        comment="URL bị hỏng")
    anchor_text = Column(String(500), nullable=True)

    link_type = Column(String(20), default="internal",
                       comment="internal / external")
    http_status = Column(Integer, nullable=True,
                         comment="404 / 500 / 0 (timeout) / 301_broken")
    error_type = Column(String(50), nullable=True,
                        comment="not_found / server_error / timeout / dns_error / redirect_loop")

    # ── Fix tracking ──────────────────────────────────────────────────
    fix_status = Column(String(30), default="unfixed",
                        comment="unfixed / in_progress / fixed / ignored")
    fix_suggestion = Column(String(2000), nullable=True,
                            comment="URL đề xuất thay thế")
    fixed_at = Column(DateTime, nullable=True)
    assigned_to = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)

    # ── Discovery ─────────────────────────────────────────────────────
    first_found_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_checked_at = Column(DateTime, nullable=True)

    # ── Timestamps ────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime,
                        default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # ── Indexes ───────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_broken_links_ws_fix", "workspace_id", "fix_status", "link_type"),
    )

    def __repr__(self) -> str:
        return f"<BrokenLink {self.id}: {self.broken_url} [{self.fix_status}]>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "source_url": self.source_url,
            "broken_url": self.broken_url,
            "anchor_text": self.anchor_text,
            "link_type": self.link_type,
            "http_status": self.http_status,
            "error_type": self.error_type,
            "fix_status": self.fix_status,
            "fix_suggestion": self.fix_suggestion,
            "fixed_at": self.fixed_at.isoformat() if self.fixed_at else None,
            "assigned_to": self.assigned_to,
            "notes": self.notes,
            "first_found_at": self.first_found_at.isoformat() if self.first_found_at else None,
            "last_checked_at": self.last_checked_at.isoformat() if self.last_checked_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  7. COMPETITOR DOMAIN — Domains đối thủ cần theo dõi
# ══════════════════════════════════════════════════════════════════════

class CompetitorDomain(Base):
    """
    Competitor domains cần theo dõi backlinks.
    """

    __tablename__ = "competitor_domains"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    domain = Column(String(500), nullable=False, comment="competitor.com")
    label = Column(String(200), nullable=True, comment="Đối thủ chính A")

    domain_rating = Column(Integer, default=0)
    domain_authority = Column(Integer, default=0)
    total_backlinks = Column(Integer, default=0)
    referring_domains = Column(Integer, default=0)
    organic_traffic = Column(Integer, default=0)

    last_synced_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # ── Relationships ─────────────────────────────────────────────────
    backlinks = relationship(
        "CompetitorBacklink",
        back_populates="competitor",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def __repr__(self) -> str:
        return f"<Competitor {self.id}: {self.domain}>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "domain": self.domain,
            "label": self.label,
            "domain_rating": self.domain_rating,
            "domain_authority": self.domain_authority,
            "total_backlinks": self.total_backlinks,
            "referring_domains": self.referring_domains,
            "organic_traffic": self.organic_traffic,
            "last_synced_at": self.last_synced_at.isoformat() if self.last_synced_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  8. COMPETITOR BACKLINK — Backlinks của competitor
# ══════════════════════════════════════════════════════════════════════

class CompetitorBacklink(Base):
    """
    Backlinks của competitor.
    → Tìm cơ hội xin link từ cùng nguồn (gap analysis).
    """

    __tablename__ = "competitor_backlinks"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    competitor_id = Column(Integer, ForeignKey("competitor_domains.id", ondelete="CASCADE"),
                           nullable=False)
    workspace_id = Column(Integer, nullable=False)

    source_domain = Column(String(500), nullable=False)
    source_url = Column(String(2000), nullable=True)
    target_url = Column(String(2000), nullable=True)
    anchor_text = Column(String(500), nullable=True)
    domain_rating = Column(Integer, default=0)
    link_type = Column(String(20), default="dofollow")

    # Gap analysis flags
    we_have_link = Column(Boolean, default=False,
                          comment="Mình đã có link từ domain này chưa?")
    in_outreach = Column(Boolean, default=False,
                         comment="Đã thêm vào outreach chưa?")
    outreach_prospect_id = Column(Integer, nullable=True)

    first_seen = Column(Date, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # ── Relationship ──────────────────────────────────────────────────
    competitor = relationship("CompetitorDomain", back_populates="backlinks")

    # ── Indexes ───────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_comp_backlinks_gap", "workspace_id", "competitor_id", "we_have_link"),
        Index("idx_comp_backlinks_domain", "workspace_id", "source_domain"),
    )

    def __repr__(self) -> str:
        return f"<CompBacklink {self.id}: {self.source_domain} → competitor={self.competitor_id}>"


# ══════════════════════════════════════════════════════════════════════
#  9. LINK VELOCITY SNAPSHOT — Track link gain/loss qua thời gian
# ══════════════════════════════════════════════════════════════════════

class LinkVelocitySnapshot(Base):
    """
    Snapshot hàng tuần để track link velocity.
    Số link gained/lost theo thời gian.
    """

    __tablename__ = "link_velocity_snapshots"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    snapshot_date = Column(Date, nullable=False, comment="Ngày chụp snapshot (mỗi tuần 1 lần)")
    period_type = Column(String(20), default="weekly", comment="daily / weekly / monthly")

    # ── Counts tại thời điểm ──────────────────────────────────────────
    total_backlinks = Column(Integer, default=0, comment="Tổng active backlinks")
    referring_domains = Column(Integer, default=0, comment="Số unique domains")
    dofollow_count = Column(Integer, default=0)
    nofollow_count = Column(Integer, default=0)

    # ── Velocity ──────────────────────────────────────────────────────
    gained_this_period = Column(Integer, default=0, comment="Số link mới trong kỳ")
    lost_this_period = Column(Integer, default=0, comment="Số link mất trong kỳ")
    net_links = Column(Integer, default=0, comment="gained - lost")
    velocity_per_day = Column(Float, default=0.0, comment="Avg links/day")

    # ── Quality breakdown ─────────────────────────────────────────────
    avg_dr = Column(Float, default=0, comment="DR trung bình toàn bộ backlinks")
    tier1_count = Column(Integer, default=0, comment="DR 50+")
    tier2_count = Column(Integer, default=0, comment="DR 20-49")
    tier3_count = Column(Integer, default=0, comment="DR <20")

    # ── Risk detection ────────────────────────────────────────────────
    velocity_risk = Column(String(20), default="safe",
                           comment="safe / warning / danger")
    is_natural = Column(Boolean, default=True)
    spam_spike_detected = Column(Boolean, default=False)
    links_spam = Column(Integer, default=0, comment="Spam links detected")
    disavow_suggestions = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # ── Indexes ───────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_velocity_ws_date", "workspace_id", "snapshot_date"),
    )

    def __repr__(self) -> str:
        return f"<Velocity {self.id}: ws={self.workspace_id} date={self.snapshot_date} +{self.gained_this_period}/-{self.lost_this_period}>"


# ══════════════════════════════════════════════════════════════════════
#  10. LINK IMPORT JOB — Track import CSV / API sync
# ══════════════════════════════════════════════════════════════════════

class LinkImportJob(Base):
    """
    Track các lần import CSV / API sync.
    """

    __tablename__ = "link_import_jobs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    source = Column(String(50), comment="csv / ahrefs / moz / gsc")
    status = Column(String(30), default="pending",
                    comment="pending / processing / completed / failed")

    total_rows = Column(Integer, default=0)
    imported_count = Column(Integer, default=0)
    skipped_count = Column(Integer, default=0)
    error_count = Column(Integer, default=0)

    error_log = Column(JSON, default=[])
    file_name = Column(String(300), nullable=True)

    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self) -> str:
        return f"<ImportJob {self.id}: {self.source} [{self.status}] {self.imported_count}/{self.total_rows}>"
