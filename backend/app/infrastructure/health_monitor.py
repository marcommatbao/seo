"""
GenSeo AI — Health Monitor  ★  v7.0
=====================================
Aggregates health data from all infrastructure layers.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from app.infrastructure import get_redis
from app.infrastructure.circuit_breaker import CircuitBreaker, API_CIRCUIT_CONFIG, CircuitState
from app.infrastructure.dead_letter_queue import DeadLetterQueue
from app.infrastructure.checkpoint_engine import CheckpointEngine

logger = logging.getLogger(__name__)

ALL_APIS = list(API_CIRCUIT_CONFIG.keys())


class SystemHealthMonitor:
    """Collects real-time health data across all infrastructure layers."""

    def __init__(self):
        self.redis = get_redis()

    async def get_full_report(self) -> dict:
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "api_health": self._check_all_circuits(),
            "queue_health": self._check_queues(),
            "dlq_status": await self._check_dlq(),
            "pipeline_status": await self._check_pipelines(),
            "system_status": self._compute_overall_status(),
        }

    def _check_all_circuits(self) -> list[dict]:
        """Check circuit breaker state for all APIs."""
        results = []
        for api_name in ALL_APIS:
            cb = CircuitBreaker.for_api(api_name)
            info = cb.get_info()

            # Determine fallback status
            from app.infrastructure.fallback_chains import FALLBACK_REGISTRY
            has_fallback = api_name in FALLBACK_REGISTRY
            fallback_name = FALLBACK_REGISTRY.get(api_name, lambda: None).__name__ if has_fallback else None

            info["has_fallback"] = has_fallback
            info["fallback_name"] = fallback_name
            info["using_fallback"] = info["state"] == "open" and has_fallback
            results.append(info)
        return results

    def _check_queues(self) -> dict:
        """Check Celery queue depths (if available)."""
        queues = {}
        for q in ["critical", "default", "low_priority"]:
            try:
                length = self.redis.llen(f"celery:{q}")
                queues[q] = {"pending": length, "status": "ok" if length < 100 else "warning"}
            except Exception:
                queues[q] = {"pending": 0, "status": "unknown"}
        return queues

    async def _check_dlq(self) -> dict:
        dlq = DeadLetterQueue(self.redis)
        return await dlq.get_stats()

    async def _check_pipelines(self) -> dict:
        engine = CheckpointEngine()
        pipelines = await engine.list_pipelines()
        running = [p for p in pipelines if p.get("status") == "running"]
        failed = [p for p in pipelines if p.get("status") == "failed"]
        return {
            "total_active": len(running),
            "total_failed": len(failed),
            "running": running[:10],
            "failed": failed[:10],
        }

    def _compute_overall_status(self) -> dict:
        circuits = self._check_all_circuits()
        open_count = sum(1 for c in circuits if c["state"] == "open")
        half_open_count = sum(1 for c in circuits if c["state"] == "half_open")

        if open_count >= 3:
            status = "critical"
            message = f"🔴 {open_count} APIs down — System degraded"
        elif open_count > 0:
            status = "warning"
            message = f"⚠️ {open_count} API(s) using fallback"
        elif half_open_count > 0:
            status = "recovering"
            message = f"🟡 {half_open_count} API(s) recovering"
        else:
            status = "healthy"
            message = "🟢 All systems operational"

        return {"status": status, "message": message, "open_circuits": open_count}


async def run_startup_health_check() -> dict:
    """Run on server startup — verify all dependencies."""
    results = {}
    failed = []

    # Redis
    try:
        r = get_redis()
        r.ping()
        results["redis"] = "✅ OK"
    except Exception as e:
        results["redis"] = f"⚠️ InMemory fallback ({e})"

    # Database
    try:
        from app.models.database import SessionLocal
        db = SessionLocal()
        db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db.close()
        results["database"] = "✅ OK"
    except Exception as e:
        results["database"] = f"❌ {e}"
        failed.append("database")

    # External APIs — quick connectivity check
    import httpx
    from app.config import get_settings
    s = get_settings()

    api_checks = {
        "gemini": bool(s.GEMINI_API_KEY),
        "dataforseo": bool(s.DATAFORSEO_LOGIN),
        "telegram": bool(s.TELEGRAM_DEFAULT_BOT_TOKEN),
        "gemini_image": bool(s.GEMINI_API_KEY),
    }

    for name, configured in api_checks.items():
        results[name] = "✅ Configured" if configured else "⚠️ Not configured"
        if not configured:
            failed.append(name)

    # Summary
    results["summary"] = {
        "total_checks": len(results) - 1,
        "passed": len(results) - 1 - len(failed),
        "failed": len(failed),
        "failed_services": failed,
    }

    # Telegram startup notification
    try:
        if s.TELEGRAM_DEFAULT_BOT_TOKEN and s.TELEGRAM_DEFAULT_CHAT_ID:
            status_icon = "✅" if not failed else "⚠️"
            msg = (f"{status_icon} Antigravity v7.0 Started\n"
                   f"Checks: {len(results) - 1 - len(failed)}/{len(results) - 1} passed\n")
            if failed:
                msg += f"Failed: {', '.join(failed)}"
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"https://api.telegram.org/bot{s.TELEGRAM_DEFAULT_BOT_TOKEN}/sendMessage",
                    json={"chat_id": s.TELEGRAM_DEFAULT_CHAT_ID, "text": msg},
                    timeout=5,
                )
    except Exception:
        pass

    return results
