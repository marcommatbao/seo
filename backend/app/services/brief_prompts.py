"""
GenSeo AI — Brief Prompt Templates  ★  v7.0
=============================================
Prompt templates cho AI Brief Generator.
Tách ra file riêng để dễ A/B test prompt.
Adapted for string-based content types (no enums).
"""
from __future__ import annotations


# ── System prompt ──────────────────────

SYSTEM_PROMPT = """\
Bạn là SEO Content Strategist cấp cao với \
10+ năm kinh nghiệm.
Nhiệm vụ: tạo content brief chi tiết, \
chuẩn SEO, sẵn sàng để writer bắt đầu viết.

Nguyên tắc bắt buộc:
1. Luôn trả về JSON hợp lệ đúng schema.
2. Ngôn ngữ: tự động detect từ keyword
   (tiếng Việt nếu keyword có dấu hoặc \
   từ thuần Việt, tiếng Anh nếu ngược lại).
3. Title phải chứa keyword chính, hấp dẫn,
   dưới 60 ký tự.
4. Meta description: 145-160 ký tự,
   chứa keyword, có CTA ngắn.
5. Outline: cấu trúc H2/H3 logic,
   cover đầy đủ search intent,
   không trùng lặp nội dung giữa các H2.
6. Keyword chính xuất hiện tự nhiên trong
   title, H1 suggestion, và H2 đầu tiên.
7. FAQs lấy từ "People Also Ask" thực tế,
   câu hỏi phải match search intent.
8. Internal link suggestions: topic thực tế,
   không hallucinate URL cụ thể.
9. Tuyệt đối KHÔNG tự ý chèn năm (ví dụ: 2024, 2025) 
   vào Title, Meta Description hay Heading 
   nếu keyword chính không có năm.
"""

# ── JSON Schema ────────────────────────

BRIEF_JSON_SCHEMA = """\
{
  "title": "string (< 60 chars, chứa keyword)",
  "meta_description": "string (145-160 chars)",
  "h1_suggestion": "string (có thể khác title)",
  "secondary_keywords": [
    "keyword liên quan 1",
    "keyword liên quan 2"
  ],
  "outline": [
    {
      "level": "h2",
      "text": "Tiêu đề H2",
      "intent": "mô tả ngắn mục đích section",
      "word_count_suggestion": 300,
      "children": [
        {
          "level": "h3",
          "text": "Tiêu đề H3",
          "intent": "mô tả ngắn"
        }
      ]
    }
  ],
  "key_points": [
    "Điểm chính cần đề cập 1",
    "Điểm chính cần đề cập 2"
  ],
  "faq_items": [
    {
      "question": "Câu hỏi PAA thực tế?",
      "answer": "Câu trả lời ngắn gọn 2-3 câu"
    }
  ],
  "internal_link_suggestions": [
    {
      "anchor": "anchor text gợi ý",
      "topic": "chủ đề bài viết cần link đến"
    }
  ],
  "tone_notes": "Ghi chú về giọng văn phù hợp",
  "writing_tips": [
    "Mẹo viết bài cụ thể cho content type này"
  ],
  "word_count_breakdown": {
    "intro": 150,
    "main_content": 1200,
    "conclusion": 150,
    "total": 1500
  }
}
"""

# ── Tone map ───────────────────────────

TONE_DESCRIPTIONS = {
    "professional": "chuyên nghiệp, dùng thuật ngữ ngành, ít informal",
    "conversational": "thân thiện, gần gũi, như đang nói chuyện với bạn",
    "authoritative": "mạnh mẽ, dứt khoát, dẫn chứng số liệu cụ thể",
    "educational": "giải thích rõ ràng, nhiều ví dụ thực tế, từ đơn giản",
    "persuasive": "thuyết phục, benefits-first, CTA rõ ràng",
    "neutral": "khách quan, cân bằng, ít cảm xúc",
}

