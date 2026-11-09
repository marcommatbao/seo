"""
GenSeo AI — AI Co-Pilot Auto-Fix Service  ★  Module 2B v3.0
=============================================================
Gemini AI-powered fix generator for each audit issue type.
Architecture: Diagnose → Prescribe → Simulate
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from google import genai
from google.genai import types

from app.config import get_settings
from app.schemas.copilot import (
    CoPilotFixRequest,
    CoPilotFixResponse,
    FixType,
    TitleFixResult,
    TitleOption,
    MetaDescFixResult,
    MetaDescOption,
    HeadingFixResult,
    AltTextFixResult,
    AltTextSuggestion,
    SchemaFixResult,
    InternalLinkFixResult,
    InternalLinkSuggestion,
    CWVFixResult,
    CWVFixItem,
    IssuePriority,
    ScoreSimulatorRequest,
    ScoreSimulatorResult,
    LayerScore,
)

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  SYSTEM PROMPT for Co-Pilot
# ══════════════════════════════════════════════════════════════════════

COPILOT_SYSTEM = """\
Bạn là AI SEO Co-Pilot chuyên gia, nhiệm vụ:
1. Nhận thông tin issue từ kết quả audit SEO
2. Tạo nội dung thay thế/fix cụ thể, sẵn sàng copy-paste
3. Trả về CHỈ JSON hợp lệ theo format yêu cầu
4. Nội dung viết bằng Tiếng Việt, thuật ngữ kỹ thuật giữ tiếng Anh
5. Mọi gợi ý phải actionable, không generic
"""


# ══════════════════════════════════════════════════════════════════════
#  PROMPT TEMPLATES
# ══════════════════════════════════════════════════════════════════════

TITLE_FIX_PROMPT = """\
Viết 3 phương án Title Tag tối ưu SEO cho URL: {url}

## Context:
- Title hiện tại: "{current_title}"
- Primary Keyword: "{keyword}"
- Brand: "{brand}"

## Yêu cầu:
- Phương án 1 (Keyword-first): Đặt keyword ở đầu
- Phương án 2 (Question-based): Dạng câu hỏi
- Phương án 3 (Power word): Dùng power word mạnh

## Quy tắc:
- Độ dài 50-55 ký tự (cho tiếng Việt)
- Chứa primary keyword tự nhiên
- Có brand name ở cuối nếu còn chỗ

## Output JSON:
{{
  "options": [
    {{"label": "Keyword-first", "title": "...", "char_count": XX}},
    {{"label": "Question-based", "title": "...", "char_count": XX}},
    {{"label": "Power word", "title": "...", "char_count": XX}}
  ],
  "explanation": "Giải thích tại sao 3 phương án này tốt hơn title hiện tại"
}}
"""

META_DESC_FIX_PROMPT = """\
Viết 2 phương án Meta Description tối ưu SEO cho URL: {url}

## Context:
- Meta Description hiện tại: "{current_meta}"
- Primary Keyword: "{keyword}"
- Search Intent: "{intent}"

## Yêu cầu:
- Phương án 1 (Benefit-led): Nêu lợi ích cụ thể + CTA
- Phương án 2 (Problem-solution): Pain point + giải pháp + CTA

## Quy tắc:
- Độ dài 140-155 ký tự
- Chứa primary keyword tự nhiên
- Có CTA rõ ràng

## Output JSON:
{{
  "options": [
    {{"label": "Benefit-led", "description": "...", "char_count": XX}},
    {{"label": "Problem-solution", "description": "...", "char_count": XX}}
  ],
  "explanation": "Giải thích ưu điểm so với meta description hiện tại"
}}
"""

HEADING_FIX_PROMPT = """\
Tái cấu trúc hệ thống heading cho URL: {url}

## Heading hiện tại:
{current_headings}

## Primary Keyword: "{keyword}"

## Yêu cầu:
- H1: Chứa primary keyword, dạng benefit/question, 55-65 ký tự
- H2: Topic chính theo search intent (Definition → Deep-dive → Application → FAQ)
- H3: Subtopic cụ thể
- Chỉ có 1 H1
- Hierarchy logic (không skip level)

