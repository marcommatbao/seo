"""
GenSeo AI — Content Policy Engine (Slice 2)  ★
==============================================
Turn high-importance knowledge items into POLICY CANDIDATES with a human
approval lifecycle (advisory → recommended → enforced → archived).

Cost-controlled: AI (Gemini) is used ONLY to draft the policy text for items
scoring ≥70, deduped by topic, capped per run, thinking_budget=0. Everything
else (lifecycle, grouping, impact) is plain Python. NOTHING auto-enforces —
enforcement requires an admin approval. Slice 3 wires enforced policies into
module guardrails.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone

from app.models.database import SessionLocal
from app.models.knowledge import KnowledgeItem, PolicyRule, PolicyApproval

logger = logging.getLogger(__name__)

GEN_THRESHOLD = 70          # only items >= this become policy candidates
MAX_NEW_PER_RUN = 5         # cap AI-drafted new policies per run (cost guard)

# Module key → human label (shared with frontend chips)
MODULE_LABELS = {
    "content_engine": "Content Engine", "seo_audit": "SEO Audit",
    "article_manager": "Article Manager", "content_planner": "Content Planner",
    "ai_defense": "AI Defense", "geo_monitor": "GEO Monitor",
    "aio_intelligence": "AIO Intelligence", "index_manager": "Index Manager",
    "gsc_command": "GSC Command", "backlink_monitor": "Backlink Monitor",
    "weekly_summary": "Weekly Summary", "dashboard": "Dashboard",
    "rank_tracker": "Rank Tracker", "content_decay": "Content Decay",
}


def _log(db, policy_id, action, from_status, to_status, user, notes=None):
    db.add(PolicyApproval(
        policy_rule_id=policy_id, action=action,
        from_status=from_status, to_status=to_status,
        reviewer_user_id=getattr(user, "id", None),
        reviewer_email=getattr(user, "email", None),
        notes=notes,
    ))


# ── AI drafting (gated) ────────────────────────────────────────────────

def _draft_policy_ai(item: KnowledgeItem) -> dict:
    """One Gemini call (thinking off) → policy text. Falls back to a
    deterministic draft if AI unavailable/fails (no hard dependency)."""
    modules = item.affected_modules or []
    fallback = {
        "summary": (item.summary or item.title)[:300],
        "why_it_matters": f"Nguồn {item.source_name} (Tier {item.source_tier}) báo thay đổi liên quan {', '.join(item.topics or []) or 'SEO'}.",
        "risk_if_ignored": "Nội dung/audit có thể lệch chuẩn mới của Google/AI Search.",
        "recommendation_by_module": {m: f"Rà soát lại theo cập nhật: {item.title[:80]}" for m in modules},
    }
    try:
        from app.core.gemini import get_gemini_model
        model = get_gemini_model(json_mode=True, max_output_tokens=1500, temperature=0.3)
        mod_list = ", ".join(modules) or "content_engine, seo_audit"
        prompt = f"""Bạn là SEO Policy Lead. Từ tin tức SEO/Google/AI bên dưới, soạn 1 POLICY ngắn gọn, hành động được (tiếng Việt).

TIN:
- Tiêu đề: {item.title}
- Nguồn: {item.source_name} (Tier {item.source_tier})
- Chủ đề: {', '.join(item.topics or [])}
- Tóm tắt: {item.summary or ''}
- Module bị ảnh hưởng: {mod_list}

