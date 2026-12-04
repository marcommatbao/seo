"""
GenSeo AI — Auto-Publishing Engine  ★  v7.1
===============================================
Publishes approved calendar entries to WordPress or Next.js sites
on schedule. Dispatches based on workspace.platform_type.
Handles retry, index submission, and Telegram notifications.
"""

from __future__ import annotations
from app.services.publication_permission import (
    PublicationHeld, HOLD_REASON, publication_check, require_publication_check,
)

import base64
import json
import logging
from datetime import datetime, timezone
from typing import Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════

def _slugify(text: str) -> str:
    """Tạo slug đơn giản từ tiêu đề bài viết."""
    import re
    import unicodedata
    # Normalize unicode (tiếng Việt → ASCII)
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    text = re.sub(r"[\s-]+", "-", text).strip("-")
    return text[:100] or "bai-viet"


# ══════════════════════════════════════════════════════════════════════
#  Publish Post to WordPress
# ══════════════════════════════════════════════════════════════════════

async def publish_post_to_wordpress(
    site_url: str,
    username: str,
    app_password: str,
    seo_plugin: str,
    title: str,
    content_html: str,
    meta_title: Optional[str] = None,
    meta_description: Optional[str] = None,
    focus_keyword: Optional[str] = None,
    schema_jsonld: Optional[str] = None,
    featured_media_id: Optional[int] = None,
    categories: Optional[list[int]] = None,
    tags: Optional[list[int]] = None,
    scheduled_date: Optional[datetime] = None,
    status: str = "publish",
    publication_check=None,
) -> dict:
    """
    Publish a new post to WordPress via REST API.
    
    Returns:
        {"success": True, "post_id": int, "post_url": str}
        or {"success": False, "error": str}
    """
    require_publication_check(publication_check)
    api_base = f"{site_url.rstrip('/')}/wp-json/wp/v2"
    creds = base64.b64encode(f"{username}:{app_password}".encode()).decode()
    headers = {
        "Authorization": f"Basic {creds}",
        "Content-Type": "application/json",
    }

    # Build post body
    body: dict = {
        "title": title,
        "content": content_html,
        "status": status,
    }

    if scheduled_date and status == "future":
        body["date"] = scheduled_date.isoformat()
    
    if featured_media_id:
        body["featured_media"] = featured_media_id
    if categories:
        body["categories"] = categories
    if tags:
        body["tags"] = tags

    # SEO Plugin meta
    meta: dict = {}
    if seo_plugin == "rankmath":
        if meta_title:
            meta["rank_math_title"] = meta_title
        if meta_description:
            meta["rank_math_description"] = meta_description
        if focus_keyword:
            meta["rank_math_focus_keyword"] = focus_keyword
        if schema_jsonld:
            meta["rank_math_schema"] = schema_jsonld
    elif seo_plugin == "yoast":
        if meta_title:
            meta["_yoast_wpseo_title"] = meta_title
        if meta_description:
            meta["_yoast_wpseo_metadesc"] = meta_description
        if focus_keyword:
            meta["_yoast_wpseo_focuskw"] = focus_keyword

    if meta:
        body["meta"] = meta

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            require_publication_check(publication_check)
            resp = await client.post(
                f"{api_base}/posts",
                json=body,
                headers=headers,
            )
            if resp.status_code in (200, 201):
                post = resp.json()
                return {
                    "success": True,
                    "post_id": post.get("id"),
                    "post_url": post.get("link", ""),
                    "published_at": datetime.now(timezone.utc).isoformat(),
                }
            else:
                error_text = resp.text[:300]
                logger.error("WP publish error: %s %s", resp.status_code, error_text)
                return {"success": False, "error": f"HTTP {resp.status_code}: {error_text}"}
    except httpx.ConnectError:
        return {"success": False, "error": "Không thể kết nối WordPress"}
    except PublicationHeld:
        raise
    except Exception as e:
        logger.error("Publish failed: %s", e)
        return {"success": False, "error": str(e)}


# ══════════════════════════════════════════════════════════════════════
#  Publish Queue Processor
# ══════════════════════════════════════════════════════════════════════

