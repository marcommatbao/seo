"""Manual content only. No caller supplied role, actor or verification flag."""
from typing import Annotated, Literal
from pydantic import Field
from app.schemas.backlink_catalog import Contract
from .brand_contracts import Label, Short, Long, SiteURL, Version

Token = Annotated[str, Field(pattern=r'^[a-zA-Z0-9_-]{16,64}$')]
ID = Annotated[str, Field(min_length=1, max_length=36)]


class Content(Contract):
    title: Label
    short_description: Short
    body: Long
    target_url: SiteURL
    language: Annotated[str, Field(pattern=r'^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8}){0,2}$', max_length=32)]
    claims: Annotated[list[Short], Field(max_length=20)]
    sources: Annotated[list[SiteURL], Field(max_length=20)]


class DraftWrite(Contract):
    expected_version: Annotated[int, Field(ge=0, le=2147483646)]
    entry_id: ID
    entry_version: Version
    brand_version: Version
    content: Content


class Decision(Contract):
    expected_sequence: Version
    version: Version
    decision: Literal['approved', 'rejected']
    source: Short
    idempotency_key: Token


class Action(Contract):
    expected_sequence: Version
    version: Version
    action: Literal['copied', 'opened', 'manually_submitted', 'published_claimed']
    source: Short
    source_url: SiteURL | None
    idempotency_key: Token


class Observation(Contract):
    expected_sequence: Version
    version: Version
    state: Literal['unknown', 'present', 'absent', 'unverifiable', 'error', 'stale']
    source: Short
    source_url: SiteURL
    idempotency_key: Token
