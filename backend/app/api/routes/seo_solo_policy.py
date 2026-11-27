"""
Phase 11 — Solo Safety Policy API

GET  /                              → current policy + matrix + preset info
PATCH /                             → update mode and/or quick toggles
PATCH /issue-override/{issue_key}   → set per-issue mode override (Custom mode)
DELETE /issue-override/{issue_key}  → reset per-issue override to default
GET  /presets                       → preset + toggle definitions (no auth needed for UI init)
"""

from __future__ import annotations

import json
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.auth import User
from app.models.database import get_db
from app.middleware.auth_middleware import (
    assert_workspace_access, require_admin, require_workspace_access,
)
from app.services.solo_policy_service import (
    PRESETS, QUICK_TOGGLES,
    build_policy_matrix, default_policy, row_to_policy,
)

router = APIRouter()

_POLICY_COLS = (
    "solo_policy_mode, solo_pause_all, solo_dry_run_first, solo_auto_recheck, "
    "solo_disable_prod_apply, solo_overwrite_protect, solo_policy_overrides"
)

_VALID_MODES = {"conservative", "balanced", "aggressive", "custom"}
_VALID_OVERRIDE_MODES = {
    "auto_fix_allowed", "assisted_only", "approval_required", "manual_only", "external_only"
}


def _fetch_policy_row(workspace_id: int, db: Session) -> dict:
    row = db.execute(
        text(f"SELECT {_POLICY_COLS} FROM workspaces WHERE id = :id"),
        {"id": workspace_id},
    ).mappings().first()
    if row is None:
        raise HTTPException(404, "Workspace not found")
    return row_to_policy(row)


# ── GET ───────────────────────────────────────────────────────────────────────

@router.get("")
def get_policy(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Return current solo policy, full issue matrix, presets, and toggle definitions."""
    policy = _fetch_policy_row(workspace_id, db)
    return {
        "policy": policy,
        "matrix": build_policy_matrix(policy),
        "presets": PRESETS,
        "toggles": QUICK_TOGGLES,
    }


# ── PATCH mode + toggles ──────────────────────────────────────────────────────

class PolicyUpdateBody(BaseModel):
    workspace_id: int
    solo_policy_mode: Optional[str] = None
    solo_pause_all: Optional[bool] = None
    solo_dry_run_first: Optional[bool] = None
    solo_auto_recheck: Optional[bool] = None
    solo_disable_prod_apply: Optional[bool] = None
    solo_overwrite_protect: Optional[bool] = None


@router.patch("")
def update_policy(
    body: PolicyUpdateBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Update automation mode preset and/or quick toggle flags. Admin-only —
    these toggles (solo_disable_prod_apply, solo_overwrite_protect,
    solo_dry_run_first) gate whether AI auto-fix can write to production
    unattended, so any lower role being able to flip them defeats the
    safety net entirely."""
    assert_workspace_access(body.workspace_id, current_user)
    if body.solo_policy_mode is not None and body.solo_policy_mode not in _VALID_MODES:
        raise HTTPException(400, f"solo_policy_mode must be one of: {sorted(_VALID_MODES)}")

    # Check workspace exists
    exists = db.execute(
        text("SELECT 1 FROM workspaces WHERE id = :id"), {"id": body.workspace_id}
    ).fetchone()
    if not exists:
        raise HTTPException(404, "Workspace not found")

    sets: list[str] = []
    params: Dict = {"id": body.workspace_id}

    if body.solo_policy_mode is not None:
        sets.append("solo_policy_mode = :solo_policy_mode")
        params["solo_policy_mode"] = body.solo_policy_mode

    for col in (
        "solo_pause_all", "solo_dry_run_first", "solo_auto_recheck",
        "solo_disable_prod_apply", "solo_overwrite_protect",
    ):
        val = getattr(body, col)
        if val is not None:
            sets.append(f"{col} = :{col}")
            params[col] = val

    if not sets:
        raise HTTPException(400, "No fields to update")

    db.execute(text(f"UPDATE workspaces SET {', '.join(sets)} WHERE id = :id"), params)
    db.commit()
    return _fetch_policy_row(body.workspace_id, db)


# ── PATCH per-issue override ──────────────────────────────────────────────────

class IssueOverrideBody(BaseModel):
    workspace_id: int
    mode: str


@router.patch("/issue-override/{issue_key}")
def set_issue_override(
    issue_key: str,
    body: IssueOverrideBody,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Set a per-issue mode override (only meaningful in Custom mode). Admin-only."""
    assert_workspace_access(body.workspace_id, current_user)
    from app.services.auto_fix_policy import AUTO_FIX_POLICY

    if issue_key not in AUTO_FIX_POLICY:
        raise HTTPException(404, f"Unknown issue key: {issue_key}")
    if body.mode not in _VALID_OVERRIDE_MODES:
        raise HTTPException(400, f"mode must be one of: {sorted(_VALID_OVERRIDE_MODES)}")

    row = db.execute(
        text("SELECT solo_policy_overrides FROM workspaces WHERE id = :id"),
        {"id": body.workspace_id},
    ).mappings().first()
    if row is None:
        raise HTTPException(404, "Workspace not found")

    overrides = row.get("solo_policy_overrides") or {}
    if isinstance(overrides, str):
        try:
            overrides = json.loads(overrides)
        except Exception:
            overrides = {}
    overrides = dict(overrides)
    overrides[issue_key] = body.mode

    db.execute(
        text("UPDATE workspaces SET solo_policy_overrides = :v::json WHERE id = :id"),
        {"v": json.dumps(overrides), "id": body.workspace_id},
    )
    db.commit()
    return {"issue_key": issue_key, "mode": body.mode, "ok": True}


# ── DELETE per-issue override ─────────────────────────────────────────────────

@router.delete("/issue-override/{issue_key}")
def delete_issue_override(
    issue_key: str,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Remove a per-issue override so it falls back to policy default. Admin-only."""
    row = db.execute(
        text("SELECT solo_policy_overrides FROM workspaces WHERE id = :id"),
        {"id": workspace_id},
    ).mappings().first()
    if row is None:
        raise HTTPException(404, "Workspace not found")

    overrides = row.get("solo_policy_overrides") or {}
    if isinstance(overrides, str):
        try:
            overrides = json.loads(overrides)
        except Exception:
            overrides = {}
    overrides = dict(overrides)
    overrides.pop(issue_key, None)

    db.execute(
        text("UPDATE workspaces SET solo_policy_overrides = :v::json WHERE id = :id"),
        {"v": json.dumps(overrides), "id": workspace_id},
    )
    db.commit()
    return {"deleted": issue_key, "ok": True}


# ── GET presets (public — no auth required for UI init) ───────────────────────

@router.get("/presets")
def get_presets():
    """Return preset definitions and toggle metadata for UI init."""
    return {"presets": PRESETS, "toggles": QUICK_TOGGLES}
