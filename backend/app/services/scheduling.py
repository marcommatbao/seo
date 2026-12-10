"""Read-only worker evidence and canonical schedule times; no runtime activation."""
from datetime import datetime, timezone
from fastapi import HTTPException

PUBLISH_TASK = 'app.tasks.publish_scheduled_article'
PUBLISH_QUEUE = 'critical'


def utc_time(value):
    if value.tzinfo is None or value.utcoffset() is None:
        raise HTTPException(422, detail={'code': 'SCHEDULE_TIMEZONE_REQUIRED'})
    return value.astimezone(timezone.utc)


def stored_time(value):
    # Article uses timezone-naive DateTime: its storage convention is UTC.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def capability(app):
    result = dict(ready=False, code='PUBLISH_WORKER_UNAVAILABLE', task=PUBLISH_TASK, queue=PUBLISH_QUEUE)
    if app is None:
        return result
    try:
        inspector = app.control.inspect(timeout=2)
        ping = inspector.ping() or {}
        tasks = inspector.registered() or {}
        queues = inspector.active_queues() or {}
        result['ready'] = any(
            reply.get('ok') == 'pong' and PUBLISH_TASK in tasks.get(worker, [])
            and any(q.get('name') == PUBLISH_QUEUE for q in queues.get(worker, []))
            for worker, reply in ping.items()
        )
        if result['ready']:
            result['code'] = 'PUBLISH_WORKER_READY'
    except Exception:
        pass  # Never expose broker URLs, worker names or raw control errors.
    return result


def require_capability(app):
    result = capability(app)
    if not result['ready']:
        raise HTTPException(503, detail={'code': result['code']})
    return result
