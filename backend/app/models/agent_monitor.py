"""
GenSeo AI — Agent Readiness Monitor  (Phase 5)
DB models: AgentMonitor (per-site config) + AgentMonitorEvent (timeline row)
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey,
    Integer, JSON, String, Text,
)

from app.models.database import Base


class AgentMonitor(Base):
    """One row per (workspace_id, site_url) — monitor config + latest state."""
    __tablename__ = "agent_monitors"

    id            = Column(Integer, primary_key=True, index=True)
    workspace_id  = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    site_url      = Column(String(500), nullable=False, index=True)

    # schedule: "daily" | "every_3_days" | "weekly" | "manual"
    schedule      = Column(String(20), nullable=False, default="weekly")
    enabled       = Column(Boolean, nullable=False, default=True)

    # alert thresholds
    alert_on_regression   = Column(Boolean, nullable=False, default=True)
    alert_on_score_drop   = Column(Boolean, nullable=False, default=True)
    score_drop_threshold  = Column(Float, nullable=False, default=10.0)
    muted_categories      = Column(JSON, nullable=True)    # list of issue groups to mute

    # latest scan state
    last_scanned_at       = Column(DateTime, nullable=True)
    next_scan_at          = Column(DateTime, nullable=True)
    last_score            = Column(Float, nullable=True)
    baseline_score        = Column(Float, nullable=True)
    baseline_snapshot     = Column(JSON, nullable=True)    # {key: {valid, ctype, shape_hint, redirect_ok}}
    baseline_saved_at     = Column(DateTime, nullable=True)

    # regression counts (updated each scan)
    active_regressions    = Column(Integer, nullable=False, default=0)
    healthy_count         = Column(Integer, nullable=False, default=0)
    total_monitored       = Column(Integer, nullable=False, default=0)

    # drift trend: "stable" | "improving" | "regressing" | "volatile"
    drift_trend           = Column(String(20), nullable=True)

    created_at            = Column(DateTime, default=datetime.utcnow)
    updated_at            = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AgentMonitorEvent(Base):
    """
    Timeline row per check-key per scan.
    Keeps lightweight pass/fail history — not a full observability log.
    """
    __tablename__ = "agent_monitor_events"

    id           = Column(Integer, primary_key=True, index=True)
    monitor_id   = Column(Integer, ForeignKey("agent_monitors.id"), nullable=False, index=True)
    site_url     = Column(String(500), nullable=False)
    check_key    = Column(String(60), nullable=False, index=True)   # e.g. "api_catalog"

    scanned_at   = Column(DateTime, nullable=False, default=datetime.utcnow)

    # outcome: "pass" | "fail" | "warning" | "regression" | "recovered"
    outcome      = Column(String(20), nullable=False)
    # transition: "pass→fail" | "fail→pass" | "stable_pass" | "stable_fail" | etc.
    transition   = Column(String(30), nullable=True)

    status_code  = Column(Integer, nullable=True)
    content_type = Column(String(120), nullable=True)
    response_summary = Column(String(300), nullable=True)
    valid        = Column(Boolean, nullable=True)
    redirect_loop = Column(Boolean, nullable=True, default=False)
    missing_fields = Column(JSON, nullable=True)
    html_fallback  = Column(Boolean, nullable=True, default=False)

    # regression classification
    regression_kind = Column(String(40), nullable=True)  # "new" | "recurring" | "persistent"
    root_cause_hint = Column(String(200), nullable=True)

    # score at time of scan
    score_snapshot  = Column(Float, nullable=True)