## Output JSON:
{{
  "restructured": [
    {{"level": "h1", "text": "..."}},
    {{"level": "h2", "text": "..."}},
    {{"level": "h3", "text": "..."}},
    ...
  ],
  "explanation": "Tại sao cấu trúc mới tốt hơn?"
}}
"""

ALT_TEXT_FIX_PROMPT = """\
Viết alt text SEO cho ảnh trên URL: {url}

## Danh sách ảnh:
{images_json}

## Context bài viết: {context}
## Primary Keyword: "{keyword}"

## Quy tắc:
- Descriptive, mô tả hình ảnh thật sự
- Tích hợp keyword variant tự nhiên (không stuffing)
- 5-15 từ mỗi alt text

## Output JSON:
{{
  "suggestions": [
    {{"filename": "...", "src": "...", "current_alt": "...", "suggested_alt": "..."}}
  ],
  "explanation": "..."
}}
"""

SCHEMA_FIX_PROMPT = """\
Tạo Schema JSON-LD cho URL: {url}

## Context:
- Loại trang: {page_type}
- Title trang: "{page_title}"
- Tên tác giả: "{author}"
- URL: {url}
- Schema hiện có: {existing_schemas}

## Quy tắc:
- Article → Article + FAQ + BreadcrumbList
- Product → Product + Review + Offer
- Service → Service + FAQ + LocalBusiness
- Homepage → Organization + WebSite + SearchBox
- FAQ Schema: Extract câu hỏi từ heading nếu có

## Output JSON:
{{
  "schema_type": "Article",
  "schema_json_ld": "<script type=\\"application/ld+json\\">...</script>",
  "includes_faq": true,
  "faq_schema": "<script type=\\"application/ld+json\\">...</script>",
  "explanation": "..."
}}
"""

INTERNAL_LINK_FIX_PROMPT = """\
Gợi ý internal links cho URL: {url}

## Danh sách URL nội bộ có sẵn:
{sitemap_urls}

## Primary Keyword: "{keyword}"

## Yêu cầu:
- 3-5 contextual internal links
- Anchor text = keyword phrase tự nhiên (KHÔNG dùng "click here")
- Mỗi link nêu rõ vị trí đặt trong bài

## Output JSON:
{{
  "suggestions": [
    {{"anchor_text": "...", "target_url": "...", "placement": "Đoạn H2#2, sau câu..."}}
  ],
  "explanation": "..."
}}
"""

BATCH_ONPAGE_PROMPT = """\
Tối ưu hóa 3 vấn đề On-Page SEO cùng lúc cho URL: {url}
Từ khóa chính: "{keyword}"  |  Brand: "{brand}"

=== FIX 1: TITLE TAG ===
Title hiện tại: "{current_title}"
Yêu cầu: 3 phương án title 50-60 ký tự, chứa keyword.

=== FIX 2: META DESCRIPTION ===
Meta hiện tại: "{current_meta}"
Search intent: "{intent}"
Yêu cầu: 2 phương án meta description 140-155 ký tự + CTA.

=== FIX 3: HEADINGS ===
Headings hiện tại: {current_headings}
Yêu cầu: Tái cấu trúc hierarchy, H1 chứa keyword, chỉ 1 H1.

Output JSON với đúng 3 keys:
{{
  "title": {{"options": [{{"label": "...", "title": "...", "char_count": 0}}], "explanation": "..."}},
  "meta_desc": {{"options": [{{"label": "...", "description": "...", "char_count": 0}}], "explanation": "..."}},
  "headings": {{"restructured": [{{"level": "h1", "text": "..."}}], "explanation": "..."}}
}}
"""

BATCH_TECHNICAL_PROMPT = """\
Tối ưu hóa 3 vấn đề kỹ thuật SEO cùng lúc cho URL: {url}
Từ khóa chính: "{keyword}"

=== FIX 1: IMAGE ALT TEXT ===
Danh sách ảnh: {images_json}
Context bài viết: {context}
Yêu cầu: alt text descriptive 5-15 từ, tích hợp keyword tự nhiên.

=== FIX 2: SCHEMA MARKUP ===
Loại trang: {page_type}  |  Title: "{page_title}"  |  Tác giả: "{author}"
Schema hiện có: {existing_schemas}
Yêu cầu: JSON-LD đầy đủ (Article/Product/Service) + FAQ schema nếu phù hợp.

