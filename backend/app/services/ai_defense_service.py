"""
GenSeo AI — AI Overview Defense Service  ★  Module 11 v2.0
============================================================
11A: Impact Detector  |  11B: Citation Optimizer
11C: Zero-Click Strategy  |  11D: Entity Authority

v2.0: Real GSC data + Gemini AI integration
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Optional

import httpx

from app.services.web_scraper import block_private_targets
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
# Shared — Gemini Helper (reuse from keyword_intelligence)
# ═══════════════════════════════════════════════════════════════

async def _call_gemini(prompt: str, *, json_mode: bool = True, max_tokens: int = 2048, module: str = "ai_defense") -> str:
    """Call Gemini API and return text response.

    max_tokens: hard cap on output — mỗi call site tự chỉ định theo nhu cầu thực tế.
    Default 2048 thay vì GEMINI_MAX_OUTPUT_TOKENS (16,384) để tránh lãng phí.
    module: dùng để tiêm guardrail chính sách đã enforced (Slice 3) — mặc định
    "ai_defense" vì mọi call site trong file này thuộc module đó; aio_intelligence_service.py
    tái sử dụng hàm này và truyền module="aio_intelligence" riêng.
    """
    from app.config import get_settings
    settings = get_settings()
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY chưa được cấu hình trong .env")

    try:
        from app.services.policy_adapter_service import get_guardrails_block
        _gb = get_guardrails_block(module)
        if _gb:
            # json_mode prompts already end with a "return this JSON schema" instruction —
            # appending guidance text after it can push Gemini to add prose and break the
            # JSON parse, so re-anchor back to JSON-only output as the final instruction.
            _suffix = (
                "\n\n(Lưu ý: các chính sách trên chỉ để tham khảo khi phân tích — vẫn phải trả lời "
                "ĐÚNG định dạng JSON đã yêu cầu ở trên, không thêm giải thích nào khác ngoài JSON.)"
                if json_mode else ""
            )
            prompt = f"{prompt}\n\n{_gb}{_suffix}"
    except Exception:
        pass

    from app.infrastructure.circuit_breaker import CircuitBreaker, CircuitOpenError

    cb = CircuitBreaker.for_api("gemini")
    if not cb.can_execute():
        raise CircuitOpenError("gemini circuit is OPEN — no fallback configured")

    from google import genai
    from google.genai import types
    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(api_key, 45000)
    config_kwargs = {
        "temperature": settings.GEMINI_TEMPERATURE,
        # +1024 headroom so reasoning (thinking_budget) doesn't starve the answer
        "max_output_tokens": max_tokens + 1024,
    }
    if json_mode:
        config_kwargs["response_mime_type"] = "application/json"

    try:
        # AI Defense = diagnosis/strategy → keep a bounded thinking budget (quality)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=genai.types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=1024), **config_kwargs),
        )
    except Exception:
        cb.record_failure()
        raise
    cb.record_success()
    return response.text or ""


def _extract_json(text: str):
    """Extract JSON from Gemini response."""
    text = text.strip()
    if text.startswith(("{", "[")):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    # Try markdown code block
    m = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", text)
    if m:
        try:
            return json.loads(m.group(1).strip())
        except json.JSONDecodeError:
            pass
    # Find first { or [
    for sc, ec in [("{", "}"), ("[", "]")]:
        s = text.find(sc)
        if s != -1:
            e = text.rfind(ec)
            if e > s:
                try:
                    return json.loads(text[s:e + 1])
                except json.JSONDecodeError:
                    pass
    raise ValueError(f"Could not extract JSON: {text[:200]}")


# ═══════════════════════════════════════════════════════════════
# Shared — GSC Data Helper
# ═══════════════════════════════════════════════════════════════

async def _get_gsc_keywords(workspace_id: int, min_impressions: int = 50) -> list[dict]:
    """Fetch keywords from GSC with CTR comparison (current vs previous period)."""
    try:
        from app.integrations.gsc_client import get_search_analytics, load_credentials
        from app.models.workspace import Workspace
        from app.models.database import SessionLocal

        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws:
                raise ValueError(f"Workspace {workspace_id} không tồn tại.")
            site_url = ws.gsc_property or ws.site_url
            if not site_url:
                logger.warning("No site URL for workspace %d. Cannot fetch real GSC data.", workspace_id)
                raise ValueError("Không có `site_url` hoặc `gsc_property` cho workspace này.")

            creds = load_credentials(workspace_id)
            if not creds:
                logger.warning("GSC credentials not found: cannot fetch real data.")
                raise ValueError("Chưa kết nối Google Search Console. Vui lòng kết nối trong Module 15.")

            try:
                data = await get_search_analytics(site_url, days=28, row_limit=500, workspace_id=workspace_id)
                if "error" in data and "sufficient permission" in str(data["error"]):
                    # Fallback trigger below for sc-domain
                    raise ValueError(data["error"])
            except Exception as e:
                if "sufficient permission" in str(e).lower() and not site_url.startswith("sc-domain:"):
                    fallback_site = f"sc-domain:{site_url.replace('https://', '').replace('http://', '').rstrip('/')}"
                    logger.info(f"Fallback to {fallback_site}")
                    # Update DB with the sc-domain that works
                    ws.gsc_property = fallback_site
                    db.commit()
                    data = await get_search_analytics(fallback_site, days=28, row_limit=500, workspace_id=workspace_id)
                else:
                    raise e
                    
            if "error" in data:
                logger.warning("GSC error: %s. Cannot fetch real data.", data["error"])
                raise ValueError(f"Lỗi truy xuất GSC: {data['error']}")

            keywords = data.get("keywords", [])
            # Filter by min impressions
            filtered = [kw for kw in keywords if kw.get("impressions", 0) >= min_impressions]
            
            # If no keywords passed the filter, return empty
            if not filtered:
                raise ValueError(f"Không có từ khóa nào đạt ngưỡng min_impressions >= {min_impressions}.")
            return filtered
        finally:
            db.close()
    except Exception as e:
        logger.error("Failed to fetch GSC keywords: %s", e)
        # Check if it's a google API error
        error_msg = str(e)
        if "User does not have sufficient permission" in error_msg:
            import re
            m = re.search(r"site '([^']+)'", error_msg)
            site = m.group(1) if m else "site này"
            raise ValueError(
                f"Tài khoản Google kết nối không có quyền truy cập GSC property '{site}'.\n"
                f"Vui lòng vào Settings -> Workspaces để nhập đúng GSC Property (ví dụ: sc-domain:matbao.net)."
            )
        raise e


async def _get_workspace_site_url(workspace_id: int) -> Optional[str]:
    """Get the site URL for a workspace."""
    from app.models.workspace import Workspace
    from app.models.database import SessionLocal
    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if ws:
            return ws.site_url or ws.gsc_property
        return None
    finally:
        db.close()


# ═══════════════════════════════════════════════════════════════
# 11A — AI Overview Impact Detector
# ═══════════════════════════════════════════════════════════════

class AIOverviewImpactService:
    """Detect keywords losing traffic to AI Overviews via GSC CTR + Gemini analysis."""

    @staticmethod
    async def analyze_workspace(workspace_id: int, date_range_days: int, min_impressions: int, db) -> dict:
        """Analyze GSC data to find keywords impacted by AI Overviews."""
        from app.models.ai_defense import AIOverviewImpact

        logger.info("🔍 Analyzing AI Overview impact for workspace %d", workspace_id)

        # Step 1: Get real GSC keyword data — honest empty result if GSC isn't
        # connected or has no qualifying keywords, never fabricated data.
        from app.integrations.gsc_client import load_credentials
        has_credentials = load_credentials(workspace_id) is not None

        if not has_credentials:
            return {
                "total_keywords_analyzed": 0,
                "error": "Chưa kết nối Google Search Console — vào Settings → Workspaces để kết nối trước khi phân tích AI Overview Impact.",
                "top_impacted": [],
                "using_mock_data": False,
            }

        try:
            gsc_keywords = await _get_gsc_keywords(workspace_id, min_impressions)
        except Exception as e:
            logger.error("GSC fetch failed for workspace %d: %s", workspace_id, e)
            return {
                "total_keywords_analyzed": 0,
                "error": f"Lỗi khi lấy dữ liệu GSC: {str(e)}",
                "top_impacted": [],
                "using_mock_data": False,
            }

        if not gsc_keywords:
            return {
                "total_keywords_analyzed": 0,
                "error": f"Không có từ khóa nào đạt ngưỡng {min_impressions} impressions trong {date_range_days} ngày qua.",
                "top_impacted": [],
                "using_mock_data": False,
            }

        # Step 2: Identify keywords with significant CTR drops
        ctr_drop_keywords = []
        for kw in gsc_keywords:
            clicks = kw.get("clicks", 0)
            impressions = kw.get("impressions", 0)
            ctr = kw.get("ctr", 0)
            clicks_delta = kw.get("clicks_delta_pct", 0)
            position = kw.get("position", 0)
            position_delta = kw.get("position_delta", 0)

            # Calculate estimated previous CTR
            prev_clicks = clicks / (1 + clicks_delta / 100) if clicks_delta != 0 and clicks > 0 else clicks
            prev_ctr = ctr * (1 + abs(clicks_delta) / 100) if clicks_delta < 0 else ctr
            ctr_drop = ctr - prev_ctr if prev_ctr > 0 else 0

            if ctr_drop < -1.5 or clicks_delta < -15:
                ctr_drop_keywords.append({
                    "keyword": kw["keyword"],
                    "url": kw.get("url", ""),
                    "impressions": impressions,
                    "clicks": clicks,
                    "ctr": ctr,
                    "prev_ctr": round(prev_ctr, 1),
                    "ctr_drop": round(ctr_drop, 1),
                    "position": position,
                    "position_delta": position_delta,
                    "clicks_delta_pct": clicks_delta,
                })

        # Step 3: Check real AI Overview data using DataForSEO (with Gemini fallback)
        ai_overview_flags = {}
        if ctr_drop_keywords:
            kw_list = [k["keyword"] for k in ctr_drop_keywords[:30]]
            
            from app.services.dataforseo_service import dataforseo_service
            site_url = await _get_workspace_site_url(workspace_id) or ""
            domain = site_url.replace("https://", "").replace("http://", "").replace("sc-domain:", "").split("/")[0]

            if dataforseo_service._configured:
                logger.info("Using DataForSEO SERP API for real AI Overview detection")
                serp_data_map = await dataforseo_service.check_serp_ai_overview(kw_list)
                
                for kw in kw_list:
                    s_data = serp_data_map.get(kw, {})
                    has_aio = s_data.get("has_ai_overview", False)
                    aio_refs = s_data.get("references", [])
                    
                    is_brand_cited = False
                    if has_aio and domain:
                        is_brand_cited = any(domain in ref.get("domain", "") or domain in ref.get("url", "") for ref in aio_refs)
                        
                    ai_overview_flags[kw] = {
                        "has_ai_overview": has_aio,
                        "data_source": "dataforseo",
                        "ai_overview_references": aio_refs,
                        "is_brand_cited": is_brand_cited,
                        "ai_overview_source_count": len(aio_refs),
                    }
            else:
                logger.info("DataForSEO not configured. Fallback to Gemini estimation")
                try:
                    prompt = f"""Bạn là chuyên gia SEO phân tích Google SERP tại Việt Nam (2026).
    
    Dưới đây là danh sách keywords đang bị giảm CTR trên Google:
    {json.dumps(kw_list, ensure_ascii=False)}
    
    Với mỗi keyword, hãy đánh giá xem Google có hiển thị AI Overview (AI-generated answer) cho keyword đó trên SERP không.
    
    Trích xuất từ database và ước tính. Trả về JSON:
    {{
      "keywords": [
        {{"keyword": "...", "has_ai_overview": true/false, "confidence": 0.0-1.0, "reason": "Giải thích ngắn gọn"}}
      ]
    }}
    
    Lưu ý:
    - Informational keywords (là gì, cách, hướng dẫn) → rất có thể có AI Overview
    - Transactional keywords (mua, giá, dịch vụ) → ít khi có AI Overview
    CHỈ TRẢ VỀ JSON."""
                    raw = await _call_gemini(prompt, max_tokens=2048)  # 30 kw × ~60 tokens = ~1800
                    result = _extract_json(raw)
                    for item in result.get("keywords", []):
                        ai_overview_flags[item["keyword"]] = {
                            "has_ai_overview": item.get("has_ai_overview", False),
                            "data_source": "gemini_estimate",
                            "ai_overview_references": [],
                            "is_brand_cited": False,
                            "ai_overview_source_count": 0,
                            "confidence": item.get("confidence", 0.5),
                        }
                except Exception as e:
                    logger.warning("Gemini AI Overview detection failed: %s", e)

        # Step 4: Build results and save to DB
        # Clear old data
        db.query(AIOverviewImpact).filter(AIOverviewImpact.workspace_id == workspace_id).delete()
        db.flush()

        results = []
        total_lost = 0
        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}

        for kw in ctr_drop_keywords:
            ai_info = ai_overview_flags.get(kw["keyword"], {
                "has_ai_overview": False, "data_source": "gemini_estimate", 
                "ai_overview_references": [], "is_brand_cited": False, "ai_overview_source_count": 0
            })
            has_ai = ai_info["has_ai_overview"]

            traffic_lost = max(0, int(kw["impressions"] * abs(kw["ctr_drop"]) / 100))
            severity = _classify_severity(kw["ctr_drop"], traffic_lost, has_ai)
            total_lost += traffic_lost
            severity_counts[severity] += 1

            impact = AIOverviewImpact(
                workspace_id=workspace_id,
                keyword=kw["keyword"],
                url=kw["url"],
                impressions_current=kw["impressions"],
                clicks_current=kw["clicks"],
                ctr_current=kw["ctr"],
                ctr_previous=kw["prev_ctr"],
                ctr_drop_pct=kw["ctr_drop"],
                position_current=kw["position"],
                position_previous=kw["position"] - kw["position_delta"],
                has_ai_overview=has_ai,
                ai_overview_source_count=ai_info.get("ai_overview_source_count", 0),
                is_brand_cited=ai_info.get("is_brand_cited", False),
                ai_overview_references=ai_info.get("ai_overview_references", []),
                data_source=ai_info.get("data_source", "gemini_estimate"),
                traffic_lost_estimate=traffic_lost,
                revenue_impact_estimate=traffic_lost * 0.5, # $0.5 per click
                severity=severity
            )
            db.add(impact)
            results.append(impact)

        db.commit()

        # ── Telegram alert for critical AIO impact ──
        critical_count = severity_counts.get("critical", 0) + severity_counts.get("high", 0)
        if critical_count > 0:
            try:
                from app.services.telegram_service import send_from_workspace as _tg_send
                from app.models.workspace import Workspace as _WS
                ws = db.query(_WS).filter(_WS.id == workspace_id).first()
                if ws:
                    kw_with_aio = sum(1 for r in results if r.has_ai_overview)
                    msg = (
                        f"🛡️ <b>[AI Defense] {ws.name}</b>\n"
                        f"━━━━━━━━━━━━━━━━━━━━━━\n"
                        f"🔴 <b>{critical_count}</b> keyword bị AIO impact nghiêm trọng!\n\n"
                        f"📊 Từ khóa phân tích: {len(gsc_keywords)}\n"
                        f"⚠️ Có AI Overview: {kw_with_aio}\n"
                        f"📉 Traffic mất ước tính: {total_lost:,} clicks/tuần\n\n"
                        f"👉 Vào <b>AI Defense → Impact</b> để xem chi tiết & fix."
                    )
                    import asyncio as _asyncio
                    _asyncio.create_task(_tg_send(ws, msg))
            except Exception as _tg_err:
                logger.warning("AI Defense Telegram alert skipped: %s", _tg_err)

        return {
            "total_keywords_analyzed": len(gsc_keywords),
            "keywords_with_ctr_drop": len(ctr_drop_keywords),
            "keywords_with_ai_overview": sum(1 for r in results if r.has_ai_overview),
            "total_traffic_lost": total_lost,
            "total_revenue_impact": round(total_lost * 0.5, 2),
            "severity_breakdown": severity_counts,
            "using_mock_data": False,
        }


def _classify_severity(ctr_drop: float, traffic_lost: int, has_ai: bool) -> str:
    if has_ai and ctr_drop <= -5 and traffic_lost > 200:
        return "critical"
    if has_ai and ctr_drop <= -3:
        return "high"
    if ctr_drop <= -2:
        return "medium"
    return "low"


# ═══════════════════════════════════════════════════════════════
# 11B — AI Citation Optimizer
# ═══════════════════════════════════════════════════════════════

class CitationOptimizerService:
    """Optimize content to get cited in AI Overviews."""

    CHECKLIST = [
        {"check": "has_direct_answer", "label": "Direct answer trong 40-60 từ đầu", "weight": 10},
        {"check": "has_faq_schema", "label": "FAQ Schema markup", "weight": 9},
        {"check": "has_definition_box", "label": "Definition box (What is...?)", "weight": 8},
        {"check": "has_authoritative_sources", "label": "Cite nguồn uy tín (research/gov)", "weight": 7},
        {"check": "has_eeat_signals", "label": "E-E-A-T signals (author, credential)", "weight": 9},
        {"check": "has_table_data", "label": "Structured data/table format", "weight": 6},
        {"check": "has_list_format", "label": "Numbered/bulleted lists", "weight": 5},
        {"check": "has_recent_update", "label": "Updated trong 90 ngày", "weight": 7},
    ]

    @staticmethod
    async def analyze_url(workspace_id: int, url: str, keyword: str, db) -> dict:
        """Analyze a URL for AI citation readiness using real crawl + Gemini AI."""
        from app.models.ai_defense import CitationOptimization

        logger.info("📋 Analyzing citation readiness: %s", url)

        # Step 1: Crawl the URL
        html_content = ""
        page_title = ""
        try:
            async with httpx.AsyncClient(timeout=15.0, follow_redirects=True,
                                         event_hooks={"request": [block_private_targets]}) as client:
                resp = await client.get(url, headers={"User-Agent": "GenSeoBot/2.0"})
                if resp.status_code == 200:
                    html_content = resp.text
        except Exception as e:
            logger.warning("Failed to crawl %s: %s", url, e)

        # Step 2: Parse HTML for automated checks
        checks = {
            "has_direct_answer": False,
            "has_faq_schema": False,
            "has_definition_box": False,
            "has_authoritative_sources": False,
            "has_eeat_signals": False,
            "has_table_data": False,
            "has_list_format": False,
            "has_recent_update": False,
        }

        if html_content:
            soup = BeautifulSoup(html_content, "html.parser")
            page_title = soup.title.string if soup.title else ""
            text_content = soup.get_text(separator="\n", strip=True)

            # Check FAQ Schema
            scripts = soup.find_all("script", type="application/ld+json")
            for script in scripts:
                try:
                    ld = json.loads(script.string or "")
                    if isinstance(ld, dict):
                        if ld.get("@type") == "FAQPage" or "FAQPage" in str(ld.get("@type", "")):
                            checks["has_faq_schema"] = True
                    elif isinstance(ld, list):
                        for item in ld:
                            if isinstance(item, dict) and "FAQPage" in str(item.get("@type", "")):
                                checks["has_faq_schema"] = True
                except (json.JSONDecodeError, TypeError):
                    pass

            # Check definition box (H2/H3 with "là gì", "what is")
            headings = soup.find_all(["h2", "h3"])
            for h in headings:
                h_text = (h.get_text() or "").lower()
                if any(p in h_text for p in ["là gì", "what is", "định nghĩa", "khái niệm"]):
                    checks["has_definition_box"] = True
                    break

            # Check authoritative sources
            links = soup.find_all("a", href=True)
            auth_domains = [".gov", ".edu", ".org", "wikipedia.org", "scholar.google"]
            for link in links:
                href = link.get("href", "")
                if any(d in href for d in auth_domains):
                    checks["has_authoritative_sources"] = True
                    break

            # Check E-E-A-T signals
            author_patterns = ["author", "tác giả", "by ", "written by", "bởi"]
            for pattern in author_patterns:
                if pattern in text_content.lower()[:3000]:
                    checks["has_eeat_signals"] = True
                    break

            # Check tables
            if soup.find("table"):
                checks["has_table_data"] = True

            # Check lists
            if soup.find("ol") or soup.find("ul"):
                checks["has_list_format"] = True

            # Check direct answer (first 200 chars after first H1/H2)
            first_para = soup.find("p")
            if first_para:
                para_text = first_para.get_text(strip=True)
                word_count = len(para_text.split())
                if 20 <= word_count <= 80:
                    checks["has_direct_answer"] = True

            # Check recent update (meta, dateModified, etc.)
            for meta in soup.find_all("meta"):
                name = (meta.get("property") or meta.get("name") or "").lower()
                if "modified" in name or "updated" in name:
                    checks["has_recent_update"] = True
                    break
            if not checks["has_recent_update"]:
                for script in scripts:
                    try:
                        ld = json.loads(script.string or "")
                        if isinstance(ld, dict) and ld.get("dateModified"):
                            mod_date = ld["dateModified"][:10]
                            from datetime import datetime as dt
                            diff = (dt.now() - dt.strptime(mod_date, "%Y-%m-%d")).days
                            if diff <= 90:
                                checks["has_recent_update"] = True
                    except Exception:
                        pass

        # Step 3a: Get REAL cited domains from an actual AI Overview check for
        # this keyword — not a Gemini guess. (Gemini previously fabricated this
        # list by being asked to "estimate" it; that's the same fake-AI-mention-
        # data bug class as the July 2026 GEO Monitor/AI Defense incident, missed
        # here. If DataForSEO isn't configured or there's no AI Overview for this
        # keyword, this honestly stays empty rather than guessing.)
        cited_competitors: list[str] = []
        try:
            from app.services.dataforseo_service import dataforseo_service
            from urllib.parse import urlparse
            aio_data = await dataforseo_service.check_serp_ai_overview([keyword])
            serp_entry = aio_data.get(keyword) or {}
            if serp_entry.get("has_ai_overview") and not serp_entry.get("check_failed"):
                own_domain = urlparse(url).netloc.lower().replace("www.", "")
                cited_competitors = [
                    ref["domain"] for ref in serp_entry.get("references", [])
                    if ref.get("domain") and own_domain and own_domain not in ref["domain"].lower()
                ][:5]
        except Exception as e:
            logger.warning("Real AIO citation lookup failed for Citation Optimizer: %s", e)

        # Step 3b: Gemini for QUALITATIVE analysis only (likelihood + improvement
        # suggestions) — no longer asked to guess factual citation data.
        gemini_analysis = ""
        try:
            prompt = f"""Bạn là chuyên gia SEO về AI Overview Optimization.

