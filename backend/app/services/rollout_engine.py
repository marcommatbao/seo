"""
GenSeo AI — Bulk Rollout Engine  (Phase 7)
==========================================
Orchestrates plan → execute → recheck → export for bulk rollout jobs.

Modes:
  dry_run       — compute plan, no changes
  prepare       — generate all files, collect content (no connector apply)
  apply         — prepare + apply via connectors where SAFE_OPS allow
  apply_recheck — apply + trigger recheck for each site
  dev_bundle    — prepare + export ZIP bundle per site

Safety rules:
  - HIGH-RISK ops (routing, auth config, server config) NEVER auto-applied
  - SAFE_OPS mirror the connector SAFE_OPS from Phase 6
  - Always logs every action to RolloutAuditEntry
  - Rollout can be cancelled via job.status = cancelled before execute() is called
"""
from __future__ import annotations

import io
import json
import logging
import zipfile
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.template import RolloutJob, RolloutAuditEntry
from app.services.preset_library import (
    ISSUE_GENERATOR_KEY, ISSUE_CONNECTOR_OP,
    policy_priority_for_issue, suggest_preset,
)

logger = logging.getLogger(__name__)

_SAFE_OPS = {"read_robots", "patch_robots", "upload_file", "purge_cache",
             "read_wellknown", "create_wellknown", "create_auth_md", "bundle_export"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ─── Plan computation (synchronous, no side effects) ────────────────────────

def compute_plan(
    *,
    policy: dict,
    target_sites: list[dict],
    mode: str,
    db: Session,
    allowed_workspace_ids: Optional[list[int]] = None,
) -> dict:
    """
    Compute a dry-run plan for a rollout.
    allowed_workspace_ids: chỉ đọc audit của các website này (khách người gọi);
    None = mọi website (superadmin). Thiếu lọc này, khách B đọc được lỗi audit
    của khách A chỉ bằng cách gửi tên miền của A trong target_sites.
    Returns structured plan with per-site actions, no files written.
    """
    from app.models.seo_audit import AuditSession, AuditIssue

    site_plans = []
    for site in target_sites:
        site_url = (site.get("site_url") or "").rstrip("/")
        if not site_url:
            continue

        # latest audit for this site
        sq = db.query(AuditSession).filter(
            AuditSession.site_url.contains(site_url.replace("https://", "").replace("http://", "")))
        if allowed_workspace_ids is not None:
            sq = sq.filter(AuditSession.workspace_id.in_(allowed_workspace_ids or [-1]))
        session = sq.order_by(AuditSession.completed_at.desc()).first()
        issues: list[dict] = []
        if session:
            rows = db.query(AuditIssue).filter(
                AuditIssue.session_id == session.id,
                AuditIssue.category == "agent_readiness",
                AuditIssue.status == "open",
            ).all()
            issues = [{"key": r.key, "title": r.title, "severity": r.severity} for r in rows]

        skip_checks: list[str] = site.get("skip_checks") or []
        actions: list[dict] = []

        # robots / Content-Signal (special-cased)
        cs_policy = policy.get("content_signal") or {}
        discovery  = policy.get("discovery") or {}
        if discovery.get("robots_required") and "robots_content_signal" not in skip_checks:
            actions.append({
                "type":          "patch_robots",
                "issue_key":     "robots_content_signal",
                "priority":      "required",
                "connector_op":  "patch_robots",
                "in_safe_ops":   True,
                "ai_train":      cs_policy.get("ai_train", "no"),
                "search":        cs_policy.get("search", "yes"),
                "ai_input":      cs_policy.get("ai_input", "yes"),
                "apply_possible": mode in ("apply", "apply_recheck") and _connector_exists(site_url, db),
            })

        # All other issue types
        for iss in issues:
            key = iss.get("key") or ""
            if key == "robots_content_signal" or key in skip_checks:
                continue
            pri = policy_priority_for_issue(key, policy)
            if pri == "off":
                actions.append({"type": "skip", "issue_key": key, "reason": "off in policy"})
                continue
            gen_key = ISSUE_GENERATOR_KEY.get(key)
            conn_op = ISSUE_CONNECTOR_OP.get(key)
            actions.append({
                "type":           "generate",
                "issue_key":      key,
                "priority":       pri,
                "generator_key":  gen_key,
                "connector_op":   conn_op,
                "in_safe_ops":    conn_op in _SAFE_OPS if conn_op else False,
                "apply_possible": (
                    mode in ("apply", "apply_recheck")
                    and conn_op in _SAFE_OPS
                    and _connector_exists(site_url, db)
                ),
            })

        site_plans.append({
            "site_url":    site_url,
            "has_audit":   bool(session),
            "issue_count": len(issues),
            "issues":      issues,
            "actions":     actions,
            "skip_checks": skip_checks,
            "connector_ok": _connector_exists(site_url, db),
        })

    apply_count = sum(
        sum(1 for a in sp["actions"] if a.get("apply_possible"))
        for sp in site_plans
    )
    generate_count = sum(
        sum(1 for a in sp["actions"] if a.get("type") in ("generate", "patch_robots"))
        for sp in site_plans
    )

    return {
        "mode":          mode,
        "site_count":    len(site_plans),
        "generate_count":generate_count,
        "apply_count":   apply_count,
        "sites":         site_plans,
    }


def _connector_exists(site_url: str, db: Session) -> bool:
    from app.models.connector import ConnectorConfig
    return db.query(ConnectorConfig).filter(
        ConnectorConfig.site_url == site_url,
        ConnectorConfig.enabled == True,
        ConnectorConfig.last_test_ok == True,
    ).count() > 0


# ─── Execution (called as BackgroundTask) ───────────────────────────────────

async def execute_rollout(job_id: int, db_factory) -> None:
    """
    Execute a rollout job. Called as a FastAPI BackgroundTask.
    db_factory() returns a new Session (we create our own to avoid sharing with request).
    """
    db: Session = db_factory()
    try:
        job = db.query(RolloutJob).filter(RolloutJob.id == job_id).first()
        if not job or job.status in ("completed", "failed", "cancelled"):
            return

        job.status     = "running"
        job.started_at = _now()
        db.commit()

        from app.models.template import WorkspaceTemplate
        policy: dict = {}
        if job.template_id:
            tpl = db.query(WorkspaceTemplate).filter(WorkspaceTemplate.id == job.template_id).first()
            if tpl:
                policy = tpl.policy or {}
        elif job.preset_key:
            from app.services.preset_library import PRESET_LIBRARY
            preset = PRESET_LIBRARY.get(job.preset_key or "")
            if preset:
                policy = preset["policy"]

        target_sites   = job.target_sites or []
        excluded_urls  = {s.get("site_url", "").rstrip("/") for s in (job.excluded_sites or [])}
        mode           = job.mode or "dry_run"
        results: dict  = {}
        succeeded = failed = skipped = 0

        for site in target_sites:
            site_url = (site.get("site_url") or "").rstrip("/")
            if not site_url or site_url in excluded_urls:
                skipped += 1
                continue

            site_result = await _process_site(
                job_id=job.id, site_url=site_url,
                workspace_id=site.get("workspace_id"),
                policy=policy, mode=mode,
                skip_checks=site.get("skip_checks") or [],
                dry_run=job.dry_run,
                db=db,
            )
            results[site_url] = site_result
            if site_result.get("error"):
                failed += 1
            else:
                succeeded += 1

        job.results       = results
        job.succeeded     = succeeded
        job.failed_count  = failed
        job.skipped_count = skipped
        job.status        = "completed"
        job.completed_at  = _now()
        db.commit()

        # trigger recheck if mode requires it
        if mode == "apply_recheck" and not job.dry_run:
            await _bulk_recheck(job, results, db)

    except Exception as exc:
        logger.exception("Rollout %s failed: %s", job_id, exc)
        try:
            job.status = "failed"
            job.completed_at = _now()
            db.commit()
        except Exception:
            pass
    finally:
        db.close()


async def _process_site(
    *,
    job_id: int,
    site_url: str,
    workspace_id: Optional[int],
    policy: dict,
    mode: str,
    skip_checks: list[str],
    dry_run: bool,
    db: Session,
) -> dict:
    from app.services.agent_readiness_generators import generate, GENERATORS
    from app.services.preset_library import ISSUE_GENERATOR_KEY

    generated: list[dict] = []
    applied: list[dict]   = []
    errors: list[str]     = []

    def _log(action: str, issue_key: str | None, detail: str, success: bool = True) -> None:
        db.add(RolloutAuditEntry(
            rollout_id=job_id, workspace_id=workspace_id, site_url=site_url,
            action=action, issue_key=issue_key, detail=detail, success=success,
            logged_at=_now(),
        ))

    # ── robots.txt / Content-Signal ──
    discovery = policy.get("discovery") or {}
    cs_policy = policy.get("content_signal") or {}
    if discovery.get("robots_required") and "robots_content_signal" not in skip_checks:
        try:
            from app.services.agent_readiness_generators import patch_robots_content_signal
            result = patch_robots_content_signal(
                "",
                ai_train=cs_policy.get("ai_train", "no"),
                search=cs_policy.get("search", "yes"),
                ai_input=cs_policy.get("ai_input", "yes"),
            )
            generated.append({
                "issue_key": "robots_content_signal",
                "generator_key": "robots_patch",
                "content": result.get("patched", "") if isinstance(result, dict) else str(result),
                "filename": "/robots.txt",
                "public_path": "/robots.txt",
                "content_type": "text/plain",
                "dry_run": dry_run,
            })
            _log("patch_robots", "robots_content_signal",
                 f"Content-Signal patch prepared (dry_run={dry_run})")

            # apply via connector if mode allows
            if mode in ("apply", "apply_recheck") and not dry_run:
                apply_res = await _connector_apply(
                    site_url=site_url, operation="patch_robots",
                    issue_key="robots_content_signal",
                    content=result.get("patched", "") if isinstance(result, dict) else "",
                    db=db,
                )
                if apply_res:
                    applied.append(apply_res)
                    _log("apply_op", "robots_content_signal",
                         f"patch_robots: {apply_res.get('detail','')}", apply_res.get("success", False))
        except Exception as exc:
            errors.append(f"robots_patch: {exc}")
            _log("error", "robots_content_signal", str(exc), success=False)

    # ── Other generator issues ──
    from app.models.seo_audit import AuditSession, AuditIssue
    session = (
        db.query(AuditSession)
        .filter(AuditSession.site_url.contains(
            site_url.replace("https://", "").replace("http://", "")))
        .order_by(AuditSession.completed_at.desc())
        .first()
    )
    if session:
        open_issues = db.query(AuditIssue).filter(
            AuditIssue.session_id == session.id,
            AuditIssue.category == "agent_readiness",
            AuditIssue.status == "open",
        ).all()

        for iss in open_issues:
            key = iss.key or ""
            if key in skip_checks or key == "robots_content_signal":
                continue
            pri = policy_priority_for_issue(key, policy)
            if pri == "off":
                _log("skip_issue", key, "off in template policy")
                continue

            gen_key = ISSUE_GENERATOR_KEY.get(key)
            if not gen_key or gen_key not in GENERATORS:
                continue

            try:
                file_result = generate(gen_key, site_url, {})
                generated.append({
                    "issue_key":    key,
                    "generator_key": gen_key,
                    "content":      file_result.get("content", ""),
                    "filename":     file_result.get("filename", ""),
                    "public_path":  file_result.get("filename", ""),
                    "content_type": file_result.get("content_type", "application/json"),
                    "dry_run":      dry_run,
                })
                _log("generate_file", key, f"{gen_key} → {file_result.get('filename','?')}")

                # apply via connector
                conn_op = ISSUE_CONNECTOR_OP.get(key)
                if conn_op and conn_op in _SAFE_OPS and mode in ("apply", "apply_recheck") and not dry_run:
                    apply_res = await _connector_apply(
                        site_url=site_url, operation=conn_op, issue_key=key,
                        content=file_result.get("content", ""),
                        target_path=file_result.get("filename"),
                        db=db,
                    )
                    if apply_res:
                        applied.append(apply_res)
                        _log("apply_op", key,
                             f"{conn_op}: {apply_res.get('detail','')}", apply_res.get("success", False))
            except Exception as exc:
                errors.append(f"{key}: {exc}")
                _log("error", key, str(exc), success=False)

    db.commit()
    return {
        "site_url":  site_url,
        "generated": generated,
        "applied":   applied,
        "skipped":   skip_checks,
        "errors":    errors,
        "error":     errors[0] if errors else None,
    }


async def _connector_apply(
    *,
    site_url: str,
    operation: str,
    issue_key: str,
    content: str,
    target_path: str | None = None,
    db: Session,
) -> dict | None:
    """Try to apply via the first available, tested connector for the site."""
    from app.models.connector import ConnectorConfig
    from app.services.connectors.registry import get_connector

    connector_row = (
        db.query(ConnectorConfig)
        .filter(
            ConnectorConfig.site_url == site_url,
            ConnectorConfig.enabled == True,
            ConnectorConfig.last_test_ok == True,
        )
        .first()
    )
    if not connector_row:
        return None

    available_ops = connector_row.available_ops or []
    if operation not in available_ops and "bundle_export" not in available_ops:
        return None

    connector = get_connector(connector_row.stack, connector_row.config_json or {})
    result = await connector.apply(
        operation,
        site_url=site_url,
        issue_key=issue_key,
        content=content,
        target_path=target_path,
        dry_run=False,
    )
    return {
        "operation":   operation,
        "success":     result.success,
        "detail":      result.detail,
        "target_path": result.target_path,
    }


async def _bulk_recheck(job: RolloutJob, results: dict, db: Session) -> None:
    """Post-apply bulk recheck for all sites where apply happened."""
    from app.services.agent_readiness_recheck import recheck_single_issue

    recheck: dict = {}
    for site_url, site_result in results.items():
        applied_ops = site_result.get("applied") or []
        if not applied_ops:
            continue
        site_rechecks: list = []
        for op in applied_ops:
            issue_key = op.get("issue_key") or ""
            if not issue_key:
                continue
            try:
                rc = await recheck_single_issue(site_url, issue_key)
                site_rechecks.append({
                    "issue_key": issue_key,
                    "valid": rc.get("valid"),
                    "detail": rc.get("detail", "")[:200],
                })
            except Exception as exc:
                site_rechecks.append({"issue_key": issue_key, "error": str(exc)})
        recheck[site_url] = site_rechecks

    job.recheck_results = recheck
    db.commit()


# ─── Bundle export (ZIP per site or aggregated) ─────────────────────────────

def export_rollout_bundle(job_id: int, db: Session) -> bytes:
    """
    Build a ZIP with all generated files from a completed rollout.
    Structure: site-hostname/filename
    """
    job = db.query(RolloutJob).filter(RolloutJob.id == job_id).first()
    if not job:
        raise ValueError(f"Rollout job {job_id} not found")

    results = job.results or {}
    buf = io.BytesIO()
    now_str = _now().strftime("%Y-%m-%d %H:%M UTC")

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        all_summary: list[dict] = []

        for site_url, site_result in results.items():
            from urllib.parse import urlparse
            host = urlparse(site_url if "://" in site_url else f"https://{site_url}").netloc
            host_slug = host.replace(".", "_").replace(":", "_")

            for gen in (site_result.get("generated") or []):
                content   = gen.get("content", "")
                public_path = gen.get("public_path") or gen.get("filename") or "/file"
                zip_path  = f"{host_slug}{public_path}"
                zf.writestr(zip_path, content)
                all_summary.append({
                    "site": site_url,
                    "file": public_path,
                    "issue": gen.get("issue_key"),
                    "content_type": gen.get("content_type"),
                })

            # per-site checklist
            applied = site_result.get("applied") or []
            errors  = site_result.get("errors")  or []
            checklist_lines = [
                f"# Deploy Checklist — {site_url}\n",
                f"Generated: {now_str}\n",
                f"Rollout job ID: {job_id}\n\n",
            ]
            for gen in (site_result.get("generated") or []):
                checklist_lines.append(f"## {gen.get('issue_key','?')} → {gen.get('public_path','?')}\n")
                checklist_lines.append(f"- [ ] File deployed to: {site_url.rstrip('/')}{gen.get('public_path','')}\n")
                checklist_lines.append(f"- [ ] Content-Type: {gen.get('content_type','?')}\n")
                checklist_lines.append(f"- [ ] No redirect, resolves directly\n\n")
            if applied:
                checklist_lines.append("## Applied via connector\n")
                for a in applied:
                    checklist_lines.append(f"- {'✓' if a.get('success') else '✗'} {a.get('operation','?')}: {a.get('detail','')}\n")
            if errors:
                checklist_lines.append("\n## Errors\n")
                for e in errors:
                    checklist_lines.append(f"- ⚠ {e}\n")
            zf.writestr(f"{host_slug}/DEPLOY_CHECKLIST.md", "".join(checklist_lines))

        # rollout summary report
        report = {
            "rollout_id":  job_id,
            "generated_at": now_str,
            "mode":        job.mode,
            "total_sites": job.total_targets,
            "succeeded":   job.succeeded,
            "failed":      job.failed_count,
            "skipped":     job.skipped_count,
            "files":       all_summary,
        }
        zf.writestr("ROLLOUT_REPORT.json", json.dumps(report, indent=2, ensure_ascii=False))

        # developer task report
        dev_lines = [f"# Developer Task Report — Rollout #{job_id}\n\n"]
        for site_url, site_result in results.items():
            errors = site_result.get("errors") or []
            if errors:
                dev_lines.append(f"## {site_url}\n")
                for e in errors:
                    dev_lines.append(f"- ⚠ Manual intervention needed: {e}\n")
                dev_lines.append("\n")
        zf.writestr("DEVELOPER_TASKS.md", "".join(dev_lines))

    return buf.getvalue()
