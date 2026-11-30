from typing import Annotated
from pydantic import Field
from app.schemas.backlink_catalog import Contract, MAX_BATCH

Digest = Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]


class Preview(Contract):
    rows: Annotated[list[dict], Field(max_length=MAX_BATCH)]


class Apply(Contract):
    expected_revision: Annotated[int, Field(ge=0)]
    fingerprint: Digest
    idempotency_token: Annotated[str, Field(pattern=r'^[a-zA-Z0-9_-]{16,64}$')]
    selected_rows: Annotated[list[Annotated[int, Field(ge=1, le=MAX_BATCH)]], Field(min_length=1, max_length=MAX_BATCH)]


class Rollback(Contract):
    expected_revision: Annotated[int, Field(ge=0)]
