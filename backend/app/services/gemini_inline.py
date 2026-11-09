from __future__ import annotations
import os, json, asyncio
from typing import AsyncGenerator

from google import genai
from google.genai import types as genai_types

GEMINI_MODEL   = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

def _get_client() -> genai.Client:
    return __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(__import__("app.config", fromlist=["get_settings"]).get_settings().GEMINI_API_KEY, 45000)

_PROMPTS: dict[str, str] = {

    "rewrite": """Viết lại đoạn văn sau bằng tiếng tự nhiên hơn.
Giữ nguyên ý nghĩa, không thêm thông tin mới.
Keyword cần giữ: {keyword}

Đoạn gốc:
{text}

Chỉ trả về đoạn đã viết lại, không giải thích.""",

    "expand": """Mở rộng đoạn văn sau, thêm chi tiết, ví dụ cụ thể và dẫn chứng.
Giữ giọng văn nhất quán. Keyword cần xuất hiện: {keyword}

Đoạn gốc:
{text}

Chỉ trả về đoạn đã mở rộng, không giải thích.""",

    "shorten": """Rút gọn đoạn văn sau xuống còn ~50% số từ.
Giữ lại các ý chính và keyword: {keyword}

Đoạn gốc:
{text}

Chỉ trả về đoạn đã rút gọn, không giải thích.""",

    "improve_eeat": """Cải thiện đoạn văn sau để tăng E-E-A-T (Experience, Expertise, Authoritativeness, Trustworthiness).
Thêm: số liệu cụ thể, dẫn nguồn, kinh nghiệm thực tế, hoặc quan điểm chuyên gia.
Keyword: {keyword}

Đoạn gốc:
{text}

Chỉ trả về đoạn đã cải thiện, không giải thích.""",

    "seo_optimize": """Tối ưu SEO đoạn văn sau:
- Đưa keyword "{keyword}" vào tự nhiên nếu chưa có
- Cải thiện cấu trúc câu để dễ đọc
- Thêm từ đồng nghĩa / LSI keyword nếu phù hợp
- Không nhồi nhét keyword

Đoạn gốc:
{text}

Chỉ trả về đoạn đã tối ưu, không giải thích.""",

    "fix_grammar": """Sửa lỗi ngữ pháp, chính tả và dấu câu cho đoạn sau.
Giữ nguyên giọng văn và ý nghĩa.

Đoạn gốc:
{text}

Chỉ trả về đoạn đã sửa, không giải thích.""",

    "translate_vi": """Dịch đoạn văn sau sang tiếng Việt tự nhiên, chuẩn mực.
Giữ các thuật ngữ chuyên ngành phù hợp.

Đoạn gốc:
{text}

Chỉ trả về bản dịch tiếng Việt, không giải thích.""",

    "translate_en": """Translate the following text to natural English.
Keep professional terminology appropriate.

Original text:
{text}

Return only the English translation, no explanation.""",

    "make_list": """Chuyển đoạn văn sau thành danh sách bullet points.
Mỗi bullet rõ ràng, súc tích.
Keyword: {keyword}

Đoạn gốc:
{text}

Chỉ trả về danh sách bullet, không giải thích.""",

    "add_hook": """Thêm câu mở đầu hấp dẫn (hook) vào trước đoạn văn sau.
Hook cần: gây tò mò, đặt câu hỏi, hoặc nêu con số ấn tượng.
Keyword: {keyword}

Đoạn gốc:
{text}

Trả về câu hook + đoạn văn gốc (không thay đổi phần còn lại).""",
}

VALID_ACTIONS = set(_PROMPTS.keys())





async def stream_inline_action(
    action:  str,
    text:    str,
    keyword: str = "",
) -> AsyncGenerator[str, None]:
    """
    Stream SSE chunks cho inline AI action.
    Yields: `data: {json}\n\n`
    """
    if action not in VALID_ACTIONS:
        yield _sse("error", {
            "message": f"Action '{action}' không hợp lệ"
        })
        return

    if not text.strip():
        yield _sse("error", {
            "message": "Text không được để trống"
        })
        return

    # Build prompt
    prompt = _PROMPTS[action].format(
        text    = text.strip(),
        keyword = keyword or "(không có)",
    )

    yield _sse("start", {
        "action":  action,
        "model":   GEMINI_MODEL,
    })

    try:
        client = _get_client()

        # Run sync Gemini stream in thread
        full_text = ""

        def _run_stream():
            chunks = []
            for chunk in client.models\
                .generate_content_stream(
                    model    = GEMINI_MODEL,
                    contents = prompt,
                    config   = genai_types
                        .GenerateContentConfig(
                            temperature       = 0.5,
                            max_output_tokens = 2048,
                            thinking_config   = genai_types.ThinkingConfig(thinking_budget=0),
                        ),
                ):
                if chunk.text:
                    chunks.append(chunk.text)
            return chunks

        # Chạy blocking stream trong executor
        loop   = asyncio.get_event_loop()
        chunks = await loop.run_in_executor(
            None, _run_stream
        )

        for chunk_text in chunks:
            full_text += chunk_text
            yield _sse("chunk", {
                "text": chunk_text
            })

        yield _sse("complete", {
            "result":       full_text,
            "action":       action,
            "original_len": len(text.split()),
            "result_len":   len(
                full_text.split()
            ),
        })

    except Exception as e:
        yield _sse("error", {
            "message": str(e)[:300]
        })


def _sse(event: str, data: dict) -> str:
    payload = json.dumps(
        {"event": event, **data},
        ensure_ascii=False,
    )
    return f"data: {payload}\n\n"
