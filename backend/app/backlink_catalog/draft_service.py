"""Caller-owned transactions; explicit manual records, no external side effects."""
import hashlib
import json
import time
from uuid import uuid4
from sqlalchemy import select, update
from .models import Entry, Reference
from .brand_models import BrandCurrent
from .draft_models import DraftCurrent, DraftRevision, DraftEvent
from .service import Missing, Conflict


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def load(db, workspace, pack_id):
    row = db.scalar(select(DraftCurrent).where(DraftCurrent.workspace_id == workspace, DraftCurrent.id == pack_id).with_for_update())
    if row is None:
        raise Missing()
    return row


def reviewed(db, workspace, entry_id, entry_version, brand_version, fingerprint=None):
    entry = db.scalar(select(Entry).where(Entry.workspace_id == workspace, Entry.id == entry_id).with_for_update())
    brand = db.scalar(select(BrandCurrent).where(BrandCurrent.workspace_id == workspace).with_for_update())
    if entry is None or brand is None:
        raise Missing()
    if entry.version != entry_version or brand.version != brand_version or (fingerprint is not None and digest(entry.payload) != fingerprint):
        raise Conflict('stale_draft_dependencies')
    return entry


def advance(db, row, sequence, **values):
    if db.execute(update(DraftCurrent).where(DraftCurrent.id == row.id,
            DraftCurrent.sequence == sequence).values(sequence=sequence + 1, **values)).rowcount != 1:
        raise Conflict('stale_draft_sequence')
    db.flush()


def event(db, row, actor, version, sequence, payload, token=None, request_digest=''):
    e = DraftEvent(pack_id=row.id, workspace_id=row.workspace_id, version=version,
        sequence=sequence, actor_id=actor, created_at=int(time.time()), token=token,
        request_digest=request_digest, payload=payload)
    db.add(e)
    db.flush()
    return event_view(e)


def event_view(e):
    return dict(sequence=e.sequence, version=e.version, actor_id=e.actor_id,
                created_at=e.created_at, **e.payload)


def write(db, workspace, actor, request, pack_id=None):
    entry = reviewed(db, workspace, request.entry_id, request.entry_version, request.brand_version)
    if pack_id is None:
        if request.expected_version != 0:
            raise Conflict('stale_draft_version')
        row = DraftCurrent(id=str(uuid4()), workspace_id=workspace, version=1, sequence=1, decision='draft')
        db.add(row)
        db.flush()
        sequence = 1
    else:
        row = load(db, workspace, pack_id)
        if row.version != request.expected_version:
            raise Conflict('stale_draft_version')
        sequence = row.sequence + 1
        advance(db, row, row.sequence, version=row.version + 1, decision='draft')
    version = request.expected_version + 1
    ref = Reference(id=str(uuid4()), entry_id=entry.id, owner_key='draft:'+row.id)
    db.add(ref)
    db.flush()
    content = request.content.model_dump(mode='json')
    db.add(DraftRevision(pack_id=row.id, workspace_id=workspace, version=version,
        entry_id=entry.id, entry_version=entry.version, entry_digest=digest(entry.payload),
        brand_version=request.brand_version, reference_id=ref.id, content=content,
        digest=digest(content), actor_id=actor, created_at=int(time.time())))
    db.flush()
    event(db, row, actor, version, sequence, {'kind':'revision', 'decision':'draft'})
    return read(db, workspace, row.id)


def read(db, workspace, pack_id, version=None):
    row = load(db, workspace, pack_id)
    r = db.get(DraftRevision, (pack_id, row.version if version is None else version))
    if r is None:
        raise Missing()
    brand = db.get(BrandCurrent, workspace)
    entry = db.get(Entry, r.entry_id)
    stale = brand is None or brand.version != r.brand_version or entry is None or entry.version != r.entry_version or digest(entry.payload) != r.entry_digest
    return dict(id=row.id, workspace_id=workspace, version=r.version, current_version=row.version,
        sequence=row.sequence, decision=row.decision if r.version == row.version else 'historical',
        stale=stale, entry_id=r.entry_id, entry_version=r.entry_version,
        brand_version=r.brand_version, content=r.content, digest=r.digest,
        actor_id=r.actor_id, created_at=r.created_at, observation='unknown')


def record(db, workspace, actor, pack_id, request, kind):
    row = load(db, workspace, pack_id)
    payload = request.model_dump(mode='json')
    signature = digest(dict(actor=actor, kind=kind, request=payload))
    previous = db.scalar(select(DraftEvent).where(DraftEvent.pack_id == pack_id, DraftEvent.token == request.idempotency_key))
    if previous is not None:
        if previous.request_digest != signature:
            raise Conflict('draft_idempotency_conflict')
        return event_view(previous)
    if row.version != request.version or row.sequence != request.expected_sequence:
        raise Conflict('stale_draft_sequence')
    r = db.get(DraftRevision, (pack_id, row.version))
    if kind != 'observation':
        reviewed(db, workspace, r.entry_id, r.entry_version, r.brand_version, r.entry_digest)
    if kind == 'action' and row.decision != 'approved':
        raise Conflict('draft_approval_required')
    if kind == 'action' and request.action in ('manually_submitted', 'published_claimed') and request.source_url is None:
        raise Conflict('draft_source_required')
    values = {'decision':request.decision} if kind == 'decision' else {}
    sequence = row.sequence + 1
    advance(db, row, row.sequence, **values)
    details = {k:v for k,v in payload.items() if k not in ('expected_sequence', 'version', 'idempotency_key')}
    details.update(kind=kind, content_digest=r.digest, brand_version=r.brand_version, entry_id=r.entry_id, entry_version=r.entry_version, entry_digest=r.entry_digest)
    if kind == 'observation':
        details.update(method='operator_claimed', verification='unverified')
    return event(db, row, actor, r.version, sequence, details, request.idempotency_key, signature)


def history(db, workspace, pack_id, limit, offset):
    load(db, workspace, pack_id)
    return [event_view(e) for e in db.scalars(select(DraftEvent).where(DraftEvent.pack_id == pack_id,
        DraftEvent.workspace_id == workspace).order_by(DraftEvent.sequence).limit(limit).offset(offset))]