FUNNEL_CONTEXT = {
    "tofu": (
        "Top of Funnel — người đọc chưa biết "
        "về vấn đề, cần giáo dục và awareness"
    ),
    "mofu": (
        "Middle of Funnel — người đọc đang "
        "cân nhắc giải pháp, cần comparison "
        "và social proof"
    ),
    "bofu": (
        "Bottom of Funnel — người đọc sẵn sàng "
        "mua, cần CTA rõ ràng và trust signals"
    ),
}

INTENT_GUIDANCE = {
    "informational": (
        "Trả lời câu hỏi đầy đủ, "
        "cấu trúc definition → explanation → examples"
    ),
    "navigational": (
        "Dẫn người dùng đến đúng trang/tài nguyên, "
        "clear hierarchy"
    ),
    "transactional": (
        "Push conversion, benefits > features, "
        "pricing/CTA prominent"
    ),
    "commercial": (
        "So sánh options, pros/cons, "
        "review-style, help decision making"
    ),
}

CONTENT_TYPE_GUIDANCE = {
    "blog_post": "Bài blog thông thường, storytelling + insights",
    "landing_page": "Landing page, conversion-focused, headline + CTA mạnh",
    "product_page": "Trang sản phẩm, features + benefits + specs",
    "category_page": "Trang danh mục, overview + subcategory links",
    "comparison_page": "So sánh A vs B, pros/cons table, verdict rõ ràng",
    "faq_page": "Trang FAQ, schema markup-ready, structured Q&A",
    "pillar_page": "Pillar content, toàn diện, nhiều H2 subchapters",
    "cluster_page": "Cluster content, support pillar, 1 topic deep-dive",
}


def build_user_prompt(
    primary_keyword: str,
    content_type: str,
    competitor_urls: list[str],
    tone_of_voice: str,
    target_audience: str,
    word_count: int,
    funnel_stage: str | None,
    search_intent: str | None,
    language: str = "vi",
) -> str:
    tone_desc = TONE_DESCRIPTIONS.get(
        tone_of_voice, tone_of_voice
    )
    funnel_ctx = (
        FUNNEL_CONTEXT.get(funnel_stage, "")
        if funnel_stage else "Không xác định"
    )
    intent_guide = (
        INTENT_GUIDANCE.get(search_intent, "")
        if search_intent else "Không xác định"
    )
    ct_guide = CONTENT_TYPE_GUIDANCE.get(
        content_type, ""
    )
    competitors_str = (
        "\n".join(f"- {u}" for u in competitor_urls)
        if competitor_urls
        else "Không có"
    )
    lang_note = (
        "Viết bằng tiếng Việt." if language == "vi"
        else "Write in English."
    )

    return f"""\
{lang_note}

Tạo content brief chi tiết cho bài viết sau:

━━ THÔNG TIN CƠ BẢN ━━━━━━━━━━━━━━━━━
Keyword chính    : {primary_keyword}
Loại content     : {content_type}
                   ({ct_guide})
Đối tượng mục tiêu: {target_audience}
Tone giọng văn   : {tone_of_voice}
                   ({tone_desc})
Số từ mục tiêu   : {word_count} từ

━━ SEO CONTEXT ━━━━━━━━━━━━━━━━━━━━━━━
Funnel stage     : {funnel_stage or 'N/A'}
                   ({funnel_ctx})
Search intent    : {search_intent or 'N/A'}
                   ({intent_guide})

━━ COMPETITOR URLS ━━━━━━━━━━━━━━━━━━━
{competitors_str}
(Phân tích structure của các URLs này để
 tạo outline vượt trội hơn về depth và coverage)

━━ YÊU CẦU OUTPUT ━━━━━━━━━━━━━━━━━━━━
Trả về JSON hợp lệ đúng schema sau.
KHÔNG thêm text ngoài JSON.
KHÔNG dùng markdown code blocks.

Schema:
{BRIEF_JSON_SCHEMA}
"""
