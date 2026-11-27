"""
Phase 10 — Automation DB Models
AutomationWorkflow: one row per remediation run
AutomationStep:     one row per step within a workflow
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey,
    Integer, JSON, String, Text,
)

from app.models.database import Base


class AutomationWorkflow(Base):
    """
    A single orchestrated remediation run for one issue on one site.
    Created when auto-fix is triggered; tracks status through steps.
    """
    __tablename__ = "automation_workflows"

    id              = Column(Integer, primary_key=True, index=True)
    workspace_id    = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    site_url        = Column(String(500), nullable=False, index=True)
    issue_key       = Column(String(80), nullable=False)
    issue_id        = Column(Integer, ForeignKey("audit_issues.id"), nullable=True)
    session_id      = Column(Integer, ForeignKey("audit_sessions.id"), nullable=True)

    # ── Type & Status ─────────────────────────────────────────────────────────
    workflow_type = Column(String(60), nullable=False)
    # robots_patch | wellknown_publish | auth_md_publish
    # cache_purge | validation_rerun | regression_recovery

    status = Column(String(30), nullable=False, default="pending")
    # pending | awaiting_approval | running | paused
    # completed | failed | cancelled | escalated | rolled_back

    # ── Trigger & Approval ───────────────────────────────────────────────────
    trigger_source  = Column(String(40), nullable=False, default="user")
    # user | scheduled | regression_recovery | intelligence | bulk

    approval_mode   = Column(String(30), nullable=False, default="auto_approve")
    # auto_approve | require_approval | always_manual

    approval_by     = Column(String(200), nullable=True)
    approved_at     = Column(DateTime, nullable=True)

    # ── Execution State ───────────────────────────────────────────────────────
    current_step_index = Column(Integer, default=0)
    steps_plan         = Column(JSON, nullable=True)    # [{type, label, gate}, ...]

    before_snapshot    = Column(JSON, nullable=True)    # state captured before apply
    after_snapshot     = Column(JSON, nullable=True)    # state captured after apply

    # ── Failure & Escalation ─────────────────────────────────────────────────
    failure_class = Column(String(60), nullable=True)
    # connector_failure | validation_failure | deployment_mismatch
    # stack_risk_too_high | approval_missing | rollback_unavailable
    # repeated_regression | unknown_failure

    escalation_target = Column(String(60), nullable=True)
    # developer_task | operator_review | connector_setup
    # manual_deployment | monitoring_only

    escalation_note = Column(Text, nullable=True)

    # ── Retry / Circuit Breaker ───────────────────────────────────────────────
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)

    # ── Rollback ──────────────────────────────────────────────────────────────
    rollback_available = Column(Boolean, default=False)
    rolled_back        = Column(Boolean, default=False)
    rollback_at        = Column(DateTime, nullable=True)

    # ── Timestamps ────────────────────────────────────────────────────────────
    started_at   = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at   = Column(DateTime, default=datetime.utcnow)
    updated_at   = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "site_url": self.site_url,
            "issue_key": self.issue_key,
            "issue_id": self.issue_id,
            "session_id": self.session_id,
            "workflow_type": self.workflow_type,
            "status": self.status,
            "trigger_source": self.trigger_source,
            "approval_mode": self.approval_mode,
            "approval_by": self.approval_by,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "current_step_index": self.current_step_index,
            "steps_plan": self.steps_plan,
            "before_snapshot": self.before_snapshot,
            "after_snapshot": self.after_snapshot,
            "failure_class": self.failure_class,
            "escalation_target": self.escalation_target,
            "escalation_note": self.escalation_note,
            "retry_count": self.retry_count,
            "max_retries": self.max_retries,
            "rollback_available": self.rollback_available,
            "rolled_back": self.rolled_back,
            "rollback_at": self.rollback_at.isoformat() if self.rollback_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AutomationStep(Base):
    """
    One row per step within a workflow.
    Provides the granular audit trail: what ran, what gated, what succeeded.
    """
    __tablename__ = "automation_steps"

    id          = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("automation_workflows.id", ondelete="CASCADE"),
                         nullable=False, index=True)

    step_index = Column(Integer, nullable=False)
    step_type  = Column(String(40), nullable=False)
    # prepare | check_connector | dry_run | request_approval
    # apply | recheck | evaluate | rollback | escalate
    step_label = Column(String(200), nullable=False)

    status = Column(String(20), nullable=False, default="pending")
    # pending | running | passed | failed | skipped | gate_failed

    gate_check  = Column(String(100), nullable=True)   # gate identifier
    gate_result = Column(Boolean, nullable=True)
    gate_detail = Column(String(300), nullable=True)

    result        = Column(JSON, nullable=True)          # step output payload
    error_message = Column(String(500), nullable=True)

    started_at   = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workflow_id": self.workflow_id,
            "step_index": self.step_index,
            "step_type": self.step_type,
            "step_label": self.step_label,
            "status": self.status,
            "gate_check": self.gate_check,
            "gate_result": self.gate_result,
            "gate_detail": self.gate_detail,
            "result": self.result,
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }
