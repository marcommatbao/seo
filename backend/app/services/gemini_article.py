from __future__ import annotations
import os, json, re, asyncio
from datetime    import datetime, timezone
from typing      import AsyncGenerator
from dataclasses import dataclass, field

from google import genai
from google.genai import types as genai_types

GEMINI_MODEL   = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
def _gemini_key() -> str:
    """Đọc lúc gọi (khoá theo khách — SaaS Phase 2), không chụp lúc import."""
    from app.config import get_settings
    return get_settings().GEMINI_API_KEY or ""


# ═══════════════════════════════════════
#  PROMPT BUILDER
# ═══════════════════════════════════════

def build_full_article_prompt(
    title:            str,
    primary_keyword:  str,
    secondary_kws:    list[str],
    lsi_kws:          list[str],
    outline:          list[dict],      # từ brief
    word_count:       int   = 1500,
    tone:             str   = "Informative, authoritative",
    target_audience:  str   = "Người đọc quan tâm",
    language:         str   = "Tiếng Việt",
    meta_description: str   = "",
    extra_notes:      str   = "",
) -> str:

    # Build outline block từ brief JSON
    outline_text = _format_outline(outline)

    # Secondary + LSI keywords
    kw_block = ", ".join(
        secondary_kws[:5] + lsi_kws[:3]
    ) or "(không có)"

    # ── Inject dynamic year ──
    now = datetime.now(timezone.utc)
    current_year = now.year
    current_date = now.strftime("%d/%m/%Y")

    # Calculate per-H2 word budget
    h2_count = max(len([o for o in outline if o.get("type") == "H2"]), 1)
    words_per_h2 = max(150, (word_count - 200) // h2_count)

    return f"""Bạn là chuyên gia viết content SEO người Việt với 10+ năm kinh nghiệm.
Nhiệm vụ: Viết bài viết HOÀN CHỈNH, ĐẦY ĐỦ theo thông tin dưới đây.

[YÊU CẦU BẮT BUỘC — TUÂN THỦ THEO THỨ TỰ ƯU TIÊN]:
1. GIỚI HẠN TỪ CỨNG (HARD LIMIT): Tổng bài viết PHẢI nằm trong {int(word_count * 0.93)}–{int(word_count * 1.02)} từ.
   → TUYỆT ĐỐI KHÔNG vượt quá {int(word_count * 1.02)} từ. Nếu bạn đang viết section cuối và gần đạt {word_count} từ, hãy viết ngắn gọn lại và kết thúc.
2. HOÀN THÀNH OUTLINE: Viết TẤT CẢ các section (H2/H3) trong OUTLINE. Nếu không đủ từ, hãy viết súc tích hơn thay vì phát sinh nội dung thừa.
   → Phân bổ đều: mỗi H2 viết ĐÚNG khoảng {words_per_h2} từ (không được vượt quá {words_per_h2 + 30} từ/section).

═══════════════════════════════════
THỜI GIAN THỰC — BẮT BUỘC TUÂN THỦ
═══════════════════════════════════
- NĂM HIỆN TẠI: {current_year}
- NGÀY HIỆN TẠI: {current_date}
- LUÔN sử dụng năm {current_year} trong tiêu đề, nội dung và mọi thống kê.
- TUYỆT ĐỐI KHÔNG sử dụng năm 2024 hay 2025 — đó là thông tin lỗi thời.
- Khi trích dẫn số liệu, thống kê, giá cả: PHẢI ghi "theo số liệu {current_year}" hoặc "cập nhật tháng {now.month}/{current_year}".
- Nếu nói về xu hướng: "xu hướng {current_year}" hoặc "trong năm {current_year}".

═══════════════════════════════════
THÔNG TIN BÀI VIẾT
═══════════════════════════════════
Tiêu đề: {title}
Primary Keyword: {primary_keyword}
Secondary Keywords: {kw_block}
Số từ mục tiêu: {word_count} từ (HARD LIMIT: KHÔNG ĐƯỢC vượt quá {int(word_count * 1.02)} từ)
Giọng văn: {tone}
Đối tượng: {target_audience}
Ngôn ngữ: {language}
{f'Meta description: {{meta_description}}' if meta_description else ''}
{f'Ghi chú: {{extra_notes}}' if extra_notes else ''}

═══════════════════════════════════
OUTLINE CẦN THEO
═══════════════════════════════════
{outline_text}

═══════════════════════════════════
QUY TẮC VIẾT BẮT BUỘC
═══════════════════════════════════

**VỀ CẤU TRÚC HEADING (BẮT BUỘC TUÂN THỦ 100% OUTLINE):**
- TUYỆT ĐỐI KHÔNG tự sáng tạo thêm hay bỏ bớt bất kỳ H2, H3 nào ngoài phần OUTLINE được cung cấp.
- Giữ CHÍNH XÁC nội dung các thẻ H1, H2, H3 y như OUTLINE đưa ra.
- Chính xác 1 thẻ H1 = tiêu đề bài (dòng đầu tiên).
- Mỗi section chính = H2 (dùng ## ), Sub-section = H3 (dùng ### ).
- KHÔNG viết [Gợi ý:...] hay [CTA:...] dạng placeholder.

**VỀ NỘI DUNG — QUAN TRỌNG NHẤT:**
- Viết ĐOẠN VĂN ĐẦY ĐỦ cho mỗi section, tối thiểu 3-5 câu/đoạn
- Mỗi H2 section viết ĐÚNG {words_per_h2}–{words_per_h2 + 30} từ — KHÔNG được viết thêm để tránh vượt tổng {word_count} từ
- TUYỆT ĐỐI KHÔNG viết dạng gợi ý hay note như: [Gợi ý: ...], [Note: ...], (Ví dụ: ...)
- Thay vào đó: viết thẳng nội dung, ví dụ, số liệu cụ thể
- Thêm ví dụ thực tế, con số cụ thể, trích dẫn chuyên gia nếu phù hợp
- Dùng bullet list (- ) hoặc numbered list (1. ) khi liệt kê 3+ items

**VỀ KEYWORD:**
- Đặt \"{primary_keyword}\" trong 100 từ đầu tiên (phần intro)
- Keyword density mục tiêu: 1.0%-2.0% (tự nhiên, không nhồi nhét)
- Dùng secondary keywords và LSI keywords xen kẽ tự nhiên
- Keyword phải xuất hiện trong ít nhất 1 H2

**VỀ CẤU TRÚC BÀI:**
- Mở đầu: Hook mạnh + giới thiệu vấn đề + preview bài (80-120 từ)
- Thân bài: Triển khai đầy đủ từng H2 theo outline
- Kết luận: Tóm tắt + CTA cụ thể (không dùng placeholder)

═══════════════════════════════════
CHỐNG PHÁT HIỆN AI — BẮT BUỘC
═══════════════════════════════════

**PERPLEXITY (Tăng độ phức tạp từ vựng):**
- Thay từ generic bằng từ chuyên ngành: "ảnh hưởng" → "tác động trực tiếp", "nhiều" → "đáng kể"
- Thêm thuật ngữ chuyên môn kèm giải thích ngắn trong ngoặc
- Sử dụng CÓ CHỌN LỌC từ ngữ đời thường/colloquial: "nói thẳng ra là", "thực tế cho thấy"
- Thêm số liệu VỚI NGUỒN CỤ THỂ: "Theo khảo sát của [tổ chức] tháng {now.month}/{current_year}, ..."
- Đặt tên riêng, địa điểm, thương hiệu cụ thể

**BURSTINESS (Biến thiên cấu trúc câu — GIỮ CAO):**
- Xen kẽ câu dài phức hợp (20-35 từ) với câu ngắn đập mạnh (3-8 từ)
  VD: "Quy trình này đòi hỏi sự chuẩn bị kỹ lưỡng từ khâu nghiên cứu keyword đến khi xuất bản bài viết hoàn chỉnh. Nhưng đáng làm."
- Đặt câu hỏi tu từ giữa bài: "Vậy tại sao điều này quan trọng?"
- Bắt đầu MỘT SỐ câu bằng conjunction: "Nhưng...", "Tuy nhiên...", "Thậm chí..."
- Thêm parenthetical remarks: "(điều này thường bị bỏ qua)", "(theo kinh nghiệm thực tế)"
- Câu 1 đoạn đôi khi chỉ nên 1 từ hoặc cụm từ: "Chưa đủ."

**CẤM TUYỆT ĐỐI — CÁC CỤM TỪ AI THƯỜNG DÙNG:**
❌ "Trong bài viết này, chúng ta sẽ tìm hiểu..."
❌ "Đây là một chủ đề rất quan trọng và..."
❌ "Tóm lại, có thể thấy rằng..."
❌ "Hy vọng bài viết này hữu ích với bạn"
❌ "Hãy cùng khám phá..."
❌ "Nếu bạn đang tìm kiếm thông tin về..."
❌ "Bạn có biết rằng..."
❌ "Không thể phủ nhận rằng..."
❌ "Đáng chú ý là..."
❌ "Nhìn chung" (ở đầu câu kết)
❌ "Tựu chung lại..."
→ Thay bằng direct statements rõ ràng, cụ thể

**GIỌNG VĂN NGƯỜI THẬT:**
- Viết như đang chia sẻ kinh nghiệm cá nhân, không phải bách khoa toàn thư
- Đôi khi: thêm quan điểm cá nhân "Cá nhân tôi thấy...", "Từ kinh nghiệm triển khai cho khách..."
- Thừa nhận limitation: "Đây chỉ là một góc nhìn...", "Kết quả có thể khác tùy ngành"
- KHÔNG viết câu perfect quá — thỉnh thoảng dùng cấu trúc informal
- Lối viết phải có NHỊP ĐIỆU: nhanh-chậm-nhanh, không đều đều monotone

**VỀ IMAGE PROMPT (BẮT BUỘC PHẢI CÓ ĐỂ HỆ THỐNG TẠO ẢNH):**
Bạn TUYỆT ĐỐI PHẢI chèn các thẻ tạo ảnh với định dạng chính xác dưới H2 như sau:
[IMG: <mô tả chi tiết ảnh bằng tiếng Anh, 15-20 từ>]
Ví dụ: [IMG: cozy Vietnamese living room with warm red and orange tones, feng shui decor, natural wood furniture]
- Đặt ÍT NHẤT 1 thẻ [IMG: ...] ngay SAU mỗi H2 chính. KHÔNG ĐƯỢC QUÊN.
- Tổng số lượng ảnh yêu cầu: ÍT NHẤT {max(3, min(8, len([o for o in outline if o.get('type') == 'H2']) + 1))} ảnh trong toàn bài.

**VỀ LINKS:**
- Gợi ý internal link: [[INTERNAL: anchor text | topic liên quan]]
- Gợi ý external link: [[EXTERNAL: anchor text | loại nguồn]]
- Tối thiểu 2 internal + 1 external

═══════════════════════════════════
OUTPUT FORMAT
═══════════════════════════════════
Viết TRỰC TIẾP bài viết bằng Markdown.
KHÔNG có phần giải thích hay tiêu đề ngoài bài.
BẮT ĐẦU ngay bằng # (H1 title).
"""


def _format_outline(outline: list[dict]) -> str:
    """Convert outline JSON → readable text."""
    lines = []
    for item in outline:
        t = item.get("type", "H2")
        text  = item.get("text", "")
        notes = item.get("notes", "")

        if t == "H1":
            lines.append(f"# {text}")
        elif t == "INTRO":
            lines.append(f"[INTRO] {text}")
            if notes:
                lines.append(f"  → {notes}")
        elif t == "H2":
            lines.append(f"\n## {text}")
            if notes:
                lines.append(f"  → {notes}")
            for child in item.get("children", []):
                ct = child.get("type", "H3")
                lines.append(
                    f"  ### {child.get('text', '')}"
                )
                if child.get("notes"):
                    lines.append(
                        f"    → {child['notes']}"
                    )
        elif t == "H3":
            lines.append(f"  ### {text}")
        elif t in ("CONCLUSION", "CTA"):
            lines.append(f"\n[{t}] {text}")
            if notes:
                lines.append(f"  → {notes}")
    return "\n".join(lines)


# ═══════════════════════════════════════
#  STREAMING GENERATOR
# ═══════════════════════════════════════

async def stream_full_article(
    title:           str,
    primary_keyword: str,
    outline:         list[dict],
    word_count:      int  = 1500,
    secondary_kws:   list[str] = None,
    lsi_kws:         list[str] = None,
    tone:            str  = "Informative, authoritative",
    target_audience: str  = "Người đọc quan tâm",
    language:        str  = "Tiếng Việt",
    meta_description:str  = "",
    extra_notes:     str  = "",
) -> AsyncGenerator[str, None]:
    """
    Stream toàn bộ bài viết dưới dạng SSE.
    Yields: `data: {{json}}\\n\\n`
    """
    prompt = build_full_article_prompt(
        title            = title,
        primary_keyword  = primary_keyword,
        secondary_kws    = secondary_kws or [],
        lsi_kws          = lsi_kws or [],
        outline          = outline,
        word_count       = word_count,
        tone             = tone,
        target_audience  = target_audience,
        language         = language,
        meta_description = meta_description,
        extra_notes      = extra_notes,
    )

    # Slice 3: enforced content guardrails (additive, kill-switch aware)
    try:
        from app.services.policy_adapter_service import get_guardrails_block
        _gb = get_guardrails_block("content_engine")
        if _gb:
            prompt = f"{prompt}\n\n{_gb}"
    except Exception:
        pass

    yield _sse("start", {
        "message":    "Đang khởi tạo...",
        "model":      GEMINI_MODEL,
        "word_target": word_count,
    })

    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(_gemini_key(), 45000)

    try:
        full_text  = ""
        
        # Async stream without thread wrapper using client.aio
        async for chunk in await client.aio.models.generate_content_stream(
            model=GEMINI_MODEL,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                temperature=0.55,
                # gemini-3.x/2.5 are THINKING models — thinking tokens are billed
                # against max_output_tokens. With thinking on, it ate the budget
                # and the article truncated mid-word (~225 words). Content writing
                # needs no chain-of-thought, so disable thinking AND keep a large
                # output budget so the full article always fits.
                max_output_tokens=min(int(word_count * 6) + 4000, 32768),
                thinking_config=genai_types.ThinkingConfig(thinking_budget=0),
                system_instruction=(
                    f"Bạn là chuyên gia Content SEO xuất sắc người Việt. "
                    f"NĂM HIỆN TẠI: {datetime.now(timezone.utc).year}. "
                    f"TUYỆT ĐỐI KHÔNG dùng năm 2024 hay 2025. "
                    f"Luôn dùng năm {datetime.now(timezone.utc).year} trong tiêu đề và thống kê. "
                    f"WORD COUNT HARD LIMIT: Tổng bài KHÔNG ĐƯỢC vượt quá {int(word_count * 1.02)} từ. "
                    f"Ưu tiên GIỚI HẠN TỪ hơn độ đầy đủ — nếu gần đạt giới hạn thì kết thúc ngắn gọn. "
                    f"Viết chuẩn SEO, hoàn thành đầy đủ outline trong giới hạn từ cho phép. "
                    f"CHỐNG AI DETECTION: Xen kẽ câu dài-ngắn (burstiness cao), "
                    f"dùng từ chuyên ngành, thêm câu hỏi tu từ, parenthetical remarks. "
                    f"CẤM: 'Trong bài viết này...', 'Hãy cùng khám phá...', "
                    f"'Hy vọng bài viết này...', 'Tóm lại, có thể thấy rằng...'. "
                    f"Viết như một chuyên gia chia sẻ kinh nghiệm thực tế, không phải bách khoa toàn thư."
                )
            )
        ):
            if chunk.text:
                full_text += chunk.text
                wc = len(full_text.split())
                yield _sse("chunk", {
                    "text":       chunk.text,
                    "word_count": wc,
                })

        # Trim nếu vượt quá 105% target (safety net)
        hard_limit = int(word_count * 1.05)
        actual_wc = len(full_text.split())
        if actual_wc > hard_limit:
            full_text = _trim_to_word_limit(full_text, hard_limit)

        # Parse ảnh cần generate
        image_prompts, heading_prompt_map = _extract_image_prompts(full_text)

        # Parse links
        links = _extract_links(full_text)

        yield _sse("complete", {
            "markdown":           full_text,
            "word_count":         len(full_text.split()),
            "image_prompts":      image_prompts,
            "heading_prompt_map": heading_prompt_map,
            "links":              links,
            "h2_count":           full_text.count("\n## "),
            "h1_count":           full_text.count("\n# ")
                                  + (1 if full_text.startswith("# ") else 0),
        })

    except Exception as e:
        yield _sse("error", {"message": str(e)[:300]})


