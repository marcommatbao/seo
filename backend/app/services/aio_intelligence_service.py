"""
GenSeo AI — AIO Intelligence Service  ★  Module 11E
====================================================
Pipeline 4 bước:
  Step 1: DataForSEO AI Overview API → citation URLs
  Step 2: httpx + BeautifulSoup → scrape competitor content
  Step 3: Gemini (Perplexity-ready interface) → JSON analysis
  Step 4: Lưu DB + trả về kết quả

Perplexity-ready: thêm PerplexityAnalyzer khi sẵn sàng, đổi config AIO_AI_PROVIDER=perplexity.
"""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from app.services.web_scraper import (
    get_aio_text_via_valueserp as _get_aio_text_via_valueserp,
    get_serp_data as _get_serp_data,
    scrape_url as _scrape_url,
    serp_via_serpapi as _serp_via_serpapi,
    serp_via_serper as _serp_via_serper,
)

logger = logging.getLogger(__name__)

# NOTE: SERP fallback providers (DataForSEO → SerpAPI → Serper.dev) và AIO
# text supplement (ValueSERP) đã được chuyển sang app/services/web_scraper.py
# để content_scoring.py (và các service khác) có thể tái sử dụng cùng logic.
# Import ở trên giữ nguyên tên cũ (_get_serp_data, _get_aio_text_via_valueserp,
# _serp_via_serpapi, _serp_via_serper) để mọi call site bên dưới trong file
# này không cần đổi.

# ═══════════════════════════════════════════════════════════════
# AI Provider Interface (Perplexity-ready)
# ═══════════════════════════════════════════════════════════════

class AIAnalyzerBase(ABC):
    """Abstract interface — swap Gemini ↔ Perplexity without touching pipeline."""

    @abstractmethod
    async def analyze(
        self,
        keyword: str,
        competitors: list[dict],
        mode: str = "aio",  # "aio" | "organic"
    ) -> dict:
        """
        Returns dict with keys:
          search_intent_analysis, common_entities, content_structure,
          information_gap, actionable_advice
        """


class GeminiAnalyzer(AIAnalyzerBase):
    """Gemini-based GEO analysis (active provider)."""

    async def analyze(
        self,
        keyword: str,
        competitors: list[dict],
        mode: str = "aio",  # "aio" | "organic"
    ) -> dict:
        from app.config import get_settings
        from app.services.ai_defense_service import _call_gemini, _extract_json

        settings = get_settings()
        if not settings.GEMINI_API_KEY:
            raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY chưa được cấu hình")

        # Build competitor context (top 5 for organic, top 3 for AIO to save tokens)
        max_competitors = 5
        comp_sections = []
        for i, c in enumerate(competitors[:max_competitors], 1):
            headings_str = " | ".join(
                f"{h.get('tag','').upper()}: {h.get('text','')}"
                for h in (c.get("headings") or [])[:10]
            )
            text_preview = (c.get("content_text") or "")[:1500]
            comp_sections.append(
                f"=== Đối thủ {i}: {c.get('domain', 'unknown')} ===\n"
                f"URL: {c.get('url', '')}\n"
                f"Tiêu đề trang: {c.get('page_title', '')}\n"
                f"Cấu trúc heading: {headings_str}\n"
                f"Nội dung chính:\n{text_preview}\n"
            )

        if mode == "organic":
            system_prompt = (
                "Bạn là chuyên gia phân tích SEO cạnh tranh. "
                "Google chưa hiển thị AI Overview cho từ khóa này, nhưng ta vẫn phân tích "
                "các bài viết đang xếp hạng top organic để hiểu competitive landscape. "
                "Phân tích cấu trúc nội dung, entities, và điểm khác biệt có thể tạo ra bài vượt trội. "
                "Kết quả PHẢI ở định dạng JSON."
            )
            context_label = "bài viết đang xếp hạng top organic (chưa có AIO cho keyword này)"
        else:
            system_prompt = (
                "Bạn là chuyên gia phân tích dữ liệu SEO và AI Search Optimization (AIO) hàng đầu. "
                "Nhiệm vụ: reverse-engineer các bài viết đang được Google AI Overviews ưu tiên trích dẫn. "
                "Phân tích sắc bén, logic, tập trung vào cấu trúc dữ liệu, các thực thể (Entities), "
                "và định dạng thông tin. Kết quả PHẢI ở định dạng JSON."
            )
            context_label = "bài viết đang được Google AI Overviews trích dẫn"

        user_prompt = f"""{system_prompt}

Từ khóa mục tiêu: {keyword}

Dưới đây là nội dung chi tiết của các {context_label}:

{"".join(comp_sections) if comp_sections else "Không có đủ dữ liệu đối thủ để phân tích."}

Hãy phân tích và trả về JSON với đúng các trường sau:
{{
  "search_intent_analysis": "Giải thích ngắn gọn Google đang hiểu ý định của người dùng đằng sau từ khóa này là gì (So sánh, tìm hướng dẫn, hay định nghĩa?)",
  "common_entities": ["entity1", "entity2", "entity3", "entity4", "entity5"],
  "content_structure": "Điểm chung về cấu trúc các bài viết? Có bảng so sánh? Có bullet points? Đoạn trả lời trực tiếp ở đâu?",
  "information_gap": "Khía cạnh thông tin quan trọng nào mà các bài viết chưa đề cập hoặc đề cập sơ sài? Cơ hội để bài mới vượt trội?",
  "actionable_advice": [
    "Bước 1: hành động cụ thể",
    "Bước 2: hành động cụ thể",
    "Bước 3: hành động cụ thể"
  ]
}}
CHỈ TRẢ VỀ JSON."""

        raw = await _call_gemini(user_prompt, json_mode=True, max_tokens=2048, module="aio_intelligence")  # SERP + gap + advice
        result = _extract_json(raw)

        return {
            "search_intent_analysis": result.get("search_intent_analysis", ""),
            "common_entities": result.get("common_entities", []),
            "content_structure": result.get("content_structure", ""),
            "information_gap": result.get("information_gap", ""),
            "actionable_advice": result.get("actionable_advice", []),
        }


