"""
GenSeo AI — Infrastructure Package  ★  v7.0
=============================================
9-layer safety net wrapping all modules.
Redis-backed with in-memory fallback for dev.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

logger = logging.getLogger(__name__)

# ── Redis Helper ─────────────────────────────────────────────────────

_redis_client = None


def get_redis():
    """Get or create Redis client. Falls back to InMemoryRedis for dev."""
    global _redis_client
    if _redis_client is not None:
        return _redis_client

    try:
        import redis
        from app.config import get_settings
        s = get_settings()
        url = getattr(s, "REDIS_URL", None) or "redis://localhost:6379/0"
        _redis_client = redis.from_url(url, decode_responses=False)
        _redis_client.ping()
        logger.info("✅ Redis connected: %s", url)
    except Exception as e:
        logger.warning("⚠️ Redis unavailable (%s) — using InMemoryRedis", e)
        _redis_client = InMemoryRedis()

    return _redis_client


class InMemoryRedis:
    """Minimal Redis-compatible in-memory store for dev/testing."""

    def __init__(self):
        self._store: dict = {}
        self._expiry: dict = {}

    def get(self, key: str):
        self._expire_check(key)
        val = self._store.get(key)
        return val.encode() if isinstance(val, str) else val

    def set(self, key: str, value, ex: int = None):
        self._store[key] = str(value) if not isinstance(value, (bytes, str)) else value
        if ex:
            self._expiry[key] = time.time() + ex

    def setex(self, key: str, seconds: int, value):
        self.set(key, value, ex=seconds)

    def incr(self, key: str) -> int:
        self._expire_check(key)
        val = int(self._store.get(key, 0)) + 1
        self._store[key] = str(val)
        return val

    def expire(self, key: str, seconds: int):
        self._expiry[key] = time.time() + seconds

    def exists(self, key: str) -> bool:
        self._expire_check(key)
        return key in self._store

    def delete(self, key: str):
        self._store.pop(key, None)
        self._expiry.pop(key, None)

    def lpush(self, key: str, *values):
        if key not in self._store:
            self._store[key] = []
        for v in values:
            self._store[key].insert(0, v)

    def lrange(self, key: str, start: int, end: int):
        return (self._store.get(key) or [])[start:end + 1 if end >= 0 else None]

    def llen(self, key: str) -> int:
        return len(self._store.get(key, []))

    def ping(self):
        return True

    def keys(self, pattern: str = "*"):
        import fnmatch
        return [k for k in self._store if fnmatch.fnmatch(k, pattern)]

    def _expire_check(self, key: str):
        if key in self._expiry and time.time() > self._expiry[key]:
            self._store.pop(key, None)
            self._expiry.pop(key, None)
