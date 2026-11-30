"""Append-only service, caller owns entire transaction including failure rollback.
No workspace settings/config/AI imports. Snapshot IDs are (workspace_id, version).
"""
import time
from sqlalchemy import select, update
from .brand_models import BrandSnapshot, BrandCurrent, BrandAudit
from .brand_contracts import BrandView
from .service import Missing, Conflict


def read(db, workspace, version=None):
    if version is None:
        version = db.scalar(select(BrandCurrent.version).where(BrandCurrent.workspace_id == workspace))
    row = db.get(BrandSnapshot, (workspace, version)) if version is not None else None
    if row is None:
        raise Missing()
    return BrandView(workspace_id=row.workspace_id, version=row.version, actor_id=row.actor_id,
                     created_at=row.created_at, profile=row.profile)


def write(db, workspace, actor, request):
    expected = request.expected_version
    current = db.scalar(select(BrandCurrent.version).where(BrandCurrent.workspace_id == workspace))
    if (current or 0) != expected:
        raise Conflict('stale_brand_version')
    version = expected + 1
    now = int(time.time())
    db.add(BrandSnapshot(workspace_id=workspace, version=version, actor_id=actor,
                         created_at=now, profile=request.profile.model_dump(mode='json')))
    db.flush()  # PK prevents concurrent writers with the same expected version.
    if expected == 0:
        db.add(BrandCurrent(workspace_id=workspace, version=version))
    elif db.execute(update(BrandCurrent).where(BrandCurrent.workspace_id == workspace,
            BrandCurrent.version == expected).values(version=version)).rowcount != 1:
        raise Conflict('stale_brand_version')
    db.add(BrandAudit(workspace_id=workspace, version=version, actor_id=actor,
                     created_at=now, action='create' if expected == 0 else 'update'))
    db.flush()
    return read(db, workspace, version)
