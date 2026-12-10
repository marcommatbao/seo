"""Admin-only endpoints mounted under the existing visibility router."""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.models.database import get_db
from app.models.workspace import Workspace
from app.middleware.auth_middleware import require_admin, assert_workspace_access
from app.core.tenant import user_account_id
from . import service

router = APIRouter(prefix='/cdp')


def scope(db, user):
    assert_workspace_access(1, user, db)
    workspace = db.query(Workspace).filter(Workspace.id == 1).first()
    if (not workspace or (workspace.account_id or 1) != 1 or
            user_account_id(user) != 1 or not service.valid_site(workspace.site_url)):
        raise HTTPException(403, 'CDP is restricted to internal account 1 / workspace 1 / matbao.in')


def run(operation):
    client = None
    try:
        client = service.connect()
        return operation(client)
    except Exception as exc:
        return {'status': service.error_status(exc)}
    finally:
        if client is not None:
            client.close()


@router.get('/status')
def status(db: Session = Depends(get_db), user=Depends(require_admin)):
    scope(db, user)
    # Local credential validation only. Does not claim provider permissions verified.
    return run(lambda _: {'status': 'configured', 'provider_verified': False,
                          'workspace_id': 1, 'internal_only': True,
                          'maximum_bytes_billed': service.MAX_BYTES})


@router.get('/schema')
def schema(db: Session = Depends(get_db), user=Depends(require_admin)):
    scope(db, user)
    return run(service.discover)


@router.get('/needs')
def needs(start: date, end: date, db: Session = Depends(get_db), user=Depends(require_admin)):
    scope(db, user)
    if not 0 <= (end - start).days <= 90:
        raise HTTPException(422, 'Period must be ordered and at most 90 days')
    return run(lambda client: service.needs(client, start, end))
