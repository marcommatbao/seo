"""
GenSeo AI — Knowledge Intelligence Service (Slice 1)  ★  DETERMINISTIC
=====================================================================
Ingest Tier-1/2 SEO RSS feeds → classify topics → score importance → store.

NO AI in Slice 1 (cost-controlled, like the rank-intent classifier): tier,
trigger-phrase, freshness, actionability and breadth scoring are all rule-based.
Gemini summarization/impact is gated to Slice 2 for high-importance items only.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone

import httpx

try:
    import feedparser  # 6.0.x present in the image
except Exception:  # pragma: no cover
    feedparser = None

from app.models.database import SessionLocal
from app.models.knowledge import KnowledgeItem, KnowledgeSource

logger = logging.getLogger(__name__)

# Bump when the scoring model changes → the re-score sweep targets older versions.
# v3: cross-source confirmation + conflict keyed off published_at (±48h peer
#     window) instead of discovered_at — historical items all shared one
#     discovered-at day, which over-counted cross-source and inflated critical.
SCORE_VERSION = 3


# ── Seed sources: 3 Tier-1 (canonical) + 2 Tier-2 (strong industry) ──
SEED_SOURCES = [
    {"name": "Google Search Central Blog", "feed_url": "https://developers.google.com/search/blog/feed.xml",
     "site_url": "https://developers.google.com/search/blog", "tier": 1, "source_type": "official", "credibility_score": 100},
    {"name": "Google Search Status Dashboard", "feed_url": "https://status.search.google.com/en/feed.atom",
     "site_url": "https://status.search.google.com", "tier": 1, "source_type": "official", "credibility_score": 100},
    {"name": "Bing Webmaster Blog", "feed_url": "https://blogs.bing.com/webmaster/feed",
     "site_url": "https://blogs.bing.com/webmaster", "tier": 1, "source_type": "official", "credibility_score": 90},
    {"name": "Search Engine Roundtable", "feed_url": "https://www.seroundtable.com/index.rdf",
     "site_url": "https://www.seroundtable.com", "tier": 2, "source_type": "industry", "credibility_score": 75},
    {"name": "Search Engine Journal", "feed_url": "https://www.searchenginejournal.com/feed/",
     "site_url": "https://www.searchenginejournal.com", "tier": 2, "source_type": "industry", "credibility_score": 70},
]


# ── Trigger phrases → (topic, weight). Order/loose-substring is fine for news. ──
_TRIGGERS: list[tuple[str, str, int]] = [
    ("core update", "google_core_update", 30),
    ("spam update", "spam_policy", 28),
    ("spam policy", "spam_policy", 24), ("spam policies", "spam_policy", 24),
    ("manual action", "spam_policy", 22),
    ("ranking update", "ranking_volatility", 22),
    ("search status dashboard", "ranking_volatility", 20),
    ("ranking systems", "ranking_volatility", 16),
    ("scaled content abuse", "scaled_content_abuse", 30),
    ("scaled content", "scaled_content_abuse", 26),
    ("mass-produced", "scaled_content_abuse", 22),
    ("site reputation abuse", "site_reputation", 28),
    ("expired domain abuse", "site_reputation", 26),
    ("parasite seo", "site_reputation", 22),
    ("helpful content", "people_first_content", 24),
    ("people-first", "people_first_content", 22), ("people first", "people_first_content", 22),
    ("e-e-a-t", "eeat", 22), ("eeat", "eeat", 22), ("first-hand", "eeat", 16),
    ("ai-generated content", "ai_generated_content", 24),
    ("ai generated content", "ai_generated_content", 24),
    ("ai overview", "ai_overview", 24), ("ai overviews", "ai_overview", 24),
    ("ai mode", "ai_search_visibility", 20), ("answer engine", "ai_search_visibility", 18),
    ("generative", "ai_search_visibility", 12),
    ("indexing", "indexing", 18), ("deindex", "indexing", 18),
    ("crawling", "crawling", 18), ("crawl budget", "crawling", 16),
    ("link spam", "link_spam", 24), ("unnatural links", "link_spam", 20),
    ("low-value", "content_quality", 18), ("low quality", "content_quality", 16),
    ("unoriginal", "duplicate_unoriginal_content", 20), ("duplicate content", "duplicate_unoriginal_content", 18),
    ("keyword stuffing", "keyword_overoptimization", 22), ("over-optimization", "keyword_overoptimization", 20),
    ("structured data", "schema_or_metadata", 14), ("rich results", "schema_or_metadata", 14),
    ("technical seo", "technical_seo", 12), ("content refresh", "content_refresh", 12),
]

# ── Topic → affected modules ──
_TOPIC_MODULES: dict[str, list[str]] = {
    "google_core_update": ["dashboard", "weekly_summary", "seo_audit"],
    "spam_policy": ["seo_audit", "content_engine", "article_manager"],
    "scaled_content_abuse": ["content_engine", "content_planner", "article_manager", "seo_audit"],
    "site_reputation": ["seo_audit", "backlink_monitor"],
    "people_first_content": ["content_engine", "content_planner", "seo_audit"],
    "eeat": ["content_engine", "seo_audit", "article_manager"],
    "ai_generated_content": ["content_engine", "content_planner", "seo_audit"],
    "ai_overview": ["ai_defense", "geo_monitor", "aio_intelligence"],
    "ai_search_visibility": ["ai_defense", "geo_monitor"],
    "geo_visibility": ["geo_monitor", "ai_defense"],
    "indexing": ["index_manager", "gsc_command"],
    "crawling": ["index_manager", "gsc_command"],
    "technical_seo": ["seo_audit", "index_manager"],
    "link_spam": ["backlink_monitor", "seo_audit"],
    "content_quality": ["content_engine", "seo_audit", "article_manager"],
    "duplicate_unoriginal_content": ["content_engine", "seo_audit"],
    "keyword_overoptimization": ["content_engine", "seo_audit"],
    "schema_or_metadata": ["seo_audit", "content_engine"],
    "content_refresh": ["content_decay", "content_engine"],
    "ranking_volatility": ["dashboard", "rank_tracker", "weekly_summary"],
    "trust_signals": ["content_engine", "seo_audit"],
}

_ACTION_WORDS = ["should", "must", "recommend", "ensure", "avoid", "make sure",
                 "we suggest", "required", "update your", "guidance", "best practice"]
_BREADTH_WORDS = ["core update", "ranking systems", "across the web", "all sites",
                  "site-wide", "sitewide", "every site"]


def classify(text: str) -> tuple[list[str], list[str], bool]:
    """Return (topics, affected_modules, actionable) — deterministic."""
    t = text.lower()
    topics: list[str] = []
    for phrase, topic, _w in _TRIGGERS:
        if phrase in t and topic not in topics:
            topics.append(topic)
    modules: list[str] = []
    for tp in topics:
        for m in _TOPIC_MODULES.get(tp, []):
            if m not in modules:
                modules.append(m)
    actionable = any(w in t for w in _ACTION_WORDS)
    return topics, modules, actionable


# Topics that directly touch GenSeo AI's own surfaces (content/audit/AI search)
# → higher workspace relevance.
_RELEVANCE_TOPICS = {
    "content_quality", "scaled_content_abuse", "duplicate_unoriginal_content",
    "keyword_overoptimization", "eeat", "trust_signals", "people_first_content",
    "ai_generated_content", "ai_search_visibility", "ai_overview", "geo_visibility",
    "indexing", "crawling", "ranking_volatility", "site_reputation", "spam_policy",
    "google_core_update",
}


def _level(total: int) -> str:
    if total >= 85:
        return "critical"
    if total >= 70:
        return "high"
    if total >= 50:
        return "medium"
    if total >= 30:
        return "watchlist"
    return "low"


def _relevance(topics) -> int:
    """Factor 7 — workspace relevance: how directly this touches our content/
    audit/AI-search surfaces (0/4/8/12)."""
    hits = sum(1 for t in (topics or []) if t in _RELEVANCE_TOPICS)
    return min(12, hits * 4)


def score(text: str, tier: int, published_at: datetime | None, actionable: bool, topics=None) -> dict:
    """Importance 0-100 with a transparent 6-factor breakdown (cross_source is the
    7th, added in ingest where DB context is available) — deterministic."""
    t = text.lower()
    authority = {1: 40, 2: 25, 3: 12}.get(tier, 20)
    # trigger capped at 38 (was 45) so a keyword-heavy Tier-2 item can't out-score
    # a Tier-1 official update on trigger phrases alone.
    trigger = min(sum(w for phrase, _tp, w in _TRIGGERS if phrase in t), 38)

    fresh = 0
    if published_at:
        pa = published_at if published_at.tzinfo else published_at.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - pa).days
        fresh = 15 if age <= 7 else 8 if age <= 30 else 3 if age <= 90 else 0

    act = 10 if actionable else 0
    breadth = 10 if any(w in t for w in _BREADTH_WORDS) else 0
    relevance = _relevance(topics)
    total = max(0, min(100, authority + trigger + fresh + act + breadth + relevance))

    return {
        "importance_score": total,
        "level": _level(total),
        "breakdown": {"authority": authority, "trigger": trigger, "freshness": fresh,
                      "actionability": act, "breadth": breadth, "relevance": relevance},
    }


def _topic_peers(db, primary_topic, ref_dt) -> list:
    """Items with the same primary topic PUBLISHED within ±48h of ref_dt.
    Uses published_at (genuine 'sources reporting close together') — NOT
    discovered_at, which is batchy (a whole ingest run shares one timestamp and
    would falsely confirm everything)."""
    from datetime import timedelta
    if not primary_topic or ref_dt is None:
        return []
    if ref_dt.tzinfo is None:
        ref_dt = ref_dt.replace(tzinfo=timezone.utc)
    lo, hi = ref_dt - timedelta(hours=48), ref_dt + timedelta(hours=48)
    try:
        rows = (
            db.query(KnowledgeItem.id, KnowledgeItem.source_id, KnowledgeItem.source_tier,
                     KnowledgeItem.title, KnowledgeItem.summary, KnowledgeItem.source_name,
                     KnowledgeItem.topics)
            .filter(KnowledgeItem.published_at >= lo, KnowledgeItem.published_at <= hi).all()
        )
        return [r for r in rows if primary_topic in (r[6] or [])]
    except Exception:
        return []


def _cross_source_score(db, primary_topic, ref_dt, self_source_id, self_tier) -> int:
    """Factor 6 — cross-source confirmation: distinct sources reporting the same
    primary topic within 48h (by PUBLISH date). Tier-1 + Tier-2 both = strongest.
    Same source reposting does NOT count (deduped by source)."""
    if not primary_topic:
        return 0
    best: dict = {self_source_id: self_tier or 9}
    for _iid, sid, tier, *_rest in _topic_peers(db, primary_topic, ref_dt):
        if sid is None:
            continue
        best[sid] = min(best.get(sid, 9), tier or 9)
    if len(best) < 2:
        return 0
    tiers = set(best.values())
    return 15 if (1 in tiers and 2 in tiers) else 8


# Direction/stance lexicon (lean heuristic, VI+EN). Permissive vs restrictive.
_DIR_POS = [
    "không bị phạt", "được phép", "an toàn", "khuyến khích", "vẫn ổn", "không ảnh hưởng",
    "no penalty", "won't hurt", "will not hurt", "is fine", "are fine", "allowed",
    "encouraged", "supports", "rewarded", "favored", "favored pages", "boost", "helpful",
]
_DIR_NEG = [
    "bị phạt", "vi phạm", "rủi ro", "cảnh báo", "gỡ index", "hạ hạng", "trừng phạt",
    "penalty", "penalized", "penalised", "spam", "abuse", "manual action", "deindex",
    "demote", "demoted", "violation", "crackdown", "avoid", "warning", "hurt", "drop",
    "hit hard", "deranked",
]


def _direction(text: str) -> int:
    """Stance: +1 permissive, -1 restrictive, 0 neutral (margin guards noise)."""
    t = (text or "").lower()
    pos = sum(1 for w in _DIR_POS if w in t)
    neg = sum(1 for w in _DIR_NEG if w in t)
    if pos >= neg + 2:
        return 1
    if neg >= pos + 2:
        return -1
    return 0


def detect_conflict(db, primary_topic, ref_dt, self_dir: int, self_source_id) -> dict:
    """REAL (lean heuristic) — same primary topic PUBLISHED within ±48h but
    OPPOSITE stance across DISTINCT strong sources (≥1 Tier≤2) = conflicting
    signals. Returns {conflict, reason, with_ids, severity}. Conflict items are
    NOT auto-converted to policy candidates (need human review)."""
    none = {"conflict": False, "reason": None, "with_ids": [], "severity": None}
    if not primary_topic or self_dir == 0:
        return none
    try:
        opposite = []  # (id, source_name, tier) of distinct sources with opposite stance
        seen_src = set()
        for iid, sid, tier, title, summ, sname, _tps in _topic_peers(db, primary_topic, ref_dt):
            if sid == self_source_id:
                continue
            d = _direction(f"{title}\n{summ}")
            if d != 0 and d != self_dir and sid not in seen_src:
                seen_src.add(sid)
                opposite.append((iid, sname, tier or 9))
        if not opposite:
            return none
        # need at least one strong source on either side
        strong = any(t <= 2 for _i, _s, t in opposite) or self_dir != 0
        if not strong:
            return none
        names = ", ".join(f"{s} (T{t})" for _i, s, t in opposite[:3])
        sev = "high" if any(t == 1 for _i, _s, t in opposite) else "medium"
        return {
            "conflict": True,
            "reason": f"Tín hiệu trái chiều về '{primary_topic.replace('_', ' ')}': nguồn {names} ngược hướng item này.",
            "with_ids": [i for i, _s, _t in opposite][:8],
            "severity": sev,
        }
    except Exception:
        return none


def _confidence(tier: int) -> str:
    return {1: "high", 2: "medium"}.get(tier, "low")


def _is_alert(total: int, tier: int, cross: int = 0) -> bool:
    # >=85, OR >=70 + Tier-1, OR strong cross-source confirmation (Tier1+Tier2/48h).
    return total >= 85 or (total >= 70 and tier == 1) or cross >= 15


def _clean(html: str, limit: int = 400) -> str:
    txt = re.sub(r"<[^>]+>", " ", html or "")
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt[:limit]


def _normalize_url(u: str) -> str:
    """Canonicalize for dedupe: drop fragment + tracking params (utm_/fbclid/
    gclid) + trailing slash, so the same article isn't ingested twice."""
    from urllib.parse import urlparse, urlunparse, parse_qsl, urlencode
    try:
        p = urlparse((u or "").strip())
        q = [(k, v) for k, v in parse_qsl(p.query)
             if not k.lower().startswith("utm_") and k.lower() not in ("fbclid", "gclid", "ref")]
        path = p.path.rstrip("/") or "/"
        return urlunparse((p.scheme, p.netloc, path, "", urlencode(q), ""))
    except Exception:
        return (u or "").strip()


