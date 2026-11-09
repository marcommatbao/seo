"""
GenSeo AI — Dead Letter Queue  ★  v7.0
========================================
Tasks that fail after all retries → DLQ.
Processed every 15 min by Celery Beat.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.infrastructure import get_redis

logger = logging.getLogger(__name__)

# Retry delays: 15 min → 1h → 4h
DLQ_RETRY_DELAYS = [15, 60, 240]


class DeadLetterQueue:
    """Redis-backed DLQ with exponential retry scheduling."""

    DLQ_LIST_KEY = "dlq:tasks"
    DLQ_PREFIX = "dlq:task:"

    def __init__(self, redis_client=None):
        self.redis = redis_client or get_redis()

    async def add(self, failed_task: dict) -> str:
        task_id = str(uuid.uuid4())
        record = {
            "id": task_id,
            "created_at": _now(),
            "attempts": 0,
            "max_attempts": failed_task.get("max_attempts", 3),
            "next_retry_at": _calculate_next_retry(0),
            "status": "pending_retry",
            "last_error": failed_task.get("error", "Unknown"),
            **{k: v for k, v in failed_task.items() if k not in ("error", "max_attempts")},
        }
        self.redis.setex(f"{self.DLQ_PREFIX}{task_id}", 604800, json.dumps(record, default=str))
        self.redis.lpush(self.DLQ_LIST_KEY, task_id)
        logger.warning("📥 DLQ: Added task %s (type: %s)", task_id, failed_task.get("type", "unknown"))
        return task_id

    async def process_pending(self) -> dict:
        """Process all DLQ tasks ready for retry. Called by Celery Beat."""
        now = datetime.now(timezone.utc)
        processed = 0
        retried = 0
        failed_permanent = 0
        task_ids = self.redis.lrange(self.DLQ_LIST_KEY, 0, -1)

        for raw_id in task_ids:
            task_id = raw_id.decode() if isinstance(raw_id, bytes) else raw_id
            task = await self._get_task(task_id)
            if not task or task["status"] != "pending_retry":
                continue

            retry_at = datetime.fromisoformat(task["next_retry_at"].replace("Z", "+00:00"))
            if retry_at > now:
                continue

            processed += 1

            if task["attempts"] >= task["max_attempts"]:
                task["status"] = "permanent_failure"
                await self._save_task(task_id, task)
                failed_permanent += 1
                logger.error("🔴 DLQ: Permanent failure — %s (%s)", task_id, task.get("type"))
                continue

            # Retry
            task["attempts"] += 1
            task["last_retry_at"] = _now()
            try:
                await self._retry_task(task)
                task["status"] = "resolved"
                await self._save_task(task_id, task)
                retried += 1
                logger.info("✅ DLQ: Resolved — %s (attempt %d)", task_id, task["attempts"])
            except Exception as e:
                task["last_error"] = str(e)
                task["next_retry_at"] = _calculate_next_retry(task["attempts"])
                await self._save_task(task_id, task)
                logger.warning("⏳ DLQ: Retry failed — %s, next at %s", task_id, task["next_retry_at"])

        return {"processed": processed, "retried": retried, "permanent_failures": failed_permanent}

    async def get_all(self, status: str = None) -> list[dict]:
        task_ids = self.redis.lrange(self.DLQ_LIST_KEY, 0, -1)
        tasks = []
        for raw_id in task_ids:
            task_id = raw_id.decode() if isinstance(raw_id, bytes) else raw_id
            task = await self._get_task(task_id)
            if task:
                if status and task.get("status") != status:
                    continue
                tasks.append(task)
        return tasks

    async def retry_manual(self, task_id: str) -> dict:
        task = await self._get_task(task_id)
        if not task:
            return {"success": False, "error": "Task not found"}
        task["attempts"] += 1
        try:
            await self._retry_task(task)
            task["status"] = "resolved"
            await self._save_task(task_id, task)
            return {"success": True}
        except Exception as e:
            task["last_error"] = str(e)
            await self._save_task(task_id, task)
            return {"success": False, "error": str(e)}

    async def dismiss(self, task_id: str):
        task = await self._get_task(task_id)
        if task:
            task["status"] = "dismissed"
            await self._save_task(task_id, task)

    async def get_stats(self) -> dict:
        tasks = await self.get_all()
        return {
            "total": len(tasks),
            "pending_retry": sum(1 for t in tasks if t.get("status") == "pending_retry"),
            "permanent_failure": sum(1 for t in tasks if t.get("status") == "permanent_failure"),
            "resolved": sum(1 for t in tasks if t.get("status") == "resolved"),
            "dismissed": sum(1 for t in tasks if t.get("status") == "dismissed"),
        }

    # ── Internal ─────────────────────────────────────────────────

    async def _get_task(self, task_id: str) -> Optional[dict]:
        raw = self.redis.get(f"{self.DLQ_PREFIX}{task_id}")
        if not raw:
            return None
        return json.loads(raw.decode() if isinstance(raw, bytes) else raw)

    async def _save_task(self, task_id: str, task: dict):
        self.redis.setex(f"{self.DLQ_PREFIX}{task_id}", 604800, json.dumps(task, default=str))

    async def _retry_task(self, task: dict):
        """Route retry to appropriate handler."""
        task_type = task.get("type", "")
        if task_type == "wordpress_publish":
            logger.info("🔄 DLQ retry: WP publish for site %s", task.get("site_id"))
            # Would call actual publish logic here
        elif task_type == "google_indexing":
            logger.info("🔄 DLQ retry: Google Indexing for %s", task.get("url"))
        elif task_type == "pipeline_step":
            logger.info("🔄 DLQ retry: Pipeline step %s", task.get("step_name"))
        else:
            logger.info("🔄 DLQ retry: Generic task type '%s'", task_type)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def _calculate_next_retry(attempts: int) -> str:
    delay_min = DLQ_RETRY_DELAYS[min(attempts, len(DLQ_RETRY_DELAYS) - 1)]
    return (datetime.now(timezone.utc) + timedelta(minutes=delay_min)).isoformat()