class PerplexityAnalyzer(AIAnalyzerBase):
    """
    Perplexity-based GEO analysis — READY khi user nạp tiền.
    Activate: đặt AIO_AI_PROVIDER=perplexity trong .env
    """

    async def analyze(self, keyword: str, competitors: list[dict], mode: str = "aio") -> dict:
        from app.config import get_settings
        settings = get_settings()

        perplexity_key = getattr(settings, "PERPLEXITY_API_KEY", None)
        if not perplexity_key:
            raise ValueError("PERPLEXITY_API_KEY chưa được cấu hình")

        max_competitors = 5
        comp_sections = []
        for i, c in enumerate(competitors[:max_competitors], 1):
            text_preview = (c.get("content_text") or "")[:1200]
            comp_sections.append(
                f"Competitor {i} ({c.get('domain','')}): {text_preview}"
            )

        system_content = (
            "You are an expert in organic SEO competitive analysis. "
            "Google does not show an AI Overview for this keyword yet. "
            "Analyze the top-ranking organic pages to identify content patterns, "
            "entities, gaps, and actionable steps to outrank them. JSON only."
            if mode == "organic" else
            "You are an expert in AI Search Optimization (AIO/GEO). "
            "Analyze why competitor pages are cited in Google AI Overviews "
            "and provide actionable insights in JSON format only."
        )

        context_label = (
            "top organic ranking pages (no AI Overview found for this keyword)"
            if mode == "organic" else
            "pages currently cited in Google AI Overviews"
        )

        messages = [
            {"role": "system", "content": system_content},
            {
                "role": "user",
                "content": (
                    f"Target keyword: {keyword}\n\n"
                    f"Content from {context_label}:\n{'---'.join(comp_sections)}\n\n"
                    "Return JSON with: search_intent_analysis, common_entities (list), "
                    "content_structure, information_gap, actionable_advice (list of 3)."
                ),
            },
        ]

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://api.perplexity.ai/chat/completions",
                headers={
                    "Authorization": f"Bearer {perplexity_key}",
                    "Content-Type": "application/json",
                },
                json={
                    # "llama-3.1-sonar-*-online" was retired by Perplexity in
                    # Feb 2025 (see app/core/geo_engines.py header) — it 400s on
                    # every call, so AIO_AI_PROVIDER=perplexity was permanently
                    # broken. Current online model name is "sonar-pro".
                    "model": "sonar-pro",
                    "messages": messages,
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        raw_text = data["choices"][0]["message"]["content"]
        from app.services.ai_defense_service import _extract_json
        result = _extract_json(raw_text)

        return {
            "search_intent_analysis": result.get("search_intent_analysis", ""),
            "common_entities": result.get("common_entities", []),
            "content_structure": result.get("content_structure", ""),
            "information_gap": result.get("information_gap", ""),
            "actionable_advice": result.get("actionable_advice", []),
        }


def _get_analyzer() -> AIAnalyzerBase:
    """Return analyzer based on AIO_AI_PROVIDER env (default: gemini)."""
    import os
    provider = os.getenv("AIO_AI_PROVIDER", "gemini").lower()
    if provider == "perplexity":
        return PerplexityAnalyzer()
    return GeminiAnalyzer()


# ═══════════════════════════════════════════════════════════════
# Step 2: Competitor Content Scraper — moved to app/services/web_scraper.py
# (imported as `_scrape_url` above; kept the same name so every call site
# below stays untouched).
# ═══════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════
# Main Pipeline
# ═══════════════════════════════════════════════════════════════

class AIOIntelligenceService:
    """Orchestrate the 4-step AIO Intelligence pipeline."""

    @staticmethod
    async def run_analysis(
        analysis_id: int,
        keyword: str,
        workspace_id: int,
        location_code: int = 2704,
        language_code: str = "vi",
        db=None,
    ) -> dict:
        """
        Full pipeline for one keyword.
        Expects GEOAnalysis record with status=running already exists in DB.
        """
        from app.models.geo_intelligence import GEOAnalysis, GEOCitation

        if db is None:
            from app.models.database import SessionLocal
            db = SessionLocal()
            _own_db = True
        else:
            _own_db = False

        try:
            analysis = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).first()
            if not analysis:
                return {"error": f"Analysis {analysis_id} not found"}

            # ─── Step 1: SERP data (DataForSEO → SerpAPI → Serper fallback) ─────
            logger.info("Step 1: SERP data for '%s'", keyword)
            serp_data = await _get_serp_data(keyword, location_code, language_code)

            # ValueSERP supplement — runs after ALL providers so every path benefits.
            # DataForSEO never returns AIO text; Serper has no AIO; SerpAPI may be expired.
            if not (serp_data.get("aio_text") or "").strip():
                from app.config import get_settings as _gs
                _settings = _gs()
                _vkey = getattr(_settings, "VALUESERP_API_KEY", None) or ""
                if _vkey:
                    try:
                        _vt = await _get_aio_text_via_valueserp(
                            keyword, location_code, language_code, _vkey
                        )
                        if _vt:
                            serp_data = dict(serp_data)
                            serp_data["aio_text"] = _vt
                            if not serp_data.get("has_ai_overview"):
                                serp_data["has_ai_overview"] = True
                                serp_data["serp_features"] = list(
                                    serp_data.get("serp_features") or []
                                ) + ["ai_overview"]
                            logger.info(
                                "ValueSERP AIO supplement for '%s': %d chars", keyword, len(_vt)
                            )
                    except Exception as _ve:
                        logger.warning("ValueSERP supplement failed for '%s': %s", keyword, _ve)

            has_aio = serp_data.get("has_ai_overview", False)
            references = serp_data.get("references", [])
            organic_results = serp_data.get("organic_results", [])
            serp_features = serp_data.get("serp_features", [])
            aio_text = serp_data.get("aio_text", "") or ""

            analysis.has_ai_overview = has_aio
            analysis.aio_text = aio_text[:5000]
            analysis.citation_count = len(references)
            analysis.serp_features = serp_features
            db.commit()

            # Determine source: AIO citations OR organic top-10 fallback
            if has_aio and references:
                source_mode = "aio"
                urls_to_scrape = references[:5]
            elif organic_results:
                source_mode = "organic"
                urls_to_scrape = organic_results[:10]
                logger.info(
                    "No AIO for '%s' — falling back to organic top %d",
                    keyword, len(urls_to_scrape),
                )
            else:
                # Truly no data — early exit with advice only
                no_provider = serp_data.get("_no_provider", False)
                analysis.status = "completed"
                if no_provider:
                    analysis.search_intent_analysis = (
                        "Chưa có API SERP nào được cấu hình. "
                        "Tool cần ít nhất một trong: DATAFORSEO_LOGIN/PASSWORD, SERPAPI_KEY, hoặc SERPER_API_KEY."
                    )
                    analysis.information_gap = (
                        "Thêm API key vào cấu hình để tool có thể lấy dữ liệu SERP từ Google."
                    )
                    analysis.actionable_advice = [
                        "Vào Coolify → Settings → thêm SERPAPI_KEY (free: serpapi.com) hoặc SERPER_API_KEY (free: serper.dev).",
                        "Hoặc thêm DATAFORSEO_LOGIN + DATAFORSEO_PASSWORD nếu có tài khoản DataForSEO.",
                        "Sau khi thêm key, redeploy và thử lại từ khóa này.",
                    ]
                else:
                    analysis.search_intent_analysis = (
                        "Google chưa có AI Overview và không có kết quả organic cho từ khóa này. "
                        "Có thể keyword quá mới, sai chính tả, hoặc quá ngắn."
                    )
                    analysis.information_gap = "Thử lại với keyword cụ thể hơn hoặc dạng câu hỏi."
                    analysis.actionable_advice = [
                        "Thử keyword dạng câu hỏi (vd: 'ai optimization là gì?') để dễ trigger AIO hơn.",
                        "Kiểm tra chính tả và thử các biến thể long-tail.",
                        "Đổi sang market US (EN) nếu keyword tiếng Anh.",
                    ]
                analysis.common_entities = []
                analysis.content_structure = "Không có dữ liệu để phân tích."
                analysis.completed_at = datetime.now(timezone.utc)
                db.commit()
                return _build_response(analysis, [])

            # ─── Step 2: Scrape competitor content ────────────────────
            logger.info("Step 2: Scraping %d URLs (mode=%s)", len(urls_to_scrape), source_mode)
            scrape_tasks = [_scrape_url(ref["url"]) for ref in urls_to_scrape]
            scraped_results = await asyncio.gather(*scrape_tasks, return_exceptions=True)

            citations = []
            for i, (ref, scraped) in enumerate(zip(urls_to_scrape, scraped_results)):
                if isinstance(scraped, Exception):
                    scraped = {
                        "url": ref["url"], "domain": ref.get("domain", ""),
                        "page_title": "", "content_text": "",
                        "headings": [], "has_tables": False, "has_lists": False,
                        "word_count": 0, "scrape_status": "failed",
                        "scrape_error": str(scraped)[:200],
                    }

                # Merge DataForSEO domain with scraped result
                scraped["domain"] = ref.get("domain", "") or scraped.get("domain", "")

                # Fallback: use SERP description when scraper returned no text (anti-bot wall)
                if not scraped.get("content_text") and ref.get("description"):
                    scraped["content_text"] = ref["description"]
                    scraped["word_count"] = len(ref["description"].split())

                citation = GEOCitation(
                    analysis_id=analysis_id,
                    workspace_id=workspace_id,
                    domain=scraped["domain"],
                    url=scraped["url"],
                    citation_position=i + 1,
                    page_title=scraped["page_title"],
                    content_text=scraped["content_text"],
                    headings=scraped["headings"],
                    has_tables=scraped["has_tables"],
                    has_lists=scraped["has_lists"],
                    word_count=scraped["word_count"],
                    scrape_status=scraped["scrape_status"],
                    scrape_error=scraped.get("scrape_error"),
                )
                db.add(citation)
                citations.append(scraped)

            # Update citation_count to reflect actual scraped count (not raw SERP references)
            analysis.citation_count = len(citations)
            db.commit()

            # ─── Step 3: Gemini Analysis ──────────────────────────────
            logger.info("Step 3: AI analysis for '%s' (mode=%s)", keyword, source_mode)
            usable = [c for c in citations if c.get("scrape_status") == "done" and c.get("content_text")]

            analyzer = _get_analyzer()
            try:
                ai_result = await analyzer.analyze(keyword, usable or citations, mode=source_mode)
            except Exception as e:
                logger.error("AI analysis failed: %s", e)
                ai_result = {
                    "search_intent_analysis": f"Lỗi phân tích AI: {e}",
                    "common_entities": [],
                    "content_structure": "Không thể phân tích.",
                    "information_gap": "Không thể phân tích.",
                    "actionable_advice": ["Thử lại sau khi kiểm tra API key."],
                }

            # ─── Step 4: Save results ─────────────────────────────────
            analysis.status = "completed"
            analysis.search_intent_analysis = ai_result.get("search_intent_analysis", "")
            analysis.common_entities = ai_result.get("common_entities", [])
            analysis.content_structure = ai_result.get("content_structure", "")
            analysis.information_gap = ai_result.get("information_gap", "")
            analysis.actionable_advice = ai_result.get("actionable_advice", [])
            analysis.ai_provider = "perplexity" if isinstance(analyzer, PerplexityAnalyzer) else "gemini"
            # Store source mode in serp_features list for transparency
            if source_mode == "organic" and "organic_fallback" not in (analysis.serp_features or []):
                analysis.serp_features = list(analysis.serp_features or []) + ["organic_fallback"]
            analysis.completed_at = datetime.now(timezone.utc)
            db.commit()

            logger.info("AIO analysis completed: keyword='%s', citations=%d", keyword, len(references))
            return _build_response(analysis, citations)

        except Exception as e:
            logger.error("AIO pipeline failed for '%s': %s", keyword, e, exc_info=True)
            if db:
                try:
                    analysis = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).first()
                    if analysis:
                        analysis.status = "failed"
                        analysis.error_message = str(e)[:500]
                        db.commit()
                except Exception:
                    pass
            raise
        finally:
            if _own_db:
                db.close()

    @staticmethod
    async def run_batch(
        keyword_list: list[str],
        workspace_id: int,
        location_code: int = 2704,
        language_code: str = "vi",
    ) -> list[dict]:
        """Analyze multiple keywords — creates GEOAnalysis records then runs pipeline."""
        from app.models.geo_intelligence import GEOAnalysis
        from app.models.database import SessionLocal

        db = SessionLocal()
        try:
            results = []
            for keyword in keyword_list:
                analysis = GEOAnalysis(
                    workspace_id=workspace_id,
                    keyword=keyword.strip(),
                    location_code=location_code,
                    language_code=language_code,
                    status="running",
                )
                db.add(analysis)
                db.commit()
                db.refresh(analysis)

                try:
                    result = await AIOIntelligenceService.run_analysis(
                        analysis.id, keyword.strip(), workspace_id,
                        location_code, language_code, db=db,
                    )
                    results.append(result)
                except Exception as e:
                    logger.error("Batch item failed '%s': %s", keyword, e)
                    results.append({"keyword": keyword, "error": str(e), "status": "failed"})

                # Small delay between keywords to respect rate limits
                await asyncio.sleep(1.5)

            return results
        finally:
            db.close()

    @staticmethod
    async def run_optimize_analysis(
        optimize_id: int,
        keyword: str,
        target_url: str,
        article_id: str,
        analysis_id: int,
        workspace_id: int,
    ) -> None:
        """Compare target article against AIO competitors — find gaps."""
        from app.models.geo_intelligence import GEOCitation, GEOOptimizeResult
        from app.models.database import SessionLocal

        db = SessionLocal()
        try:
            opt = db.query(GEOOptimizeResult).filter(GEOOptimizeResult.id == optimize_id).first()
            if not opt:
                return

            # Step 1: Get target content
            target_headings = []
            target_text = ""
            resolved_url = target_url or ""

            if article_id and not target_url:
                from app.models.article import Article
                article = db.query(Article).filter(
                    Article.id == article_id,
                    Article.workspace_id == workspace_id,
                ).first()
                if article:
                    resolved_url = article.wp_post_url or ""
                    if article.content_html:
                        soup = BeautifulSoup(article.content_html, "html.parser")
                        target_headings = [
                            {"tag": h.name, "text": h.get_text(strip=True)}
                            for h in soup.find_all(["h1", "h2", "h3", "h4"])
                        ][:30]
                        target_text = soup.get_text(separator="\n", strip=True)[:5000]

            if resolved_url and not target_text:
                scraped = await _scrape_url(resolved_url)
                target_headings = scraped.get("headings", [])
                target_text = scraped.get("content_text", "")

            # Step 2: Load competitor citations
            citations = (
                db.query(GEOCitation)
                .filter(
                    GEOCitation.analysis_id == analysis_id,
                    GEOCitation.scrape_status == "done",
                )
                .order_by(GEOCitation.citation_position)
                .limit(5)
                .all()
            )

            if not citations:
                opt.status = "failed"
                opt.error_message = "Không có dữ liệu đối thủ. Chạy GEO Tấn Công trước."
                db.commit()
                return

            # Step 3: Build prompts
            target_headings_str = "\n".join(
                f"  {'  ' * (['h1','h2','h3','h4'].index(h['tag']) if h['tag'] in ['h1','h2','h3','h4'] else 0)}{h['tag'].upper()}: {h['text']}"
                for h in target_headings[:20]
            )

            comp_sections = []
            for i, c in enumerate(citations, 1):
                h2s = [h["text"] for h in (c.headings or []) if h.get("tag") == "h2"]
                comp_sections.append(
                    f"=== Đối thủ {i}: {c.domain} ===\n"
                    f"H2s: {' | '.join(h2s[:10])}\n"
                    f"Nội dung: {(c.content_text or '')[:1000]}\n"
                )

            optimize_prompt = f"""Bạn là chuyên gia SEO phân tích gap giữa bài viết mục tiêu và các đối thủ được Google AI Overview ưu tiên.

KEYWORD: {keyword}

=== BÀI VIẾT CẦN TỐI ƯU ===
URL: {resolved_url or 'Từ Article Manager'}
Headings:
{target_headings_str or '(Không có heading)'}
Nội dung (preview): {target_text[:1500] or '(Chưa có nội dung)'}

=== ĐỐI THỦ ĐANG ĐƯỢC AIO CITE ===
{''.join(comp_sections)}

Phân tích gap và trả về JSON:
{{
  "missing_entities": ["entity 1", "entity 2"],
  "missing_h2_topics": ["topic H2 đối thủ có nhưng bài mình thiếu"],
  "schema_suggestions": ["Thêm FAQ schema", "Thêm HowTo schema"],
  "faq_suggestions": [
    {{"q": "Câu hỏi?", "a": "Câu trả lời gợi ý ngắn"}},
    {{"q": "Câu hỏi 2?", "a": "Câu trả lời gợi ý ngắn"}}
  ],
  "gap_checklist": [
    {{"topic": "Tên topic", "covered_by": ["domain1.com"], "missing": true, "priority": "high"}},
    {{"topic": "Topic 2", "covered_by": ["domain1.com", "domain2.com"], "missing": true, "priority": "medium"}}
  ],
  "improvement_plan": "Kế hoạch cải thiện 3-5 bước cụ thể..."
}}
CHỈ TRẢ VỀ JSON."""

            # Step 4: Gemini analysis
            from app.services.ai_defense_service import _call_gemini, _extract_json
            raw = await _call_gemini(optimize_prompt, json_mode=True, max_tokens=2048, module="aio_intelligence")  # entity/h2 gaps + improvement plan
            result = _extract_json(raw)

            opt.missing_entities = result.get("missing_entities", [])
            opt.missing_h2_topics = result.get("missing_h2_topics", [])
            opt.schema_suggestions = result.get("schema_suggestions", [])
            opt.faq_suggestions = result.get("faq_suggestions", [])
            opt.gap_checklist = result.get("gap_checklist", [])
            opt.improvement_plan = result.get("improvement_plan", "")
            opt.target_url = resolved_url
            opt.status = "completed"
            opt.completed_at = datetime.now(timezone.utc)
            db.commit()

        except Exception as e:
            logger.error("Optimize pipeline failed id=%d: %s", optimize_id, e, exc_info=True)
            try:
                opt = db.query(GEOOptimizeResult).filter(GEOOptimizeResult.id == optimize_id).first()
                if opt:
                    opt.status = "failed"
                    opt.error_message = str(e)[:500]
                    db.commit()
            except Exception:
                pass
        finally:
            db.close()


