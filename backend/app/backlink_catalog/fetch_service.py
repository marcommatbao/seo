"""Transaction-owned durable jobs. No startup/config/broker/database imports."""
import hashlib
import json
import time
from uuid import uuid4
from sqlalchemy import select, update, func, or_, and_
from .fetch_models import Admission, Job, Outbox, Capture
from .fetch_contracts import JobView, CaptureView, StoredEvidenceResponse
from .evidence_parser import _display

ACTIVE_CAP = 3
HOURLY_CAP = 10
LEASE_SECONDS = 60
MAX_ATTEMPTS = 3


class Conflict(Exception):
    pass


class Missing(Exception):
    pass


def clock():
    return int(time.time())


def lock_workspace(db, workspace_id):
    # Atomic first-row creation, then a write lock held through admission commit.
    # PostgreSQL READ COMMITTED: competing admissions serialize on this row.
    dialect = db.bind.dialect.name
    if dialect == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert
    elif dialect == 'sqlite':
        from sqlalchemy.dialects.sqlite import insert
    else:
        raise Conflict('unsupported_evidence_database')
    db.execute(insert(Admission).values(workspace_id=workspace_id, revision=0)
               .on_conflict_do_nothing(index_elements=['workspace_id']))
    db.execute(update(Admission).where(Admission.workspace_id == workspace_id)
               .values(revision=Admission.revision + 1))


def load(db, workspace_id, job_id):
    job = db.scalar(select(Job).where(Job.workspace_id == workspace_id, Job.id == job_id))
    if job is None:
        raise Missing()
    return job


def view(db, job):
    values = {k: getattr(job, k) for k in JobView.model_fields
              if k not in ('capture_id', 'source_url', 'target_url', 'target_digest')}
    values.update(source_url=_display(job.source_url), target_url=_display(job.target_url),
                  target_digest=hashlib.sha256(job.target_url.encode()).hexdigest())
    values['capture_id'] = db.scalar(select(Capture.id).where(Capture.job_id == job.id,
                                                           Capture.workspace_id == job.workspace_id))
    return JobView(**values)


def capture_view(row):
    return CaptureView(id=row.id, job_id=row.job_id, workspace_id=row.workspace_id,
        actor_id=row.actor_id, stored_at=row.stored_at, transport_method='dns_pinned_http/v1',
        result=StoredEvidenceResponse.model_validate_json(json.dumps(row.result)))


