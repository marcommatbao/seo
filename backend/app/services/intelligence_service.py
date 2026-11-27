"""intelligence_service.py — Phase 9 SEO Audit Intelligence Engine.

Pure-Python recommendation engine: deterministic, no AI calls.
All narratives are built from templates, not generative models.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional
import logging

from sqlalchemy.orm import Session

from app.models.seo_audit import AuditSession, AuditIssue
from app.models.agent_monitor import AgentMonitor, AgentMonitorEvent
from app.models.connector import ConnectorConfig

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# IssueProfile dataclass
# ---------------------------------------------------------------------------

@dataclass
class IssueProfile:
    impact_score: int
    effort: str            # low | medium | high
    risk: str              # low | medium | high
    execution_modes: List[str]   # quick_fix | generated_file | developer_task | external_only
    unlocks: List[str]
    tier_gate: int
    regression_risk: str   # low | medium | high
    category: str          # bot_access | api_auth | agent_platform | delivery


# ---------------------------------------------------------------------------
# ISSUE_REGISTRY
# ---------------------------------------------------------------------------

ISSUE_REGISTRY: dict[str, IssueProfile] = {
    "robots_content_signal": IssueProfile(
        impact_score=20, effort="low", risk="low",
        execution_modes=["quick_fix", "generated_file"],
        unlocks=[], tier_gate=1, regression_risk="medium", category="bot_access",
    ),
    "robots_missing": IssueProfile(
        impact_score=15, effort="low", risk="low",
        execution_modes=["quick_fix"],
        unlocks=["robots_content_signal"], tier_gate=1, regression_risk="low", category="bot_access",
    ),
    "robots_blocks_ai": IssueProfile(
        impact_score=25, effort="low", risk="low",
        execution_modes=["quick_fix"],
        unlocks=[], tier_gate=1, regression_risk="medium", category="bot_access",
    ),
    "sitemap_missing": IssueProfile(
        impact_score=12, effort="low", risk="low",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=1, regression_risk="low", category="bot_access",
    ),
    "link_headers_missing": IssueProfile(
        impact_score=10, effort="medium", risk="low",
        execution_modes=["generated_file", "developer_task"],
        unlocks=[], tier_gate=2, regression_risk="low", category="bot_access",
    ),
    "api_catalog": IssueProfile(
        impact_score=15, effort="low", risk="low",
        execution_modes=["generated_file"],
        unlocks=["openid_config", "oauth_as"], tier_gate=3, regression_risk="low", category="api_auth",
    ),
    "openid_config": IssueProfile(
        impact_score=12, effort="low", risk="low",
        execution_modes=["generated_file"],
        unlocks=["oauth_as", "oauth_protected"], tier_gate=3, regression_risk="low", category="api_auth",
    ),
    "oauth_as": IssueProfile(
        impact_score=10, effort="medium", risk="medium",
        execution_modes=["generated_file"],
        unlocks=["oauth_protected", "http_msg_sig"], tier_gate=3, regression_risk="low", category="api_auth",
    ),
    "oauth_protected": IssueProfile(
        impact_score=8, effort="medium", risk="medium",
        execution_modes=["generated_file"],
        unlocks=["http_msg_sig"], tier_gate=3, regression_risk="low", category="api_auth",
    ),
    "http_msg_sig": IssueProfile(
        impact_score=6, effort="high", risk="medium",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=0, regression_risk="low", category="api_auth",
    ),
    "agent_skills": IssueProfile(
        impact_score=12, effort="low", risk="low",
        execution_modes=["generated_file"],
        unlocks=["mcp_server_card"], tier_gate=4, regression_risk="low", category="agent_platform",
    ),
    "mcp_server_card": IssueProfile(
        impact_score=10, effort="low", risk="low",
        execution_modes=["generated_file"],
        unlocks=[], tier_gate=4, regression_risk="low", category="agent_platform",
    ),
    "auth_md": IssueProfile(
        impact_score=8, effort="low", risk="low",
        execution_modes=["generated_file"],
        unlocks=[], tier_gate=4, regression_risk="low", category="agent_platform",
    ),
    "web_bot_auth": IssueProfile(
        impact_score=8, effort="medium", risk="medium",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=4, regression_risk="medium", category="agent_platform",
    ),
    "markdown_negotiation": IssueProfile(
        impact_score=5, effort="medium", risk="low",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=0, regression_risk="low", category="agent_platform",
    ),
    "dns_aid": IssueProfile(
        impact_score=4, effort="high", risk="low",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=0, regression_risk="low", category="agent_platform",
    ),
    "redirect_chain": IssueProfile(
        impact_score=10, effort="medium", risk="medium",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=2, regression_risk="low", category="delivery",
    ),
    "redirect_loop": IssueProfile(
        impact_score=15, effort="medium", risk="high",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=2, regression_risk="medium", category="delivery",
    ),
    "redirect_missing_canonical": IssueProfile(
        impact_score=6, effort="low", risk="low",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=0, regression_risk="low", category="delivery",
    ),
    "slow_ttfb": IssueProfile(
        impact_score=5, effort="high", risk="medium",
        execution_modes=["external_only"],
        unlocks=[], tier_gate=0, regression_risk="medium", category="delivery",
    ),
    "canonical_mismatch": IssueProfile(
        impact_score=5, effort="low", risk="low",
        execution_modes=["developer_task"],
        unlocks=[], tier_gate=0, regression_risk="low", category="delivery",
    ),
}


# ---------------------------------------------------------------------------
# TIER_DEFS
# ---------------------------------------------------------------------------

TIER_DEFS: dict[int, dict] = {
    0: {
        "label": "Minimal Readiness",
        "description": "No AI crawler accessibility configured",
        "color": "red",
        "icon": "🔴",
        "score_min": 0,
    },
    1: {
        "label": "Core Discovery",
        "description": "AI crawlers can find and read content",
        "color": "orange",
        "icon": "🟠",
        "score_min": 20,
    },
    2: {
        "label": "Content Accessibility",
        "description": "Discovery endpoints accessible and valid",
        "color": "yellow",
        "icon": "🟡",
        "score_min": 40,
    },
    3: {
        "label": "API / Auth Ready",
        "description": "API discovery signals are present",
        "color": "blue",
        "icon": "🔵",
        "score_min": 60,
    },
    4: {
        "label": "Agent Platform Ready",
        "description": "Agent protocol endpoints configured",
        "color": "purple",
        "icon": "🟣",
        "score_min": 75,
    },
    5: {
        "label": "Stable Monitored",
        "description": "All checks pass with active monitoring",
        "color": "green",
        "icon": "🟢",
        "score_min": 90,
    },
}

# Category → tier where issues in this category are gate blockers
CATEGORY_TIER_MAP: dict[str, int] = {
    "bot_access": 1,
    "delivery": 2,
    "api_auth": 3,
    "agent_platform": 4,
}

VALID_STATES = {"pending", "planned", "in_progress", "deferred", "skipped"}

# ---------------------------------------------------------------------------
# Tier computation
# ---------------------------------------------------------------------------

def compute_tier(score: float, is_monitored: bool) -> int:
    """Map a readiness score to a tier integer 0-5."""
    if score >= 90:
        return 5 if is_monitored else 4
    if score >= 75:
        return 4
    if score >= 60:
        return 3
    if score >= 40:
        return 2
    if score >= 20:
        return 1
    return 0


# ---------------------------------------------------------------------------
# Tier blockers
# ---------------------------------------------------------------------------

def get_tier_blockers(tier: int, issues: List[AuditIssue]) -> List[dict]:
    """Return unfixed issues that block the *next* tier (tier_gate == tier + 1)."""
    next_gate = tier + 1
    blockers: List[dict] = []
    for issue in issues:
        if issue.is_fixed:
            continue
        profile = ISSUE_REGISTRY.get(issue.issue_type)
        if profile is None:
            continue
        if profile.tier_gate == next_gate:
            blockers.append({
                "key": issue.issue_type,
                "title": issue.title or issue.issue_type,
                "severity": issue.severity,
                "effort": profile.effort,
                "modes": profile.execution_modes,
            })
    return blockers


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _regression_count(
    issue_key: str,
    workspace_id: int,
    site_url: str,
    db: Session,
) -> int:
    """Count distinct regression dates for an issue (capped at 10)."""
    try:
        from sqlalchemy import func, distinct

        count = (
            db.query(func.count(distinct(AgentMonitorEvent.scanned_at)))
            .join(AgentMonitor, AgentMonitorEvent.monitor_id == AgentMonitor.id)
            .filter(
                AgentMonitor.workspace_id == workspace_id,
                AgentMonitor.site_url == site_url,
                AgentMonitorEvent.check_key == issue_key,
                AgentMonitorEvent.outcome.in_(["regression", "fail"]),
                AgentMonitorEvent.regression_kind.in_(["recurring", "persistent"]),
            )
            .scalar()
        ) or 0
        return min(int(count), 10)
    except Exception:
        logger.debug("_regression_count failed for %s", issue_key, exc_info=True)
        return 0


def _has_connector(
    issue_key: str,
    workspace_id: int,
    site_url: str,
    db: Session,
) -> bool:
    """Return True if an enabled connector with a matching capability exists."""
    try:
        profile = ISSUE_REGISTRY.get(issue_key)
        if profile is None:
            return False

        connectors = (
            db.query(ConnectorConfig)
            .filter(
                ConnectorConfig.workspace_id == workspace_id,
                ConnectorConfig.site_url == site_url,
                ConnectorConfig.enabled.is_(True),
                ConnectorConfig.last_test_ok.is_(True),
            )
            .all()
        )
        if not connectors:
            return False

        # Determine which ops are needed
        needed_ops: set[str] = set()
        if "generated_file" in profile.execution_modes:
            needed_ops.update({"read_wellknown", "bundle_export"})
        if "quick_fix" in profile.execution_modes:
            needed_ops.add("patch_robots")

        if not needed_ops:
            return False

        for connector in connectors:
            ops = connector.available_ops or []
            if any(op in needed_ops for op in ops):
                return True
        return False
    except Exception:
        logger.debug("_has_connector failed for %s", issue_key, exc_info=True)
        return False


def _rank_score(
    impact_score: int,
    unlocks: List[str],
    is_next_tier_gate: bool,
    has_connector: bool,
    effort: str,
    risk: str,
    regression_count: int,
    priority_tier: Optional[str],
    is_blocked: bool,
) -> float:
    """Compute numeric rank score for sorting recommendations."""
    score = impact_score * 2.0
    score += len(unlocks) * 8.0
    score += 20.0 if is_next_tier_gate else 0.0
    score += 5.0 if has_connector else 0.0

    effort_cost = {"low": 0, "medium": 6, "high": 14}.get(effort, 0)
    risk_cost = {"low": 0, "medium": 4, "high": 10}.get(risk, 0)
    score -= effort_cost + risk_cost
    score -= min(regression_count * 2, 8)

    if priority_tier in ("advanced_optional", "commerce_only"):
        score -= 15.0

    if is_blocked:
        return -100.0
    return score


def _build_narrative(
    rank: int,
    issue_key: str,
    profile: IssueProfile,
    title: str,
    is_next_tier_gate: bool,
    unlocks: List[str],
    has_connector: bool,
    top_reason: str,
) -> str:
    """Build a deterministic narrative string for a recommendation."""
    if rank == 1:
        if is_next_tier_gate:
            narrative = (
                f"Fixing {title} is the highest-priority action — "
                "it is required to reach the next readiness tier."
            )
        elif len(unlocks) >= 2:
            narrative = (
                f"Fixing {title} is recommended first because it unlocks "
                f"{len(unlocks)} downstream checks."
            )
        else:
            narrative = (
                f"Fixing {title} is the highest-value action based on current audit state."
            )
    else:
        narrative = (
            f"Fixing {title} is {profile.effort} effort, {profile.risk} risk, "
            f"estimated {profile.impact_score * 2}pt impact."
        )

    narrative += f" This is {profile.effort} effort with {profile.risk} risk."

    if unlocks:
        narrative += f" Resolving this enables {', '.join(unlocks[:2])} check(s)."

    # Execution mode guidance — use the first/primary mode
    mode = profile.execution_modes[0] if profile.execution_modes else ""
    if mode == "quick_fix":
        narrative += " Use the Quick Wins tab in Fix Center."
    elif mode == "generated_file":
        narrative += " Use the Generated Files tab in Fix Center."
    elif mode == "developer_task":
        narrative += " Use the Developer Tasks tab in Fix Center."
    elif mode == "external_only":
        narrative += " This requires external configuration (no in-tool fix)."

    if has_connector:
        narrative += " Assisted Apply is available for this issue."

    return narrative


def _why_not(
    rank: int,
    issue_key: str,
    profile: IssueProfile,
    is_blocked: bool,
    priority_tier: Optional[str],
    top_key: str,
) -> Optional[str]:
    """Return a short reason why this issue was not ranked #1 (None if rank==1)."""
    if rank == 1:
        return None
    if is_blocked:
        return "Blocked — resolve dependencies first."
    if priority_tier == "advanced_optional":
        return "Advanced optional — not on the critical path for this site."
    if priority_tier == "commerce_only":
        return "Commerce-specific — deprioritized for this site type."
    if profile.effort == "high" and profile.risk == "high":
        return "High effort and risk outweigh the impact at this stage."
    if profile.risk == "high":
        return "Higher risk than current top priority — safer to tackle after lower-risk actions."
    if profile.effort == "high":
        return "Higher effort than comparable impact alternatives."
    return f"Lower impact than '{top_key}' at current readiness state."


