"""
Quota Tracker Service
=====================
Two responsibilities:

1. Legacy on-demand 2-service quota snapshot (SerpApi + DataForSEO), backing
   GET /api/v1/health/quota — kept in its ORIGINAL {service, connected,
   status, balance, limit, unit} shape because it's consumed by the
   Hướng dẫn/guide page's "Live API Quotas" widget
   (frontend/src/app/guide/page.tsx), which reads `.status`/`.balance`
   directly. Do not change this shape without updating that consumer too.

2. The REAL proactive health sweep: `run_full_check_and_notify()` runs every
   check_* in app/services/api_health_service.py (all ~12 3rd-party
   integrations, incl. ValueSERP/Perplexity/WordPress/etc. that this file
   used to completely skip), persists one ApiHealthCheck row per service per
   run, and sends a single ops Telegram alert listing only the services that
   just transitioned OK → NOT-OK since their own last recorded check — so an
   already-known-broken integration doesn't spam the ops channel every day.
   Also prunes ApiHealthCheck rows older than RETENTION_DAYS.

   This is what the daily 08:30 ICT APScheduler job (`auto_check_quotas` in
   app/services/audit_scheduler.py) calls via `auto_check_and_notify()`.
"""
from __future__ import annotations

import base64
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import httpx

from app.config import get_settings
from app.services import api_health_service
from app.services.telegram_service import send_ops_alert

logger = logging.getLogger(__name__)

RETENTION_DAYS = 30


