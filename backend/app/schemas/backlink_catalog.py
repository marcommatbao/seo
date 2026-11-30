"""Versioned offline catalog contracts. No inventory, fetching or persistence."""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, computed_field, model_validator

SCHEMA_VERSION = 'backlink-catalog/v1'
MAX_BATCH = 500


def _text(value: str) -> str:
    if not value.strip() or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value):
        raise ValueError('invalid text')
    return value


Text = Annotated[str, Field(strict=True, min_length=1, max_length=500), BeforeValidator(lambda v: _text(v) if isinstance(v, str) else v)]
ShortText = Annotated[Text, Field(max_length=100)]
PlatformID = Annotated[str, Field(strict=True, pattern=r'^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$', max_length=64)]


def normalize_url(value: str) -> str:
    """Lexical normalization only, NOT a network SSRF protection boundary.

    Preserve path/query/fragment bytes, case, trailing slash and empty delimiters.
    No DNS resolution, percent decoding, query sorting or www aliasing.
    """
    if not isinstance(value, str) or not 1 <= len(value) <= 2048:
        raise ValueError('invalid URL')
    if any(c.isspace() or ord(c) < 33 or 127 <= ord(c) <= 159 for c in value) or '\\' in value or re.search(r'%(?:0[0-9a-f]|1[0-9a-f]|7f|5c)', value, re.I) or re.search(r'%(?![0-9a-f]{2})', value, re.I):
        raise ValueError('invalid URL')
    try:
        u = urlsplit(value)
        if u.scheme.lower() not in ('http', 'https') or not u.netloc or '@' in u.netloc:
            raise ValueError('invalid URL')
        if '%' in u.netloc or not u.hostname or u.netloc.endswith(':'):
            raise ValueError('invalid URL')
        # Deliberately restrict this catalog to DNS-style hosts; no IP-literal support.
        host = u.hostname.encode('idna').decode('ascii').lower()
        if len(host) > 253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in host.split('.')):
            raise ValueError('invalid URL')
        scheme = u.scheme.lower()
        if u.port not in (None, 80 if scheme == 'http' else 443):
            raise ValueError('invalid URL')
        result = urlunsplit((scheme, host, u.path, u.query, u.fragment))
        # urlunsplit otherwise erases meaningful empty query/fragment delimiters.
        if '?' in value.split('#', 1)[0] and not u.query:
            result = result.split('#', 1)[0] + '?' + ('#' + u.fragment if '#' in value else '')
        if '#' in value and not u.fragment and not result.endswith('#'):
            result += '#'
        return result
    except (ValueError, UnicodeError):
        raise ValueError('invalid URL') from None


def _url(value):
    normalize_url(value)
    return value  # Original spelling remains evidence.


URL = Annotated[str, Field(strict=True, max_length=2048), BeforeValidator(_url)]


def _day(value):
    if type(value) is date:
        return value
    if type(value) is str and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError('invalid date')


def _instant(value):
    if type(value) is str and len(value) <= 40 and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})', value):
        try:
            value = datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            raise ValueError('invalid timestamp') from None
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError('invalid timestamp')
    return value


Day = Annotated[date, BeforeValidator(_day)]
Instant = Annotated[datetime, BeforeValidator(_instant)]


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True, hide_input_in_errors=True)


class Review(Contract):
    status: Literal['unknown', 'approved', 'rejected']
    evidence_url: URL | None
    reviewed_on: Day | None
    reviewer: ShortText | None
    basis: Text | None

    @model_validator(mode='after')
    def evidence_required(self):
        if self.status != 'unknown' and any(v is None for v in (self.evidence_url, self.reviewed_on, self.reviewer, self.basis)):
            raise ValueError('review requires evidence')
        if self.status == 'unknown' and any(v is not None for v in (self.reviewed_on, self.reviewer)):
            raise ValueError('unknown review cannot claim completion')
        return self


class Provenance(Contract):
    source_url: URL
    source_name: ShortText
    method: Literal['manual_review', 'licensed_dataset', 'owner_supplied']
    sourced_on: Day
    evidence: Text
    software_license: ShortText | None  # Informational; NEVER implies dataset rights.
    dataset_rights: Review


class Cost(Contract):
    status: Literal['unknown', 'verified']
    amount_minor: Annotated[int, Field(ge=0, le=10**12)] | None
    currency: Annotated[str, Field(pattern=r'^[A-Z]{3}$')] | None
    source_url: URL | None
    checked_on: Day | None

    @model_validator(mode='after')
    def coherent(self):
        values = (self.amount_minor, self.currency, self.source_url, self.checked_on)
        if self.status == 'unknown' and any(v is not None for v in values):
            raise ValueError('unknown cost must remain null')
        if self.status == 'verified' and any(v is None for v in values):
            raise ValueError('verified cost requires evidence')
        return self


class Eligibility(Contract):
    status: Literal['unknown', 'eligible', 'ineligible']
    criteria: Text | None
    source_url: URL | None
    checked_on: Day | None

    @model_validator(mode='after')
    def coherent(self):
        if self.status != 'unknown' and any(v is None for v in (self.criteria, self.source_url, self.checked_on)):
            raise ValueError('eligibility requires evidence')
        if self.status == 'unknown' and self.checked_on is not None:
            raise ValueError('unknown eligibility cannot claim completion')
        return self


