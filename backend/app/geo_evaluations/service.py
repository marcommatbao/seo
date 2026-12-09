import hashlib
import json
from fastapi import HTTPException
from app.core.tenant import workspace_owner
from app.middleware.auth_middleware import assert_workspace_access


def access(workspaces, user, db):
    owners = set()
    for wid in workspaces:
        assert_workspace_access(wid, user, db)
        owner = workspace_owner(wid, db)
        if not owner:
            raise HTTPException(404, 'Workspace unavailable')
        owners.add(owner[0])
    if len(owners) != 1:
        raise HTTPException(422, 'Reports cannot mix accounts')
    return owners.pop()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def batch_fingerprint(batch):
    # Ignore caller label and ordering: renaming a source cannot bypass dedup.
    data = batch.model_dump(mode='json', exclude={'source_id'})
    data['observations'] = sorted(data['observations'], key=lambda r: (r['prompt'], r['platform']))
    return digest(data)


def summarize(batches):
    platforms = sorted({p for b in batches for p in b['expected_platforms']})
    summary = []
    for platform in platforms:
        rows = [r for b in batches for r in b['observations'] if r['platform'] == platform]
        expected = sum(len({r['prompt'] for r in b['observations']}) for b in batches if platform in b['expected_platforms'])
        dimensions = {}
        for field in ('is_mentioned', 'is_cited', 'has_ai_overview'):
            vals = [r[field] for r in rows if type(r.get(field)) is bool]
            dimensions[field] = {'positive': sum(vals), 'measured': len(vals), 'unknown': expected - len(vals),
                                 'rate': round(sum(vals) / len(vals) * 100, 2) if vals else None}
        summary.append({'platform': platform, 'expected': expected, 'records': len(rows), 'dimensions': dimensions})
    return summary


def public(row):
    return {'id': row.id, 'created_at': row.created_at.isoformat() if row.created_at else None, **row.dataset}
