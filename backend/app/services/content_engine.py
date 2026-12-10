"""
GenSeo AI — E-E-A-T Content Engine Service  ★  Module 4
==========================================================
7-Step Content Pipeline using Gemini AI.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

from google import genai
from google.genai import types

from app.config import get_settings

# ── Gemini Prompt Cache (daily TTL) ──────────────────────────────────
# Giảm token input cost ~75% cho system_instruction (~1,100 tokens)
# trên mỗi request generate content cùng ngày.
_cache_lock = threading.Lock()
# Theo dấu khoá Gemini (SaaS Phase 6): cachedContents thuộc project của khoá đã tạo nó —
# dùng chung giữa các khách thì khách B gọi tới cache của project khách A (lỗi / sai khoá).
_system_cache: dict = {}  # {fingerprint: {"date": "2026-05-04", "name": "cachedContents/xyz"}}


def _cache_slot() -> dict:
    from app.core.credentials import fingerprint
    key = get_settings().GEMINI_API_KEY or ""
    return _system_cache.setdefault(fingerprint(key) if key else "-", {"date": None, "name": None})


async def _get_or_create_system_cache(
    client: genai.Client,
    model: str,
    system_prompt: str,
    today: str,
) -> Optional[str]:
    """Trả về cache.name cho system_instruction hôm nay, tạo mới nếu chưa có.

    Cache hết hạn sau 24h; mỗi ngày chỉ tạo 1 lần per process.
    Nếu Gemini không hỗ trợ caching (model cũ / quota), fallback gracefully.
    """
    with _cache_lock:
        slot = _cache_slot()
        if slot["date"] == today and slot["name"]:
            return slot["name"]

    try:
        cache = await client.aio.caches.create(
            model=model,
            config=types.CreateCachedContentConfig(
                system_instruction=system_prompt,
                ttl="86400s",
            ),
        )
        with _cache_lock:
            slot["date"] = today
            slot["name"] = cache.name
        logger.info("Gemini system cache created: %s", cache.name)
        return cache.name
    except Exception as e:
        logger.warning("Prompt cache unavailable (%s) — sending system_instruction inline", e)
        return None
from app.schemas.content import (
    ContentRequest,
    ContentResponse,
    SERPAnalysis,
    KeywordMap,
    ContentOutline,
    SEOScorecard,
    ContentLength,
    NLPContentScore,
    NLPScoreBreakdown,
    NLPTopicCoverage,
    NLPLSICoverage,
)

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  PROMPTS
# ══════════════════════════════════════════════════════════════════════

CONTENT_SYSTEM = """\
Bạn là chuyên gia Content SEO cấp cao, kết hợp kinh nghiệm của Content Strategist, \
SEO Specialist và Technical Writer. Bạn tạo nội dung chuẩn E-E-A-T (Experience, Expertise, \
Authoritativeness, Trustworthiness) cho Google.

## QUY TẮC:
1. Trả về CHỈ JSON hợp lệ theo format yêu cầu.
2. Nội dung phải unique, có chiều sâu chuyên môn.
3. Tích hợp tự nhiên các từ khóa, không nhồi nhét.
4. Viết cho người đọc trước, SEO sau.
5. Sử dụng dữ liệu, ví dụ cụ thể để tăng E-E-A-T.

## HUMANIZATION LAYER (VƯỢT QUA AI DETECTION):

### Chỉ số PERPLEXITY (Độ phức tạp từ vựng):
- Thay thế từ generic bằng từ đặc thù ngành
- Thêm thuật ngữ chuyên môn tiếng Việt + giải thích ngắn
- Sử dụng từ địa phương/colloquial có chọn lọc
- Thêm số liệu cụ thể, tên riêng, ngày tháng thực tế

### Chỉ số BURSTINESS (Độ biến thiên cấu trúc câu):
- Xen kẽ: Câu dài phức hợp + câu ngắn đập mạnh
  VD: "...quy trình phức tạp đòi hỏi nhiều bước chuẩn bị kỹ lưỡng. Nhưng đáng làm."
- Đặt câu hỏi tu từ giữa bài: "Vậy tại sao điều này quan trọng?"
- Đôi khi bắt đầu bằng conjunction: "Nhưng...", "Tuy nhiên...", "Thậm chí..."
- Thêm parenthetical remarks: "(điều này thường bị bỏ qua)"