async def run_citation_signals(
    keyword: str,
    aio_text: str,
    citations,  # list of GEOCitation ORM objects
) -> list:
    """Gemini: per-citation explanation of WHY Google AIO chose each competitor."""
    from app.services.ai_defense_service import _call_gemini, _extract_json

    if not citations:
        return []

    citations_desc = ""
    for c in citations[:7]:
        h_list = c.headings or []
        headings_str = " | ".join(
            f"{h.get('tag','').upper()} {h.get('text','')}" for h in h_list[:10]
        )
        citations_desc += (
            f"\n---\n"
            f"Domain: {c.domain}\n"
            f"Tiêu đề trang: {c.page_title}\n"
            f"Số từ: {c.word_count} | Có bảng: {'Có' if c.has_tables else 'Không'} | Có danh sách: {'Có' if c.has_lists else 'Không'}\n"
            f"Headings: {headings_str or '(không có heading)'}\n"
        )

    prompt = f"""Từ khóa Google: "{keyword}"

Google AI Overview text (nội dung AIO hiển thị):
{aio_text or "(không có AIO text)"}

Các bài được Google AIO trích dẫn:
{citations_desc}

Nhiệm vụ: Với TỪNG domain ở trên, phân tích TẠI SAO Google chọn bài đó vào AI Overview.
- Nhận xét cụ thể dựa trên cấu trúc heading, format, độ dài, entity, loại content (FAQ/How-to/Definition/Comparison).
- Liệt kê 2-4 "key_signals" ngắn gọn (ví dụ: "Có FAQ section", "Định nghĩa rõ đầu bài", "List so sánh").
- Chấm aio_score 1-10 (10 = rất phù hợp với AIO).

Trả JSON array (không thêm markdown):
[{{"domain":"...","reason":"...","key_signals":["signal1","signal2"],"aio_score":8}}]"""

    try:
        raw = await _call_gemini(prompt, json_mode=True, max_tokens=1024, module="aio_intelligence")  # array domain/reason/signals, ~3-5 items
        logger.info("Citation signals raw Gemini response: %s", raw[:300])
        data = _extract_json(raw)
        if isinstance(data, list):
            return data
        # Gemini sometimes wraps list in a dict key
        if isinstance(data, dict):
            for key in ("signals", "citations", "results", "data", "items"):
                if isinstance(data.get(key), list):
                    return data[key]
        logger.warning("Citation signals: unexpected Gemini response type %s", type(data))
    except Exception as e:
        logger.error("Citation signals Gemini error: %s", e)
    return []


