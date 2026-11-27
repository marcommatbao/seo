"""
GenSeo AI — Policy Adapter (Slice 3)  ★  enforced policy → module guardrails
============================================================================
Turns ENFORCED policies into real, additive guardrails consumed by modules:
  • Content Engine — a guardrails block appended to the per-request prompt.
  • SEO Audit — same block appended to the AI suggestion prompt.

Safety:
  • KILL-SWITCH (`guardrails_enabled`, default ON) checked LIVE on every call —
    flip it off and injection stops instantly (no redeploy, no un-approving).
  • Only ENFORCED policies count (human-approved). Append-only — never rewrites
    existing prompt logic; empty string when disabled / nothing enforced.
  • Text is cached 30s (the kill-switch flag is NOT cached → instant).
"""
from __future__ import annotations

import logging
import time

from app.models.database import SessionLocal
from app.models.knowledge import PolicyRule, KnowledgeSetting

logger = logging.getLogger(__name__)

_KILL_KEY = "guardrails_enabled"
_MAX_ITEMS = 6
_MAX_CHARS = 900
_TTL = 30.0
_cache: dict[str, tuple[str, float]] = {}


def is_enabled(db) -> bool:
    row = db.query(KnowledgeSetting).filter(KnowledgeSetting.key == _KILL_KEY).first()
    if row is None:
        return True  # default ON
    return (row.value or "true").lower() != "false"


def set_enabled(db, on: bool) -> bool:
    row = db.query(KnowledgeSetting).filter(KnowledgeSetting.key == _KILL_KEY).first()
    if row is None:
        row = KnowledgeSetting(key=_KILL_KEY)
        db.add(row)
    row.value = "true" if on else "false"
    db.commit()
    _cache.clear()
    return on


def _build_block(db, module: str) -> str:
    policies = (
        db.query(PolicyRule)
        .filter(PolicyRule.status == "enforced")
        .order_by(PolicyRule.importance_score.desc())
        .all()
    )
    recs: list[str] = []
    seen = set()
    for p in policies:
        rec = (p.recommendation_by_module or {}).get(module)
        if not rec:
            continue
        key = rec.strip().lower()[:80]
        if key in seen:
            continue
        seen.add(key)
        recs.append(rec.strip())
        if len(recs) >= _MAX_ITEMS:
            break
    if not recs:
        return ""
    lines = "\n".join(f"- {r}" for r in recs)[:_MAX_CHARS]
    return (
        "## CHÍNH SÁCH SEO ĐANG ÁP DỤNG (bắt buộc tuân thủ — tự động từ "
        "Knowledge & Policy Center):\n" + lines
    )


def get_guardrails_block(module: str) -> str:
    """Guardrails text for a module — '' if kill-switch off or nothing enforced.
    Opens its own short session so callers (content gen / audit) stay decoupled."""
    try:
        db = SessionLocal()
        try:
            if not is_enabled(db):
                return ""
            now = time.time()
            c = _cache.get(module)
            if c and now - c[1] < _TTL:
                return c[0]
            text = _build_block(db, module)
            _cache[module] = (text, now)
            return text
        finally:
            db.close()
    except Exception as e:  # never let guardrails break generation
        logger.warning("guardrails block failed for %s: %s", module, e)
        return ""


# ── Article Manager adapter — policy risk flags (heuristic, no per-article LLM) ──

_ARTICLE_POLICY_TOPICS = {
    "content_quality", "scaled_content_abuse", "duplicate_unoriginal_content",
    "keyword_overoptimization", "eeat", "trust_signals", "content_refresh",
    "people_first_content",
}


def _article_flags(a) -> tuple[list[str], list[str]]:
    """Deterministic risk heuristics from existing article fields."""
    import re
    flags: list[str] = []
    reasons: list[str] = []
    html = a.content_html or ""
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()
    low = text.lower()
    wc = a.word_count or len(text.split())
    kw = (a.focus_keyword or "").strip().lower()

    # Over-optimization — focus keyword stuffed
    if kw and wc > 50:
        cnt = low.count(kw)
        density = cnt / max(1, wc) * 100
        if density > 2.5 or cnt > max(8, wc / 120):
            flags.append("Over-optimized")
            reasons.append(f"keyword '{kw}' lặp {cnt} lần ({density:.1f}%)")

    # Thin / needs review
    if wc and wc < 600:
        flags.append("Needs review")
        reasons.append(f"bài ngắn ({wc} từ)")

    # E-E-A-T / trust weak
    eeat = a.eeat_score or 0
    has_author = any(s in low for s in ["tác giả", "author", "biên tập", "theo "])
    has_source = ("<a " in html.lower() and "http" in html.lower()) or any(
        s in low for s in ["nguồn:", "theo nghiên cứu", "dẫn chứng", "trích"]
    )
    if eeat and eeat < 50:
        flags.append("EEAT weak")
        reasons.append(f"EEAT score thấp ({eeat:.0f})")
    elif (not has_author) and (not has_source) and wc >= 600:
        flags.append("EEAT weak")
        reasons.append("thiếu tác giả / nguồn dẫn chứng")

    if "Over-optimized" in flags and "EEAT weak" in flags:
        flags.insert(0, "High policy risk")
    return flags, reasons


def article_risk(db, workspace_id: int) -> dict:
    """Flag existing articles against ENFORCED content policies (gated — only
    runs when a relevant enforced policy exists). Heuristic, on-demand."""
    from app.models.knowledge import PolicyRule
    from app.models.article import Article

    enforced = db.query(PolicyRule).filter(PolicyRule.status == "enforced").all()
    relevant = [
        p for p in enforced
        if (p.policy_key in _ARTICLE_POLICY_TOPICS)
        or ("article_manager" in (p.affected_modules or []))
        or ("content_engine" in (p.affected_modules or []))
    ]
    if not relevant:
        return {"enabled": False, "active_policies": 0, "flagged": 0, "articles": []}

    arts = (
        db.query(Article)
        .filter(Article.workspace_id == workspace_id)
        .order_by(Article.created_at.desc()).limit(300).all()
    )
    out = []
    for a in arts:
        flags, reasons = _article_flags(a)
        if flags:
            out.append({
                "id": a.id, "title": a.title or "(không tiêu đề)",
                "flags": flags, "reason": "; ".join(reasons),
                "word_count": a.word_count or 0, "status": a.status,
            })
    return {
        "enabled": True,
        "active_policies": len(relevant),
        "policy_titles": [p.title for p in relevant][:5],
        "flagged": len(out),
        "articles": out,
    }


def get_active_guardrails(db) -> dict:
    """For the Policy tab UI: kill-switch state + enforced recommendations grouped
    by module."""
    from app.services.policy_engine_service import MODULE_LABELS
    policies = db.query(PolicyRule).filter(PolicyRule.status == "enforced").all()
    by_module: dict[str, list] = {}
    for p in policies:
        for m, rec in (p.recommendation_by_module or {}).items():
            if rec:
                by_module.setdefault(m, []).append({"policy_id": p.id, "policy_title": p.title, "recommendation": rec})
    return {
        "enabled": is_enabled(db),
        "enforced_count": len(policies),
        "modules": [
            {"module": m, "label": MODULE_LABELS.get(m, m), "count": len(v), "recommendations": v}
            for m, v in sorted(by_module.items(), key=lambda kv: -len(kv[1]))
        ],
    }
