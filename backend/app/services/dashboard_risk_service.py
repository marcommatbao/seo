"""
GenSeo AI — SEO Risk Score  ★  signature composite metric
=========================================================
A single 0–100 "how much SEO risk is this site carrying right now" number for
the Overview executive KPI row. Higher = more risk.

DETERMINISTIC — no AI, no fabricated precision. Every point comes from a REAL
signal already tracked per workspace:
  • AI Overview risk     — AIOverviewImpact severity (critical/high)
  • Technical health     — latest completed AuditSession critical/high issues
  • Index problems       — UrlIndexStatus errors + not-indexed share
  • Traffic anomalies    — TrafficAnomaly critical/warning in window
  • Policy risk          — enforced PolicyRule (SEO Intel OS) severity

Each driver is capped (so one noisy source can't dominate) and the card shows
the TOP contributing drivers with their real counts — the score is auditable,
not a black box. Weights live here as named constants so the formula can evolve
without touching the endpoint.

The function takes the signals the overview endpoint ALREADY computed
(summary/insights) to avoid re-querying AIO/index/anomaly, and queries only the
two extra sources (audit + policy) itself.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# Per-driver caps (max points each can contribute). Sum of caps = 100.
CAP_AIO = 30
CAP_AUDIT = 25
CAP_INDEX = 20
CAP_ANOMALY = 15
CAP_POLICY = 10


def _label(score: int) -> str:
    if score >= 75:
        return "high"        # Cao
    if score >= 50:
        return "elevated"    # Đáng chú ý
    if score >= 25:
        return "moderate"    # Trung bình
    return "low"             # Thấp


def compute(db, workspace_id: int, summary: dict, insights: dict, availability: dict) -> dict:
    """Return {score, label, drivers[], has_signal}. `drivers` is sorted by
    points desc; each = {key, label, points, detail}."""
    drivers: list[dict] = []

    # ── AI Overview risk (real: AIOverviewImpact severity) ──
    sev = insights.get("aio_severity") or {}
    aio_crit, aio_high = sev.get("critical", 0), sev.get("high", 0)
    aio_pts = min(CAP_AIO, aio_crit * 10 + aio_high * 4)
    if aio_pts:
        drivers.append({
            "key": "ai_overview", "label": "Rủi ro AI Overview", "points": aio_pts,
            "detail": f"{aio_crit} nghiêm trọng · {aio_high} cao", "module": "ai-defense",
        })

    # ── Technical health (real: latest completed AuditSession) ──
    try:
        from app.models.seo_audit import AuditSession
        a = (
            db.query(AuditSession)
            .filter(AuditSession.workspace_id == workspace_id,
                    AuditSession.status == "completed")
            .order_by(AuditSession.created_at.desc()).first()
        )
        if a:
            audit_pts = min(CAP_AUDIT, (a.critical_count or 0) * 8 + (a.high_count or 0) * 3)
            if audit_pts:
                drivers.append({
                    "key": "audit", "label": "Lỗi kỹ thuật (SEO Audit)", "points": audit_pts,
                    "detail": f"{a.critical_count or 0} critical · {a.high_count or 0} high",
                    "module": "seo-audit",
                })
    except Exception as e:
        logger.warning("risk: audit driver failed ws %s: %s", workspace_id, e)

    # ── Index problems (real: from already-computed summary) ──
    idx_err = summary.get("index_errors", 0) or 0
    not_idx = summary.get("not_indexed_urls", 0) or 0
    indexed = summary.get("indexed_urls", 0) or 0
    total_idx = indexed + not_idx + idx_err
    not_idx_share = (not_idx / total_idx) if total_idx else 0
    index_pts = min(CAP_INDEX, idx_err * 4 + round(not_idx_share * 12))
    if index_pts:
        drivers.append({
            "key": "index", "label": "Vấn đề index", "points": index_pts,
            "detail": f"{idx_err} lỗi · {not_idx} chưa index", "module": "index-manager",
        })

    # ── Traffic anomalies (real: from already-computed insights) ──
    an = insights.get("anomaly_counts") or {}
    an_crit, an_warn = an.get("critical", 0), an.get("warning", 0)
    an_pts = min(CAP_ANOMALY, an_crit * 6 + an_warn * 2)
    if an_pts:
        drivers.append({
            "key": "anomaly", "label": "Bất thường traffic", "points": an_pts,
            "detail": f"{an_crit} nghiêm trọng · {an_warn} cảnh báo", "module": "traffic-anomaly",
        })

    # ── Policy risk (real: enforced PolicyRule severity, SEO Intel OS) ──
    try:
        from app.models.knowledge import PolicyRule
        pol = (
            db.query(PolicyRule)
            .filter(PolicyRule.status == "enforced",
                    PolicyRule.severity.in_(["critical", "high"]))
            .all()
        )
        if pol:
            pc = sum(1 for p in pol if p.severity == "critical")
            ph = sum(1 for p in pol if p.severity == "high")
            pol_pts = min(CAP_POLICY, pc * 5 + ph * 2)
            if pol_pts:
                drivers.append({
                    "key": "policy", "label": "Chính sách đang áp dụng", "points": pol_pts,
                    "detail": f"{pc} critical · {ph} high", "module": "knowledge",
                })
    except Exception as e:
        logger.warning("risk: policy driver failed ws %s: %s", workspace_id, e)

    score = min(100, sum(d["points"] for d in drivers))
    drivers.sort(key=lambda d: d["points"], reverse=True)
    # has_signal = we have at least one populated module to judge from
    has_signal = bool(drivers) or any(availability.values())
    return {
        "score": score,
        "label": _label(score),
        "drivers": drivers,
        "has_signal": has_signal,
    }
