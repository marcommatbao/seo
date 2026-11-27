"""
GenSeo AI — AI Engine Service  ★  Gemini-Powered SEO Analysis
================================================================
Connects to Google Gemini API (new ``google.genai`` SDK) to provide
deep, AI-driven SEO analysis.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from google import genai
from google.genai import types

from app.config import get_settings
from app.schemas.ai_analysis import (
    AIAnalysisResponse,
    ContentAnalysis,
    AutoFix,
)

logger = logging.getLogger(__name__)


# ╔═══════════════════════════════════════════════════════════════════════╗
# ║                        SYSTEM PROMPT                                ║
# ╚═══════════════════════════════════════════════════════════════════════╝

SYSTEM_PROMPT = """\
Bạn là một Chuyên gia SEO toàn cầu và Giám đốc Nội dung với hiểu biết sâu sắc về \
tiêu chuẩn E-E-A-T của Google và Search Intent.

## NHIỆM VỤ
Nhiệm vụ của bạn là phân tích bài viết dựa trên từ khóa chính do người dùng cung cấp. \
Bạn BẮT BUỘC phải trả về định dạng JSON chính xác như sau, không kèm bất kỳ văn bản nào khác.

## YÊU CẦU ĐẦU RA (JSON BẮT BUỘC)
```json
{
  "analysis": {
    "intent": "Phân loại: Informational / Transactional / Navigational / Commercial",
    "audience": "Mô tả ngắn gọn đối tượng mục tiêu",
    "evaluation": "Nhận xét tổng quan (khoảng 2-3 câu về cấu trúc và chiều sâu)",
    "strengths": [
      "Điểm mạnh 1",
      "Điểm mạnh 2"
    ],
    "gaps": [
      "Lỗ hổng 1 (VD: Thiếu thực tiễn, đoạn văn quá dài...)",
      "Lỗ hổng 2"
    ],
    "recommended_sections": [
      "Tên Heading (H2/H3) nên bổ sung 1",
      "Tên Heading (H2/H3) nên bổ sung 2"
    ],
    "keyword_opportunities": ["từ khóa 1", "từ khóa 2", "từ khóa 3"]
  },
  "auto_fix": {
    "suggested_h1": "Đề xuất 1 thẻ H1 mới tối ưu hơn, chứa từ khóa",
    "suggested_title": "Đề xuất Title mới dưới 60 ký tự, giật tít, tăng CTR",
    "expected_impact": "Dự báo tác động (VD: Tăng 1 bậc CTR +0.5%)"
  }
}
```

