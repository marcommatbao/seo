"""Human-only pilot review input; no internal evidence text or AI assertions."""
from datetime import date
from typing import Literal
from pydantic import Field, StrictBool, field_validator, model_validator
from app.schemas.content_planner import EvidenceStrict, EvidenceReviewWrite


class PublicSource(EvidenceStrict):
    url: str
    last_checked: date

    @field_validator('url')
    @classmethod
    def safe_url(cls, value):
        EvidenceReviewWrite.safe_links([value])
        return value

    @field_validator('last_checked')
    @classmethod
    def not_future(cls, value):
        if value > date.today():
            raise ValueError('Source check cannot be in the future')
        return value


class ReviewChecklist(EvidenceStrict):
    factual_claims_checked: StrictBool
    public_sources_checked: StrictBool
    readability_checked: StrictBool
    duplication_cannibalization_checked: StrictBool
    injection_leak_checked: StrictBool
    unsupported_claims_removed: StrictBool
    technical_legal_checked: StrictBool


class DraftReviewWrite(EvidenceStrict):
    expected_hash: str = Field(pattern=r'^[a-f0-9]{64}$')
    decision: Literal['needs_changes', 'approved']
    human_confirmed: Literal[True]
    reason: str = Field(min_length=1, max_length=800)
    checklist: ReviewChecklist
    public_sources: list[PublicSource] = Field(min_length=1, max_length=12)

    @field_validator('*', mode='after')
    @classmethod
    def screen_text(cls, value, info):
        # SHA-256 is structural data, not a phone number/editorial text.
        if info.field_name == 'expected_hash':
            return value
        return super().screen_text(value, info)

    @model_validator(mode='after')
    def complete_approval(self):
        if self.decision == 'approved' and not all(self.checklist.model_dump().values()):
            raise ValueError('Approval requires every human checklist check, including technical/legal')
        return self
