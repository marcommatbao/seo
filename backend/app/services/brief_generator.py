"""
GenSeo AI — Brief Generator Service  ★  v7.0
===============================================
Core service: gọi Gemini và parse response.
Tách business logic khỏi router.
"""
from __future__ import annotations

import json
import logging
from typing import AsyncGenerator, Any

from app.core.gemini import get_gemini_model
from app.schemas.content_planner import GenerateBriefRequest
from app.services.brief_prompts import (
    SYSTEM_PROMPT,
    build_user_prompt,
)

logger = logging.getLogger(__name__)


# ── SSE Event types ────────────────────

class SSEEvent:
    """Chuẩn hoá format SSE chunk gửi về FE."""

    @staticmethod
    def chunk(text: str) -> str:
        return (
            f"data: {json.dumps({'type': 'chunk', 'content': text})}\n\n"
        )

    @staticmethod
    def field(field: str, value: Any) -> str:
        return (
            f"data: {json.dumps({'type': 'field', 'field': field, 'value': value})}\n\n"
        )

    @staticmethod
    def done(brief: dict) -> str:
        return (
            f"data: {json.dumps({'type': 'done', 'brief': brief})}\n\n"
        )

    @staticmethod
    def error(message: str, code: str = "GENERATION_ERROR") -> str:
        return (
            f"data: {json.dumps({'type': 'error', 'code': code, 'message': message})}\n\n"
        )

    @staticmethod
    def progress(step: str, pct: int) -> str:
        return (
            f"data: {json.dumps({'type': 'progress', 'step': step, 'pct': pct})}\n\n"
        )


# ── Parser ─────────────────────────────

def _parse_brief_json(raw: str) -> dict:
    """
    Cố gắng parse JSON từ Gemini response.
    Xử lý cả trường hợp Gemini vẫn bọc
    trong ```json ... ``` dù đã set JSON mode.
    """
    text = raw.strip()

    # Strip markdown code blocks nếu có
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1]).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        # Thử tìm JSON object trong text
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
        raise ValueError(
            f"Cannot parse Gemini response as JSON: {e}"
        ) from e


def _extract_field_chunks(
    brief: dict,
) -> list[tuple[str, Any]]:
    """
    Chia brief dict thành sequence các fields
    để stream lần lượt về FE với delay.
    """
    fields = []
    for key in [
        "title",
        "meta_description",
        "h1_suggestion",
        "secondary_keywords",
        "outline",
        "key_points",
        "faq_items",
        "internal_link_suggestions",
        "tone_notes",
        "writing_tips",
        "word_count_breakdown",
    ]:
        if key in brief:
            fields.append((key, brief[key]))
    return fields


# ── Main generator ─────────────────────

async def generate_brief_stream(
    request: GenerateBriefRequest,
) -> AsyncGenerator[str, None]:
    """
    AsyncGenerator gửi SSE events về FE.

    Flow:
      1. progress(connecting, 5%)
      2. Gọi Gemini với stream=True
      3. Accumulate chunks → buffer
      4. progress(generating, 10-90%)
      5. Parse JSON khi stream xong
      6. Stream từng field về FE
      7. done(full_brief)
    """

    yield SSEEvent.progress("connecting", 5)

    try:
        model = get_gemini_model(
            temperature=0.7,
            json_mode=True,
        )
    except Exception as e:
        logger.error("Failed to init Gemini model: %s", e)
        yield SSEEvent.error(
            f"Không thể khởi tạo AI model: {str(e)}",
            code="INIT_ERROR",
        )
        return

    user_prompt = build_user_prompt(
        primary_keyword=request.primary_keyword,
        content_type=request.content_type,
        competitor_urls=request.competitor_urls or [],
        tone_of_voice=request.tone_of_voice or "professional",
        target_audience=request.target_audience or "SEO marketers và chủ doanh nghiệp",
        word_count=request.word_count,
        funnel_stage=request.funnel_stage,
        search_intent=request.search_intent,
        language=getattr(request, 'language', 'vi') or 'vi',
    )

    yield SSEEvent.progress("generating", 10)

    buffer = ""
    chunk_count = 0
    PROGRESS_STEP = 30

    # Slice 3: enforced ideation guardrails (additive, kill-switch aware)
    _planner_gb = ""
    try:
        from app.services.policy_adapter_service import get_guardrails_block
        _planner_gb = get_guardrails_block("content_planner")
    except Exception:
        _planner_gb = ""

    try:
        response = model.generate_content(
            contents=f"{SYSTEM_PROMPT}\n\n{user_prompt}" + (f"\n\n{_planner_gb}" if _planner_gb else ""),
            stream=True,
        )

        for chunk in response:
            if not chunk.text:
                continue

            buffer += chunk.text
            chunk_count += 1

            # Gửi raw chunk để FE hiển thị typing animation
            yield SSEEvent.chunk(chunk.text)

            # Update progress 10% → 80%
            if chunk_count % PROGRESS_STEP == 0:
                pct = min(10 + int(chunk_count / 3), 80)
                yield SSEEvent.progress("generating", pct)

    except Exception as e:
        error_str = str(e)
        if "quota" in error_str.lower() or "resource" in error_str.lower():
            yield SSEEvent.error(
                "Gemini API quota exceeded. Vui lòng thử lại sau.",
                code="QUOTA_EXCEEDED",
            )
        elif "unavailable" in error_str.lower():
            yield SSEEvent.error(
                "Gemini service tạm thời không khả dụng. Vui lòng thử lại.",
                code="SERVICE_UNAVAILABLE",
            )
        else:
            logger.error("Gemini API error: %s", error_str, exc_info=True)
            yield SSEEvent.error(
                f"Lỗi API: {error_str}",
                code="API_ERROR",
            )
        return

    # ── Parse JSON ─────────────────────
    yield SSEEvent.progress("parsing", 85)

    try:
        brief_data = _parse_brief_json(buffer)
    except ValueError as e:
        logger.error(
            "Brief JSON parse error: %s\nRaw: %s",
            str(e), buffer[:500],
        )
        yield SSEEvent.error(
            "Không thể parse kết quả từ AI. Vui lòng thử lại.",
            code="PARSE_ERROR",
        )
        return

    # ── Stream fields về FE ────────────
    yield SSEEvent.progress("streaming_fields", 90)

    fields = _extract_field_chunks(brief_data)
    for field_name, field_value in fields:
        yield SSEEvent.field(field_name, field_value)

    yield SSEEvent.progress("done", 100)
    yield SSEEvent.done(brief_data)
