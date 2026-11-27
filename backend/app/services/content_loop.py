"""
GenSeo AI — Content loop wiring
===============================
Closes Publish → Track: when an article is published, ensure its primary
keyword is tracked and an ArticleKeyword link exists. Idempotent and fully
NON-BLOCKING — any failure here must never break the publish flow.
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def link_published_article(db: Session, article) -> bool:
    """
    Find-or-create a TrackedKeyword for the article's primary keyword and link
    it via ArticleKeyword(is_primary=True). Returns True if a link now exists.
    Never raises — logs and returns False on any problem.
    """
    from app.models.rank_tracker import TrackedKeyword
    from app.models.article_keyword import ArticleKeyword
    from app.models.workspace import Workspace

    try:
        keyword = (article.primary_keyword or article.focus_keyword or "").strip()
        if not keyword:
            return False
        workspace_id = article.workspace_id

        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        site = (ws.site_url if ws else None) or None

        # Find-or-create the tracked keyword (mirror rank_tracker.add_keywords).
        tk = (
            db.query(TrackedKeyword)
            .filter(
                TrackedKeyword.workspace_id == workspace_id,
                TrackedKeyword.keyword == keyword,
            )
            .first()
        )
        if not tk:
            # SaaS Phase 4: từ khoá tự theo dõi khi đăng bài cũng tính vào hạn mức gói
            from app.services.plan_limits import account_room
            if account_room(db, workspace_id, "tracked_keywords") == 0:
                logger.info("[ContentLoop] bỏ qua theo dõi '%s' (ws=%s): hết hạn mức từ khoá của gói",
                            keyword, workspace_id)
                return False
            try:
                from app.utils.keyword_intent import classify_intent
                intent = classify_intent(keyword)
            except Exception:
                intent = None
            tk = TrackedKeyword(
                workspace_id=workspace_id, keyword=keyword, site=site,
                device="desktop", search_location="Vietnam", is_active=True,
                search_intent=intent,
            )
            db.add(tk)
            db.flush()  # get tk.id
            logger.info("[ContentLoop] tracked new keyword '%s' (ws=%s) from publish", keyword, workspace_id)

        # Create the link if absent (unique on article_id+keyword_id).
        existing = (
            db.query(ArticleKeyword)
            .filter(
                ArticleKeyword.article_id == article.id,
                ArticleKeyword.keyword_id == tk.id,
            )
            .first()
        )
        if not existing:
            db.add(ArticleKeyword(
                article_id=article.id, keyword_id=tk.id,
                workspace_id=workspace_id, is_primary=True,
            ))
            logger.info("[ContentLoop] linked article %s ↔ keyword %s", article.id, tk.id)
        db.commit()  # call AFTER publish is already committed → safe to commit/rollback here
        return True
    except Exception as exc:
        logger.warning("[ContentLoop] link_published_article failed (non-blocking): %s", exc)
        try:
            db.rollback()
        except Exception:
            pass
        return False
