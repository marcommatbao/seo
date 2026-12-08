"""Bounded CMS inspection persistence on the existing scan tables.

No provider calls here. Each helper commits before returning. Session JSON is
versioned history; URL rows remain the latest reliable observation, not attempts.
"""
import json
from datetime import datetime, timezone
from uuid import uuid4

from app.models.index_status import BulkScanSession, UrlIndexStatus

SOURCE = 'cms_inspection'


def utcnow():
    return datetime.now(timezone.utc)


def summary(session):
    return json.loads(session.results_summary_json or '{}')


def start_batch(db, workspace_id, urls, configured_property):
    batch_id = str(uuid4())
    data = {'schema_version': 1, 'source': SOURCE, 'configured_property': configured_property,
            'requested_urls': urls, 'observations': [], 'attempt_errors': [],
            'accepted': 0, 'errors': 0, 'unattempted': len(urls),
            'google_checked_urls': 0, 'google_indexed_urls': 0, 'measured_google_index_rate': None}
    db.add(BulkScanSession(id=batch_id, workspace_id=workspace_id, status='running',
        total_urls=len(urls), checked_urls=0, results_summary_json=json.dumps(data)))
    db.commit()
    return batch_id


def batch_record(db, workspace_id, batch_id):
    return db.query(BulkScanSession).filter(BulkScanSession.workspace_id == workspace_id,
        BulkScanSession.id == batch_id).one_or_none()


def save_attempt(db, workspace_id, batch_id, url, result, observed_at):
    """Idempotent persistence retry within a server batch; never retries Google."""
    session = batch_record(db, workspace_id, batch_id)
    if session is None:
        raise ValueError('inspection_batch_not_found')
    data = summary(session)
    if url not in data['requested_urls']:
        raise ValueError('inspection_url_not_requested')
    if any(item['url'] == url for item in data['observations'] + data['attempt_errors']):
        db.commit()
        return
    if session.status != 'running':
        raise ValueError('inspection_batch_closed')
    reliable = (result.get('success') is True and result.get('check_method') == 'gsc_api'
                and result.get('verdict') in ('PASS', 'FAIL', 'NEUTRAL'))
    if reliable:
        verdict = result['verdict']
        status = {'PASS': 'indexed', 'FAIL': 'not_indexed', 'NEUTRAL': 'excluded'}[verdict]
        observation = {'url': url, 'status': status, 'verdict': verdict,
            'check_method': 'gsc_api', 'source': SOURCE,
            'site_url_used': result.get('site_url_used') if isinstance(result.get('site_url_used'), str) and result['site_url_used'] else None,
            'observed_at': observed_at.isoformat()}
        data['observations'].append(observation)
        row = db.query(UrlIndexStatus).filter(UrlIndexStatus.workspace_id == workspace_id,
            UrlIndexStatus.url == url).one_or_none()
        if row is None:
            row = UrlIndexStatus(workspace_id=workspace_id, url=url)
            db.add(row)
        # No cross-property deindex inference. Historic property may be unknown.
        row.status, row.verdict, row.check_method = status, verdict, 'gsc_api'
        row.checked_at, row.session_id = observed_at, batch_id
        row.previous_status = None
        row.is_deindex_alert, row.deindex_detected_at = 0, None
        for field in ('coverage_state', 'robots_txt_state', 'indexing_state',
                      'page_fetch_state', 'last_crawl_time'):
            setattr(row, field, result.get(field))
    else:
        data['attempt_errors'].append({'url': url, 'observed_at': observed_at.isoformat(),
            'reason_code': result.get('reason_code') or 'gsc_unavailable'})
    data['accepted'], data['errors'] = len(data['observations']), len(data['attempt_errors'])
    data['google_checked_urls'] = data['accepted']
    data['google_indexed_urls'] = sum(o['verdict'] == 'PASS' for o in data['observations'])
    data['measured_google_index_rate'] = (round(100 * data['google_indexed_urls'] / data['accepted'], 1)
                                         if data['accepted'] else None)
    session.checked_urls = data['accepted'] + data['errors']
    data['unattempted'] = session.total_urls - session.checked_urls
    session.checkpoint_url = url
    session.results_summary_json = json.dumps(data)
    db.commit()


def finish_batch(db, workspace_id, batch_id):
    session = batch_record(db, workspace_id, batch_id)
    data = summary(session)
    session.status = ('completed' if not data['errors'] and not data['unattempted']
                      else 'partial' if data['accepted'] else 'failed')
    session.completed_at = utcnow()
    db.commit()
    # Read after commit, including in expire_on_commit=False callers.
    db.refresh(session)
    return session.to_dict()


def observation_metadata(db, row):
    """Never infer historic actual property from today's workspace config."""
    session = batch_record(db, row.workspace_id, row.session_id) if row.session_id else None
    if session:
        for item in summary(session).get('observations', []):
            if item['url'] == row.url:
                return {key: item[key] for key in ('source', 'site_url_used', 'observed_at')}
    return {'source': None, 'site_url_used': None,
            'observed_at': row.checked_at.isoformat() if row.checked_at else None}