# ---------------------------------------------------------------------------
# compute_recommendations
# ---------------------------------------------------------------------------

def compute_recommendations(
    issues: List[AuditIssue],
    workspace_id: int,
    site_url: str,
    current_score: float,
    db: Session,
) -> List[dict]:
    """Return ranked list of unfixed issue recommendations (top 10)."""
    unfixed = [i for i in issues if not i.is_fixed]
    if not unfixed:
        return []

    # Detect monitoring status for tier computation
    is_monitored = _check_monitored(workspace_id, site_url, db)
    current_tier = compute_tier(current_score, is_monitored)
    next_gate = current_tier + 1
    next_tier_gate_keys = {
        key for key, p in ISSUE_REGISTRY.items() if p.tier_gate == next_gate
    }

    # Score each unfixed issue
    scored: List[tuple[float, AuditIssue, IssueProfile, int, bool]] = []
    for issue in unfixed:
        profile = ISSUE_REGISTRY.get(issue.issue_type)
        if profile is None:
            continue

        regression_count = _regression_count(issue.issue_type, workspace_id, site_url, db)
        has_connector = _has_connector(issue.issue_type, workspace_id, site_url, db)
        is_next_tier_gate = issue.issue_type in next_tier_gate_keys

        # Determine if issue is blocked (dependencies not yet fixed)
        # An issue is blocked when it appears in another issue's unlocks list
        # and that upstream issue is still unfixed.
        is_blocked = False
        for upstream_key, upstream_profile in ISSUE_REGISTRY.items():
            if issue.issue_type in upstream_profile.unlocks:
                # Is the upstream issue unfixed?
                upstream_unfixed = any(
                    ui.issue_type == upstream_key and not ui.is_fixed
                    for ui in issues
                )
                if upstream_unfixed:
                    is_blocked = True
                    break

        rs = _rank_score(
            impact_score=profile.impact_score,
            unlocks=profile.unlocks,
            is_next_tier_gate=is_next_tier_gate,
            has_connector=has_connector,
            effort=profile.effort,
            risk=profile.risk,
            regression_count=regression_count,
            priority_tier=issue.priority_tier,
            is_blocked=is_blocked,
        )
        scored.append((rs, issue, profile, regression_count, has_connector, is_blocked, is_next_tier_gate))

    # Sort by rank score descending
    scored.sort(key=lambda x: x[0], reverse=True)

    top_key = scored[0][1].issue_type if scored else ""

    results: List[dict] = []
    for rank_idx, (rs, issue, profile, regression_count, has_connector, is_blocked, is_next_tier_gate) in enumerate(scored[:10]):
        rank = rank_idx + 1
        title = issue.title or issue.issue_type

        narrative = _build_narrative(
            rank=rank,
            issue_key=issue.issue_type,
            profile=profile,
            title=title,
            is_next_tier_gate=is_next_tier_gate,
            unlocks=profile.unlocks,
            has_connector=has_connector,
            top_reason="",
        )

        why_not_text = _why_not(
            rank=rank,
            issue_key=issue.issue_type,
            profile=profile,
            is_blocked=is_blocked,
            priority_tier=issue.priority_tier,
            top_key=top_key,
        )

        results.append({
            "rank": rank,
            "issue_key": issue.issue_type,
            "title": title,
            "severity": issue.severity,
            "category": profile.category,
            "rank_score": round(rs, 1),
            "narrative": narrative,
            "why_not": why_not_text,
            "impact": {
                "score_gain_range": [profile.impact_score, profile.impact_score * 2],
                "confidence": (
                    "high" if profile.risk == "low"
                    else "medium" if profile.risk == "medium"
                    else "low"
                ),
                "unlocks": profile.unlocks,
                "unlock_count": len(profile.unlocks),
                "narrative": (
                    f"{'High' if profile.risk == 'low' else 'Medium'} chance of score improvement"
                    + (f", unlocks {len(profile.unlocks)} checks" if profile.unlocks else "")
                ),
            },
            "effort": profile.effort,
            "risk": profile.risk,
            "execution_modes": profile.execution_modes,
            "can_assisted_apply": has_connector,
            "regression_hint": (
                "low" if regression_count == 0
                else "medium" if regression_count <= 2
                else "high"
            ),
            "regression_count": regression_count,
            "is_next_tier_gate": is_next_tier_gate,
            "tier_gate": profile.tier_gate,
            "safe_to_attempt": profile.risk != "high" or regression_count == 0,
        })

    return results


