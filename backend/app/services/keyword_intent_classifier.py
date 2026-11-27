"""
AI Keyword Intent Classifier
=============================
Classifies keywords into funnel stages (TOFU/MOFU/BOFU)
with detailed intent analysis using Gemini.
"""

from __future__ import annotations

import json
import logging
from app.config import get_settings

logger = logging.getLogger(__name__)


async def classify_intents(keywords: list[str], language: str = "vi") -> list[dict]:
    """Classify a list of keywords into funnel stages using AI."""
    import google.genai as genai
    from google.genai import types

    settings = get_settings()
    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)

    kw_list = "\n".join([f"- {kw}" for kw in keywords[:50]])  # limit 50

    prompt = f"""Bạn là chuyên gia SEO Content Strategy. Phân loại các keyword sau theo Marketing Funnel:

- **TOFU** (Top of Funnel): awareness, informational queries (VD: "cách SEO là gì", "marketing là gì")
- **MOFU** (Middle of Funnel): consideration, comparison queries (VD: "so sánh hosting", "review SEO tool")
- **BOFU** (Bottom of Funnel): decision/purchase intent (VD: "mua tên miền .com", "đăng ký hosting giá rẻ")

Keywords (ngôn ngữ: {language}):
{kw_list}

Trả về JSON array:
[
  {{
    "keyword": "...",
    "funnel_stage": "TOFU|MOFU|BOFU",
    "search_intent": "informational|navigational|commercial|transactional",
    "buyer_readiness": 1-10,
    "suggested_content_type": "blog_post|comparison|landing_page|product_page|guide|faq",
    "reasoning": "Giải thích ngắn 1 dòng"
  }}
]

Đảm bảo JSON hợp lệ. Phân loại chính xác cho mỗi keyword."""

    try:
        response = await client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
        data = json.loads(response.text)
        # Ensure it's a list
        if isinstance(data, dict) and "classifications" in data:
            return data["classifications"]
        return data if isinstance(data, list) else []
    except Exception as e:
        logger.error(f"Intent classification failed: {e}")
        # Return basic fallback
        return [{"keyword": kw, "funnel_stage": "TOFU", "search_intent": "informational",
                 "buyer_readiness": 3, "suggested_content_type": "blog_post",
                 "reasoning": "Fallback — AI analysis failed"} for kw in keywords]
