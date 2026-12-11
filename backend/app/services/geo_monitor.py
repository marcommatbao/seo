"""
GenSeo AI — GEO Monitor Service  ★  Module 2
===============================================
Generative Engine Optimization Monitor — brand visibility across AI-generated
results.

v2.0: Numeric visibility/mention/citation/score data now comes from REAL
per-provider checks (ai_visibility_service — real OpenAI/Gemini/Perplexity
chat-completion calls + real DataForSEO/SerpAPI AI Overview SERP data), the
same plumbing used by the live `/api/v1/geo/visibility/*` routes. Gemini is
only used for the genuinely interpretive/advisory parts (citation-format
classification, narrative summary, 30/60/90-day action plan) reasoning OVER
that real data — it is never asked to invent the mention/citation/score
numbers themselves (that was the v1.0 behavior and is fabricated data).
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional

from google import genai
from google.genai import types

from app.config import get_settings
from app.schemas.geo import (
    GEOMonitorRequest,
    GEOMonitorResponse,
    AIShareOfVoice,
    CitationQuality,
    SentimentAnalysis,
    SentimentType,
    GEOActionPlan,
    GEOActionItem,
    ActionTimeframe,
)

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  GEMINI ADVISORY PROMPT — reasons over REAL data, never invents numbers
# ══════════════════════════════════════════════════════════════════════

GEO_ADVISORY_SYSTEM_PROMPT = """\
Bạn là chuyên gia GEO (Generative Engine Optimization). Bạn được cung cấp DỮ LIỆU THỰC TẾ \
đã đo lường (real API calls tới OpenAI/Gemini/Perplexity/Google AI Overview) về mức độ hiển thị \
thương hiệu trên các nền tảng AI — KHÔNG phải ước tính.

## NHIỆM VỤ
Dựa HOÀN TOÀN trên dữ liệu thực tế được cung cấp, hãy PHÂN TÍCH và ĐỀ XUẤT hành động.
TUYỆT ĐỐI KHÔNG tự bịa ra số liệu mention/citation/score mới — những con số đó đã được đo thật.

## QUY TẮC
1. Trả về CHỈ JSON hợp lệ, không markdown, không giải thích ngoài.
2. Tất cả nội dung viết bằng tiếng Việt.
3. Chỉ dùng URL/prompt CÓ THẬT trong dữ liệu được cung cấp — không bịa URL mới.
"""

GEO_ADVISORY_USER_PROMPT = """\
Dữ liệu THỰC TẾ đã đo lường cho thương hiệu "{brand_name}" ({website_url}):

{real_data_json}

Dựa trên dữ liệu thực tế ở trên, hãy:
1. Phân loại citation quality: với mỗi URL trong "cited_urls", ước lượng format nội dung \
(FAQ/How-to/Definition/Other) và điểm dễ-được-AI-cite (1-10).
2. Từ "uncited_prompts_sample" (câu hỏi được kiểm tra nhưng thương hiệu chưa được cite ở đâu), \
gợi ý 3-5 chủ đề/URL nên tối ưu thêm để tăng khả năng được AI cite.
3. Viết narrative_summary mô tả câu chuyện thương hiệu dựa trên sentiment/key_attributes thực tế.
4. Đề xuất content_recommendations cụ thể.
5. Xây dựng action_plan 30/60/90 ngày (FAQ schema, E-E-A-T, conversational optimization).
6. Tóm tắt 3 findings quan trọng nhất dựa trên số liệu thực tế ở trên.

