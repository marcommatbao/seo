"""Strict, immutable contracts for the read-only AIO pilot preview.

Separate from legacy scores: no default zero measurements or API/UI equivalence.
"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class PilotPrompt(Contract):
    id: str
    service: str
    audience: Literal["individual", "business", "diagnostic"]
    language: Literal["vi", "en"]
    intent: Literal["informational", "commercial", "branded_evaluation", "url_diagnostic"]
    brand_class: Literal["branded", "unbranded", "url_seeded"]
    text: str


class PilotService(Contract):
    key: str
    target_url: str
    english_page_status: Literal["unknown"] = "unknown"
    canonical_status: Literal["unknown"] = "unknown"


class Capability(Contract):
    surface: str
    method: Literal["serp_api", "consumer_capture", "manual_capture", "model_api"]
    purpose: Literal["consumer_measurement", "api_diagnostic"]
    access_status: Literal["verified_supported", "unknown", "unsupported", "blocked_access"]
    execution_enabled: Literal[False] = False
    consumer_parity: Literal[False] = False
    gate: str
    owner_role: str = "access_owner"


class SourceObservation(Contract):
    """Foundation only; no ingest endpoint or evidence storage in M0.

    Unknown/missing/error cannot be reported as a negative measurement.
    Recommendation is a reviewed label, never derived from mention/citation.
    """
    status: Literal["missing", "error", "unsupported", "unknown", "observed"]
    feature_present: bool | None = None
    mention: bool | None = None
    citation: bool | None = None
    recommendation: Literal["affirmative", "conditional", "neutral_listing", "negative", "unknown"] | None = None
    raw_references: tuple[str, ...] = ()
    reason: str | None = None

    @model_validator(mode="after")
    def validate_observation(self):
        signals = (self.feature_present, self.mention, self.citation, self.recommendation)
        if self.status != "observed" and (any(v is not None for v in signals) or self.raw_references):
            raise ValueError("Unobserved sources must retain null signals and no references")
        if self.status == "observed" and self.feature_present is None:
            raise ValueError("Observed sources require explicit feature presence")
        if self.feature_present is False and (self.mention is not None or self.citation is not None or self.recommendation is not None or self.raw_references):
            raise ValueError("No AI feature is distinct from negative entity signals")
        if self.status in ("error", "unsupported") and not self.reason:
            raise ValueError("Error/unsupported observations require a reason")
        return self


class PilotManifest(Contract):
    schema_version: Literal["aio-pilot/v1"] = "aio-pilot/v1"
    cohort_version: str
    content_hash: str
    approval_status: Literal["proposed_not_frozen"] = "proposed_not_frozen"
    approved_by: None = None
    frozen_at: None = None
    geography: Literal["Vietnam_requested_not_verified"] = "Vietnam_requested_not_verified"
    url_policy_version: Literal["strict-url/v1"] = "strict-url/v1"
    monthly_cap_usd: Literal[299] = 299
    paid_execution_enabled: Literal[False] = False
    services: tuple[PilotService, ...]
    core_prompts: tuple[PilotPrompt, ...]
    url_diagnostics: tuple[PilotPrompt, ...]
    capabilities: tuple[Capability, ...]
    source_observation: SourceObservation


class PilotPreview(Contract):
    workspace_id: int = Field(gt=0)
    manifest: PilotManifest
