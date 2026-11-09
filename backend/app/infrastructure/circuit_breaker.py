"""
GenSeo AI — Circuit Breaker  ★  v7.0
======================================
Redis-backed circuit breaker with 3 states: CLOSED → OPEN → HALF_OPEN.
Each external API gets its own breaker with configurable thresholds.
"""

from __future__ import annotations

import logging
import time
from enum import Enum
from functools import wraps
from typing import Callable, Optional

from app.infrastructure import get_redis

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


# ── Per-API configuration ────────────────────────────────────────────

API_CIRCUIT_CONFIG = {
    "dataforseo":       {"failure_threshold": 5, "recovery_timeout": 300},
    "gemini_image":     {"failure_threshold": 3, "recovery_timeout": 600},
    "google_indexing":  {"failure_threshold": 5, "recovery_timeout": 900},
    "gsc_api":          {"failure_threshold": 5, "recovery_timeout": 600},
    "gemini":           {"failure_threshold": 3, "recovery_timeout": 300},
    "serpapi":          {"failure_threshold": 5, "recovery_timeout": 300},
    "brightdata_proxy": {"failure_threshold": 3, "recovery_timeout": 900},
    "wordpress_api":    {"failure_threshold": 3, "recovery_timeout": 300},
    "ga4_api":          {"failure_threshold": 5, "recovery_timeout": 600},
    "originality_ai":   {"failure_threshold": 5, "recovery_timeout": 600},
    "telegram_bot":     {"failure_threshold": 10, "recovery_timeout": 120},
    "valueserp":        {"failure_threshold": 5, "recovery_timeout": 300},
    "perplexity":       {"failure_threshold": 5, "recovery_timeout": 300},
    "matbao_search":    {"failure_threshold": 3, "recovery_timeout": 300},
}


class CircuitOpenError(Exception):
    """Raised when circuit is OPEN and no fallback available."""
    pass


class CircuitBreaker:
    """
    Redis-backed circuit breaker for a single API.

    States:
      CLOSED    → Normal operation, counting failures
      OPEN      → API blocked, fallback only
      HALF_OPEN → Testing one request to see if API recovered
    """

    def __init__(self, api_name: str, failure_threshold: int = 5,
                 recovery_timeout: int = 300, scope: str | None = None):
        self.api_name = api_name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.redis = get_redis()

        # scope = fingerprint khoá của khách (SaaS Phase 2): khoá sai của một khách chỉ
        # mở circuit của chính khoá đó. scope None = khoá Mắt Bão → giữ khoá Redis cũ
        # để dashboard Health (/health/circuits) đọc như trước.
        base = f"circuit:{api_name}" if not scope else f"circuit:{api_name}:k:{scope}"
        self._state_key = f"{base}:state"
        self._failure_key = f"{base}:failures"
        self._open_time_key = f"{base}:open_time"
        self._total_trips_key = f"{base}:total_trips"

    @classmethod
    def for_api(cls, api_name: str) -> "CircuitBreaker":
        """Factory using per-API config, tách theo khoá của khách đang gọi."""
        cfg = API_CIRCUIT_CONFIG.get(api_name, {})
        try:
            from app.core.credentials import circuit_scope
            scope = circuit_scope(api_name)
        except Exception:
            scope = None
        return cls(
            api_name,
            failure_threshold=cfg.get("failure_threshold", 5),
            recovery_timeout=cfg.get("recovery_timeout", 300),
            scope=scope,
        )

    # ── State management ─────────────────────────────────────────

    def get_state(self) -> CircuitState:
        raw = self.redis.get(self._state_key)
        if not raw:
            return CircuitState.CLOSED

        state_str = raw.decode() if isinstance(raw, bytes) else str(raw)

        if state_str == "open":
            open_time = float(self.redis.get(self._open_time_key) or 0)
            if time.time() - open_time > self.recovery_timeout:
                self._set_state(CircuitState.HALF_OPEN)
                return CircuitState.HALF_OPEN
            return CircuitState.OPEN

        try:
            return CircuitState(state_str)
        except ValueError:
            return CircuitState.CLOSED

    def _set_state(self, state: CircuitState):
        self.redis.set(self._state_key, state.value)
        if state == CircuitState.OPEN:
            self.redis.set(self._open_time_key, str(time.time()))
            self.redis.incr(self._total_trips_key)
        if state == CircuitState.CLOSED:
            self.redis.set(self._failure_key, "0")

    def can_execute(self) -> bool:
        state = self.get_state()
        return state in (CircuitState.CLOSED, CircuitState.HALF_OPEN)

    # ── Record outcomes ──────────────────────────────────────────

    def record_failure(self):
        failures = self.redis.incr(self._failure_key)
        self.redis.expire(self._failure_key, 3600)
        if failures >= self.failure_threshold:
            self._set_state(CircuitState.OPEN)
            logger.error("🔴 Circuit OPEN: %s (after %d failures)", self.api_name, failures)
            _send_circuit_alert(self.api_name, "open", failures)

    def record_success(self):
        state = self.get_state()
        if state == CircuitState.HALF_OPEN:
            self._set_state(CircuitState.CLOSED)
            logger.info("✅ Circuit RECOVERED: %s", self.api_name)
            _send_circuit_alert(self.api_name, "recovered", 0)
        self.redis.set(self._failure_key, "0")

    # ── Info ─────────────────────────────────────────────────────

    def get_info(self) -> dict:
        state = self.get_state()
        failures = int(self.redis.get(self._failure_key) or 0)
        trips = int(self.redis.get(self._total_trips_key) or 0)
        return {
            "api_name": self.api_name,
            "state": state.value,
            "failures": failures,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
            "total_trips": trips,
            "icon": "🟢" if state == CircuitState.CLOSED
                    else "🟡" if state == CircuitState.HALF_OPEN else "🔴",
        }

    def reset(self):
        """Manual reset — back to CLOSED."""
        self._set_state(CircuitState.CLOSED)
        self.redis.set(self._failure_key, "0")
        logger.info("🔄 Circuit RESET: %s", self.api_name)