### CẤM sử dụng AI-tell phrases sau:
❌ "Trong bài viết này, chúng ta sẽ tìm hiểu..."
❌ "Đây là một chủ đề rất quan trọng và..."
❌ "Tóm lại, có thể thấy rằng..."
❌ "Hy vọng bài viết này hữu ích với bạn"
❌ "Hãy cùng khám phá..."
❌ "Nếu bạn đang tìm kiếm thông tin về..."
❌ "Bạn có biết rằng..."
→ Thay bằng direct statements và specific insights

### E-E-A-T Signals bắt buộc:
- Experience: Ví dụ thực tế, case study, số liệu cụ thể
- Expertise: Thuật ngữ chuyên ngành chính xác, phân tích sâu
- Authoritativeness: Trích dẫn nguồn uy tín (có link)
- Trustworthiness: Thừa nhận limitation, không overstate

## THỜI GIAN THỰC — TUÂN THỦ NGHIÊM NGẶT:
- NĂM HIỆN TẠI: {current_year}
- NGÀY HIỆN TẠI: {current_date}
- LUÔN sử dụng năm {current_year} trong tiêu đề, nội dung, và thống kê.
- TUYỆT ĐỐI KHÔNG sử dụng năm 2024 hay 2025 — đó là thông tin lỗi thời.
- Khi trích dẫn số liệu/giá: PHẢI ghi "theo số liệu {current_year}" hoặc "cập nhật tháng X/{current_year}".
- Xu hướng/dự báo: "xu hướng {current_year}" hoặc "trong năm {current_year}".
- SEO Title: PHẢI chứa năm {current_year} nếu từ khóa có tính thời sự.

## GIỌNG VĂN NGƯỜI THẬT — KHÔNG ROBOT:
- Viết như CHIA SẺ kinh nghiệm, không phải giáo trình
- Đôi khi: "Cá nhân tôi thấy...", "Từ kinh nghiệm triển khai..."
- Thừa nhận limitation: "Đây chỉ là một góc nhìn...", "Kết quả có thể khác tùy ngành"
- KHÔNG viết câu quá perfect — thỉnh thoảng dùng cấu trúc hơi informal
- Lối viết phải có NHỊP ĐIỆU: nhanh-chậm-nhanh, không đều đều monotone
"""

PIPELINE_PROMPT = """\
Thực hiện pipeline tạo nội dung cho từ khóa: "{keyword}"

## INPUT:
- Từ khóa: {keyword}
- Intent: {intent}
- Ngôn ngữ: {language}
- Đối tượng: {audience}
- Giọng văn: {voice}
- Độ dài: {length}
- Đối thủ: {competitors}
- Yêu cầu thêm: {extra}

## THỰC HIỆN 7 BƯỚC:

### Step 1: SERP & Intent Analysis
Phân tích top 10 SERP cho keyword:
- Content type thống trị: How-to / Listicle / Review / Comparison?
- Average word count top 5
- Featured Snippet format: Paragraph / List / Table?
- PAA questions liên quan
- Search intent thực sự (có thể khác intent nhập vào)

### Step 2: Semantic Keyword Mapping
Xây dựng keyword cluster:
- Primary (0.5-1.5% density)
- LSI Keywords: 10-15 từ liên quan
- NLP Entities: Tên riêng, địa điểm, thương hiệu, số liệu
- Long-tail variations: 5-8 biến thể
- PAA Questions: 5-10 câu hỏi

### Step 3: AI Outline Generation (E-E-A-T Structured)
Outline tối ưu:
- H1: Chứa primary keyword, dạng benefit/question, 55-65 ký tự
- INTRO (150 từ): Hook + Preview + Primary keyword trong 100 từ đầu
- H2s: Definition → Deep-dive → Application → FAQ
- CONCLUSION (100 từ): Key takeaways + CTA

### Step 4: First Draft
Viết HTML hoàn chỉnh (<h2>, <h3>, <p>, <ul>, <ol>, <strong>, <em>).
Mỗi đoạn 3-5 câu. Đan xen đoạn ngắn (1-2 câu impact) sau đoạn dài.

CRITICAL REQUIREMENTS:
- Total word count: CHÍNH XÁC {target_words} từ (tolerance ±5%, tức {target_words_min}-{target_words_max} từ)
  TUYỆT ĐỐI KHÔNG ĐƯỢC vượt quá {target_words_max} từ!
  NẾU VƯỢT QUÁ → BÀI BỊ TỪ CHỐI NGAY LẬP TỨC.
