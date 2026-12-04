"""Small strict requests; target query is private business metadata, never stripped."""
import re
from urllib.parse import urlsplit, parse_qsl, unquote
from typing import Annotated, Literal
from pydantic import Field, field_validator
from .evidence_api import StrictModel, URLText, AnalyzeResponse, AnchorResponse
from .safe_fetch import _url
from .evidence_parser import _identity


class JobRequest(StrictModel):
    source_url: URLText
    target_url: URLText
    terms_reviewed: Literal[True]
    idempotency_key: Annotated[str, Field(min_length=1, max_length=100, pattern=r'^[A-Za-z0-9_.:-]+$')]

    @field_validator('terms_reviewed', mode='before')
    @classmethod
    def affirmative(cls, value):
        if value is not True:
            raise ValueError('terms_required')
        return value

    @field_validator('source_url', 'target_url')
    @classmethod
    def url_policy(cls, value, info):
        try:
            u = urlsplit(value)
            if '#' in value or u.username or u.password:
                raise ValueError()
            if info.field_name == 'source_url':
                if u.query or '?' in value:
                    raise ValueError()
                _url(value)
            else:
                _identity(value)
                for key, _ in parse_qsl(u.query, keep_blank_values=True):
                    if re.search(r'token|secret|password|passwd|auth|credential|signature|api.?key|session|cookie|code|jwt',
                                 unquote(key), re.I):
                        raise ValueError()
        except Exception:
            raise ValueError('url_policy') from None
        return value


class JobView(StrictModel):
    id: str
    workspace_id: int
    actor_id: int
    source_url: str
    target_url: str
    target_digest: str
    state: Literal['queued', 'running', 'succeeded', 'unverifiable', 'failed', 'cancelled']
    created_at: int
    updated_at: int
    attempts: int
    lease_until: int | None
    reason: str | None
    terms_reviewed: bool
    capture_id: str | None


class StoredEvidenceResponse(AnalyzeResponse):
    matches: Annotated[tuple[AnchorResponse, ...], Field(max_length=20)]


class CaptureView(StrictModel):
    id: str
    job_id: str
    workspace_id: int
    actor_id: int
    stored_at: int
    transport_method: Literal['dns_pinned_http/v1']
    result: StoredEvidenceResponse


class ScheduleRequest(JobRequest):
    # Reuse the exact job URL and affirmative consent validators; no request key.
    idempotency_key: None = None
    enabled: Annotated[bool, Field(strict=True)] = False
    interval_seconds: Annotated[int, Field(strict=True, ge=86400, le=31536000)] = 86400


class SchedulePatch(StrictModel):
    expected_version: Annotated[int, Field(strict=True, ge=1)]
    enabled: Annotated[bool, Field(strict=True)]
    terms_reviewed: Annotated[bool, Field(strict=True)]


class ScheduleView(StrictModel):
    id: str
    workspace_id: int
    actor_id: int
    source_url: str
    target_url: str
    target_digest: str
    terms_reviewed: bool
    enabled: bool
    version: int
    interval_seconds: int
    next_due: int
    retry_after: int
    created_at: int
    updated_at: int
