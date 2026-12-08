"""
GenSeo AI — Health Monitor API Routes  ★  v7.0
=================================================
System health, circuit breakers, DLQ, pipelines.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends

from app.infrastructure import get_redis
from app.middleware.auth_middleware import require_platform_admin as require_admin, require_superadmin  # SaaS Phase 1: hạ tầng chỉ quản trị Mắt Bão
from app.models.auth import User
from app.infrastructure.circuit_breaker import CircuitBreaker, API_CIRCUIT_CONFIG
from app.infrastructure.health_monitor import SystemHealthMonitor, run_startup_health_check
from app.infrastructure.dead_letter_queue import DeadLetterQueue
from app.infrastructure.checkpoint_engine import CheckpointEngine

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/self")
def self_report():
    """CÔNG KHAI (Phase 7): bản cài tự khai — chỉ true/false + tuổi nhịp tim, không lộ giá trị."""
    from fastapi.responses import JSONResponse

    from app.services.heartbeat import self_report as _report
    rep = _report()
    # "down" (mất CSDL/Redis) → 503 để healthcheck của container/nền tảng bắt được
    return JSONResponse(rep, status_code=503 if rep["status"] == "down" else 200)


@router.get("/status")
async def system_status(_: User = Depends(require_admin)):
    """Overall system health report. Yêu cầu admin — lộ pipeline/workspace data nhạy cảm (giống /quota, /circuits, /dlq)."""
    monitor = SystemHealthMonitor()
    return await monitor.get_full_report()


@router.get("/quota")
async def get_api_quotas(_: User = Depends(require_admin)):
    """Get real-time API quota limits. Yêu cầu admin — lộ credit balance các API."""
    from app.services.quota_tracker_service import QuotaTrackerService
    return await QuotaTrackerService.get_all_quotas()


@router.get("/quota-history")
async def get_api_health_history(_: User = Depends(require_admin)):
    """
    Latest persisted API health/quota check per service — written by the
    daily 08:30 ICT `auto_check_quotas` job (all ~12 3rd-party integrations,
    see app/services/api_health_service.py + quota_tracker_service.py).

    Unlike GET /quota (2 services, on-demand, legacy shape kept for the
    Hướng dẫn/guide page widget), this reflects the LAST RECORDED run of the
    full sweep — proactive, no need to click "Test" manually. Yêu cầu admin
    — lộ credit balance/API state.
    """
    from app.models.database import SessionLocal
    from app.models.api_health import ApiHealthCheck
    from sqlalchemy import func

    db = SessionLocal()
    try:
        # Bản ghi mới nhất cho mỗi service (subquery max(checked_at) theo service)
        subq = (
            db.query(
                ApiHealthCheck.service,
                func.max(ApiHealthCheck.checked_at).label("max_checked_at"),
            )
            .group_by(ApiHealthCheck.service)
            .subquery()
        )
        rows = (
            db.query(ApiHealthCheck)
            .join(
                subq,
                (ApiHealthCheck.service == subq.c.service)
                & (ApiHealthCheck.checked_at == subq.c.max_checked_at),
            )
            .order_by(ApiHealthCheck.service)
            .all()
        )
        return {
            "services": [
                {
                    "service": r.service,
                    "configured": r.configured,
                    "connected": r.connected,
                    "message": r.message,
                    "detail": r.detail,
                    "checked_at": r.checked_at.isoformat() if r.checked_at else None,
                }
                for r in rows
            ]
        }
    except Exception as e:
        # Bảng có thể chưa tồn tại (job chưa chạy lần nào) — degrade gracefully.
        logger.warning("quota-history query failed: %s", e)
        return {"services": []}
    finally:
        db.close()


@router.get("/circuits")
async def circuit_status(_: User = Depends(require_admin)):
    """Circuit breaker state for all APIs. Yêu cầu admin — lộ failure counts + API state."""
    results = []
    for api_name in API_CIRCUIT_CONFIG:
        cb = CircuitBreaker.for_api(api_name)
        results.append(cb.get_info())
    return results


@router.post("/circuits/{api_name}/reset")
async def reset_circuit(api_name: str, _: User = Depends(require_superadmin)):
    """Manually reset a circuit breaker to CLOSED. Yêu cầu superadmin — thao tác ảnh hưởng toàn hệ thống."""
    if api_name not in API_CIRCUIT_CONFIG:
        return {"error": f"Unknown API: {api_name}"}
    cb = CircuitBreaker.for_api(api_name)
    cb.reset()
    return {"success": True, "api_name": api_name, "state": "closed"}


@router.get("/dlq")
async def dlq_status(_: User = Depends(require_admin)):
    """Dead letter queue stats + tasks. Yêu cầu admin — có thể chứa data nhạy cảm từ failed tasks."""
    dlq = DeadLetterQueue(get_redis())
    stats = await dlq.get_stats()
    tasks = await dlq.get_all()
    return {"stats": stats, "tasks": tasks[:50]}


@router.post("/dlq/{task_id}/retry")
async def dlq_retry(task_id: str, _: User = Depends(require_superadmin)):
    """Manually retry a DLQ task. Yêu cầu superadmin — có thể trigger lại task gây lỗi."""
    dlq = DeadLetterQueue(get_redis())
    return await dlq.retry_manual(task_id)


@router.post("/dlq/{task_id}/dismiss")
async def dlq_dismiss(task_id: str, _: User = Depends(require_admin)):
    """Dismiss a DLQ task (mark as handled). Yêu cầu admin."""
    dlq = DeadLetterQueue(get_redis())
    await dlq.dismiss(task_id)
    return {"success": True}


@router.get("/pipelines")
async def list_pipelines(workspace_id: int = None, status: str = None, _: User = Depends(require_admin)):
    """List active and recent pipelines. Yêu cầu admin."""
    engine = CheckpointEngine()
    return await engine.list_pipelines(workspace_id, status)


@router.get("/pipelines/{pipeline_id}")
async def get_pipeline(pipeline_id: str, _: User = Depends(require_admin)):
    """Get detailed pipeline checkpoint. Yêu cầu admin."""
    engine = CheckpointEngine()
    cp = await engine.get_pipeline(pipeline_id)
    if not cp:
        return {"error": "Pipeline not found"}
    return cp


@router.post("/startup-check")
async def trigger_startup_check(_: User = Depends(require_superadmin)):
    """Manually trigger startup health check. Yêu cầu superadmin — chạy lại init check toàn hệ thống."""
    return await run_startup_health_check()


@router.get("/detailed")
async def detailed_health_check(_: User = Depends(require_superadmin)):
    """
    Full infrastructure health — superadmin only.
    Checks PostgreSQL, Redis, Celery workers, disk, and last DB backup.
    Backup freshness is read from /backups/last_backup_epoch IF a backup
    sidecar writes it; otherwise reported as 'managed_externally' (backups are
    handled at the Coolify/infra level, not by the app).
    """
    import time
    import shutil
    from datetime import datetime, timezone

    from sqlalchemy import text as _text
    from app.models.database import SessionLocal

    health: dict = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "overall": "ok",
        "checks": {},
    }

    def _degrade(level: str = "degraded"):
        # critical outranks degraded
        if level == "critical" or health["overall"] != "critical":
            health["overall"] = level

    # PostgreSQL
    db = SessionLocal()
    try:
        db.execute(_text("SELECT 1"))
        health["checks"]["postgres"] = {"status": "ok"}
    except Exception as e:
        health["checks"]["postgres"] = {"status": "error", "detail": str(e)[:200]}
        _degrade("critical")
    finally:
        db.close()

    # Redis
    try:
        get_redis().ping()
        health["checks"]["redis"] = {"status": "ok"}
    except Exception as e:
        health["checks"]["redis"] = {"status": "error", "detail": str(e)[:200]}
        _degrade("critical")

    # Celery remote control is blocking; keep it off the API event loop.
    import asyncio
    from starlette.concurrency import run_in_threadpool
    from app.services.worker_readiness import diagnostic, inspect_worker_readiness
    from app.backlink_catalog.fetch_service import periodic_enabled

    periodic = False
    try:
        periodic = periodic_enabled()
        from app.celery_app import celery_app
        celery_health = await asyncio.wait_for(
            run_in_threadpool(inspect_worker_readiness, celery_app, periodic_enabled=periodic),
            timeout=10,
        )
    except (ImportError, ValueError):
        celery_health = diagnostic("not_configured", periodic)
    except Exception:
        celery_health = diagnostic("unreachable", periodic)
    health["checks"]["celery"] = celery_health
    if celery_health["status"] != "ok":
        _degrade("degraded")

    # Disk
    try:
        disk = shutil.disk_usage("/")
        pct = round((disk.used / disk.total) * 100, 1)
        health["checks"]["disk"] = {
            "status": "ok" if pct < 80 else ("warning" if pct < 90 else "error"),
            "used_percent": pct,
            "free_gb": round(disk.free / (1024 ** 3), 1),
        }
        if pct >= 90:
            _degrade("critical")
        elif pct >= 80:
            _degrade("degraded")
    except Exception as e:
        health["checks"]["disk"] = {"status": "unknown", "detail": str(e)[:200]}

    # Key encryption — GSC OAuth tokens + workspace secrets at rest
    try:
        from app.core.key_manager import key_manager
        plaintext_tokens = key_manager.count_plaintext_tokens()
        health["checks"]["key_encryption"] = {
            "status": "ok" if key_manager.encryption_enabled else "critical",
            "encryption_enabled": key_manager.encryption_enabled,
            "plaintext_gsc_tokens_remaining": plaintext_tokens,
            "detail": (
                None if key_manager.encryption_enabled
                else "KEY_ENCRYPTION_SECRET not set — GSC tokens + workspace secrets stored as plain JSON"
            ),
        }
        if not key_manager.encryption_enabled:
            _degrade("critical")
        elif plaintext_tokens:
            _degrade("degraded")
    except Exception as e:
        health["checks"]["key_encryption"] = {"status": "unknown", "detail": str(e)[:200]}

    # Last DB backup (best-effort; backups are infra-managed)
    try:
        with open("/backups/last_backup_epoch") as f:
            epoch = int(f.read().strip())
        hours = (time.time() - epoch) / 3600
        health["checks"]["backup"] = {
            "status": "ok" if hours < 25 else "warning",
            "last_backup_hours_ago": round(hours, 1),
            "last_backup_at": datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(),
        }
        if hours >= 25:
            _degrade("degraded")
    except Exception:
        health["checks"]["backup"] = {
            "status": "managed_externally",
            "detail": "No app-level backup record; DB backups handled at Coolify/infra level.",
        }

    return health