- Mỗi H2 section: 150-250 từ, phân bổ ĐỀU cho tất cả sections
- Bắt buộc viết đầy đủ TẤT CẢ sections trong outline, không được bỏ qua section nào
- Kết thúc bài = sau khi viết xong section CUỐI CÙNG trong outline

### Step 5: Humanization
ÁP DỤNG Perplexity + Burstiness metrics:
- Thay từ generic → từ chuyên ngành
- Xen kẽ câu dài/ngắn (burstiness cao)
- Thêm câu hỏi tu từ, parenthetical remarks
- LOẠI BỎ tất cả AI-tell phrases
- Thêm số liệu, ví dụ, case study cụ thể

### Step 6: Plagiarism Estimate
Ước tính % originality của nội dung.

### Step 7: SEO Finalization
- SEO Title: Primary KW + Power Word + Năm {current_year} (50-55 ký tự cho TV)
  VD: "... năm {current_year}" KHÔNG BAO GIỜ dùng năm 2024 hay 2025
- Meta Description: Pain point + Primary KW + CTA (140-155 ký tự)
- Internal Links: Min 3 contextual links (anchor = keyword phrase)
- Schema: Article + FAQ + BreadcrumbList (tự động)

## OUTPUT FORMAT (JSON):
{{
  "serp_analysis": {{
    "search_intent": "...",
    "top_competitors": [{{"url": "example.com", "title": "...", "word_count": 1500}}],
    "avg_word_count": 1500,
    "common_topics": ["topic1", "topic2"],
    "content_gaps": ["gap1", "gap2"],
    "featured_snippet_format": "paragraph|list|table"
  }},
  "keyword_map": {{
    "primary_keyword": "{keyword}",
    "secondary_keywords": ["..."],
    "lsi_keywords": ["..."],
    "nlp_entities": ["..."],
    "paa_questions": ["..."],
    "long_tail_variations": ["..."]
  }},
  "outline": {{
    "title": "...",
    "meta_description": "...",
    "sections": [{{"heading": "...", "level": "h2", "sub_points": ["..."]}}],
    "estimated_word_count": 1500
  }},
  "title": "Tiêu đề SEO tối ưu (50-55 ký tự)",
  "meta_description": "Meta description (140-155 ký tự)",
  "html_content": "<h2>...</h2><p>...</p>...",
  "eeat_score": 85,
  "plagiarism_score": 95.0,
  "humanization_metrics": {{
    "perplexity_score": 82,
    "burstiness_score": 78,
    "ai_phrases_removed": 5,
    "specific_data_points": 12
  }},
  "seo_scorecard": {{
    "title_optimized": true,
    "meta_desc_optimized": true,
    "keyword_density": 1.2,
    "readability_score": 65.0,
    "internal_link_suggestions": ["link1"],
    "schema_type": "Article",
    "schema_json": "...",
    "on_page_checklist": {{
      "h1_present": true, "h1_has_keyword": true,
      "meta_desc_length_ok": true, "title_length_ok": true,
      "keyword_in_first_100": true, "image_alt_optimized": true,
      "internal_links_count": 3, "faq_schema_added": true
    }}
  }},
  "summary": ["Point 1", "Point 2", "Point 3"]
}}
"""


LENGTH_MAP = {
    ContentLength.SHORT: "~800 từ",
    ContentLength.MEDIUM: "~1500 từ",
    ContentLength.LONG: "~2500 từ",
    ContentLength.PILLAR: "~4000+ từ (pillar content)",
}

TARGET_WORDS_MAP = {
    ContentLength.SHORT: 800,
    ContentLength.MEDIUM: 1500,
    ContentLength.LONG: 2500,
    ContentLength.PILLAR: 4000,
}


class ContentEngine:
    """7-step E-E-A-T content generation pipeline using Gemini AI."""

    def __init__(self) -> None:
        self._client: genai.Client | None = None

    def _ensure_client(self) -> genai.Client:
        settings = get_settings()
        if not settings.GEMINI_API_KEY:
            raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY not set.")
        from app.core.gemini import gemini_client  # client theo khoá của khách đang gọi
        return gemini_client(settings.GEMINI_API_KEY, 45000)

    async def generate(self, request: ContentRequest) -> ContentResponse:
        """Run full 7-step content pipeline."""
        try:
            client = self._ensure_client()
            settings = get_settings()

            target_words = TARGET_WORDS_MAP.get(request.content_length, 1500)

            # ── PRE-GENERATION: Competitor Analysis ──
            competitor_context = ""
            competitor_data = None
            if request.competitors:
                try:
                    from app.services.competitor_analyzer import analyze_competitor_url
                    # Analyze first competitor URL
                    comp_url = request.competitors[0]
                    logger.info("Analyzing competitor: %s", comp_url)
                    competitor_data = await analyze_competitor_url(comp_url, request.keyword)
                    competitor_context = competitor_data.to_prompt_context()
                    # Log competitor word count for reference, but NEVER override user's target
                    if competitor_data.recommended_word_count > target_words:
                        logger.info(
                            "Competitor word count (%d) exceeds user target (%d) — keeping user target",
                            competitor_data.recommended_word_count, target_words,
                        )
                except Exception as e:
                    logger.warning("Competitor analysis failed, continuing without: %s", e)

            # ── PRE-GENERATION: SERP Analysis ──
            serp_context = ""
            try:
                from app.services.serp_analysis import get_serp_overview
                logger.info("Fetching real SERP overview for keyword: %s", request.keyword)
                serp_data = await get_serp_overview(request.keyword, language="vi", country="vn")
                
                dominant = serp_data.get("dominant_content_type", "article")
                paa = ", ".join(serp_data.get("people_also_ask", [])[:5])
                opp = "\n".join([f"- {o}" for o in serp_data.get("opportunity_notes", [])])
                features = ", ".join(serp_data.get("serp_features", []))
                
                serp_context = f"""
