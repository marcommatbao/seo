"""
GenSeo AI — Client Portal & White-Label Models  ★  Module 13
=============================================================
13A: Client Workspace     |  13B: White-Label Dashboard
13C: Automated Reports    |  13D: Approval Workflow
"""

from __future__ import annotations

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean,
    DateTime, ForeignKey, JSON, func,
)
from app.models.database import Base
import enum


# ── Enums ─────────────────────────────────────────────────────

class ClientRole(str, enum.Enum):
    viewer = "viewer"
    editor = "editor"
    admin = "admin"


class ReportFrequency(str, enum.Enum):
    weekly = "weekly"
    biweekly = "biweekly"
    monthly = "monthly"


class ApprovalStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    revision_requested = "revision_requested"


# ═══════════════════════════════════════════════════════════════
# 13A — Client Account / Workspace
# ═══════════════════════════════════════════════════════════════

class ClientAccount(Base):
    """Client login with workspace-scoped access."""
    __tablename__ = "client_accounts"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # Login credentials
    email = Column(String(300), nullable=False, unique=True)
    display_name = Column(String(200), nullable=False)
    password_hash = Column(String(500))
    avatar_url = Column(String(500))
    # Access control
    role = Column(String(20), default="viewer")           # viewer, editor, admin
    is_active = Column(Boolean, default=True)
    # Module visibility — which modules client can see
    visible_modules = Column(JSON, default=[
        "dashboard", "rank_tracker", "backlinks",
        "content_calendar", "reports",
    ])
    # Branding
    company_name = Column(String(300))
    # Activity
    last_login = Column(DateTime)
    login_count = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 13B — White-Label Configuration
# ═══════════════════════════════════════════════════════════════

class WhiteLabelConfig(Base):
    """White-label branding configuration per workspace."""
    __tablename__ = "whitelabel_configs"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    # Branding
    logo_url = Column(String(500))
    favicon_url = Column(String(500))
    brand_name = Column(String(200), default="GenSeo AI")
    tagline = Column(String(300))
    # Custom domain
    custom_domain = Column(String(300))                    # seo.youragency.com
    custom_domain_verified = Column(Boolean, default=False)
    # Colors
    primary_color = Column(String(20), default="#6366f1")  # Violet
    secondary_color = Column(String(20), default="#06b6d4") # Cyan
    accent_color = Column(String(20), default="#22c55e")   # Green
    bg_color = Column(String(20), default="#111315")       # Dark
    sidebar_color = Column(String(20), default="#1A1D21")
    # Footer
    footer_text = Column(String(500))
    support_email = Column(String(300))
    support_url = Column(String(500))
    # Status
    is_active = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


# ═══════════════════════════════════════════════════════════════
# 13C — Automated Client Report
# ═══════════════════════════════════════════════════════════════

class ClientReport(Base):
    """Auto-generated periodic report for a client."""
    __tablename__ = "client_reports"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    client_id = Column(Integer, ForeignKey("client_accounts.id"), nullable=True)
    # Report metadata
    title = Column(String(500), nullable=False)
    report_type = Column(String(30), default="monthly")    # weekly, biweekly, monthly
    period_start = Column(DateTime)
    period_end = Column(DateTime)
    # Report content sections
    sections = Column(JSON, default=[])
    # rankings, traffic, technical, content, backlinks, gbp
    # Generated output
    pdf_url = Column(String(500))
    shareable_link = Column(String(500))
    # Delivery
    delivered_via_email = Column(Boolean, default=False)
    delivered_via_telegram = Column(Boolean, default=False)
    delivered_at = Column(DateTime)
    # Status
    status = Column(String(20), default="generating")      # generating, ready, sent, viewed
    viewed_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 13D — Client Approval Request
# ═══════════════════════════════════════════════════════════════

class ApprovalRequest(Base):
    """Content/action approval workflow for client sign-off."""
    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    client_id = Column(Integer, ForeignKey("client_accounts.id"), nullable=True)
    # Content to approve
    content_type = Column(String(30), nullable=False)      # blog_post, page, meta_update, schema_change
    content_title = Column(String(500))
    content_url = Column(String(500))
    preview_url = Column(String(500))
    content_body = Column(Text)
    # Approval
    status = Column(String(30), default="pending")         # pending, approved, rejected, revision_requested
    reviewer_name = Column(String(200))
    reviewer_comment = Column(Text)
    # Inline feedback
    inline_comments = Column(JSON, default=[])
    # Timestamps
    submitted_at = Column(DateTime, server_default=func.now())
    reviewed_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
