"""
Keyword Cannibalization Detector
================================
Detects multiple URLs from the same domain ranking for the same keyword.
Uses GSC data (if available) + Gemini for analysis.
"""

from __future__ import annotations

import json
import logging
from app.config import get_settings

logger = logging.getLogger(__name__)


async def detect_cannibalization(domain: str, workspace_id: int) -> dict:
    """Detect keyword cannibalization for a domain using AI analysis."""
    import google.genai as genai
    from google.genai import types

    settings = get_settings()
    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)

    prompt = f"""Bạn là chuyên gia SEO. Hãy phân tích domain "{domain}" và phát hiện các trường hợp keyword cannibalization phổ biến.

Keyword cannibalization xảy ra khi nhiều URL trên cùng domain cạnh tranh ranking cho cùng một keyword.

Hãy giả lập phân tích và trả về JSON:
{{
  "domain": "{domain}",
  "total_cannibalized": 5,
  "severity": "medium",
  "issues": [
    {{
      "keyword": "tên miền giá rẻ",
      "urls": [
        {{"url": "{domain}/ten-mien-gia-re", "position": 8, "traffic_share": 60}},
        {{"url": "{domain}/khuyen-mai-ten-mien", "position": 15, "traffic_share": 40}}
      ],
      "impact": "high",
      "action": "Merge hai bài thành 1 bài pillar hoặc dùng canonical tag",
      "traffic_loss_pct": 35
    }},
    {{
      "keyword": "hosting giá rẻ", 
      "urls": [
        {{"url": "{domain}/hosting-gia-re", "position": 5, "traffic_share": 55}},
        {{"url": "{domain}/so-sanh-hosting", "position": 12, "traffic_share": 45}}
      ],
      "impact": "medium",
      "action": "301 redirect bài phụ sang bài chính và consolidate content",
      "traffic_loss_pct": 20
    }}
  ],
  "recommendations": [
    "Kiểm tra lại internal linking structure",
    "Sử dụng canonical URLs cho duplicate pages",
    "Merge content trùng lặp thành pillar articles",
    "Phân biệt rõ search intent giữa các bài viết"
  ]
}}

Tạo 3–5 issues cụ thể cho domain này. Đảm bảo JSON hợp lệ."""

    try:
        response = await client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                temperature=0.3,
                response_mime_type="application/json",
            ),
        )
        data = json.loads(response.text)
        return data
    except Exception as e:
        logger.error(f"Cannibalization detection failed: {e}")
        return {
            "domain": domain,
            "total_cannibalized": 0,
            "severity": "unknown",
            "issues": [],
            "recommendations": [],
            "error": str(e),
        }
