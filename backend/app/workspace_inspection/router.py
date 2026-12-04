"""Dependency-injected, SELECT-only workspace metadata view."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import BaseModel
from sqlalchemy import select

from app.models.workspace import Workspace


class WorkspaceMetadata(BaseModel):
    id: int
    name: str
    site_url: str
    is_active: bool


class Inspection(BaseModel):
    workspace: WorkspaceMetadata
    operational_state: Literal['active', 'inactive']
    mode: Literal['read_only'] = 'read_only'
    gsc_availability: Literal['unknown'] = 'unknown'
    ga4_availability: Literal['unknown'] = 'unknown'
    disabled_capabilities: list[Literal['activate', 'scan', 'publish', 'edit']]


def build_router(get_db, principal, assert_workspace_access):
    router = APIRouter()

    @router.get('/{workspace_id}', response_model=Inspection)
    def inspect(response: Response, workspace_id: int = Path(gt=0),
                user=Depends(principal), db=Depends(get_db)):
        if user.role not in ('admin', 'superadmin'):
            raise HTTPException(403, 'Không có quyền xem thông tin quản trị website.')
        # Prevent accidental autoflush, including while the shared tenant guard runs.
        with db.no_autoflush:
            assert_workspace_access(workspace_id, user, db)
            row = db.execute(select(Workspace.id, Workspace.name, Workspace.site_url,
                                    Workspace.is_active).where(Workspace.id == workspace_id)).first()
        if row is None:
            raise HTTPException(404, 'Không tìm thấy website.')
        response.headers['Cache-Control'] = 'private, no-store'
        return Inspection(
            workspace=WorkspaceMetadata(id=row.id, name=row.name, site_url=row.site_url,
                                        is_active=bool(row.is_active)),
            operational_state='active' if row.is_active else 'inactive',
            disabled_capabilities=['activate', 'scan', 'publish', 'edit'],
        )

    return router
