"""Authenticated adapter for the pure supplied-HTML analyzer; no persistence."""
from dataclasses import asdict
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, BeforeValidator, field_validator

from .evidence_contracts import CaptureEnvelope
from .evidence_parser import analyze_evidence, MAX_BYTES, MAX_CHARS


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


def timestamp(value):
    if isinstance(value, str):
        # ISO datetime only; reject numeric epochs and naive timestamps.
        if 'T' not in value:
            raise ValueError('invalid_timestamp')
        value = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError('invalid_timestamp')
    return value


Timestamp = Annotated[datetime, BeforeValidator(timestamp)]
URLText = Annotated[str, Field(min_length=1, max_length=2048)]


class CaptureRequest(StrictModel):
    source_url: URLText
    final_url: URLText
    target_url: URLText
    captured_at: Timestamp | None
    method: Literal['GET', 'browser', 'unknown']
    http_status: Annotated[int, Field(ge=100, le=599)] | None
    content_type: Annotated[str, Field(max_length=256)] | None
    body_complete: bool | None
    truncated: bool | None
    browser_rendered: bool | None
    js_required: bool | None
    login_required: bool | None
    challenge: bool | None


class AnalyzeRequest(StrictModel):
    envelope: CaptureRequest
    html: Annotated[str, Field(max_length=MAX_CHARS)] | None

    @field_validator('html')
    @classmethod
    def byte_limit(cls, value):
        if value is not None and len(value.encode('utf-8')) > MAX_BYTES:
            raise ValueError('body_limit')
        return value


class AnchorResponse(StrictModel):
    ordinal: int
    href: str
    text: str
    empty_anchor: bool
    rel: tuple[str, ...]
    nofollow: bool
    sponsored: bool
    ugc: bool
    follow_interpretation: str


class AnalyzeResponse(StrictModel):
    state: Literal['error', 'unverifiable', 'unknown', 'present_in_supplied_document',
                   'absent_in_complete_static_document']
    reason: str | None
    source_url: str | None
    final_url: str | None
    target_url: str | None
    captured_at: Timestamp | None
    method: Literal['GET', 'browser', 'unknown']
    http_status: int | None
    content_sha256: str | None
    matches: tuple[AnchorResponse, ...]
    matches_truncated: bool
    verification_scope: Literal['supplied_html_unverified_origin']
    parser_policy: Literal['offline-static-exact/v1']
    source: Literal['caller_supplied_html']
    match_policy: Literal['exact_http_resource_fragment_ignored_no_www_alias']
    freshness: Literal['unknown']
    live_verified: Literal[False]
    index_status: Literal['unknown']
    claimed_link_policy: None
    content_type: str | None
    body_complete: bool | None
    truncated: bool | None
    browser_rendered: bool | None
    js_required: bool | None
    login_required: bool | None
    challenge: bool | None
    limitations: tuple[str, ...]


class SafeValidationRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def safe(request):
            try:
                return await handler(request)
            except RequestValidationError:
                raise HTTPException(422, 'invalid_catalog_request') from None
        return safe


def create_evidence_router(writer, body):
    router = APIRouter(route_class=SafeValidationRoute)

    @router.post('/{workspace_id}/evidence/analyze', response_model=AnalyzeResponse)
    async def analyze(workspace_id: int, request: Request, user=Depends(writer)):
        data = await body(request, AnalyzeRequest)
        result = analyze_evidence(CaptureEnvelope(**data.envelope.model_dump()), data.html)
        return AnalyzeResponse.model_validate(asdict(result))

    return router
