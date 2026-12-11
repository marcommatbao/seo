"""Database-only selected-workspace baseline. No filesystem or provider access."""
import hashlib
from datetime import datetime, timezone
from urllib.parse import urlsplit
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.geo_evaluations.models import GEOEvaluation
from app.geo_evaluations.contracts import EvaluationCreate
from app.geo_evaluations.service import access, digest, batch_fingerprint, summarize
from app.models.content_planner import CPMeasurementBaseline
from app.services.draft_review import revision


class BaselineWrite(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    report_id: str = Field(min_length=1, max_length=36)
    canonical_candidate: str | None = Field(default=None, max_length=600)

    @field_validator('canonical_candidate')
    @classmethod
    def candidate(cls, value):
        if value is None:
            return value
        u = urlsplit(value)
        if (u.scheme != 'https' or u.hostname not in {'matbao.net', 'www.matbao.net', 'wiki.matbao.net'}
                or u.username or u.password or u.port not in (None, 443) or u.query or u.fragment
                or any(ord(c) < 33 for c in value) or '%' in u.netloc or '\\' in value):
            raise ValueError('Use an own-site HTTPS candidate without credentials, query or fragment')
        return value


def selected_report(db, user, report_id, workspace_id):
    # Selected-scope semantics: authorize only workspace 2, never serialize other batches.
    account = access([workspace_id], user, db)
    report = db.get(GEOEvaluation, report_id)
    if not report or report.account_id != account or workspace_id not in report.dataset.get('workspace_ids', []):
        raise HTTPException(404, 'Selected report unavailable')
    selected = [b for b in report.dataset.get('batches', []) if b.get('workspace_id') == workspace_id]
    if not selected or any(b.get('domain') != 'matbao.net' for b in selected):
        raise HTTPException(409, 'Selected report site mismatch')
    try:
        validated = EvaluationCreate(name='Baseline selected cohort', batches=selected)
    except ValueError:
        raise HTTPException(409, 'Selected report cohort invalid')
    return report, validated.batches


def state(db, item, user):
    article, source, revision_hash = revision(db, item)
    current = hashlib.sha256(article.content_html.encode()).hexdigest()
    record = db.get(CPMeasurementBaseline, item.id)
    if record:
        if record.workspace_id != item.workspace_id or record.article_id != article.id:
            raise HTTPException(409, 'Baseline linkage mismatch')
        selected_report(db, user, record.report_id, item.workspace_id)
    return dict(workspace_id=item.workspace_id, item_id=item.id, internal_only=True,
                current_article_hash=current, current_revision_hash=revision_hash,
                drift=('revision_changed' if record and record.payload['revision_hash'] != revision_hash else 'unchanged'),
                baseline=record.payload if record else None)


def create(db, item, user, body):
    article, source, revision_hash = revision(db, item)
    report, batches = selected_report(db, user, body.report_id, item.workspace_id)
    existing = db.get(CPMeasurementBaseline, item.id)
    if existing:
        if existing.report_id != body.report_id or existing.payload['canonical_candidate'] != body.canonical_candidate:
            raise HTTPException(409, 'Baseline is immutable; reload existing baseline')
        return state(db, item, user)
    if article.status != 'draft' or article.published_at:
        raise HTTPException(409, 'This slice requires an unpublished draft')
    data = [b.model_dump(mode='json') for b in batches]
    cohort = [{k: r.get(k) for k in ('prompt', 'platform', 'model', 'location_code', 'language_code')}
              for b in data for r in b['observations']]
    payload = dict(version=1, status='prepared', report_id=report.id,
        report_scope='selected_workspace_only', article_id=article.id,
        article_updated_at=article.updated_at.isoformat() if article.updated_at else None,
        article_body_sha256=hashlib.sha256(article.content_html.encode()).hexdigest(),
        revision_hash=revision_hash, revision_hash_algorithm='sha256-json-v1',
        canonical_candidate=body.canonical_candidate, canonical_status='unverified',
        created_at=datetime.now(timezone.utc).isoformat(), intervention_date=None,
        publication_date=None, post_window=None, uplift=None, actual_period=None, coverage='unknown',
        source_updated_at=None, timestamp_origin='source scan_date; offset-free dates have ambiguous timezone',
        batches=[dict(source_id=b.source_id, fingerprint=batch_fingerprint(b), source=b.source,
                      provenance='user_import_unverified' if b.source == 'imported_scan_response' else 'existing_database_snapshot',
                      scan_date=d['scan_date'], timezone_status='unknown' if not b.scan_date or b.scan_date.utcoffset() is None else 'offset_present')
                 for b,d in zip(batches,data)],
        cohort=cohort, cohort_fingerprint=digest(cohort), by_platform=summarize(data),
        evidence_reference=dict(item_id=item.id, version=source.version if source else 0,
            review_status='pending', sources=[{k: s.get(k) for k in ('kind', 'reference', 'status', 'completeness', 'actual_start', 'actual_end', 'watermark')}
                for s in (source.payload.get('sources', []) if source else [])]))
    fingerprint = digest(payload)
    payload['fingerprint'] = fingerprint
    db.add(CPMeasurementBaseline(item_id=item.id, workspace_id=item.workspace_id, article_id=article.id,
        report_id=report.id, actor_id=user.id, fingerprint=fingerprint, payload=payload))
    from sqlalchemy.exc import IntegrityError
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Baseline already exists; reload')
    return state(db, item, user)
