"""
GenSeo AI — Telegram Notification Service  ★  v5.0
=====================================================
Pushes notifications to Telegram Bot per workspace.
7 notification types covering the full content lifecycle.
"""

from __future__ import annotations

import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/sendMessage"


async def _send_telegram(bot_token: str, chat_id: str, message: str) -> bool:
    """Low-level send to Telegram Bot API."""
    if not bot_token or not chat_id:
        logger.warning("Telegram not configured (missing token or chat_id)")
        return False

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                TELEGRAM_API.format(token=bot_token),
                json={
                    "chat_id": chat_id,
                    "text": message,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )
            if resp.status_code == 200:
                logger.info("✅ Telegram sent to chat %s", chat_id)
                return True
            else:
                logger.error("Telegram error: %s %s", resp.status_code, resp.text[:200])  # TODO: verify no sensitive data in response body
                return False
    except Exception as e:
        logger.error("Telegram send failed: %s", e)
        return False


async def send_ops_alert(message: str) -> bool:
    """
    System-level ops alert (no workspace). Reads OPS_TELEGRAM_BOT_TOKEN +
    OPS_TELEGRAM_CHAT_ID from env. If unset, logs and no-ops (never raises) —
    so infra health checks degrade gracefully when an ops channel isn't set up.
    """
    import os
    token = os.environ.get("OPS_TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("OPS_TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        logger.warning("Ops Telegram not configured (set OPS_TELEGRAM_BOT_TOKEN/OPS_TELEGRAM_CHAT_ID); skipping ops alert")
        return False
    return await _send_telegram(token, chat_id, message)


async def send_from_workspace(workspace, message: str) -> bool:
    """Send notification using workspace's Telegram config."""
    return await _send_telegram(
        bot_token=workspace.telegram_bot_token or "",
        chat_id=workspace.telegram_chat_id or "",
        message=message,
    )


# ══════════════════════════════════════════════════════════════════════
#  Notification Templates
# ══════════════════════════════════════════════════════════════════════

async def notify_publish_success(
    workspace,
    title: str,
    url: str,
    seo_score: int = 0,
    index_submitted: bool = True,
) -> bool:
    """✅ Đăng bài thành công."""
    msg = (
        f"✅ <b>[{workspace.name}]</b> Đã đăng bài mới!\n\n"
        f"📝 <b>{title}</b>\n"
        f"🔗 {url}\n"
        f"📊 SEO Score: {seo_score}/100\n"
        f"🔄 {'Đã submit index tự động' if index_submitted else 'Chưa submit index'}"
    )
    return await send_from_workspace(workspace, msg)


async def notify_publish_error(
    workspace,
    title: str,
    error: str,
    retry_count: int = 0,
) -> bool:
    """🔴 Lỗi đăng bài."""
    msg = (
        f"🔴 <b>[{workspace.name}]</b> Lỗi đăng bài!\n\n"
        f"📝 <b>{title}</b>\n"
        f"❌ Lỗi: {error}\n"
        f"🔄 Đã retry {retry_count}/3 lần"
    )
    if retry_count >= 3:
        msg += "\n⚠️ <b>Cần xử lý thủ công!</b>"
    return await send_from_workspace(workspace, msg)


async def notify_pending_review(
    workspace,
    count: int,
    month: str = "",
    days_left: int = 0,
) -> bool:
    """⚠️ Nhắc nhở review bài."""
    msg = (
        f"⚠️ <b>[{workspace.name}]</b> Có {count} bài chờ duyệt\n\n"
        f"📅 Lịch tháng: {month}\n"
        f"⏰ Còn {days_left} ngày để review\n"
        f"👉 Vào Review Dashboard để duyệt"
    )
    return await send_from_workspace(workspace, msg)


async def notify_index_status(
    workspace,
    title: str,
    url: str,
    indexed: bool,
    hours_since_publish: int = 0,
) -> bool:
    """🔄 Cập nhật trạng thái index."""
    if indexed:
        msg = (
            f"✅ <b>[{workspace.name}]</b> Đã index!\n\n"
            f"📝 <b>{title}</b>\n"
            f"🔗 {url}\n"
            f"⏱ Thời gian index: {hours_since_publish}h sau publish"
        )
    else:
        msg = (
            f"⚠️ <b>[{workspace.name}]</b> Chưa index\n\n"
            f"📝 <b>{title}</b>\n"
            f"🔗 {url}\n"
            f"⏱ Đã {hours_since_publish}h kể từ publish\n"
            f"🔄 Đang thử lại với Social Signals (Tầng 2)"
        )
    return await send_from_workspace(workspace, msg)


async def notify_content_decay(
    workspace,
    title: str,
    url: str,
    drop_percentage: float,
    suggested_action: str = "Rewrite",
) -> bool:
    """⚠️ Phát hiện content decay."""
    msg = (
        f"⚠️ <b>[{workspace.name}]</b> Phát hiện traffic drop!\n\n"
        f"📉 <b>{title}</b>: -{drop_percentage}% traffic (30 ngày)\n"
        f"🔗 {url}\n"
        f"💡 Đề xuất: {suggested_action}"
    )
    return await send_from_workspace(workspace, msg)


async def notify_weekly_report(
    workspace,
    week_number: int,
    published: int,
    index_rate: str,
    avg_score: int,
    top_article: Optional[str] = None,
    next_week_queued: int = 0,
) -> bool:
    """📊 Báo cáo tuần."""
    msg = (
        f"📊 <b>[{workspace.name}]</b> Tổng kết tuần {week_number}\n\n"
        f"✅ Đã đăng: {published} bài\n"
        f"📈 Index rate: {index_rate}\n"
        f"🔍 Avg SEO Score: {avg_score}/100\n"
    )
    if top_article:
        msg += f"👀 Bài nổi bật: {top_article}\n"
    msg += f"📅 Tuần tới: {next_week_queued} bài đã queue"
    return await send_from_workspace(workspace, msg)


async def notify_audit_alert(
    workspace,
    url: str,
    score: int,
    critical_issues: int = 0,
) -> bool:
    """🔍 Auto-audit alert sau publish."""
    msg = (
        f"🔍 <b>[{workspace.name}]</b> Auto-audit bài mới\n\n"
        f"🔗 {url}\n"
        f"📊 Score: {score}/100\n"
    )
    if score < 70:
        msg += f"⚠️ Score thấp! {critical_issues} vấn đề nghiêm trọng\n"
        msg += "💡 AI Fix suggestions đã sẵn sàng"
    else:
        msg += "✅ Chất lượng tốt!"
    return await send_from_workspace(workspace, msg)


async def notify_keyword_alerts(
    workspace,
    alerts: list[dict],
) -> bool:
    """🔔 Báo cáo biến động từ khóa hàng ngày."""
    critical = [a for a in alerts if a["severity"] == "critical"]
    warnings = [a for a in alerts if a["severity"] == "warning"]
    gains = [a for a in alerts if a["severity"] == "success"]
    info = [a for a in alerts if a["severity"] == "info"]

    msg = (
        f"🔔 <b>[{workspace.name}]</b> Biến động từ khóa\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
    )

    if critical:
        msg += f"\n🚨 <b>NGHIÊM TRỌNG ({len(critical)}):</b>\n"
        for a in critical[:5]:
            msg += f"  • {a['message']}\n"

    if warnings:
        msg += f"\n⚠️ <b>CẢNH BÁO ({len(warnings)}):</b>\n"
        for a in warnings[:5]:
            msg += f"  • {a['message']}\n"

    if gains:
        msg += f"\n📈 <b>TÍN HIỆU TỐT ({len(gains)}):</b>\n"
        for a in gains[:5]:
            msg += f"  • {a['message']}\n"

    if info:
        msg += f"\n🆕 <b>THÔNG TIN ({len(info)}):</b>\n"
        for a in info[:3]:
            msg += f"  • {a['message']}\n"

    msg += (
        f"\n━━━━━━━━━━━━━━━━━━━━━━\n"
        f"Tổng: {len(alerts)} biến động\n"
        f"👉 Xem chi tiết trong Keyword Intel"
    )

    return await send_from_workspace(workspace, msg)

