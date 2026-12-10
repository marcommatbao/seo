"""Local revision checks only. No generation, detectors, network or publication."""
import hashlib
import html
import json
import re
from urllib.parse import urlsplit
from fastapi import HTTPException
from app.models.article import Article
from app.models.content_planner import CPEvidenceReview, CPDraftReview

# All publishable Article inputs, including full image specifications/alt text.
REVISION_FIELDS = (
    'title', 'primary_keyword', 'content_html', 'meta_title', 'meta_description',
    'focus_keyword', 'schema_json', 'schema_type', 'schema_auto_generated',
    'schema_mode', 'images_json', 'search_intent', 'target_audience', 'tone',
    'wp_featured_media_id',
)


def revision(db, item):
    article = db.query(Article).filter(Article.id == item.article_id).with_for_update().first()
    if not article or article.workspace_id != item.workspace_id or article.planner_item_id != item.id:
        raise HTTPException(409, 'A verified bi-directional Article link is required; main action needed')
    if db.query(Article).filter(Article.planner_item_id == item.id, Article.id != article.id).first():
        raise HTTPException(409, 'Ambiguous Article linkage; main action needed')
    text = html.unescape(re.sub(r'<[^>]*>', '', article.content_html or '')).strip()
    if not (article.title or '').strip() or not text:
        raise HTTPException(409, 'Non-empty Article title and content are required')
    source = db.query(CPEvidenceReview).filter(CPEvidenceReview.item_id == item.id).with_for_update().first()
    if source and source.workspace_id != item.workspace_id:
        raise HTTPException(409, 'Source evidence workspace mismatch')
    version = source.version if source else 0
    snapshot = {field: getattr(article, field) for field in REVISION_FIELDS}
    # Canonicalize JSON objects while retaining array order and all image fields.
    for field in ('images_json', 'schema_json'):
        try:
            snapshot[field] = json.loads(snapshot[field])
        except (ValueError, TypeError):
            pass
    snapshot.update(article_id=article.id, item_id=item.id, workspace_id=item.workspace_id,
                    source_version=version, source_payload=source.payload if source else None)
    digest = hashlib.sha256(json.dumps(snapshot, sort_keys=True, ensure_ascii=False,
                                      separators=(',', ':')).encode()).hexdigest()
    return article, source, digest


def public_sources_for_site(sources, site_url):
    site = (urlsplit(site_url).hostname or '').removeprefix('www.')
    allowed = {site, 'www.' + site}
    if site == 'matbao.net':
        allowed.add('wiki.matbao.net')
    if any(urlsplit(source.url).hostname not in allowed for source in sources):
        raise HTTPException(422, 'Public sources must belong to the verified workspace site')


def review_state(db, item, digest):
    records = db.query(CPDraftReview).filter(
        CPDraftReview.item_id == item.id, CPDraftReview.workspace_id == item.workspace_id
    ).order_by(CPDraftReview.id.desc()).all()
    def serialize(record):
        return dict(id=record.id, article_id=record.article_id, content_hash=record.content_hash,
                    source_version=record.source_version, actor_id=record.actor_id,
                    decision=record.decision, created_at=record.created_at.isoformat(), **record.payload)
    source = db.query(CPEvidenceReview).filter(CPEvidenceReview.item_id == item.id).first()
    latest = records[0] if records else None
    status = 'none' if latest is None else ('valid' if latest.content_hash == digest else 'stale')
    return dict(item_id=item.id, workspace_id=item.workspace_id, article_id=item.article_id,
                current_hash=digest, hash_algorithm='sha256-json-v1',
                current_source_version=source.version if source else 0,
                review_status=status, internal_only=True,
                pilot_ready=bool(status == 'valid' and latest.decision == 'approved'),
                grants_publish_permission=False, latest_review=serialize(latest) if latest else None,
                history=[serialize(record) for record in records])
