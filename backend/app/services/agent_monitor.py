"""
GenSeo AI — Agent Readiness Monitor Service  (Phase 5)
=======================================================
Scheduled re-audit + regression detection + change history + alerts.

DESIGN:
  - Reuses agent_readiness_recheck.recheck_keys() for live fetches
  - Reuses telegram_service.send_from_workspace() for alerts
  - Writes AgentMonitorEvent rows (timeline)
  - Updates AgentMonitor row (config/state)
  - No new HTTP crawler — lightweight re-fetch per key only

SCHEDULE PRESETS (mapped to APScheduler intervals):
  daily        → every 24 h
  every_3_days → every 72 h
  weekly       → every 168 h
  manual       → never (on-demand only)

MONITORED KEY PRIORITIES:
  HIGH   : robots_txt, content_signal, api_catalog, openid_config
  MEDIUM : auth_md, link_headers, markdown_negotiation, oauth_as, oauth_protected
  LOW    : agent_skills, mcp_server_card, http_msg_sig, dns_aid, sitemap
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.agent_monitor import AgentMonitor, AgentMonitorEvent

logger = logging.getLogger(__name__)

# ─── Priority tiers ────────────────────────────────────────────────
PRIORITY_HIGH   = {"robots_txt", "content_signal", "api_catalog", "openid_config"}
PRIORITY_MEDIUM = {"auth_md", "link_headers", "markdown_negotiation",
                   "oauth_as", "oauth_protected"}
PRIORITY_LOW    = {"agent_skills", "mcp_server_card", "http_msg_sig",
                   "dns_aid", "sitemap"}
ALL_KEYS        = PRIORITY_HIGH | PRIORITY_MEDIUM | PRIORITY_LOW

SCHEDULE_HOURS  = {"daily": 24, "every_3_days": 72, "weekly": 168, "manual": None}

# ─── Root-cause hints ──────────────────────────────────────────────
_CAUSE_HINTS: dict[str, list[tuple[str, str]]] = {
    # (condition, hint)
    "html_fallback": [
        ("nextjs", "Có thể Next.js middleware mới bắt /.well-known/* → redirect về trang chủ"),
        ("wordpress", "WordPress rewrite (index.php) có thể đã chặn path này"),
        ("cloudflare", "Cloudflare Page Rule / Redirect Rule có thể đang bắt path này"),
        ("*", "App routing hoặc fallback rewrite đang trả HTML trang chủ thay vì file"),
    ],
    "redirect_loop": [
        ("cloudflare", "Cloudflare www/HTTPS normalization có thể tạo loop sau khi cập nhật DNS"),
        ("nginx", "Reverse proxy rule www/non-www hoặc HTTPS redirect có thể bị áp lên path này"),
        ("*", "Middleware/proxy redirect đang tạo vòng lặp — kiểm tra rule www↔non-www, HTTP↔HTTPS"),
    ],
    "wrong_content_type": [
        ("*", "Content-type mapping của server/CDN có thể đã đổi (vd sau deploy hoặc config update)"),
    ],
    "missing_fields": [
        ("*", "File JSON có thể đã bị sửa hoặc sinh lại thiếu field bắt buộc"),
    ],
    "not_found": [
        ("nextjs", "Có thể file đã bị xóa khỏi public/ hoặc build lại không bao gồm file này"),
        ("static", "File có thể bị xóa khỏi CDN/hosting hoặc path thay đổi"),
        ("*", "File bị xóa khỏi public path hoặc server config đã thay đổi"),
    ],
    "content_signal_missing": [
        ("*", "Plugin SEO (Yoast/RankMath) có thể đã ghi đè robots.txt; kiểm tra output plugin"),
    ],
}

def _root_cause_hint(problem: str, stack: str | None) -> str:
    hints = _CAUSE_HINTS.get(problem, [])
    for (s, h) in hints:
        if s == stack or s == "*":
            return h
    return f"Endpoint thay đổi sau lần scan trước — kiểm tra deploy/cấu hình gần nhất"


# ─── Regression classification ─────────────────────────────────────
def _classify_regression(prev_events: list[AgentMonitorEvent]) -> str:
    if not prev_events:
        return "new"
    # count how many previous fail events
    fails = sum(1 for e in prev_events if e.outcome in ("fail", "regression"))
    if fails == 0:
        return "new"
    # if it recovered between fails → recurring
    has_recovery = any(e.outcome == "recovered" for e in prev_events)
    if has_recovery:
        return "recurring"
    return "persistent"


# ─── Drift trend ───────────────────────────────────────────────────
def _drift_trend(events_by_key: dict[str, list[AgentMonitorEvent]]) -> str:
    """Score trend across last 3 scans (simple direction)."""
    scores = []
    for evts in events_by_key.values():
        for e in sorted(evts, key=lambda x: x.scanned_at)[-3:]:
            if e.score_snapshot is not None:
                scores.append(e.score_snapshot)
    if not scores or len(scores) < 2:
        return "stable"
    delta = scores[-1] - scores[0]
    volatility = max(scores) - min(scores)
    if volatility > 20:
        return "volatile"
    if delta > 5:
        return "improving"
    if delta < -5:
        return "regressing"
    return "stable"


# ─── Main scan function ────────────────────────────────────────────
async def run_monitor_scan(
    monitor: AgentMonitor,
    db: Session,
    *,
    keys_override: list[str] | None = None,
) -> dict:
    """
    Run a lightweight re-check for a monitored site.
    Returns a scan summary dict. Persists events + updates monitor row.
    """
    from app.services.agent_readiness_recheck import recheck_keys, key_from_issue_type
    from app.services.agent_readiness import _STATUS_WEIGHT, _TIER_WEIGHT

    site_url = monitor.site_url
    keys = keys_override or list(ALL_KEYS)
    now  = datetime.now(timezone.utc)

    # fetch last event per key (for transition detection)
    prev: dict[str, AgentMonitorEvent | None] = {}
    for k in keys:
        e = (
            db.query(AgentMonitorEvent)
            .filter(AgentMonitorEvent.monitor_id == monitor.id,
                    AgentMonitorEvent.check_key == k)
            .order_by(AgentMonitorEvent.scanned_at.desc())
            .first()
        )
        prev[k] = e

    # live recheck
    results = await recheck_keys(keys, site_url)

    regressions  = []
    recoveries   = []
    new_events   = []
    healthy      = 0
    total        = len(keys)
    score_parts: list[tuple[float, float]] = []  # (weighted_score, weight)

    stack_guess  = getattr(monitor, "_stack_cache", None)  # optional, not persisted

    for k, v in results.items():
        valid      = v.get("valid", False)
        outcome_raw = v.get("outcome", "failed_validation")
        outcome    = "pass" if valid else ("warning" if outcome_raw == "partially_validated" else "fail")

        # transition
        prev_e    = prev.get(k)
        prev_out  = prev_e.outcome if prev_e else None
        transition = _compute_transition(prev_out, outcome)

        # regression / recovery
        regression_kind = None
        root_cause      = None
        if transition in ("pass→fail", "warning→fail", "pass→warning"):
            outcome       = "regression"
            regression_kind = _classify_regression(_prev_history(monitor.id, k, db))
            problem = _pick_problem(v)
            root_cause    = _root_cause_hint(problem, stack_guess)
            regressions.append({"key": k, "transition": transition,
                                 "kind": regression_kind, "hint": root_cause, "v": v})
        elif transition in ("fail→pass", "regression→pass"):
            outcome = "recovered"
            recoveries.append({"key": k, "v": v})
        elif outcome == "pass":
            healthy += 1

        if outcome in ("pass", "recovered"):
            healthy += 1 if outcome == "pass" else 0

        # score estimation contribution
        tier_w = (
            1.5 if k in PRIORITY_HIGH else
            1.0 if k in PRIORITY_MEDIUM else 0.5
        )
        val_w  = 1.0 if valid else (0.5 if outcome_raw == "partially_validated" else 0.0)
        score_parts.append((val_w * tier_w, tier_w))

        event = AgentMonitorEvent(
            monitor_id=monitor.id,
            site_url=site_url,
            check_key=k,
            scanned_at=now,
            outcome=outcome,
            transition=transition,
            status_code=v.get("status_code"),
            content_type=v.get("content_type"),
            response_summary=v.get("response_summary", "")[:300],
            valid=valid,
            redirect_loop=v.get("redirect_loop", False),
            missing_fields=v.get("missing_fields"),
            html_fallback=any(p == "html_fallback" for p in (v.get("problems") or [])),
            regression_kind=regression_kind,
            root_cause_hint=root_cause,
        )
        new_events.append(event)

    # score
    wnum = sum(n * w for n, w in score_parts)
    wden = sum(w for _, w in score_parts)
    score = round((wnum / wden) * 100, 1) if wden else 0.0

    # score snapshot on all events
    for e in new_events:
        e.score_snapshot = score
        db.add(e)

    # drift trend (from previous 3 event sets)
    recent_events_by_key: dict[str, list[AgentMonitorEvent]] = {
        k: _prev_history(monitor.id, k, db, limit=3) for k in keys
    }
    drift = _drift_trend(recent_events_by_key)

    # update monitor
    monitor.last_scanned_at    = now
    monitor.last_score         = score
    monitor.active_regressions = len(regressions)
    monitor.healthy_count      = healthy
    monitor.total_monitored    = total
    monitor.drift_trend        = drift
    monitor.next_scan_at       = _next_scan(monitor.schedule, now)
    db.add(monitor)
    db.commit()

    return {
        "site_url": site_url,
        "scanned_at": now.isoformat(),
        "score": score,
        "drift_trend": drift,
        "healthy": healthy,
        "total": total,
        "regressions": regressions,
        "recoveries": recoveries,
        "summary_label": _summary_label(score, len(regressions), drift),
    }


def _compute_transition(prev: str | None, curr: str) -> str:
    if prev is None:
        return f"new_{curr}"
    if prev == curr:
        return f"stable_{curr}"
    return f"{prev}→{curr}"


def _prev_history(monitor_id: int, key: str, db: Session, limit: int = 10) -> list[AgentMonitorEvent]:
    return (
        db.query(AgentMonitorEvent)
        .filter(AgentMonitorEvent.monitor_id == monitor_id,
                AgentMonitorEvent.check_key == key)
        .order_by(AgentMonitorEvent.scanned_at.desc())
        .limit(limit)
        .all()
    )


def _pick_problem(v: dict) -> str:
    problems = v.get("problems") or []
    if "html_fallback" in problems:   return "html_fallback"
    if v.get("redirect_loop"):        return "redirect_loop"
    if "wrong_content_type" in problems: return "wrong_content_type"
    if v.get("missing_fields"):       return "missing_fields"
    if v.get("status_code") == 404:   return "not_found"
    if "content_signal" in (v.get("check_key", "")):
        return "content_signal_missing"
    return "unknown"


def _next_scan(schedule: str, now: datetime) -> datetime | None:
    hours = SCHEDULE_HOURS.get(schedule)
    return (now + timedelta(hours=hours)) if hours else None


def _summary_label(score: float, regressions: int, drift: str) -> str:
    if regressions > 0:
        return f"⚠️ {regressions} regression{'s' if regressions > 1 else ''} phát hiện"
    if drift == "regressing":
        return "📉 Score đang giảm dần"
    if drift == "improving":
        return "📈 Score đang cải thiện"
    if drift == "volatile":
        return "⚡ Score không ổn định"
    return "✅ Ổn định"


# ─── Alerting ──────────────────────────────────────────────────────
async def send_regression_alert(
    workspace,
    monitor: AgentMonitor,
    scan: dict,
    app_base_url: str = "https://seo.mk.dev.matbao.ai",
) -> bool:
    from app.services.telegram_service import send_from_workspace

    regressions = scan.get("regressions", [])
    recoveries  = scan.get("recoveries", [])
    score       = scan.get("score", 0)

    # Don't alert if muted or nothing notable
    if not monitor.alert_on_regression and not monitor.alert_on_score_drop:
        return False
    if not regressions and not recoveries:
        return False

    lines = [f"🚨 <b>Agent Readiness Alert</b>"]
    lines.append(f"🌐 {monitor.site_url}")
    lines.append(f"📊 Score: {score:.0f}/100  ·  Trend: {scan.get('drift_trend','?')}")
    lines.append("")

    if regressions:
        lines.append(f"<b>⚠️ Regression ({len(regressions)}):</b>")
        for r in regressions[:5]:
            kind_tag = {"new": "🆕", "recurring": "🔁", "persistent": "🔴"}.get(r["kind"], "⚠️")
            lines.append(f"  {kind_tag} <code>{r['key']}</code> — {r['transition']}")
            if r.get("hint"):
                lines.append(f"     💡 {r['hint']}")

    if recoveries:
        lines.append("")
        lines.append(f"<b>✅ Đã phục hồi ({len(recoveries)}):</b>")
        for r in recoveries[:3]:
            lines.append(f"  ✓ <code>{r['key']}</code>")

    lines.append("")
    lines.append(f"👉 Fix Center: {app_base_url}/#/seo-audit")

    return await send_from_workspace(workspace, "\n".join(lines))


# ─── Baseline helpers ──────────────────────────────────────────────
async def save_baseline(monitor: AgentMonitor, db: Session) -> dict:
    """Snapshot current validated state as baseline for future drift comparison."""
    from app.services.agent_readiness_recheck import recheck_keys

    results = await recheck_keys(list(ALL_KEYS), monitor.site_url)
    snapshot: dict[str, dict] = {}
    for k, v in results.items():
        if v.get("valid"):
            snapshot[k] = {
                "valid": True,
                "content_type": v.get("content_type"),
                "shape_hint": v.get("response_summary", "")[:100],
                "redirect_ok": not v.get("redirect_loop", False),
                "status_code": v.get("status_code"),
            }

    monitor.baseline_snapshot  = snapshot
    monitor.baseline_score     = monitor.last_score
    monitor.baseline_saved_at  = datetime.now(timezone.utc)
    db.add(monitor)
    db.commit()

    return {"baseline_keys": list(snapshot.keys()), "score": monitor.baseline_score}


def compare_to_baseline(monitor: AgentMonitor, current_results: dict) -> dict:
    """Compare live results against stored baseline. Returns drifted keys."""
    baseline = monitor.baseline_snapshot or {}
    drifted  = []
    stable   = []
    for k, bv in baseline.items():
        cv = current_results.get(k, {})
        if not cv.get("valid") and bv.get("valid"):
            drifted.append({
                "key": k,
                "baseline": bv.get("shape_hint", "valid"),
                "current": cv.get("response_summary", "invalid"),
                "problem": _pick_problem(cv),
            })
        else:
            stable.append(k)
    return {"drifted": drifted, "stable": stable,
            "drift_count": len(drifted), "stable_count": len(stable)}


# ─── Bulk status view ──────────────────────────────────────────────
def bulk_status(monitor_id: int, db: Session) -> dict:
    """Return latest event per key grouped by health bucket."""
    latest: dict[str, AgentMonitorEvent] = {}
    for e in (
        db.query(AgentMonitorEvent)
        .filter(AgentMonitorEvent.monitor_id == monitor_id)
        .order_by(AgentMonitorEvent.scanned_at.desc())
        .limit(200)
        .all()
    ):
        if e.check_key not in latest:
            latest[e.check_key] = e

    groups: dict[str, list] = {
        "healthy": [], "regressed": [], "failing": [],
        "recovered": [], "unstable": [],
    }
    for k, e in latest.items():
        item = {
            "key": k,
            "outcome": e.outcome,
            "transition": e.transition,
            "scanned_at": e.scanned_at.isoformat() if e.scanned_at else None,
            "response_summary": e.response_summary,
            "root_cause_hint": e.root_cause_hint,
            "html_fallback": e.html_fallback,
            "redirect_loop": e.redirect_loop,
        }
        if e.outcome == "pass":
            groups["healthy"].append(item)
        elif e.outcome == "regression":
            groups["regressed"].append(item)
        elif e.outcome == "fail":
            groups["failing"].append(item)
        elif e.outcome == "recovered":
            groups["recovered"].append(item)

    # unstable = key had ≥2 transitions in last 5 events
    for k in latest:
        history = _prev_history(monitor_id, k, db, limit=5)
        transitions = {e.outcome for e in history}
        if len(transitions) >= 3:
            existing = next((x for g in groups.values() for x in g if x["key"] == k), None)
            if existing and existing not in groups["unstable"]:
                groups["unstable"].append(existing)

    return groups


# ─── Monitoring overview aggregation ──────────────────────────────
def monitoring_overview(monitor: AgentMonitor, db: Session) -> dict:
    """Overview panel data — latest state + top unstable + quick action metadata."""
    bs = bulk_status(monitor.id, db)
    unstable = bs.get("unstable", [])

    # top 3 most critical regressions
    top_regressions = (bs.get("regressed", []) + bs.get("failing", []))[:5]

    next_scan = monitor.next_scan_at
    return {
        "monitor_id": monitor.id,
        "site_url": monitor.site_url,
        "schedule": monitor.schedule,
        "enabled": monitor.enabled,
        "last_scanned_at": monitor.last_scanned_at.isoformat() if monitor.last_scanned_at else None,
        "next_scan_at": next_scan.isoformat() if next_scan else None,
        "last_score": monitor.last_score,
        "baseline_score": monitor.baseline_score,
        "baseline_saved_at": monitor.baseline_saved_at.isoformat() if monitor.baseline_saved_at else None,
        "drift_trend": monitor.drift_trend,
        "drift_trend_label": {
            "stable": "✅ Ổn định", "improving": "📈 Đang cải thiện",
            "regressing": "📉 Đang sụt", "volatile": "⚡ Không ổn định",
        }.get(monitor.drift_trend or "stable", "—"),
        "active_regressions": monitor.active_regressions,
        "healthy_count": monitor.healthy_count,
        "total_monitored": monitor.total_monitored,
        "top_regressions": top_regressions,
        "unstable_endpoints": unstable[:5],
        "bulk_status": bs,
        "alert_on_regression": monitor.alert_on_regression,
        "alert_on_score_drop": monitor.alert_on_score_drop,
        "muted_categories": monitor.muted_categories,
    }


# ─── Timeline history per key ──────────────────────────────────────
def key_timeline(monitor_id: int, key: str, db: Session, limit: int = 20) -> list[dict]:
    events = (
        db.query(AgentMonitorEvent)
        .filter(AgentMonitorEvent.monitor_id == monitor_id,
                AgentMonitorEvent.check_key == key)
        .order_by(AgentMonitorEvent.scanned_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "scanned_at": e.scanned_at.isoformat() if e.scanned_at else None,
            "outcome": e.outcome,
            "transition": e.transition,
            "response_summary": e.response_summary,
            "content_type": e.content_type,
            "status_code": e.status_code,
            "redirect_loop": e.redirect_loop,
            "html_fallback": e.html_fallback,
            "missing_fields": e.missing_fields,
            "regression_kind": e.regression_kind,
            "root_cause_hint": e.root_cause_hint,
            "score_snapshot": e.score_snapshot,
        }
        for e in events
    ]
