"""Dependency-injected routes: importing this module never starts the application."""
import json
import time
from collections import deque

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import ValidationError

from .contracts import MAX_BYTES, ApplyRequest, ExportRequest, TransferFile
from . import service


async def bounded(request, model):
    content = bytearray()
    async for chunk in request.stream():
        limit = 220000 if model is ApplyRequest else MAX_BYTES
        if len(content) + len(chunk) > limit:
            raise HTTPException(413, "Yêu cầu xác nhận vượt giới hạn 220000 byte." if model is ApplyRequest else "Tệp vượt giới hạn 128 KiB.")
        content.extend(chunk)
    try:
        depth, quoted, escaped = 0, False, False
        for char in content:
            if quoted:
                if escaped:
                    escaped = False
                elif char == 92:
                    escaped = True
                elif char == 34:
                    quoted = False
            elif char == 34:
                quoted = True
            elif char in (91, 123):
                depth += 1
                if depth > 8:
                    raise ValueError("Nested input")
            elif char in (93, 125):
                depth -= 1
        # Reject duplicate JSON keys too, rather than accepting ambiguous files.
        def pairs(items):
            result = {}
            for key, value in items:
                if key in result:
                    raise ValueError("Duplicate key")
                result[key] = value
            return result
        parsed = json.loads(content, object_pairs_hook=pairs)
        return model.model_validate_json(json.dumps(parsed))
    except (ValueError, ValidationError, UnicodeError, RecursionError):
        raise HTTPException(422, "Dữ liệu chuyển workspace không hợp lệ.") from None


def build_router(get_db, require_admin, require_mfa, signing_key):
    router = APIRouter()
    attempts = {}

    def throttle(user):
        now = time.monotonic()
        for actor_id in list(attempts):
            if not attempts[actor_id] or attempts[actor_id][-1] < now - 60:
                del attempts[actor_id]
        if user.id not in attempts and len(attempts) >= 4096:
            raise HTTPException(429, "Hãy thử lại sau.")
        bucket = attempts.setdefault(user.id, deque())
        while bucket and bucket[0] < now - 60:
            bucket.popleft()
        if len(bucket) >= 10:
            raise HTTPException(429, "Hãy thử lại sau.")
        bucket.append(now)

    def actor(user=Depends(require_admin)):
        require_mfa(user)
        throttle(user)
        return user

    @router.get("/workspaces")
    def readback(response: Response, account_id: int | None = None, user=Depends(actor), db=Depends(get_db)):
        account = service.scope(db, user, account_id)
        response.headers["Cache-Control"] = "private, no-store"
        return {"account_id": account, "workspaces": service.readback_rows(db, account)}

    @router.post("/export")
    async def export(request: Request, account_id: int | None = None,
                     user=Depends(actor), db=Depends(get_db)):
        account = service.scope(db, user, account_id)
        data = await bounded(request, ExportRequest)
        exported = service.export_file(db, account, data.workspace_ids)
        if len(exported.model_dump_json().encode()) > MAX_BYTES:
            raise HTTPException(413, "Hãy chọn ít workspace hơn.")
        return exported

    @router.post("/preview")
    async def preview(request: Request, account_id: int | None = None,
                      user=Depends(actor), db=Depends(get_db)):
        account = service.scope(db, user, account_id)
        data = await bounded(request, TransferFile)
        return service.preview(db, user, account, data, signing_key())

    @router.post("/apply")
    async def apply(request: Request, account_id: int | None = None,
                    user=Depends(actor), db=Depends(get_db)):
        account = service.scope(db, user, account_id)
        data = await bounded(request, ApplyRequest)
        return service.apply(db, user, account, data.preview_token, signing_key())

    return router
