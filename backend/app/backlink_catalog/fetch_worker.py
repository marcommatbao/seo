"""Existing Celery execution, isolated core injectable for offline tests."""
from .queue_config import queue_name
import asyncio
from dataclasses import asdict
from datetime import datetime, timezone
from sqlalchemy import text
from . import fetch_service as service
from .safe_fetch import fetch_and_analyze, FetchPolicy
from .fetch_models import Job


def authorized(db, job):
    # Read only required identity/account fields. No secret-bearing ORM loads,
    # workspace activation, provider checks or lifecycle helper writes.
    row = db.execute(text('''SELECT u.is_active, u.role, u.account_id AS user_account,
        w.account_id AS workspace_account, a.status, a.trial_ends_at, a.paid_until
        FROM users u JOIN workspaces w ON w.id = :workspace_id
        JOIN accounts a ON a.id = w.account_id WHERE u.id = :actor_id'''),
        {'workspace_id': job.workspace_id, 'actor_id': job.actor_id}).mappings().first()
    if not row or not row['is_active'] or row['role'] not in ('admin', 'superadmin'):
        return False
    if row['role'] != 'superadmin' and row['user_account'] != row['workspace_account']:
        return False
    if row['status'] not in ('trial', 'active'):
        return False
    expiry = row['trial_ends_at'] if row['status'] == 'trial' else row['paid_until']
    if expiry:
        if isinstance(expiry, str):
            expiry = datetime.fromisoformat(expiry)
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            return False
    return job.terms_reviewed is True


def execute(job_id, session_factory, fetch=fetch_and_analyze, authorize=authorized):
    with session_factory() as db:
        job = service.claim(db, job_id)
        if job is None:
            return
        attempt = job.attempts
        try:
            if not authorize(db, job) or not service.schedule_consent(db, job):
                db.rollback()
                service.finish(db, job_id, attempt, reason='authorization_revoked')
                return
            source, target = job.source_url, job.target_url
            db.rollback()  # Never hold transaction/connection during network IO.
            result = asyncio.run(fetch(source, target, FetchPolicy(terms_reviewed=True)))
            # Refresh consent and identity after bounded fetch; cancellation wins CAS.
            db.expire_all()
            current = db.get(Job, job_id)
            if not current or not authorize(db, current) or not service.schedule_consent(db, current, lock=True):
                db.rollback()
                service.finish(db, job_id, attempt, reason='authorization_revoked')
                return
            service.finish(db, job_id, attempt, result=asdict(result))
        except Exception:
            db.rollback()
            # No exception text (may contain URLs/SQL). A hard kill leaves a lease
            # which explicit dispatch repair can reclaim up to MAX_ATTEMPTS.
            service.finish(db, job_id, attempt, reason='worker_failure')


def register_tasks(app):
    @app.task(name='app.backlink_catalog.fetch_worker.run_job', queue=queue_name(),
              soft_time_limit=40, time_limit=50, acks_late=True, reject_on_worker_lost=True)
    def run_job(job_id):
        from app.models.database import SessionLocal
        execute(job_id, SessionLocal)

    if service.periodic_enabled():
        @app.task(name='app.backlink_catalog.fetch_worker.periodic_tick',
                  soft_time_limit=40, time_limit=50, acks_late=True)
        def periodic_tick():
            from app.models.database import SessionLocal
            def send(job_id):
                app.send_task('app.backlink_catalog.fetch_worker.run_job',
                              args=[job_id], queue=queue_name())
            return service.tick(SessionLocal, send, authorized)
        schedule = dict(app.conf.beat_schedule or {})
        schedule['bl3-periodic-tick'] = dict(
            task='app.backlink_catalog.fetch_worker.periodic_tick', schedule=60.0,
            options={'queue': queue_name()})
        app.conf.beat_schedule = schedule
