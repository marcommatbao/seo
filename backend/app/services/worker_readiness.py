"""Read-only Celery remote-control diagnostics; no settings or task imports."""

from app.backlink_catalog.queue_config import queue_name

RUN_JOB = "app.backlink_catalog.fetch_worker.run_job"
PERIODIC_TICK = "app.backlink_catalog.fetch_worker.periodic_tick"
CONTROL_TIMEOUT = 2


def diagnostic(reason, periodic_enabled=False, workers=None, capabilities=None):
    workers = workers or []
    return {
        "status": {"ready": "ok", "ready_partial": "warning", "not_configured": "unknown"}.get(reason, "error"),
        "reason_code": reason,
        "worker_count": len(workers),
        "workers": workers,
        "capabilities": capabilities or {
            "run_job": False, "periodic_tick": False,
            "periodic_enabled": periodic_enabled, "beat": "not_verified",
        },
    }


def inspect_worker_readiness(app, *, periodic_enabled=False):
    """Only ping/registered/active_queues broadcasts on the existing app's broker.

    Each reply collection waits at most two seconds; connection retries disabled.
    Transport connect/read/write bounds also protect broker setup and publishing.
    A quiet broker cannot distinguish stopped workers from disabled remote control.
    """
    if app is None:
        return diagnostic("not_configured", periodic_enabled)
    try:
        with app.connection_for_write(
            connect_timeout=CONTROL_TIMEOUT,
            transport_options={"socket_connect_timeout": CONTROL_TIMEOUT,
                               "socket_timeout": CONTROL_TIMEOUT,
                               "max_retries": 0},
        ) as connection:
            connection.ensure_connection(max_retries=0, timeout=CONTROL_TIMEOUT)
            inspector = app.control.inspect(timeout=CONTROL_TIMEOUT, connection=connection)
            pong = inspector.ping() or {}
            workers = sorted(name for name, reply in pong.items()
                             if isinstance(reply, dict) and reply.get("ok") == "pong")
            if not workers:
                return diagnostic("no_workers", periodic_enabled)
            registered = inspector.registered() or {}
            queues = inspector.active_queues() or {}
            run_workers, tick_workers = [], []
            for name in workers:
                tasks = registered.get(name) or []
                consumes = any(isinstance(q, dict) and q.get("name") == queue_name()
                               for q in queues.get(name) or [])
                if consumes and RUN_JOB in tasks:
                    run_workers.append(name)
                if consumes and PERIODIC_TICK in tasks:
                    tick_workers.append(name)
            capabilities = {
                "run_job": bool(run_workers), "run_job_workers": run_workers,
                "periodic_tick": bool(tick_workers), "periodic_tick_workers": tick_workers,
                "periodic_enabled": periodic_enabled, "beat": "not_verified",
            }
            ready = bool(run_workers) and (not periodic_enabled or bool(tick_workers))
            return diagnostic("ready" if ready else "ready_partial", periodic_enabled,
                              workers, capabilities)
    except Exception:
        # Broker exceptions may embed credentials/URLs. Never log or return them.
        return diagnostic("unreachable", periodic_enabled)
