"""Admin-only endpoints mounted under the existing visibility router."""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from app.models.database import get_db
from app.models.workspace import Workspace
from app.middleware.auth_middleware import require_admin, assert_workspace_access
from app.core.tenant import user_account_id
from . import service

router = APIRouter(prefix='/cdp')


def scope(db, user, workspace_id=1):
    if type(workspace_id) is not int or workspace_id not in service.WORKSPACE_SITES:
        raise HTTPException(403, 'Workspace is not enabled for CDP')
    assert_workspace_access(workspace_id, user, db)
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if (not workspace or (workspace.account_id or 1) != 1 or
            user_account_id(user) != 1 or not service.valid_site(workspace.site_url, workspace_id)):
        raise HTTPException(403, 'CDP is restricted to confirmed sites in internal account 1')

    return {'workspace_id': workspace_id, 'site': service.WORKSPACE_SITES[workspace_id]}


def run(operation, context=None):
    client = None
    try:
        client = service.connect()
        return {**operation(client), **(context or {})}
    except Exception as exc:
        return {'status': service.error_status(exc), **(context or {})}
    finally:
        if client is not None:
            client.close()


@router.get('/status')
def status(workspace_id: int = 1, db: Session = Depends(get_db), user=Depends(require_admin)):
    context = scope(db, user, workspace_id)
    # Local credential validation only. Does not claim provider permissions verified.
    return run(lambda _: {'status': 'configured', 'provider_verified': False,
                          'internal_only': True,
                          'maximum_bytes_billed': service.MAX_BYTES}, context)


@router.get('/schema')
def schema(workspace_id: int = 1, db: Session = Depends(get_db), user=Depends(require_admin)):
    context = scope(db, user, workspace_id)
    return run(service.discover, context)


@router.get('/needs')
def needs(start: date, end: date, workspace_id: int = 1, db: Session = Depends(get_db), user=Depends(require_admin)):
    context = scope(db, user, workspace_id)
    if not 0 <= (end - start).days <= 90:
        raise HTTPException(422, 'Period must be ordered and at most 90 days')
    return run(lambda client: service.needs(client, start, end, workspace_id), context)


@router.get('/needs-map')
def needs_map(start: date, end: date, workspace_id: int = 1,
              db: Session = Depends(get_db), user=Depends(require_admin)):
    context = scope(db, user, workspace_id)
    if not 0 <= (end - start).days <= 90:
        raise HTTPException(422, 'Period must be ordered and at most 90 days')
    return run(lambda client: service.needs_map(client, start, end, workspace_id), context)


def evidence_endpoint(operation):
    def endpoint(request: Request, workspace_id: int = 1,
                 db: Session = Depends(get_db), user=Depends(require_admin)):
        context = scope(db, user, workspace_id)
        if set(request.query_params) - {'workspace_id'}:
            raise HTTPException(422, 'This source has no confirmed period filter')
        return run(lambda client: operation(client, workspace_id), context)
    return endpoint


for path, operation in (('/issues', service.issues),
                        ('/search-queries', service.search_queries),
                        ('/search-pages', service.search_pages),
                        ('/content-performance', service.content_performance)):
    router.add_api_route(path, evidence_endpoint(operation), methods=['GET'], name=path[1:])
