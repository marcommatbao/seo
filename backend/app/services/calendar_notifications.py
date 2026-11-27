"""
GenSeo AI — Calendar Notifications  ★  Deadline & Overdue Alerts
==================================================================
- send_deadline_warnings:    Warns assigned writers 1 day before deadline
- send_overdue_notifications: Notifies writer + reviewer when deadline passes
- send_status_change_notifications: Notifies relevant parties on status changes
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session
from app.models.database import SessionLocal
from app.models.content_calendar import ContentItem

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  NOTIFICATION TYPES
# ══════════════════════════════════════════════════════════════════════

CALENDAR_NOTIF_TYPES = {
    "content_assigned": {
        "icon": "file-text",
        "color": "#60a5fa",
        "label": "Được assign bài",
    },
    "content_review_ready": {
        "icon": "check-circle",
        "color": "#f59e0b",
        "label": "Bài cần review",
    },
    "content_deadline_warning": {
        "icon": "alert-triangle",
        "color": "#f97316",
        "label": "Sắp đến deadline",
    },
    "content_overdue": {
        "icon": "alert-octagon",
        "color": "#ef4444",
        "label": "Quá deadline",
    },
    "content_published": {
        "icon": "globe",
        "color": "#4ade80",
        "label": "Bài đã được đăng",
    },
    "content_pre_publish": {
        "icon": "clock",
        "color": "#3b82f6",
        "label": "Sắp publish (30m)",
    },
}


# ══════════════════════════════════════════════════════════════════════
#  INTERNAL: Save notification
# ══════════════════════════════════════════════════════════════════════

def _save_notification(
    db: Session,
    workspace_id: int,
    notif_type: str,
    title: str,
    message: str,
    link: str = "",
    user_id: Optional[int] = None,
    related_id: Optional[str] = None,
):
    """
    Persist a notification to the database.
    Uses the Notification model if available, otherwise just logs.
    """
    try:
        from app.models.notification import Notification
        notif = Notification(
            workspace_id=workspace_id,
            user_id=user_id,
            type=notif_type,
            title=title,
            message=message,
            link=link,
            icon=CALENDAR_NOTIF_TYPES.get(notif_type, {}).get("icon", "bell"),
            related_id=related_id,
        )
        db.add(notif)
        db.flush()
        logger.info("Notification saved: [%s] %s → %s", notif_type, title, message)
    except ImportError:
        # Notification model not yet created — just log
        logger.info(
            "NOTIFICATION [%s] ws=%d | %s — %s | link=%s",
            notif_type, workspace_id, title, message, link,
        )
    except Exception as e:
        logger.warning("Failed to save notification: %s", e)


# ══════════════════════════════════════════════════════════════════════
#  1. DEADLINE WARNINGS — Run daily at 08:00
# ══════════════════════════════════════════════════════════════════════

def send_deadline_warnings(workspace_id: int):
    """
    Gửi cảnh báo cho writer có bài deadline ngày mai.
    Should be called daily at 8:00 AM.
    """
    db = SessionLocal()
    try:
        tomorrow = date.today() + timedelta(days=1)

        items = (
            db.query(ContentItem)
            .filter(
                ContentItem.workspace_id == workspace_id,
                ContentItem.deadline_date == tomorrow,
                ContentItem.status.notin_(["published", "cancelled"]),
            )
            .all()
        )

        warned = 0
        for item in items:
            _save_notification(
                db=db,
                workspace_id=workspace_id,
                notif_type="content_deadline_warning",
                title="⚠ Deadline ngày mai!",
                message=f"'{item.title}' — Deadline: {item.deadline_date}",
                link=f"/content-calendar?item={item.id}",
                user_id=item.assigned_to,
                related_id=str(item.id),
            )
            warned += 1

        db.commit()
        if warned:
            logger.info(
                "Sent %d deadline warnings for workspace %d",
                warned, workspace_id,
            )
    except Exception as e:
        logger.error("Deadline warning failed for ws %d: %s", workspace_id, e)
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  2. OVERDUE NOTIFICATIONS — Run daily at 00:05
# ══════════════════════════════════════════════════════════════════════

def send_overdue_notifications(workspace_id: int):
    """
    Detect newly overdue items and notify writer + reviewer.
    Should be called daily at 00:05.
    Also updates is_overdue flag for all items.
    """
    db = SessionLocal()
    try:
        today = date.today()

        # Scan all items and update overdue flag
        items = (
            db.query(ContentItem)
            .filter(
                ContentItem.workspace_id == workspace_id,
                ContentItem.deadline_date.isnot(None),
                ContentItem.status.notin_(["published", "cancelled"]),
            )
            .all()
        )

        notified = 0
        for item in items:
            was_overdue = item.is_overdue
            now_overdue = item.deadline_date < today

            # Update flag
            if now_overdue != was_overdue:
                item.is_overdue = now_overdue

            # Notify only newly overdue (deadline was yesterday)
            if now_overdue and not was_overdue:
                days_late = (today - item.deadline_date).days

                # Notify writer
                _save_notification(
                    db=db,
                    workspace_id=workspace_id,
                    notif_type="content_overdue",
                    title="🚨 Bài viết quá deadline!",
                    message=(
                        f"'{item.title}' đã quá deadline "
                        f"{item.deadline_date} ({days_late} ngày)"
                    ),
                    link=f"/content-calendar?item={item.id}",
                    user_id=item.assigned_to,
                    related_id=str(item.id),
                )

                # Also notify reviewer if assigned
                if item.reviewer_id and item.reviewer_id != item.assigned_to:
                    _save_notification(
                        db=db,
                        workspace_id=workspace_id,
                        notif_type="content_overdue",
                        title="Bài cần xử lý — quá deadline",
                        message=f"'{item.title}' — assigned cho {item.assigned_to_name or 'N/A'}",
                        link=f"/content-calendar?item={item.id}",
                        user_id=item.reviewer_id,
                        related_id=str(item.id),
                    )

                notified += 1

        db.commit()
        if notified:
            logger.info(
                "Sent %d overdue notifications for workspace %d",
                notified, workspace_id,
            )
    except Exception as e:
        logger.error("Overdue notification failed for ws %d: %s", workspace_id, e)
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  3. STATUS CHANGE — Called from API on status update
# ══════════════════════════════════════════════════════════════════════

def send_status_change_notification(
    db: Session,
    item: ContentItem,
    old_status: str,
    new_status: str,
):
    """
    Send notification when an item's status changes.
    - assign → notify writer
    - → review → notify reviewer
    - → published → notify team
    """
    workspace_id = item.workspace_id

    # Writer assigned (idea → outline means work starts)
    if old_status == "idea" and new_status == "outline" and item.assigned_to:
        _save_notification(
            db=db,
            workspace_id=workspace_id,
            notif_type="content_assigned",
            title="📝 Bạn được assign bài!",
            message=f"'{item.title}' — bắt đầu outline",
            link=f"/content-calendar?item={item.id}",
            user_id=item.assigned_to,
            related_id=str(item.id),
        )

    # Ready for review
    elif new_status == "review" and item.reviewer_id:
        _save_notification(
            db=db,
            workspace_id=workspace_id,
            notif_type="content_review_ready",
            title="👀 Bài cần review!",
            message=f"'{item.title}' — submitted bởi {item.assigned_to_name or 'Writer'}",
            link=f"/content-calendar?item={item.id}",
            user_id=item.reviewer_id,
            related_id=str(item.id),
        )

    # Published
    elif new_status == "published":
        # Notify writer
        if item.assigned_to:
            _save_notification(
                db=db,
                workspace_id=workspace_id,
                notif_type="content_published",
                title="✅ Bài đã được đăng!",
                message=f"'{item.title}' đã publish thành công",
                link=f"/content-calendar?item={item.id}",
                user_id=item.assigned_to,
                related_id=str(item.id),
            )


# ══════════════════════════════════════════════════════════════════════
#  4. PRE-PUBLISH WARNINGS — Run every 15 mins
# ══════════════════════════════════════════════════════════════════════

def send_pre_publish_warnings(workspace_id: int):
    """
    Warns writers/team 30 minutes before article gets auto-published.
    Should be called periodically (e.g. every 15 minutes).
    """
    from app.models.article import Article
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        time_limit = now + timedelta(minutes=30)
        
        # We need an indicator so we don't send warning twice for the same article.
        # Check if error_message is not "warned_30m" since there's no dedicated column.
        # Wait, if error_message is not suitable, we can just use a local tracking or just notify once when it's exactly between 15 and 30 mins away from now.
        # The best way is to find articles scheduled between now+15m and now+30m, assuming task runs every 15m.
        # But for robustness, we can just check if we have already sent it by querying the Notification table if it exists.
        
        items = (
            db.query(Article)
            .filter(
                Article.workspace_id == workspace_id,
                Article.status == "scheduled",
                Article.scheduled_at > now,
                Article.scheduled_at <= time_limit
            )
            .all()
        )

        warned = 0
        from app.models.notification import Notification
        
        for item in items:
            # Check if notification already exists
            try:
                existing = db.query(Notification).filter(
                    Notification.related_id == str(item.id),
                    Notification.type == "content_pre_publish"
                ).first()
                if existing:
                    continue
            except Exception:
                pass
            
            # Save notification
            _save_notification(
                db=db,
                workspace_id=workspace_id,
                notif_type="content_pre_publish",
                title="⏰ Sắp publish bài viết!",
                message=f"'{item.title}' sẽ được publish trong khoảng 30 phút nữa.",
                link=f"/article-manager",
                user_id=None,
                related_id=str(item.id),
            )
            
            # Send Telegram if enabled
            try:
                from app.models.workspace import Workspace
                ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
                if ws and getattr(ws, 'telegram_bot_token', None) and getattr(ws, 'telegram_chat_id', None):
                    import asyncio
                    from app.services.telegram_service import send_from_workspace
                    
                    msg = (
                        f"⏰ <b>Sắp Publish</b>\n"
                        f"Bài viết: {item.title}\n"
                        f"Thời gian: {item.scheduled_at.strftime('%H:%M %d/%m/%Y')} (UTC)"
                    )
                    
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    try:
                        loop.run_until_complete(send_from_workspace(ws, msg))
                    finally:
                        loop.close()
            except Exception as tg_err:
                logger.warning("Telegram warning failed: %s", tg_err)
                
            warned += 1

        db.commit()
        if warned:
            logger.info("Sent %d pre-publish warnings for workspace %d", warned, workspace_id)
            
    except Exception as e:
        logger.error("Pre-publish warning failed for ws %d: %s", workspace_id, e)
    finally:
        db.close()
