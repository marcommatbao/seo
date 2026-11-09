"""
GenSeo AI — Deindex Monitor Service  ★  Module 3 Extension
===========================================================
Tự động phát hiện URL bị mất index (indexed → not_indexed transition).

Pipeline:
  1. Lấy URL list từ GSC Search Analytics
  2. Chạy GSC URL Inspection API check từng URL
  3. So sánh với previous_status → detect transition
  4. Gửi Telegram ngay khi phát hiện (1 tin tổng hợp: 10 URL + expandable)
  5. Đánh dấu is_deindex_alert = 1 trong DB

Tích hợp vào scheduled_bulk_scan (tasks.py) - chạy 8:00 AM hàng ngày.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

_INDEXED_STATES = {"indexed", "INDEXED", "PASS"}
_NOT_INDEXED_STATES = {"not_indexed", "NOT_INDEXED", "FAIL", "soft_404", "error"}

# Max URLs to check per workspace per run (GSC quota: 2000/day)
MAX_GSC_URLS = 400


# ═══════════════════════════════════════════════════════════════
# Step 1: Fetch URL list from GSC
# ═══════════════════════════════════════════════════════════════

async def _fetch_gsc_urls(workspace_id: int, site_url: str) -> list[str]:
    """
    Lấy danh sách URL đã biết từ GSC Search Analytics (90 ngày).
    Trả về list URL unique, đã sort theo clicks giảm dần.
    """
    try:
        from app.integrations.gsc_client import get_search_analytics, load_credentials
        creds = load_credentials(workspace_id)
        if not creds:
            logger.warning("GSC credentials not found for ws=%d", workspace_id)
            return []

        data = await get_search_analytics(
            site_url,
            days=90,
            row_limit=MAX_GSC_URLS,
            workspace_id=workspace_id,
        )

        urls = []
        seen = set()
        for item in data.get("keywords", []):
            url = item.get("url", "")
            if url and url not in seen:
                seen.add(url)
                urls.append(url)

        logger.info("GSC URLs for ws=%d: %d unique URLs", workspace_id, len(urls))
        return urls[:MAX_GSC_URLS]

    except Exception as e:
        logger.error("Failed to fetch GSC URLs for ws=%d: %s", workspace_id, e)
        return []


# ═══════════════════════════════════════════════════════════════
# Step 2 & 3: Check index status + detect transitions
# ═══════════════════════════════════════════════════════════════

async def _check_url_index_status(url: str, site_url: str, workspace_id: int) -> str:
    """
    Check index status via GSC URL Inspection API.
    Fallback to HTTP HEAD heuristic if GSC not available.
    Returns: 'indexed' | 'not_indexed' | 'error'
    """
    try:
        from app.services.index_manager import _manager
        result = await _manager.inspect_url_via_gsc(url, site_url, workspace_id=workspace_id)
        if not result.get("success"):
            raise RuntimeError(result.get("error", "GSC inspection failed"))
        verdict = result.get("verdict", "").upper()
        if verdict == "PASS":
            return "indexed"
        elif verdict in ("FAIL", "NEUTRAL"):
            coverage = result.get("coverage_state", "").upper()
            if "INDEXED" in coverage:
                return "indexed"
            return "not_indexed"
        return "not_indexed"
    except Exception:
        # Fallback: HTTP HEAD check
        try:
            async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
                resp = await client.head(url, headers={"User-Agent": "Googlebot/2.1"})
                return "indexed" if resp.status_code == 200 else "not_indexed"
        except Exception:
            return "error"


async def detect_deindex_transitions(
    workspace_id: int,
    site_url: str,
    urls: list[str],
    db,
) -> list[dict]:
    """
    So sánh current vs previous_status cho từng URL.
    Đánh dấu is_deindex_alert nếu phát hiện transition indexed → not_indexed.
    Trả về danh sách URLs bị mất index.
    """
    from app.models.index_status import UrlIndexStatus

    deindexed = []
    now = datetime.now(timezone.utc)

    # Batch check: 5 URLs concurrently, rate-limit safe
    batch_size = 5
    for i in range(0, len(urls), batch_size):
        batch = urls[i: i + batch_size]
        tasks = [_check_url_index_status(u, site_url, workspace_id) for u in batch]
        statuses = await asyncio.gather(*tasks, return_exceptions=True)

        for url, new_status in zip(batch, statuses):
            if isinstance(new_status, Exception):
                new_status = "error"

            # Load or create DB record
            record = (
                db.query(UrlIndexStatus)
                .filter(
                    UrlIndexStatus.workspace_id == workspace_id,
                    UrlIndexStatus.url == url,
                )
                .first()
            )

            if record is None:
                # First time seeing this URL — create record
                record = UrlIndexStatus(
                    workspace_id=workspace_id,
                    url=url,
                    status=new_status,
                    previous_status=None,
                    is_deindex_alert=0,
                    checked_at=now,
                )
                db.add(record)
            else:
                prev = record.status
                record.previous_status = prev
                record.status = new_status
                record.checked_at = now

                # Transition detected: was indexed, now not indexed
                if (
                    prev in _INDEXED_STATES
                    and new_status in _NOT_INDEXED_STATES
                ):
                    record.is_deindex_alert = 1
                    record.deindex_detected_at = now
                    deindexed.append({
                        "url": url,
                        "previous_status": prev,
                        "current_status": new_status,
                        "detected_at": now.isoformat(),
                    })
                    logger.warning("🚨 Deindex detected: %s (ws=%d)", url, workspace_id)
                else:
                    # Clear old alert if URL is back online
                    if new_status in _INDEXED_STATES and record.is_deindex_alert:
                        record.is_deindex_alert = 0

        db.commit()
        # Small delay between batches (GSC API rate limit)
        await asyncio.sleep(2.0)

    return deindexed


# ═══════════════════════════════════════════════════════════════
# Step 4: Telegram notification
# ═══════════════════════════════════════════════════════════════

def _build_telegram_message(
    site_url: str,
    deindexed: list[dict],
    scan_time: datetime,
) -> str:
    """
    Build Telegram HTML message:
    - Header + first 10 URLs
    - Expandable blockquote for remaining URLs (Telegram Bot API 7.0+)
    """
    total = len(deindexed)
    time_str = scan_time.strftime("%H:%M %d/%m/%Y")
    domain = site_url.replace("https://", "").replace("http://", "").replace("sc-domain:", "").rstrip("/")

    first_10 = deindexed[:10]
    rest = deindexed[10:]

    url_lines_top = "\n".join(
        f"• <code>{item['url'][:80]}</code>"
        for item in first_10
    )

    msg = (
        f"🚨 <b>Cảnh báo: {total} URL bị mất index!</b>\n"
        f"🌐 <b>Website:</b> {domain}\n"
        f"🕐 <b>Phát hiện lúc:</b> {time_str}\n"
        f"──────────────────────\n"
        f"<b>{'10 URLs đầu tiên' if total > 10 else f'{total} URLs bị mất index'}:</b>\n"
        f"{url_lines_top}\n"
    )

    if rest:
        rest_lines = "\n".join(
            f"• <code>{item['url'][:80]}</code>"
            for item in rest
        )
        msg += (
            f"\n<blockquote expandable>"
            f"<b>+{len(rest)} URLs khác bị mất index:</b>\n"
            f"{rest_lines}"
            f"</blockquote>\n"
        )

    msg += (
        f"──────────────────────\n"
        f"💡 Vào <b>Index Manager</b> → tab <b>Deindex Alerts</b> để xem chi tiết và gửi re-index."
    )

    return msg


async def send_deindex_telegram(workspace, deindexed: list[dict]) -> bool:
    """Send Telegram alert for deindexed URLs. Returns True if sent."""
    if not deindexed:
        return False

    bot_token = getattr(workspace, "telegram_bot_token", None)
    chat_id = getattr(workspace, "telegram_chat_id", None)
    if not bot_token or not chat_id:
        logger.info("Telegram not configured for ws=%d — skip alert", workspace.id)
        return False

    site_url = getattr(workspace, "site_url", "") or getattr(workspace, "gsc_property", "") or ""
    msg = _build_telegram_message(site_url, deindexed, datetime.now(timezone.utc))

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": msg,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )
            resp.raise_for_status()
            logger.info(
                "📱 Deindex Telegram sent: ws=%d, %d URLs",
                workspace.id, len(deindexed),
            )
            return True
    except Exception as e:
        logger.error("Telegram deindex alert failed: %s", e)
        return False


# ═══════════════════════════════════════════════════════════════
# Main entry point — called from tasks.py
# ═══════════════════════════════════════════════════════════════

async def run_deindex_monitor(workspace_id: int) -> dict:
    """
    Full deindex monitor pipeline for one workspace.
    Returns summary dict.
    """
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            return {"error": f"Workspace {workspace_id} not found"}

        site_url = getattr(ws, "gsc_property", None) or getattr(ws, "site_url", None) or ""
        if not site_url:
            logger.warning("No site_url for workspace %d — skip deindex monitor", workspace_id)
            return {"skipped": True, "reason": "no_site_url"}

        # Step 1: Fetch URLs from GSC
        urls = await _fetch_gsc_urls(workspace_id, site_url)
        if not urls:
            return {"skipped": True, "reason": "no_gsc_urls", "workspace_id": workspace_id}

        # Step 2 & 3: Check + detect transitions
        deindexed = await detect_deindex_transitions(workspace_id, site_url, urls, db)

        # Step 4: Send Telegram if any deindexed found
        telegram_sent = False
        if deindexed:
            telegram_sent = await send_deindex_telegram(ws, deindexed)

        summary = {
            "workspace_id": workspace_id,
            "site_url": site_url,
            "urls_checked": len(urls),
            "deindexed_count": len(deindexed),
            "deindexed_urls": [d["url"] for d in deindexed],
            "telegram_sent": telegram_sent,
            "scanned_at": datetime.now(timezone.utc).isoformat(),
        }
        logger.info(
            "✅ Deindex monitor done: ws=%d, checked=%d, deindexed=%d",
            workspace_id, len(urls), len(deindexed),
        )
        return summary

    finally:
        db.close()
