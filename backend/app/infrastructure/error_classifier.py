"""
GenSeo AI — Error Classifier  ★  v7.0
=======================================
Classifies errors by severity, throttles Telegram alerts.
"""

from __future__ import annotations

import logging
from enum import Enum

from app.infrastructure import get_redis

logger = logging.getLogger(__name__)


class ErrorLevel(Enum):
    INFO = "info"          # Log only
    WARNING = "warning"    # Telegram warning
    ERROR = "error"        # Telegram error + action needed
    CRITICAL = "critical"  # Telegram urgent


ERROR_CLASSIFICATION = {
    # Rate limit — Warning, self-recovers
    "RateLimitError": ErrorLevel.WARNING,
    "HTTPError_429": ErrorLevel.WARNING,
    # Network — Warning, retry handles it
    "TimeoutError": ErrorLevel.WARNING,
    "ConnectionError": ErrorLevel.WARNING,
    "NetworkError": ErrorLevel.WARNING,
    # Auth — Error, user must fix
    "HTTPError_401": ErrorLevel.ERROR,
    "HTTPError_403": ErrorLevel.ERROR,
    "AuthenticationError": ErrorLevel.ERROR,
    "InvalidAPIKey": ErrorLevel.ERROR,
    # Circuit — Error
    "CircuitOpenError": ErrorLevel.ERROR,
    # Data loss — Critical
    "DataLossError": ErrorLevel.CRITICAL,
    "CheckpointCorrupt": ErrorLevel.CRITICAL,
    # Permanent DLQ — Critical
    "PermanentDLQFail": ErrorLevel.CRITICAL,
    # Server down — Critical
    "ServerUnavailable": ErrorLevel.CRITICAL,
    "ServerError": ErrorLevel.ERROR,
}


def classify_error(error: Exception) -> ErrorLevel:
    """Determine severity level for an error."""
    error_type = type(error).__name__
    level = ERROR_CLASSIFICATION.get(error_type)
    if level:
        return level

    # HTTP status code mapping
    if hasattr(error, "status_code"):
        code = error.status_code
        if code == 429:
            return ErrorLevel.WARNING
        if code in (401, 403):
            return ErrorLevel.ERROR
        if code >= 500:
            return ErrorLevel.ERROR

    # Default: ERROR
    return ErrorLevel.ERROR


class TelegramAlertThrottle:
    """Prevents alert spam — max 1 alert per error type per 10 minutes."""

    THROTTLE_SECONDS = 600  # 10 min

    def __init__(self):
        self.redis = get_redis()

    async def can_send(self, alert_key: str) -> bool:
        throttle_key = f"alert_throttle:{alert_key}"
        if self.redis.exists(throttle_key):
            return False
        self.redis.setex(throttle_key, self.THROTTLE_SECONDS, "1")
        return True


async def send_classified_alert(error: Exception, context: str = ""):
    """Send Telegram alert based on error severity. Auto-throttled."""
    level = classify_error(error)
    if level == ErrorLevel.INFO:
        return  # Log only, no alert

    throttle = TelegramAlertThrottle()
    alert_key = f"{type(error).__name__}_{context}"

    if not await throttle.can_send(alert_key):
        return  # Throttled

    icon = {"warning": "⚠️", "error": "🔴", "critical": "🚨"}.get(level.value, "ℹ️")
    try:
        from app.config import get_settings
        s = get_settings()
        if not s.TELEGRAM_DEFAULT_BOT_TOKEN:
            return

        import httpx
        msg = (f"{icon} [{level.value.upper()}] {type(error).__name__}\n"
               f"Context: {context}\n"
               f"Detail: {str(error)[:200]}")

        async with httpx.AsyncClient() as client:
            await client.post(
                f"https://api.telegram.org/bot{s.TELEGRAM_DEFAULT_BOT_TOKEN}/sendMessage",
                json={"chat_id": s.TELEGRAM_DEFAULT_CHAT_ID, "text": msg},
                timeout=5,
            )
    except Exception:
        pass  # Alert failures never break the system
