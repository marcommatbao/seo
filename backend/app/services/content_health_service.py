"""
GenSeo AI — Content Health Service
==================================
A THIN aggregation VIEW over data we already store — it does NOT introduce a
parallel scoring pipeline. Health = a weighted blend of:
  - rank        (tracked_keywords.current_position via article_keywords link)
  - traffic     (content_decay.clicks_trend_pct — already computed from GSC)
  - decay       (content_decay.decay_score — already 0-100)
  - freshness   (article.updated_at / published_at age)

Design constraints (deliberate, to avoid heavy impact):
  * DB reads only — NO external API, NO Gemini in the compute path.
  * Workspace summary BULK-loads decay + keyword maps once, then computes in
    Python (no N+1), and is BOUNDED by a max article count (paginated callers
    pass their own slice). Never an unbounded all-articles synchronous scan.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

HEALTH_WEIGHTS = {
    "rank_score": 0.35,
    "traffic_trend": 0.30,
    "decay_score": 0.20,
    "freshness_score": 0.15,
}

# Cap for the workspace summary so it can never become an unbounded scan.
MAX_SUMMARY_ARTICLES = 300


# ── component scorers ────────────────────────────────────────────────────
def _rank_score(position: int | None) -> float:
    if not position or position <= 0:
        return 0.0
    if position <= 3:
        return 100.0
    if position <= 10:
        return 70.0
    if position <= 20:
        return 40.0
    return 10.0


def _traffic_score(clicks_trend_pct: float | None, has_decay_row: bool) -> float:
    # content_decay only stores DECAYING pages, so absence of a row = not
    # decaying → treat as stable (neutral-high) rather than unknown.
    if not has_decay_row or clicks_trend_pct is None:
        return 85.0
    if clicks_trend_pct > 10:
        return 100.0
    if clicks_trend_pct >= -10:
        return 70.0
    if clicks_trend_pct >= -30:
        return 40.0
    return 10.0


def _decay_component(decay_score: float | None) -> float:
    # decay_score: 0 (healthy) .. 100 (worst). Invert to a health component.
    if decay_score is None:
        return 100.0
    return max(0.0, 100.0 - float(decay_score))


def _freshness_score(updated_at, published_at) -> float:
    ref = updated_at or published_at
    if not ref:
        return 50.0
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    days = (datetime.now(timezone.utc) - ref).days
    if days < 90:
        return 100.0
    if days < 180:
        return 70.0
    if days < 365:
        return 40.0
    return 20.0


def _status_and_action(score: float) -> tuple[str, str]:
    if score >= 75:
        return "healthy", "none"
    if score >= 50:
        return "declining", "optimize"
    if score >= 25:
        return "at_risk", "refresh"
    return "critical", "rewrite"


def _norm_url(u: str | None) -> str:
    if not u:
        return ""
    return u.replace("https://", "").replace("http://", "").rstrip("/").lower()


# ── single article (used by detail endpoint) ─────────────────────────────
def calculate_article_health(article, db: Session) -> dict:
    from app.models.article_keyword import ArticleKeyword
    from app.models.rank_tracker import TrackedKeyword
    from app.models.content_decay import ContentDecay

    # keyword + rank: prefer the explicit link, else fall back to string-match.
    position, primary_keyword = None, (article.primary_keyword or article.focus_keyword or None)
    link = (
        db.query(ArticleKeyword)
        .filter(ArticleKeyword.article_id == article.id)
        .order_by(ArticleKeyword.is_primary.desc())
        .first()
    )
    tk = None
    if link:
        tk = db.query(TrackedKeyword).filter(TrackedKeyword.id == link.keyword_id).first()
    if tk is None and primary_keyword:
        tk = (
            db.query(TrackedKeyword)
            .filter(
                TrackedKeyword.workspace_id == article.workspace_id,
                TrackedKeyword.keyword == primary_keyword,
            )
            .first()
        )
    if tk:
        position = tk.current_position
        primary_keyword = tk.keyword

    # decay row by URL (unresolved only).
    decay = None
    if article.wp_post_url:
        target = _norm_url(article.wp_post_url)
        rows = (
            db.query(ContentDecay)
            .filter(
                ContentDecay.workspace_id == article.workspace_id,
                ContentDecay.is_resolved == False,  # noqa: E712
            )
            .all()
        )
        decay = next((r for r in rows if _norm_url(r.page_url) == target), None)

    return _assemble(article, position, primary_keyword, decay)


def _assemble(article, position, primary_keyword, decay) -> dict:
    rank_s = _rank_score(position)
    traffic_s = _traffic_score(getattr(decay, "clicks_trend_pct", None), decay is not None)
    decay_s = _decay_component(getattr(decay, "decay_score", None))
    fresh_s = _freshness_score(getattr(article, "updated_at", None), getattr(article, "published_at", None))

    health = round(
        rank_s * HEALTH_WEIGHTS["rank_score"]
        + traffic_s * HEALTH_WEIGHTS["traffic_trend"]
        + decay_s * HEALTH_WEIGHTS["decay_score"]
        + fresh_s * HEALTH_WEIGHTS["freshness_score"],
        1,
    )
    status, action = _status_and_action(health)
    return {
        "article_id": article.id,
        "title": article.title,
        "url": article.wp_post_url,
        "health_score": health,
        "status": status,
        "recommended_action": action,
        "primary_keyword": primary_keyword,
        "primary_keyword_rank": position,
        "components": {
            "rank_score": rank_s,
            "traffic_trend": traffic_s,
            "decay_score": decay_s,
            "freshness_score": fresh_s,
        },
        "decay_severity": getattr(decay, "severity", None),
        "updated_at": article.updated_at.isoformat() if getattr(article, "updated_at", None) else None,
    }


# ── workspace summary (bulk, bounded, no N+1) ────────────────────────────
def compute_workspace_health(workspace_id: int, db: Session, limit: int = MAX_SUMMARY_ARTICLES) -> list[dict]:
    """Compute health for up to `limit` most-recent published articles. Bulk
    loads decay + keyword maps once; pure-Python per-article scoring."""
    from app.models.article import Article
    from app.models.article_keyword import ArticleKeyword
    from app.models.rank_tracker import TrackedKeyword
    from app.models.content_decay import ContentDecay

    limit = min(limit, MAX_SUMMARY_ARTICLES)
    articles = (
        db.query(Article)
        .filter(Article.workspace_id == workspace_id, Article.status == "published")
        .order_by(Article.published_at.desc().nullslast())
        .limit(limit)
        .all()
    )
    if not articles:
        return []

    # Bulk maps (one query each).
    links = db.query(ArticleKeyword).filter(ArticleKeyword.workspace_id == workspace_id).all()
    link_by_article = {}
    for lk in links:
        # keep the primary link if multiple
        if lk.article_id not in link_by_article or lk.is_primary:
            link_by_article[lk.article_id] = lk.keyword_id

    tks = db.query(TrackedKeyword).filter(TrackedKeyword.workspace_id == workspace_id).all()
    tk_by_id = {t.id: t for t in tks}
    tk_by_kw = {t.keyword: t for t in tks}

    decay_rows = (
        db.query(ContentDecay)
        .filter(ContentDecay.workspace_id == workspace_id, ContentDecay.is_resolved == False)  # noqa: E712
        .all()
    )
    decay_by_url = {_norm_url(r.page_url): r for r in decay_rows}

    results = []
    for a in articles:
        tk = None
        kid = link_by_article.get(a.id)
        if kid is not None:
            tk = tk_by_id.get(kid)
        if tk is None and (a.primary_keyword or a.focus_keyword):
            tk = tk_by_kw.get(a.primary_keyword) or tk_by_kw.get(a.focus_keyword)
        position = tk.current_position if tk else None
        primary_keyword = tk.keyword if tk else (a.primary_keyword or a.focus_keyword or None)
        decay = decay_by_url.get(_norm_url(a.wp_post_url)) if a.wp_post_url else None
        results.append(_assemble(a, position, primary_keyword, decay))
    return results
