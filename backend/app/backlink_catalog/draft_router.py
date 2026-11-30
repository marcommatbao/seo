"""Reuse catalog authentication, admin writer and bounded request decoder."""
from fastapi import APIRouter, Depends, HTTPException, Query, Path, Request
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from .draft_contracts import DraftWrite, Decision, Action, Observation
from .draft_models import DraftCurrent
from . import draft_service as service
from .service import Missing, Conflict


def create_draft_router(get_db, access, writer, body):
    router = APIRouter()

    def execute(db, operation, mutation=False):
        try:
            result = operation()
            if mutation:
                db.commit()
            return result
        except Missing:
            db.rollback()
            raise HTTPException(404, 'draft_not_found') from None
        except Conflict as exc:
            db.rollback()
            raise HTTPException(409, str(exc)) from None
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(409, 'draft_transaction_conflict') from None
        except Exception:
            db.rollback()
            raise

    @router.get('/{workspace_id}/drafts')
    def listing(workspace_id: int, limit: int = Query(50, ge=1, le=100),
                offset: int = Query(0, ge=0, le=10000), user=Depends(access), db=Depends(get_db)):
        ids = db.scalars(select(DraftCurrent.id).where(DraftCurrent.workspace_id == workspace_id)
            .order_by(DraftCurrent.id).limit(limit).offset(offset)).all()
        return execute(db, lambda: [service.read(db, workspace_id, i) for i in ids])

    @router.post('/{workspace_id}/drafts')
    async def create(workspace_id: int, request: Request, user=Depends(writer), db=Depends(get_db)):
        data = await body(request, DraftWrite)
        return execute(db, lambda: service.write(db, workspace_id, user.id, data), True)

    @router.put('/{workspace_id}/drafts/{pack_id}')
    async def revise(workspace_id: int, pack_id: str, request: Request, user=Depends(writer), db=Depends(get_db)):
        data = await body(request, DraftWrite)
        return execute(db, lambda: service.write(db, workspace_id, user.id, data, pack_id), True)

    @router.get('/{workspace_id}/drafts/{pack_id}')
    def current(workspace_id: int, pack_id: str, user=Depends(access), db=Depends(get_db)):
        return execute(db, lambda: service.read(db, workspace_id, pack_id))

    @router.get('/{workspace_id}/drafts/{pack_id}/versions/{version}')
    def revision(workspace_id: int, pack_id: str, version: int = Path(ge=1, le=2147483647), user=Depends(access), db=Depends(get_db)):
        return execute(db, lambda: service.read(db, workspace_id, pack_id, version))

    @router.get('/{workspace_id}/drafts/{pack_id}/history')
    def history(workspace_id: int, pack_id: str, limit: int = Query(50, ge=1, le=100),
                offset: int = Query(0, ge=0, le=10000), user=Depends(access), db=Depends(get_db)):
        return execute(db, lambda: service.history(db, workspace_id, pack_id, limit, offset))

    def register(name, schema, kind):
        async def record(workspace_id: int, pack_id: str, request: Request, user=Depends(writer), db=Depends(get_db)):
            data = await body(request, schema)
            return execute(db, lambda: service.record(db, workspace_id, user.id, pack_id, data, kind), True)
        router.add_api_route('/{workspace_id}/drafts/{pack_id}/'+name, record, methods=['POST'])
    register('decisions', Decision, 'decision')
    register('actions', Action, 'action')
    register('observations', Observation, 'observation')
    return router