=== FIX 3: INTERNAL LINKS ===
URLs nội bộ: {sitemap_urls}
Yêu cầu: 3-5 contextual internal links, anchor text tự nhiên, ghi rõ vị trí đặt.

Output JSON với đúng 3 keys:
{{
  "alt_text": {{"suggestions": [{{"filename": "...", "src": "...", "current_alt": "...", "suggested_alt": "..."}}], "explanation": "..."}},
  "schema": {{"schema_type": "Article", "schema_json_ld": "...", "includes_faq": false, "faq_schema": null, "explanation": "..."}},
  "internal_links": {{"suggestions": [{{"anchor_text": "...", "target_url": "...", "placement": "..."}}], "explanation": "..."}}
}}
"""

CWV_FIX_PROMPT = """\
Gợi ý fix Core Web Vitals cho URL: {url}

## Data hiện tại:
{cwv_data}

## Yêu cầu:
Phân loại fix theo priority/effort:
- 🔴 Critical Fix (Impact cao, Effort thấp): Làm ngay
- 🟠 High Fix (Impact cao, Effort trung bình)
- 🟡 Medium Fix (Impact trung bình)

Mỗi fix cần code snippet cụ thể nếu có.

## Output JSON:
{{
  "fixes": [
    {{
      "priority": "critical",
      "title": "...",
      "description": "...",
      "code_snippet": "...",
      "impact": "Giảm LCP ~0.5s",
      "effort": "5 phút"
    }}
  ],
  "explanation": "..."
}}
"""


# ══════════════════════════════════════════════════════════════════════
#  AI Co-Pilot Service Class
# ══════════════════════════════════════════════════════════════════════

class AICoPilot:
    """Gemini AI-powered SEO fix generator."""

    def __init__(self) -> None:
        self._client: genai.Client | None = None

    def _ensure_client(self) -> genai.Client:
        settings = get_settings()
        if not settings.GEMINI_API_KEY:
            raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY not set.")
        from app.core.gemini import gemini_client  # client theo khoá của khách đang gọi
        return gemini_client(settings.GEMINI_API_KEY, 45000)

    async def _call_gemini(self, prompt: str) -> dict:
        """Call Gemini and parse JSON response."""
        client = self._ensure_client()
        settings = get_settings()

        response = await client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                system_instruction=COPILOT_SYSTEM,
                temperature=0.6,
                max_output_tokens=4096,
                response_mime_type="application/json",
            ),
        )

        raw = response.text.strip()
        # Extract JSON
        fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw)
        if fence:
            raw = fence.group(1).strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            start, end = raw.find("{"), raw.rfind("}")
            if start != -1 and end > start:
                return json.loads(raw[start:end + 1])
            raise ValueError(f"Invalid JSON from Gemini: {raw[:200]}")

    async def _call_gemini_text(self, prompt: str) -> str:
        """Call Gemini and return plain text response."""
        client = self._ensure_client()
        settings = get_settings()

        response = await client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                system_instruction=COPILOT_SYSTEM,
                temperature=0.7,
                max_output_tokens=1024,
            ),
        )
        return response.text.strip()

    # ── Chat / General Query ───────────────────────────────────────
    
    async def ask_seo_question(self, question: str, keyword: str, current_content: str, current_score: int) -> str:
        prompt = f"""\
Người dùng (User) đang viết một bài SEO cho từ khóa mục tiêu: "{keyword}".
Điểm SEO hiện tại của họ là: {current_score}/100.
Dưới đây là một phần nội dung bài viết hiện tại:
---
{current_content[:1500]}
---

Câu hỏi của User: "{question}"

