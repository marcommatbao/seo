"""
GenSeo AI — Template CRUD + impact estimation  (Phase 7)
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.template import WorkspaceTemplate, WorkspaceOverride
from app.services.preset_library import (
    PRESET_LIBRARY, policy_priority_for_issue, ISSUE_POLICY_PATH,
)


# ─── Helpers ────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _merge_override(base_policy: dict, override_fields: dict | None) -> dict:
    """Apply dot-path overrides on top of base policy. Returns new dict (non-destructive)."""
    merged = copy.deepcopy(base_policy or {})
    for dot_path, value in (override_fields or {}).items():
        parts = dot_path.split(".")
        node = merged
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node[parts[-1]] = value
    return merged


# ─── Template CRUD ──────────────────────────────────────────────────────────

def create_template(
    *,
    workspace_id: Optional[int],
    name: str,
    description: str | None = None,
    site_type: str | None = None,
    policy: dict | None = None,
    based_on_preset: str | None = None,
    rollout_notes: str | None = None,
    db: Session,
) -> WorkspaceTemplate:
    tpl = WorkspaceTemplate(
        workspace_id=workspace_id,
        name=name,
        description=description,
        site_type=site_type,
        policy=policy or {},
        based_on_preset=based_on_preset,
        rollout_notes=rollout_notes,
        version=1,
        is_active=True,
        created_at=_now(),
        updated_at=_now(),
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return tpl


def clone_template(template_id: int, new_name: str, db: Session) -> WorkspaceTemplate:
    src = db.query(WorkspaceTemplate).filter(WorkspaceTemplate.id == template_id).first()
    if not src:
        raise ValueError(f"Template {template_id} not found")
    copy_ = WorkspaceTemplate(
        workspace_id=src.workspace_id,
        name=new_name,
        description=src.description,
        site_type=src.site_type,
        policy=copy.deepcopy(src.policy or {}),
        based_on_preset=src.based_on_preset,
        rollout_notes=src.rollout_notes,
        version=1,
        is_active=True,
        created_at=_now(),
        updated_at=_now(),
    )
    db.add(copy_)
    db.commit()
    db.refresh(copy_)
    return copy_


def update_template(
    template_id: int,
    *,
    name: str | None = None,
    description: str | None = None,
    site_type: str | None = None,
    policy: dict | None = None,
    rollout_notes: str | None = None,
    db: Session,
) -> WorkspaceTemplate:
    tpl = db.query(WorkspaceTemplate).filter(WorkspaceTemplate.id == template_id).first()
    if not tpl:
        raise ValueError(f"Template {template_id} not found")
    if name           is not None: tpl.name           = name
    if description    is not None: tpl.description    = description
    if site_type      is not None: tpl.site_type      = site_type
    if policy         is not None:
        tpl.policy  = policy
        tpl.version = (tpl.version or 1) + 1
    if rollout_notes  is not None: tpl.rollout_notes  = rollout_notes
    tpl.updated_at = _now()
    db.commit()
    db.refresh(tpl)
    return tpl


def list_templates(workspace_id: Optional[int], db: Session) -> list[WorkspaceTemplate]:
    q = db.query(WorkspaceTemplate).filter(WorkspaceTemplate.is_active == True)
    if workspace_id is not None:
        q = q.filter(
            (WorkspaceTemplate.workspace_id == workspace_id) |
            (WorkspaceTemplate.workspace_id == None)
        )
    return q.order_by(WorkspaceTemplate.updated_at.desc()).all()


def get_template(template_id: int, db: Session) -> WorkspaceTemplate | None:
    return db.query(WorkspaceTemplate).filter(WorkspaceTemplate.id == template_id).first()


def delete_template(template_id: int, db: Session) -> None:
    tpl = db.query(WorkspaceTemplate).filter(WorkspaceTemplate.id == template_id).first()
    if tpl:
        tpl.is_active = False
        tpl.updated_at = _now()
        db.commit()


def materialize_preset(
    preset_key: str,
    *,
    workspace_id: Optional[int],
    custom_name: str | None = None,
    db: Session,
) -> WorkspaceTemplate:
    preset = PRESET_LIBRARY.get(preset_key)
    if not preset:
        raise ValueError(f"Unknown preset: {preset_key}")
    return create_template(
        workspace_id=workspace_id,
        name=custom_name or f"{preset['label']} (copy)",
        description=preset.get("description"),
        site_type=preset.get("site_type"),
        policy=copy.deepcopy(preset["policy"]),
        based_on_preset=preset_key,
        db=db,
    )


# ─── Override CRUD ──────────────────────────────────────────────────────────

def upsert_override(
    *,
    workspace_id: Optional[int],
    site_url: str,
    template_id: Optional[int] = None,
    override_fields: dict | None = None,
    skip_checks: list[str] | None = None,
    skip_reason: str | None = None,
    db: Session,
) -> WorkspaceOverride:
    site_url = site_url.rstrip("/")
    existing = (
        db.query(WorkspaceOverride)
        .filter(
            WorkspaceOverride.workspace_id == workspace_id,
            WorkspaceOverride.site_url == site_url,
        )
        .first()
    )
    if existing:
        if template_id      is not None: existing.template_id     = template_id
        if override_fields  is not None: existing.override_fields = override_fields
        if skip_checks      is not None: existing.skip_checks     = skip_checks
        if skip_reason      is not None: existing.skip_reason     = skip_reason
        existing.updated_at = _now()
        db.commit()
        db.refresh(existing)
        return existing
    row = WorkspaceOverride(
        workspace_id=workspace_id,
        site_url=site_url,
        template_id=template_id,
        override_fields=override_fields or {},
        skip_checks=skip_checks or [],
        skip_reason=skip_reason,
        created_at=_now(),
        updated_at=_now(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_overrides(
    workspace_id: Optional[int],
    site_url: str | None,
    db: Session,
) -> list[WorkspaceOverride]:
    q = db.query(WorkspaceOverride)
    if workspace_id is not None:
        q = q.filter(WorkspaceOverride.workspace_id == workspace_id)
    if site_url:
        q = q.filter(WorkspaceOverride.site_url == site_url.rstrip("/"))
    return q.order_by(WorkspaceOverride.updated_at.desc()).all()


def get_effective_policy(
    *,
    workspace_id: Optional[int],
    site_url: str,
    template_id: Optional[int] = None,
    db: Session,
) -> dict:
    """
    Returns the fully merged policy for a site:
      base template → workspace override → skip_checks list.
    """
    base_policy: dict = {}

    # 1. Base from template
    if template_id:
        tpl = get_template(template_id, db)
        if tpl:
            base_policy = copy.deepcopy(tpl.policy or {})

    # 2. Workspace override
    override = (
        db.query(WorkspaceOverride)
        .filter(
            WorkspaceOverride.workspace_id == workspace_id,
            WorkspaceOverride.site_url == site_url.rstrip("/"),
        )
        .first()
    )
    if override:
        if not template_id and override.template_id:
            tpl = get_template(override.template_id, db)
            if tpl:
                base_policy = copy.deepcopy(tpl.policy or {})
        merged = _merge_override(base_policy, override.override_fields or {})
        return {
            "policy":       merged,
            "skip_checks":  override.skip_checks or [],
            "skip_reason":  override.skip_reason,
            "override_id":  override.id,
            "template_id":  override.template_id or template_id,
            "source":       "override",
        }

    return {
        "policy":      base_policy,
        "skip_checks": [],
        "skip_reason": None,
        "override_id": None,
        "template_id": template_id,
        "source":      "template",
    }


# ─── Impact estimation ──────────────────────────────────────────────────────

def estimate_impact(policy: dict, issues: list[dict]) -> dict:
    """
    Given a template policy and a site's current open issues,
    estimate rollout impact. All values labelled as estimates.
    """
    essential = [i for i in issues if (i.get("remediation_meta") or {}).get("relevance") in ("essential", "high")]
    total_issues = len(issues)
    covered = 0
    optional_covered = 0

    for iss in issues:
        key = iss.get("key") or iss.get("issue_key") or ""
        pri = policy_priority_for_issue(key, policy)
        if pri == "required":
            covered += 1
        elif pri == "optional":
            optional_covered += 1

    return {
        "total_issues":      total_issues,
        "essential_issues":  len(essential),
        "covered_by_policy": covered,
        "optional_covered":  optional_covered,
        "skipped":           total_issues - covered - optional_covered,
        "estimated_effort":  "low" if covered <= 2 else "medium" if covered <= 5 else "high",
        "estimated_impact":  "low" if covered == 0 else "medium" if covered <= 3 else "high",
        "note":              "Ước tính — kết quả thực tế phụ thuộc vào stack và connector.",
    }
