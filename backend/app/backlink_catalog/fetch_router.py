"""Workspace guards supplied by the existing catalog router."""
from .queue_config import queue_name
from fastapi import APIRouter, Depends, Request, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from . import fetch_service as service
from .fetch_models import Job, Capture, Schedule
from .fetch_contracts import JobRequest, JobView, CaptureView, ScheduleRequest, SchedulePatch, ScheduleView
from .evidence_api import SafeValidationRoute


def send_job(job_id):
    # Lazy import: reading evidence never initializes config/broker.
    from app.celery_app import celery_app
    if celery_app is None:
        raise RuntimeError('queue_unavailable')
    celery_app.send_task('app.backlink_catalog.fetch_worker.run_job', args=[job_id], queue=queue_name())


def create_fetch_router(get_db, access, writer, body, send=send_job):
    router = APIRouter(prefix='/{workspace_id}/evidence', route_class=SafeValidationRoute)

    def mutate(db, fn):
        try:
            value = service.view(db, fn())
            db.commit()
            return value
        except service.Missing:
            db.rollback()
            raise HTTPException(404, 'evidence_not_found') from None
        except service.Conflict as exc:
            db.rollback()
            raise HTTPException(409, str(exc)) from None
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(409, 'evidence_transaction_conflict') from None

    @router.post('/jobs', response_model=JobView)
    async def create(workspace_id: int, request: Request, user=Depends(writer), db=Depends(get_db)):
        data = await body(request, JobRequest)
        if data.idempotency_key.startswith('schedule:'):
            raise HTTPException(422, 'reserved_idempotency_key')
        value = mutate(db, lambda: service.admit(db, workspace_id, user.id, data))
        try:
            service.dispatch_pending(db, workspace_id, send)
        except SQLAlchemyError:
            db.rollback()  # Job already committed; repair endpoint remains available.
        return value

    @router.get('/jobs', response_model=list[JobView])
    def jobs(workspace_id: int, limit: int = Query(20, ge=1, le=100),
             offset: int = Query(0, ge=0, le=10000), user=Depends(access), db=Depends(get_db)):
        return [service.view(db, j) for j in db.scalars(select(Job).where(Job.workspace_id == workspace_id)
            .order_by(Job.created_at.desc(), Job.id).offset(offset).limit(limit))]

    @router.post('/jobs/dispatch-pending')
    def dispatch(workspace_id: int, user=Depends(writer), db=Depends(get_db)):
        try:
            return service.dispatch_pending(db, workspace_id, send)
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(409, 'evidence_transaction_conflict') from None

    @router.get('/jobs/{job_id}', response_model=JobView)
    def detail(workspace_id: int, job_id: str, user=Depends(access), db=Depends(get_db)):
        try:
            return service.view(db, service.load(db, workspace_id, job_id))
        except service.Missing:
            raise HTTPException(404, 'evidence_not_found') from None

    @router.post('/jobs/{job_id}/cancel', response_model=JobView)
    def cancel(workspace_id: int, job_id: str, user=Depends(writer), db=Depends(get_db)):
        return mutate(db, lambda: service.cancel(db, workspace_id, job_id))

    @router.post('/jobs/{job_id}/revoke-terms', response_model=JobView)
    def revoke(workspace_id: int, job_id: str, user=Depends(writer), db=Depends(get_db)):
        return mutate(db, lambda: service.revoke(db, workspace_id, job_id))

    @router.get('/captures', response_model=list[CaptureView])
    def captures(workspace_id: int, limit: int = Query(20, ge=1, le=100),
                 offset: int = Query(0, ge=0, le=10000), user=Depends(access), db=Depends(get_db)):
        return [service.capture_view(c) for c in db.scalars(select(Capture).where(
            Capture.workspace_id == workspace_id).order_by(Capture.stored_at.desc(), Capture.id)
            .offset(offset).limit(limit))]

    @router.get('/captures/{capture_id}', response_model=CaptureView)
    def capture(workspace_id: int, capture_id: str, user=Depends(access), db=Depends(get_db)):
        row = db.scalar(select(Capture).where(Capture.workspace_id == workspace_id, Capture.id == capture_id))
        if row is None:
            raise HTTPException(404, 'evidence_not_found')
        return service.capture_view(row)

    def schedule_mutate(db, operation):
        try:
            value = service.schedule_view(operation())
            db.commit()
            return value
        except service.Missing:
            db.rollback()
            raise HTTPException(404, 'evidence_not_found') from None
        except service.Conflict as exc:
            db.rollback()
            raise HTTPException(409, str(exc)) from None
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(409, 'evidence_transaction_conflict') from None

    @router.get('/schedules', response_model=list[ScheduleView])
    def schedules(workspace_id: int, limit: int = Query(20, ge=1, le=100),
                  offset: int = Query(0, ge=0, le=10000), user=Depends(writer), db=Depends(get_db)):
        return [service.schedule_view(row) for row in db.scalars(select(Schedule).where(
            Schedule.workspace_id == workspace_id).order_by(Schedule.created_at, Schedule.id)
            .offset(offset).limit(limit))]

    @router.post('/schedules', response_model=ScheduleView)
    async def schedule_create(workspace_id: int, request: Request, user=Depends(writer), db=Depends(get_db)):
        data = await body(request, ScheduleRequest)
        return schedule_mutate(db, lambda: service.create_schedule(db, workspace_id, user.id, data))

    @router.patch('/schedules/{schedule_id}', response_model=ScheduleView)
    async def schedule_patch(workspace_id: int, schedule_id: str, request: Request,
                             user=Depends(writer), db=Depends(get_db)):
        data = await body(request, SchedulePatch)
        return schedule_mutate(db, lambda: service.patch_schedule(db, workspace_id, schedule_id, user.id, data))

    return router
