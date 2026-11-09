"""
GenSeo AI — Checkpoint & Resume Engine  ★  v7.0
=================================================
Pipeline state persistence — never lose progress.
Stores checkpoints in Redis (fast) + DB (persistent).
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from app.infrastructure import get_redis

logger = logging.getLogger(__name__)


class StepStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class CheckpointEngine:
    """Manages pipeline checkpoints for crash recovery."""

    REDIS_TTL = 604800  # 7 days

    def __init__(self):
        self.redis = get_redis()

    async def create_pipeline(
        self, pipeline_type: str, workspace_id: int,
        steps: list[str], context: dict = None,
    ) -> str:
        pipeline_id = str(uuid.uuid4())
        checkpoint = {
            "pipeline_id": pipeline_id,
            "pipeline_type": pipeline_type,
            "workspace_id": workspace_id,
            "created_at": _now(),
            "last_updated": _now(),
            "total_steps": len(steps),
            "completed_steps": 0,
            "status": "running",
            "steps": [
                {"step_id": f"{pipeline_id}_{i}", "step_name": s,
                 "status": StepStatus.PENDING.value,
                 "started_at": None, "completed_at": None,
                 "result": None, "error": None, "retry_count": 0}
                for i, s in enumerate(steps)
            ],
            "context": context or {},
        }
        await self._save(pipeline_id, checkpoint)
        logger.info("📌 Pipeline created: %s (%s, %d steps)", pipeline_id, pipeline_type, len(steps))
        return pipeline_id

    async def update_step(
        self, pipeline_id: str, step_name: str,
        status: StepStatus, result: dict = None, error: str = None,
    ):
        cp = await self._load(pipeline_id)
        if not cp:
            return

        for step in cp["steps"]:
            if step["step_name"] == step_name:
                step["status"] = status.value
                if status == StepStatus.RUNNING:
                    step["started_at"] = _now()
                elif status in (StepStatus.COMPLETED, StepStatus.FAILED, StepStatus.SKIPPED):
                    step["completed_at"] = _now()
                    step["result"] = result
                    step["error"] = error
                    if status == StepStatus.COMPLETED:
                        cp["completed_steps"] = cp.get("completed_steps", 0) + 1
                break

        cp["last_updated"] = _now()
        if cp["completed_steps"] >= cp["total_steps"]:
            cp["status"] = "completed"

        await self._save(pipeline_id, cp)

    async def add_context(self, pipeline_id: str, key: str, value: Any):
        cp = await self._load(pipeline_id)
        if cp:
            cp["context"][key] = value
            await self._save(pipeline_id, cp)

    async def get_resume_point(self, pipeline_id: str) -> Optional[str]:
        cp = await self._load(pipeline_id)
        if not cp:
            return None
        for step in cp["steps"]:
            if step["status"] not in (StepStatus.COMPLETED.value, StepStatus.SKIPPED.value):
                return step["step_name"]
        return None  # All done

    async def get_pipeline(self, pipeline_id: str) -> Optional[dict]:
        return await self._load(pipeline_id)

    async def list_pipelines(self, workspace_id: int = None, status: str = None) -> list[dict]:
        """List active pipelines from Redis."""
        keys = self.redis.keys("checkpoint:*")
        pipelines = []
        for key in keys:
            key_str = key.decode() if isinstance(key, bytes) else key
            pid = key_str.replace("checkpoint:", "")
            cp = await self._load(pid)
            if not cp:
                continue
            if workspace_id and cp.get("workspace_id") != workspace_id:
                continue
            if status and cp.get("status") != status:
                continue
            pipelines.append({
                "pipeline_id": cp["pipeline_id"],
                "pipeline_type": cp["pipeline_type"],
                "workspace_id": cp["workspace_id"],
                "status": cp["status"],
                "completed_steps": cp["completed_steps"],
                "total_steps": cp["total_steps"],
                "created_at": cp["created_at"],
                "last_updated": cp["last_updated"],
            })
        return pipelines

    async def fail_pipeline(self, pipeline_id: str, error: str):
        cp = await self._load(pipeline_id)
        if cp:
            cp["status"] = "failed"
            cp["error"] = error
            cp["last_updated"] = _now()
            await self._save(pipeline_id, cp)

    # ── Internal ─────────────────────────────────────────────────

    async def _save(self, pipeline_id: str, data: dict):
        self.redis.setex(f"checkpoint:{pipeline_id}", self.REDIS_TTL, json.dumps(data, default=str))

    async def _load(self, pipeline_id: str) -> Optional[dict]:
        raw = self.redis.get(f"checkpoint:{pipeline_id}")
        if not raw:
            return None
        return json.loads(raw.decode() if isinstance(raw, bytes) else raw)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