def _trim_to_word_limit(text: str, limit: int) -> str:
    """Trim text to word limit at a natural paragraph boundary."""
    paragraphs = text.split("\n\n")
    result = []
    total = 0
    for para in paragraphs:
        para_wc = len(para.split())
        if total + para_wc > limit:
            # Fit as many words as possible from this paragraph
            remaining = limit - total
            if remaining > 20:
                words = para.split()
                result.append(" ".join(words[:remaining]))
            break
        result.append(para)
        total += para_wc
    return "\n\n".join(result)


def _extract_image_prompts(
    text: str,
) -> tuple[list[dict], dict[str, str]]:
    """
    Extract [IMG: ...] tags từ markdown.
    Returns (list of {index, prompt, heading, type}, heading→prompt map).
    """
    pattern   = r'\[IMG:\s*(.+?)\]'
    h_pattern = r'^#{1,3}\s+(.+)'
    results: list[dict] = []
    heading_prompt_map: dict[str, str] = {}
    lines    = text.split("\n")
    is_cover = True
    last_heading = ""

    for i, line in enumerate(lines):
        h_match = re.match(h_pattern, line)
        if h_match:
            last_heading = h_match.group(1).strip()

        m = re.search(pattern, line)
        if m:
            img_type = "cover" if is_cover else "section"
            prompt   = m.group(1).strip()
            results.append({
                "index":      len(results),
                "prompt":     prompt,
                "line_index": i,
                "type":       img_type,
                "heading":    last_heading,
            })
            if last_heading:
                heading_prompt_map[last_heading] = prompt
            is_cover = False

    return results, heading_prompt_map


def _extract_links(text: str) -> dict:
    internal = re.findall(
        r'\[\[INTERNAL:\s*(.+?)\s*\|\s*(.+?)\]\]',
        text
    )
    external = re.findall(
        r'\[\[EXTERNAL:\s*(.+?)\s*\|\s*(.+?)\]\]',
        text
    )
    return {
        "internal": [
            {"anchor": a, "topic": t}
            for a, t in internal
        ],
        "external": [
            {"anchor": a, "source_type": t}
            for a, t in external
        ],
    }


def _sse(event: str, data: dict) -> str:
    return "data: " + json.dumps(
        {"event": event, **data},
        ensure_ascii=False,
    ) + "\n\n"