async def process_publish_queue(db_session) -> dict:
    """
    Check for approved entries whose scheduled_date <= now().
    Publish them and trigger post-publish chain.
    Called periodically (every 5 minutes).
    
    Returns stats: {processed, published, failed}
    """
    from app.models.calendar import CalendarEntry, PublishLog
    from app.models.workspace import Workspace

    now = datetime.now(timezone.utc)

    # Record a controlled hold without claiming/draining due entries. Exclude
    # held workspaces BEFORE the batch limit so they cannot starve allowed sites.
    from sqlalchemy import select
    allowed = select(Workspace.id).where(Workspace.is_active.is_(True), Workspace.publishing_enabled.is_(True))
    held = db_session.query(CalendarEntry).filter(
        CalendarEntry.status == "approved", CalendarEntry.scheduled_date <= now,
        CalendarEntry.content_html.isnot(None), ~CalendarEntry.workspace_id.in_(allowed),
    ).update({CalendarEntry.error_message: HOLD_REASON}, synchronize_session=False)
    db_session.commit()

    # Get entries ready to publish
    entries = (
        db_session.query(CalendarEntry)
        .filter(
            CalendarEntry.status == "approved",
            CalendarEntry.workspace_id.in_(allowed),
            CalendarEntry.scheduled_date <= now,
            CalendarEntry.content_html.isnot(None),
        )
        .order_by(CalendarEntry.scheduled_date)
        .limit(10)  # Process max 10 per cycle
        .all()
    )

    stats = {"processed": 0, "published": 0, "failed": 0, "held": held}

    for entry in entries:
        check = publication_check(db_session, entry.workspace_id)
        try:
            check()
        except PublicationHeld:
            entry.error_message = HOLD_REASON
            db_session.commit()
            stats["held"] = stats.get("held", 0) + 1
            continue
        stats["processed"] += 1
        entry.status = "publishing"
        db_session.commit()

        # Get workspace
        ws = db_session.query(Workspace).filter(Workspace.id == entry.workspace_id).first()
        if not ws:
            entry.status = "error"
            entry.error_message = "Workspace không tồn tại"
            db_session.commit()
            stats["failed"] += 1
            continue

        platform = getattr(ws, "platform_type", "wordpress") or "wordpress"

        # Validate credentials per platform
        if platform == "nextjs":
            if not ws.nextjs_api_url or not ws.nextjs_api_key:
                entry.status = "error"
                entry.error_message = "Next.js API URL và API Key chưa được cấu hình"
                db_session.commit()
                stats["failed"] += 1
                continue
        elif platform == "matbao_news":
            if not getattr(ws, "news_api_key", None):
                entry.status = "error"
                entry.error_message = "News API key chưa được cấu hình (liên hệ dev matbao.net khi go-live)"
                db_session.commit()
                stats["failed"] += 1
                continue
        elif platform == "cms_headless":
            if not ws.nextjs_api_url or not getattr(ws, "cms_username", None) \
                    or not getattr(ws, "cms_password", None):
                entry.status = "error"
                entry.error_message = (
                    "CMS chưa được cấu hình đầy đủ (cần API URL + email/mật khẩu tài khoản đăng bài)"
                )
                db_session.commit()
                stats["failed"] += 1
                continue
        else:
            if not ws.wp_username or not ws.wp_app_password:
                entry.status = "error"
                entry.error_message = "WordPress credentials không được cấu hình"
                db_session.commit()
                stats["failed"] += 1
                continue

        try:
            # Dispatch publish based on platform
            if platform == "nextjs":
                from app.services.nextjs_publisher_service import publish_post_to_nextjs
                # Build slug from title if not available
                slug = getattr(entry, "slug", None) or _slugify(entry.title)
                result = await publish_post_to_nextjs(
                    api_url=ws.nextjs_api_url,
                    api_key=ws.nextjs_api_key,
                    title=entry.title,
                    content_html=entry.content_html or "",
                    slug=slug,
                    meta_title=entry.meta_title,
                    meta_description=entry.meta_description,
                    focus_keyword=entry.focus_keyword,
                    featured_image_url=getattr(entry, "featured_image_url", None),
                    status="publish",
                    # Next.js has no SEO plugin → send full schema; the site must
                    # render it as <script type="application/ld+json"> itself.
                    schema_json=getattr(entry, "schema_jsonld", None),
                    # Stable cross-system id (prefer the linked article UUID).
                    external_id=str(getattr(entry, "article_id", None) or entry.id),
                    publication_check=check,
                )
            elif platform == "cms_headless":
                from app.services.cms_headless_service import publish_to_cms
                _cat = getattr(ws, "cms_default_category_id", None)
                _kw = getattr(entry, "focus_keyword", "") or ""
                result = await publish_to_cms(
                    ws.nextjs_api_url,
                    getattr(ws, "cms_username", "") or "",
                    getattr(ws, "cms_password", "") or "",
                    title=entry.title or "",
                    content_html=entry.content_html or "",
                    meta_title=entry.meta_title,
                    meta_description=entry.meta_description,
                    tags=[t.strip() for t in _kw.split(",") if t.strip()],
                    category_ids=[_cat] if _cat else [],
                    cover_image=getattr(entry, "featured_image_url", None),
                    slug=getattr(entry, "slug", None) or _slugify(entry.title),
                    site_url=getattr(ws, "site_url", "") or "",
                    publication_check=check,
                )
            elif platform == "matbao_news":
                from app.services.news_publisher_service import (
                    upsert_news, _resolve_image_base64, DEFAULT_NEWS_API_URL,
                )
                kw = getattr(entry, "focus_keyword", "") or ""
                news_payload: dict = {
                    "id": 0,  # scheduled entries publish fresh (create)
                    "tieude": entry.title or "",
                    "tongquat": entry.meta_description or "",
                    "noidung": entry.content_html or "",
                    "metadesc": entry.meta_description or "",
                    "metakeyword": kw,
                    "tag": kw,
                    "hienthi": True,
                }
                if getattr(ws, "news_default_machuyenmuc", None):
                    news_payload["machuyenmuc"] = int(ws.news_default_machuyenmuc)
                if getattr(ws, "news_default_servicetype", None):
                    news_payload["servicetype"] = int(ws.news_default_servicetype)
                fimg = getattr(entry, "featured_image_url", None)
                if fimg:
                    b64 = await _resolve_image_base64([{"url": fimg, "is_featured": True}])
                    if b64:
                        news_payload["hinhanh"] = b64
                        news_payload["tenhinhanh"] = (entry.title or "tin-tuc")[:120]
                nr = await upsert_news(
                    (getattr(ws, "news_api_url", None) or DEFAULT_NEWS_API_URL),
                    ws.news_api_key, news_payload,
                    publication_check=check,
                )
                if nr.get("success"):
                    _d = nr.get("data") or {}
                    result = {"success": True, "post_id": _d.get("id"), "post_url": _d.get("link", "")}
                else:
                    result = {"success": False, "error": nr.get("error")}
            else:
                result = await publish_post_to_wordpress(
                    site_url=ws.wp_base_url,
                    username=ws.wp_username,
                    app_password=ws.wp_app_password,
                    seo_plugin=ws.seo_plugin or "rankmath",
                    title=entry.title,
                    content_html=entry.content_html or "",
                    meta_title=entry.meta_title,
                    meta_description=entry.meta_description,
                    focus_keyword=entry.focus_keyword,
                    schema_jsonld=entry.schema_jsonld,
                    featured_media_id=entry.featured_image_wp_id,
                    status="publish",
                    publication_check=check,
                )

            # Log
        except PublicationHeld:
            entry.status = "approved"
            entry.error_message = HOLD_REASON
            db_session.commit()
            stats["held"] = stats.get("held", 0) + 1
            continue

        log = PublishLog(
            entry_id=entry.id,
            workspace_id=ws.id,
            action="publish",
            success=result.get("success", False),
            wp_post_id=result.get("post_id"),
            wp_post_url=result.get("post_url"),
            error_message=result.get("error"),
        )
        db_session.add(log)

        if result.get("success"):
            entry.status = "published"
            entry.wp_post_id = result.get("post_id")
            entry.wp_post_url = result.get("post_url")
            entry.published_at = datetime.now(timezone.utc)
            entry.error_message = None
            stats["published"] += 1

            # Update workspace stats
            ws.published_count = (ws.published_count or 0) + 1
            if ws.pending_count and ws.pending_count > 0:
                ws.pending_count -= 1

            # Telegram: publish success
            try:
                from app.services import telegram_service
                await telegram_service.notify_publish_success(
                    ws,
                    title=entry.title,
                    url=entry.wp_post_url or "",
                    seo_score=entry.seo_score or 0,
                )
            except Exception as e:
                logger.warning("Telegram notification failed: %s", e)
        else:
            entry.retry_count = (entry.retry_count or 0) + 1
            if entry.retry_count >= 3:
                entry.status = "error"
                entry.error_message = result.get("error", "Unknown error")
                stats["failed"] += 1
                # Telegram: publish error
                try:
                    from app.services import telegram_service
                    await telegram_service.notify_publish_error(
                        ws,
                        title=entry.title,
                        error=entry.error_message or "Unknown",
                        retry_count=entry.retry_count,
                    )
                except Exception as e:
                    logger.warning("Telegram notification failed: %s", e)
            else:
                entry.status = "approved"  # back to queue for retry
                entry.error_message = f"Retry {entry.retry_count}/3: {result.get('error', '')}"

        db_session.commit()

    return stats


# ══════════════════════════════════════════════════════════════════════
#  Retry Failed Entry
# ══════════════════════════════════════════════════════════════════════

async def retry_failed_entry(db_session, entry_id: int) -> dict:
    """Manually retry a failed entry."""
    from app.models.calendar import CalendarEntry

    entry = db_session.query(CalendarEntry).filter(CalendarEntry.id == entry_id).first()
    if not entry:
        return {"success": False, "error": "Entry không tồn tại"}

    if entry.status != "error":
        return {"success": False, "error": f"Entry đang ở trạng thái '{entry.status}', chỉ retry entry bị lỗi"}

    entry.status = "approved"
    entry.retry_count = 0
    entry.error_message = None
    db_session.commit()

    return {"success": True, "message": f"Entry '{entry.title}' đã được đưa lại queue"}
