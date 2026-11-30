"""Installed through existing catalog factory; shares injected authorization."""
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from sqlalchemy.exc import SQLAlchemyError
from .brand_contracts import BrandView, BrandWrite
from . import brand_service
from .service import Missing, Conflict


def create_brand_router(get_db, access, writer, body):
    router = APIRouter()

    def fetch(db, workspace, version=None):
        try:
            return brand_service.read(db, workspace, version)
        except Missing:
            raise HTTPException(404, 'brand_profile_not_found') from None

    @router.get('/{workspace_id}/brand-profile', response_model=BrandView)
    def current(workspace_id: int, user=Depends(access), db=Depends(get_db)):
        return fetch(db, workspace_id)

    @router.get('/{workspace_id}/brand-profile/versions/{version}', response_model=BrandView)
    def history(workspace_id: int, version: int = Path(ge=1, le=2147483647),
                user=Depends(access), db=Depends(get_db)):
        return fetch(db, workspace_id, version)

    @router.put('/{workspace_id}/brand-profile', response_model=BrandView)
    async def write(workspace_id: int, request: Request, user=Depends(writer), db=Depends(get_db)):
        data = await body(request, BrandWrite)
        try:
            result = brand_service.write(db, workspace_id, user.id, data)
            db.commit()
            return result
        except Conflict:
            db.rollback()
            raise HTTPException(409, 'stale_brand_version') from None
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(409, 'brand_transaction_conflict') from None
        except Exception:
            db.rollback()
            raise

    return router
