"""
GenSeo AI — CMS/Hosting Connector models  (Phase 6)
ConnectorConfig: per (workspace, stack) auth + capability config
ConnectorApplyLog: immutable audit row per apply attempt
"""
from __future__ import annotations
from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from app.models.database import Base


class ConnectorConfig(Base):
    __tablename__ = "connector_configs"

    id           = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    site_url     = Column(String(500), nullable=False, index=True)

    # stack key: "wordpress" | "cloudflare" | "static_bundle" | "nextjs_bundle"
    stack        = Column(String(40), nullable=False)
    enabled      = Column(Boolean, nullable=False, default=True)

    # credentials stored as JSON blob (api tokens, zone ids, etc.)
    # NOTE: keys should be treated as sensitive — future iteration can encrypt per-field
    config_json  = Column(JSON, nullable=True)   # {wp_site_url?, cf_zone_id?, cf_api_token?, ...}

    # live test outcome from last /connector/test call
    last_test_at     = Column(DateTime, nullable=True)
    last_test_ok     = Column(Boolean, nullable=True)
    last_test_detail = Column(String(300), nullable=True)

    # which operations declared by the connector are actually available
    available_ops = Column(JSON, nullable=True)   # list[str]

    created_at   = Column(DateTime, default=datetime.utcnow)
    updated_at   = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ConnectorApplyLog(Base):
    """Immutable audit row per apply attempt. Never delete, never update."""
    __tablename__ = "connector_apply_logs"

    id              = Column(Integer, primary_key=True, index=True)
    workspace_id    = Column(Integer, nullable=True, index=True)
    connector_id    = Column(Integer, ForeignKey("connector_configs.id"), nullable=True, index=True)
    site_url        = Column(String(500), nullable=False)
    stack           = Column(String(40), nullable=False)

    # what was applied
    operation       = Column(String(60), nullable=False)    # e.g. "patch_robots_content_signal"
    issue_key       = Column(String(60), nullable=True)     # e.g. "content_signal"
    target_path     = Column(String(300), nullable=True)    # e.g. "/robots.txt"
    content_preview = Column(Text, nullable=True)           # first 500 chars of payload

    dry_run         = Column(Boolean, nullable=False, default=True)
    triggered_by    = Column(String(100), nullable=True)    # username or "scheduler"

    applied_at      = Column(DateTime, nullable=False, default=datetime.utcnow)

    # outcome
    apply_success   = Column(Boolean, nullable=True)
    apply_detail    = Column(String(500), nullable=True)    # error or success message

    # post-apply recheck
    recheck_valid   = Column(Boolean, nullable=True)
    recheck_summary = Column(String(300), nullable=True)
    recheck_at      = Column(DateTime, nullable=True)
