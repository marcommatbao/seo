"""
GenSeo AI — SERP Content Advisor Service
============================================
Uses SERP Analysis data and Gemini to generate content outline, word count recommendations, and identify content gaps.
"""
from __future__ import annotations

import logging
import json
import re

from google import genai
from google.genai import types

from app.config import get_settings
from app.services.serp_analysis import get_serp_overview

logger = logging.getLogger(__name__)

async def analyze_serp_for_content(keyword: str, language: str = "vi") -> dict:
    """
    Fetches SERP overview for keyword and uses AI to generate content advice.
    """
    settings = get_settings()
    
    # 1. Get raw SERP data using existing service
    try:
        serp_data = await get_serp_overview(keyword=keyword, language=language)
    except Exception as e:
        logger.error(f"Failed to fetch SERP data for {keyword}: {e}")
        return {
            "success": False,
            "error": "Cannot fetch SERP data. Ensure SERPER_API_KEY is valid.",
            "serp_data": None,
            "advice": None,
        }

    # 2. Extract context for AI
    avg_word_count = serp_data.get("avg_word_count", 1500)
    top_competitors = serp_data.get("competitor_benchmark", [])
    opportunities = serp_data.get("opportunity_notes", [])
    
    competitors_text = "\n".join(
        f"- {r['domain']}: {r['title']} (Est. Word Count: {r['word_count']}, Sitelinks: {r['sitelinks_count']})"
        for r in top_competitors
    )

    prompt = f"""Bạn là một chuyên gia SEO Master. Hãy phân tích Top 10 đối thủ trên kết quả tìm kiếm (Google SERP) để đưa ra chiến lược nội dung chuẩn SEO cho từ khóa mục tiêu.

Từ khóa mục tiêu: "{keyword}"
Ngôn ngữ: {language}

Dữ liệu SERP tham khảo (Top 5 đối thủ):
{competitors_text}

Word count trung bình của đối thủ: {avg_word_count}
Các cơ hội SEO được hệ thống quét ra: {", ".join(opportunities) if opportunities else "Không có"}

Dựa vào dữ liệu trên, hãy trả về kết quả định dạng JSON gồm các trường sau:
- "recommended_word_count": (số nguyên) Đề xuất độ dài từ (lớn hơn trung bình để win).
- "content_gaps": (mảng string) Các chủ đề đối thủ thường bỏ qua hoặc viết mỏng mà bài viết mới cần khai thác sâu.
- "outline_suggestions": (mảng các Object {{ "heading": "Title of heading", "type": "H2/H3", "notes": "Cần viết gì ở phần này" }}). Trình bày mạch lạc.
- "coverage_score_to_beat": (số) Một ước tính điểm bao phủ nội dung đối thủ đang có (khoảng 60-80). Mình cần đánh bại mức này.

TRẢ VỀ ĐÚNG ĐỊNH DẠNG JSON. KHÔNG KÈM THEO BẤT KỲ VĂN BẢN MARKDOWN NÀO KHÁC BÊN NGOÀI {{}}.
"""

    if not settings.GEMINI_API_KEY:
        logger.error("GEMINI_API_KEY not set!")
        return {
            "success": False,
            "error": "GEMINI_API_KEY is not configured.",
            "serp_data": serp_data,
            "advice": None,
        }

    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)
    
    try:
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                temperature=0.7,
                max_output_tokens=8192,
                response_mime_type="application/json",
            )
        )
        
        raw_text = response.text.strip()
        advice = json.loads(raw_text)

        return {
            "success": True,
            "serp_data": serp_data,
            "advice": advice,
        }
    except Exception as e:
        logger.error(f"Failed to generate SERP advice: {e}")
        # Try regex extract
        try:
            fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw_text)
            if fence:
                advice = json.loads(fence.group(1))
                return {
                    "success": True,
                    "serp_data": serp_data,
                    "advice": advice,
                }
        except:
            pass

        return {
            "success": False,
            "error": f"AI Parsing Error: {str(e)}",
            "serp_data": serp_data,
            "advice": None,
        }