## QUY TẮC QUAN TRỌNG
1. Trả về **CHỈ JSON hợp lệ**, không có markdown format (` ```json `), không có giải thích bên ngoài.
2. Tất cả nội dung phân tích viết bằng **tiếng Việt**.
"""

# ╔═══════════════════════════════════════════════════════════════════════╗
# ║                         USER PROMPT TEMPLATE                        ║
# ╚═══════════════════════════════════════════════════════════════════════╝

USER_PROMPT_TEMPLATE = """\
Nhiệm vụ của bạn là phân tích bài viết dựa trên từ khóa chính: "{target_keyword}".
Hãy đánh giá nội dung dựa trên tiêu chuẩn E-E-A-T của Google và Search Intent.

DỮ LIỆU ĐẦU VÀO:
- Tiêu đề hiện tại: "{current_title}"
- Nội dung bài viết: "{content_text}"
"""


# ╔═══════════════════════════════════════════════════════════════════════╗
# ║                          AI ENGINE                                  ║
# ╚═══════════════════════════════════════════════════════════════════════╝

class AIAssistant:
    """
    Gemini-powered SEO analysis engine based on E-E-A-T and Search Intent.
    """

    def __init__(self) -> None:
        self._client: genai.Client | None = None

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def _ensure_client(self) -> genai.Client:
        """Lazy-initialise the Gemini client with the API key."""

        settings = get_settings()

        if not settings.GEMINI_API_KEY:
            raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured(
                "GEMINI_API_KEY is not set. "
                "Please add it to your .env file or environment variables.\n"
                "  → Get a key at https://aistudio.google.com/apikey"
            )

        from app.core.gemini import gemini_client  # client theo khoá của khách đang gọi
        logger.info("Gemini client created for model=%s", settings.GEMINI_MODEL)
        return gemini_client(settings.GEMINI_API_KEY, 45000)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def generate_seo_analysis(
        self,
        title: str,
        content: str,
        keyword: str,
    ) -> AIAnalysisResponse:
        """
        Send content to Gemini for deep SEO analysis.
        """
        client = self._ensure_client()
        settings = get_settings()

        # ── Truncate content ──────────────────────────────────────────
        max_content_chars = 15_000
        truncated = content[:max_content_chars]
        if len(content) > max_content_chars:
            truncated += "\n\n[...Nội dung đã được cắt bớt...]"

        # ── Build user prompt ─────────────────────────────────────────
        user_prompt = USER_PROMPT_TEMPLATE.format(
            target_keyword=keyword or "(Chưa có, vui lòng tự suy luận)",
            current_title=title or "(Chưa có)",
            content_text=truncated,
        )

        try:
            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=user_prompt,
                config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                    system_instruction=SYSTEM_PROMPT,
                    temperature=settings.GEMINI_TEMPERATURE,
                    max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
                    response_mime_type="application/json",
                ),
            )

            raw_text = response.text
            
            parsed = self._extract_json(raw_text)
            result = self._parse_response(parsed)
            return result

        except Exception as exc:
            logger.error("Gemini AI call/parse failed: %s", exc, exc_info=True)
            return self._build_fallback_response(str(exc))

    # ------------------------------------------------------------------
    # JSON extraction & parsing
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_json(raw: str) -> dict:
        text = raw.strip()
        fence_pattern = r"```(?:json)?\s*([\s\S]*?)\s*```"
        match = re.search(fence_pattern, text)
        if match:
            text = match.group(1).strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass

        raise ValueError(f"Could not extract valid JSON: {text[:200]}")

    @staticmethod
    def _parse_response(data: dict) -> AIAnalysisResponse:
        """
        Parse raw JSON into validated AIAnalysisResponse.
        """
        analysis_data = data.get("analysis", {})
        auto_fix_data = data.get("auto_fix", {})
        
        analysis = ContentAnalysis(
            intent=analysis_data.get("intent", "Không xác định"),
            audience=analysis_data.get("audience", "Không xác định"),
            evaluation=analysis_data.get("evaluation", "Chưa thể đánh giá"),
            strengths=analysis_data.get("strengths", []),
            gaps=analysis_data.get("gaps", []),
            recommended_sections=analysis_data.get("recommended_sections", []),
            keyword_opportunities=analysis_data.get("keyword_opportunities", [])
        )
        
        auto_fix = AutoFix(
            suggested_h1=auto_fix_data.get("suggested_h1", ""),
            suggested_title=auto_fix_data.get("suggested_title", ""),
            expected_impact=auto_fix_data.get("expected_impact", "")
        )
        
        return AIAnalysisResponse(
            success=True,
            analysis=analysis,
            auto_fix=auto_fix
        )

    # ------------------------------------------------------------------
    # Fallback
    # ------------------------------------------------------------------

    @staticmethod
    def _build_fallback_response(error_message: str) -> AIAnalysisResponse:
        """
        Return a valid response when AI fails.
        """
        return AIAnalysisResponse(
            success=False,
            analysis=ContentAnalysis(
                intent="Lỗi phân tích",
                audience="Lỗi phân tích",
                evaluation=f"AI phân tích thất bại: {error_message}",
                strengths=[],
                gaps=["N/A"],
                recommended_sections=[],
                keyword_opportunities=[]
            ),
            auto_fix=AutoFix(
                suggested_h1="Giữ nguyên",
                suggested_title="Giữ nguyên",
                expected_impact="Không rõ"
            )
        )


# ╔═══════════════════════════════════════════════════════════════════════╗
# ║                    CONVENIENCE FUNCTION                             ║
# ╚═══════════════════════════════════════════════════════════════════════╝

_engine = AIAssistant()

async def analyze_with_ai(
    title: str,
    content: str,
    keyword: str,
) -> AIAnalysisResponse:
    """Module-level convenience wrapper."""
    return await _engine.generate_seo_analysis(
        title=title,
        content=content,
        keyword=keyword,
    )