async def score_my_url(
    url: str,
    keyword: str,
    citations,  # list of GEOCitation ORM objects
) -> dict:
    """
    Scrape user's URL, compute AIO signals, compare vs competitor average.
    Returns score 0-100 + per-signal comparison + Gemini recommendations.
    """
    from app.services.ai_defense_service import _call_gemini, _extract_json

    # Scrape user's page
    scraped = await _scrape_url(url)

    my_headings = scraped.get("headings", [])
    my_h2s = [h["text"].lower() for h in my_headings if h.get("tag", "").lower() == "h2"]

    def _has_signal(h2s: list[str], signal: str) -> bool:
        checks = {
            "definition": lambda t: any(k in t for k in ["what is", "là gì", "definition", "overview"]),
            "howto": lambda t: any(k in t for k in ["how to", "cách", "step", "guide", "hướng dẫn"]),
            "faq": lambda t: any(k in t for k in ["faq", "frequently", "câu hỏi", "question"]),
        }
        fn = checks.get(signal)
        return fn and any(fn(t) for t in h2s)

    my_signals = {
        "has_definition": _has_signal(my_h2s, "definition"),
        "has_howto": _has_signal(my_h2s, "howto"),
        "has_faq": _has_signal(my_h2s, "faq"),
        "has_tables": scraped.get("has_tables", False),
        "has_lists": scraped.get("has_lists", False),
        "is_longform": scraped.get("word_count", 0) > 1500,
        "word_count": scraped.get("word_count", 0),
        "heading_count": len(my_headings),
    }

    # Competitor averages
    usable = [c for c in citations if c.word_count > 0 or (c.headings and len(c.headings) > 0)]
    n = len(usable) or 1

    def _comp_rate(attr: str) -> float:
        return sum(1 for c in usable if getattr(c, attr, False)) / n

    def _comp_h2_rate(signal: str) -> float:
        count = 0
        for c in usable:
            h2s = [h.get("text", "").lower() for h in (c.headings or []) if h.get("tag", "").lower() == "h2"]
            if _has_signal(h2s, signal):
                count += 1
        return count / n

    comp_avg = {
        "has_definition": _comp_h2_rate("definition"),
        "has_howto": _comp_h2_rate("howto"),
        "has_faq": _comp_h2_rate("faq"),
        "has_tables": _comp_rate("has_tables"),
        "has_lists": _comp_rate("has_lists"),
        "is_longform": sum(1 for c in usable if c.word_count > 1500) / n,
        "avg_word_count": sum(c.word_count for c in usable) / n,
        "avg_heading_count": sum(len(c.headings or []) for c in usable) / n,
    }

    # Score: each signal worth points
    weights = {
        "has_definition": 20, "has_howto": 15, "has_faq": 20,
        "has_tables": 10, "has_lists": 15, "is_longform": 20,
    }
    score = 0
    for sig, w in weights.items():
        if my_signals.get(sig):
            score += w

    # Gemini recommendations
    comp_desc = "\n".join(
        f"- {c.domain}: {c.word_count} từ, {len(c.headings or [])} headings, bảng={'có' if c.has_tables else 'không'}, list={'có' if c.has_lists else 'không'}"
        for c in usable[:5]
    )
    my_h_str = " | ".join(f"{h.get('tag','').upper()} {h.get('text','')}" for h in my_headings[:12])

    prompt = f"""Keyword: "{keyword}"
Bài của tôi ({url}):
- Số từ: {my_signals['word_count']} | Headings: {my_signals['heading_count']}
- Có bảng: {'Có' if my_signals['has_tables'] else 'Không'} | Có list: {'Có' if my_signals['has_lists'] else 'Không'}
- Có định nghĩa: {'Có' if my_signals['has_definition'] else 'Không'} | How-to: {'Có' if my_signals['has_howto'] else 'Không'} | FAQ: {'Có' if my_signals['has_faq'] else 'Không'}
- Cấu trúc heading: {my_h_str or '(không có)'}

Đối thủ đang được AIO cite:
{comp_desc}
Trung bình đối thủ: {comp_avg['avg_word_count']:.0f} từ, {comp_avg['avg_heading_count']:.0f} headings

Hãy đưa ra 3-5 hành động CỤ THỂ để bài tôi có cơ hội được Google AIO trích dẫn.
Mỗi hành động phải ghi rõ: việc cần làm, tại sao, và mức độ ưu tiên (high/medium/low).

Trả JSON: {{"actions":[{{"action":"...","why":"...","priority":"high"}}],"summary":"..."}}"""

    recommendations = {"actions": [], "summary": ""}
    try:
        raw = await _call_gemini(prompt, json_mode=True, max_tokens=1536, module="aio_intelligence")  # 3-5 actions + summary
        data = _extract_json(raw)
        if isinstance(data, dict):
            recommendations = data
    except Exception as e:
        logger.error("score_my_url Gemini error: %s", e)

    return {
        "url": url,
        "scrape_status": scraped.get("scrape_status", "failed"),
        "page_title": scraped.get("page_title", ""),
        "score": score,
        "my_signals": my_signals,
        "comp_avg": comp_avg,
        "recommendations": recommendations,
    }


