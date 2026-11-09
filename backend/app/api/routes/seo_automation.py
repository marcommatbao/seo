"""
Phase 10 — SEO Automation API Routes
=====================================
REST endpoints for triggering, monitoring, approving, and rolling back
automation workflows for SEO audit issues.

Prefix: /api/v1/automation  (register in main.py with this prefix)
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.database import get_db, SessionLocal
from app.models.automation import AutomationWorkflow
from app.models.seo_audit import AuditIssue, AuditSession
from app.middleware.auth_middleware import (
    require_editor,
    require_workspace_access,
    assert_workspace_access,
    get_current_active_user,
)
from app.services.workflow_engine import (
    create_workflow,
    run_workflow,
    approve_workflow,
    cancel_workflow,
    rollback_workflow,
    get_workflow_details,
    list_workflows,
    get_automation_stats,
    WORKFLOW_TEMPLATES,
    _lock_workflow,
)
from app.services.auto_fix_policy import AUTO_FIX_POLICY, classify_issues, get_policy, MODE_META

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Request / Response models ─────────────────────────────────────────────────

class EligibilityRequest(BaseModel):
    workspace_id: int
    site_url: str
    session_id: Optional[int] = None
    issue_keys: Optional[List[str]] = None  # if None: use all issues from session


class CreateWorkflowRequest(BaseModel):
    workspace_id: int
    site_url: str
    issue_key: str
    issue_id: Optional[int] = None
    session_id: Optional[int] = None
    trigger_source: str = "user"
    approval_mode_override: Optional[str] = None  # override policy default


class ApproveRequest(BaseModel):
    approved_by: str


class BulkCreateRequest(BaseModel):
    workspace_id: int
    site_url: str
    session_id: int
    issue_keys: List[str]  # only auto_fix_allowed and assisted_only issues
    trigger_source: str = "user"


# ── Helper: load issues from a session ───────────────────────────────────────

def _load_session_issues(
    workspace_id: int,
    site_url: str,
    session_id: Optional[int],
    db: Session,
) -> tuple[Optional[int], List[Any]]:
    """
    Load AuditIssue rows for a session.
    If session_id is None, use the most recent completed session for the site.
    Returns (resolved_session_id, issues_list).
    """
    if session_id is None:
        sess = (
            db.query(AuditSession)
            .filter(
                AuditSession.workspace_id == workspace_id,
                AuditSession.site_url == site_url,
                AuditSession.status == "completed",
            )
            .order_by(AuditSession.completed_at.desc())
            .first()
        )
        if not sess:
            return None, []
        session_id = sess.id
    else:
        # A caller-supplied session_id must belong to the authorized workspace.
        sess = db.query(AuditSession).filter(
            AuditSession.id == session_id,
            AuditSession.workspace_id == workspace_id,
        ).first()
        if not sess:
            return None, []

    issues = (
        db.query(AuditIssue)
        .filter(AuditIssue.session_id == session_id)
        .all()
    )
    return session_id, issues


# ── Helper: hand a workflow run to the Celery worker pool ────────────────────

def _queue_workflow_run(workflow_id: int, background_tasks: BackgroundTasks) -> None:
    """
    Dispatch run_workflow to a Celery worker, falling back to an in-process
    BackgroundTask only when Celery genuinely isn't configured.

    run_workflow executes every step of the workflow (audit fetch → AI fix →
    apply to the customer's live site → verify) and can run for many minutes.
    As a FastAPI BackgroundTask that run happened inside the API process, so a
    single long scan blocked an API worker for its whole duration; the
    worker_critical / worker_default / worker_low pools already deployed in
    docker-compose.yml exist precisely to absorb this.

    Availability check follows articles.py: `tasks._task_or_noop` leaves the
    function undecorated when Celery/Redis is absent (dev mode), so the plain
    function has no `apply_async` and we run in-process exactly as before. A
    dispatch that raises (broker unreachable) also falls back rather than
    silently dropping a user-triggered workflow.

    Dispatching the same workflow twice is safe: run_workflow claims the row
    under a row-level lock and returns if it is no longer "pending".
    """
    from app.tasks import run_workflow_task

    if hasattr(run_workflow_task, "apply_async"):
        try:
            task = run_workflow_task.apply_async(args=[workflow_id])
            logger.info(
                "Celery task dispatched: task_id=%s workflow=%s", task.id, workflow_id
            )
            return
        except Exception as exc:
            logger.warning(
                "Celery dispatch failed for workflow %s (%s) — running in-process",
                workflow_id, exc,
            )

    background_tasks.add_task(run_workflow, workflow_id, SessionLocal)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/eligibility")
def check_eligibility(
    body: EligibilityRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Dict[str, Any]:
    """
    Classify all (or filtered) issues from a session into automation eligibility buckets.
    Returns classified list + summary counts.
    """
    assert_workspace_access(body.workspace_id, current_user)
    try:
        resolved_session_id, issues = _load_session_issues(
            body.workspace_id, body.site_url, body.session_id, db
        )
    except Exception as exc:
        logger.error("eligibility: DB error: %s", exc)
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")

    # Filter by requested issue_keys if provided
    if body.issue_keys:
        key_set = set(body.issue_keys)
        issues = [iss for iss in issues if getattr(iss, "issue_type", None) in key_set]

    classified = classify_issues(issues)

    # Apply workspace-level Solo Safety Policy cap (Phase 11)
    try:
        from app.services.solo_policy_service import apply_workspace_cap, row_to_policy
        from sqlalchemy import text as _text
        _row = db.execute(
            _text(
                "SELECT solo_policy_mode, solo_pause_all, solo_dry_run_first, "
                "solo_auto_recheck, solo_disable_prod_apply, solo_overwrite_protect, "
                "solo_policy_overrides FROM workspaces WHERE id = :id"
            ),
            {"id": body.workspace_id},
        ).mappings().first()
        _policy = row_to_policy(_row)
        for _item in classified:
            _item["effective_mode"] = apply_workspace_cap(
                _item["issue_key"], _item["effective_mode"], _policy
            )
            _item["can_automate"] = _item["effective_mode"] in (
                "auto_fix_allowed", "assisted_only", "approval_required"
            )
    except Exception:
        pass  # policy unavailable: fall back to issue-level defaults

    # Summary counts by effective mode
    auto_fix_count = sum(1 for c in classified if c["effective_mode"] == "auto_fix_allowed")
    assisted_count = sum(1 for c in classified if c["effective_mode"] == "assisted_only")
    approval_required_count = sum(1 for c in classified if c["effective_mode"] == "approval_required")
    manual_count = sum(1 for c in classified if c["effective_mode"] == "manual_only")
    external_count = sum(1 for c in classified if c["effective_mode"] == "external_only")

    return {
        "status": "ok",
        "site_url": body.site_url,
        "session_id": resolved_session_id,
        "classified": classified,
        "summary": {
            "total": len(classified),
            "auto_fix_count": auto_fix_count,
            "assisted_count": assisted_count,
            "approval_required_count": approval_required_count,
            "manual_count": manual_count,
            "external_count": external_count,
        },
    }


@router.post("/workflow/create")
def create_workflow_endpoint(
    body: CreateWorkflowRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Dict[str, Any]:
    """
    Create a new automation workflow for a single issue.
    If approval_mode is auto_approve, the workflow is immediately queued as a background task.
    Otherwise, it waits in awaiting_approval until approved.
    """
    assert_workspace_access(body.workspace_id, current_user)
    policy = get_policy(body.issue_key)
    if policy.get("workflow_type") is None:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "not_automatable",
                "issue_key": body.issue_key,
                "mode": policy.get("mode"),
                "reason": f"Issue '{body.issue_key}' has mode={policy.get('mode')} — no automation workflow available.",
            },
        )

    try:
        workflow = create_workflow(
            issue_key=body.issue_key,
            issue_id=body.issue_id,
            session_id=body.session_id,
            workspace_id=body.workspace_id,
            site_url=body.site_url,
            trigger_source=body.trigger_source,
            approval_mode_override=body.approval_mode_override,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("create_workflow: unexpected error: %s", exc)
        raise HTTPException(status_code=500, detail=f"Failed to create workflow: {exc}")

    # Always queue the run — run_workflow handles the approval gate internally
    _queue_workflow_run(workflow.id, background_tasks)

    approval_mode = workflow.approval_mode
    if approval_mode == "auto_approve":
        msg = "Workflow started"
    else:
        msg = "Workflow created — approval required before execution"

    return {
        "status": "ok",
        "workflow": workflow.to_dict(),
        "message": msg,
    }


@router.get("/workflow/{workflow_id}")
def get_workflow(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Dict[str, Any]:
    """Return full workflow details including step audit trail."""
    details = get_workflow_details(workflow_id, db)
    if details is None:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    assert_workspace_access(details.get("workspace_id"), current_user)
    return details


@router.post("/workflow/{workflow_id}/approve")
def approve_workflow_endpoint(
    workflow_id: int,
    body: ApproveRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_editor),
) -> Dict[str, Any]:
    """
    Approve a workflow that is awaiting_approval.
    Immediately resumes execution as a background task.
    Editor-or-above only — approval authorizes writing AI-generated fixes to a
    live site. `approved_by` is taken from the authenticated user, not the
    request body, so the audit trail can't be spoofed by the caller.
    """
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    assert_workspace_access(wf.workspace_id, current_user)

    approved = approve_workflow(workflow_id, current_user.email, db)
    if not approved:
        raise HTTPException(
            status_code=400,
            detail=f"Workflow {workflow_id} cannot be approved (not found or not in awaiting_approval state).",
        )
    _queue_workflow_run(workflow_id, background_tasks)
    return {"status": "ok", "message": "Workflow approved and resumed"}


@router.post("/workflow/{workflow_id}/cancel")
def cancel_workflow_endpoint(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_editor),
) -> Dict[str, Any]:
    """Cancel a pending, awaiting_approval, or paused workflow. Editor-or-above only."""
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    assert_workspace_access(wf.workspace_id, current_user)

    cancelled = cancel_workflow(workflow_id, db)
    return {"status": "ok", "cancelled": cancelled}


@router.post("/workflow/{workflow_id}/rollback")
def rollback_workflow_endpoint(
    workflow_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_editor),
) -> Dict[str, Any]:
    """
    Mark a completed or failed workflow as rolled back. Editor-or-above only.
    Actual content restoration is handled by the rollback step (called async by caller if needed).
    """
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    assert_workspace_access(wf.workspace_id, current_user)

    rolled_back = rollback_workflow(workflow_id, db)
    return {"status": "ok", "rolled_back": rolled_back}


@router.post("/workflow/{workflow_id}/retry")
def retry_workflow_endpoint(
    workflow_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_editor),
) -> Dict[str, Any]:
    """
    Requeue a failed workflow for retry starting from the last failed step.
    Only allowed if status is 'failed'.

    The failed -> pending transition is a check-then-write like approve / cancel /
    rollback, so it takes the same row-level write lock (see
    ``workflow_engine._lock_workflow``). Unlocked, two near-simultaneous retries
    (double-click, client retry) both read "failed", both pass the guard, and the
    slower one's UPDATE lands *after* the first retry's orchestrator has already
    moved the row on — writing "pending" over "running", "escalated" or
    "rolled_back". That is not harmless: it both discards a terminal state the
    engine or the rollback endpoint wrote under its own lock, and manufactures a
    fresh claimable "pending" that lets a *second* run_workflow claim the row and
    dispatch apply steps against a live site alongside the first. The lost update
    on retry_count also under-counts attempts, so run_workflow's
    ``retry_count >= max_retries`` escalation guard fires one attempt late.

    Under the lock the second caller blocks, then re-reads status ("pending" or
    "running") and gets a 400 instead.
    """
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
    if not wf:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    assert_workspace_access(wf.workspace_id, current_user)

    # Re-read the row under a row-level write lock and re-check the guard against
    # that fresh value — the pre-lock read above is only for 404 / authorisation.
    wf = _lock_workflow(db, workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail=f"Workflow {workflow_id} not found.")
    if wf.status != "failed":
        raise HTTPException(
            status_code=400,
            detail=f"Workflow {workflow_id} is not in 'failed' state (current: {wf.status}).",
        )

    # Reset to the last failed step (current_step_index already points there after failure)
    wf.status = "pending"
    wf.retry_count = (wf.retry_count or 0) + 1
    # Commit while still holding the lock, then queue the orchestrator: the locked
    # window covers only the check + transition, never the background run.
    db.commit()

    _queue_workflow_run(workflow_id, background_tasks)
    return {"status": "ok", "message": "Workflow requeued for retry"}


@router.get("/workflows/list")
def list_workflows_endpoint(
    workspace_id: int = Depends(require_workspace_access),
    site_url: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """List workflows for a workspace with optional filters."""
    workflows = list_workflows(workspace_id, db, site_url=site_url, status=status, limit=limit)
    return {"workflows": workflows}


@router.get("/workflows/stats")
def get_automation_stats_endpoint(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return aggregate automation stats for a workspace."""
    return get_automation_stats(workspace_id, db)


@router.post("/bulk/create")
def bulk_create_workflows(
    body: BulkCreateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Dict[str, Any]:
    """
    Create workflows for multiple issues in a session.
    Skips issues that are not automatable per policy.
    Auto-approve workflows are immediately queued.
    """
    assert_workspace_access(body.workspace_id, current_user)
    # Load issues from session
    try:
        _, issues = _load_session_issues(body.workspace_id, body.site_url, body.session_id, db)
    except Exception as exc:
        logger.error("bulk_create: DB error loading issues: %s", exc)
        raise HTTPException(status_code=500, detail=f"Database error: {exc}")

    # Build lookup: issue_type -> AuditIssue
    issue_map: Dict[str, Any] = {}
    for iss in issues:
        key = getattr(iss, "issue_type", None)
        if key:
            issue_map[key] = iss

    created_workflows = []
    skipped_keys = []

    for issue_key in body.issue_keys:
        policy = get_policy(issue_key)
        if policy.get("workflow_type") is None:
            skipped_keys.append({"issue_key": issue_key, "reason": f"mode={policy.get('mode')} — not automatable"})
            continue

        issue_obj = issue_map.get(issue_key)
        issue_id = getattr(issue_obj, "id", None) if issue_obj else None

        try:
            workflow = create_workflow(
                issue_key=issue_key,
                issue_id=issue_id,
                session_id=body.session_id,
                workspace_id=body.workspace_id,
                site_url=body.site_url,
                trigger_source=body.trigger_source,
                approval_mode_override=None,
                db=db,
            )
            created_workflows.append(workflow)
            # Queue immediately — run_workflow handles approval gate
            _queue_workflow_run(workflow.id, background_tasks)
        except ValueError as exc:
            skipped_keys.append({"issue_key": issue_key, "reason": str(exc)})
        except Exception as exc:
            logger.error("bulk_create: failed to create workflow for %s: %s", issue_key, exc)
            skipped_keys.append({"issue_key": issue_key, "reason": f"Unexpected error: {exc}"})

    return {
        "created": len(created_workflows),
        "skipped": len(skipped_keys),
        "skipped_details": skipped_keys,
        "workflows": [wf.to_dict() for wf in created_workflows],
    }


@router.get("/policy")
def get_policy_endpoint(
    issue_key: Optional[str] = Query(None),
) -> Dict[str, Any]:
    """
    Return policy details for one issue key, or the full policy registry.
    """
    if issue_key:
        return get_policy(issue_key)

    # Return all policies with mode metadata annotations
    result: Dict[str, Any] = {}
    for key, policy in AUTO_FIX_POLICY.items():
        mode = policy.get("mode", "manual_only")
        result[key] = {
            **policy,
            "issue_key": key,
            **MODE_META.get(mode, {}),
        }
    return {
        "policies": result,
        "mode_meta": MODE_META,
        "workflow_types": list(WORKFLOW_TEMPLATES.keys()),
    }
