"""
GenSeo AI — AI Prompts Registry
================================
Centralized prompt definitions for all AI-powered modules.
"""

from __future__ import annotations

# ═══════════════════════════════════════════════════════════════
#  Global PROMPTS dictionary
# ═══════════════════════════════════════════════════════════════
PROMPTS: dict = {}


# ───────────────────────────────────────────────────────────────
#  M15 — Content Decay Analysis (Gemini 2.5 Pro)
# ───────────────────────────────────────────────────────────────

PROMPTS["M15_DECAY_ANALYSIS"] = lambda decay_articles, workspace_url: {
    "model": "gemini-3.5-flash",
    "system_instruction": (
        "Bạn là SEO Content Strategist chuyên phân tích content decay. "
        "Phân tích DỰA TRÊN DATA THỰC TẾ được cung cấp. "
        "Đưa ra action items CỤ THỂ, có thể thực thi ngay. "
        "KHÔNG nói chung chung. Output JSON chuẩn."
    ),
    "contents": (
        f"<site_url>{workspace_url}</site_url>\n\n"
        f"<decaying_articles>\n{decay_articles}\n</decaying_articles>\n\n"

        f"<task>\n"
        f"Với TỪNG bài trong danh sách, phân tích và trả lời:\n\n"

        f"1. ROOT_CAUSE — Nguyên nhân chính (chọn 1):\n"
        f"   - algorithm_update: Google cập nhật thuật toán\n"
        f"   - competitor_overtake: Đối thủ vừa publish bài tốt hơn\n"
        f"   - content_outdated: Thông tin lỗi thời (thiếu data 2026)\n"
        f"   - intent_shift: Search intent người dùng thay đổi\n"
        f"   - technical_issue: Vấn đề kỹ thuật (speed, mobile)\n"
        f"   - cannibalization: Bài nội bộ đang cạnh tranh nhau\n\n"

        f"2. SPECIFIC_ACTIONS — Chính xác 3 việc phải làm:\n"
        f"   Không được nói 'update nội dung chung chung'\n"
        f"   Phải nói 'Thêm section X vì SERP đang có Y'\n\n"

        f"3. CONTENT_GAPS — Những gì SERP top 3 đang có mà bài này thiếu\n\n"

        f"4. QUICK_WIN — 1 việc nhỏ có thể làm trong 30 phút\n"
        f"   để recover nhanh (không cần rewrite toàn bài)\n\n"

        f"5. RECOVERY_TIMELINE — Sau khi fix:\n"
        f"   - Fast (1-2 tuần): Nếu chỉ update meta + headings\n"
        f"   - Medium (3-4 tuần): Nếu partial update\n"
        f"   - Slow (6-8 tuần): Nếu cần full rewrite\n\n"

        f"6. ACTION_TYPE — Quyết định cuối:\n"
        f"   'rewrite' / 'update' / 'consolidate' / 'redirect'\n\n"

        f"7. PRIORITY_SCORE 0-100 — Ưu tiên xử lý bài nào trước\n"
        f"   (Dựa trên traffic tiềm năng × mức độ decay)\n"
        f"</task>\n\n"

        f"<output_format>\n"
        f"JSON array:\n"
        f'[{{\n'
        f'  "url": "/blog/...",\n'
        f'  "keyword": "...",\n'
        f'  "root_cause": "competitor_overtake",\n'
        f'  "root_cause_explanation": "Cụ thể: ...",\n'
        f'  "specific_actions": [\n'
        f'    "1. Thêm section về [X] — top 3 đều có section này",\n'
        f'    "2. Update số liệu [Y] từ 2024 → 2026",\n'
        f'    "3. Thêm FAQ: [câu hỏi cụ thể từ PAA]"\n'
        f'  ],\n'
        f'  "content_gaps": ["gap 1", "gap 2"],\n'
        f'  "quick_win": "Đổi H1 thành [gợi ý cụ thể]",\n'
        f'  "recovery_timeline": "Medium — 3-4 tuần",\n'
        f'  "action_type": "update",\n'
        f'  "priority_score": 85\n'
        f'}}]\n'
        f"</output_format>"
    )
}


# ───────────────────────────────────────────────────────────────
#  M15 — SERP Context Research (Perplexity Sonar Pro)
# ───────────────────────────────────────────────────────────────

PROMPTS["M15_SERP_CONTEXT"] = lambda keyword, url: {
    "model": "sonar-pro",
    "messages": [
        {
            "role": "system",
            "content": (
                "Research current SERP to understand why a page is losing rankings. "
                "Be specific about competitor content and gaps."
            )
        },
        {
            "role": "user",
            "content": (
                f"Keyword: '{keyword}'\n"
                f"URL đang decay: {url}\n\n"
                f"Tìm kiếm keyword này và cho biết:\n"
                f"1. Top 3 kết quả hiện tại là gì? "
                f"   (URL + tiêu đề + word count estimate)\n"
                f"2. Featured snippet format là gì?\n"
                f"3. PAA questions hiện tại (5 câu)\n"
                f"4. Điểm khác biệt rõ nhất giữa top 3 "
                f"   và URL đang decay?\n"
                f"5. Search intent hiện tại: "
                f"   Informational/Commercial/Transactional?\n\n"
                f"Output JSON với đầy đủ thông tin trên."
            )
        }
    ],
    "search_recency_filter": "week",
    "response_format": {"type": "json_object"}
}