class QuotaTrackerService:
    # ══════════════════════════════════════════════════════════════════
    #  Legacy: powers GET /api/v1/health/quota (guide page widget) —
    #  keep shape + behavior identical, only the (previously broken)
    #  import at module load time has changed.
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    async def get_all_quotas() -> list[Dict[str, Any]]:
        quotas = []
        # Safe concurrent execution using httpx
        async with httpx.AsyncClient(timeout=10.0) as client:
            s_res = await QuotaTrackerService.check_serpapi(client)
            quotas.append(s_res)

            d_res = await QuotaTrackerService.check_dataforseo(client)
            quotas.append(d_res)
        return quotas

    @staticmethod
    async def check_serpapi(client: httpx.AsyncClient) -> Dict[str, Any]:
        s = get_settings()
        res = {
            "service": "SerpApi",
            "connected": False,
            "status": "missing",
            "balance": None,
            "limit": 100,  # Free tier default
            "unit": "searches"
        }
        if not s.SERPAPI_KEY:
            return res

        try:
            resp = await client.get("https://serpapi.com/account.json", params={"api_key": s.SERPAPI_KEY})
            if resp.status_code == 200:
                data = resp.json()
                left = data.get("total_searches_left", 0)
                limit = data.get("plan_searches_limit", 100)

                status = "safe"
                if left < 20:
                    status = "warning"
                if left <= 0:
                    status = "danger"

                res.update({
                    "connected": True,
                    "status": status,
                    "balance": left,
                    "limit": limit
                })
        except Exception as e:
            logger.warning(f"SerpApi quota check failed: {e}")
        return res

    @staticmethod
    async def check_dataforseo(client: httpx.AsyncClient) -> Dict[str, Any]:
        s = get_settings()
        res = {
            "service": "DataForSEO",
            "connected": False,
            "status": "missing",
            "balance": None,
            "limit": None,
            "unit": "$"
        }
        if not s.DATAFORSEO_LOGIN or not s.DATAFORSEO_PASSWORD:
            return res

        try:
            creds = base64.b64encode(f"{s.DATAFORSEO_LOGIN}:{s.DATAFORSEO_PASSWORD}".encode()).decode()
            resp = await client.get(
                "https://api.dataforseo.com/v3/appendix/user_data",
                headers={"Authorization": f"Basic {creds}"}
            )
            if resp.status_code == 200:
                data = resp.json()
                balance = data.get("tasks", [{}])[0].get("result", [{}])[0].get("money", {}).get("balance", 0.0)

                status = "safe"
                if balance < 10.0:
                    status = "warning"
                if balance < 2.0:
                    status = "danger"

                res.update({
                    "connected": True,
                    "status": status,
                    "balance": round(balance, 2)
                })
        except Exception as e:
            logger.warning(f"DataForSEO quota check failed: {e}")
        return res

    # ══════════════════════════════════════════════════════════════════
    #  New: full multi-service check + persist + transition-only alert
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    async def run_full_check_and_notify() -> list[dict]:
        """
        Run every check_* in api_health_service (all ~12 3rd-party services),
        persist one ApiHealthCheck row per service, and send a single ops
        Telegram alert listing only the services that just transitioned
        OK (configured+connected) → NOT-OK since their own last recorded
        check — avoids alert-spam for an already-known-broken integration
        running the same daily check forever.
        """
        from app.models.database import SessionLocal
        from app.models.api_health import ApiHealthCheck

        results = await api_health_service.check_all(quiet=True)

        def _state(configured: bool, connected: bool, message: str) -> str:
            """ok / warn / broken — warn = still connected but degrading
            (e.g. pay-as-you-go balance nearly drained), see WARN_PREFIX."""
            if not (configured and connected):
                return "broken"
            if (message or "").lstrip().startswith(api_health_service.WARN_PREFIX):
                return "warn"
            return "ok"

        _RANK = {"ok": 0, "warn": 1, "broken": 2}

        db = SessionLocal()
        newly_broken: list[dict] = []
        try:
            for r in results:
                service = r["service"]
                configured = bool(r.get("configured"))
                connected = bool(r.get("connected"))
                message = r.get("message") or ""
                detail = r.get("details")

                prev = (
                    db.query(ApiHealthCheck)
                    .filter(ApiHealthCheck.service == service)
                    .order_by(ApiHealthCheck.checked_at.desc())
                    .first()
                )
                prev_state = _state(
                    bool(prev and prev.configured), bool(prev and prev.connected),
                    (prev.message if prev else "") or "",
                ) if prev else "ok"
                now_state = _state(configured, connected, message)
                # Alert on any REAL degradation (ok→warn, ok→broken, warn→broken)
                # — a service that's simply not configured is not a failure.
                # ok→warn matters: a drained pay-as-you-go balance still answers
                # HTTP 200, so waiting for "broken" means finding out only after
                # the first failed audit.
                if configured and _RANK[now_state] > _RANK[prev_state]:
                    newly_broken.append({"service": service, "message": message})

                db.add(ApiHealthCheck(
                    service=service,
                    configured=configured,
                    connected=connected,
                    message=message[:1000] if message else None,
                    detail=detail[:1000] if detail else None,
                ))
            db.commit()

            # Retention cleanup — keep only the last RETENTION_DAYS of history.
            cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
            deleted = (
                db.query(ApiHealthCheck)
                .filter(ApiHealthCheck.checked_at < cutoff)
                .delete(synchronize_session=False)
            )
            if deleted:
                db.commit()
                logger.info("ApiHealthCheck retention: xoá %d bản ghi cũ hơn %d ngày", deleted, RETENTION_DAYS)
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

        if newly_broken:
            lines = [f"🚨 <b>{b['service']}</b>: {b['message']}" for b in newly_broken]
            msg = (
                "<b>⚠️ API Health Alert</b> — dịch vụ vừa xuống cấp (hết tiền / lỗi kết nối):\n"
                + "\n".join(lines)
                + "\n\n<i>Kiểm tra chi tiết tại Health Monitor → API Quota.</i>"
            )
            await send_ops_alert(msg)

        return results

    @staticmethod
    async def auto_check_and_notify():
        """Run daily (08:30 ICT, see audit_scheduler.py::_auto_check_quotas) —
        full multi-service sweep + persistence + transition-only alerting."""
        await QuotaTrackerService.run_full_check_and_notify()