def _published(entry) -> datetime | None:
    for k in ("published_parsed", "updated_parsed"):
        v = entry.get(k)
        if v:
            try:
                return datetime(*v[:6], tzinfo=timezone.utc)
            except Exception:
                pass
    return None


# ── Source seeding (idempotent) ──
def seed_sources(db) -> int:
    created = 0
    for s in SEED_SOURCES:
        exists = db.query(KnowledgeSource).filter(KnowledgeSource.feed_url == s["feed_url"]).first()
        if not exists:
            db.add(KnowledgeSource(**s))
            created += 1
    if created:
        db.commit()
    return created


# ── Ingest ──
def ingest_all(db=None, max_per_source: int = 25) -> dict:
    """Fetch all active sources, classify+score new items, store. Returns stats."""
    own = db is None
    if own:
        db = SessionLocal()
    stats = {"sources": 0, "fetched": 0, "new": 0, "alerts": 0, "errors": []}
    try:
        seed_sources(db)
        sources = db.query(KnowledgeSource).filter(KnowledgeSource.is_active == True).all()  # noqa: E712
        for src in sources:
            stats["sources"] += 1
            try:
                resp = httpx.get(src.feed_url, timeout=12,
                                 headers={"User-Agent": "GenSeoBot/1.0 (+seo.mk.dev.matbao.ai)"},
                                 follow_redirects=True)
                if resp.status_code != 200 or feedparser is None:
                    stats["errors"].append(f"{src.name}: HTTP {resp.status_code}")
                    continue
                feed = feedparser.parse(resp.content)
                for entry in feed.entries[:max_per_source]:
                    stats["fetched"] += 1
                    link = _normalize_url(entry.get("link") or "")
                    title = (entry.get("title") or "").strip()
                    if not link or not title:
                        continue
                    if db.query(KnowledgeItem).filter(KnowledgeItem.canonical_url == link).first():
                        continue  # dedupe (normalized URL)
                    summary = _clean(entry.get("summary") or entry.get("description") or "")
                    pub = _published(entry)
                    blob = f"{title}\n{summary}"
                    topics, modules, actionable = classify(blob)
                    sc = score(blob, src.tier, pub, actionable, topics)
                    # Factor 6 — cross-source confirmation (needs DB context).
                    primary = topics[0] if topics else None
                    ref_dt = pub or datetime.now(timezone.utc)  # publish-date basis
                    cross = _cross_source_score(db, primary, ref_dt, src.id, src.tier)
                    total = min(100, sc["importance_score"] + cross)
                    sc["breakdown"]["cross_source"] = cross
                    sc["breakdown"]["score_version"] = SCORE_VERSION
                    # Real conflict detection — opposite stance, same topic, ±48h publish.
                    self_dir = _direction(blob)
                    cf = detect_conflict(db, primary, ref_dt, self_dir, src.id)
                    sc["breakdown"]["conflict"] = cf["conflict"]
                    if cf["conflict"]:
                        sc["breakdown"]["conflict_reason"] = cf["reason"]
                        sc["breakdown"]["conflict_with"] = cf["with_ids"]
                        sc["breakdown"]["conflict_severity"] = cf["severity"]
                    level = _level(total)
                    # Conflict items never auto-alert (need human review).
                    alert = _is_alert(total, src.tier, cross) and not cf["conflict"]
                    item = KnowledgeItem(
                        source_id=src.id, source_name=src.name, source_tier=src.tier,
                        title=title[:1000], canonical_url=link[:1000], summary=summary,
                        published_at=pub, topics=topics, affected_modules=modules,
                        actionable=actionable, importance_score=total,
                        score_breakdown=sc["breakdown"], level=level,
                        confidence=_confidence(src.tier),
                        status="alerted" if alert else ("feed" if total >= 50 else "watch"),
                        is_alert=alert,
                    )
                    db.add(item)
                    stats["new"] += 1
                    if alert:
                        stats["alerts"] += 1
                src.last_fetched_at = datetime.now(timezone.utc)
                db.commit()
            except Exception as e:
                db.rollback()
                stats["errors"].append(f"{src.name}: {str(e)[:120]}")
                logger.warning("knowledge ingest failed for %s: %s", src.name, e)
        logger.info("Knowledge ingest: %s", stats)
        return stats
    finally:
        if own:
            db.close()


