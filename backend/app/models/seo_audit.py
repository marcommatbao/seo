"""
GenSeo AI — SEO Audit Database Models  ★  Module 1
====================================================
Full audit system: AuditSession → AuditPageResult → AuditIssue
Save history to compare audits over time.
"""

from __future__ import annotations

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean,
    DateTime, ForeignKey, JSON, Index, func,
)
from sqlalchemy.orm import relationship
from app.models.database import Base


# ═══════════════════════════════════════════════════════════════
# Audit Session — One per audit run
# ═══════════════════════════════════════════════════════════════

class AuditSession(Base):
    """
    Each audit run = 1 session.
    Compare sessions over time to track SEO improvement.
    """
    __tablename__ = "audit_sessions"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    site_url = Column(String(500), nullable=False)

    # ── Config ───────────────────────────────
    crawl_limit = Column(Integer, default=100)
    crawl_scope = Column(String(30), default="full")      # full / blog / service / custom
    custom_urls = Column(JSON, default=[])                 # If scope = custom
    check_speed = Column(Boolean, default=True)
    check_links = Column(Boolean, default=True)

    # ── Status ───────────────────────────────
    status = Column(String(20), default="pending")         # pending / running / completed / failed
    trigger = Column(String(20), default="manual")         # manual / scheduled
    progress = Column(Integer, default=0)                  # 0-100%

    # ── Results (aggregate) ──────────────────
    total_pages = Column(Integer, default=0)
    pages_crawled = Column(Integer, default=0)
    overall_score = Column(Float, nullable=True)           # 0-100

    # Category scores
    score_onpage = Column(Float, nullable=True)
    score_technical = Column(Float, nullable=True)
    score_links = Column(Float, nullable=True)
    score_speed = Column(Float, nullable=True)

    # Issue counts by severity
    critical_count = Column(Integer, default=0)
    high_count = Column(Integer, default=0)
    medium_count = Column(Integer, default=0)
    low_count = Column(Integer, default=0)

    # ── Agent Readiness (AI accessibility) ───
    score_agent_readiness = Column(Float, nullable=True)   # 0-100
    # Full checklist of all agent-readiness checks (incl. passes) for the UI
    agent_readiness_report = Column(JSON, nullable=True)   # {checks: [...], summary: {...}}

    # ── Timestamps ───────────────────────────
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    # ── Schedule config ──────────────────────
    is_scheduled = Column(Boolean, default=False)
    schedule_day = Column(String(20), default="monday")
    next_run_at = Column(DateTime, nullable=True)

    # ── Relationships ────────────────────────
    page_results = relationship(
        "AuditPageResult",
        back_populates="session",
        cascade="all, delete-orphan",
    )
    issues = relationship(
        "AuditIssue",
        back_populates="session",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<AuditSession #{self.id} site={self.site_url} status={self.status} score={self.overall_score}>"


# ═══════════════════════════════════════════════════════════════
# Audit Page Result — Per-URL analysis
# ═══════════════════════════════════════════════════════════════

class AuditPageResult(Base):
    """
    Full audit result for each crawled URL.
    Covers on-page, technical, and link metrics.
    """
    __tablename__ = "audit_page_results"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("audit_sessions.id"), nullable=False)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"))

    # ── URL info ─────────────────────────────
    url = Column(String(500), nullable=False)
    page_type = Column(String(30), default="other")        # blog / service / product / tool / homepage
    http_status = Column(Integer, nullable=True)            # 200 / 301 / 404 / 500

    # ── ON-PAGE ──────────────────────────────
    title = Column(String(600), nullable=True)
    title_length = Column(Integer, nullable=True)
    title_has_kw = Column(Boolean, nullable=True)

    meta_desc = Column(Text, nullable=True)
    meta_desc_length = Column(Integer, nullable=True)
    meta_desc_has_kw = Column(Boolean, nullable=True)

    h1_count = Column(Integer, default=0)
    h1_text = Column(String(500), nullable=True)
    h2_count = Column(Integer, default=0)
    h3_count = Column(Integer, default=0)

    word_count = Column(Integer, default=0)
    has_canonical = Column(Boolean, default=False)
    canonical_url = Column(String(500), nullable=True)
    has_schema = Column(Boolean, default=False)
    schema_types = Column(JSON, default=[])                 # ["Article", "BreadcrumbList"]

    has_og_tags = Column(Boolean, default=False)
    has_robots_meta = Column(Boolean, default=False)
    robots_content = Column(String(100), nullable=True)     # "index,follow" / "noindex"

    # ── TECHNICAL ────────────────────────────
    # PageSpeed / Core Web Vitals
    psi_mobile_score = Column(Integer, nullable=True)
    psi_desktop_score = Column(Integer, nullable=True)
    psi_lcp = Column(Float, nullable=True)                  # Largest Contentful Paint (s)
    psi_fid = Column(Float, nullable=True)                  # First Input Delay (ms)
    psi_cls = Column(Float, nullable=True)                  # Cumulative Layout Shift
    psi_ttfb = Column(Float, nullable=True)                 # Time to First Byte (ms)

    # Lighthouse
    lh_performance = Column(Integer, nullable=True)
    lh_accessibility = Column(Integer, nullable=True)
    lh_best_practices = Column(Integer, nullable=True)
    lh_seo = Column(Integer, nullable=True)

    is_mobile_friendly = Column(Boolean, nullable=True)
    has_https = Column(Boolean, default=True)
    has_hreflang = Column(Boolean, default=False)

    page_size_kb = Column(Integer, nullable=True)
    image_count = Column(Integer, default=0)
    images_missing_alt = Column(Integer, default=0)

    # ── LINKS ────────────────────────────────
    internal_links_count = Column(Integer, default=0)       # Outlinks: links FROM this page
    inlinks_count = Column(Integer, default=0)              # Inlinks: links TO this page from others
    external_links_count = Column(Integer, default=0)
    broken_links_count = Column(Integer, default=0)
    broken_links_urls = Column(JSON, default=[])            # List of broken URLs
    link_health = Column(String(20), default="unknown")     # orphan / weak / good / pillar

    # ── GSC METRICS ─────────────────────────────
    gsc_clicks = Column(Integer, default=0)                 # GSC clicks (28 days)
    gsc_impressions = Column(Integer, default=0)            # GSC impressions (28 days)
    gsc_position = Column(Float, default=0)                 # GSC avg position
    gsc_ctr = Column(Float, default=0)                      # GSC CTR %

    # ── SCORE ────────────────────────────────
    page_score = Column(Float, nullable=True)               # 0-100
    score_onpage = Column(Float, nullable=True)
    score_technical = Column(Float, nullable=True)
    score_links = Column(Float, nullable=True)

    crawled_at = Column(DateTime, server_default=func.now())

    # ── Relationships ────────────────────────
    session = relationship("AuditSession", back_populates="page_results")
    issues = relationship(
        "AuditIssue",
        back_populates="page",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<AuditPageResult url={self.url} score={self.page_score} status={self.http_status}>"


# ═══════════════════════════════════════════════════════════════
# Audit Issue — Individual issue detected
# ═══════════════════════════════════════════════════════════════

class AuditIssue(Base):
    """
    Each specific issue found during audit.
    Grouped by category and severity for UI display.
    """
    __tablename__ = "audit_issues"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("audit_sessions.id"), nullable=False)
    page_id = Column(Integer, ForeignKey("audit_page_results.id"), nullable=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"))

    # ── Classification ───────────────────────
    category = Column(String(30), nullable=False)           # onpage / technical / links / speed
    issue_type = Column(String(80), nullable=False)         # missing_meta_description, title_too_long, etc.
    severity = Column(String(20), nullable=False)           # critical / high / medium / low

    # ── Details ──────────────────────────────
    title = Column(String(300), nullable=False)             # "Meta Description missing"
    description = Column(Text, nullable=True)               # "This page has no meta description..."
    fix_guide = Column(Text, nullable=True)                 # "Add 140-160 character meta description..."

    affected_url = Column(String(500), nullable=True)
    affected_value = Column(Text, nullable=True)            # Current value: title is "..." (72 chars)

    # ── Fix tracking ─────────────────────────
    is_fixed = Column(Boolean, default=False)
    fixed_at = Column(DateTime, nullable=True)

    # ── Remediation metadata (AUDIT → EXPLAIN → FIX ROUTE → EXECUTE) ──
    # Static routing per issue_type (populated from registry at save time),
    # so the Fix Center can route every issue deterministically.
    fix_availability = Column(String(40), nullable=True)   # can_fix_in_tool | can_generate_fix | guided_fix_only | external_fix_required | informational_only
    fix_owner = Column(String(40), nullable=True)          # SEO | Content | Developer | DevOps | Platform Admin
    fix_route = Column(String(200), nullable=True)         # "SEO Audit → Fix Center → Generated Files → Auth Discovery"
    fix_mode = Column(String(40), nullable=True)           # auto_fix | form_based_generate | export_config | copy_snippet | external_instruction
    next_action_cta = Column(String(120), nullable=True)   # "Generate API Catalog"
    priority_tier = Column(String(40), nullable=True)      # high_value | api_dependent | advanced_optional | commerce_only
    why_it_matters = Column(Text, nullable=True)
    generator_key = Column(String(60), nullable=True)      # key for /generate-file (api_catalog, oauth_as, auth_md, ...)
    remediation_meta = Column(JSON, nullable=True)         # dynamic per-issue: redirect_chain, likely_cause, headers seen

    created_at = Column(DateTime, server_default=func.now())

    # ── Relationships ────────────────────────
    session = relationship("AuditSession", back_populates="issues")
    page = relationship("AuditPageResult", back_populates="issues")

    def __repr__(self):
        return f"<AuditIssue [{self.severity}] {self.issue_type} url={self.affected_url}>"


# ═══════════════════════════════════════════════════════════════
# Audit Schedule — Automated weekly/monthly audits
# ═══════════════════════════════════════════════════════════════

class AuditSchedule(Base):
    """
    Schedule automatic audit runs (weekly / monthly).
    """
    __tablename__ = "audit_schedules"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    site_url = Column(String(500), nullable=False)

    is_active = Column(Boolean, default=True)
    frequency = Column(String(20), default="weekly")        # weekly / monthly
    day_of_week = Column(String(20), default="monday")
    hour = Column(Integer, default=8)                       # 8:00 AM

    crawl_limit = Column(Integer, default=500)
    check_speed = Column(Boolean, default=True)
    check_links = Column(Boolean, default=True)

    last_run_at = Column(DateTime, nullable=True)
    next_run_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    def __repr__(self):
        return f"<AuditSchedule site={self.site_url} freq={self.frequency} active={self.is_active}>"


# ═══════════════════════════════════════════════════════════════
# Database Indexes (for query performance)
# ═══════════════════════════════════════════════════════════════

# Fast lookup: all sessions for a workspace, newest first
Index("idx_audit_sessions_workspace_created",
      AuditSession.workspace_id, AuditSession.created_at.desc())

# Fast lookup: page results in a session, lowest score first
Index("idx_audit_pages_session_score",
      AuditPageResult.session_id, AuditPageResult.page_score)

# Fast lookup: issues by session + severity + fix status
Index("idx_audit_issues_session_severity",
      AuditIssue.session_id, AuditIssue.severity, AuditIssue.is_fixed)

# Fast lookup: active schedules
Index("idx_audit_schedules_active",
      AuditSchedule.workspace_id, AuditSchedule.is_active)


# ═══════════════════════════════════════════════════════════════
# CWV History 
# ═══════════════════════════════════════════════════════════════

class CWVHistory(Base):
    """
    Store history of Core Web Vitals checks.
    """
    __tablename__ = "cwv_history"
    
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True)
    url = Column(String(500), nullable=False)
    strategy = Column(String(20), default="mobile")
    score = Column(Integer, nullable=True)
    metrics = Column(JSON, default=dict)
    
    created_at = Column(DateTime, server_default=func.now())

Index("idx_cwv_history_url_strat", CWVHistory.url, CWVHistory.strategy, CWVHistory.created_at.desc())
