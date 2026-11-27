"""
Phase 8 — Executive Reporting & Client-Facing Readiness Reports
Aggregates AuditSession + AuditIssue data into structured report objects
for three audience modes: executive | operator | client
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, asc
from sqlalchemy.orm import Session

from app.models.seo_audit import AuditSession, AuditIssue

# ── Category definitions ────────────────────────────────────────────────────

CATEGORIES: List[Dict[str, Any]] = [
    {
        "key": "bot_access",
        "label": "Bot Access & Discovery",
        "icon": "🤖",
        "issue_keys": [
            "robots_content_signal", "robots_missing", "robots_blocks_ai",
            "sitemap_missing", "link_headers_missing",
        ],
    },
    {
        "key": "api_auth",
        "label": "API & Auth Discovery",
        "icon": "🔑",
        "issue_keys": [
            "api_catalog", "openid_config", "oauth_as", "oauth_protected",
            "http_msg_sig",
        ],
    },
    {
        "key": "agent_platform",
        "label": "Agent Platform Readiness",
        "icon": "🧠",
        "issue_keys": [
            "agent_skills", "mcp_server_card", "auth_md", "web_bot_auth",
            "markdown_negotiation", "dns_aid",
        ],
    },
    {
        "key": "delivery",
        "label": "Delivery & Redirect Stability",
        "icon": "🚦",
        "issue_keys": [
            "redirect_chain", "redirect_loop", "redirect_missing_canonical",
            "slow_ttfb", "canonical_mismatch",
        ],
    },
]

_CAT_ISSUE_MAP: Dict[str, str] = {}
for _cat in CATEGORIES:
    for _ik in _cat["issue_keys"]:
        _CAT_ISSUE_MAP[_ik] = _cat["key"]

# ── Trend label ─────────────────────────────────────────────────────────────

def _trend_label(score_change: float) -> str:
    if score_change > 15:
        return "Strong improvement"
    if score_change > 5:
        return "Improving"
    if score_change > -5:
        return "Stable"
    if score_change > -15:
        return "Declining"
    return "Regressing"


def _trend_color(score_change: float) -> str:
    if score_change > 5:
        return "green"
    if score_change > -5:
        return "yellow"
    return "red"


# ── Category narrative ───────────────────────────────────────────────────────

def _category_narrative(
    cat_key: str,
    cat_label: str,
    total_issues: int,
    fixed_count: int,
    active_count: int,
    audience: str,
) -> str:
    """Deterministic text based on category state — no AI calls."""
    if active_count == 0 and total_issues > 0:
        # All fixed
        if audience == "client":
            return f"{cat_label} is fully configured and optimized. All checks pass."
        return f"All {cat_label} checks pass. No active issues."

    if active_count == 0 and total_issues == 0:
        if audience == "client":
            return f"{cat_label} has no issues detected. Configuration looks healthy."
        return f"No {cat_label} issues found in this audit period."

    ratio = fixed_count / total_issues if total_issues else 0

    if ratio >= 0.8:
        if audience == "client":
            return (
                f"{cat_label} is mostly configured. {fixed_count} of {total_issues} "
                f"improvements completed — minor items remain."
            )
        return f"{cat_label} is nearly complete. {active_count} issue(s) remain."

    if ratio >= 0.4:
        if audience == "client":
            return (
                f"{cat_label} is partially configured. Progress is being made — "
                f"{fixed_count} item(s) done, {active_count} pending."
            )
        return (
            f"{cat_label} is partially configured. "
            f"{fixed_count}/{total_issues} issues resolved."
        )

    if audience == "client":
        return (
            f"{cat_label} requires attention. This area has not yet been fully "
            f"configured and represents an opportunity for improvement."
        )
    return (
        f"{cat_label} is not configured. {active_count} issue(s) identified, "
        f"most of which are unfixed."
    )


# ── Core builder ────────────────────────────────────────────────────────────

def _build_category_health(
    issues: List[AuditIssue],
    audience: str,
) -> List[Dict[str, Any]]:
    results = []
    for cat in CATEGORIES:
        cat_issues = [i for i in issues if i.issue_type in cat["issue_keys"]]
        total = len(cat_issues)
        fixed = sum(1 for i in cat_issues if i.is_fixed)
        active = total - fixed
        critical = sum(1 for i in cat_issues if not i.is_fixed and i.severity == "critical")
        high = sum(1 for i in cat_issues if not i.is_fixed and i.severity == "high")

        if total == 0:
            status = "pass"
        elif active == 0:
            status = "pass"
        elif critical > 0:
            status = "critical"
        elif high > 0:
            status = "warning"
        else:
            status = "notice"

        entry: Dict[str, Any] = {
            "key": cat["key"],
            "label": cat["label"],
            "icon": cat["icon"],
            "status": status,
            "total_issues": total,
            "fixed_count": fixed,
            "active_count": active,
            "narrative": _category_narrative(
                cat["key"], cat["label"], total, fixed, active, audience
            ),
        }
        if audience == "operator":
            entry["issues"] = [
                {
                    "key": i.issue_type,
                    "title": i.title,
                    "severity": i.severity,
                    "is_fixed": i.is_fixed,
                    "fix_mode": i.fix_mode,
                    "generator_key": i.generator_key,
                }
                for i in cat_issues
            ]
        results.append(entry)
    return results


def _build_kpis(
    current: AuditSession,
    previous: Optional[AuditSession],
    issues: List[AuditIssue],
    previous_issues: Optional[List[AuditIssue]] = None,
) -> Dict[str, Any]:
    score = current.score_agent_readiness or 0.0
    prev_score = (previous.score_agent_readiness or 0.0) if previous else None
    score_change = (score - prev_score) if prev_score is not None else 0.0

    validated_fixes = sum(1 for i in issues if i.is_fixed)
    active_blockers = sum(
        1 for i in issues if not i.is_fixed and i.severity in ("critical", "high")
    )
    # A regression is an issue_type that was fixed in the previous session but
    # is unfixed again now — mirrors _build_improvements' granularity/logic,
    # just inverted (prev fixed ∩ current unfixed instead of prev unfixed ∩
    # current fixed).
    if previous_issues:
        prev_fixed = {i.issue_type for i in previous_issues if i.is_fixed}
        current_unfixed = {i.issue_type for i in issues if not i.is_fixed}
        regressions = len(prev_fixed & current_unfixed)
    else:
        regressions = 0

    return {
        "score": round(score, 1),
        "score_change": round(score_change, 1),
        "trend_label": _trend_label(score_change) if prev_score is not None else "First audit",
        "trend_color": _trend_color(score_change) if prev_score is not None else "yellow",
        "validated_fixes": validated_fixes,
        "active_blockers": active_blockers,
        "regressions": regressions,
        "monitoring_stability": "stable" if active_blockers == 0 else "at_risk",
        "has_previous": previous is not None,
        "previous_score": round(prev_score, 1) if prev_score is not None else None,
    }


def _build_improvements(
    previous_issues: List[AuditIssue],
    current_issues: List[AuditIssue],
    audience: str,
) -> List[Dict[str, Any]]:
    """Issues that went from unfixed → fixed between two sessions."""
    if not previous_issues:
        return []
    prev_unfixed = {i.issue_type for i in previous_issues if not i.is_fixed}
    current_fixed = {i.issue_type for i in current_issues if i.is_fixed}
    improved_keys = prev_unfixed & current_fixed
    result = []
    for i in current_issues:
        if i.issue_type not in improved_keys:
            continue
        entry: Dict[str, Any] = {
            "key": i.issue_type,
            "title": i.title,
            "severity": i.severity,
            "category": _CAT_ISSUE_MAP.get(i.issue_type, "other"),
        }
        if audience != "executive":
            entry["fix_mode"] = i.fix_mode
            entry["generator_key"] = i.generator_key
        result.append(entry)
    return result


def _build_blockers(
    issues: List[AuditIssue],
    audience: str,
) -> List[Dict[str, Any]]:
    blockers = [i for i in issues if not i.is_fixed and i.severity in ("critical", "high")]
    result = []
    for i in blockers:
        entry: Dict[str, Any] = {
            "key": i.issue_type,
            "title": i.title,
            "severity": i.severity,
            "category": _CAT_ISSUE_MAP.get(i.issue_type, "other"),
        }
        if audience == "client":
            # Softer language
            entry["action"] = f"Configure {i.title}" if i.next_action_cta is None else i.next_action_cta  # type: ignore[attr-defined]
        elif audience == "operator":
            entry["fix_mode"] = i.fix_mode
            entry["generator_key"] = i.generator_key
            entry["fix_route"] = getattr(i, "fix_route", None)
            entry["next_action_cta"] = getattr(i, "next_action_cta", None)
            entry["priority_tier"] = getattr(i, "priority_tier", None)
        result.append(entry)
    return result


def _build_next_actions(
    issues: List[AuditIssue],
    audience: str,
    limit: int = 5,
) -> List[Dict[str, Any]]:
    severity_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    unfixed = sorted(
        [i for i in issues if not i.is_fixed],
        key=lambda i: severity_rank.get(i.severity, 9),
    )[:limit]
    result = []
    for i in unfixed:
        entry: Dict[str, Any] = {
            "key": i.issue_type,
            "title": i.title,
            "severity": i.severity,
        }
        if audience != "executive":
            cta = getattr(i, "next_action_cta", None)
            entry["cta"] = cta or f"Fix {i.title}"
            entry["fix_mode"] = i.fix_mode
        result.append(entry)
    return result


# ── Public API ───────────────────────────────────────────────────────────────

def generate_report(
    site_url: str,
    workspace_id: int,
    period_days: int,
    audience: str,
    include_appendix: bool,
    include_optional: bool,
    db: Session,
) -> Dict[str, Any]:
    """
    Build a complete readiness report for a single site.
    audience: "executive" | "operator" | "client"
    """
    since = datetime.utcnow() - timedelta(days=period_days)

    sessions = (
        db.query(AuditSession)
        .filter(
            AuditSession.workspace_id == workspace_id,
            AuditSession.site_url == site_url,
            AuditSession.status == "completed",
            AuditSession.completed_at >= since,
        )
        .order_by(asc(AuditSession.completed_at))
        .all()
    )

    if not sessions:
        return {
            "status": "no_data",
            "site_url": site_url,
            "message": "No completed audits found for this site in the requested period.",
        }

    current = sessions[-1]
    previous = sessions[0] if len(sessions) >= 2 else None

    current_issues = (
        db.query(AuditIssue)
        .filter(AuditIssue.session_id == current.id)
        .all()
    )
    previous_issues = (
        db.query(AuditIssue)
        .filter(AuditIssue.session_id == previous.id)
        .all()
        if previous
        else []
    )

    if not include_optional:
        # Prune informational/optional issues for cleaner report
        current_issues = [
            i for i in current_issues
            if i.severity not in ("low",) or i.is_fixed
        ]

    kpis = _build_kpis(current, previous, current_issues, previous_issues)
    category_health = _build_category_health(current_issues, audience)
    improvements = _build_improvements(previous_issues, current_issues, audience)
    blockers = _build_blockers(current_issues, audience)
    next_actions = _build_next_actions(current_issues, audience)

    report: Dict[str, Any] = {
        "status": "ok",
        "audience": audience,
        "site_url": site_url,
        "period_days": period_days,
        "generated_at": datetime.utcnow().isoformat(),
        "audit_date": current.completed_at.isoformat() if current.completed_at else None,
        "audit_session_id": current.id,
        "kpis": kpis,
        "category_health": category_health,
        "improvements": improvements,
        "blockers": blockers,
        "next_actions": next_actions,
    }

    # Rollout & monitoring section (operator-only by default)
    if audience == "operator":
        report["rollout_summary"] = _build_rollout_summary(workspace_id, site_url, db)
        report["monitoring_summary"] = _build_monitoring_summary(workspace_id, site_url, db)

    # Appendix — technical detail (operator only)
    if include_appendix and audience == "operator":
        report["appendix"] = {
            "all_issues": [
                {
                    "key": i.issue_type,
                    "title": i.title,
                    "severity": i.severity,
                    "category": i.category,
                    "is_fixed": i.is_fixed,
                    "fix_mode": i.fix_mode,
                    "fix_availability": getattr(i, "fix_availability", None),
                    "priority_tier": getattr(i, "priority_tier", None),
                    "why_it_matters": getattr(i, "why_it_matters", None),
                    "remediation_meta": i.remediation_meta,
                }
                for i in current_issues
            ],
            "session_count": len(sessions),
            "first_audit": sessions[0].completed_at.isoformat() if sessions[0].completed_at else None,
            "latest_audit": current.completed_at.isoformat() if current.completed_at else None,
        }

    return report


def generate_multi_site_report(
    site_urls: List[str],
    workspace_id: int,
    period_days: int,
    audience: str,
    db: Session,
) -> Dict[str, Any]:
    """Portfolio summary across multiple sites."""
    site_reports = []
    total_score = 0.0
    score_count = 0
    total_blockers = 0
    total_fixes = 0

    for url in site_urls:
        rep = generate_report(
            site_url=url,
            workspace_id=workspace_id,
            period_days=period_days,
            audience=audience,
            include_appendix=False,
            include_optional=False,
            db=db,
        )
        if rep.get("status") != "ok":
            site_reports.append({"site_url": url, "status": "no_data"})
            continue

        kpis = rep.get("kpis", {})
        score = kpis.get("score", 0)
        total_score += score
        score_count += 1
        total_blockers += kpis.get("active_blockers", 0)
        total_fixes += kpis.get("validated_fixes", 0)

        site_reports.append({
            "site_url": url,
            "status": "ok",
            "score": score,
            "score_change": kpis.get("score_change", 0),
            "trend_label": kpis.get("trend_label", ""),
            "trend_color": kpis.get("trend_color", "yellow"),
            "active_blockers": kpis.get("active_blockers", 0),
            "validated_fixes": kpis.get("validated_fixes", 0),
            "audit_date": rep.get("audit_date"),
        })

    avg_score = round(total_score / score_count, 1) if score_count else 0.0

    return {
        "status": "ok",
        "audience": audience,
        "period_days": period_days,
        "generated_at": datetime.utcnow().isoformat(),
        "portfolio_kpis": {
            "site_count": len(site_urls),
            "avg_score": avg_score,
            "total_blockers": total_blockers,
            "total_fixes": total_fixes,
        },
        "sites": site_reports,
    }


# ── Helper: rollout & monitoring summaries ───────────────────────────────────

def _build_rollout_summary(
    workspace_id: int,
    site_url: str,
    db: Session,
) -> Dict[str, Any]:
    try:
        from app.models.template import RolloutJob
        jobs = (
            db.query(RolloutJob)
            .filter(
                RolloutJob.workspace_id == workspace_id,
                RolloutJob.status == "completed",
            )
            .order_by(desc(RolloutJob.completed_at))
            .limit(5)
            .all()
        )
        return {
            "recent_jobs": [
                {
                    "id": j.id,
                    "name": j.name,
                    "mode": j.mode,
                    "succeeded": j.succeeded,
                    "failed_count": j.failed_count,
                    "completed_at": j.completed_at.isoformat() if j.completed_at else None,
                }
                for j in jobs
            ]
        }
    except Exception:
        return {}


def _build_monitoring_summary(
    workspace_id: int,
    site_url: str,
    db: Session,
) -> Dict[str, Any]:
    try:
        from app.models.agent_monitor import AgentMonitor
        monitor = (
            db.query(AgentMonitor)
            .filter(
                AgentMonitor.workspace_id == workspace_id,
                AgentMonitor.site_url == site_url,
                AgentMonitor.is_active == True,  # noqa: E712
            )
            .first()
        )
        if not monitor:
            return {"active": False}
        return {
            "active": True,
            "drift_trend": monitor.drift_trend,
            "baseline_score": monitor.baseline_score,
            "baseline_saved_at": monitor.baseline_saved_at.isoformat() if monitor.baseline_saved_at else None,
        }
    except Exception:
        return {}