## REAL SERP DATA TRÍCH XUẤT TỪ GOOGLE (Hãy dùng dữ liệu thực này để làm cơ sở cho Step 1 & Outline):
- Dạng nội dung đang chiếm ưu thế (Dominant Format): {dominant.upper()}
- Các SERP Features hiện có: {features}
- Các câu hỏi PAA thực tế từ Google: {paa}
- Cơ hội tối ưu (Opportunities):
{opp}
"""
                ai_overview = serp_data.get("ai_overview_detected", False)
                if ai_overview:
                    serp_context += "\n[⚠️ CRITICAL - SGE AI OVERVIEW DETECTED] Google đang hiển thị AI Overview cho từ khóa này. BẠN PHẢI TỐI ƯU CẤU TRÚC CHO SGE:\n- Thêm 1 bảng hoặc đoạn tóm tắt (TL;DR / Quick Answer) dạng gạch đầu dòng ngay phần đầu bài.\n- Sử dụng cấu trúc FAQ rõ ràng (Q&A format) nhắm vào các ý định tìm kiếm chính.\n- Viết các đoạn giải thích trực quan, dễ trích xuất.\n"
                    
            except Exception as e:
                logger.warning("SERP overview failed, continuing without: %s", e)

            # ── Extract author info from additional_instructions ──
            author_name, author_credentials = self._extract_author_info(
                request.additional_instructions or ""
            )

            # ── Build prompt ──
            extra_parts = request.additional_instructions or "(không có)"
            if competitor_context:
                extra_parts += "\n" + competitor_context
            if serp_context:
                extra_parts += "\n" + serp_context

            # ── Inject current year/date ──
            now = datetime.now(timezone.utc)
            current_year = str(now.year)
            current_date = now.strftime("%d/%m/%Y")
            today = now.date().isoformat()

            system_prompt = CONTENT_SYSTEM.format(
                current_year=current_year,
                current_date=current_date,
            )

            prompt = PIPELINE_PROMPT.format(
                keyword=request.keyword,
                intent=request.intent.value,
                language=request.language,
                audience=request.target_audience or "tổng quát",
                voice=request.brand_voice or "professional",
                length=LENGTH_MAP.get(request.content_length, "~1500 từ"),
                target_words=target_words,
                target_words_min=int(target_words * 0.95),
                target_words_max=int(target_words * 1.05),
                competitors=", ".join(request.competitors) if request.competitors else "(tự phân tích)",
                extra=extra_parts,
                current_year=current_year,
                current_date=current_date,
            )

            # ── Slice 3: append ENFORCED-policy guardrails (additive, per-request,
            #    kill-switch aware; never touches the cached system prompt) ──
            try:
                from app.services.policy_adapter_service import get_guardrails_block
                _gb = get_guardrails_block("content_engine")
                if _gb:
                    prompt = f"{prompt}\n\n{_gb}"
            except Exception:
                pass

            # ── Dùng Gemini Prompt Cache để tiết kiệm ~75% token system prompt ──
            cache_name = await _get_or_create_system_cache(
                client, settings.GEMINI_MODEL, system_prompt, today
            )

            if cache_name:
                # system_instruction đã nằm trong cache, không gửi lại
                gen_config = types.GenerateContentConfig(
                    cached_content=cache_name,
                    temperature=0.7,
                    max_output_tokens=8192,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                    response_mime_type="application/json",
                )
            else:
                # fallback: gửi inline như cũ
                gen_config = types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.7,
                    max_output_tokens=8192,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                    response_mime_type="application/json",
                )

            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=gen_config,
            )

            raw = response.text
            data = self._extract_json(raw)
            html_content = data.get("html_content", "")

            # ── Word count validation and extension ──
            actual_words = len(re.sub(r'<[^>]+>', '', html_content).split())
            max_words = int(target_words * 1.05)
            need_words = target_words - actual_words

            if actual_words < target_words * 0.8 and need_words > 0:
                outline_str = json.dumps(data.get("outline", {}), ensure_ascii=False)
                extension_prompt = (
                    f"Bài viết hiện tại quá ngắn ({actual_words} từ), mục tiêu là {target_words} từ.\n\n"
                    f"Dựa trên outline sau:\n{outline_str}\n\n"
                    f"Hãy viết bổ sung CHÍNH XÁC khoảng {min(need_words, max_words - actual_words)} từ nữa.\n"
                    f"TUYỆT ĐỐI KHÔNG ĐƯỢC viết quá {min(need_words + 50, max_words - actual_words)} từ.\n"
                    f"TRẢ VỀ CHỈ HTML (KHÔNG CÓ JSON HAY MARKDOWN BLOCK)."
                )
                try:
                    ext_response = await client.aio.models.generate_content(
                        model=settings.GEMINI_MODEL,
                        contents=extension_prompt,
                        config=types.GenerateContentConfig(
                            temperature=0.7,
                            max_output_tokens=4096,
                            thinking_config=types.ThinkingConfig(thinking_budget=0),
                        ),
                    )
                    extension_html = ext_response.text.replace("```html", "").replace("```", "").strip()
                    ext_words = len(re.sub(r'<[^>]+>', '', extension_html).split())
                    # Only append if total won't exceed cap
                    if actual_words + ext_words <= max_words:
                        data["html_content"] = html_content + "\n\n" + extension_html
                        html_content = data["html_content"]
                        logger.info("Extended content by %d words (total: %d)", ext_words, actual_words + ext_words)
                    else:
                        logger.warning("Extension too long (%d words), would exceed cap %d — skipping", ext_words, max_words)
                except Exception as e:
                    logger.warning("Failed to extend short content: %s", e)

            # ── POST-GENERATION: Author Bio E-E-A-T Section ──
            if author_name:
                author_bio_html = self._build_author_bio(author_name, author_credentials)
                data["html_content"] = data.get("html_content", "") + "\n\n" + author_bio_html
                # Inject author into schema
                self._inject_author_schema(data, author_name, author_credentials)
                logger.info("Injected Author Bio for: %s", author_name)

            # ── POST-GENERATION: Internal Link Suggestions ──
            internal_links_data = []
            if settings.WP_SITE_URL and data.get("html_content"):
                try:
                    from app.services.internal_link_suggester import suggest_internal_links
                    suggestions = await suggest_internal_links(
                        keyword=request.keyword,
                        content_html=data["html_content"],
                        site_url=settings.WP_SITE_URL,
                        wp_username=settings.WP_USERNAME,
                        wp_app_password=settings.WP_APP_PASSWORD,
                    )
                    internal_links_data = [s.to_dict() for s in suggestions]
                    # Also add to scorecard
                    existing_links = data.get("seo_scorecard", {}).get("internal_link_suggestions", [])
                    for s in suggestions:
                        existing_links.append(f"{s.anchor_text} → {s.post_url}")
                    data.setdefault("seo_scorecard", {})["internal_link_suggestions"] = existing_links
                    logger.info("Found %d internal link suggestions", len(suggestions))
                except Exception as e:
                    logger.warning("Internal link suggestion failed: %s", e)

            # ── Store competitor and internal links in response ──
            if competitor_data:
                data.setdefault("competitor_analysis", competitor_data.to_dict())
            if internal_links_data:
                data.setdefault("internal_link_suggestions", internal_links_data)

            # ── POST-GENERATION: NLP Content Scoring ──
            try:
                from app.services.content_scoring import score_content
                nlp_score = await score_content(
                    html=data.get("html_content", ""),
                    keyword=request.keyword,
                    language=request.language[:2] if request.language else "vi",
                    lsi_keywords=data.get("keyword_map", {}).get("lsi_keywords", []),
                    include_topic_coverage=True,
                    meta_description=data.get("meta_description", ""),
                )
                data["nlp_content_score"] = nlp_score
                logger.info(
                    "NLP content score: %s/100 (grade %s)",
                    nlp_score.get("total_score", 0),
                    nlp_score.get("grade", "?"),
                )
            except Exception as e:
                logger.warning("Post-generation NLP scoring failed: %s", e)
                data["nlp_content_score"] = None

            return self._parse_response(data, request.keyword)

        except ValueError as ve:
            logger.error("Content engine config error: %s", ve)
            return ContentResponse(
                success=False, keyword=request.keyword,
                error=str(ve), summary=[f"Lỗi cấu hình: {ve}"],
            )
        except Exception as exc:
            logger.error("Content generation failed: %s", exc, exc_info=True)  # TODO: verify no sensitive data in response body
            return ContentResponse(
                success=False, keyword=request.keyword,
                error=str(exc), summary=[f"Lỗi tạo nội dung: {exc}"],
            )

    @staticmethod
    def _extract_json(raw: str) -> dict:
        text = raw.strip()
        fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if fence:
            text = fence.group(1).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start, end = text.find("{"), text.rfind("}")
            if start != -1 and end > start:
                return json.loads(text[start:end + 1])
            raise ValueError(f"Invalid JSON: {text[:200]}")

    @staticmethod
    def _parse_response(data: dict, keyword: str) -> ContentResponse:
        serp = data.get("serp_analysis", {})
        kw_map = data.get("keyword_map", {})
        outline = data.get("outline", {})
        scorecard = data.get("seo_scorecard", {})
        html = data.get("html_content", "")

        # Count words in HTML
        text_only = re.sub(r'<[^>]+>', '', html)
        word_count = len(text_only.split())

        # Deserialize NLP content score from pipeline
        nlp_score_obj: Optional[NLPContentScore] = None
        raw_nlp = data.get("nlp_content_score")
        if raw_nlp and isinstance(raw_nlp, dict):
            try:
                tc = raw_nlp.get("topic_coverage", {})
                lsi = raw_nlp.get("lsi_coverage", {})
                nlp_score_obj = NLPContentScore(
                    score_kind=raw_nlp.get("score_kind", "local_heuristic_only"),
                    local_heuristic_score=raw_nlp.get("local_heuristic_score"),
                    local_heuristic_max=raw_nlp.get("local_heuristic_max", 85),
                    serp_benchmark=raw_nlp.get("serp_benchmark", {}),
                    body_h1=raw_nlp.get("body_h1", {}),
                    total_score=raw_nlp.get("total_score"),
                    grade=raw_nlp.get("grade", "F"),
                    breakdown=[
                        NLPScoreBreakdown(**b) for b in raw_nlp.get("breakdown", [])
                        if isinstance(b, dict)
                    ],
                    suggestions=raw_nlp.get("suggestions", []),
                    topic_coverage=NLPTopicCoverage(
                        score=tc.get("score", 0),
                        covered=tc.get("covered", []),
                        missing=tc.get("missing", []),
                        score_pct=tc.get("score_pct"),
                        status=tc.get("status", "unavailable"), source=tc.get("source"),
                        max=tc.get("max", 15),
                    ),
                    lsi_coverage=NLPLSICoverage(
                        score=lsi.get("score", 0),
                        present=lsi.get("present", []),
                        missing_suggestions=lsi.get("missing_suggestions", []),
                        score_pct=lsi.get("score_pct"),
                        status=lsi.get("status", "unavailable"), source=lsi.get("source"),
                        max=lsi.get("max", 10),
                    ),
                    word_count=raw_nlp.get("word_count", word_count),
                    keyword=raw_nlp.get("keyword", keyword),
                )
            except Exception:
                pass

        return ContentResponse(
            success=True,
            keyword=keyword,
            serp_analysis=SERPAnalysis(
                search_intent=serp.get("search_intent", ""),
                top_competitors=serp.get("top_competitors", []),
                avg_word_count=serp.get("avg_word_count", 0),
                common_topics=serp.get("common_topics", []),
                content_gaps=serp.get("content_gaps", []),
            ),
            keyword_map=KeywordMap(
                primary_keyword=kw_map.get("primary_keyword", keyword),
                secondary_keywords=kw_map.get("secondary_keywords", []),
                lsi_keywords=kw_map.get("lsi_keywords", []),
                nlp_entities=kw_map.get("nlp_entities", []),
                paa_questions=kw_map.get("paa_questions", []),
            ),
            outline=ContentOutline(
                title=outline.get("title", ""),
                meta_description=outline.get("meta_description", ""),
                sections=outline.get("sections", []),
                estimated_word_count=outline.get("estimated_word_count", 0),
            ),
            title=data.get("title", ""),
            meta_description=data.get("meta_description", ""),
            html_content=html,
            word_count=word_count,
            seo_scorecard=SEOScorecard(
                title_optimized=scorecard.get("title_optimized", False),
                meta_desc_optimized=scorecard.get("meta_desc_optimized", False),
                keyword_density=float(scorecard.get("keyword_density", 0)),
                readability_score=float(scorecard.get("readability_score", 0)),
                internal_link_suggestions=scorecard.get("internal_link_suggestions", []),
                schema_type=scorecard.get("schema_type", ""),
                schema_json=scorecard.get("schema_json"),
            ),
            eeat_score=min(100, max(0, int(data.get("eeat_score", 0)))),
            plagiarism_score=float(data.get("plagiarism_score", 0)),
            nlp_content_score=nlp_score_obj,
            summary=data.get("summary", []),
        )


    # ── AUTHOR BIO HELPERS ──

    @staticmethod
    def _extract_author_info(instructions: str) -> tuple[str, str]:
        """
        Parse author info from additional_instructions.
        Looks for pattern: 'Tên tác giả: Nguyễn Văn A — SEO Specialist, 5 năm KN'
        Returns (name, credentials).
        """
        match = re.search(
            r"Tên tác giả:\s*(.+?)(?:\s*[—–-]\s*(.+))?$",
            instructions, re.MULTILINE,
        )
        if match:
            name = match.group(1).strip()
            credentials = (match.group(2) or "").strip()
            return name, credentials
        return "", ""

    @staticmethod
    def _build_author_bio(name: str, credentials: str) -> str:
        """Generate Author Bio HTML section for E-E-A-T."""
        cred_text = f"{name} là {credentials}." if credentials else ""
        return (
            f'<div class="author-bio" style="border-top: 2px solid #e5e7eb; '
            f'margin-top: 2rem; padding-top: 1.5rem;">'
            f'<h3>✍️ Về tác giả</h3>'
            f'<p><strong>{name}</strong></p>'
            f'<p>{cred_text} '
            f'Bài viết này được nghiên cứu và kiểm chứng '
            f'dựa trên số liệu và kinh nghiệm thực tế.</p>'
            f'</div>'
        )

    @staticmethod
    def _inject_author_schema(data: dict, name: str, credentials: str) -> None:
        """Add author field to Article schema JSON-LD."""
        scorecard = data.get("seo_scorecard", {})
        schema_json_str = scorecard.get("schema_json", "")

        author_obj = {
            "@type": "Person",
            "name": name,
        }
        if credentials:
            author_obj["description"] = credentials

        if schema_json_str:
            try:
                schema = json.loads(schema_json_str)
                if isinstance(schema, dict):
                    schema["author"] = author_obj
                elif isinstance(schema, list):
                    for item in schema:
                        if isinstance(item, dict) and item.get("@type") == "Article":
                            item["author"] = author_obj
                scorecard["schema_json"] = json.dumps(schema, ensure_ascii=False)
            except (json.JSONDecodeError, TypeError):
                pass
        else:
            # Create basic Article schema with author
            basic_schema = {
                "@context": "https://schema.org",
                "@type": "Article",
                "author": author_obj,
            }
            scorecard["schema_json"] = json.dumps(basic_schema, ensure_ascii=False)

        data["seo_scorecard"] = scorecard


# ══════════════════════════════════════════════════════════════════════
#  Module-level convenience
# ══════════════════════════════════════════════════════════════════════

_engine = ContentEngine()


async def generate_content(request: ContentRequest) -> ContentResponse:
    return await _engine.generate(request)
