"""Bounded, deterministic preview of decoded JSON lists; no I/O of any kind.

Import this file directly when offline: the existing app.services package initializer
imports unrelated AI/config code. This module itself imports only stdlib + schema.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime

from pydantic import ValidationError

from app.schemas.backlink_catalog import (
    MAX_BATCH, SCHEMA_VERSION, CatalogEntry, ImportReport, Issue, PreviewRow, ProvenanceSummary,
)

# Paths from errors are untrusted too (e.g. an unknown key containing a token).
_SAFE_FIELDS = frozenset('schema_version platform_id name submit_url provenance imported_at '
    'last_reviewed_at category platform niches languages regions eligibility requires_account '
    'cost terms_review claimed_link_policy observed_link_policy status deprecation_reason '
    'source_url source_name method sourced_on evidence software_license dataset_rights '
    'evidence_url reviewed_on reviewer basis amount_minor currency checked_on criteria policy'.split())


def _hash(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def _bounded(value) -> bool:
    """Preflight before Pydantic, bounding even hostile unknown nested fields."""
    remaining = 512
    text_size = 0

    def visit(item, depth):
        nonlocal remaining, text_size
        remaining -= 1
        if remaining < 0 or depth > 6:
            return False
        if type(item) is str:
            text_size += len(item)
            return len(item) <= 2048 and text_size <= 32768
        if type(item) is dict:
            return len(item) <= 40 and all(type(k) is str and len(k) <= 100 and visit(v, depth + 1) for k, v in item.items())
        if type(item) is list:
            return len(item) <= 20 and all(visit(v, depth + 1) for v in item)
        return item is None or type(item) in (bool, int, float, date, datetime)

    return type(value) is dict and visit(value, 0)


def _validate(raw):
    if not _bounded(raw):
        return None, [Issue(field='row', code='shape_or_size_limit')]
    try:
        return CatalogEntry.model_validate(raw), []
    except ValidationError as exc:
        issues = []
        for error in exc.errors(include_url=False, include_context=False, include_input=False)[:32]:
            path = '.'.join(str(p) if type(p) is int else p if p in _SAFE_FIELDS else 'field'
                            for p in error['loc'])[:200] or 'row'
            # Static code only; never include validation messages/context/input.
            code = 'required' if error['type'] == 'missing' else 'unknown_field' if error['type'] == 'extra_forbidden' else 'invalid_value'
            issues.append(Issue(field=path, code=code))
        return None, issues


def _content(entry):
    return entry.model_dump(mode='json', exclude={'normalized_submit_url', 'normalized_source_url'})


def _warnings(entry):
    checks = [
        ('provenance.dataset_rights', entry.provenance.dataset_rights.status != 'approved', 'dataset_rights_not_approved'),
        ('terms_review', entry.terms_review.status != 'approved', 'terms_not_approved'),
        ('cost', entry.cost.status == 'unknown', 'cost_unknown'),
        ('eligibility', entry.eligibility.status == 'unknown', 'eligibility_unknown'),
        ('requires_account', entry.requires_account is None, 'account_unknown'),
        ('last_reviewed_at', entry.last_reviewed_at is None, 'review_date_unknown'),
        ('languages', not entry.languages, 'languages_unknown'),
        ('regions', not entry.regions, 'regions_unknown'),
        ('claimed_link_policy', entry.claimed_link_policy.policy == 'unknown', 'claimed_policy_unknown'),
        ('observed_link_policy', entry.observed_link_policy.policy == 'unknown', 'observed_policy_unknown'),
    ]
    return [Issue(field=field, code=code) for field, condition, code in checks if condition]


def preview_import(rows: object, *, existing: object = None) -> ImportReport:
    """Preview a list of dictionaries (already decoded JSON), never apply changes.

    First valid incoming row reserves BOTH its ID and normalized submit URL,
    including when it collides with the snapshot. Invalid rows reserve neither.
    Snapshot collisions are always duplicates, even if contents are identical.
    All valid rows include duplicates in valid_count; ready/unreviewed/excluded
    are disjoint nonduplicate subsets. Oversized batches validate zero rows.
    """
    count = len(rows) if type(rows) is list else None
    counters = dict(input_count=count, valid_count=0, invalid_count=0,
        duplicate_count=0, ready_count=0, unreviewed_count=0, excluded_count=0,
        unvalidated_count=count)
    output, errors, snapshot = [], [], []

    def report():
        payload = dict(schema_version=SCHEMA_VERSION, **counters,
            rows=[r.model_dump(mode='json') for r in output],
            errors=[e.model_dump(mode='json') for e in errors])
        # Hash binds ordered validated content + snapshot; invalid payloads are NOT hashed.
        return ImportReport(**payload, content_hash=_hash(dict(report=payload,
            snapshot=snapshot)))

    if count is None or count > MAX_BATCH:
        errors.append(Issue(field='batch', code='expected_list' if count is None else 'batch_size_limit'))
        return report()
    if existing is None:
        existing = []
    if type(existing) is not list or len(existing) > MAX_BATCH:
        errors.append(Issue(field='snapshot', code='snapshot_shape_or_size'))
        return report()
    ids, urls = set(), set()
    for raw in existing:
        entry, issues = _validate(raw)
        if issues or entry.platform_id in ids or entry.normalized_submit_url in urls:
            errors.append(Issue(field='snapshot', code='invalid_or_duplicate_snapshot'))
            return report()
        ids.add(entry.platform_id)
        urls.add(entry.normalized_submit_url)
        snapshot.append(_content(entry))
    # Snapshot order is immaterial; incoming row order determines first-wins semantics.
    snapshot.sort(key=lambda e: e['platform_id'])
    for index, raw in enumerate(rows, 1):
        entry, issues = _validate(raw)
        if entry is None:
            counters['invalid_count'] += 1
            output.append(PreviewRow(row=index, status='invalid', errors=issues, warnings=[], content_hash=None, provenance=None))
            continue
        counters['valid_count'] += 1
        warnings = _warnings(entry)
        duplicate = []
        if entry.platform_id in ids:
            duplicate.append(Issue(field='platform_id', code='duplicate_id'))
        if entry.normalized_submit_url in urls:
            duplicate.append(Issue(field='submit_url', code='duplicate_submit_url'))
        ids.add(entry.platform_id)
        urls.add(entry.normalized_submit_url)
        if duplicate:
            status = 'duplicate'
        elif (entry.status == 'deprecated' or entry.eligibility.status == 'ineligible'
              or entry.provenance.dataset_rights.status == 'rejected'
              or entry.terms_review.status == 'rejected'):
            status = 'excluded'
        else:
            blockers = [w for w in warnings if w.code not in ('claimed_policy_unknown', 'observed_policy_unknown')]
            status = 'unreviewed' if blockers else 'ready'
        counters[dict(duplicate='duplicate_count', excluded='excluded_count',
            unreviewed='unreviewed_count', ready='ready_count')[status]] += 1
        provenance = ProvenanceSummary(source_url_hash=_hash(entry.normalized_source_url),
            method=entry.provenance.method, sourced_on=entry.provenance.sourced_on,
            imported_at=entry.imported_at, last_reviewed_at=entry.last_reviewed_at,
            dataset_rights=entry.provenance.dataset_rights.status,
            terms_review=entry.terms_review.status)
        output.append(PreviewRow(row=index, status=status, errors=duplicate, provenance=provenance,
            warnings=warnings, content_hash=_hash(dict(schema_version=SCHEMA_VERSION, entry=_content(entry)))))
    counters['unvalidated_count'] = 0
    return report()
