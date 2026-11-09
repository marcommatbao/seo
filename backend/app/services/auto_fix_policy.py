"""
Phase 10 — Auto-Fix Policy Engine
Determines whether an issue is eligible for automation,
what approval mode it requires, and what workflow handles it.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

# ── Policy registry ──────────────────────────────────────────────────────────
# mode options:
#   auto_fix_allowed  — safe to attempt automation (rollback available, low risk)
#   assisted_only     — needs connector + user confirmation before apply
#   approval_required — medium risk; always needs explicit approval
#   manual_only       — no in-tool automation path
#   external_only     — requires external system change (DNS, hosting panel, etc.)

AUTO_FIX_POLICY: Dict[str, Dict[str, Any]] = {
    # ── robots.txt fixes ─────────────────────────────────────────────────────
    "robots_content_signal": {
        "mode": "auto_fix_allowed",
        "approval_mode": "auto_approve",
        "workflow_type": "robots_patch",
        "rollback": True,
        "max_retries": 3,
        "backoff_hours": 24,
        "requires_connector": False,
        "risk": "low",
        "label": "Add Content-Signal directives to robots.txt",
    },
    "robots_missing": {
        "mode": "auto_fix_allowed",
        "approval_mode": "auto_approve",
        "workflow_type": "robots_patch",
        "rollback": True,
        "max_retries": 2,
        "backoff_hours": 24,
        "requires_connector": False,
        "risk": "low",
        "label": "Create minimal robots.txt",
    },
    "robots_blocks_ai": {
        "mode": "auto_fix_allowed",
        "approval_mode": "require_approval",  # modifying existing block rules needs confirmation
        "workflow_type": "robots_patch",
        "rollback": True,
        "max_retries": 3,
        "backoff_hours": 24,
        "requires_connector": False,
        "risk": "low",
        "label": "Remove AI-blocking directives from robots.txt",
    },
    # ── well-known file publishes ─────────────────────────────────────────────
    "api_catalog": {
        "mode": "assisted_only",
        "approval_mode": "require_approval",
        "workflow_type": "wellknown_publish",
        "rollback": True,
        "max_retries": 2,
        "backoff_hours": 12,
        "requires_connector": True,
        "risk": "low",
        "label": "Publish /.well-known/api-catalog.json",
    },
    "openid_config": {
        "mode": "assisted_only",
        "approval_mode": "require_approval",
        "workflow_type": "wellknown_publish",
        "rollback": True,
        "max_retries": 2,
        "backoff_hours": 12,
        "requires_connector": True,
        "risk": "low",
        "label": "Publish /.well-known/openid-configuration",
    },
    "oauth_as": {
        "mode": "approval_required",
        "approval_mode": "require_approval",
        "workflow_type": "wellknown_publish",
        "rollback": True,
        "max_retries": 1,
        "backoff_hours": 24,
        "requires_connector": True,
        "risk": "medium",
        "label": "Publish /.well-known/oauth-authorization-server",
    },
    "oauth_protected": {
        "mode": "approval_required",
        "approval_mode": "require_approval",
        "workflow_type": "wellknown_publish",
        "rollback": True,
        "max_retries": 1,
        "backoff_hours": 24,
        "requires_connector": True,
        "risk": "medium",
        "label": "Publish /.well-known/oauth-protected-resource",
    },
    "agent_skills": {
        "mode": "assisted_only",
        "approval_mode": "require_approval",
        "workflow_type": "wellknown_publish",
        "rollback": True,
        "max_retries": 2,
        "backoff_hours": 12,
        "requires_connector": True,
        "risk": "low",
        "label": "Publish /.well-known/agent-skills.json",
    },
    "mcp_server_card": {
        "mode": "assisted_only",
        "approval_mode": "require_approval",
        "workflow_type": "wellknown_publish",
        "rollback": True,
        "max_retries": 2,
        "backoff_hours": 12,
        "requires_connector": True,
        "risk": "low",
        "label": "Publish /.well-known/mcp-server-card.json",
    },
    "auth_md": {
        "mode": "assisted_only",
        "approval_mode": "require_approval",
        "workflow_type": "auth_md_publish",
        "rollback": True,
        "max_retries": 2,
        "backoff_hours": 12,
        "requires_connector": True,
        "risk": "low",
        "label": "Publish /auth.md",
    },
    # ── manual-only: routing / server config ─────────────────────────────────
    "link_headers_missing": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "medium",
        "label": "Add HTTP Link headers (server config change)",
    },
    "redirect_chain": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "medium",
        "label": "Fix redirect chain (routing config)",
    },
    "redirect_loop": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "high",
        "label": "Fix redirect loop (high-risk routing change)",
    },
    "redirect_missing_canonical": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "low",
        "label": "Add canonical after redirect (server config)",
    },
    "http_msg_sig": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "medium",
        "label": "Implement HTTP message signatures (dev work)",
    },
    "web_bot_auth": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "medium",
        "label": "Configure web bot authentication (middleware)",
    },
    "markdown_negotiation": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "medium",
        "label": "Add Markdown content negotiation (server config)",
    },
    "sitemap_missing": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "low",
        "label": "Create sitemap.xml (CMS config or generator)",
    },
    "canonical_mismatch": {
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "low",
        "label": "Fix canonical URL mismatch (CMS/server config)",
    },
    # ── external-only ─────────────────────────────────────────────────────────
    "slow_ttfb": {
        "mode": "external_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "medium",
        "label": "Improve server response time (hosting/CDN change)",
    },
    "dns_aid": {
        "mode": "external_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "low",
        "label": "Add DNS AID record (DNS panel change)",
    },
}

# ── Mode labels ───────────────────────────────────────────────────────────────

MODE_META: Dict[str, Dict[str, str]] = {
    "auto_fix_allowed":  {"label": "Auto-Fix Allowed",  "color": "green",  "icon": "⚡"},
    "assisted_only":     {"label": "Assisted Only",     "color": "blue",   "icon": "🤝"},
    "approval_required": {"label": "Approval Required", "color": "amber",  "icon": "✋"},
    "manual_only":       {"label": "Manual Only",       "color": "gray",   "icon": "🔧"},
    "external_only":     {"label": "External Only",     "color": "gray",   "icon": "🌐"},
}

# ── Public functions ──────────────────────────────────────────────────────────

def get_policy(issue_key: str) -> Dict[str, Any]:
    """Return policy for a single issue key, with defaults for unknown keys."""
    base = AUTO_FIX_POLICY.get(issue_key)
    if base:
        return {**base, "issue_key": issue_key, **MODE_META.get(base["mode"], {})}
    # Unknown issue: default to manual-only (safe default)
    return {
        "issue_key": issue_key,
        "mode": "manual_only",
        "approval_mode": "always_manual",
        "workflow_type": None,
        "rollback": False,
        "max_retries": 0,
        "requires_connector": False,
        "risk": "unknown",
        "label": issue_key,
        **MODE_META["manual_only"],
    }


def get_effective_mode(
    issue_key: str,
    regression_count: int = 0,
    has_connector: bool = False,
    stack_confidence: str = "detected",
) -> str:
    """
    Runtime eligibility check — may downgrade mode based on runtime signals.

    Rules:
    - auto_fix_allowed → downgrade to assisted_only if regression_count >= 3
    - auto_fix_allowed → downgrade to assisted_only if requires_connector AND not has_connector
    - assisted_only → downgrade to approval_required if regression_count >= 2
    - If stack_confidence == "possible" (low confidence), add one level of caution
    """
    policy = AUTO_FIX_POLICY.get(issue_key)
    if not policy:
        return "manual_only"

    mode = policy["mode"]

    # Connector required but not present → downgrade
    if policy.get("requires_connector") and not has_connector:
        if mode in ("auto_fix_allowed", "assisted_only"):
            mode = "approval_required"

    # Too many regressions → circuit-breaker
    if regression_count >= 3 and mode == "auto_fix_allowed":
        mode = "assisted_only"
    if regression_count >= 2 and mode == "assisted_only":
        mode = "approval_required"

    # Low stack confidence → one level of caution
    if stack_confidence == "possible":
        upgrade = {
            "auto_fix_allowed": "assisted_only",
            "assisted_only": "approval_required",
        }
        mode = upgrade.get(mode, mode)

    return mode


def get_approval_mode(
    issue_key: str,
    regression_count: int = 0,
    rollback_available: bool = True,
) -> str:
    """Effective approval mode considering runtime factors."""
    policy = AUTO_FIX_POLICY.get(issue_key)
    if not policy:
        return "always_manual"

    mode = policy["approval_mode"]

    # Regression history → require approval even for auto-approve issues
    if regression_count >= 2 and mode == "auto_approve":
        mode = "require_approval"

    # No rollback available → require approval
    if not rollback_available and mode == "auto_approve":
        mode = "require_approval"

    return mode


def classify_issues(
    issues: List[Any],
    regression_counts: Optional[Dict[str, int]] = None,
    connector_ops: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Classify a list of AuditIssue-like objects into eligibility buckets.
    regression_counts: dict {issue_key: count}
    connector_ops: list of available ops from the active connector
    """
    result = []
    rc = regression_counts or {}
    ops = set(connector_ops or [])
    has_connector = bool(ops)

    for issue in issues:
        key = getattr(issue, "issue_type", None) or issue.get("issue_type", "")
        if not key:
            continue
        reg = rc.get(key, 0)
        policy = get_policy(key)
        effective = get_effective_mode(key, reg, has_connector)
        approval = get_approval_mode(key, reg, policy.get("rollback", False))

        result.append({
            "issue_key": key,
            "issue_id": getattr(issue, "id", None) or issue.get("id"),
            "title": getattr(issue, "title", None) or issue.get("title", key),
            "severity": getattr(issue, "severity", "medium"),
            "policy_mode": policy["mode"],
            "effective_mode": effective,
            "approval_mode": approval,
            "workflow_type": policy.get("workflow_type"),
            "rollback": policy.get("rollback", False),
            "max_retries": policy.get("max_retries", 0),
            "requires_connector": policy.get("requires_connector", False),
            "has_connector": has_connector,
            "regression_count": reg,
            "risk": policy.get("risk", "unknown"),
            "label": policy.get("label", key),
            "mode_label": policy.get("label", ""),
            "mode_color": policy.get("color", "gray"),
            "mode_icon": policy.get("icon", "🔧"),
            "can_automate": effective in ("auto_fix_allowed", "assisted_only", "approval_required"),
        })

    return result