URL: {url}
Keyword mục tiêu: {keyword}
Page title: {page_title}

Kết quả auto-check:
{json.dumps(checks, ensure_ascii=False, indent=2)}

NHIỆM VỤ:
1. Đánh giá content này có khả năng được AI Overview cite không? Tại sao?
2. Gợi ý 3 cải tiến cụ thể nhất để tăng citation readiness

Trả về JSON:
{{
  "likelihood_cited": "low/medium/high",
  "analysis": "Phân tích ngắn gọn 2-3 câu",
  "improvements": ["Cải tiến 1", "Cải tiến 2", "Cải tiến 3"]
}}
CHỈ TRẢ VỀ JSON."""
            raw = await _call_gemini(prompt, max_tokens=768)
            ai_result = _extract_json(raw)
            gemini_analysis = ai_result.get("analysis", "")
        except Exception as e:
            logger.warning("Gemini citation analysis failed: %s", e)

        # Step 4: Calculate score & save
        score = _calculate_readiness_score(checks)

        opt = CitationOptimization(
            workspace_id=workspace_id, url=url, keyword=keyword,
            page_title=page_title,
            citation_readiness_score=score,
            cited_competitors=cited_competitors,
            **checks,
        )
        db.add(opt)
        db.commit()
        db.refresh(opt)

        checklist = []
        for item in CitationOptimizerService.CHECKLIST:
            passed = checks.get(item["check"], False)
            fix_action = None if passed else _get_fix_action(item["check"])
            checklist.append({
                "check": item["check"], "label": item["label"],
                "passed": passed, "weight": item["weight"],
                "fix_action": fix_action,
            })

        return {
            "id": opt.id, "url": url, "keyword": keyword,
            "page_title": page_title,
            "citation_readiness_score": score,
            "checklist": checklist,
            "total_passed": sum(1 for c in checklist if c["passed"]),
            "total_checks": len(checklist),
            "priority_fixes": [c for c in checklist if not c["passed"] and c["weight"] >= 8],
            "gemini_analysis": gemini_analysis,
            "cited_competitors": cited_competitors,
        }

    @staticmethod
    async def auto_fix(optimization_id: int, fix_types: list[str], db) -> dict:
        """Apply auto-fixes to improve citation readiness."""
        from app.models.ai_defense import CitationOptimization
        opt = db.query(CitationOptimization).filter(CitationOptimization.id == optimization_id).first()
        if not opt:
            return {"error": "Optimization not found"}

        fixes_applied = []
        for fix_type in fix_types:
            if fix_type == "faq_schema":
                fixes_applied.append({
                    "type": "faq_schema",
                    "action": "Inject FAQPage schema via WordPress API",
                    "status": "ready",
                })
                opt.has_faq_schema = True
            elif fix_type == "definition_box":
                fixes_applied.append({
                    "type": "definition_box",
                    "action": f"Add 'What is {opt.keyword}?' H2 with 50-word answer",
                    "status": "ready",
                })
                opt.has_definition_box = True

        opt.auto_fix_applied = True
        opt.fix_details = fixes_applied
        opt.citation_readiness_score = _calculate_readiness_score({
            "has_direct_answer": opt.has_direct_answer,
            "has_faq_schema": opt.has_faq_schema,
            "has_definition_box": opt.has_definition_box,
            "has_authoritative_sources": opt.has_authoritative_sources,
            "has_eeat_signals": opt.has_eeat_signals,
            "has_table_data": opt.has_table_data,
            "has_list_format": opt.has_list_format,
            "has_recent_update": opt.has_recent_update,
        })
        db.commit()

        return {
            "optimization_id": opt.id,
            "fixes_applied": fixes_applied,
            "new_score": opt.citation_readiness_score,
        }


def _calculate_readiness_score(checks: dict) -> float:
    weights = {
        "has_direct_answer": 10, "has_faq_schema": 9, "has_definition_box": 8,
        "has_authoritative_sources": 7, "has_eeat_signals": 9, "has_table_data": 6,
        "has_list_format": 5, "has_recent_update": 7,
    }
    total_weight = sum(weights.values())
    earned = sum(weights[k] for k, v in checks.items() if v and k in weights)
    return round(earned / total_weight * 100, 1)


def _get_fix_action(check: str) -> str:
    actions = {
        "has_direct_answer": "Thêm paragraph 40-60 từ trả lời trực tiếp câu hỏi vào đầu bài",
        "has_faq_schema": "⚡ Auto-fix: Inject FAQPage schema từ H2/H3 Q&A trong bài",
        "has_definition_box": "⚡ Auto-fix: Thêm H2 'Xxx là gì?' + answer 50 từ",
        "has_authoritative_sources": "Thêm link tham khảo đến nguồn .gov, .edu, research paper",
        "has_eeat_signals": "Thêm Author bio, credentials, first-hand experience",
        "has_table_data": "Chuyển comparison/data sang dạng bảng HTML",
        "has_list_format": "Tổ chức nội dung dạng numbered/bulleted list",
        "has_recent_update": "Cập nhật bài với data/info mới nhất 2026",
    }
    return actions.get(check, "")


# ═══════════════════════════════════════════════════════════════
# 11C — Zero-Click Strategy Builder
# ═══════════════════════════════════════════════════════════════

class ZeroClickStrategyService:
    """Classify keywords by zero-click risk using GSC data + Gemini AI."""

    @staticmethod
    async def analyze_keywords(workspace_id: int, keywords: list[str], db) -> dict:
        """Analyze keywords for zero-click risk using real data + AI."""
        from app.models.ai_defense import ZeroClickKeyword

        logger.info("🎯 Analyzing zero-click risk for workspace %d", workspace_id)

        # Step 1: Get real GSC keywords if none provided — honest empty result
        # if GSC isn't connected or has no qualifying keywords, never fabricated.
        if not keywords:
            from app.integrations.gsc_client import load_credentials
            has_credentials = load_credentials(workspace_id) is not None

            if not has_credentials:
                return {
                    "total_analyzed": 0,
                    "error": "Chưa kết nối Google Search Console — vào Settings → Workspaces để kết nối trước khi phân tích Zero-Click Risk.",
                    "strategy": [],
                }
            try:
                gsc_keywords = await _get_gsc_keywords(workspace_id, min_impressions=100)
                keywords = [kw["keyword"] for kw in gsc_keywords[:25]]
            except Exception as e:
                logger.error("GSC fetch failed for workspace %d: %s", workspace_id, e)
                return {"total_analyzed": 0, "error": f"Lỗi lấy dữ liệu GSC: {str(e)}", "strategy": []}

        if not keywords:
            return {"total_analyzed": 0, "error": "Không có keywords.", "strategy": []}

        # Step 2: Extract real SERP features via DataForSEO
        from app.services.dataforseo_service import dataforseo_service
        use_dataforseo = dataforseo_service._configured
        serp_data_map = {}
        if use_dataforseo:
            logger.info("Using DataForSEO for real SERP features for %d keywords", len(keywords))
            # Get actual SERP data
            serp_data_map = await dataforseo_service.check_serp_ai_overview(keywords)

        # Prepare context for Gemini
        # real_serp_features = NGUỒN SỰ THẬT duy nhất cho 4 cờ SERP feature.
        # Gemini được cho xem các giá trị này nhưng KHÔNG bao giờ được ghi đè chúng
        # (xem Step 3 bên dưới) — nó chỉ ước tính volume/CTR/risk/action/score.
        enriched_keywords = []
        real_serp_features: dict[str, dict] = {}
        for kw in keywords:
            s_data = serp_data_map.get(kw, {})
            features = s_data.get("serp_features", [])
            has_aio = s_data.get("has_ai_overview", False)
            # Chỉ coi là "đo thật" khi DataForSEO có cấu hình VÀ task cho đúng keyword
            # đó thực sự trả kết quả (check_failed = task lỗi/rate-limit, không phải
            # phép đo "không có AI Overview").
            measured = bool(use_dataforseo and s_data and not s_data.get("check_failed"))
            real_serp_features[kw] = {
                "has_ai_overview": has_aio,
                "has_featured_snippet": "featured_snippet" in features,
                "has_knowledge_panel": "knowledge_graph" in features,
                "has_paa": "people_also_ask" in features or "related_searches" in features,
                "measured": measured,
            }
            enriched_keywords.append({
                "keyword": kw,
                "has_ai_overview": real_serp_features[kw]["has_ai_overview"],
                "has_featured_snippet": real_serp_features[kw]["has_featured_snippet"],
                "has_knowledge_panel": real_serp_features[kw]["has_knowledge_panel"],
                "has_paa": real_serp_features[kw]["has_paa"],
                "data_source": "dataforseo" if measured else "gemini_estimate",
            })

        # Step 3: Use Gemini to analyze zero-click risk
        try:
            prompt = f"""Bạn là chuyên gia SEO phân tích Zero-Click Search tại Việt Nam (2026).