async def aio_snippet_preview(
    url: str,
    keyword: str,
    aio_text: str,
) -> dict:
    """
    Scrape user's URL → Gemini generates a simulated AIO snippet
    showing how Google might cite this article, + confidence score.
    """
    from app.services.ai_defense_service import _call_gemini, _extract_json

    scraped = await _scrape_url(url)
    if scraped.get("scrape_status") != "done":
        return {"error": f"Không thể scrape URL: {scraped.get('scrape_error', 'Unknown error')}", "snippet": "", "confidence": 0}

    content_preview = (scraped.get("content_text") or "")[:3000]
    headings_str = " | ".join(
        f"{h.get('tag','').upper()} {h.get('text','')}"
        for h in (scraped.get("headings") or [])[:15]
    )

    prompt = f"""Bạn là Google AI Overview system.

Keyword người dùng search: "{keyword}"

Ví dụ AIO thực tế Google đang hiển thị cho keyword này:
{aio_text or "(chưa có AIO text mẫu)"}

Bài viết cần đánh giá ({url}):
Tiêu đề: {scraped.get('page_title', '')}
Số từ: {scraped.get('word_count', 0)}
Cấu trúc: {headings_str}

Nội dung bài (trích):
{content_preview}

Nhiệm vụ:
1. Tạo ra đoạn "AIO snippet" mô phỏng — đoạn text Google sẽ hiển thị nếu cite bài này (2-4 câu, tiếng Anh nếu keyword tiếng Anh, tiếng Việt nếu keyword tiếng Việt).
2. Chấm confidence_score 0-100: khả năng Google thực sự cite bài này.
3. Giải thích ngắn tại sao điểm đó.
4. Liệt kê 2-3 điểm mạnh của bài với AIO.
5. Liệt kê 2-3 điểm yếu cần cải thiện.

Trả JSON:
{{"snippet":"...","confidence_score":75,"score_reason":"...","strengths":["..."],"weaknesses":["..."]}}"""

    try:
        raw = await _call_gemini(prompt, json_mode=True, max_tokens=1024, module="aio_intelligence")  # snippet + score + 2-3 strengths/weaknesses
        data = _extract_json(raw)
        if isinstance(data, dict):
            return {
                "url": url,
                "page_title": scraped.get("page_title", ""),
                "word_count": scraped.get("word_count", 0),
                **data,
            }
    except Exception as e:
        logger.error("aio_snippet_preview Gemini error: %s", e)

    return {"error": "Gemini không trả về kết quả hợp lệ", "snippet": "", "confidence_score": 0}


