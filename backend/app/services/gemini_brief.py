from __future__ import annotations
import os
import asyncio
import time
import json
from datetime import datetime, timezone
from typing    import AsyncGenerator

from google import genai
from google.genai import types as genai_types

from app.services.serp_scraper import CompetitorPage

BRIEF_DEADLINE_SECONDS = 90
BRIEF_IDLE_SECONDS = 45

# ── Config ─────────────────────────────
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash",    # fallback stable
)
def _gemini_key() -> str:
    """Đọc lúc gọi (khoá theo khách — SaaS Phase 2), không chụp lúc import."""
    from app.config import get_settings
    return get_settings().GEMINI_API_KEY or ""


def _get_client() -> genai.Client:
    return __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(_gemini_key(), 45000)


# Static system instruction — tách riêng để Gemini xử lý đúng role context
# và sẵn sàng cho prompt caching khi prompt đủ dài (≥1024 tokens static).
BRIEF_SYSTEM = (
    "Bạn là chuyên gia SEO Content Strategy với 10+ năm kinh nghiệm. "
    "Nhiệm vụ: Tạo Content Brief chi tiết theo cấu trúc JSON được yêu cầu. "
    "LUÔN trả về JSON thuần túy, không markdown fence, không giải thích thêm. "
    "Tiêu đề và nội dung PHẢI dùng năm hiện tại, KHÔNG dùng năm 2024 hay 2025."
)


# ── Prompt builder ──────────────────────
def _build_brief_prompt(
    keyword:       str,
    content_type:  str,
    funnel_stage:  str,
    search_intent: str,
    language:      str,
    competitors:   list[CompetitorPage],
    word_count:    int = 1500,
    extra_notes:   str = "",
) -> str:

    comp_block = ""
    valid_comps = [
        c for c in competitors if not c.error
    ]

    if valid_comps:
        comp_lines = []
        for i, c in enumerate(valid_comps, 1):
            headings_str = "\n  ".join(
                c.headings[:15]
            ) or "(không có heading)"
            comp_lines.append(
                f"### Đối thủ {i}: {c.title}\n"
                f"URL: {c.url}\n"
                f"Số từ: {c.word_count:,}\n"
                f"Meta: {c.meta_desc}\n"
                f"Headings:\n  {headings_str}\n"
                f"Preview (500 ký tự đầu):\n"
                f"{c.body_preview[:500]}"
            )
        comp_block = (
            "## PHÂN TÍCH ĐỐI THỦ\n\n"
            + "\n\n---\n\n".join(comp_lines)
        )
    else:
        comp_block = (
            "## PHÂN TÍCH ĐỐI THỦ\n"
            "(Không scrape được URL nào — "
            "hãy tự suy luận từ keyword)"
        )

    # ── Dynamic year ──
    now = datetime.now(timezone.utc)
    current_year = now.year

    return f"""## THỜI GIAN THỰC
- NĂM HIỆN TẠI: {current_year}
- Tiêu đề nên chứa "{current_year}" nếu phù hợp (VD: "Top 10... năm {current_year}").
- Thống kê, xu hướng phải ghi rõ "trong năm {current_year}".

Tạo **Content Brief** chi tiết bằng tiếng {language} cho bài viết sau.

## THÔNG TIN BÀI VIẾT
- **Primary Keyword**: {keyword}
- **Loại nội dung**: {content_type}
- **Funnel Stage**: {funnel_stage}
- **Search Intent**: {search_intent}
- **Target Word Count**: {word_count} từ (BẮT BUỘC dùng CHÍNH XÁC số này, KHÔNG được đổi)
{f'- **Ghi chú thêm**: {extra_notes}' if extra_notes else ''}

{comp_block}

---

## YÊU CẦU OUTPUT

Tạo brief THEO ĐÚNG cấu trúc JSON sau, không thêm text ngoài JSON:

```json
{{
  "title_suggestions": [
    "Tiêu đề 1 (tối ưu hóa CTR, chính xác 50-60 ký tự)",
    "Tiêu đề 2 (từ khóa ở đầu, chính xác 50-60 ký tự)",
    "Tiêu đề 3 (chứa yếu tố cảm xúc, chính xác 50-60 ký tự)"
  ],
  "meta_description": "Meta description hấp dẫn và kêu gọi hành động, chứa từ khóa, kích thước ĐÚNG TỪ 140-160 ký tự.",
  "target_word_count": {word_count},
  "reading_level": "Intermediate",
  "tone_of_voice": "Informative, authoritative",
  "target_audience": "Mô tả đối tượng đọc",
  "search_intent_analysis": "Phân tích intent của keyword này",
  "content_gap": [
    "Điểm đối thủ chưa cover 1",
    "Điểm đối thủ chưa cover 2"
  ],
  "outline": [
    {{
      "type": "H1",
      "text": "Tiêu đề bài",
      "notes": "Gợi ý nội dung section này"
    }},
    {{
      "type": "INTRO",
      "text": "Đoạn mở đầu",
      "notes": "Hook reader, đặt vấn đề, preview bài viết"
    }},
    {{
      "type": "H2",
      "text": "Section 1",
      "notes": "...",
      "children": [
        {{"type": "H3", "text": "Sub-section", "notes": "..."}}
      ]
    }}
  ],
  "primary_keyword": "{keyword}",
  "secondary_keywords": [
    "keyword liên quan 1",
    "keyword liên quan 2",
    "keyword liên quan 3",
    "keyword liên quan 4",
    "keyword liên quan 5"
  ],
  "lsi_keywords": [
    "LSI keyword 1",
    "LSI keyword 2",
    "LSI keyword 3"
  ],
  "internal_link_suggestions": [
    "Topic nên link internal 1",
    "Topic nên link internal 2"
  ],
  "external_link_suggestions": [
    "Loại nguồn nên cite (VD: nghiên cứu học thuật về X)"
  ],
  "cta_suggestion": "CTA phù hợp cuối bài",
  "eeat_tips": [
    "Tip tăng E-E-A-T 1",
    "Tip tăng E-E-A-T 2",
    "Tip tăng E-E-A-T 3"
  ],
  "competitor_insights": "Nhận xét tổng hợp về đối thủ và cơ hội"
}}
```

Hãy output JSON thuần túy, không markdown fence, không giải thích thêm."""


