"""
GenSeo AI — Retry Configuration  ★  v7.0
==========================================
Tenacity-based retry configs with exponential backoff.
3 tiers: STANDARD (3 tries), LIGHT (2 tries), CRITICAL (5 tries).
"""

from __future__ import annotations

import logging
from functools import wraps
from typing import Type

logger = logging.getLogger(__name__)


# ── Custom exception types for retry classification ──────────────────

class RetryableError(Exception):
    """Base class for errors that should trigger retry."""
    pass

class NetworkError(RetryableError):
    pass

class RateLimitError(RetryableError):
    pass

class ServerError(RetryableError):
    pass

class NonRetryableError(Exception):
    """Errors that should NOT be retried (auth, validation)."""
    pass

class AuthenticationError(NonRetryableError):
    pass


# ── Retry decorator factory ─────────────────────────────────────────

def with_retry(
    max_attempts: int = 3,
    base_delay: float = 5.0,
    max_delay: float = 120.0,
    multiplier: float = 3.0,
    retryable_exceptions: tuple = (RetryableError, TimeoutError, ConnectionError),
):
    """
    Decorator: exponential backoff retry.
    Works with or without tenacity installed.
    """
    def decorator(func):
        # Try tenacity first
        try:
            from tenacity import (
                retry, stop_after_attempt, wait_exponential,
                retry_if_exception_type, before_sleep_log,
            )

            return retry(
                stop=stop_after_attempt(max_attempts),
                wait=wait_exponential(multiplier=base_delay, min=base_delay, max=max_delay),
                retry=retry_if_exception_type(retryable_exceptions),
                before_sleep=before_sleep_log(logger, logging.WARNING),
                reraise=True,
            )(func)
        except ImportError:
            pass

        # Fallback: manual retry implementation
        import asyncio

        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exc = e
                    if attempt < max_attempts:
                        delay = min(base_delay * (multiplier ** (attempt - 1)), max_delay)
                        logger.warning(
                            "⏳ Retry %d/%d for %s (delay %.1fs): %s",
                            attempt, max_attempts, func.__name__, delay, e,
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(
                            "❌ All %d retries exhausted for %s: %s",
                            max_attempts, func.__name__, e,
                        )
                except Exception:
                    raise  # Non-retryable → raise immediately
            raise last_exc

        return wrapper
    return decorator


# ── Pre-configured retry tiers ───────────────────────────────────────

def standard_retry(func):
    """Standard: 3 attempts, 5s→15s→45s backoff."""
    return with_retry(max_attempts=3, base_delay=5.0, multiplier=3.0)(func)


def light_retry(func):
    """Light: 2 attempts, 3s→9s backoff. For non-critical calls."""
    return with_retry(max_attempts=2, base_delay=3.0, multiplier=3.0, max_delay=30.0)(func)


def critical_retry(func):
    """Critical: 5 attempts, 10s→30s→90s→270s backoff. For publish ops."""
    return with_retry(max_attempts=5, base_delay=10.0, multiplier=3.0, max_delay=300.0)(func)


# ── HTTP response classifier ────────────────────────────────────────

def classify_http_error(status_code: int, response_text: str = "") -> Exception:
    """Convert HTTP status codes to typed exceptions for retry logic."""
    if status_code == 429:
        return RateLimitError(f"Rate limited (429): {response_text[:100]}")
    if status_code in (401, 403):
        return AuthenticationError(f"Auth error ({status_code}): {response_text[:100]}")
    if status_code >= 500:
        return ServerError(f"Server error ({status_code}): {response_text[:100]}")
    if status_code == 408:
        return NetworkError(f"Timeout (408): {response_text[:100]}")
    return RetryableError(f"HTTP {status_code}: {response_text[:100]}")
