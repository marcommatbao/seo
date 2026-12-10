"""Offline private M4 snapshot. Standard library only; no application startup."""
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

DIMENSIONS = ('is_mentioned', 'is_cited', 'has_ai_overview')
FIELDS = ('prompt', 'platform', 'model', 'location_code', 'language_code',
          'checked_at', 'observed_at', 'measurement_status', 'error_reason',
          'real_call_verified', 'references_complete') + DIMENSIONS


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def counts(rows):
    return {key: {'positive': sum(r[key] is True for r in rows),
                  'known': sum(type(r[key]) is bool for r in rows),
                  'unknown': sum(type(r[key]) is not bool for r in rows),
                  'numerator': sum(r[key] is True for r in rows),
                  'denominator': sum(type(r[key]) is bool for r in rows)}
            for key in DIMENSIONS}


def build(geo, draft, initial, evidence, created_at=None):
    paths = [Path(geo), Path(draft), Path(initial)] + sorted(Path(evidence).glob('*.json'))
    report, article, imported = map(read, paths[:3])
    if isinstance(imported, list):
        matches = [item for item in imported if item.get('article_id') == article['id']]
        if len(matches) != 1:
            raise ValueError('initial import identity missing/ambiguous')
        imported = matches[0]
    if article['workspace_id'] != 2 or article['id'] != imported['article_id']:
        raise ValueError('draft identity mismatch')
    if article.get('published_at') or article['status'] != 'draft':
        raise ValueError('expected unpublished draft')
    rows, batches = [], []
    for batch in report['batches']:
        if batch['workspace_id'] != 2:
            continue
        if batch['domain'] != 'matbao.net':
            raise ValueError('mixed workspace/domain')
        batches.append({k: batch[k] for k in ('source_id', 'source', 'scan_date', 'expected_platforms')})
        for observation in batch['observations']:
            if observation.get('workspace_id', 2) != 2:
                raise ValueError('mixed observation workspace')
            rows.append(dict(workspace_id=2, source_id=batch['source_id'],
                             **{k: observation.get(k) for k in FIELDS}))
    keys = [(r['prompt'], r['platform']) for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError('duplicate prompt/platform')
    if not rows:
        raise ValueError('empty cohort')
    evidence_meta = {}
    for path in paths[3:]:
        data = read(path)
        if data.get('workspace_id') != 2 or data.get('site') != 'matbao.net':
            raise ValueError('mixed evidence workspace/site')
        evidence_meta[path.name] = {k: data.get(k) for k in
            ('status', 'reason_code', 'freshness', 'period', 'row_cap', 'possibly_truncated')}
        evidence_meta[path.name]['coverage'] = 'unknown'
    prompts = sorted({r['prompt'] for r in rows})
    return {
        'schema_version': 1, 'workspace_id': 2, 'site': 'matbao.net',
        'created_at': created_at or datetime.now(timezone.utc).isoformat(),
        'sources': [{'path': str(p.resolve()), 'sha256': sha(p)} for p in paths],
        'article': {'id': article['id'], 'status': article['status'],
                    'body_sha256': hashlib.sha256(article['content_html'].encode()).hexdigest(),
                    'updated_at': article.get('updated_at'),
                    'initial_import_hash': imported['hash'],
                    'initial_import_hash_role': 'historical_only_not_current'},
        'intervention_date': None, 'post_window': None, 'uplift': None,
        'gsc': {'requested_days': 28, 'actual_period': None, 'coverage': 'unknown'},
        'timestamp_origin': 'source scan_date preserved; timezone ambiguous when no offset',
        'batches': batches, 'prompts': prompts, 'observations': rows,
        'observation_count': len(rows), 'prompt_count': len(prompts),
        'dimensions': counts(rows),
        'by_platform': {p: counts([r for r in rows if r['platform'] == p])
                        for p in sorted({r['platform'] for r in rows})},
        'evidence': evidence_meta,
    }


def validate(snapshot):
    """Rebuild from pinned sources to verify content, totals and source integrity."""
    sources = snapshot['sources']
    for source in sources:
        if sha(source['path']) != source['sha256']:
            raise ValueError('source changed: ' + source['path'])
    expected = build(*(s['path'] for s in sources[:3]),
                     str(Path(sources[3]['path']).parent), snapshot['created_at'])
    if snapshot != expected:
        raise ValueError('baseline content/count/scope mismatch')
    created = datetime.fromisoformat(snapshot['created_at'])
    if created.utcoffset() is None or created.utcoffset().total_seconds() != 0:
        raise ValueError('created_at must be UTC')
    return True


def compare(before, after):
    """Fail closed: snapshots are not sufficient proof of a valid intervention."""
    validate(before)
    validate(after)
    if not after['intervention_date'] or not after['post_window']:
        raise ValueError('noncomparable: no intervention/post window')
    for snapshot in (before, after):
        if snapshot['gsc']['coverage'] == 'unknown':
            raise ValueError('noncomparable: unknown coverage')
        if any(r.get(k) is None for r in snapshot['observations']
               for k in ('model', 'location_code', 'language_code')):
            raise ValueError('noncomparable: unknown cohort metadata')
    cohort = lambda s: {(r['prompt'], r['platform'], r['model'],
                         r['location_code'], r['language_code']) for r in s['observations']}
    if cohort(before) != cohort(after):
        raise ValueError('noncomparable: model/cohort drift')
    raise ValueError('noncomparable: before/after protocol not implemented in first slice')


def write_private(path, snapshot):
    validate(snapshot)
    # Exclusive creation prevents accidentally replacing an established baseline.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(snapshot, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'validate', 'manifest'))
    parser.add_argument('artifact')
    parser.add_argument('--manifest', help='Private pinned artifact/source hash manifest')
    parser.add_argument('--geo')
    parser.add_argument('--draft')
    parser.add_argument('--initial')
    parser.add_argument('--evidence')
    args = parser.parse_args()
    if args.action == 'build':
        write_private(args.artifact, build(args.geo, args.draft, args.initial, args.evidence))
    else:
        snapshot = read(args.artifact)
        if args.manifest:
            manifest = read(args.manifest)
            if (sha(args.artifact) != manifest['artifact_sha256']
                    or snapshot['sources'] != manifest['sources']):
                raise ValueError('pinned artifact/manifest mismatch')
        validate(snapshot)
        if args.action == 'manifest':
            print(json.dumps(snapshot['sources'], indent=2))
    print('OK', file=__import__('sys').stderr)


if __name__ == '__main__':
    main()
