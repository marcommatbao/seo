"""
GenSeo AI — Workspace Templates, Policy Presets & Rollout models  (Phase 7)

Tables:
  workspace_templates    — reusable agent-readiness policy templates
  workspace_overrides    — per-site exceptions / overrides on top of a template
  rollout_jobs           — bulk rollout job with per-site results
  rollout_audit_entries  — immutable per-action audit trail
"""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text

from app.models.database import Base


class WorkspaceTemplate(Base):
    __tablename__ = "workspace_templates"

    id              = Column(Integer, primary_key=True, index=True)
    workspace_id    = Column(Integer, nullable=True, index=True)   # None = global/shared
    name            = Column(String(255), nullable=False)
    description     = Column(Text, nullable=True)
    site_type       = Column(String(50), nullable=True)            # content_site | saas_api | ai_tool | conservative
    based_on_preset = Column(String(50), nullable=True)            # preset key this was derived from
    version         = Column(Integer, default=1, nullable=False)
    is_active       = Column(Boolean, default=True, nullable=False)
    policy          = Column(JSON, nullable=True)                   # full policy blob (groups A-F)
    rollout_notes   = Column(Text, nullable=True)
    created_at      = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at      = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                             onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class WorkspaceOverride(Base):
    __tablename__ = "workspace_overrides"

    id              = Column(Integer, primary_key=True, index=True)
    workspace_id    = Column(Integer, nullable=True, index=True)
    site_url        = Column(String(500), nullable=False, index=True)
    template_id     = Column(Integer, ForeignKey("workspace_templates.id", ondelete="SET NULL"), nullable=True)
    override_fields = Column(JSON, nullable=True)   # {dot.path: value} — overrides specific policy fields
    skip_checks     = Column(JSON, nullable=True)   # ["issue_key", ...] — explicitly skipped issues
    skip_reason     = Column(Text, nullable=True)
    created_at      = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at      = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                             onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class RolloutJob(Base):
    __tablename__ = "rollout_jobs"

    id             = Column(Integer, primary_key=True, index=True)
    workspace_id   = Column(Integer, nullable=True, index=True)
    template_id    = Column(Integer, ForeignKey("workspace_templates.id", ondelete="SET NULL"), nullable=True)
    preset_key     = Column(String(50), nullable=True)
    name           = Column(String(255), nullable=False)
    # mode: dry_run | prepare | apply | apply_recheck | dev_bundle
    mode           = Column(String(50), nullable=False, default="dry_run")
    target_sites   = Column(JSON, nullable=True)     # [{workspace_id?, site_url}]
    excluded_sites = Column(JSON, nullable=True)     # [{site_url}] explicitly excluded
    # status: pending | running | completed | failed | cancelled
    status         = Column(String(50), default="pending", nullable=False)
    dry_run        = Column(Boolean, default=True, nullable=False)
    triggered_by   = Column(String(100), nullable=True)
    plan           = Column(JSON, nullable=True)      # computed dry-run plan
    results        = Column(JSON, nullable=True)      # {site_url: {status, generated, applied, skipped, errors}}
    recheck_results = Column(JSON, nullable=True)
    total_targets  = Column(Integer, default=0)
    succeeded      = Column(Integer, default=0)
    failed_count   = Column(Integer, default=0)
    skipped_count  = Column(Integer, default=0)
    started_at     = Column(DateTime, nullable=True)
    completed_at   = Column(DateTime, nullable=True)
    created_at     = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class RolloutAuditEntry(Base):
    __tablename__ = "rollout_audit_entries"

    id           = Column(Integer, primary_key=True, index=True)
    rollout_id   = Column(Integer, ForeignKey("rollout_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(Integer, nullable=True)
    site_url     = Column(String(500), nullable=True)
    # action: generate_file | patch_robots | apply_op | skip_issue | set_policy | recheck | error
    action       = Column(String(100), nullable=False)
    issue_key    = Column(String(200), nullable=True)
    detail       = Column(Text, nullable=True)
    success      = Column(Boolean, default=True, nullable=False)
    logged_at    = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