Nhiệm vụ của bạn:
- Trả lời ngắn gọn, trực diện (tối đa 150-200 chữ).
- Đưa ra lời khuyên thực tế, actionable (có thể áp dụng ngay).
- Nếu câu hỏi mập mờ, hãy đưa ra các rule SEO best-practice.
- KHÔNG sử dụng JSON, chỉ generate Markdown dễ đọc.
"""
        return await self._call_gemini_text(prompt)

    # ── Fix Generators ─────────────────────────────────────────────

    async def fix_title(self, req: CoPilotFixRequest) -> CoPilotFixResponse:
        prompt = TITLE_FIX_PROMPT.format(
            url=req.url,
            current_title=req.current_title or "(không có)",
            keyword=req.primary_keyword or "(chưa xác định)",
            brand=req.brand_name or "",
        )
        data = await self._call_gemini(prompt)

        options = []
        for opt in data.get("options", []):
            title_text = opt.get("title", "")
            options.append(TitleOption(
                label=opt.get("label", ""),
                title=title_text,
                char_count=len(title_text),
                is_valid_length=50 <= len(title_text) <= 60,
            ))

        result = TitleFixResult(
            options=options,
            current_score=_estimate_title_score(req.current_title),
            predicted_score=8,
            explanation=data.get("explanation", ""),
        )

        return CoPilotFixResponse(
            fix_type=FixType.TITLE,
            url=req.url,
            title_fix=result,
            score_delta=result.predicted_score - result.current_score,
        )

    async def fix_meta_desc(self, req: CoPilotFixRequest) -> CoPilotFixResponse:
        prompt = META_DESC_FIX_PROMPT.format(
            url=req.url,
            current_meta=req.current_meta_desc or "(không có)",
            keyword=req.primary_keyword or "(chưa xác định)",
            intent=req.search_intent or "informational",
        )
        data = await self._call_gemini(prompt)

        options = []
        for opt in data.get("options", []):
            desc_text = opt.get("description", "")
            options.append(MetaDescOption(
                label=opt.get("label", ""),
                description=desc_text,
                char_count=len(desc_text),
                is_valid_length=140 <= len(desc_text) <= 160,
            ))

        result = MetaDescFixResult(
            options=options,
            current_score=_estimate_meta_score(req.current_meta_desc),
            predicted_score=7,
            explanation=data.get("explanation", ""),
        )

        return CoPilotFixResponse(
            fix_type=FixType.META_DESCRIPTION,
            url=req.url,
            meta_desc_fix=result,
            score_delta=result.predicted_score - result.current_score,
        )

    async def fix_headings(self, req: CoPilotFixRequest) -> CoPilotFixResponse:
        headings_text = json.dumps(req.current_headings or [], ensure_ascii=False)
        prompt = HEADING_FIX_PROMPT.format(
            url=req.url,
            current_headings=headings_text,
            keyword=req.primary_keyword or "(chưa xác định)",
        )
        data = await self._call_gemini(prompt)

        result = HeadingFixResult(
            restructured=data.get("restructured", []),
            current_score=_estimate_heading_score(req.current_headings),
            predicted_score=8,
            explanation=data.get("explanation", ""),
        )

        return CoPilotFixResponse(
            fix_type=FixType.HEADINGS,
            url=req.url,
            heading_fix=result,
            score_delta=result.predicted_score - result.current_score,
        )

    async def fix_alt_text(self, req: CoPilotFixRequest) -> CoPilotFixResponse:
        images_json = json.dumps(req.images or [], ensure_ascii=False)
        prompt = ALT_TEXT_FIX_PROMPT.format(
            url=req.url,
            images_json=images_json,
            context=req.page_context or "(không có context)",
            keyword=req.primary_keyword or "",
        )
        data = await self._call_gemini(prompt)

        suggestions = [
            AltTextSuggestion(**s) for s in data.get("suggestions", [])
        ]

        result = AltTextFixResult(
            suggestions=suggestions,
            current_score=0,
            predicted_score=4,
            explanation=data.get("explanation", ""),
        )

        return CoPilotFixResponse(
            fix_type=FixType.IMAGE_ALT,
            url=req.url,
            alt_text_fix=result,
            score_delta=4,
        )

    async def fix_schema(self, req: CoPilotFixRequest) -> CoPilotFixResponse:
        prompt = SCHEMA_FIX_PROMPT.format(
            url=req.url,
            page_type=req.page_type or "article",
            page_title=req.page_title or "",
            author=req.author_name or "Admin",
            existing_schemas=", ".join(req.existing_schemas or []) or "(không có)",
        )
        data = await self._call_gemini(prompt)

        result = SchemaFixResult(
            schema_json_ld=data.get("schema_json_ld", ""),
            schema_type=data.get("schema_type", "Article"),
            includes_faq=data.get("includes_faq", False),
            faq_schema=data.get("faq_schema"),
            current_score=0 if not req.existing_schemas else 5,
            predicted_score=10,
            explanation=data.get("explanation", ""),
        )

        return CoPilotFixResponse(
            fix_type=FixType.SCHEMA_MARKUP,
            url=req.url,
            schema_fix=result,
            score_delta=result.predicted_score - result.current_score,
        )

    async def fix_internal_links(self, req: CoPilotFixRequest) -> CoPilotFixResponse:
        urls_text = "\n".join(req.sitemap_urls[:30] if req.sitemap_urls else ["(không có danh sách)"])
        prompt = INTERNAL_LINK_FIX_PROMPT.format(
            url=req.url,
            sitemap_urls=urls_text,
            keyword=req.primary_keyword or "",
        )
        data = await self._call_gemini(prompt)

        suggestions = [
            InternalLinkSuggestion(**s) for s in data.get("suggestions", [])
        ]

        result = InternalLinkFixResult(
            suggestions=suggestions,
            current_score=1,
            predicted_score=3,
            explanation=data.get("explanation", ""),
        )

        return CoPilotFixResponse(
            fix_type=FixType.INTERNAL_LINKS,
            url=req.url,
            internal_link_fix=result,
            score_delta=2,
        )

    async def fix_cwv(self, req: CoPilotFixRequest) -> CoPilotFixResponse:
        cwv_text = json.dumps(req.cwv_data or {}, ensure_ascii=False)
        prompt = CWV_FIX_PROMPT.format(url=req.url, cwv_data=cwv_text)
        data = await self._call_gemini(prompt)

        fixes = []
        for f in data.get("fixes", []):
            try:
                prio = IssuePriority(f.get("priority", "medium"))
            except ValueError:
                prio = IssuePriority.MEDIUM
            fixes.append(CWVFixItem(
                priority=prio,
                title=f.get("title", ""),
                description=f.get("description", ""),
                code_snippet=f.get("code_snippet"),
                impact=f.get("impact", ""),
                effort=f.get("effort", ""),
            ))

        result = CWVFixResult(
            fixes=fixes,
            current_score=15,
            predicted_score=22,
            explanation=data.get("explanation", ""),
        )

        return CoPilotFixResponse(
            fix_type=FixType.CORE_WEB_VITALS,
            url=req.url,
            cwv_fix=result,
            score_delta=7,
        )

    # ── Unified Dispatcher ─────────────────────────────────────────

    async def generate_fix(self, req: CoPilotFixRequest) -> CoPilotFixResponse:
        """Dispatch đến method phù hợp theo fix_type."""
        handlers = {
            FixType.TITLE: self.fix_title,
            FixType.META_DESCRIPTION: self.fix_meta_desc,
            FixType.HEADINGS: self.fix_headings,
            FixType.IMAGE_ALT: self.fix_alt_text,
            FixType.SCHEMA_MARKUP: self.fix_schema,
            FixType.INTERNAL_LINKS: self.fix_internal_links,
            FixType.CORE_WEB_VITALS: self.fix_cwv,
        }
        handler = handlers.get(req.fix_type)
        if not handler:
            return CoPilotFixResponse(
                success=False,
                fix_type=req.fix_type,
                url=req.url,
                error=f"Fix type '{req.fix_type}' không được hỗ trợ",
            )
        try:
            return await handler(req)
        except Exception as exc:
            logger.error("AI Co-Pilot fix failed: %s", exc, exc_info=True)
            return CoPilotFixResponse(
                success=False,
                fix_type=req.fix_type,
                url=req.url,
                error=str(exc),
            )

    # ── Batch Fix All (2 Gemini calls instead of 6) ───────────────

    async def fix_all(self, req: CoPilotFixRequest) -> dict[str, CoPilotFixResponse]:
        """
        Run all 6 fix types in 2 parallel Gemini calls (3 fixes each).
        Returns a dict keyed by FixType value.
        """
        import asyncio

        onpage_prompt = BATCH_ONPAGE_PROMPT.format(
            url=req.url,
            keyword=req.primary_keyword or "(chưa xác định)",
            brand=req.brand_name or "",
            current_title=req.current_title or "(không có)",
            current_meta=req.current_meta_desc or "(không có)",
            intent=req.search_intent or "informational",
            current_headings=json.dumps(req.current_headings or [], ensure_ascii=False),
        )
        technical_prompt = BATCH_TECHNICAL_PROMPT.format(
            url=req.url,
            keyword=req.primary_keyword or "(chưa xác định)",
            images_json=json.dumps(req.images or [], ensure_ascii=False),
            context=req.page_context or "(không có context)",
            page_type=req.page_type or "article",
            page_title=req.page_title or "",
            author=req.author_name or "Admin",
            existing_schemas=", ".join(req.existing_schemas or []) or "(không có)",
            sitemap_urls="\n".join(req.sitemap_urls[:30] if req.sitemap_urls else ["(không có danh sách)"]),
        )

        batch1_data, batch2_data = await asyncio.gather(
            self._call_gemini(onpage_prompt),
            self._call_gemini(technical_prompt),
        )

        results: dict[str, CoPilotFixResponse] = {}

        # ── Unpack batch 1: title, meta_desc, headings ──
        td = batch1_data.get("title", {})
        options_t = [
            TitleOption(label=o.get("label", ""), title=o.get("title", ""),
                        char_count=len(o.get("title", "")),
                        is_valid_length=50 <= len(o.get("title", "")) <= 60)
            for o in td.get("options", [])
        ]
        results[FixType.TITLE.value] = CoPilotFixResponse(
            fix_type=FixType.TITLE, url=req.url,
            title_fix=TitleFixResult(options=options_t,
                                     current_score=_estimate_title_score(req.current_title),
                                     predicted_score=8,
                                     explanation=td.get("explanation", "")),
        )

        md = batch1_data.get("meta_desc", {})
        options_m = [
            MetaDescOption(label=o.get("label", ""), description=o.get("description", ""),
                           char_count=len(o.get("description", "")),
                           is_valid_length=140 <= len(o.get("description", "")) <= 160)
            for o in md.get("options", [])
        ]
        results[FixType.META_DESCRIPTION.value] = CoPilotFixResponse(
            fix_type=FixType.META_DESCRIPTION, url=req.url,
            meta_desc_fix=MetaDescFixResult(options=options_m,
                                             current_score=_estimate_meta_score(req.current_meta_desc),
                                             predicted_score=7,
                                             explanation=md.get("explanation", "")),
        )

        hd = batch1_data.get("headings", {})
        results[FixType.HEADINGS.value] = CoPilotFixResponse(
            fix_type=FixType.HEADINGS, url=req.url,
            heading_fix=HeadingFixResult(restructured=hd.get("restructured", []),
                                          current_score=_estimate_heading_score(req.current_headings),
                                          predicted_score=8,
                                          explanation=hd.get("explanation", "")),
        )

        # ── Unpack batch 2: alt_text, schema, internal_links ──
        atd = batch2_data.get("alt_text", {})
        results[FixType.IMAGE_ALT.value] = CoPilotFixResponse(
            fix_type=FixType.IMAGE_ALT, url=req.url,
            alt_text_fix=AltTextFixResult(
                suggestions=[AltTextSuggestion(**s) for s in atd.get("suggestions", [])],
                current_score=0, predicted_score=4, explanation=atd.get("explanation", "")),
            score_delta=4,
        )

        sd = batch2_data.get("schema", {})
        results[FixType.SCHEMA_MARKUP.value] = CoPilotFixResponse(
            fix_type=FixType.SCHEMA_MARKUP, url=req.url,
            schema_fix=SchemaFixResult(
                schema_json_ld=sd.get("schema_json_ld", ""),
                schema_type=sd.get("schema_type", "Article"),
                includes_faq=sd.get("includes_faq", False),
                faq_schema=sd.get("faq_schema"),
                current_score=0 if not req.existing_schemas else 5,
                predicted_score=10,
                explanation=sd.get("explanation", "")),
        )

        ild = batch2_data.get("internal_links", {})
        results[FixType.INTERNAL_LINKS.value] = CoPilotFixResponse(
            fix_type=FixType.INTERNAL_LINKS, url=req.url,
            internal_link_fix=InternalLinkFixResult(
                suggestions=[InternalLinkSuggestion(**s) for s in ild.get("suggestions", [])],
                current_score=1, predicted_score=3, explanation=ild.get("explanation", "")),
            score_delta=2,
        )

        return results

    # ── Score Simulator ────────────────────────────────────────────

    def simulate_score(self, req: ScoreSimulatorRequest) -> ScoreSimulatorResult:
        """Dự đoán điểm SEO sau khi áp dụng fixes."""
        layer_configs = [
            ("crawlability", "Crawlability & Indexability", 25),
            ("on_page", "On-Page Optimization", 30),
            ("cwv", "Core Web Vitals", 25),
            ("schema", "Structured Data & Schema", 20),
        ]

        # Predicted improvements per fix type
        fix_improvements = {
            FixType.TITLE: {"on_page": 5},
            FixType.META_DESCRIPTION: {"on_page": 5},
            FixType.HEADINGS: {"on_page": 3},
            FixType.IMAGE_ALT: {"on_page": 3},
            FixType.SCHEMA_MARKUP: {"schema": 9},
            FixType.INTERNAL_LINKS: {"on_page": 2},
            FixType.CORE_WEB_VITALS: {"cwv": 7},
        }

        layers = []
        current_total = 0
        predicted_total = 0

        for key, label, max_score in layer_configs:
            current = req.layer_scores.get(key, 0)
            predicted = current

            for fix_type in req.fixes_applied:
                improvements = fix_improvements.get(fix_type, {})
                predicted += improvements.get(key, 0)

            predicted = min(predicted, max_score)
            delta = predicted - current
            current_total += current
            predicted_total += predicted

            layers.append(LayerScore(
                layer=key,
                label=label,
                current=current,
                predicted=predicted,
                max_score=max_score,
                delta=delta,
            ))

        return ScoreSimulatorResult(
            layers=layers,
            current_total=current_total,
            predicted_total=predicted_total,
            delta=predicted_total - current_total,
            grade_before=_score_to_grade(current_total),
            grade_after=_score_to_grade(predicted_total),
        )


# ══════════════════════════════════════════════════════════════════════
#  Helpers — Score estimation
# ══════════════════════════════════════════════════════════════════════

def _estimate_title_score(title: str | None) -> int:
    if not title:
        return 0
    score = 0
    length = len(title)
    if 50 <= length <= 60:
        score += 4
    elif 30 <= length <= 70:
        score += 2
    if title[0].isupper():
        score += 1
    score += min(3, 3)  # Assume keyword presence unknown
    return min(score, 8)


def _estimate_meta_score(meta: str | None) -> int:
    if not meta:
        return 0
    score = 0
    length = len(meta)
    if 140 <= length <= 160:
        score += 3
    elif 100 <= length <= 180:
        score += 1
    score += 2  # baseline
    return min(score, 7)


def _estimate_heading_score(headings: list[dict] | None) -> int:
    if not headings:
        return 0
    score = 3
    h1_count = sum(1 for h in headings if h.get("level") == "h1")
    if h1_count == 1:
        score += 2
    elif h1_count == 0:
        score -= 2
    return max(0, min(score, 8))


def _score_to_grade(score: int) -> str:
    if score >= 90:
        return "A+"
    elif score >= 80:
        return "A"
    elif score >= 70:
        return "B"
    elif score >= 60:
        return "C"
    elif score >= 50:
        return "D"
    return "F"


# ══════════════════════════════════════════════════════════════════════
#  Module-level convenience
# ══════════════════════════════════════════════════════════════════════

_copilot = AICoPilot()


async def generate_copilot_fix(req: CoPilotFixRequest) -> CoPilotFixResponse:
    return await _copilot.generate_fix(req)


def simulate_copilot_score(req: ScoreSimulatorRequest) -> ScoreSimulatorResult:
    return _copilot.simulate_score(req)

async def ask_copilot_question(question: str, keyword: str, current_content: str, current_score: int) -> str:
    return await _copilot.ask_seo_question(question, keyword, current_content, current_score)


async def generate_copilot_fix_all(req: CoPilotFixRequest) -> dict[str, CoPilotFixResponse]:
    """Run all 6 fixes in 2 parallel Gemini calls — use instead of 6 × generate_copilot_fix."""
    return await _copilot.fix_all(req)