# ── Streaming generator ─────────────────
async def stream_brief(
    keyword:       str,
    content_type:  str,
    funnel_stage:  str   = "MOFU",
    search_intent: str   = "informational",
    language:      str   = "Tiếng Việt",
    competitors:   list[CompetitorPage] = None,
    word_count:    int   = 1500,
    extra_notes:   str   = "",
) -> AsyncGenerator[str, None]:
    """
    Yield SSE-formatted chunks từ Gemini.
    Format: `data: {json}\n\n`
    """
    competitors = competitors or []
    prompt      = _build_brief_prompt(
        keyword       = keyword,
        content_type  = content_type,
        funnel_stage  = funnel_stage,
        search_intent = search_intent,
        language      = language,
        competitors   = competitors,
        word_count    = word_count,
        extra_notes   = extra_notes,
    )


    # Signal: start
    yield _sse_event("start", {
        "message":    "Đang khởi tạo...",
        "model":      GEMINI_MODEL,
        "competitors": len([
            c for c in competitors
            if not c.error
        ]),
    })

    response = None
    try:
        client = _get_client()
        deadline = time.monotonic() + BRIEF_DEADLINE_SECONDS
        full_text = ""

        # Gemini streaming — system_instruction tách riêng, giúp model focus đúng role
        response = await asyncio.wait_for(client.aio.models.generate_content_stream(
            model    = GEMINI_MODEL,
            contents = prompt,
            config   = genai_types.GenerateContentConfig(thinking_config=genai_types.ThinkingConfig(thinking_budget=0), 
                system_instruction=BRIEF_SYSTEM,
                temperature       =0.4,
                max_output_tokens =4096,  # brief JSON ~2-3K tokens, 4096 đủ dư
            ),
        ), timeout=max(0.001, min(BRIEF_IDLE_SECONDS, deadline - time.monotonic())))

        while True:
            try:
                chunk = await asyncio.wait_for(anext(response), timeout=max(0.001, min(BRIEF_IDLE_SECONDS, deadline - time.monotonic())))
            except StopAsyncIteration:
                break
            if chunk.text:
                full_text += chunk.text
                yield _sse_event("chunk", {
                    "text": chunk.text
                })

        # Parse JSON khi stream xong
        parsed = _parse_brief_json(full_text)
        if not isinstance(parsed, dict) or "error" in parsed:
            raise ValueError("invalid brief")
        yield _sse_event("complete", {
            "terminal": True, "success": True,
            "brief": parsed,
            "raw":   full_text,
        })

    except Exception as exc:
        from app.core.gemini import GeminiNotConfigured
        code = "GEMINI_NOT_CONFIGURED" if isinstance(exc, GeminiNotConfigured) else ("BRIEF_TIMEOUT" if isinstance(exc, TimeoutError) else "BRIEF_GENERATION_FAILED")
        yield _sse_event("error", {
            "code": code, "terminal": True, "success": False,
            "message": "Chưa cấu hình khoá Gemini cho tài khoản website." if code == "GEMINI_NOT_CONFIGURED" else "Không tạo được brief. Vui lòng thử lại.",
        })
    finally:
        if response is not None and hasattr(response, "aclose"):
            try:
                await asyncio.wait_for(response.aclose(), timeout=1)
            except Exception:
                pass






def _sse_event(
    event: str,
    data:  dict,
) -> str:
    payload = json.dumps(
        {"event": event, **data},
        ensure_ascii=False,
    )
    return f"data: {payload}\n\n"


def _parse_brief_json(raw: str) -> dict:
    """
    Extract JSON từ raw text Gemini trả về.
    Robust với fence markdown nếu model tự thêm.
    """
    # Strip markdown fence nếu có
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text  = "\n".join(
            lines[1:-1]
            if lines[-1].strip() == "```"
            else lines[1:]
        ).strip()

    # Find JSON object
    start = text.find("{")
    end   = text.rfind("}") + 1
    if start == -1 or end == 0:
        return {"error": "Không parse được JSON", "raw": raw}

    try:
        return json.loads(text[start:end])
    except json.JSONDecodeError as e:
        return {
            "error":   f"JSON parse error: {e}",
            "partial": text[start:end][:500],
        }
