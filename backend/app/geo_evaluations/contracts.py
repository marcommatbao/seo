from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator


class Typed(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Reference(Typed):
    url: str = Field(min_length=1, max_length=2000)
    domain: str | None = Field(default=None, max_length=255)


class Observation(Typed):
    prompt: str = Field(min_length=1, max_length=2000)
    platform: Literal['gemini', 'ai_overview', 'openai', 'perplexity']
    location_code: int | None = Field(default=None, ge=1, strict=True)
    language_code: str | None = Field(default=None, max_length=10)
    model: str | None = Field(default=None, max_length=100)
    checked_at: datetime | None = None
    observed_at: datetime | None = None
    is_mentioned: StrictBool | None = None
    is_cited: StrictBool | None = None
    has_ai_overview: StrictBool | None = None
    measurement_status: Literal['observed', 'error', 'missing', 'unknown', 'not_observed'] | None = None
    error_reason: str | None = Field(default=None, max_length=200)
    observation_provenance: str | None = Field(default=None, max_length=100)
    real_call_verified: StrictBool | None = None
    references_complete: StrictBool | None = None
    snippet: str = Field(default='', max_length=10000)
    source_references: list[Reference] | None = Field(default=None, max_length=100)
    citation_position: int | None = Field(default=None, ge=1, strict=True)
    search_volume: int | None = Field(default=None, ge=0, strict=True)
    competitor_aio_domains: list[str] | None = Field(default=None, max_length=100)
    citation_url: str | None = Field(default=None, max_length=2000)

    @model_validator(mode='after')
    def honest(self):
        if self.platform == 'ai_overview' and self.measurement_status != 'observed':
            if any(v is not None for v in (self.is_mentioned, self.is_cited, self.has_ai_overview)):
                raise ValueError('Unobserved AIO dimensions must be null')
        if self.measurement_status in ('error', 'missing', 'unknown', 'not_observed'):
            if self.is_mentioned is not None or self.is_cited is not None:
                raise ValueError('Failed measurements must be null')
        return self


class Batch(Typed):
    source_id: str = Field(min_length=1, max_length=160)
    source: Literal['imported_scan_response', 'db_snapshot'] = 'imported_scan_response'
    workspace_id: int = Field(gt=0, strict=True)
    brand_name: str = Field(min_length=1, max_length=255)
    domain: str | None = Field(default=None, max_length=255)
    scan_date: datetime | None = None
    expected_platforms: list[Literal['gemini', 'ai_overview', 'openai', 'perplexity']] = Field(min_length=1, max_length=4)
    observations: list[Observation] = Field(min_length=1, max_length=400)

    @model_validator(mode='after')
    def unique(self):
        keys = [(r.prompt, r.platform) for r in self.observations]
        if len(keys) != len(set(keys)) or len(set(self.expected_platforms)) != len(self.expected_platforms):
            raise ValueError('Duplicate question/platform')
        if any(r.platform not in self.expected_platforms for r in self.observations):
            raise ValueError('Unexpected platform')
        return self


class EvaluationCreate(Typed):
    name: str = Field(min_length=1, max_length=100)
    batches: list[Batch] = Field(min_length=1, max_length=20)

    @field_validator('name')
    @classmethod
    def single_line(cls, value):
        if any(ord(c) < 32 for c in value):
            raise ValueError('Name must be one line')
        return value

    @model_validator(mode='after')
    def bounded(self):
        if sum(len(b.observations) for b in self.batches) > 2000:
            raise ValueError('At most 2000 observations')
        keys = [(b.workspace_id, r.prompt, r.platform) for b in self.batches for r in b.observations]
        if len(keys) != len(set(keys)) or len({(b.workspace_id, b.source_id) for b in self.batches}) != len(self.batches):
            raise ValueError('Repeated source or question/platform across batches')
        if len(self.model_dump_json().encode()) > 2_000_000:
            raise ValueError('Dataset exceeds 2 MB')
        return self


class SnapshotSelection(Typed):
    name: str = Field(min_length=1, max_length=100)
    snapshot_ids: list[int] = Field(min_length=1, max_length=20)

    @field_validator('name')
    @classmethod
    def name_valid(cls, value):
        return EvaluationCreate.single_line(value)

    @field_validator('snapshot_ids')
    @classmethod
    def ids_valid(cls, values):
        if any(type(v) is not int or v <= 0 for v in values) or len(values) != len(set(values)):
            raise ValueError('Select unique positive snapshot IDs')
        return values