class LinkPolicy(Contract):
    policy: Literal['unknown', 'nofollow', 'sponsored', 'ugc', 'follow', 'mixed', 'no_link']
    source_url: URL | None
    checked_on: Day | None
    evidence: Text | None

    @model_validator(mode='after')
    def coherent(self):
        if self.policy != 'unknown' and any(v is None for v in (self.source_url, self.checked_on, self.evidence)):
            raise ValueError('link policy requires evidence')
        if self.policy == 'unknown' and self.checked_on is not None:
            raise ValueError('unknown policy cannot claim observation')
        return self


Tags = Annotated[list[ShortText], Field(max_length=20)]


class CatalogEntry(Contract):
    schema_version: Literal['backlink-catalog/v1']
    platform_id: PlatformID
    name: ShortText
    submit_url: URL
    provenance: Provenance
    imported_at: Instant
    last_reviewed_at: Day | None
    category: ShortText
    platform: ShortText
    niches: Tags | None
    languages: Tags | None
    regions: Tags | None
    eligibility: Eligibility
    requires_account: bool | None
    cost: Cost
    terms_review: Review
    claimed_link_policy: LinkPolicy
    observed_link_policy: LinkPolicy
    status: Literal['active', 'deprecated']
    deprecation_reason: Text | None

    @computed_field
    @property
    def normalized_submit_url(self) -> str:
        return normalize_url(self.submit_url)

    @computed_field
    @property
    def normalized_source_url(self) -> str:
        return normalize_url(self.provenance.source_url)

    @model_validator(mode='after')
    def coherent(self):
        if (self.status == 'deprecated') != (self.deprecation_reason is not None):
            raise ValueError('deprecation reason must match status')
        dates = [self.provenance.sourced_on, self.last_reviewed_at,
                 self.provenance.dataset_rights.reviewed_on, self.terms_review.reviewed_on,
                 self.cost.checked_on, self.eligibility.checked_on,
                 self.claimed_link_policy.checked_on, self.observed_link_policy.checked_on]
        if any(d is not None and d > self.imported_at.date() for d in dates):
            raise ValueError('evidence postdates import')
        if self.last_reviewed_at is not None and any(d is not None and d > self.last_reviewed_at for d in dates):
            raise ValueError('review predates evidence')
        return self


class Issue(Contract):
    field: Annotated[str, Field(max_length=200)]
    code: Annotated[str, Field(max_length=64)]


class ProvenanceSummary(Contract):
    source_url_hash: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]
    method: Literal['manual_review', 'licensed_dataset', 'owner_supplied']
    sourced_on: Day
    imported_at: Instant
    last_reviewed_at: Day | None
    dataset_rights: Literal['unknown', 'approved', 'rejected']
    terms_review: Literal['unknown', 'approved', 'rejected']


class PreviewRow(Contract):
    row: Annotated[int, Field(ge=1)]
    status: Literal['invalid', 'duplicate', 'ready', 'unreviewed', 'excluded']
    errors: Annotated[list[Issue], Field(max_length=32)]
    warnings: Annotated[list[Issue], Field(max_length=32)]
    content_hash: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')] | None
    provenance: ProvenanceSummary | None
    # No entry, raw URL, exception text or free-form source content in a report.


Count = Annotated[int, Field(ge=0)]


class ImportReport(Contract):
    schema_version: Literal['backlink-catalog/v1'] = SCHEMA_VERSION
    mode: Literal['preview'] = 'preview'
    persistence_applied: Literal[False] = False
    network_performed: Literal[False] = False
    input_count: Count | None
    valid_count: Count
    invalid_count: Count
    duplicate_count: Count
    ready_count: Count
    unreviewed_count: Count
    excluded_count: Count
    unvalidated_count: Count | None
    rows: Annotated[list[PreviewRow], Field(max_length=MAX_BATCH)]
    errors: Annotated[list[Issue], Field(max_length=32)]
    content_hash: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]


    @model_validator(mode='after')
    def counts_match(self):
        if self.valid_count != self.duplicate_count + self.ready_count + self.unreviewed_count + self.excluded_count:
            raise ValueError('inconsistent valid counts')
        if self.input_count is None:
            if self.unvalidated_count is not None or self.rows or self.valid_count or self.invalid_count:
                raise ValueError('unknown input size must remain unvalidated')
        elif self.unvalidated_count is None or self.input_count != self.valid_count + self.invalid_count + self.unvalidated_count:
            raise ValueError('inconsistent input counts')
        statuses = {'invalid': self.invalid_count, 'duplicate': self.duplicate_count,
                    'ready': self.ready_count, 'unreviewed': self.unreviewed_count, 'excluded': self.excluded_count}
        if any(sum(r.status == status for r in self.rows) != count for status, count in statuses.items()):
            raise ValueError('row counts disagree')
        if [r.row for r in self.rows] != list(range(1, len(self.rows) + 1)):
            raise ValueError('row order disagrees')
        return self
