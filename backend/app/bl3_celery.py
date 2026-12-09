"""Restricted worker registry: no general tasks, heartbeat writes, or Beat."""
from app.core.log_filter import install_global_masking
install_global_masking()

from celery import Celery
from app.config import get_settings
from app.backlink_catalog.queue_config import queue_name, DEDICATED_QUEUE
from app.backlink_catalog.fetch_worker import register_tasks
from app.backlink_catalog.fetch_service import periodic_enabled

if queue_name() != DEDICATED_QUEUE or periodic_enabled():
    raise ValueError('Dedicated BL3 queue and disabled periodic tick required')
s = get_settings()
celery_app = Celery('bl3_only', broker=s.CELERY_BROKER_URL, backend=s.CELERY_RESULT_BACKEND)
celery_app.conf.update(
    task_default_queue=DEDICATED_QUEUE, task_serializer='json',
    result_serializer='json', accept_content=['json'],
    worker_prefetch_multiplier=1, worker_enable_remote_control=True,
    broker_connection_timeout=3, broker_connection_retry_on_startup=False,
    beat_schedule={}, task_routes={
        'app.backlink_catalog.fetch_worker.run_job': {'queue': DEDICATED_QUEUE}},
)
register_tasks(celery_app)