Trả về CHỈ JSON:
{{
  "summary": "1-2 câu: policy này yêu cầu gì",
  "why_it_matters": "1-2 câu vì sao quan trọng",
  "risk_if_ignored": "1 câu rủi ro nếu bỏ qua",
  "recommendation_by_module": {{ "<module>": "hành động cụ thể cho module đó" }}
}}
Chỉ đưa recommendation cho đúng các module: {mod_list}."""
        resp = model.generate_content(prompt)
        raw = (resp.text or "").strip()
        raw = re.sub(r"^```json\s*|\s*```$", "", raw)
        data = json.loads(raw)
        # keep only known modules
        rec = {k: v for k, v in (data.get("recommendation_by_module") or {}).items() if k in MODULE_LABELS}
        return {
            "summary": data.get("summary") or fallback["summary"],
            "why_it_matters": data.get("why_it_matters") or fallback["why_it_matters"],
            "risk_if_ignored": data.get("risk_if_ignored") or fallback["risk_if_ignored"],
            "recommendation_by_module": rec or fallback["recommendation_by_module"],
        }
    except Exception as e:
        logger.warning("policy AI draft failed (%s) → fallback", e)
        return fallback


# ── Candidate generation ───────────────────────────────────────────────

def generate_candidates(db=None) -> dict:
    """Create policy candidates from high-importance items. Dedupe by topic
    (attach new evidence to an existing open policy) + skip already-covered
    items. Caps AI-drafted NEW policies per run. Returns stats."""
    own = db is None
    if own:
        db = SessionLocal()
    stats = {"new_policies": 0, "linked": 0, "scanned": 0}
    try:
        open_policies = db.query(PolicyRule).filter(PolicyRule.status != "archived").all()
        by_key = {p.policy_key: p for p in open_policies if p.policy_key}
        covered = set()
        for p in open_policies:
            covered.update(p.source_item_ids or [])

        items = (
            db.query(KnowledgeItem)
            .filter(KnowledgeItem.importance_score >= GEN_THRESHOLD)
            .order_by(KnowledgeItem.importance_score.desc(), KnowledgeItem.discovered_at.desc())
            .limit(60).all()
        )
        new_count = 0
        for it in items:
            stats["scanned"] += 1
            if it.id in covered:
                continue
            # Conflicting signals → NEVER auto-create a policy; needs human review.
            if (it.score_breakdown or {}).get("conflict"):
                stats["on_hold"] = stats.get("on_hold", 0) + 1
                continue
            key = (it.topics or ["general"])[0]
            existing = by_key.get(key)
            if existing:
                # attach as new supporting evidence to the open policy
                ids = list(existing.source_item_ids or [])
                ids.append(it.id)
                existing.source_item_ids = ids
                tiers = list(existing.source_tiers or [])
                if it.source_tier not in tiers:
                    tiers.append(it.source_tier)
                existing.source_tiers = tiers
                existing.importance_score = max(existing.importance_score or 0, it.importance_score)
                covered.add(it.id)
                stats["linked"] += 1
                continue
            if new_count >= MAX_NEW_PER_RUN:
                continue  # cost cap — remaining high items wait for next run
            draft = _draft_policy_ai(it)
            policy = PolicyRule(
                policy_key=key,
                title=it.title[:500],
                summary=draft["summary"],
                why_it_matters=draft["why_it_matters"],
                risk_if_ignored=draft["risk_if_ignored"],
                severity=it.level if it.level in ("low", "medium", "high", "critical") else "medium",
                confidence_level=it.confidence,
                importance_score=it.importance_score,
                status="recommended",           # awaiting approval — never auto-enforced
                version=1,
                affected_modules=it.affected_modules or [],
                recommendation_by_module=draft["recommendation_by_module"],
                source_item_ids=[it.id],
                source_tiers=[it.source_tier],
                created_by_email="system",
            )
            db.add(policy)
            db.flush()
            _log(db, policy.id, "created", None, "recommended", None, "Auto-generated from knowledge item")
            by_key[key] = policy
            covered.add(it.id)
            new_count += 1
            stats["new_policies"] += 1
        db.commit()
        logger.info("policy candidates: %s", stats)
        return stats
    except Exception as e:
        db.rollback()
        logger.error("generate_candidates failed: %s", e)
        return {**stats, "error": str(e)[:120]}
    finally:
        if own:
            db.close()


# ── Lifecycle transitions ──────────────────────────────────────────────

_TRANSITIONS = {
    "approve": ("enforced", {"recommended", "advisory"}),
    "request_changes": ("recommended", {"recommended", "enforced", "advisory"}),
    "archive": ("archived", {"recommended", "enforced", "advisory", "archived"}),
    "rollback": ("recommended", {"enforced"}),
    "deactivate": ("advisory", {"enforced"}),
}


def transition(db, policy_id: int, action: str, user, notes: str | None = None) -> dict:
    policy = db.query(PolicyRule).filter(PolicyRule.id == policy_id).first()
    if not policy:
        return {"error": "not_found"}
    if action not in _TRANSITIONS:
        return {"error": "bad_action"}
    to_status, allowed_from = _TRANSITIONS[action]
    if policy.status not in allowed_from:
        return {"error": f"cannot {action} from {policy.status}"}

    from_status = policy.status
    now = datetime.now(timezone.utc)
    policy.status = to_status
    if action == "approve":
        policy.approved_by = getattr(user, "id", None)
        policy.approved_by_email = getattr(user, "email", None)
        policy.approved_at = now
        policy.activated_at = now
    elif action == "request_changes":
        policy.version = (policy.version or 1) + 1
    elif action == "archive":
        policy.archived_at = now
    elif action in ("rollback", "deactivate"):
        policy.activated_at = None

    _log(db, policy.id, action, from_status, to_status, user, notes)
    db.commit()
    db.refresh(policy)
    return {"success": True, "policy": policy.to_dict()}


# ── Reads ──────────────────────────────────────────────────────────────

def list_policies(db, status: str | None = None, module: str | None = None) -> list[dict]:
    q = db.query(PolicyRule)
    if status:
        q = q.filter(PolicyRule.status == status)
    rows = q.order_by(PolicyRule.importance_score.desc(), PolicyRule.created_at.desc()).all()
    out = []
    for p in rows:
        if module and module not in (p.affected_modules or []):
            continue
        out.append(p.to_dict())
    return out


def policy_detail(db, policy_id: int) -> dict | None:
    p = db.query(PolicyRule).filter(PolicyRule.id == policy_id).first()
    if not p:
        return None
    d = p.to_dict(with_sources=True)
    src = (
        db.query(KnowledgeItem)
        .filter(KnowledgeItem.id.in_(p.source_item_ids or [0]))
        .all()
    )
    d["sources"] = [{
        "id": s.id, "title": s.title, "source_name": s.source_name,
        "source_tier": s.source_tier, "canonical_url": s.canonical_url,
        "importance_score": s.importance_score,
    } for s in src]
    history = (
        db.query(PolicyApproval)
        .filter(PolicyApproval.policy_rule_id == policy_id)
        .order_by(PolicyApproval.created_at).all()
    )
    d["approval_history"] = [h.to_dict() for h in history]
    return d


def impact_by_module(db, days_min_importance: int = 50) -> dict:
    """Group recent meaningful knowledge items by affected module (Impact tab).
    Also flags which items already have a policy."""
    items = (
        db.query(KnowledgeItem)
        .filter(KnowledgeItem.importance_score >= days_min_importance)
        .order_by(KnowledgeItem.importance_score.desc())
        .limit(120).all()
    )
    policies = db.query(PolicyRule).filter(PolicyRule.status != "archived").all()
    item_to_policy = {}
    for p in policies:
        for iid in (p.source_item_ids or []):
            item_to_policy[iid] = {"id": p.id, "status": p.status, "title": p.title}

    groups: dict[str, list] = {}
    for it in items:
        for m in (it.affected_modules or []):
            groups.setdefault(m, []).append({
                "id": it.id, "title": it.title, "source_name": it.source_name,
                "source_tier": it.source_tier, "level": it.level,
                "importance_score": it.importance_score, "topics": it.topics or [],
                "policy": item_to_policy.get(it.id),
            })
    return {
        "modules": [
            {"module": m, "label": MODULE_LABELS.get(m, m), "count": len(v), "items": v[:20]}
            for m, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))
        ]
    }
