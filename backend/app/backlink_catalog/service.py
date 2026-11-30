"""Caller owns transaction. No commit, config, providers or network imports."""
import importlib.util
import time
import uuid
from pathlib import Path

from sqlalchemy import select, update, delete
from .models import Revision, Batch, Entry, Reference, Audit
from app.schemas.backlink_catalog import CatalogEntry

# Load only the existing pure validator, bypassing AI/config package initializer.
_spec = importlib.util.spec_from_file_location('_bl_catalog_validator',
    Path(__file__).resolve().parents[1] / 'services' / 'backlink_catalog.py')
validator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validator)
TTL_SECONDS = 1800
MAX_CATALOG = 500


class Conflict(Exception):
    pass


class Missing(Exception):
    pass


def digest(value):
    return validator._hash(value)


def audit(db, batch, action, revision):
    db.add(Audit(id=str(uuid.uuid4()), batch_id=batch.id, workspace_id=batch.workspace_id,
        actor_id=batch.actor_id, action=action, revision=revision, created_at=int(time.time())))


def revision(db, workspace):
    return db.get(Revision, workspace)


def current(db, workspace):
    row = revision(db, workspace)
    return row.revision if row else 0


def cas(db, workspace, expected):
    if db.execute(update(Revision).where(Revision.workspace_id == workspace,
            Revision.revision == expected).values(revision=expected + 1)).rowcount != 1:
        raise Conflict('stale_revision')


def load_batch(db, workspace, actor, batch_id, *, lock=False):
    query = select(Batch).where(Batch.id == batch_id,
        Batch.workspace_id == workspace, Batch.actor_id == actor)
    batch = db.scalar(query.with_for_update() if lock else query)
    if batch is None:
        raise Missing()
    return batch


def preview(db, workspace, actor, rows):
    state = revision(db, workspace)
    if state is None:
        db.add(Revision(workspace_id=workspace, revision=0))
        db.flush()  # concurrent first initialization may conflict; caller rolls back
    expected = current(db, workspace)
    snapshot = list(db.scalars(select(Entry).where(Entry.workspace_id == workspace).limit(MAX_CATALOG + 1)))
    report = validator.preview_import(rows, existing=[e.payload for e in snapshot])
    # Store only validated rows, never invalid raw input. Invalid reports cannot apply.
    payload = []
    for raw, result in zip(rows, report.rows):
        payload.append(None if result.status == 'invalid' else validator._content(CatalogEntry.model_validate(raw)))
    batch_id = str(uuid.uuid4())
    expires_at = int(time.time()) + TTL_SECONDS
    fingerprint = digest(dict(version=1, id=batch_id, workspace=workspace, actor=actor,
        revision=expected, expires_at=expires_at, payload=payload, report=report.model_dump(mode='json')))
    batch = Batch(id=batch_id, workspace_id=workspace, actor_id=actor, revision=expected,
        fingerprint=fingerprint, payload=payload, report=report.model_dump(mode='json'),
        expires_at=expires_at, status='preview')
    db.add(batch)
    db.flush()
    audit(db, batch, 'preview', expected)
    db.flush()
    return batch


def verify(batch):
    if batch.fingerprint != digest(dict(version=1, id=batch.id, workspace=batch.workspace_id,
            actor=batch.actor_id, revision=batch.revision, expires_at=batch.expires_at,
            payload=batch.payload, report=batch.report)):
        raise Conflict('preview_integrity')


def apply(db, workspace, actor, batch_id, request):
    batch = load_batch(db, workspace, actor, batch_id, lock=True)
    verify(batch)
    selected = request.selected_rows
    if request.fingerprint != batch.fingerprint or request.expected_revision != batch.revision:
        raise Conflict('preview_mismatch')
    if batch.status == 'applied':
        if batch.token == request.idempotency_token and batch.selection == selected:
            return batch
        raise Conflict('already_applied')
    if batch.status != 'preview' or batch.expires_at <= int(time.time()):
        raise Conflict('preview_expired_or_closed')
    report = batch.report
    # Atomic admission: any invalid/duplicate/unvalidated input blocks entire batch.
    if report['errors'] or report['invalid_count'] or report['duplicate_count'] or report['unvalidated_count']:
        raise Conflict('batch_not_admissible')
    if len(set(selected)) != len(selected) or any(i > len(batch.payload) or report['rows'][i-1]['status'] != 'ready' for i in selected):
        raise Conflict('selection_not_metadata_ready')
    if db.scalar(select(Batch.id).where(Batch.workspace_id == workspace, Batch.token == request.idempotency_token)):
        raise Conflict('token_reused')
    cas(db, workspace, batch.revision)
    existing = list(db.scalars(select(Entry).where(Entry.workspace_id == workspace).limit(MAX_CATALOG + 1)))
    if len(existing) + len(selected) > MAX_CATALOG:
        raise Conflict('catalog_capacity')
    for i in selected:
        content = batch.payload[i-1]
        entry = CatalogEntry.model_validate(content)
        db.add(Entry(id=str(uuid.uuid4()), workspace_id=workspace, platform_id=entry.platform_id,
            normalized_url=entry.normalized_submit_url, batch_id=batch.id, payload=content,
            fingerprint=digest(content), version=1))
    batch.status, batch.token, batch.selection = 'applied', request.idempotency_token, selected
    batch.applied_revision = batch.revision + 1
    audit(db, batch, 'apply', batch.applied_revision)
    db.flush()
    return batch


def rollback(db, workspace, actor, batch_id, expected):
    batch = load_batch(db, workspace, actor, batch_id, lock=True)
    verify(batch)
    if batch.status == 'rolled_back':
        if expected != batch.rolled_back_revision - 1:
            raise Conflict('rollback_mismatch')
        return batch
    if batch.status != 'applied':
        raise Conflict('batch_not_applied')
    cas(db, workspace, expected)
    entries = list(db.scalars(select(Entry).where(Entry.workspace_id == workspace,
        Entry.batch_id == batch.id).with_for_update()))
    originals = {batch.payload[i-1]['platform_id']: batch.payload[i-1] for i in batch.selection}
    if len(entries) != len(originals):
        raise Conflict('entries_changed')
    for entry in entries:
        if entry.version != 1 or entry.payload != originals.get(entry.platform_id) or entry.fingerprint != digest(entry.payload) or entry.normalized_url != CatalogEntry.model_validate(entry.payload).normalized_submit_url:
            raise Conflict('entries_changed')
        if db.scalar(select(Reference.id).where(Reference.entry_id == entry.id).limit(1)):
            raise Conflict('entry_referenced')
    db.execute(delete(Entry).where(Entry.workspace_id == workspace, Entry.batch_id == batch.id))
    batch.status, batch.rolled_back_revision = 'rolled_back', expected + 1
    audit(db, batch, 'rollback', expected + 1)
    db.flush()
    return batch


def batch_view(batch):
    return dict(id=batch.id, workspace_id=batch.workspace_id, revision=batch.revision,
        fingerprint=batch.fingerprint, expires_at=batch.expires_at, status=batch.status,
        report=batch.report, selected_rows=batch.selection, applied_revision=batch.applied_revision,
        rolled_back_revision=batch.rolled_back_revision)