# ── Decorator ────────────────────────────────────────────────────────

def circuit_breaker(api_name: str, fallback_func: Optional[Callable] = None):
    """Decorator that wraps any async API call with circuit breaker logic."""

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cb = CircuitBreaker.for_api(api_name)

            if not cb.can_execute():
                logger.warning("⚡ Circuit OPEN for %s — routing to fallback", api_name)
                if fallback_func:
                    return await fallback_func(*args, **kwargs)
                raise CircuitOpenError(f"{api_name} circuit is OPEN — no fallback configured")

            try:
                result = await func(*args, **kwargs)
                cb.record_success()
                return result
            except Exception as e:
                cb.record_failure()
                if fallback_func:
                    logger.warning("⚡ %s failed (%s) — trying fallback", api_name, type(e).__name__)
                    return await fallback_func(*args, **kwargs)
                raise

        return wrapper
    return decorator


# ── Telegram alert helper ────────────────────────────────────────────

def _send_circuit_alert(api_name: str, event: str, failures: int):
    """Non-blocking Telegram alert for circuit state changes."""
    try:
        from app.infrastructure.error_classifier import TelegramAlertThrottle
        throttle = TelegramAlertThrottle()
        import asyncio

        async def _alert():
            if not await throttle.can_send(f"circuit_{api_name}_{event}"):
                return
            from app.config import get_settings
            s = get_settings()
            if not s.TELEGRAM_DEFAULT_BOT_TOKEN:
                return

            import httpx
            icon = "🔴" if event == "open" else "✅"
            msg = (f"{icon} [{api_name}] Circuit {'OPEN — Đã ngắt!' if event == 'open' else 'RECOVERED'}\n"
                   f"Failures: {failures}\n"
                   f"{'Đang route sang fallback' if event == 'open' else 'API hoạt động bình thường'}")
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"https://api.telegram.org/bot{s.TELEGRAM_DEFAULT_BOT_TOKEN}/sendMessage",
                    json={"chat_id": s.TELEGRAM_DEFAULT_CHAT_ID, "text": msg},
                    timeout=5,
                )

        try:
            loop = asyncio.get_running_loop()
            loop.create_task(_alert())
        except RuntimeError:
            pass
    except Exception:
        pass  # Alert failures should never break the circuit breaker
