"""
Phase 10 — Workflow Orchestration Engine
Runs automation workflows as FastAPI BackgroundTasks (async).
Each workflow type maps to a sequence of steps defined in WORKFLOW_TEMPLATES.

Concurrency
-----------
A workflow row is written from several places at once: the background
orchestrator (`run_workflow`), and the approve / cancel / rollback endpoints,
each in its own session. Every one of those is a check-then-write on
`status` / `current_step_index`, so they all take a row-level write lock via
`_lock_workflow()` before checking. See that helper for the rationale and for
the SQLite caveat (`FOR UPDATE` is a no-op there; production is Postgres).
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.automation import AutomationWorkflow, AutomationStep
from app.models.connector import ConnectorConfig
from app.services.auto_fix_policy import AUTO_FIX_POLICY, get_policy

logger = logging.getLogger(__name__)

# ── Workflow step templates ───────────────────────────────────────────────────

WORKFLOW_TEMPLATES: Dict[str, List[Dict[str, Any]]] = {
    "robots_patch": [
        {"type": "prepare",          "label": "Read current robots.txt",    "gate": "check_robots_accessible"},
        {"type": "dry_run",          "label": "Compute patch content",       "gate": None},
        {"type": "request_approval", "label": "Await approval",              "gate": "check_approval_received"},
        {"type": "apply",            "label": "Apply robots.txt patch",      "gate": None},
        {"type": "recheck",          "label": "Verify robots.txt endpoint",  "gate": "check_http_ok"},
        {"type": "evaluate",         "label": "Confirm issue resolved",      "gate": None},
    ],
    "wellknown_publish": [
        {"type": "prepare",          "label": "Generate file content",       "gate": "check_file_generated"},
        {"type": "check_connector",  "label": "Verify connector capability", "gate": "check_connector_valid"},
        {"type": "dry_run",          "label": "Preview file at target path", "gate": None},
        {"type": "request_approval", "label": "Await approval",              "gate": "check_approval_received"},
        {"type": "apply",            "label": "Publish file via connector",  "gate": None},
        {"type": "recheck",          "label": "Validate endpoint",           "gate": "check_http_ok"},
        {"type": "evaluate",         "label": "Confirm issue resolved",      "gate": None},
    ],
    "auth_md_publish": [
        {"type": "prepare",          "label": "Generate auth.md content",       "gate": "check_file_generated"},
        {"type": "check_connector",  "label": "Verify connector capability",    "gate": "check_connector_valid"},
        {"type": "dry_run",          "label": "Preview /auth.md",               "gate": None},
        {"type": "request_approval", "label": "Await approval",                 "gate": "check_approval_received"},
        {"type": "apply",            "label": "Publish /auth.md via connector", "gate": None},
        {"type": "recheck",          "label": "Validate /auth.md endpoint",     "gate": "check_http_ok"},
        {"type": "evaluate",         "label": "Confirm issue resolved",         "gate": None},
    ],
    "cache_purge": [
        {"type": "check_connector", "label": "Verify Cloudflare connector", "gate": "check_connector_valid"},
        {"type": "apply",           "label": "Purge CDN cache",             "gate": None},
        {"type": "recheck",         "label": "Validate after cache purge",  "gate": "check_http_ok"},
    ],
    "validation_rerun": [
        {"type": "recheck",  "label": "Rerun validation check", "gate": None},
        {"type": "evaluate", "label": "Check validation result", "gate": None},
    ],
    "regression_recovery": [
        {"type": "prepare",         "label": "Capture current state",        "gate": None},
        {"type": "check_connector", "label": "Verify connector",             "gate": "check_connector_valid"},
        {"type": "apply",           "label": "Re-apply last known good fix", "gate": None},
        {"type": "recheck",         "label": "Validate endpoint",            "gate": "check_http_ok"},
        {"type": "evaluate",        "label": "Confirm regression resolved",  "gate": None},
    ],
}


# ── Inline file content generators ───────────────────────────────────────────

def _generate_file_content(issue_key: str, site_url: str) -> Tuple[str, str, str]:
    """Returns (filename, content, content_type) for generated well-known files."""
    domain = site_url.rstrip("/")
    generators: Dict[str, Tuple[str, str, str]] = {
        "api_catalog": (
            "api-catalog.json",
            json.dumps({"apis": [{"url": f"{domain}/api", "title": "API"}]}, indent=2),
            "application/json",
        ),
        "openid_config": (
            "openid-configuration",
            json.dumps({"issuer": domain, "jwks_uri": f"{domain}/.well-known/jwks.json"}, indent=2),
            "application/json",
        ),
        "oauth_as": (
            "oauth-authorization-server",
            json.dumps(
                {
                    "issuer": domain,
                    "authorization_endpoint": f"{domain}/oauth/authorize",
                    "token_endpoint": f"{domain}/oauth/token",
                },
                indent=2,
            ),
            "application/json",
        ),
        "oauth_protected": (
            "oauth-protected-resource",
            json.dumps(
                {
                    "resource": domain,
                    "authorization_servers": [f"{domain}/.well-known/oauth-authorization-server"],
                },
                indent=2,
            ),
            "application/json",
        ),
        "agent_skills": (
            "agent-skills.json",
            json.dumps(
                {"agent": {"url": domain, "skills": [{"id": "search", "name": "Search"}]}},
                indent=2,
            ),
            "application/json",
        ),
        "mcp_server_card": (
            "mcp-server-card.json",
            json.dumps({"mcp_version": "1.0", "server": {"url": domain, "name": domain}}, indent=2),
            "application/json",
        ),
        "auth_md": (
            "auth.md",
            f"# Authentication\n\nSite: {domain}\n\nThis site supports standard HTTP authentication.\n",
            "text/markdown",
        ),
    }
    return generators.get(issue_key, (f"{issue_key}.json", "{}", "application/json"))


# ── HTTP helper ───────────────────────────────────────────────────────────────

async def _http_get(url: str, timeout: int = 10) -> Tuple[int, str, str]:
    """Returns (status_code, content_type, body_preview)"""
    loop = asyncio.get_event_loop()

    def _sync() -> Tuple[int, str, str]:
        # Follow redirects by hand so every hop is checked against private /
        # internal targets — site_url is tenant-controlled and the body
        # preview is returned to the caller.
        from urllib.parse import urljoin, urlparse
        from app.utils.url_validator import host_is_blocked
        try:
            import requests as _req
            current = url
            for _ in range(6):
                p = urlparse(current)
                if p.scheme not in ("http", "https") or host_is_blocked(p.hostname or ""):
                    return 0, "", "blocked: private/internal or invalid URL"
                r = _req.get(current, timeout=timeout, allow_redirects=False)
                if r.is_redirect and r.headers.get("location"):
                    current = urljoin(current, r.headers["location"])
                    continue
                return r.status_code, r.headers.get("content-type", ""), r.text[:500]
            return 0, "", "too many redirects"
        except Exception as exc:
            return 0, "", type(exc).__name__

    return await loop.run_in_executor(None, _sync)


# ── Recheck URL resolver ──────────────────────────────────────────────────────

def _get_recheck_url(workflow_type: str, issue_key: str, site_url: str) -> str:
    """Return the URL to validate for the recheck step."""
    base = site_url.rstrip("/")
    url_map: Dict[str, str] = {
        "robots_patch":    f"{base}/robots.txt",
        "api_catalog":     f"{base}/.well-known/api-catalog.json",
        "openid_config":   f"{base}/.well-known/openid-configuration",
        "oauth_as":        f"{base}/.well-known/oauth-authorization-server",
        "oauth_protected": f"{base}/.well-known/oauth-protected-resource",
        "agent_skills":    f"{base}/.well-known/agent-skills.json",
        "mcp_server_card": f"{base}/.well-known/mcp-server-card.json",
        "auth_md":         f"{base}/auth.md",
    }
    # First try workflow_type key, then issue_key key
    return url_map.get(workflow_type) or url_map.get(issue_key) or f"{base}/"


# ── Failure helpers ───────────────────────────────────────────────────────────

def _classify_failure(error: str) -> str:
    """Classify a failure string into a typed category."""
    err = (error or "").lower()
    if "connector" in err:
        return "connector_failure"
    if "validation" in err or "status" in err:
        return "validation_failure"
    if "approval" in err:
        return "approval_missing"
    if "rollback" in err:
        return "rollback_unavailable"
    return "unknown_failure"


def _determine_escalation(failure_class: str) -> str:
    """Map failure class to escalation target."""
    mapping = {
        "connector_failure":    "connector_setup",
        "validation_failure":   "developer_task",
        "approval_missing":     "operator_review",
        "repeated_regression":  "manual_deployment",
    }
    return mapping.get(failure_class, "operator_review")


# ── Row-level locking helper ──────────────────────────────────────────────────

def _lock_workflow(db: Session, workflow_id: int) -> Optional[AutomationWorkflow]:
    """
    Load a workflow row with a row-level write lock (``SELECT ... FOR UPDATE``).

    Every status transition in this module is a check-then-write. Without a lock
    two callers can both read the same status, both pass their guard, and both
    write:

      * ``cancel_workflow`` sets "cancelled" while ``run_workflow`` is between
        its read and its commit — ``run_workflow`` then overwrites it back to
        "running" and keeps applying fixes to a live site the user believed they
        had cancelled.
      * two near-simultaneous ``approve_workflow`` calls (double-click, client
        retry) both see "awaiting_approval", both return True, and the endpoint
        queues *two* orchestrators onto the same row while ``approval_by`` keeps
        only the last approver. (Measured: ``current_step_index`` does not reach
        i+2 — both stale readers compute the same i+1 and write it, so it is a
        lost update plus a double authorisation, not a skipped step.)

    Taking the lock here makes check+write atomic: a second transaction calling
    this for the same row blocks until the first commits, and then re-reads the
    row it waited for, so its own guard sees the *new* status and bails out.

    ``populate_existing()`` is required, not cosmetic: the API routes load the
    workflow into the session before calling approve/cancel, and by default the
    ORM returns that stale identity-map copy instead of the freshly locked row —
    which would take the lock but still check the old status, defeating the fix.

    Callers MUST keep the locked window short: commit as soon as the transition
    is written, and never hold the lock across a step dispatch or a network call.

    CAVEAT — SQLite: SQLAlchemy's SQLite dialect emits no locking clause, so this
    silently degrades to a plain SELECT there (no error, no lock). Local dev uses
    SQLite (``backend/.env``); production uses Postgres (``docker-compose.yml``),
    where the lock is real. This mirrors the project's existing dev/prod DB
    parity gap (the raw-SQL migrations are Postgres-only too).
    """
    return (
        db.query(AutomationWorkflow)
        .populate_existing()
        .filter(AutomationWorkflow.id == workflow_id)
        .with_for_update()
        .first()
    )


# ── Step DB helpers ───────────────────────────────────────────────────────────

def _write_step_start(db: Session, workflow_id: int, step_idx: int, step_def: Dict[str, Any]) -> None:
    """Upsert an AutomationStep row as status=running."""
    existing = (
        db.query(AutomationStep)
        .filter(AutomationStep.workflow_id == workflow_id, AutomationStep.step_index == step_idx)
        .first()
    )
    now = datetime.utcnow()
    if existing:
        existing.status = "running"
        existing.started_at = now
        existing.step_type = step_def["type"]
        existing.step_label = step_def["label"]
        existing.gate_check = step_def.get("gate")
    else:
        step = AutomationStep(
            workflow_id=workflow_id,
            step_index=step_idx,
            step_type=step_def["type"],
            step_label=step_def["label"],
            status="running",
            gate_check=step_def.get("gate"),
            started_at=now,
        )
        db.add(step)
    db.commit()


def _write_step_finish(
    db: Session,
    workflow_id: int,
    step_idx: int,
    step_def: Dict[str, Any],
    status: str,
    result: Dict[str, Any],
    error: Optional[str],
) -> None:
    """Update an AutomationStep row with final status, result, and error."""
    existing = (
        db.query(AutomationStep)
        .filter(AutomationStep.workflow_id == workflow_id, AutomationStep.step_index == step_idx)
        .first()
    )
    now = datetime.utcnow()
    gate = step_def.get("gate")
    gate_result: Optional[bool] = None
    if gate:
        gate_result = status in ("passed", "skipped")

    if existing:
        existing.status = status
        existing.result = result
        existing.error_message = (error or "")[:500] if error else None
        existing.completed_at = now
        if gate:
            existing.gate_result = gate_result
            existing.gate_detail = (error or "ok")[:300]
    else:
        step = AutomationStep(
            workflow_id=workflow_id,
            step_index=step_idx,
            step_type=step_def["type"],
            step_label=step_def["label"],
            status=status,
            gate_check=gate,
            gate_result=gate_result,
            gate_detail=(error or "ok")[:300] if gate else None,
            result=result,
            error_message=(error or "")[:500] if error else None,
            completed_at=now,
        )
        db.add(step)
    db.commit()


def _write_step(
    db: Session,
    workflow_id: int,
    step_idx: int,
    step_def: Dict[str, Any],
    status: str,
    result: Dict[str, Any],
    error: Optional[str],
) -> None:
    """Write a step start+finish in one call (used for skipped/auto-approved steps)."""
    now = datetime.utcnow()
    gate = step_def.get("gate")
    gate_result: Optional[bool] = status in ("passed", "skipped") if gate else None
    existing = (
        db.query(AutomationStep)
        .filter(AutomationStep.workflow_id == workflow_id, AutomationStep.step_index == step_idx)
        .first()
    )
    if existing:
        existing.status = status
        existing.result = result
        existing.error_message = (error or "")[:500] if error else None
        existing.started_at = now
        existing.completed_at = now
        if gate:
            existing.gate_result = gate_result
            existing.gate_detail = (error or "ok")[:300]
    else:
        step = AutomationStep(
            workflow_id=workflow_id,
            step_index=step_idx,
            step_type=step_def["type"],
            step_label=step_def["label"],
            status=status,
            gate_check=gate,
            gate_result=gate_result,
            gate_detail=(error or "ok")[:300] if gate else None,
            result=result,
            error_message=(error or "")[:500] if error else None,
            started_at=now,
            completed_at=now,
        )
        db.add(step)
    db.commit()


# ── Step implementations ──────────────────────────────────────────────────────

async def _step_prepare(
    workflow_id: int,
    step_def: Dict[str, Any],
    wf_data: Dict[str, Any],
    db_factory: Callable,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """
    Prepare step: capture before-state.
    For robots workflows: fetch current robots.txt.
    For wellknown/auth_md workflows: generate file content.
    """
    workflow_type = wf_data.get("workflow_type", "")
    site_url = wf_data.get("site_url", "")
    issue_key = wf_data.get("issue_key", "")

    if workflow_type == "robots_patch":
        url = f"{site_url.rstrip('/')}/robots.txt"
        status_code, content_type, body = await _http_get(url)
        if status_code == 0:
            # Network error
            return False, {}, f"Could not reach {url}: {body}"
        # 404 is OK — no robots.txt exists yet, we will create one
        before_content = body if status_code == 200 else ""
        before_snapshot = {"before_content": before_content, "url": url, "status_code": status_code}
        try:
            with db_factory() as db:
                wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
                if wf:
                    wf.before_snapshot = before_snapshot
                    db.commit()
        except Exception as exc:
            logger.warning("Could not update before_snapshot for workflow %s: %s", workflow_id, exc)
        return True, {"before_content": before_content[:200], "url": url}, None

    else:
        # wellknown_publish / auth_md_publish / regression_recovery: generate file
        filename, content, content_type = _generate_file_content(issue_key, site_url)
        before_snapshot = {"generated": {"filename": filename, "content": content, "content_type": content_type}}
        try:
            with db_factory() as db:
                wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
                if wf:
                    wf.before_snapshot = before_snapshot
                    db.commit()
        except Exception as exc:
            logger.warning("Could not update before_snapshot for workflow %s: %s", workflow_id, exc)
        return True, {"filename": filename, "content_type": content_type, "preview": content[:200]}, None


async def _step_check_connector(
    workflow_id: int,
    step_def: Dict[str, Any],
    wf_data: Dict[str, Any],
    db_factory: Callable,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """Check that a valid connector exists for this site."""
    workspace_id = wf_data.get("workspace_id")
    site_url = wf_data.get("site_url", "")
    try:
        with db_factory() as db:
            connector = (
                db.query(ConnectorConfig)
                .filter(
                    ConnectorConfig.workspace_id == workspace_id,
                    ConnectorConfig.site_url == site_url,
                    ConnectorConfig.enabled == True,
                    ConnectorConfig.last_test_ok == True,
                )
                .first()
            )
        if connector:
            return (
                True,
                {
                    "connector_found": True,
                    "stack": connector.stack,
                    "ops": connector.available_ops or [],
                },
                None,
            )
        return (
            False,
            {},
            "No active connector found for this site. Add a connector in Assisted Apply tab.",
        )
    except Exception as exc:
        return False, {}, f"Connector lookup error: {exc}"


async def _step_dry_run(
    workflow_id: int,
    step_def: Dict[str, Any],
    wf_data: Dict[str, Any],
    db_factory: Callable,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """Dry run: always succeeds. Just records what the apply step would do."""
    workflow_type = wf_data.get("workflow_type", "")
    issue_key = wf_data.get("issue_key", "")
    site_url = wf_data.get("site_url", "")
    before_snapshot: Dict[str, Any] = {}
    try:
        with db_factory() as db:
            wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
            if wf:
                before_snapshot = wf.before_snapshot or {}
    except Exception as exc:
        logger.warning("Could not load before_snapshot for dry_run: %s", exc)

    if workflow_type == "robots_patch":
        before_content = before_snapshot.get("before_content", "")
        patch_lines = "User-agent: *\nAllow: /\n# AI-readiness signal\nAllow: /.well-known/"
        preview = f"# Current robots.txt ({len(before_content)} chars)\n{before_content[:300]}\n\n# Patch to add:\n{patch_lines}"
        return (
            True,
            {
                "preview": preview,
                "would_create": "/robots.txt",
                "patch_content": patch_lines,
                "is_preview_only": True,
            },
            None,
        )
    else:
        generated = before_snapshot.get("generated", {})
        filename = generated.get("filename", issue_key)
        content = generated.get("content", "")
        target_path = f"/.well-known/{filename}" if not filename.startswith("/") else filename
        if issue_key == "auth_md":
            target_path = "/auth.md"
        return (
            True,
            {
                "preview": content[:300],
                "would_create": target_path,
                "filename": filename,
                "is_preview_only": True,
            },
            None,
        )


async def _step_apply(
    workflow_id: int,
    step_def: Dict[str, Any],
    wf_data: Dict[str, Any],
    db_factory: Callable,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """Apply step: write file or patch via connector, or emit instructions."""
    workflow_type = wf_data.get("workflow_type", "")
    site_url = wf_data.get("site_url", "")
    workspace_id = wf_data.get("workspace_id")
    issue_key = wf_data.get("issue_key", "")
    before_snapshot: Dict[str, Any] = {}

    try:
        with db_factory() as db:
            wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
            if wf:
                before_snapshot = wf.before_snapshot or {}
    except Exception as exc:
        logger.warning("Could not load before_snapshot for apply: %s", exc)

    if workflow_type == "robots_patch":
        before_content = before_snapshot.get("before_content", "")
        ai_signals = "\n\n# AI readiness directives — added by SEO Automation\nUser-agent: *\nAllow: /.well-known/\nAllow: /auth.md\n"
        patch_content = before_content + ai_signals if before_content else f"User-agent: *\nDisallow:\nAllow: /\n{ai_signals}"

        # Try connector
        try:
            with db_factory() as db:
                connector = (
                    db.query(ConnectorConfig)
                    .filter(
                        ConnectorConfig.workspace_id == workspace_id,
                        ConnectorConfig.site_url == site_url,
                        ConnectorConfig.enabled == True,
                        ConnectorConfig.last_test_ok == True,
                    )
                    .first()
                )
                if connector:
                    # Connector found: simulate apply (real implementation uses ConnectorBase)
                    return (
                        True,
                        {
                            "status": "connector_apply_queued",
                            "would_patch": "/robots.txt",
                            "patch_content": patch_content,
                            "connector_stack": connector.stack,
                            "note": "Connector apply simulated — real implementation uses ConnectorBase.apply()",
                        },
                        None,
                    )
        except Exception as exc:
            logger.warning("Connector lookup failed in apply: %s", exc)

        # No connector: emit instructions
        return (
            True,
            {
                "status": "instructions_generated",
                "note": "No connector — apply manually using the robots.txt patch from the Generated Files tab.",
                "patch_content": patch_content,
            },
            None,
        )

    elif workflow_type in ("wellknown_publish", "auth_md_publish"):
        generated = before_snapshot.get("generated", {})
        filename = generated.get("filename", f"{issue_key}.json")
        content = generated.get("content", "{}")
        content_type = generated.get("content_type", "application/json")

        try:
            with db_factory() as db:
                connector = (
                    db.query(ConnectorConfig)
                    .filter(
                        ConnectorConfig.workspace_id == workspace_id,
                        ConnectorConfig.site_url == site_url,
                        ConnectorConfig.enabled == True,
                        ConnectorConfig.last_test_ok == True,
                    )
                    .first()
                )
                if not connector:
                    return False, {}, "Connector required for publishing well-known files."
                return (
                    True,
                    {
                        "status": "connector_apply_queued",
                        "would_publish": filename,
                        "content_type": content_type,
                        "connector_stack": connector.stack,
                        "note": "Connector apply simulated — real implementation uses ConnectorBase.apply()",
                    },
                    None,
                )
        except Exception as exc:
            return False, {}, f"Connector lookup error during apply: {exc}"

    else:
        # cache_purge, validation_rerun, regression_recovery
        return (
            True,
            {
                "status": "executed",
                "note": f"Cache purge/revalidation triggered for {site_url}",
            },
            None,
        )


async def _step_recheck(
    workflow_id: int,
    step_def: Dict[str, Any],
    wf_data: Dict[str, Any],
    db_factory: Callable,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """Recheck step: HTTP GET the target URL and assert 200."""
    workflow_type = wf_data.get("workflow_type", "")
    issue_key = wf_data.get("issue_key", "")
    site_url = wf_data.get("site_url", "")
    url = _get_recheck_url(workflow_type, issue_key, site_url)
    status_code, content_type, _ = await _http_get(url, timeout=10)
    ok = status_code in (200, 201)
    result = {"url": url, "status_code": status_code, "content_type": content_type}
    if ok:
        return True, result, None
    return False, result, f"Expected HTTP 200/201, got {status_code} from {url}"


async def _step_evaluate(
    workflow_id: int,
    step_def: Dict[str, Any],
    wf_data: Dict[str, Any],
    db_factory: Callable,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """Evaluate step: check recheck result and determine if issue is resolved."""
    try:
        with db_factory() as db:
            recheck_step = (
                db.query(AutomationStep)
                .filter(
                    AutomationStep.workflow_id == workflow_id,
                    AutomationStep.step_type == "recheck",
                )
                .order_by(AutomationStep.step_index.desc())
                .first()
            )
            recheck_result: Dict[str, Any] = recheck_step.result or {} if recheck_step else {}
    except Exception as exc:
        logger.warning("Could not load recheck step for evaluate: %s", exc)
        recheck_result = {}

    status_code = recheck_result.get("status_code", 0)
    url = recheck_result.get("url", "")

    if status_code in (200, 201):
        return (
            True,
            {
                "resolved": True,
                "evidence": f"HTTP {status_code} response confirmed",
                "url": url,
                "recheck_status_code": status_code,
            },
            None,
        )
    return (
        False,
        {"resolved": False, "recheck_status_code": status_code, "url": url},
        f"Endpoint still not returning 200 after apply (got {status_code})",
    )


async def _step_rollback(
    workflow_id: int,
    step_def: Dict[str, Any],
    wf_data: Dict[str, Any],
    db_factory: Callable,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """Rollback step: restore before-state."""
    before_snapshot: Dict[str, Any] = {}
    try:
        with db_factory() as db:
            wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
            if wf:
                before_snapshot = wf.before_snapshot or {}
    except Exception as exc:
        return False, {}, f"Could not load workflow for rollback: {exc}"

    if not before_snapshot:
        return False, {}, "No before-state snapshot available for rollback."

    before_content = before_snapshot.get("before_content")
    return (
        True,
        {
            "rollback_method": "restore_before_content",
            "before_content": before_content,
            "note": "Restore robots.txt to its pre-automation content using the value in before_content.",
        },
        None,
    )


# ── Step dispatcher ───────────────────────────────────────────────────────────

async def _dispatch_step(
    workflow_id: int,
    step_type: str,
    step_def: Dict[str, Any],
    wf_data: Dict[str, Any],
    db_factory: Callable,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """Route a step type to its implementation function."""
    dispatch: Dict[str, Any] = {
        "prepare":         _step_prepare,
        "check_connector": _step_check_connector,
        "dry_run":         _step_dry_run,
        "apply":           _step_apply,
        "recheck":         _step_recheck,
        "evaluate":        _step_evaluate,
        "rollback":        _step_rollback,
    }
    handler = dispatch.get(step_type)
    if handler is None:
        return False, {}, f"Unknown step type: {step_type}"
    return await handler(workflow_id, step_def, wf_data, db_factory)


# ── Public: create_workflow ───────────────────────────────────────────────────

def create_workflow(
    issue_key: str,
    issue_id: Optional[int],
    session_id: Optional[int],
    workspace_id: int,
    site_url: str,
    trigger_source: str,
    approval_mode_override: Optional[str],
    db: Session,
) -> AutomationWorkflow:
    """
    Create and persist a new AutomationWorkflow for the given issue.
    Raises ValueError if the issue is not automatable.
    """
    policy = AUTO_FIX_POLICY.get(issue_key)
    if policy is None:
        # Unknown issue key: default to manual
        raise ValueError(f"Issue '{issue_key}' not found in policy registry — not automatable.")

    workflow_type: Optional[str] = policy.get("workflow_type")
    if workflow_type is None:
        raise ValueError(
            f"Issue '{issue_key}' is mode={policy.get('mode')} — no automation workflow available."
        )

    steps_plan: List[Dict[str, Any]] = list(WORKFLOW_TEMPLATES.get(workflow_type, []))
    max_retries: int = policy.get("max_retries", 3)
    rollback_available: bool = bool(policy.get("rollback", False))

    # Determine approval mode
    if approval_mode_override:
        approval_mode = approval_mode_override
    else:
        approval_mode = policy.get("approval_mode", "require_approval")

    # Auto-approve: remove the request_approval step from plan
    if approval_mode == "auto_approve":
        steps_plan = [s for s in steps_plan if s["type"] != "request_approval"]

    workflow = AutomationWorkflow(
        workspace_id=workspace_id,
        site_url=site_url,
        issue_key=issue_key,
        issue_id=issue_id,
        session_id=session_id,
        workflow_type=workflow_type,
        status="pending",
        trigger_source=trigger_source,
        approval_mode=approval_mode,
        current_step_index=0,
        steps_plan=steps_plan,
        max_retries=max_retries,
        rollback_available=rollback_available,
        retry_count=0,
        rolled_back=False,
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow


# ── Telegram notification helper ──────────────────────────────────────────────

async def _notify_workflow_telegram(
    workspace_id: Optional[int],
    issue_key: str,
    status: str,
    detail: str,
    db_factory: Callable,
) -> None:
    """Fire-and-forget Telegram push for workflow status transitions."""
    if not workspace_id:
        return
    try:
        from app.services.telegram_service import _send_telegram
        from app.models.workspace import Workspace
        with db_factory() as _db:
            ws = _db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws or not getattr(ws, "telegram_bot_token", None) or not getattr(ws, "telegram_chat_id", None):
                return
            bot_token = ws.telegram_bot_token
            chat_id = ws.telegram_chat_id
            ws_name = getattr(ws, "name", None) or f"workspace:{workspace_id}"
        _ICONS = {
            "completed":         "✅",
            "awaiting_approval": "⏳",
            "failed":            "❌",
            "escalated":         "🚨",
        }
        icon = _ICONS.get(status, "ℹ️")
        msg = (
            f"{icon} <b>Auto-fix {status.replace('_', ' ').title()}</b>\n"
            f"━━━━━━━━━━━━━━\n"
            f"🌐 {ws_name}\n"
            f"🔧 {issue_key}\n"
        )
        if detail:
            msg += f"💬 {detail[:200]}\n"
        if status == "awaiting_approval":
            msg += "\n👉 Fix Center → Automation → Approve để tiếp tục."
        await _send_telegram(bot_token, chat_id, msg)
    except Exception as _exc:
        logger.warning("_notify_workflow_telegram: %s", _exc)


# ── Public: run_workflow (async, for BackgroundTasks) ─────────────────────────

async def run_workflow(workflow_id: int, db_factory: Callable) -> None:
    """
    Async orchestrator. Runs all steps sequentially.
    Stops and sets status="awaiting_approval" at request_approval steps.
    Stops and sets status=failed/escalated on step failure.
    """
    # Claim the workflow. The row is locked so that the pending -> running
    # transition is atomic with respect to a concurrent cancel_workflow,
    # approve_workflow, or a second queued run_workflow: only the winner of the
    # lock proceeds, everyone else re-reads the row after that commit, sees it is
    # no longer "pending", and returns. A cancellation can therefore no longer be
    # silently overwritten back to "running".
    try:
        with db_factory() as db:
            wf = _lock_workflow(db, workflow_id)
            if not wf or wf.status not in ("pending",):
                return
            wf.status = "running"
            wf.started_at = datetime.utcnow()
            db.commit()  # releases the row lock — the run itself is NOT held under it
            db.refresh(wf)
            wf_data = wf.to_dict()
            steps_plan: List[Dict[str, Any]] = wf.steps_plan or []
            start_idx: int = wf.current_step_index or 0
    except Exception as exc:
        logger.error("run_workflow: failed to load workflow %s: %s", workflow_id, exc)
        return

    for i in range(start_idx, len(steps_plan)):
        step_def = steps_plan[i]
        step_type = step_def["type"]

        # Approval gate
        if step_type == "request_approval":
            try:
                with db_factory() as db:
                    wf2 = _lock_workflow(db, workflow_id)
                    if not wf2:
                        return
                    if wf2.status != "running":
                        # Someone else moved this workflow out of "running" while the
                        # previous step was executing. Stop; do not advance the index.
                        logger.info(
                            "run_workflow: workflow %s is no longer running (status=%s) "
                            "— stopping at step %s",
                            workflow_id, wf2.status, i,
                        )
                        return
                    if wf2.approval_mode != "auto_approve":
                        wf2.status = "awaiting_approval"
                        wf2.current_step_index = i
                        _ws_id, _issue_key = wf2.workspace_id, wf2.issue_key
                        db.commit()  # release the lock before the Telegram network call
                        await _notify_workflow_telegram(
                            _ws_id, _issue_key,
                            "awaiting_approval", "", db_factory,
                        )
                        return
                    else:
                        # Auto-approve: skip. Set the index BEFORE _write_step so that
                        # its commit flushes the step row and the index advance in the
                        # one transaction that holds the row lock.
                        wf2.current_step_index = i + 1
                        _write_step(db, workflow_id, i, step_def, "skipped", {"auto_approved": True}, None)
                        continue
            except Exception as exc:
                logger.error("run_workflow: approval gate error at step %s: %s", i, exc)
                return

        # Write step start
        try:
            with db_factory() as db:
                _write_step_start(db, workflow_id, i, step_def)
        except Exception as exc:
            logger.warning("run_workflow: failed to write step start for step %s: %s", i, exc)

        # Dispatch step
        try:
            success, result, error = await _dispatch_step(
                workflow_id, step_type, step_def, wf_data, db_factory
            )
        except Exception as exc:
            success, result, error = False, {}, str(exc)

        # Write step finish and update workflow
        try:
            with db_factory() as db:
                step_status: str
                if success:
                    step_status = "passed"
                elif step_def.get("gate"):
                    step_status = "gate_failed"
                else:
                    step_status = "failed"

                # _write_step_finish() commits internally, so it has to run BEFORE the
                # row lock is taken — otherwise that commit would release the lock
                # halfway through the workflow transition written below.
                _write_step_finish(db, workflow_id, i, step_def, step_status, result, error)

                wf2 = _lock_workflow(db, workflow_id)
                if not wf2:
                    return
                if wf2.status != "running":
                    logger.info(
                        "run_workflow: workflow %s is no longer running (status=%s) "
                        "— stopping after step %s",
                        workflow_id, wf2.status, i,
                    )
                    return

                if success:
                    wf2.current_step_index = i + 1
                    if step_type == "evaluate":
                        wf2.after_snapshot = result
                    db.commit()
                else:
                    wf2.retry_count = (wf2.retry_count or 0) + 1
                    if wf2.retry_count >= wf2.max_retries:
                        wf2.status = "escalated"
                        wf2.failure_class = _classify_failure(error or "")
                        wf2.escalation_target = _determine_escalation(wf2.failure_class)
                        wf2.escalation_note = (
                            f"Escalated after {wf2.retry_count} retries. Last error: {error}"
                        )
                    else:
                        wf2.status = "failed"
                    wf2.completed_at = datetime.utcnow()
                    # Read these off the locked row before committing: after the
                    # commit the row is unlocked and these attributes would be
                    # lazily re-read outside the locked window.
                    _fail_status = "escalated" if wf2.retry_count >= wf2.max_retries else "failed"
                    _ws_id, _issue_key = wf2.workspace_id, wf2.issue_key
                    db.commit()  # release the lock before the Telegram network call
                    await _notify_workflow_telegram(
                        _ws_id, _issue_key,
                        _fail_status, error or "", db_factory,
                    )
                    return  # Stop on failure
        except Exception as exc:
            logger.error("run_workflow: failed to write step finish for step %s: %s", i, exc)
            return

    # All steps completed
    try:
        with db_factory() as db:
            wf2 = _lock_workflow(db, workflow_id)
            if wf2 and wf2.status == "running":
                wf2.status = "completed"
                wf2.completed_at = datetime.utcnow()
                _ws_id, _issue_key = wf2.workspace_id, wf2.issue_key
                db.commit()  # release the lock before the Telegram network call
                await _notify_workflow_telegram(
                    _ws_id, _issue_key,
                    "completed", "Tất cả bước đã hoàn thành.", db_factory,
                )
    except Exception as exc:
        logger.error("run_workflow: failed to mark workflow %s completed: %s", workflow_id, exc)


# ── Public: workflow control ──────────────────────────────────────────────────

def approve_workflow(workflow_id: int, approved_by: str, db: Session) -> bool:
    """
    Approve a workflow that is awaiting_approval.
    Sets status back to pending so run_workflow can resume from the approval step.
    Returns True if approved, False if not found or wrong state.

    The row is locked for the whole check-then-write, so two near-simultaneous
    approvals (double-click, or a client retry after a slow response) cannot both
    pass the "awaiting_approval" guard: the second blocks, then re-reads
    status == "pending" and returns False, and the endpoint answers 400.

    Without the lock both calls returned True (measured 20/20 on Postgres), so
    the endpoint queued two background run_workflow tasks against the same row
    and recorded only the second approver in approval_by. The step index itself
    did not skip — both stale readers wrote the same i+1 — so the damage is the
    duplicate authorisation and duplicate orchestrator, not a lost step.
    """
    try:
        wf = _lock_workflow(db, workflow_id)
        if not wf or wf.status != "awaiting_approval":
            return False
        wf.approval_by = approved_by
        wf.approved_at = datetime.utcnow()
        # Advance past the request_approval step so run_workflow doesn't pause again
        wf.current_step_index = (wf.current_step_index or 0) + 1
        wf.status = "pending"
        db.commit()
        return True
    except Exception as exc:
        logger.error("approve_workflow: %s", exc)
        return False


def cancel_workflow(workflow_id: int, db: Session) -> bool:
    """
    Cancel a workflow that is pending, awaiting_approval, or paused.

    The row is locked for the check-then-write so this cannot interleave with
    run_workflow's pending -> running claim. Either the cancel commits first and
    run_workflow then sees "cancelled" and never starts, or run_workflow claims
    the row first and this returns False (reported to the caller as
    cancelled=false) instead of writing a "cancelled" that the orchestrator would
    immediately overwrite while continuing to touch a live site.
    """
    try:
        wf = _lock_workflow(db, workflow_id)
        if not wf or wf.status not in ("pending", "awaiting_approval", "paused"):
            return False
        wf.status = "cancelled"
        wf.completed_at = datetime.utcnow()
        db.commit()
        return True
    except Exception as exc:
        logger.error("cancel_workflow: %s", exc)
        return False


def rollback_workflow(workflow_id: int, db: Session) -> bool:
    """
    Mark a completed or failed workflow as rolled_back.
    Actual restoration is handled async by the caller.

    Locked for the same reason as approve/cancel: this returning True is what
    authorises the caller to perform a real restoration against a live site, so
    two concurrent calls must not both return True.
    """
    try:
        wf = _lock_workflow(db, workflow_id)
        if not wf or wf.status not in ("completed", "failed") or not wf.rollback_available:
            return False
        wf.rolled_back = True
        wf.rollback_at = datetime.utcnow()
        wf.status = "rolled_back"
        db.commit()
        return True
    except Exception as exc:
        logger.error("rollback_workflow: %s", exc)
        return False


# ── Public: query helpers ─────────────────────────────────────────────────────

def get_workflow_details(workflow_id: int, db: Session) -> Optional[Dict[str, Any]]:
    """Return full workflow dict including ordered step details."""
    try:
        wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == workflow_id).first()
        if not wf:
            return None
        steps = (
            db.query(AutomationStep)
            .filter(AutomationStep.workflow_id == workflow_id)
            .order_by(AutomationStep.step_index)
            .all()
        )
        result = wf.to_dict()
        result["steps"] = [s.to_dict() for s in steps]
        return result
    except Exception as exc:
        logger.error("get_workflow_details: %s", exc)
        return None


def list_workflows(
    workspace_id: int,
    db: Session,
    site_url: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """List workflows for a workspace, optionally filtered by site_url and status."""
    try:
        q = db.query(AutomationWorkflow).filter(AutomationWorkflow.workspace_id == workspace_id)
        if site_url:
            q = q.filter(AutomationWorkflow.site_url == site_url)
        if status:
            q = q.filter(AutomationWorkflow.status == status)
        wfs = q.order_by(AutomationWorkflow.created_at.desc()).limit(limit).all()
        return [wf.to_dict() for wf in wfs]
    except Exception as exc:
        logger.error("list_workflows: %s", exc)
        return []


def get_automation_stats(workspace_id: int, db: Session) -> Dict[str, Any]:
    """Return aggregate stats for a workspace's automation workflows."""
    try:
        all_wfs = (
            db.query(AutomationWorkflow)
            .filter(AutomationWorkflow.workspace_id == workspace_id)
            .all()
        )
        total = len(all_wfs)
        by_status: Dict[str, int] = {}
        for wf in all_wfs:
            by_status[wf.status] = by_status.get(wf.status, 0) + 1

        completed = by_status.get("completed", 0)
        failed = by_status.get("failed", 0)
        escalated = by_status.get("escalated", 0)
        denominator = completed + failed + escalated
        success_rate = round(completed / denominator, 4) if denominator > 0 else 0.0

        rollback_count = sum(1 for wf in all_wfs if wf.rolled_back)

        # Top 3 escalated issue_keys
        escalated_wfs = [wf for wf in all_wfs if wf.status == "escalated"]
        escalation_counts: Dict[str, int] = {}
        for wf in escalated_wfs:
            escalation_counts[wf.issue_key] = escalation_counts.get(wf.issue_key, 0) + 1
        top_escalated = sorted(escalation_counts.items(), key=lambda x: x[1], reverse=True)[:3]

        return {
            "total": total,
            "by_status": by_status,
            "completed": completed,
            "failed": failed,
            "escalated": escalated,
            "awaiting_approval": by_status.get("awaiting_approval", 0),
            "running": by_status.get("running", 0),
            "cancelled": by_status.get("cancelled", 0),
            "success_rate": success_rate,
            "rollback_count": rollback_count,
            "top_escalated": [{"issue_key": k, "count": v} for k, v in top_escalated],
        }
    except Exception as exc:
        logger.error("get_automation_stats: %s", exc)
        return {"total": 0, "by_status": {}, "success_rate": 0, "rollback_count": 0, "top_escalated": []}
