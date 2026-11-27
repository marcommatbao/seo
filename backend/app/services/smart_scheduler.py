"""
GenSeo AI — Smart Scheduler Service
===================================
Uses Gemini to analyze unscheduled items in the Content Planner and suggests
optimal publish dates based on priority, keyword intent, and logical content sequencing.
"""

import logging
import json
import re
from datetime import date, timedelta
from typing import List, Dict

from google import genai
from google.genai import types

from app.config import get_settings

logger = logging.getLogger(__name__)

async def generate_smart_schedule(items: List[Dict]) -> List[Dict]:
    """
    Given a list of unscheduled items, suggests a schedule over the coming weeks.
    Returns: [{"id": str, "suggestedDate": "YYYY-MM-DD", "reason": str}]
    """
    settings = get_settings()
    
    if not items:
        return []

    # Prepare data for AI
    today_str = date.today().isoformat()
    items_text = ""
    for item in items:
        # Expected keys: id, title, priority, primary_keyword, content_type
        items_text += f"- ID: {item.get('id')}\n"
        items_text += f"  Title: {item.get('title')}\n"
        items_text += f"  Priority: {item.get('priority', 'medium')}\n"
        items_text += f"  Keyword: {item.get('primary_keyword', 'N/A')}\n"
        items_text += f"  Type: {item.get('content_type', 'blog')}\n\n"

    prompt = f"""Bạn là một chuyên gia Content Strategy & SEO Master.
Nhiệm vụ của bạn là lập lịch đăng bài tối ưu (Smart Scheduling) cho các bài viết đang chờ xuất bản.

Hôm nay là: {today_str}

Quy tắc lên lịch:
1. Không đăng sự kiện vào ngày cuối tuần (Thứ 7, Chủ Nhật) trừ phi là loại hình tin tức (news) gấp.
2. Giãn cách: Không nên đăng quá 2 bài cùng một ngày. Lý tưởng là 1 bài/ngày hoặc cách ngày.
3. Ưu tiên (Priority): Các bài có priority = 'urgent' hoặc 'high' phải được đăng sớm nhất (trong vòng 1-3 ngày tới). Các bài 'medium' và 'low' có thể lùi xa hơn.
4. Logic SEO: Nếu có kịch bản bài 'Pillar' (bài tổng quan dài) và 'Supporting' (bài râu ria), hãy đăng bài Pillar trước hoặc xen kẽ.

Dưới đây là danh sách các bài viết cần lên lịch:
{items_text}

Hãy trả lời BẰNG ĐÚNG MỘT MẢNG JSON, chứa danh sách các object với cấu trúc:
[
  {{
    "id": "ID bài viết tương ứng",
    "suggestedDate": "YYYY-MM-DD (Ngày đề xuất)",
    "reason": "Giải thích ngắn gọn (tối đa 15 chữ) tại sao lại xếp ngày này"
  }}
]

KHÔNG kèm theo bất kỳ văn bản giải thích nào khác ngoài JSON.
"""

    if not settings.GEMINI_API_KEY:
        logger.error("GEMINI_API_KEY không được thiết lập!")
        raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY is missing.")

    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)

    try:
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                temperature=0.3,
                max_output_tokens=2048,
                response_mime_type="application/json",
            )
        )
        
        raw_text = response.text.strip()
        data = json.loads(raw_text)
        return data

    except Exception as e:
        logger.error(f"Lỗi khi AI sinh lịch trình: {e}")
        # Try extracting JSON via regex if there's markdown
        try:
            fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw_text)
            if fence:
                data = json.loads(fence.group(1))
                return data
        except Exception:
            pass
        raise