# ---------------------------------------------------------------------------
# get_tier_progress
# ---------------------------------------------------------------------------

def _check_monitored(workspace_id: int, site_url: str, db: Session) -> bool:
    """Return True if there is an active AgentMonitor for this site."""
    try:
        monitor = (
            db.query(AgentMonitor)
            .filter(
                AgentMonitor.workspace_id == workspace_id,
                AgentMonitor.site_url == site_url,
                AgentMonitor.enabled.is_(True),
            )
            .first()
        )
        return monitor is not None
    except Exception:
        logger.debug("_check_monitored failed", exc_info=True)
        return False


def get_tier_progress(
    issues: List[AuditIssue],
    score: float,
    workspace_id: int,
    site_url: str,
    db: Session,
) -> dict:
    """Return full tier progress context including blockers and fastest path."""
    is_monitored = _check_monitored(workspace_id, site_url, db)
    current_tier = compute_tier(score, is_monitored)
    blockers = get_tier_blockers(current_tier, issues)

    effort_order = {"low": 0, "medium": 1, "high": 2}
    fastest_path = [
        b["key"]
        for b in sorted(blockers, key=lambda b: effort_order.get(b["effort"], 99))
    ]

    next_tier = min(current_tier + 1, 5)

    return {
        "current_tier": current_tier,
        "current_tier_label": TIER_DEFS[current_tier]["label"],
        "current_tier_description": TIER_DEFS[current_tier]["description"],
        "current_tier_color": TIER_DEFS[current_tier]["color"],
        "current_tier_icon": TIER_DEFS[current_tier]["icon"],
        "next_tier": next_tier,
        "next_tier_label": TIER_DEFS[next_tier]["label"],
        "next_tier_description": TIER_DEFS[next_tier]["description"],
        "blockers": blockers,
        "blocker_count": len(blockers),
        "fastest_path": fastest_path,
        "score": score,
        "is_monitored": is_monitored,
        "all_tiers": [{"tier": k, **v} for k, v in TIER_DEFS.items()],
    }