def admit(db, workspace_id, actor_id, request, now=None):
    now = clock() if now is None else now
    lock_workspace(db, workspace_id)
    digest = hashlib.sha256(json.dumps(request.model_dump(exclude={'idempotency_key'}),
        sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    existing = db.scalar(select(Job).where(Job.workspace_id == workspace_id,
                                         Job.idempotency_key == request.idempotency_key))
    if existing:
        if existing.payload_digest != digest:
            raise Conflict('idempotency_payload_conflict')
        return existing
    active = db.scalar(select(func.count()).select_from(Job).where(Job.workspace_id == workspace_id,
        Job.state.in_(['queued', 'running'])))
    recent = db.scalar(select(func.count()).select_from(Job).where(Job.workspace_id == workspace_id,
        Job.created_at > now - 3600))
    if active >= ACTIVE_CAP:
        raise Conflict('evidence_active_limit')
    if recent >= HOURLY_CAP:
        raise Conflict('evidence_rate_limit')
    job = Job(id=str(uuid4()), workspace_id=workspace_id, actor_id=actor_id,
        idempotency_key=request.idempotency_key, payload_digest=digest,
        source_url=request.source_url, target_url=request.target_url, terms_reviewed=True,
        created_at=now, updated_at=now, state='queued', attempts=0)
    db.add(job)
    db.flush()
    db.add(Outbox(job_id=job.id))
    db.flush()
    return job


def cancel(db, workspace_id, job_id, now=None):
    load(db, workspace_id, job_id)
    db.execute(update(Job).where(Job.id == job_id, Job.workspace_id == workspace_id,
        Job.state.in_(['queued', 'running'])).values(state='cancelled', reason='cancelled_by_admin',
        updated_at=clock() if now is None else now, lease_until=None), execution_options={'synchronize_session': False})
    db.expire_all()
    return load(db, workspace_id, job_id)


def revoke(db, workspace_id, job_id):
    load(db, workspace_id, job_id)
    db.execute(update(Job).where(Job.id == job_id, Job.workspace_id == workspace_id)
               .values(terms_reviewed=False), execution_options={'synchronize_session': False})
    return cancel(db, workspace_id, job_id)


def claim(db, job_id, now=None):
    now = clock() if now is None else now
    eligible = or_(Job.state == 'queued', and_(Job.state == 'running', Job.lease_until <= now))
    db.execute(update(Job).where(Job.id == job_id, eligible, Job.attempts >= MAX_ATTEMPTS)
        .values(state='failed', reason='attempt_limit', updated_at=now, lease_until=None))
    row = db.execute(update(Job).where(Job.id == job_id, eligible, Job.attempts < MAX_ATTEMPTS)
        .values(state='running', attempts=Job.attempts + 1, lease_until=now + LEASE_SECONDS,
                updated_at=now, reason=None).returning(Job.id)).first()
    db.commit()
    if row is None:
        return None
    db.expire_all()
    return db.get(Job, job_id)


def finish(db, job_id, attempt, result=None, reason=None, now=None):
    now = clock() if now is None else now
    validated = StoredEvidenceResponse.model_validate(result).model_dump(mode='json') if result is not None else None
    if validated is not None and (len(validated['matches']) > 20 or
                                 len(json.dumps(validated).encode()) > 65536):
        raise ValueError('evidence_result_limit')
    state = ('succeeded' if validated['state'] in ('present_in_supplied_document',
             'absent_in_complete_static_document') else 'unverifiable') if validated else 'failed'
    if reason == 'authorization_revoked':
        key = db.scalar(select(Job.idempotency_key).where(Job.id == job_id))
        if key and key.startswith('schedule:'):
            state = 'cancelled'
    # CAS also checks live lease and consent. Cancellation/old attempts cannot win.
    row = db.execute(update(Job).where(Job.id == job_id, Job.state == 'running',
        Job.attempts == attempt, Job.lease_until > now, Job.terms_reviewed.is_(True))
        .values(state=state, updated_at=now, lease_until=None, reason=reason)
        .returning(Job.workspace_id, Job.actor_id)).first()
    if row and validated is not None:
        db.add(Capture(id=str(uuid4()), job_id=job_id, workspace_id=row.workspace_id,
                       actor_id=row.actor_id, stored_at=now, result=validated))
    db.commit()
    return row is not None


def dispatch_pending(db, workspace_id, send, limit=20):
    """Explicit admin repair. Duplicate sends safe; outbox retained for audit."""
    now = clock()
    ids = list(db.scalars(select(Job.id).join(Outbox, Outbox.job_id == Job.id).where(
        Job.workspace_id == workspace_id, or_(Job.state == 'queued',
        and_(Job.state == 'running', Job.lease_until <= now)))
        .order_by(Job.created_at, Job.id).limit(limit)))
    db.commit()  # No broker operation inside a DB transaction.
    sent = 0
    for job_id in ids:
        try:
            send(job_id)
        except Exception:
            continue  # Durable queued/expired work remains repairable, no error text.
        db.execute(update(Outbox).where(Outbox.job_id == job_id).values(sent_at=clock()))
        db.commit()
        sent += 1
    return {'examined': len(ids), 'dispatched': sent}


# Schedule slots are UTC epoch seconds, independent of Beat's display timezone.
def schedule_view(row):
    from .fetch_contracts import ScheduleView
    values = {k: getattr(row, k) for k in ScheduleView.model_fields if k != 'target_digest'}
    values.update(source_url=_display(row.source_url), target_url=_display(row.target_url),
                  target_digest=hashlib.sha256(row.target_url.encode()).hexdigest())
    return ScheduleView(**values)


def create_schedule(db, workspace_id, actor_id, request, now=None):
    from .fetch_models import Schedule
    now = clock() if now is None else now
    row = Schedule(id=str(uuid4()), workspace_id=workspace_id, actor_id=actor_id,
        source_url=request.source_url, target_url=request.target_url,
        terms_reviewed=True, enabled=request.enabled, version=1,
        interval_seconds=request.interval_seconds, next_due=now + request.interval_seconds,
        retry_after=0, created_at=now, updated_at=now)
    db.add(row)
    db.flush()
    return row


def patch_schedule(db, workspace_id, schedule_id, actor_id, request):
    from .fetch_models import Schedule
    row = db.scalar(select(Schedule).where(Schedule.id == schedule_id,
        Schedule.workspace_id == workspace_id).with_for_update())
    if row is None:
        raise Missing()
    if row.version != request.expected_version:
        raise Conflict('schedule_version_conflict')
    if request.enabled and not request.terms_reviewed:
        raise Conflict('terms_required')
    # Lock serializes patch against tick and worker's final capture transaction.
    db.execute(update(Schedule).where(Schedule.id == row.id,
        Schedule.version == request.expected_version).values(enabled=request.enabled,
        terms_reviewed=request.terms_reviewed, actor_id=actor_id,
        version=Schedule.version + 1, updated_at=clock()))
    db.expire_all()
    return db.get(Schedule, schedule_id)


def schedule_consent(db, job, lock=False):
    from .fetch_models import Schedule
    if not job.idempotency_key.startswith('schedule:'):
        return True
    _, schedule_id, revision, slot = job.idempotency_key.split(':')
    query = select(Schedule).where(Schedule.id == schedule_id,
        Schedule.workspace_id == job.workspace_id)
    row = db.scalar(query.with_for_update() if lock else query)
    return bool(row and row.enabled and row.terms_reviewed and row.version == int(revision))


def periodic_enabled():
    import os
    value = os.environ.get('BL3_PERIODIC_TICK_ENABLED', 'false')
    if value not in ('true', 'false'):
        raise ValueError('BL3_PERIODIC_TICK_ENABLED must be true or false')
    return value == 'true'


def tick(session_factory, send, authorize, now=None):
    if not periodic_enabled():
        return {'examined': 0, 'admitted': 0}
    from .fetch_models import Schedule
    from .fetch_contracts import JobRequest
    now = clock() if now is None else now
    admitted = 0
    workspaces = set()
    with session_factory() as db:
        rows = list(db.scalars(select(Schedule).where(Schedule.enabled.is_(True),
            Schedule.terms_reviewed.is_(True), Schedule.next_due <= now,
            Schedule.retry_after <= now).order_by(Schedule.next_due, Schedule.id)
            .limit(20).with_for_update(skip_locked=True)))
        for row in rows:
            if not authorize(db, row):
                row.enabled = False
                row.version += 1
                row.updated_at = now
                continue
            key = f'schedule:{row.id}:{row.version}:{row.next_due}'
            try:
                with db.begin_nested():
                    admit(db, row.workspace_id, row.actor_id, JobRequest(
                        source_url=row.source_url, target_url=row.target_url,
                        terms_reviewed=True, idempotency_key=key), now)
            except Conflict:
                row.retry_after = now + 3600
                continue
            admitted += 1
            workspaces.add(row.workspace_id)
            row.next_due += ((now - row.next_due) // row.interval_seconds + 1) * row.interval_seconds
            row.retry_after = 0
            row.updated_at = now
        examined = len(rows)
        db.commit()
        for workspace_id in workspaces:
            dispatch_pending(db, workspace_id, send)
    return {'examined': examined, 'admitted': admitted}
