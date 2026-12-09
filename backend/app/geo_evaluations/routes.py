from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.models.database import get_db
from app.middleware.auth_middleware import get_current_active_user
from .models import GEOEvaluation, GEOEvaluationBatch
from .contracts import EvaluationCreate, SnapshotSelection
from .service import access, digest, batch_fingerprint, summarize, public

router = APIRouter(prefix='/evaluations')


@router.post('/preview')
def preview(body: EvaluationCreate, db: Session = Depends(get_db), user=Depends(get_current_active_user)):
    ids = sorted({b.workspace_id for b in body.batches})
    access(ids, user, db)
    batches = [b.model_dump(mode='json') for b in body.batches]
    return {'name': body.name, 'workspace_ids': ids, 'batches': batches, 'summary': summarize(batches)}


@router.post('', status_code=201)
def create(body: EvaluationCreate, db: Session = Depends(get_db), user=Depends(get_current_active_user)):
    if any(b.source != 'imported_scan_response' for b in body.batches):
        raise HTTPException(422, 'Use snapshot selection for native sources')
    return persist(body, db, user)


def persist(body, db, user):
    dataset = preview(body, db, user)
    account = access(dataset['workspace_ids'], user, db)
    fingerprints = sorted(batch_fingerprint(b) for b in body.batches)
    fingerprint = digest(fingerprints)
    existing = db.query(GEOEvaluation).filter_by(account_id=account, fingerprint=fingerprint).first()
    if existing:
        access(existing.dataset['workspace_ids'], user, db)
        return public(existing)
    if db.query(GEOEvaluationBatch).filter(GEOEvaluationBatch.account_id == account,
                                          GEOEvaluationBatch.fingerprint.in_(fingerprints)).first():
        raise HTTPException(409, 'Source batch already belongs to an evaluation')
    row = GEOEvaluation(id=str(uuid4()), account_id=account, fingerprint=fingerprint, dataset=dataset)
    db.add(row)
    db.add_all([GEOEvaluationBatch(account_id=account, fingerprint=f, report_id=row.id) for f in fingerprints])
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Source already imported; refresh history')
    db.refresh(row)
    return public(row)


@router.get('')
def history(workspace_id: int = Query(..., gt=0), db: Session = Depends(get_db), user=Depends(get_current_active_user)):
    account = access([workspace_id], user, db)
    result = []
    for row in db.query(GEOEvaluation).filter_by(account_id=account).order_by(GEOEvaluation.created_at.desc(), GEOEvaluation.id).limit(100).yield_per(10):
        if workspace_id not in row.dataset['workspace_ids']:
            continue
        try:
            access(row.dataset['workspace_ids'], user, db)
        except HTTPException as exc:
            if exc.status_code in (403, 404, 422, 423):
                continue
            raise
        result.append({k: v for k, v in public(row).items() if k != 'batches'})
        if len(result) >= 100:
            break
    return result


def native_batch(snapshot, db):
    from app.models.ai_visibility import AIVisibilityResult
    from .contracts import Batch, Observation
    rows = db.query(AIVisibilityResult).filter_by(snapshot_id=snapshot.id, workspace_id=snapshot.workspace_id).limit(401).all()
    if not rows or len(rows) > 400 or len({r.prompt for r in rows}) != snapshot.total_prompts_scanned:
        return None
    platforms = sorted({r.platform for r in rows})
    if len(rows) != snapshot.total_prompts_scanned * len(platforms):
        return None
    observations = []
    for row in rows:
        values = {k: getattr(row, k, None) for k in Observation.model_fields if k != 'snippet'}
        values['snippet'] = row.response_snippet or ''
        observations.append(Observation(**values))
    return Batch(source_id=f'snapshot:{snapshot.id}', source='db_snapshot', workspace_id=snapshot.workspace_id,
                 brand_name=snapshot.brand_name, domain=snapshot.domain, scan_date=snapshot.scan_date,
                 expected_platforms=platforms, observations=observations)


@router.get('/sources')
def sources(workspace_id: int = Query(..., gt=0), db: Session = Depends(get_db), user=Depends(get_current_active_user)):
    from app.models.ai_visibility import AIVisibilitySnapshot
    from pydantic import ValidationError
    access([workspace_id], user, db)
    items = []
    for snapshot in db.query(AIVisibilitySnapshot).filter_by(workspace_id=workspace_id).order_by(AIVisibilitySnapshot.id.desc()).limit(100):
        try:
            batch = native_batch(snapshot, db)
        except ValidationError:
            batch = None
        items.append({'id': snapshot.id, 'scan_date': snapshot.scan_date, 'eligible': batch is not None,
                      'reason': None if batch else 'Raw observations incomplete; import original scan response JSON'})
    return items



@router.post('/from-snapshots', status_code=201)
def from_snapshots(body: SnapshotSelection, db: Session = Depends(get_db), user=Depends(get_current_active_user)):
    from app.models.ai_visibility import AIVisibilitySnapshot
    from pydantic import ValidationError
    batches = []
    for sid in body.snapshot_ids:
        snapshot = db.get(AIVisibilitySnapshot, sid)
        if not snapshot:
            raise HTTPException(404, 'Source unavailable')
        access([snapshot.workspace_id], user, db)
        try:
            batch = native_batch(snapshot, db)
        except ValidationError:
            raise HTTPException(422, 'Source observations invalid; import original response')
        if batch is None:
            raise HTTPException(422, 'Raw observations incomplete; import original response')
        batches.append(batch)
    return persist(EvaluationCreate(name=body.name, batches=batches), db, user)


@router.get('/{report_id}')
def read(report_id: str, workspace_id: int = Query(..., gt=0), db: Session = Depends(get_db), user=Depends(get_current_active_user)):
    access([workspace_id], user, db)
    row = db.get(GEOEvaluation, report_id)
    if not row or workspace_id not in row.dataset['workspace_ids']:
        raise HTTPException(404, 'Evaluation unavailable')
    if access(row.dataset['workspace_ids'], user, db) != row.account_id:
        raise HTTPException(404, 'Evaluation unavailable')
    return public(row)
