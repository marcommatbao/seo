"""
Phase 11 — Solo Safety Policy Service
Workspace-level presets that cap per-issue effective automation modes.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

# ── Preset definitions ────────────────────────────────────────────────────────

PRESETS: Dict[str, Dict[str, Any]] = {
    "conservative": {
        "label": "Conservative",
        "icon": "🛡️",
        "color": "amber",
        "description": "Nothing runs automatically — every action needs your confirmation.",
        "caps": {
            "auto_fix_allowed": "approval_required",
            "assisted_only":    "approval_required",
        },
    },
    "balanced": {
        "label": "Balanced",
        "icon": "⚖️",
        "color": "blue",
        "description": "Safe low-risk fixes auto-run. Medium-risk asks for confirmation first.",
        "caps": {},
    },
    "aggressive": {
        "label": "Aggressive",
        "icon": "⚡",
        "color": "emerald",
        "description": "Auto-run all safe fixes immediately. Routing and auth still stay manual.",
        "caps": {},
    },
    "custom": {
        "label": "Custom",
        "icon": "⚙️",
        "color": "violet",
        "description": "Full control — set boundaries issue by issue.",
        "caps": {},
    },
}

QUICK_TOGGLES: List[Dict[str, Any]] = [
    {
        "key": "solo_pause_all",
        "label": "Pause all auto-fix",
        "description": "Stop all automation. Everything becomes manual until re-enabled.",
        "default": False,
        "danger": True,
    },
    {
        "key": "solo_dry_run_first",
        "label": "Dry-run first",
        "description": "Always run a preview step before applying any change to production.",
        "default": False,
        "danger": False,
    },
    {
        "key": "solo_auto_recheck",
        "label": "Auto-recheck after apply",
        "description": "Re-validate the fix automatically after each workflow completes.",
        "default": True,
        "danger": False,
    },
    {
        "key": "solo_disable_prod_apply",
        "label": "Disable production apply",
        "description": "Block all writes to production. Only dry-run and export allowed.",
        "default": False,
        "danger": True,
    },
    {
        "key": "solo_overwrite_protect",
        "label": "Overwrite protection",
        "description": "Require confirmation before overwriting any existing file.",
        "default": True,
        "danger": False,
    },
]

# ── Policy application ─────────────────────────────────────────────────────────

def apply_workspace_cap(
    issue_key: str,
    base_effective_mode: str,
    policy: Dict[str, Any],
) -> str:
    """
    Apply workspace-level solo policy on top of per-issue effective_mode.
    Returns the final effective mode for this issue in this workspace.

    Order of precedence:
    1. pause_all → manual_only (hard stop)
    2. disable_prod_apply → cap auto/assisted to approval_required
    3. preset caps (conservative: auto→approval, assisted→approval)
    4. custom overrides per issue_key
    """
    if policy.get("solo_pause_all"):
        return "manual_only"

    if policy.get("solo_disable_prod_apply") and base_effective_mode in ("auto_fix_allowed", "assisted_only"):
        return "approval_required"

    mode = policy.get("solo_policy_mode") or "balanced"
    preset = PRESETS.get(mode, PRESETS["balanced"])

    if mode == "custom":
        overrides = policy.get("solo_policy_overrides") or {}
        if isinstance(overrides, str):
            try:
                overrides = json.loads(overrides)
            except Exception:
                overrides = {}
        override = overrides.get(issue_key)
        if override:
            return override
        return base_effective_mode

    caps = preset.get("caps", {})
    return caps.get(base_effective_mode, base_effective_mode)


def default_policy() -> Dict[str, Any]:
    """Safe defaults for a new workspace — Balanced mode, overwrite protection on."""
    return {
        "solo_policy_mode": "balanced",
        "solo_pause_all": False,
        "solo_dry_run_first": False,
        "solo_auto_recheck": True,
        "solo_disable_prod_apply": False,
        "solo_overwrite_protect": True,
        "solo_policy_overrides": {},
    }


def row_to_policy(row: Any) -> Dict[str, Any]:
    """Convert a raw DB row/mapping to a normalised policy dict."""
    if row is None:
        return default_policy()

    overrides = row.get("solo_policy_overrides") or {}
    if isinstance(overrides, str):
        try:
            overrides = json.loads(overrides)
        except Exception:
            overrides = {}

    auto_recheck = row.get("solo_auto_recheck")
    overwrite_protect = row.get("solo_overwrite_protect")

    return {
        "solo_policy_mode": row.get("solo_policy_mode") or "balanced",
        "solo_pause_all": bool(row.get("solo_pause_all") or False),
        "solo_dry_run_first": bool(row.get("solo_dry_run_first") or False),
        "solo_auto_recheck": True if auto_recheck is None else bool(auto_recheck),
        "solo_disable_prod_apply": bool(row.get("solo_disable_prod_apply") or False),
        "solo_overwrite_protect": True if overwrite_protect is None else bool(overwrite_protect),
        "solo_policy_overrides": overrides,
    }


def build_policy_matrix(policy: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Build the 21-issue policy matrix showing default vs current effective modes."""
    from app.services.auto_fix_policy import AUTO_FIX_POLICY, get_effective_mode

    overrides = policy.get("solo_policy_overrides") or {}
    rows: List[Dict[str, Any]] = []

    for issue_key, p in AUTO_FIX_POLICY.items():
        base_effective = get_effective_mode(issue_key)
        capped = apply_workspace_cap(issue_key, base_effective, policy)
        rows.append({
            "issue_key": issue_key,
            "label": p.get("label", issue_key),
            "risk": p.get("risk", "unknown"),
            "rollback": p.get("rollback", False),
            "default_mode": p.get("mode", "manual_only"),
            "base_effective_mode": base_effective,
            "current_mode": capped,
            "override": overrides.get(issue_key),
            "mode_changed": capped != base_effective,
            "workflow_type": p.get("workflow_type"),
        })

    return rows