KEYWORDS CẦN PHÂN TÍCH (đã có kết quả SERP thực tế):
{json.dumps(enriched_keywords, ensure_ascii=False)}

Với mỗi keyword, dựa vào SERP features đã có sẵn, hãy phân tích:
1. search_volume: ước tính search volume tại VN
2. intent: "informational", "navigational", "commercial", "transactional"
3. zero_click_risk: "extreme" (AI/Features chiếm >90% click) / "high" (50-90%) / "medium" (30-50%) / "low" (<30%)
   - Quy tắc chung: Nếu có ai_overview + featured_snippet -> risk rất cao.
4. estimated_ctr: ước tính CTR chuẩn hữu cơ có thể đạt được (0-30%)
5. recommended_action: "boost" / "keep" / "pivot" / "deprioritize"
6. pivot_suggestion: nếu action = "pivot", gợi ý keyword thay thế (null nếu không pivot)
7. opportunity_score: 0-100, cơ hội đem lại traffic thực

Trả về JSON (GIỮ NGUYÊN trạng thái has_ai_overview, has_featured_snippet... từ input):
{{
  "keywords": [
    {{
      "keyword": "...",
      "search_volume": 5000,
      "intent": "informational",
      "has_ai_overview": true,
      "has_featured_snippet": false,
      "has_knowledge_panel": false,
      "has_paa": true,
      "zero_click_risk": "high",
      "estimated_ctr": 5.0,
      "recommended_action": "pivot",
      "pivot_suggestion": "keyword thay thế",
      "opportunity_score": 35,
      "data_source": "dataforseo"
    }}
  ]
}}
CHỈ TRẢ VỀ JSON."""

            raw = await _call_gemini(prompt, max_tokens=3072)  # mỗi kw ~100 tokens, tối đa 30 kw = 3000
            ai_result = _extract_json(raw)
            ai_keywords = {item["keyword"]: item for item in ai_result.get("keywords", [])}
        except Exception as e:
            logger.error("Gemini zero-click analysis failed: %s", e)
            ai_keywords = {}

        # Step 3: Build results and save
        # Clear old data
        db.query(ZeroClickKeyword).filter(ZeroClickKeyword.workspace_id == workspace_id).delete()
        db.flush()

        results = []
        risk_counts = {"extreme": 0, "high": 0, "medium": 0, "low": 0}

        for kw_text in keywords:
            # `data` CHỈ chứa phần Gemini được quyền tạo ra (ước tính).
            # 4 cờ SERP feature không còn đọc từ đây nữa.
            ai_data = ai_keywords.get(kw_text)
            # ai_estimated=False ⇒ Gemini KHÔNG có ước tính cho keyword này
            # (call lỗi/hết quota ở Step 3, hoặc JSON trả về thiếu keyword) →
            # 5 số bên dưới là HẰNG SỐ mặc định, không phải ước tính của AI.
            # data_source không nói lên điều này (nó chỉ nói về 4 cờ SERP), nên
            # cần cờ tự khai riêng — cùng kiểu với BacklinkEntry.ai_scored.
            ai_estimated = ai_data is not None
            data = ai_data if ai_data is not None else {
                "search_volume": 1000, "intent": "informational",
                "zero_click_risk": "medium", "estimated_ctr": 8.0,
                "recommended_action": "keep", "pivot_suggestion": None,
                "opportunity_score": 50,
            }
            if not ai_estimated:
                logger.warning(
                    "Zero-click: không có ước tính Gemini cho '%s' — ghi giá trị mặc định, ai_estimated=False",
                    kw_text,
                )

            # ── SERP features: đọc từ dữ liệu THẬT đã fetch, KHÔNG từ JSON Gemini ──
            # Prompt có yêu cầu Gemini "GIỮ NGUYÊN" 4 cờ này, nhưng không gì ép được
            # nó giữ lời; một lần hallucinate lật cờ là ghi đè phép đo thật vĩnh viễn.
            serp = real_serp_features.get(kw_text, {})
            has_ai_overview = serp.get("has_ai_overview", False)
            has_featured_snippet = serp.get("has_featured_snippet", False)
            has_knowledge_panel = serp.get("has_knowledge_panel", False)
            has_paa = serp.get("has_paa", False)
            serp_measured = serp.get("measured", False)

            # Ghi log khi Gemini echo sai so với dữ liệu thật — trước đây lỗi này
            # im lặng hoàn toàn vì không có gì đối chiếu.
            if serp_measured and kw_text in ai_keywords:
                echoed = ai_keywords[kw_text]
                drifted = [
                    name for name, real_val in (
                        ("has_ai_overview", has_ai_overview),
                        ("has_featured_snippet", has_featured_snippet),
                        ("has_knowledge_panel", has_knowledge_panel),
                        ("has_paa", has_paa),
                    )
                    if name in echoed and bool(echoed.get(name)) != real_val
                ]
                if drifted:
                    logger.warning(
                        "Gemini echo lệch dữ liệu SERP thật cho '%s' (%s) — dùng giá trị DataForSEO",
                        kw_text, ", ".join(drifted),
                    )

            # data_source suy từ phép đo thật của chính keyword này, không lấy từ
            # JSON Gemini (Gemini vẫn có thể echo "dataforseo" kể cả khi không có API).
            # LƯU Ý: nhãn này hiện chỉ đúng cho 4 cờ SERP; search_volume / estimated_ctr /
            # zero_click_risk / recommended_action / opportunity_score LUÔN là ước tính Gemini.
            data_source = "dataforseo" if serp_measured else "gemini_estimate"

            # str(... or "medium"): Gemini có thể trả zero_click_risk = null →
            # risk_counts sẽ mọc thêm key None và UI nhận risk rỗng.
            risk = str(data.get("zero_click_risk") or "medium")
            risk_counts[risk] = risk_counts.get(risk, 0) + 1

            zck = ZeroClickKeyword(
                workspace_id=workspace_id, keyword=kw_text,
                search_volume=data.get("search_volume", 0),
                intent_type=data.get("intent", "informational"),
                has_ai_overview=has_ai_overview,
                has_featured_snippet=has_featured_snippet,
                has_knowledge_panel=has_knowledge_panel,
                has_paa=has_paa,
                zero_click_risk=risk,
                estimated_ctr=data.get("estimated_ctr", 0),
                recommended_action=data.get("recommended_action", "keep"),
                pivot_suggestion=data.get("pivot_suggestion"),
                opportunity_score=data.get("opportunity_score", 50),
                data_source=data_source,
                ai_estimated=ai_estimated,
            )
            db.add(zck)

            results.append({
                "keyword": kw_text,
                "search_volume": data.get("search_volume", 0),
                "intent_type": data.get("intent", "informational"),
                "has_ai_overview": has_ai_overview,
                "has_featured_snippet": has_featured_snippet,
                "has_knowledge_panel": has_knowledge_panel,
                "has_paa": has_paa,
                "zero_click_risk": risk,
                "estimated_ctr": data.get("estimated_ctr", 0),
                "recommended_action": data.get("recommended_action", "keep"),
                "pivot_suggestion": data.get("pivot_suggestion"),
                "opportunity_score": data.get("opportunity_score", 50),
                "data_source": data_source,
                "ai_estimated": ai_estimated,
            })

        db.commit()

        # Cluster recommendations
        clusters = [
            {"cluster": "BOOST 🚀 — Transactional",
             "action": "Đẩy mạnh budget",
             "reason": "AI Overview hiếm khi xuất hiện cho intent mua hàng",
             "keywords": [r["keyword"] for r in results if r["recommended_action"] == "boost"]},
            {"cluster": "PIVOT 🔄 — Chuyển intent",
             "action": "Sửa nội dung chuyển intent",
             "reason": "Có thể rescue bằng cách chuyển informational → commercial",
             "keywords": [r["keyword"] for r in results if r["recommended_action"] == "pivot"]},
            {"cluster": "DEPRIORITIZE ⬇️ — AI-Heavy",
             "action": "Giảm budget, chuyển sang transactional",
             "reason": "AI chiếm >80% click, ROI thấp cho SEO",
             "keywords": [r["keyword"] for r in results if r["recommended_action"] == "deprioritize"]},
        ]

        return {
            "total_analyzed": len(results),
            "risk_extreme": risk_counts.get("extreme", 0),
            "risk_high": risk_counts.get("high", 0),
            "risk_medium": risk_counts.get("medium", 0),
            "risk_low": risk_counts.get("low", 0),
            "avg_estimated_ctr": round(sum(r["estimated_ctr"] for r in results) / len(results), 1) if results else 0,
            "recommended_pivots": sum(1 for r in results if r["recommended_action"] in ("pivot", "deprioritize")),
            "using_mock_data": False,
            "strategy": sorted(results, key=lambda x: x["opportunity_score"], reverse=True),
            "cluster_recommendations": clusters,
        }


# ═══════════════════════════════════════════════════════════════
# 11D — Entity & Brand Authority Builder
# ═══════════════════════════════════════════════════════════════

class EntityAuthorityService:
    """Track and build brand authority across AI platforms using Gemini."""

    @staticmethod
    async def check_entity(entity_id: int, platforms: list[str], db) -> dict:
        """Check entity mentions across AI platforms using Gemini."""
        from app.models.ai_defense import EntityAuthority

        entity = db.query(EntityAuthority).filter(EntityAuthority.id == entity_id).first()
        if not entity:
            return {"error": "Entity not found"}

        logger.info("🏛️ Checking entity authority: %s", entity.entity_name)

        # Step 1: Check website for authority signals
        site_url = await _get_workspace_site_url(entity.workspace_id)
        website_checks = {
            "has_about_page": False,
            "has_author_bios": False,
            "has_org_schema": False,
            "has_person_schema": False,
        }

        if site_url:
            try:
                from app.services.web_scraper import block_private_targets
                async with httpx.AsyncClient(
                    timeout=10.0, follow_redirects=True,
                    event_hooks={"request": [block_private_targets]},
                ) as client:
                    # Check about page
                    for about_path in ["/about", "/about-us", "/gioi-thieu", "/ve-chung-toi"]:
                        try:
                            resp = await client.get(f"{site_url.rstrip('/')}{about_path}", headers={"User-Agent": "GenSeoBot/2.0"})
                            if resp.status_code == 200:
                                website_checks["has_about_page"] = True
                                break
                        except Exception:
                            pass

                    # Check homepage for schema
                    resp = await client.get(site_url, headers={"User-Agent": "GenSeoBot/2.0"})
                    if resp.status_code == 200:
                        soup = BeautifulSoup(resp.text, "html.parser")
                        for script in soup.find_all("script", type="application/ld+json"):
                            try:
                                ld = json.loads(script.string or "")
                                ld_str = json.dumps(ld)
                                if "Organization" in ld_str:
                                    website_checks["has_org_schema"] = True
                                if "Person" in ld_str:
                                    website_checks["has_person_schema"] = True
                                if "author" in ld_str.lower():
                                    website_checks["has_author_bios"] = True
                            except Exception:
                                pass
            except Exception as e:
                logger.warning("Website check failed for entity %s: %s", entity.entity_name, e)

        # Step 2: Real per-provider mention check (OpenAI/Gemini/Perplexity/Google
        # AI Overview) — reuses ai_visibility_service's real provider-check
        # plumbing (actual chat-completion calls + real SERP data), NOT a Gemini
        # "estimate" prompt. This used to ask Gemini to guess these numbers,
        # which is fabricated data presented as measured — now they're real.
        import asyncio as _asyncio
        from app.services.ai_visibility_service import ai_visibility_service
        try:
            vis_result = await _asyncio.wait_for(
                ai_visibility_service.check_entity_mentions(
                    entity.entity_name, domain=site_url, entity_type=entity.entity_type,
                ),
                timeout=90.0,
            )
        except Exception as e:
            logger.warning("Real entity mention check failed for '%s': %s", entity.entity_name, e)
            vis_result = {
                "mentions": {"gemini": 0, "chatgpt": 0, "perplexity": 0, "ai_overview": 0},
                "has_wikipedia_entry": False, "has_knowledge_panel": False, "results": [],
            }

        mentions = vis_result.get("mentions", {"gemini": 0, "chatgpt": 0, "perplexity": 0, "ai_overview": 0})

        # Sentiment + recommendations — Gemini reasoning OVER the real snippets
        # just collected above. This is interpretive/advisory only (same pattern
        # used correctly elsewhere, e.g. aio_intelligence_service.py's
        # GeminiAnalyzer) — the mention numbers themselves are real, not guessed.
        mentioned_snippets = [
            r.get("snippet", "") for r in vis_result.get("results", [])
            if r.get("is_mentioned") and r.get("snippet")
        ]
        ai_result = {"sentiment": "neutral", "recommendations": []}
        try:
            if mentioned_snippets:
                prompt = f"""Bạn là chuyên gia phân tích thương hiệu trên các nền tảng AI.