# ---------------------------------------------------------------------------
# update_queue_state
# ---------------------------------------------------------------------------

def update_queue_state(
    issue_id: int,
    state: str,
    notes: Optional[str],
    db: Session,
) -> bool:
    """Update the queue_state field inside remediation_meta of an AuditIssue."""
    if state not in VALID_STATES:
        return False
    try:
        issue = db.query(AuditIssue).filter(AuditIssue.id == issue_id).first()
        if issue is None:
            return False
        meta: dict = dict(issue.remediation_meta or {})
        meta["queue_state"] = state
        if notes:
            meta["queue_notes"] = notes
        issue.remediation_meta = meta
        db.commit()
        return True
    except Exception:
        logger.error("update_queue_state failed for issue_id=%s", issue_id, exc_info=True)
        db.rollback()
        return False


# ---------------------------------------------------------------------------
# compute_portfolio
# ---------------------------------------------------------------------------

def compute_portfolio(
    site_urls: List[str],
    workspace_id: int,
    period_days: int,
    db: Session,
) -> dict:
    """Compute cross-site portfolio intelligence."""
    site_data: List[dict] = []
    quick_wins_total = 0

    for site_url in site_urls:
        try:
            session: Optional[AuditSession] = (
                db.query(AuditSession)
                .filter(
                    AuditSession.workspace_id == workspace_id,
                    AuditSession.site_url == site_url,
                    AuditSession.status == "completed",
                )
                .order_by(AuditSession.completed_at.desc())
                .first()
            )
        except Exception:
            session = None

        score = float(session.score_agent_readiness or 0.0) if session else 0.0

        try:
            is_monitored = _check_monitored(workspace_id, site_url, db)
        except Exception:
            is_monitored = False

        current_tier = compute_tier(score, is_monitored)

        # Load issues for this session
        issues: List[AuditIssue] = []
        if session:
            try:
                issues = (
                    db.query(AuditIssue)
                    .filter(AuditIssue.session_id == session.id)
                    .all()
                )
            except Exception:
                issues = []

        unfixed_count = sum(1 for i in issues if not i.is_fixed)
        blockers = get_tier_blockers(current_tier, issues)
        blocker_count = len(blockers)

        # Quick wins: unfixed issues with effort=low
        for issue in issues:
            if issue.is_fixed:
                continue
            p = ISSUE_REGISTRY.get(issue.issue_type)
            if p and p.effort == "low":
                quick_wins_total += 1

        # Drift trend from AgentMonitor
        drift_trend: Optional[str] = None
        try:
            monitor = (
                db.query(AgentMonitor)
                .filter(
                    AgentMonitor.workspace_id == workspace_id,
                    AgentMonitor.site_url == site_url,
                )
                .first()
            )
            if monitor:
                drift_trend = monitor.drift_trend
        except Exception:
            pass

        priority_rank = (5 - current_tier) * 10 + blocker_count

        site_data.append({
            "site_url": site_url,
            "score": score,
            "current_tier": current_tier,
            "current_tier_label": TIER_DEFS[current_tier]["label"],
            "unfixed_count": unfixed_count,
            "blocker_count": blocker_count,
            "drift_trend": drift_trend,
            "is_monitored": is_monitored,
            "priority_rank": priority_rank,
            "session_id": session.id if session else None,
        })

    # Sort by priority_rank descending (most room to improve first)
    site_data.sort(key=lambda x: x["priority_rank"], reverse=True)

    # Derive summary insights
    highest_priority_site = site_data[0]["site_url"] if site_data else None

    most_unstable_site: Optional[str] = None
    for sd in site_data:
        if sd.get("drift_trend") == "regressing":
            most_unstable_site = sd["site_url"]
            break

    closest_to_next_tier: Optional[str] = None
    min_blockers = None
    for sd in site_data:
        bc = sd["blocker_count"]
        if bc > 0 and (min_blockers is None or bc < min_blockers):
            min_blockers = bc
            closest_to_next_tier = sd["site_url"]

    avg_tier = (
        sum(sd["current_tier"] for sd in site_data) / len(site_data)
        if site_data else 0.0
    )
    avg_score = (
        sum(sd["score"] for sd in site_data) / len(site_data)
        if site_data else 0.0
    )

    # Shared preset opportunity: >= 2 sites at same tier with same blocker pattern
    from collections import Counter
    tier_blocker_combos: list[str] = []
    for sd in site_data:
        key = f"{sd['current_tier']}:{sd['blocker_count']}"
        tier_blocker_combos.append(key)
    combo_counts = Counter(tier_blocker_combos)
    shared_preset_opportunity = any(v >= 2 for v in combo_counts.values())

    total_blockers = sum(sd["blocker_count"] for sd in site_data)

    return {
        "sites": site_data,
        "summary": {
            "site_count": len(site_urls),
            "avg_tier": round(avg_tier, 2),
            "avg_score": round(avg_score, 2),
            "highest_priority_site": highest_priority_site,
            "most_unstable_site": most_unstable_site,
            "closest_to_next_tier": closest_to_next_tier,
            "shared_preset_opportunity": shared_preset_opportunity,
            "total_blockers": total_blockers,
            "quick_wins_available": quick_wins_total,
        },
    }
