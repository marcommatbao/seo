"""
GenSeo AI — GEO Monitor Pydantic Schemas
==========================================
Request / Response models for Module 2: GEO (Generative Engine Optimization) Monitor.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional, Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class SentimentType(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class ActionTimeframe(str, Enum):
    DAY_30 = "30_days"
    DAY_60 = "60_days"
    DAY_90 = "90_days"


# ---------------------------------------------------------------------------
# Sub-models — 4 chiều phân tích
# ---------------------------------------------------------------------------

class AIShareOfVoice(BaseModel):
    """Chiều 1 — AI Share of Voice."""
    brand_mention_count: int = 0
    competitor_mentions: list[dict] = Field(
        default_factory=list,
        description="[{name: 'Competitor A', count: 5}, ...]"
    )
    share_percentage: float = Field(0.0, description="% thương hiệu được mention vs tổng")
    analysis: str = ""
    platforms_checked: list[str] = Field(
        default_factory=lambda: [
            "Google AI Overviews", "ChatGPT", "Perplexity AI", "Gemini", "Microsoft Copilot"
        ]
    )


class CitationQuality(BaseModel):
    """Chiều 2 — Citation Quality Audit."""
    cited_urls: list[str] = Field(default_factory=list, description="URLs đang được AI cite")
    ai_parseable_pages: list[dict] = Field(
        default_factory=list,
        description="[{url: '...', format: 'FAQ/How-to/Definition', score: 8}]"
    )
    uncited_high_value: list[dict] = Field(
        default_factory=list,
        description="Trang giá trị cao nhưng chưa được AI cite"
    )
    analysis: str = ""


class SentimentAnalysis(BaseModel):
    """Chiều 3 — Sentiment & Narrative Analysis."""
    overall_sentiment: Optional[SentimentType] = None   # None = chưa đo
    sentiment_score: Optional[float] = Field(None, ge=-1.0, le=1.0, description="-1 negative → +1 positive; null = chưa đo")
    narrative_summary: str = ""
    key_themes: list[str] = Field(default_factory=list)
    content_recommendations: list[str] = Field(default_factory=list)


class GEOActionItem(BaseModel):
    """Một action item trong GEO roadmap."""
    timeframe: ActionTimeframe
    action: str
    priority: str = "high"  # high / medium / low
    expected_impact: str = ""


class GEOActionPlan(BaseModel):
    """Chiều 4 — GEO Action Plan."""
    faq_schema_pages: list[str] = Field(default_factory=list, description="URLs cần thêm FAQ Schema")
    eeat_improvements: list[str] = Field(default_factory=list)
    conversational_optimizations: list[str] = Field(default_factory=list)
    roadmap: list[GEOActionItem] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Request / Response
# ---------------------------------------------------------------------------

class GEOMonitorRequest(BaseModel):
    """Request: Phân tích GEO."""
    brand_name: str = Field(..., min_length=1, description="Tên thương hiệu")
    website_url: Optional[str] = Field(None, description="URL website")
    competitors: list[str] = Field(
        default_factory=list,
        description="Danh sách đối thủ cạnh tranh (tên hoặc URL)"
    )
    industry: Optional[str] = Field(None, description="Ngành nghề kinh doanh")
    target_queries: list[str] = Field(
        default_factory=list,
        description="Các query quan trọng cần theo dõi"
    )


class GEOMonitorResponse(BaseModel):
    """Response: Kết quả phân tích GEO."""
    success: bool = True
    brand_name: str
    geo_score: Optional[int] = Field(None, ge=0, le=100, description="GEO Score tổng")

    share_of_voice: AIShareOfVoice = Field(default_factory=AIShareOfVoice)
    citation_quality: CitationQuality = Field(default_factory=CitationQuality)
    sentiment: SentimentAnalysis = Field(default_factory=SentimentAnalysis)
    action_plan: GEOActionPlan = Field(default_factory=GEOActionPlan)

    summary: list[str] = Field(default_factory=list, description="Top 3 key findings")
    error: Optional[str] = None

    provenance: Optional[dict] = Field(
        default=None,
        description=(
            "Proof the mention/citation/score numbers above came from real "
            "per-provider API calls (ai_visibility_service), not a simulated/"
            "guessed completion — the v1.0 failure mode this module was "
            "rewritten to eliminate. None only on the error/fallback path."
        ),
    )


# Evidence is deterministic; provider advice never establishes page facts.


class AuditContract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AuditFinding(AuditContract):
    rule: Literal["title", "h1", "json_ld"]
    rule_version: Literal["1"] = "1"
    source_url: str
    observed_status: Literal["present", "absent", "invalid", "unknown"]
    evidence: str = Field(max_length=160)


class AuditAdviceItem(AuditContract):
    criteria: str = Field(max_length=120)
    status: Literal["passed", "warning", "failed"]
    score: int = Field(ge=0, le=100)
    feedback: str = Field(max_length=1000)


class LandingCheck(AuditFinding):
    """Static HTML observations, never a score or rendered/HTTP assertion."""
    rule: Literal["title", "h1", "description", "canonical", "internal_links",
                  "cta_candidate", "structured_data_presence"]
    observed_status: Literal["present", "absent", "candidate", "unknown"]
    location: str = Field(max_length=100)


class AuditAdvice(AuditContract):
    readiness_score: int = Field(ge=0, le=100)
    checklist: list[AuditAdviceItem] = Field(max_length=5)
    action_plan: list[Annotated[str, Field(max_length=1000)]] = Field(max_length=10)

    @model_validator(mode="after")
    def reject_unsafe_advice(self):
        import re
        text = " ".join(self.action_plan + [i.criteria + i.feedback for i in self.checklist])
        if re.search(r"[<>]|(?:api[_-]?key|password|secret|token)\s*[:=]", text, re.I):
            raise ValueError("Unsafe advice text")
        return self


class AuditURLDetails(AuditContract):
    url: str
    title: str = ""
    h1_count: int = 0
    schema_count: int = 0


class AuditReadinessResponse(AuditContract):
    status: Literal["available", "partial", "unavailable"]
    source_status: Literal["observed", "unavailable"]
    advice_status: Literal["available", "unavailable"] = "unavailable"
    platform_scope: Literal["unknown"] = "unknown"
    score_kind: Literal["llm_advice_not_measurement"] = "llm_advice_not_measurement"
    readiness_score: int | None = Field(default=None, ge=0, le=100)
    checklist: list[AuditAdviceItem] = Field(default_factory=list)
    action_plan: list[str] = Field(default_factory=list)
    findings: list[AuditFinding] = Field(default_factory=list)
    landing_checks: list[LandingCheck] = Field(default_factory=list, max_length=7)
    url_details: AuditURLDetails
    error: Literal["source_unavailable", "advice_unavailable"] | None = None