# ── Re-score sweep (historical items → same 7-factor model) ──
def rescore_all(db=None, force: bool = False) -> dict:
    """Recompute the 7-factor score + conflict for EXISTING items so old and new
    items share one standard. Idempotent: skips items already at SCORE_VERSION
    (unless force). Logs old→new; flags large deltas for manual review."""
    own = db is None
    if own:
        db = SessionLocal()
    stats = {"total": 0, "rescored": 0, "status_changed": 0, "unchanged": 0,
             "conflicts": 0, "skipped": 0, "manual_review": []}
    try:
        for it in db.query(KnowledgeItem).all():
            stats["total"] += 1
            bd = it.score_breakdown or {}
            if not force and bd.get("score_version") == SCORE_VERSION:
                stats["skipped"] += 1
                continue
            blob = f"{it.title}\n{it.summary or ''}"
            topics = it.topics or []
            primary = topics[0] if topics else None
            sc = score(blob, it.source_tier or 2, it.published_at, bool(it.actionable), topics)

            ref_dt = it.published_at or it.discovered_at or datetime.now(timezone.utc)
            cross = _cross_source_score(db, primary, ref_dt, it.source_id, it.source_tier or 2)
            new_total = min(100, sc["importance_score"] + cross)
            cf = detect_conflict(db, primary, ref_dt, _direction(blob), it.source_id)

            old_total, old_level = it.importance_score or 0, it.level
            nb = sc["breakdown"]
            nb["cross_source"] = cross
            nb["score_version"] = SCORE_VERSION
            nb["rescored_at"] = str(datetime.now(timezone.utc))
            nb["rescored_by"] = "system"
            nb["conflict"] = cf["conflict"]
            if cf["conflict"]:
                nb["conflict_reason"] = cf["reason"]
                nb["conflict_with"] = cf["with_ids"]
                nb["conflict_severity"] = cf["severity"]
                stats["conflicts"] += 1
            alert = _is_alert(new_total, it.source_tier or 2, cross) and not cf["conflict"]

            it.importance_score = new_total
            it.score_breakdown = nb
            it.level = _level(new_total)
            it.is_alert = alert
            it.status = "alerted" if alert else ("feed" if new_total >= 50 else "watch")
            stats["rescored"] += 1
            if it.level != old_level:
                stats["status_changed"] += 1
            else:
                stats["unchanged"] += 1
            if abs(new_total - old_total) >= 25:
                stats["manual_review"].append(
                    {"id": it.id, "title": (it.title or "")[:60], "old": old_total, "new": new_total})
        db.commit()
        out = {**stats, "manual_review_count": len(stats["manual_review"])}
        logger.info("rescore sweep: rescored=%d status_changed=%d conflicts=%d review=%d skipped=%d",
                    stats["rescored"], stats["status_changed"], stats["conflicts"],
                    len(stats["manual_review"]), stats["skipped"])
        return out
    except Exception as e:
        db.rollback()
        logger.error("rescore_all failed: %s", e)
        return {**stats, "error": str(e)[:160]}
    finally:
        if own:
            db.close()