def _build_response(analysis, citations: list[dict]) -> dict:
    return {
        "id": analysis.id,
        "keyword": analysis.keyword,
        "status": analysis.status,
        "has_ai_overview": analysis.has_ai_overview,
        "citation_count": analysis.citation_count,
        "citations": [
            {
                "position": c.get("citation_position", i + 1) if isinstance(c, dict) else i + 1,
                "domain": c.get("domain", "") if isinstance(c, dict) else "",
                "url": c.get("url", "") if isinstance(c, dict) else "",
                "page_title": c.get("page_title", "") if isinstance(c, dict) else "",
                "word_count": c.get("word_count", 0) if isinstance(c, dict) else 0,
                "has_tables": c.get("has_tables", False) if isinstance(c, dict) else False,
                "has_lists": c.get("has_lists", False) if isinstance(c, dict) else False,
                "headings": (c.get("headings", []) if isinstance(c, dict) else [])[:30],
                "scrape_status": c.get("scrape_status", "") if isinstance(c, dict) else "",
            }
            for i, c in enumerate(citations)
        ],
        "analysis": {
            "search_intent_analysis": analysis.search_intent_analysis or "",
            "common_entities": analysis.common_entities or [],
            "content_structure": analysis.content_structure or "",
            "information_gap": analysis.information_gap or "",
            "actionable_advice": analysis.actionable_advice or [],
            "ai_provider": analysis.ai_provider or "gemini",
        },
        "aio_text": analysis.aio_text or "",
        "error_message": analysis.error_message,
        "completed_at": analysis.completed_at.isoformat() if analysis.completed_at else None,
        "created_at": analysis.created_at.isoformat() if analysis.created_at else None,
    }
