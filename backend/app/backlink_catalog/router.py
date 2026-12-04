"""Dependency-injected router: production supplies existing auth/workspace guards."""
import json
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from . import service
from .contracts import Preview, Apply, Rollback
from .models import Entry

MAX_BODY_BYTES = 2 * 1024 * 1024


def predecode_limits(raw):
    # Bound nesting and every array BEFORE JSON decoding, including chunked bodies.
    stack, quoted, escaped = [], False, False
    for c in raw:
        if quoted:
            if escaped:
                escaped = False
            elif c == 92:
                escaped = True
            elif c == 34:
                quoted = False
            continue
        if c in (9, 10, 13, 32):
            continue
        if stack and stack[-1][0] == 91 and stack[-1][2] and c != 93:
            stack[-1][1] += 1
            stack[-1][2] = False
            if stack[-1][1] > 500:
                raise ValueError()
        if c == 34:
            quoted = True
        elif c in (91, 123):
            stack.append([c, 0, True])
            if len(stack) > 16:
                raise ValueError()
        elif c in (93, 125):
            if not stack:
                raise ValueError()
            stack.pop()
        elif c == 44 and stack and stack[-1][0] == 91:
            stack[-1][2] = True


def reject_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError()
        result[key] = value
    return result


async def body(request, schema):
    try:
        if request.headers.get('content-type', '').split(';')[0].strip() != 'application/json':
            raise ValueError()
        length = request.headers.get('content-length')
        if length is not None and (int(length) < 0 or int(length) > MAX_BODY_BYTES):
            raise ValueError()
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > MAX_BODY_BYTES:
                raise ValueError()
            raw.extend(chunk)
        predecode_limits(raw)
        decoded = json.loads(raw, object_pairs_hook=reject_pairs,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        return schema.model_validate(decoded)
    except (ValueError, TypeError, RecursionError, ValidationError):
        raise HTTPException(422, 'invalid_catalog_request') from None


def create_router(get_db, get_principal, workspace_guard):
    router = APIRouter(prefix='/api/v1/backlink-catalog')

    def access(workspace_id: int, user=Depends(get_principal)):
        if not getattr(user, 'is_active', False):
            raise HTTPException(401, 'not_authenticated')
        if workspace_id <= 0:
            raise HTTPException(422, 'invalid_workspace')
        workspace_guard(workspace_id, user)
        if user.role not in ('viewer', 'editor', 'admin', 'superadmin'):
            raise HTTPException(403, 'catalog_forbidden')
        return user

    def writer(user=Depends(access)):
        if user.role not in ('admin', 'superadmin'):
            raise HTTPException(403, 'catalog_write_forbidden')
        return user

    def mutate(db, operation):
        # Route owns request transaction; services only flush. Includes auth reads.
        try:
            result = operation()
            response = service.batch_view(result)
            db.commit()
            return response
        except service.Missing:
            db.rollback()
            raise HTTPException(404, 'catalog_not_found') from None
        except service.Conflict as exc:
            db.rollback()
            raise HTTPException(409, str(exc)) from None
        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(409, 'catalog_transaction_conflict') from None

    @router.get('/{workspace_id}/entries')
    def entries(workspace_id: int, limit: int = Query(100, ge=1, le=500),
                offset: int = Query(0, ge=0, le=500), user=Depends(access), db=Depends(get_db)):
        rows = db.scalars(select(Entry).where(Entry.workspace_id == workspace_id)
            .order_by(Entry.platform_id).offset(offset).limit(limit))
        return dict(revision=service.current(db, workspace_id), entries=[dict(id=e.id, version=e.version,
            batch_id=e.batch_id, entry=e.payload) for e in rows])

    @router.get('/{workspace_id}/entries/{entry_id}')
    def detail(workspace_id: int, entry_id: str, user=Depends(access), db=Depends(get_db)):
        entry = db.scalar(select(Entry).where(Entry.workspace_id == workspace_id, Entry.id == entry_id))
        if entry is None:
            raise HTTPException(404, 'catalog_not_found')
        return dict(id=entry.id, version=entry.version, batch_id=entry.batch_id, entry=entry.payload)

    @router.post('/{workspace_id}/previews')
    async def preview(workspace_id: int, request: Request, user=Depends(writer), db=Depends(get_db)):
        data = await body(request, Preview)
        return mutate(db, lambda: service.preview(db, workspace_id, user.id, data.rows))

    @router.get('/{workspace_id}/previews/{preview_id}')
    def read_preview(workspace_id: int, preview_id: str, user=Depends(access), db=Depends(get_db)):
        try:
            return service.batch_view(service.load_batch(db, workspace_id, user.id, preview_id))
        except service.Missing:
            raise HTTPException(404, 'catalog_not_found') from None

    @router.post('/{workspace_id}/previews/{preview_id}/apply')
    async def apply(workspace_id: int, preview_id: str, request: Request, user=Depends(writer), db=Depends(get_db)):
        data = await body(request, Apply)
        return mutate(db, lambda: service.apply(db, workspace_id, user.id, preview_id, data))

    @router.post('/{workspace_id}/previews/{preview_id}/rollback')
    async def rollback(workspace_id: int, preview_id: str, request: Request, user=Depends(writer), db=Depends(get_db)):
        data = await body(request, Rollback)
        return mutate(db, lambda: service.rollback(db, workspace_id, user.id, preview_id, data.expected_revision))

    from .brand_router import create_brand_router
    router.include_router(create_brand_router(get_db, access, writer, body))
    from .draft_router import create_draft_router
    router.include_router(create_draft_router(get_db, access, writer, body))
    from .evidence_api import create_evidence_router
    router.include_router(create_evidence_router(writer, body))
    from .fetch_router import create_fetch_router
    router.include_router(create_fetch_router(get_db, access, writer, body))
    return router