Trả về JSON:
{{
  "citation_quality": {{
    "ai_parseable_pages": [{{"url": "...", "format": "FAQ/How-to/Definition/Other", "score": <1-10>}}],
    "uncited_high_value": [{{"topic": "...", "reason": "..."}}],
    "analysis": "Phân tích ngắn gọn dựa trên dữ liệu thực..."
  }},
  "sentiment": {{
    "narrative_summary": "...",
    "content_recommendations": ["rec1", "rec2"]
  }},
  "action_plan": {{
    "faq_schema_pages": ["url1"],
    "eeat_improvements": ["improvement1"],
    "conversational_optimizations": ["opt1"],
    "roadmap": [
      {{"timeframe": "30_days", "action": "...", "priority": "high", "expected_impact": "..."}},
      {{"timeframe": "60_days", "action": "...", "priority": "medium", "expected_impact": "..."}},
      {{"timeframe": "90_days", "action": "...", "priority": "low", "expected_impact": "..."}}
    ]
  }},
  "summary": ["Finding 1", "Finding 2", "Finding 3"]
}}
CHỈ TRẢ VỀ JSON."""


# ══════════════════════════════════════════════════════════════════════
#  GEO MONITOR SERVICE
# ══════════════════════════════════════════════════════════════════════

class GEOMonitor:
    """Real-data GEO analysis for brand visibility in AI results, with Gemini
    reasoning over that real data for the advisory/interpretive fields."""

    def __init__(self) -> None:
        self._client: genai.Client | None = None

    def _ensure_client(self) -> genai.Client:
        settings = get_settings()
        if not settings.GEMINI_API_KEY:
            raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY not set.")
        from app.core.gemini import gemini_client  # client theo khoá của khách đang gọi
        return gemini_client(settings.GEMINI_API_KEY, 45000)

    async def analyze(self, request: GEOMonitorRequest) -> GEOMonitorResponse:
        """Run full GEO analysis sourced from real per-provider visibility checks."""
        try:
            from app.services.ai_visibility_service import ai_visibility_service

            # Full real scan (engines=None) — reuses the exact same plumbing as
            # the live /api/v1/geo/visibility/scan route: real OpenAI/Gemini/
            # Perplexity chat calls + real DataForSEO/SerpAPI AI Overview data,
            # plus Gemini reasoning OVER those real results for sentiment/
            # competitor detection (not a guess — see _analyze_sentiment /
            # _detect_competitors in ai_visibility_service.py). workspace_id=0
            # + db=None: this endpoint has no workspace/DB context (orphan
            # route, no frontend caller today) — scan_visibility() already
            # supports db=None (skips all persistence, pure computation).
            vis_result = await asyncio.wait_for(
                ai_visibility_service.scan_visibility(
                    workspace_id=0,
                    brand_name=request.brand_name,
                    domain=request.website_url,
                    prompts=list(request.target_queries or []),
                    industry=request.industry,
                    competitors=list(request.competitors or []),
                    db=None,
                    engines=None,
                ),
                timeout=150.0,
            )

            return await self._build_response_from_real_data(request, vis_result)

        except ValueError as ve:
            logger.error("GEO config error: %s", ve)
            return self._build_fallback(request.brand_name, str(ve))
        except Exception as exc:
            logger.error("GEO analysis failed: %s", exc, exc_info=True)
            return self._build_fallback(request.brand_name, str(exc))

    # ──────────────────────────────────────────────────────────────────
    #  Adapter — real vis_result → GEOMonitorResponse shape
    # ──────────────────────────────────────────────────────────────────

    async def _build_response_from_real_data(self, request: GEOMonitorRequest, vis: dict) -> GEOMonitorResponse:
        brand_name = request.brand_name

        # Real cited URLs from actual provider results (dedup, preserve order)
        cited_urls: list[str] = []
        seen: set[str] = set()
        for r in vis.get("results", []):
            u = r.get("citation_url")
            if u and u not in seen:
                seen.add(u)
                cited_urls.append(u)

        # Real prompts checked but never cited anywhere — advisory candidate list
        all_prompts = list({r["prompt"] for r in vis.get("results", []) if r.get("prompt")})
        cited_prompts = {r["prompt"] for r in vis.get("results", []) if r.get("is_cited")}
        uncited_prompts = [p for p in all_prompts if p not in cited_prompts][:10]

        competitors_detected = vis.get("competitors_detected", [])
        competitor_mentions = [
            {"name": c.get("name", ""), "count": c.get("mentions", 0)}
            for c in competitors_detected if c.get("name")
        ]

        # Provenance — every entry in vis["results"] was stamped
        # `real_call_verified` in ai_visibility_service._check_all_providers.
        # Surfaced here so a contract test can assert this response is
        # grounded in real calls without re-deriving it from `results`.
        _results = vis.get("results", [])
        provenance = {
            "real_call_verified": all(r.get("real_call_verified") for r in _results) if _results else False,
            "providers_called": sorted({r.get("platform") for r in _results if r.get("platform")}),
            "prompts_checked": len(all_prompts),
        }

        real_summary = {
            "brand_mention_count": vis.get("total_mentions", 0),
            "total_citations": vis.get("total_citations", 0),
            "cited_urls": cited_urls[:15],
            "uncited_prompts_sample": uncited_prompts,
            "distribution_by_llm": vis.get("distribution_by_llm", []),
            "sentiment_overall": vis.get("sentiment_overall"),
            "sentiment_score": vis.get("sentiment_score"),
            "key_attributes": vis.get("brand_attributes", []),
            "competitors_detected": competitors_detected,
            "share_of_voice": vis.get("share_of_voice", 0.0),
            "geo_score": vis.get("geo_score"),
        }

        advisory = await self._generate_advisory(brand_name, request.website_url, real_summary)
        cq_data = advisory.get("citation_quality", {})
        sent_data = advisory.get("sentiment", {})
        ap_data = advisory.get("action_plan", {})

        # Không đo được cảm xúc → None ("Chưa đo"), không mặc định "neutral".
        sentiment_str = (vis.get("sentiment_overall") or "").lower()
        try:
            sentiment_type = SentimentType(sentiment_str) if sentiment_str else None
        except ValueError:
            sentiment_type = None

        roadmap_items = []
        for item in ap_data.get("roadmap", []):
            tf_str = item.get("timeframe", "30_days")
            try:
                timeframe = ActionTimeframe(tf_str)
            except ValueError:
                timeframe = ActionTimeframe.DAY_30
            roadmap_items.append(GEOActionItem(
                timeframe=timeframe,
                action=item.get("action", ""),
                priority=item.get("priority", "medium"),
                expected_impact=item.get("expected_impact", ""),
            ))

        share_pct = real_summary["share_of_voice"]
        sov_analysis = (
            f"Thương hiệu \"{brand_name}\" được nhắc đến {real_summary['brand_mention_count']} lần và "
            f"được cite {real_summary['total_citations']} lần trên {len(real_summary['distribution_by_llm'])} "
            f"nền tảng AI (dữ liệu thực tế từ {len(all_prompts)} câu hỏi kiểm tra thật qua OpenAI/Gemini/"
            f"Perplexity/Google AI Overview). Share of voice ước tính {share_pct}% so với các đối thủ "
            f"được nhắc đến cùng."
        )

        return GEOMonitorResponse(
            success=True,
            brand_name=brand_name,
            geo_score=(min(100, max(0, int(round(real_summary["geo_score"])))))
                       if real_summary["geo_score"] is not None else None,
            share_of_voice=AIShareOfVoice(
                brand_mention_count=real_summary["brand_mention_count"],
                competitor_mentions=competitor_mentions,
                share_percentage=share_pct,
                analysis=sov_analysis,
            ),
            citation_quality=CitationQuality(
                cited_urls=cited_urls,
                ai_parseable_pages=cq_data.get("ai_parseable_pages", []),
                uncited_high_value=cq_data.get("uncited_high_value", []),
                analysis=cq_data.get("analysis", ""),
            ),
            sentiment=SentimentAnalysis(
                overall_sentiment=sentiment_type,
                sentiment_score=(float(real_summary["sentiment_score"]) if real_summary["sentiment_score"] is not None else None),
                narrative_summary=sent_data.get("narrative_summary", ""),
                key_themes=real_summary["key_attributes"],
                content_recommendations=sent_data.get("content_recommendations", []),
            ),
            action_plan=GEOActionPlan(
                faq_schema_pages=ap_data.get("faq_schema_pages", []),
                eeat_improvements=ap_data.get("eeat_improvements", []),
                conversational_optimizations=ap_data.get("conversational_optimizations", []),
                roadmap=roadmap_items,
            ),
            summary=advisory.get("summary", []),
            provenance=provenance,
        )

    async def _generate_advisory(self, brand_name: str, website_url: Optional[str], real_summary: dict) -> dict:
        """Gemini reasoning OVER real, already-measured data — advisory/
        interpretive fields only. Never asked to invent mention/citation/score
        numbers (those are already real, computed by ai_visibility_service).
        Falls back to an empty dict (never fabricated data) if unavailable."""
        try:
            client = self._ensure_client()
            settings = get_settings()
        except Exception as e:
            logger.warning("Advisory Gemini unavailable (non-blocking): %s", e)
            return {}

        try:
            user_prompt = GEO_ADVISORY_USER_PROMPT.format(
                brand_name=brand_name,
                website_url=website_url or "(không cung cấp)",
                real_data_json=json.dumps(real_summary, ensure_ascii=False, default=str),
            )

            try:
                from app.services.policy_adapter_service import get_guardrails_block
                _gb = get_guardrails_block("geo_monitor")
                if _gb:
                    # Prompt ends with a "return this JSON schema" instruction —
                    # appending guidance after it can push Gemini to add prose and
                    # break the JSON parse, so re-anchor to JSON-only at the end.
                    user_prompt = (
                        f"{user_prompt}\n\n{_gb}\n\n(Lưu ý: các chính sách trên chỉ để tham khảo khi "
                        "phân tích — vẫn phải trả lời ĐÚNG định dạng JSON đã yêu cầu ở trên, không thêm "
                        "giải thích nào khác ngoài JSON.)"
                    )
            except Exception:
                pass

            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    thinking_config=types.ThinkingConfig(thinking_budget=1024),
                    system_instruction=GEO_ADVISORY_SYSTEM_PROMPT,
                    temperature=0.3,
                    max_output_tokens=5120,  # 4096 answer + 1024 thinking headroom
                    response_mime_type="application/json",
                ),
            )
            return self._extract_json(response.text or "")
        except Exception as e:
            logger.warning("GEO advisory generation failed (non-blocking): %s", e)
            return {}

    # ──────────────────────────────────────────────────────────────────
    #  Parsing / Fallback
    # ──────────────────────────────────────────────────────────────────

    @staticmethod
    def _extract_json(raw: str) -> dict:
        import re
        text = (raw or "").strip()
        fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if fence:
            text = fence.group(1).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start, end = text.find("{"), text.rfind("}")
            if start != -1 and end > start:
                return json.loads(text[start:end + 1])
            raise ValueError(f"Invalid JSON from Gemini: {text[:200]}")

    @staticmethod
    def _build_fallback(brand_name: str, error: str) -> GEOMonitorResponse:
        return GEOMonitorResponse(
            success=False,
            brand_name=brand_name,
            geo_score=None,
            summary=[f"GEO analysis thất bại: {error}"],
            error=error,
        )


# ══════════════════════════════════════════════════════════════════════
#  Module-level convenience
# ══════════════════════════════════════════════════════════════════════

_monitor = GEOMonitor()


async def analyze_geo(request: GEOMonitorRequest) -> GEOMonitorResponse:
    """Module-level wrapper."""
    return await _monitor.analyze(request)