Entity: {entity.entity_name}
Loại: {entity.entity_type}
Website: {site_url or "N/A"}

Dưới đây là các đoạn trích THỰC TẾ từ phản hồi AI (ChatGPT/Gemini/Perplexity) có nhắc tới "{entity.entity_name}":
{json.dumps(mentioned_snippets[:10], ensure_ascii=False)}

NHIỆM VỤ:
1. Đánh giá sentiment tổng thể dựa trên các đoạn trích thực tế ở trên
2. Gợi ý hành động cải thiện authority

Trả về JSON:
{{
  "sentiment": "positive/neutral/negative",
  "recommendations": [
    {{"action": "Hành động", "priority": "critical/high/medium", "impact": "+XX authority"}}
  ]
}}
CHỈ TRẢ VỀ JSON."""
                raw = await _call_gemini(prompt, max_tokens=768)  # sentiment + 3 recommendations
                ai_result = _extract_json(raw)
        except Exception as e:
            logger.warning("Gemini sentiment/recommendation analysis failed: %s", e)

        # Step 3: Update entity
        entity.gemini_mentions = mentions.get("gemini", 0)
        entity.chatgpt_mentions = mentions.get("chatgpt", 0)
        entity.perplexity_mentions = mentions.get("perplexity", 0)
        entity.ai_overview_mentions = mentions.get("ai_overview", 0)
        entity.total_mentions = sum(mentions.values())
        entity.mention_sentiment = ai_result.get("sentiment", "neutral")

        entity.has_about_page = website_checks["has_about_page"]
        entity.has_author_bios = website_checks["has_author_bios"]
        entity.has_org_schema = website_checks["has_org_schema"]
        entity.has_person_schema = website_checks["has_person_schema"]
        entity.has_wikipedia_entry = vis_result.get("has_wikipedia_entry", False)
        entity.has_knowledge_panel = vis_result.get("has_knowledge_panel", False)

        # Calculate authority score
        signals = [
            (entity.has_about_page, 15),
            (entity.has_author_bios, 15),
            (entity.has_org_schema, 10),
            (entity.has_person_schema, 5),
            (entity.has_wikipedia_entry, 25),
            (entity.has_knowledge_panel, 20),
            (entity.total_mentions > 10, 10),
        ]
        entity.authority_score = sum(w for v, w in signals if v)

        # Recommendations
        recs = ai_result.get("recommendations", [])
        if not recs:
            if not entity.has_org_schema:
                recs.append({"action": "⚡ Auto-inject Organization schema JSON-LD", "priority": "critical", "impact": "+10 authority"})
            if not entity.has_author_bios:
                recs.append({"action": "Thêm Author bio cho mọi bài viết", "priority": "high", "impact": "+15 authority"})
            if not entity.has_knowledge_panel:
                recs.append({"action": "Claim Google Knowledge Panel", "priority": "high", "impact": "+20 authority"})
            if not entity.has_wikipedia_entry:
                recs.append({"action": "Xây dựng Wikipedia/Wikidata entry", "priority": "medium", "impact": "+25 authority"})

        entity.recommendations = recs
        entity.last_checked_at = datetime.now(timezone.utc)
        db.commit()

        return {
            "entity_id": entity.id,
            "entity_name": entity.entity_name,
            "authority_score": entity.authority_score,
            "mentions": {
                "gemini": entity.gemini_mentions,
                "chatgpt": entity.chatgpt_mentions,
                "perplexity": entity.perplexity_mentions,
                "ai_overview": entity.ai_overview_mentions,
                "total": entity.total_mentions,
            },
            "sentiment": entity.mention_sentiment,
            "signals": {
                "about_page": entity.has_about_page,
                "author_bios": entity.has_author_bios,
                "org_schema": entity.has_org_schema,
                "wikipedia": entity.has_wikipedia_entry,
                "knowledge_panel": entity.has_knowledge_panel,
            },
            "recommendations": recs,
            # Provenance — mentions above come from real per-provider API calls
            # in ai_visibility_service (stamped `real_call_verified` centrally
            # in _check_all_providers), never a Gemini "estimate". Surfaced so a
            # contract test can assert this without inspecting internals.
            "provenance": vis_result.get("provenance", {"real_call_verified": False, "providers_called": []}),
        }

    @staticmethod
    def generate_entity_schema(entity_id: int, db) -> str:
        """Generate Organization/Person JSON-LD schema."""
        from app.models.ai_defense import EntityAuthority
        entity = db.query(EntityAuthority).filter(EntityAuthority.id == entity_id).first()
        if not entity:
            return "{}"

        if entity.entity_type == "Person":
            schema = {
                "@context": "https://schema.org",
                "@type": "Person",
                "name": entity.entity_name,
                "jobTitle": "Founder & CEO",
                "knowsAbout": ["SEO", "Digital Marketing", "Web Development"],
                "sameAs": [],
            }
        else:
            schema = {
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": entity.entity_name,
                "description": f"{entity.entity_name} — Chuyên gia trong lĩnh vực công nghệ và SEO",
                "foundingDate": "2020",
                "numberOfEmployees": {"@type": "QuantitativeValue", "value": 50},
                "sameAs": [],
                "knowsAbout": ["SEO", "Web Development", "Cloud Hosting"],
            }

        jsonld = json.dumps(schema, ensure_ascii=False, indent=2)
        entity.generated_schema = jsonld
        db.commit()
        return jsonld
