"""
GenSeo AI — Keyword Intelligence Service  ★  Module 5 v4.0
=============================================================
AI-powered keyword clustering, pillar/supporting content
assignment, content gap analysis, and internal link mapping.
Uses Gemini for semantic analysis and clustering.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from typing import Any, Optional

from app.config import get_settings
from app.schemas.keyword import (
    ArticleStatus,
    ContentGapItem,
    ContentGapRequest,
    ContentGapResponse,
    ContentType,
    InternalLinkMapRequest,
    InternalLinkMapResponse,
    InternalLinkSuggestion,
    KeywordClusterRequest,
    KeywordClusterResponse,
    KeywordItem,
    SupportingContent,
    TopicCluster,
)

from google.genai import types

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  Gemini Helper
# ══════════════════════════════════════════════════════════════════════

_CALL_GEMINI_TIMEOUT_SECONDS = 50

async def _call_gemini(prompt: str, *, max_tokens: int | None = None) -> str:
    """Call Gemini API and return text response.

    Args:
        prompt: The prompt to send.
        max_tokens: Override max_output_tokens (default: use config value).
    """
    settings = get_settings()
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY chưa được cấu hình trong .env")

    try:
        from google import genai

        # Use the async client (.aio) — the sync client.models.generate_content
        # used here previously blocked the whole asyncio event loop for the
        # entire Gemini round-trip since this coroutine was never actually
        # awaiting non-blocking I/O. http_options timeout is a hard backstop
        # in case Gemini hangs; asyncio.wait_for is a second one in case the
        # SDK's own timeout doesn't fire for some reason.
        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(api_key, _CALL_GEMINI_TIMEOUT_SECONDS * 1000)
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                    temperature=settings.GEMINI_TEMPERATURE,
                    max_output_tokens=max_tokens or settings.GEMINI_MAX_OUTPUT_TOKENS,
                    response_mime_type="application/json",
                ),
            ),
            timeout=_CALL_GEMINI_TIMEOUT_SECONDS,
        )
        return response.text or ""
    except asyncio.TimeoutError:
        logger.error("Gemini API call timed out after %ss", _CALL_GEMINI_TIMEOUT_SECONDS)
        raise
    except Exception as e:
        logger.error("Gemini API call failed: %s", e)
        raise


def _repair_truncated_json(text: str) -> str:
    """Attempt to repair truncated JSON by closing unclosed brackets/braces."""
    # Count unclosed brackets
    stack: list[str] = []
    in_string = False
    escape_next = False

    for ch in text:
        if escape_next:
            escape_next = False
            continue
        if ch == '\\':
            escape_next = True
            continue
        if ch == '"' and not escape_next:
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch in ('{', '['):
            stack.append(ch)
        elif ch == '}' and stack and stack[-1] == '{':
            stack.pop()
        elif ch == ']' and stack and stack[-1] == '[':
            stack.pop()

    if not stack:
        return text  # Already balanced

    # Close any trailing incomplete value (remove dangling comma, colon, partial string)
    repaired = text.rstrip()
    # Strip trailing incomplete key-value or string
    repaired = re.sub(r',\s*"[^"]*$', '', repaired)        # trailing ,"partial_key...
    repaired = re.sub(r',\s*$', '', repaired)                # trailing comma
    repaired = re.sub(r':\s*"[^"]*$', ': null', repaired)   # trailing :"partial_val...
    repaired = re.sub(r':\s*$', ': null', repaired)          # trailing colon

    # Close unclosed brackets in reverse order
    for bracket in reversed(stack):
        repaired += ']' if bracket == '[' else '}'

    return repaired


def _extract_json(text: str) -> Any:
    """Extract JSON from Gemini response (handles markdown code blocks + truncated JSON)."""
    # Try direct parse first
    text = text.strip()
    if text.startswith("{") or text.startswith("["):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

    # Try extracting from ```json ... ```
    json_match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", text)
    if json_match:
        try:
            return json.loads(json_match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Try: find first { or [ and parse from there
    for start_char, end_char in [("{", "}"), ("[", "]")]:
        start = text.find(start_char)
        if start != -1:
            end = text.rfind(end_char)
            if end > start:
                try:
                    return json.loads(text[start : end + 1])
                except json.JSONDecodeError:
                    pass

    # Last resort: try to repair truncated JSON
    for start_char in ["{", "["]:
        start = text.find(start_char)
        if start != -1:
            truncated = text[start:]
            try:
                repaired = _repair_truncated_json(truncated)
                result = json.loads(repaired)
                logger.warning("JSON was truncated — repaired successfully (partial data may be missing)")
                return result
            except (json.JSONDecodeError, Exception):
                pass

    raise ValueError(f"Could not extract valid JSON from Gemini response: {text[:200]}")


# ══════════════════════════════════════════════════════════════════════
#  BƯỚC 1: Keyword Clustering
# ══════════════════════════════════════════════════════════════════════

CLUSTER_PROMPT = """Bạn là AI SEO Specialist. Phân tích và cluster danh sách keywords dưới đây.

KEYWORDS:
{keywords}

LANGUAGE: {language}

NHIỆM VỤ:
1. Nhóm các keywords theo semantic similarity và search intent
2. Mỗi cluster đặt tên đại diện bằng {language_name}
3. Chọn 1 Pillar keyword cho mỗi cluster (search volume cao nhất, broad intent nhất)
4. Các keyword còn lại = Supporting Content
5. Gán content_type cho mỗi bài: guide_101 / thong_tin / tai_nguyen / danh_gia / thuong_mai
6. Ước lượng word_count dựa trên content_type:
   - guide_101: 2500-4000
   - thong_tin: 1500-2500
   - tai_nguyen: 2000-3500
   - danh_gia: 1500-3000
   - thuong_mai: 800-1500
8. Đánh giá business_value cho mỗi keyword — điểm tiềm năng ROI theo nhận định
   chuyên môn (1=Thấp, 2=Trung bình, 3=Cao). Đây là nhận định định tính, KHÔNG
   phải số đo lường — không ước tính organic_ctr hay seasonality, hai chỉ số
   này sẽ được lấy từ dữ liệu thật (GSC/DataForSEO), không cần AI đoán.

TRẢ VỀ JSON CHÍNH XÁC theo format:
{{
  "clusters": [
    {{
      "cluster_id": 1,
      "cluster_name": "Tên cluster tiếng Việt",
      "pillar_keyword": "keyword chính",
      "pillar_content_type": "guide_101",
      "pillar_word_count": 3000,
      "pillar_search_volume": 5000,
      "keywords": [
        {{
          "keyword": "keyword 1",
          "search_volume": 2000,
          "keyword_difficulty": 35.0,
          "business_value": 2,
          "search_intent": "informational",
          "is_pillar": true
        }}
      ],
      "supporting_content": [
        {{
          "keyword": "keyword phụ",
          "content_type": "thong_tin",
          "word_count_estimate": 1800,
          "search_intent": "informational"
        }}
      ],
      "total_search_volume": 15000,
      "cluster_difficulty": "medium"
    }}
  ]
}}

CHỈ TRẢ VỀ JSON, KHÔNG giải thích thêm.
"""


async def _fetch_gsc_keywords_for_domain(workspace_id: int, domain: str) -> list[str]:
    """Fetch top keywords from GSC for a domain (28 days, sorted by clicks)."""
    try:
        from app.integrations.gsc_client import get_gsc_service, resolve_gsc_property
        from app.models.workspace import Workspace
        from app.models.database import SessionLocal
        from datetime import date, timedelta

        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws or not ws.gsc_property:
                return []
            service = get_gsc_service(ws.id)
            if not service:
                return []

            try:
                site_url = resolve_gsc_property(service, ws.gsc_property)
            except Exception as e:
                logger.warning("GSC property resolution failed for '%s': %s", ws.gsc_property, e)
                return []

            end_date = date.today() - timedelta(days=3)
            start_date = end_date - timedelta(days=28)

            resp = service.searchanalytics().query(
                siteUrl=site_url,
                body={
                    "startDate": start_date.strftime("%Y-%m-%d"),
                    "endDate": end_date.strftime("%Y-%m-%d"),
                    "dimensions": ["query"],
                    "rowLimit": 100,
                    "type": "web",
                },
            ).execute()

            return [r["keys"][0] for r in resp.get("rows", []) if r.get("clicks", 0) >= 1]
        finally:
            db.close()
    except Exception as e:
        logger.warning("GSC keyword fetch failed for ws=%s: %s", workspace_id, e)
        return []


def _monthly_searches_to_seasonality(monthly_searches: Optional[list]) -> list[int]:
    """Convert DataForSEO's real monthly_searches (Google Ads search-volume
    history) into a 0-100 normalized 12-value array for the seasonality
    sparkline. Returns [] when there's no real data — callers must show an
    empty/absent chart, never fabricate a substitute."""
    if not monthly_searches:
        return []
    ordered = sorted(monthly_searches, key=lambda m: (m.get("year", 0), m.get("month", 0)))
    recent = ordered[-12:]
    volumes = [m.get("search_volume", 0) or 0 for m in recent]
    max_v = max(volumes) if volumes else 0
    if max_v <= 0:
        return [0] * len(volumes)
    return [round(v / max_v * 100) for v in volumes]


def _fetch_ctr_lookup(workspace_id: Optional[int], keywords: set) -> dict:
    """Real historical GSC facts per keyword, from GSC Command Center scans
    already stored in KeywordSnapshot.

    Returns {keyword_lower: {"ctr": float, "url": str|None}} — ctr is a
    percentage 0-100 matching the UI's '{ctr}%' display, url is the page that
    actually ranks. Returns {} for keywords never scanned via GSC, so callers
    can show 'no GSC data' rather than an AI-guessed value."""
    if not workspace_id or not keywords:
        return {}
    try:
        from app.models.database import SessionLocal
        from app.models.gsc_command_center import KeywordSnapshot

        db = SessionLocal()
        try:
            rows = (
                db.query(KeywordSnapshot)
                .filter(
                    KeywordSnapshot.workspace_id == workspace_id,
                    KeywordSnapshot.keyword.in_(list(keywords)),
                )
                .order_by(KeywordSnapshot.snapshot_date.desc())
                .all()
            )
            lookup: dict = {}
            for r in rows:
                key = r.keyword.lower()
                if key not in lookup:  # first hit wins = most recent (desc order)
                    lookup[key] = {"ctr": r.ctr, "url": r.url}
            return lookup
        finally:
            db.close()
    except Exception as e:
        logger.warning("CTR lookup failed for workspace=%s: %s", workspace_id, e)
        return {}


async def cluster_keywords(request: KeywordClusterRequest) -> KeywordClusterResponse:
    """
    Bước 1-4 Module 5: Cluster keywords → Pillar + Supporting assignment.
    """
    keywords = request.keywords
    data_source_note = "user_input"

    if not keywords and request.domain:
        # Priority 1: Try GSC real data if workspace_id is provided
        if request.workspace_id:
            keywords = await _fetch_gsc_keywords_for_domain(request.workspace_id, request.domain)
            if keywords:
                data_source_note = "gsc"
                logger.info("GSC returned %d keywords for domain %s", len(keywords), request.domain)

        # Priority 2: Fallback to Gemini estimation
        if not keywords:
            domain_prompt = f"""Liệt kê 20-30 keywords SEO quan trọng nhất cho website: {request.domain}
Trả về JSON array: ["keyword1", "keyword2", ...]
CHỈ TRẢ VỀ JSON."""
            domain_response = await _call_gemini(domain_prompt)
            extracted = _extract_json(domain_response)
            keywords = extracted if isinstance(extracted, list) else []
            data_source_note = "ai_estimated"

    if not keywords:
        return KeywordClusterResponse(
            success=False, total_keywords=0, total_clusters=0,
            total_pillar_articles=0, total_supporting_articles=0,
        )

    # ── Result cache: tránh re-run Gemini cho cùng keyword set ───────
    _kw_sig = hashlib.md5(
        json.dumps(sorted(keywords), ensure_ascii=False).encode()
    ).hexdigest()[:12]
    from app.core.credentials import cache_scope
    _cache_key = f"cache:kw_cluster:{cache_scope()}:{request.workspace_id or 0}:{_kw_sig}"
    try:
        from app.infrastructure import get_redis
        _redis = get_redis()
        _hit = _redis.get(_cache_key)
        if _hit:
            logger.info("cluster_keywords: cache hit — skipping Gemini (%s)", _cache_key)
            return KeywordClusterResponse.model_validate_json(_hit)
    except Exception:
        pass

    language_name = "tiếng Việt" if request.language == "vi" else "English"
    prompt = CLUSTER_PROMPT.format(
        keywords="\n".join(f"- {kw}" for kw in keywords),
        language=request.language,
        language_name=language_name,
    )

    raw = await _call_gemini(prompt)
    data = _extract_json(raw)

    clusters: list[TopicCluster] = []
    total_pillar = 0
    total_supporting = 0
    total_words = 0
    type_breakdown: dict[str, int] = {}

    for c in (data.get("clusters") or []):
        kw_items = [
            KeywordItem(
                keyword=k.get("keyword") or "",
                search_volume=k.get("search_volume"),
                keyword_difficulty=k.get("keyword_difficulty"),
                search_intent=k.get("search_intent"),
                is_pillar=k.get("is_pillar") or False,
                seasonality=[],  # filled from real DataForSEO data below, not AI-guessed
                organic_ctr=None,  # filled from real GSC data below, not AI-guessed
                business_value=k.get("business_value"),
            )
            for k in (c.get("keywords") or [])
        ]

        supporting = [
            SupportingContent(
                keyword=s.get("keyword") or "",
                content_type=_safe_content_type(s.get("content_type") or "thong_tin"),
                word_count_estimate=s.get("word_count_estimate") or 1500,
                search_intent=s.get("search_intent") or "informational",
            )
            for s in (c.get("supporting_content") or [])
        ]

        pillar_type = _safe_content_type(c.get("pillar_content_type") or "guide_101")
        pillar_words = c.get("pillar_word_count") or 2500

        cluster = TopicCluster(
            cluster_id=c.get("cluster_id") or (len(clusters) + 1),
            cluster_name=c.get("cluster_name") or f"Cluster {len(clusters) + 1}",
            pillar_keyword=c.get("pillar_keyword") or "",
            pillar_content_type=pillar_type,
            pillar_word_count=pillar_words,
            pillar_search_volume=c.get("pillar_search_volume"),
            keywords=kw_items,
            supporting_content=supporting,
            total_search_volume=c.get("total_search_volume"),
            cluster_difficulty=c.get("cluster_difficulty") or "medium",
        )
        clusters.append(cluster)

        total_pillar += 1
        total_supporting += len(supporting)
        total_words += pillar_words + sum(s.word_count_estimate for s in supporting)

        # Type breakdown
        type_breakdown[pillar_type.value] = type_breakdown.get(pillar_type.value, 0) + 1
        for s in supporting:
            type_breakdown[s.content_type.value] = type_breakdown.get(s.content_type.value, 0) + 1

    # ── Enrich with DataForSEO real data ─────────────────────────────
    try:
        from app.services.dataforseo_service import dataforseo_service
        if dataforseo_service._configured:
            # Collect all unique keywords across all clusters
            all_keywords = set()
            for cluster in clusters:
                for kw_item in cluster.keywords:
                    all_keywords.add(kw_item.keyword)
                for sc in cluster.supporting_content:
                    all_keywords.add(sc.keyword)

            if all_keywords:
                logger.info("Enriching %d keywords with DataForSEO data...", len(all_keywords))
                real_data = await dataforseo_service.get_full_keyword_analysis(
                    list(all_keywords),
                    location_code=2704,  # Vietnam
                    language_code=request.language or "vi",
                )

                # Build lookup: keyword → {volume, kd, cpc, competition, ...}
                kw_lookup: dict[str, dict] = {}
                for item in real_data:
                    kw_lookup[item["keyword"].lower()] = item

                # Merge real data into clusters
                for cluster in clusters:
                    cluster_total_volume = 0
                    for kw_item in cluster.keywords:
                        real = kw_lookup.get(kw_item.keyword.lower())
                        if real:
                            kw_item.search_volume = real.get("search_volume") or kw_item.search_volume
                            kw_item.keyword_difficulty = real.get("difficulty") or kw_item.keyword_difficulty
                            kw_item.cpc = real.get("cpc")
                            kw_item.competition = real.get("competition")
                            kw_item.competition_level = real.get("competition_level")
                            kw_item.data_source = "dataforseo"
                            kw_item.seasonality = _monthly_searches_to_seasonality(real.get("monthly_searches"))
                        else:
                            kw_item.data_source = "ai_estimated"
                        cluster_total_volume += (kw_item.search_volume or 0)

                    # Update cluster-level metrics
                    cluster.total_search_volume = cluster_total_volume
                    # Update pillar volume from the pillar keyword
                    pillar_real = kw_lookup.get(cluster.pillar_keyword.lower())
                    if pillar_real:
                        cluster.pillar_search_volume = pillar_real.get("search_volume") or cluster.pillar_search_volume

                logger.info("DataForSEO enrichment done: %d/%d keywords matched",
                            len(kw_lookup), len(all_keywords))
    except Exception as e:
        logger.warning("DataForSEO enrichment failed (using AI estimates): %s", e)

    # ── Enrich organic_ctr with real GSC history (independent of DataForSEO) ──
    try:
        all_kw_lower = {kw_item.keyword.lower() for cluster in clusters for kw_item in cluster.keywords}
        ctr_lookup = _fetch_ctr_lookup(request.workspace_id, all_kw_lower)
        if ctr_lookup:
            for cluster in clusters:
                for kw_item in cluster.keywords:
                    hit = ctr_lookup.get(kw_item.keyword.lower())
                    kw_item.organic_ctr = hit["ctr"] if hit else None
    except Exception as e:
        logger.warning("GSC CTR enrichment failed: %s", e)

    result = KeywordClusterResponse(
        success=True,
        total_keywords=len(keywords),
        total_clusters=len(clusters),
        total_pillar_articles=total_pillar,
        total_supporting_articles=total_supporting,
        clusters=clusters,
        content_types_breakdown=type_breakdown,
        total_estimated_words=total_words,
    )
    try:
        from app.infrastructure import get_redis
        get_redis().setex(_cache_key, 86400, result.model_dump_json())
    except Exception:
        pass
    return result


def _safe_content_type(val: str) -> ContentType:
    """Safely convert string to ContentType enum."""
    try:
        return ContentType(val)
    except ValueError:
        mapping = {
            "guide": ContentType.GUIDE,
            "guide_101": ContentType.GUIDE,
            "info": ContentType.INFO,
            "thong_tin": ContentType.INFO,
            "resource": ContentType.RESOURCE,
            "tai_nguyen": ContentType.RESOURCE,
            "review": ContentType.REVIEW,
            "danh_gia": ContentType.REVIEW,
            "commercial": ContentType.COMMERCIAL,
            "thuong_mai": ContentType.COMMERCIAL,
        }
        return mapping.get(val.lower(), ContentType.INFO)


# ══════════════════════════════════════════════════════════════════════
#  BƯỚC 5: Content Gap Analysis
# ══════════════════════════════════════════════════════════════════════

CONTENT_GAP_PROMPT = """Bạn là AI SEO Analyst. Phân tích Content Gap giữa domain chính và đối thủ.

DOMAIN CHÍNH: {domain}
ĐỐI THỦ: {competitors}

NHIỆM VỤ:
1. Xác định 10-15 keywords quan trọng nhất mà ĐỐI THỦ đang rank nhưng DOMAIN CHÍNH chưa có bài
   → Đây là "content_gap" — cần tạo bài mới
2. Xác định 5-10 keywords mà CẢ HAI đang rank nhưng đối thủ rank CAO HƠN
   → Đây là "optimization_gap" — cần cải thiện bài hiện có
3. Mỗi gap gán priority: critical/high/medium/low dựa trên traffic opportunity
4. Gợi ý content_type phù hợp
5. Đánh giá business_value cho mỗi gap (1=Thấp, 2=Trung bình, 3=Cao) — nhận định
   định tính. KHÔNG ước tính organic_ctr hay seasonality — hai chỉ số này lấy
   từ dữ liệu thật (GSC/DataForSEO), không cần AI đoán.

TRẢ VỀ JSON:
{{
  "content_gaps": [
    {{
      "keyword": "từ khóa",
      "gap_type": "content_gap",
      "search_volume": 3000,
      "competitor_position": 3,
      "competitor_domain": "competitor.com",
      "our_position": null,
      "traffic_opportunity": 2100,
      "business_value": 3,
      "suggested_action": "Tạo bài mới",
      "suggested_content_type": "guide_101",
      "priority": "high"
    }}
  ],
  "optimization_gaps": [
    {{
      "keyword": "từ khóa",
      "gap_type": "optimization_gap",
      "search_volume": 5000,
      "competitor_position": 2,
      "competitor_domain": "competitor.com",
      "our_position": 15,
      "traffic_opportunity": 3500,
      "business_value": 2,
      "suggested_action": "Cải thiện bài hiện có",
      "suggested_content_type": "thong_tin",
      "priority": "critical"
    }}
  ]
}}

CHỈ TRẢ VỀ JSON.
"""


async def analyze_content_gap(request: ContentGapRequest) -> ContentGapResponse:
    """Bước 5: Competitor Content Gap analysis."""
    domain_label = request.domain or "N/A"
    competitors_label = ", ".join(request.competitor_domains) if request.competitor_domains else "N/A"

    # Build context-aware prompt
    if request.keywords and not request.domain:
        # Keywords-only mode: analyze gaps based on keywords
        gap_prompt = f"""Bạn là AI SEO Analyst. Phân tích Content Gap cho danh sách keywords.

KEYWORDS PHÂN TÍCH:
{chr(10).join(f"- {kw}" for kw in request.keywords)}

ĐỐI THỦ: {competitors_label}

NHIỆM VỤ:
1. Phân tích 10-15 keywords có cơ hội cao nhất mà cần tạo bài mới
   → Đây là "content_gap"
2. Xác định 5-10 keywords mà nên cải thiện/tối ưu bài viết
   → Đây là "optimization_gap"
3. Mỗi gap gán priority: critical/high/medium/low dựa trên traffic opportunity
4. Gợi ý content_type phù hợp: guide_101 / thong_tin / tai_nguyen / danh_gia / thuong_mai
5. Ước lượng search_volume và traffic_opportunity cho mỗi keyword
6. Đánh giá business_value cho mỗi gap (1=Thấp, 2=Trung bình, 3=Cao) — nhận định
   định tính. KHÔNG ước tính organic_ctr hay seasonality — hai chỉ số này lấy
   từ dữ liệu thật (GSC/DataForSEO), không cần AI đoán.

TRẢ VỀ JSON:
{{
  "content_gaps": [
    {{
      "keyword": "từ khóa",
      "gap_type": "content_gap",
      "search_volume": 3000,
      "competitor_position": null,
      "competitor_domain": "",
      "our_position": null,
      "traffic_opportunity": 2100,
      "business_value": 3,
      "suggested_action": "Tạo bài mới",
      "suggested_content_type": "guide_101",
      "priority": "high"
    }}
  ],
  "optimization_gaps": [
    {{
      "keyword": "từ khóa",
      "gap_type": "optimization_gap",
      "search_volume": 5000,
      "competitor_position": null,
      "competitor_domain": "",
      "our_position": null,
      "traffic_opportunity": 3500,
      "business_value": 2,
      "suggested_action": "Cải thiện bài hiện có",
      "suggested_content_type": "thong_tin",
      "priority": "critical"
    }}
  ]
}}

CHỈ TRẢ VỀ JSON."""
    else:
        gap_prompt = CONTENT_GAP_PROMPT.format(
            domain=domain_label,
            competitors=competitors_label,
        )

    # ── Result cache ──────────────────────────────────────────────────
    _gap_sig = hashlib.md5(
        json.dumps({
            "domain": request.domain,
            "competitors": sorted(request.competitor_domains or []),
            "keywords": sorted(request.keywords or []),
        }, ensure_ascii=False).encode()
    ).hexdigest()[:12]
    from app.core.credentials import cache_scope
    _gap_cache_key = f"cache:content_gap:{cache_scope()}:{request.workspace_id or 0}:{_gap_sig}"
    try:
        from app.infrastructure import get_redis
        _gap_hit = get_redis().get(_gap_cache_key)
        if _gap_hit:
            logger.info("analyze_content_gap: cache hit (%s)", _gap_cache_key)
            return ContentGapResponse.model_validate_json(_gap_hit)
    except Exception:
        pass

    raw = await _call_gemini(gap_prompt)
    data = _extract_json(raw)

    content_gaps = [
        ContentGapItem(
            keyword=g.get("keyword") or "",
            gap_type="content_gap",
            search_volume=g.get("search_volume"),
            competitor_position=g.get("competitor_position"),
            competitor_domain=g.get("competitor_domain") or "",
            our_position=g.get("our_position"),
            traffic_opportunity=g.get("traffic_opportunity"),
            suggested_action=g.get("suggested_action") or "Tạo bài mới",
            suggested_content_type=_safe_content_type(g.get("suggested_content_type") or "thong_tin"),
            priority=g.get("priority") or "medium",
            seasonality=[],  # filled from real DataForSEO data below, not AI-guessed
            organic_ctr=None,  # filled from real GSC data below, not AI-guessed
            business_value=g.get("business_value"),
        )
        for g in (data.get("content_gaps") or [])
    ]

    opt_gaps = [
        ContentGapItem(
            keyword=g.get("keyword") or "",
            gap_type="optimization_gap",
            search_volume=g.get("search_volume"),
            competitor_position=g.get("competitor_position"),
            competitor_domain=g.get("competitor_domain") or "",
            our_position=g.get("our_position"),
            traffic_opportunity=g.get("traffic_opportunity"),
            suggested_action=g.get("suggested_action") or "Cải thiện bài hiện có",
            suggested_content_type=_safe_content_type(g.get("suggested_content_type") or "thong_tin"),
            priority=g.get("priority") or "medium",
            seasonality=[],  # filled from real DataForSEO data below, not AI-guessed
            organic_ctr=None,  # filled from real GSC data below, not AI-guessed
            business_value=g.get("business_value"),
        )
        for g in (data.get("optimization_gaps") or [])
    ]

    # ── Enrich seasonality (DataForSEO) + organic_ctr (GSC) with real data ──
    all_gap_items = content_gaps + opt_gaps
    if all_gap_items:
        try:
            from app.services.dataforseo_service import dataforseo_service
            if dataforseo_service._configured:
                gap_keywords = {item.keyword for item in all_gap_items if item.keyword}
                real_data = await dataforseo_service.get_full_keyword_analysis(
                    list(gap_keywords), location_code=2704, language_code="vi",
                )
                monthly_lookup = {item["keyword"].lower(): item.get("monthly_searches") for item in real_data}
                for item in all_gap_items:
                    item.seasonality = _monthly_searches_to_seasonality(monthly_lookup.get(item.keyword.lower()))
        except Exception as e:
            logger.warning("DataForSEO seasonality enrichment failed for content gap: %s", e)

        try:
            ctr_lookup = _fetch_ctr_lookup(request.workspace_id, {item.keyword.lower() for item in all_gap_items if item.keyword})
            if ctr_lookup:
                for item in all_gap_items:
                    hit = ctr_lookup.get(item.keyword.lower())
                    if not hit:
                        continue
                    item.organic_ctr = hit["ctr"]
                    # The page that actually ranks. Without it the "Bơm Link"
                    # button had no URL and used to pass the keyword itself.
                    item.our_url = hit["url"]
        except Exception as e:
            logger.warning("GSC CTR enrichment failed for content gap: %s", e)

    gap_result = ContentGapResponse(
        success=True,
        domain=domain_label,
        competitors_analyzed=request.competitor_domains,
        total_gaps=len(content_gaps) + len(opt_gaps),
        content_gaps=content_gaps,
        optimization_gaps=opt_gaps,
    )
    try:
        from app.infrastructure import get_redis
        get_redis().setex(_gap_cache_key, 86400, gap_result.model_dump_json())
    except Exception:
        pass
    return gap_result


# ══════════════════════════════════════════════════════════════════════
#  BƯỚC 7: Internal Link Suggestion Map
# ══════════════════════════════════════════════════════════════════════

LINK_MAP_PROMPT = """Bạn là AI SEO Specialist. Tạo sơ đồ Internal Link tối ưu cho website.

DANH SÁCH URLs:
{urls}

{pillar_note}

NHIỆM VỤ:
1. Phân tích chủ đề từng URL dựa trên slug/path
2. Gợi ý 10-20 internal links tối ưu (source → target)
3. Mỗi gợi ý bao gồm: anchor text mô tả, vị trí nên đặt
4. Ưu tiên: Pillar page nhận nhiều link, supporting page link lên pillar
5. Xác định orphan pages (trang không có link đến)
6. Cho điểm relevance_score (0-1) dựa trên semantic match

TRẢ VỀ JSON:
{{
  "suggestions": [
    {{
      "source_url": "/bai-viet-a/",
      "target_url": "/bai-viet-b/",
      "anchor_text": "hướng dẫn SEO onpage",
      "placement_hint": "Đoạn H2#2 — sau khi giới thiệu khái niệm",
      "relevance_score": 0.85
    }}
  ],
  "pillar_url": "/pillar-url/ hoặc null",
  "orphan_pages": ["/trang-mo-coi/"]
}}

CHỈ TRẢ VỀ JSON.
"""


async def generate_link_map(request: InternalLinkMapRequest) -> InternalLinkMapResponse:
    """Bước 7: Internal Link suggestion map."""
    pillar_note = (
        f"PILLAR PAGE: {request.pillar_url}" if request.pillar_url
        else "Chưa xác định Pillar page — AI tự đề xuất."
    )

    prompt = LINK_MAP_PROMPT.format(
        urls="\n".join(f"- {url}" for url in request.urls),
        pillar_note=pillar_note,
    )

    raw = await _call_gemini(prompt)
    data = _extract_json(raw)

    suggestions = [
        InternalLinkSuggestion(
            source_url=s.get("source_url") or "",
            target_url=s.get("target_url") or "",
            anchor_text=s.get("anchor_text") or "",
            placement_hint=s.get("placement_hint") or "",
            relevance_score=min(1.0, max(0.0, s.get("relevance_score") or 0.5)),
        )
        for s in (data.get("suggestions") or [])
    ]

    return InternalLinkMapResponse(
        success=True,
        total_suggestions=len(suggestions),
        suggestions=suggestions,
        pillar_url=data.get("pillar_url"),
        orphan_pages=data.get("orphan_pages", []),
    )


# ══════════════════════════════════════════════════════════════════════
#  Auto-Discover Competitors
# ══════════════════════════════════════════════════════════════════════

async def auto_discover_competitors(workspace_id: int) -> list[str]:
    """Use top GSC keywords + Gemini to suggest 3 direct competitors."""
    # Step 1: Get top keywords from GSC
    top_keywords: list[str] = []
    domain_name = ""
    try:
        from app.integrations.gsc_client import get_gsc_service, resolve_gsc_property
        from app.models.workspace import Workspace
        from app.models.database import SessionLocal
        from datetime import date, timedelta

        db = SessionLocal()
        try:
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if not ws:
                return []
            domain_name = ws.site_url or ws.gsc_property or ""
            if ws.gsc_property:
                service = get_gsc_service(ws.id)
                if service:
                    try:
                        site_url = resolve_gsc_property(service, ws.gsc_property)
                    except Exception as e:
                        logger.warning("GSC property resolution failed for '%s': %s", ws.gsc_property, e)
                        site_url = None
                    if site_url:
                        end_date = date.today() - timedelta(days=3)
                        start_date = end_date - timedelta(days=28)
                        resp = service.searchanalytics().query(
                            siteUrl=site_url,
                            body={
                                "startDate": start_date.strftime("%Y-%m-%d"),
                                "endDate": end_date.strftime("%Y-%m-%d"),
                                "dimensions": ["query"],
                                "rowLimit": 10,
                                "type": "web",
                            },
                        ).execute()
                        top_keywords = [r["keys"][0] for r in resp.get("rows", [])]
        finally:
            db.close()
    except Exception as e:
        logger.warning("GSC fetch for competitor discovery failed: %s", e)

    if not top_keywords and not domain_name:
        return []

    # Step 2: Ask Gemini to suggest competitors
    kw_context = ", ".join(top_keywords[:5]) if top_keywords else "N/A"
    prompt = f"""Bạn là chuyên gia phân tích thị trường SEO Việt Nam.

Domain chính: {domain_name}
Top keywords đang ranking: {kw_context}

Hãy gợi ý CHÍNH XÁC 3 domain đối thủ cạnh tranh trực tiếp nhất trong cùng ngành/lĩnh vực.
Chỉ trả về domain (không có http://), ví dụ: competitor.com

Trả về JSON array: ["domain1.com", "domain2.com", "domain3.com"]
CHỈ TRẢ VỀ JSON."""

    raw = await _call_gemini(prompt)
    result = _extract_json(raw)
    if isinstance(result, list):
        return [str(d).strip() for d in result[:5]]
    return []


# ══════════════════════════════════════════════════════════════════════
#  CTR Lookup Table (based on Advanced Web Ranking / Backlinko studies)
#  Used to estimate traffic when DataForSEO returns etv = 0
# ══════════════════════════════════════════════════════════════════════

_CTR_BY_POSITION = {
    1: 0.316, 2: 0.241, 3: 0.186, 4: 0.107, 5: 0.073,
    6: 0.051, 7: 0.036, 8: 0.025, 9: 0.019, 10: 0.014,
    11: 0.010, 12: 0.009, 13: 0.008, 14: 0.007, 15: 0.006,
    16: 0.005, 17: 0.005, 18: 0.004, 19: 0.004, 20: 0.003,
}


def _estimate_traffic(search_volume: int, position: int) -> float:
    """Estimate organic traffic using CTR model when DataForSEO etv is 0."""
    if search_volume <= 0 or position <= 0:
        return 0.0
    ctr = _CTR_BY_POSITION.get(position, 0.005 if position <= 50 else 0.001)
    return round(search_volume * ctr, 1)


# ══════════════════════════════════════════════════════════════════════
#  Competitor Organic Keywords (DataForSEO ranked_keywords)
# ══════════════════════════════════════════════════════════════════════

async def fetch_competitor_organic_keywords(
    request,  # CompetitorKeywordsRequest
) -> dict:
    """
    Scan organic keywords cho nhiều domain đối thủ.
    Lưu snapshot vào DB → so sánh giữa các lần scan.
    """
    import uuid
    from datetime import datetime, timezone
    from app.services.dataforseo_service import dataforseo_service
    from app.models.competitor_keywords import CompetitorKeywordSnapshot
    from app.models.database import SessionLocal

    if not dataforseo_service._configured:
        raise ValueError("DataForSEO chưa cấu hình — thêm DATAFORSEO_LOGIN/PASSWORD vào .env")

    scan_id = str(uuid.uuid4())[:8]
    now = datetime.now(timezone.utc)
    db = SessionLocal()

    competitors_result = []

    try:
        # ── Fetch previous scan for comparison ───────────────────────
        previous_keywords: dict[str, dict] = {}  # key = "domain::keyword" → {position, ...}
        has_previous_scan = False

        if request.workspace_id:
            # Get the most recent scan_id for this workspace
            prev_scan = db.query(CompetitorKeywordSnapshot).filter(
                CompetitorKeywordSnapshot.workspace_id == request.workspace_id,
            ).order_by(CompetitorKeywordSnapshot.scanned_at.desc()).first()

            if prev_scan:
                has_previous_scan = True
                prev_items = db.query(CompetitorKeywordSnapshot).filter(
                    CompetitorKeywordSnapshot.scan_id == prev_scan.scan_id,
                ).all()
                for item in prev_items:
                    key = f"{item.competitor_domain}::{item.keyword}"
                    previous_keywords[key] = {
                        "position": item.position,
                        "search_volume": item.search_volume,
                        "etv": item.etv,
                    }

        # ── Scan each competitor domain ──────────────────────────────
        all_unique_keywords = set()
        from collections import defaultdict
        all_kw_domain_map: dict[str, list[str]] = defaultdict(list)

        for comp_domain in request.competitor_domains:
            comp_domain = comp_domain.strip()
            if not comp_domain:
                continue

            try:
                # Build DataForSEO filters if specific keywords are requested
                dfs_filters = None
                target_keywords = [k.lower().strip() for k in (request.keywords or []) if k.strip()]
                if target_keywords:
                    # DataForSEO filter syntax: OR conditions for each keyword
                    if len(target_keywords) == 1:
                        dfs_filters = [["keyword_data.keyword", "=", target_keywords[0]]]
                    else:
                        # ["or", [cond1], [cond2], ...]
                        dfs_filters = ["or"] + [["keyword_data.keyword", "=", kw] for kw in target_keywords]

                # When filtering by specific keywords, fetch up to 1000 to ensure we get all matches
                fetch_limit = len(target_keywords) * 10 if target_keywords else request.limit
                fetch_limit = min(max(fetch_limit, request.limit), 1000)

                data = await dataforseo_service.get_ranked_keywords(
                    target=comp_domain,
                    location_code=request.location_code,
                    language_code=request.language_code,
                    limit=fetch_limit,
                    position_from=request.position_from,
                    position_to=request.position_to,
                    order_by=request.order_by,
                    filters=dfs_filters,
                )

                items = data.get("items", [])

                # If API filter didn't work (fallback), filter in-memory
                if target_keywords:
                    items = [i for i in items if i.get("keyword", "").lower() in target_keywords]

                # Filter by min_volume if set
                if request.min_volume:
                    items = [i for i in items if (i.get("search_volume") or 0) >= request.min_volume]

                # Build keyword items with comparison
                keyword_items = []
                total_traffic = 0.0
                total_positions = 0
                top_10 = 0
                top_3 = 0

                # Top landing page tracking
                landing_page_map: dict[str, dict] = {}

                for item in items:
                    kw = item["keyword"]
                    pos = item["position"]
                    all_unique_keywords.add(kw)
                    all_kw_domain_map[kw].append(comp_domain)

                    # Compare with previous scan
                    prev_key = f"{comp_domain}::{kw}"
                    is_new = has_previous_scan and prev_key not in previous_keywords
                    position_change = None
                    if prev_key in previous_keywords:
                        old_pos = previous_keywords[prev_key]["position"]
                        position_change = old_pos - pos  # positive = improved

                    # Use DataForSEO etv if available, else estimate from CTR model
                    raw_etv = item.get("etv", 0.0) or 0.0
                    sv = item.get("search_volume", 0) or 0
                    effective_etv = raw_etv if raw_etv > 0 else _estimate_traffic(sv, pos)

                    keyword_items.append({
                        "keyword": kw,
                        "position": pos,
                        "search_volume": sv,
                        "etv": effective_etv,
                        "url": item.get("url", ""),
                        "keyword_difficulty": item.get("keyword_difficulty"),
                        "cpc": item.get("cpc"),
                        "competition": item.get("competition"),
                        "competition_level": item.get("competition_level"),
                        "serp_features": item.get("serp_features", []),
                        "monthly_searches": item.get("monthly_searches", []),
                        "is_new": is_new,
                        "position_change": position_change,
                        "competitor_domain": comp_domain,
                    })

                    # Group landing page
                    url = item.get("url", "")
                    if url:
                        if url not in landing_page_map:
                            landing_page_map[url] = {"url": url, "kw_count": 0, "total_traffic": 0.0}
                        landing_page_map[url]["kw_count"] += 1
                        landing_page_map[url]["total_traffic"] += effective_etv

                    total_traffic += effective_etv
                    total_positions += pos
                    if pos <= 10:
                        top_10 += 1
                    if pos <= 3:
                        top_3 += 1

                    # Save snapshot to DB
                    if request.workspace_id:
                        snapshot = CompetitorKeywordSnapshot(
                            workspace_id=request.workspace_id,
                            scan_id=scan_id,
                            competitor_domain=comp_domain,
                            keyword=kw,
                            position=pos,
                            search_volume=item.get("search_volume", 0),
                            etv=item.get("etv", 0.0),
                            url=item.get("url", ""),
                            keyword_difficulty=item.get("keyword_difficulty"),
                            cpc=item.get("cpc"),
                            competition=item.get("competition"),
                            competition_level=item.get("competition_level"),
                            search_intent=item.get("search_intent"),
                            serp_features=item.get("serp_features", []),
                            scanned_at=now,
                        )
                        db.add(snapshot)

                avg_pos = round(total_positions / max(len(keyword_items), 1), 1)

                top_lps = sorted(landing_page_map.values(), key=lambda x: x["kw_count"], reverse=True)[:10]

                competitors_result.append({
                    "domain": comp_domain,
                    "total_keywords": len(keyword_items),
                    "total_traffic": round(total_traffic, 1),
                    "avg_position": avg_pos,
                    "top_10_count": top_10,
                    "top_3_count": top_3,
                    "top_landing_pages": top_lps,
                    "keywords": keyword_items,
                })

                logger.info("Competitor scan: %s → %d keywords, %.1f ETV",
                            comp_domain, len(keyword_items), total_traffic)

            except Exception as e:
                logger.error("Failed to scan competitor %s: %s", comp_domain, e)
                competitors_result.append({
                    "domain": comp_domain,
                    "total_keywords": 0,
                    "total_traffic": 0.0,
                    "avg_position": 0.0,
                    "top_10_count": 0,
                    "top_3_count": 0,
                    "top_landing_pages": [],
                    "keywords": [],
                })

        if request.workspace_id:
            db.commit()

        ai_insights = None
        if hasattr(request, "include_ai_analysis") and request.include_ai_analysis and competitors_result:
            ai_insights = await _analyze_organic_strategy(competitors_result)

        keyword_gap = None
        if hasattr(request, "your_domain") and request.your_domain:
            your_domain = request.your_domain.strip()
            if your_domain and all_unique_keywords:
                keyword_gap = await _calculate_keyword_gap(
                    your_domain=your_domain,
                    all_unique_keywords=list(all_unique_keywords),
                    competitors_result=competitors_result,
                    request=request,
                )

        # ── Calculate Overlap Matrix ─────────────────────────────────
        domains_list = [c["domain"] for c in competitors_result if c["total_keywords"] > 0]
        overlap_matrix: dict[str, dict[str, int]] = {d: {d2: 0 for d2 in domains_list} for d in domains_list}
        for kw, doms in all_kw_domain_map.items():
            unique_doms = list(set(doms))
            for d1 in unique_doms:
                for d2 in unique_doms:
                    if d1 in overlap_matrix and d2 in overlap_matrix:
                        overlap_matrix[d1][d2] += 1

        return {
            "success": True,
            "competitors": competitors_result,
            "total_unique_keywords": len(all_unique_keywords),
            "ai_insights": ai_insights,
            "keyword_gap": keyword_gap,
            "overlap_matrix": overlap_matrix,
            "scan_id": scan_id,
            "scanned_at": now.isoformat(),
            "has_previous_scan": has_previous_scan,
        }

    except Exception as e:
        logger.error("fetch_competitor_organic_keywords failed: %s", e)
        raise
    finally:
        db.close()


async def _calculate_keyword_gap(
    your_domain: str,
    all_unique_keywords: list[str],
    competitors_result: list[dict],
    request
) -> dict | None:
    """So sánh từ khóa của bạn với đối thủ để tìm gap."""
    try:
        from app.services.dataforseo_service import dataforseo_service
        
        # Build global dictionary for competitor positions
        comp_keyword_map = {}  # keyword -> { domain: pos, "search_volume": sv, "cpc": cpc, "competition": cmp, "intent": intent }
        for comp in competitors_result:
            d = comp["domain"]
            for kw_obj in comp["keywords"]:
                kw = kw_obj["keyword"]
                if kw not in comp_keyword_map:
                    comp_keyword_map[kw] = {
                        "positions": {},
                        "search_volume": kw_obj["search_volume"],
                        "cpc": kw_obj["cpc"],
                        "competition": kw_obj["competition"],
                        "search_intent": kw_obj["search_intent"],
                        "monthly_searches": kw_obj.get("monthly_searches", [])
                    }
                comp_keyword_map[kw]["positions"][d] = kw_obj["position"]

        # Fetch your domain's keywords (up to 1000)
        data = await dataforseo_service.get_ranked_keywords(
            target=your_domain,
            location_code=request.location_code,
            language_code=request.language_code,
            limit=1000,
            order_by="keyword_data.keyword_info.search_volume,desc",
        )
        your_items = data.get("items", [])
        
        your_keyword_map = {}
        for item in your_items:
            your_keyword_map[item["keyword"]] = item["position"]

        missing = []
        weak = []
        strong = []

        for kw, info in comp_keyword_map.items():
            best_comp_pos = min(info["positions"].values())
            your_pos = your_keyword_map.get(kw)

            item = {
                "keyword": kw,
                "search_volume": info["search_volume"],
                "cpc": info["cpc"],
                "competition": info["competition"],
                "search_intent": info["search_intent"],
                "your_position": your_pos,
                "competitor_positions": info["positions"],
                "monthly_searches": info.get("monthly_searches", [])
            }

            if not your_pos or your_pos > 100:
                item["gap_type"] = "missing"
                missing.append(item)
            elif your_pos > best_comp_pos:
                item["gap_type"] = "weak"
                weak.append(item)
            else:
                item["gap_type"] = "strong"
                strong.append(item)

        # Sort all arrays by search_volume desc
        missing.sort(key=lambda x: x["search_volume"], reverse=True)
        weak.sort(key=lambda x: x["search_volume"], reverse=True)
        strong.sort(key=lambda x: x["search_volume"], reverse=True)

        return {
            "your_domain": your_domain,
            "missing": missing[:100],  # return top 100 opportunities
            "weak": weak[:100],
            "strong": strong[:100]
        }
    except Exception as e:
        logger.error("Keyword Gap Error: %s", e)
        return None



async def _analyze_organic_strategy(competitors_data: list[dict]) -> dict | None:
    """AI phân tích chiến lược nội dung SEO của đối thủ bằng Gemini."""
    try:
        summary_parts = []
        for comp in competitors_data:
            top_kws = comp["keywords"][:15]
            kw_list = ", ".join(k["keyword"] for k in top_kws)
            top_lps = comp.get("top_landing_pages", [])[:5]
            lp_list = ", ".join(lp["url"] for lp in top_lps)

            summary_parts.append(
                f"Domain: {comp['domain']}\n"
                f"  - Tổng keywords: {comp['total_keywords']}\n"
                f"  - Tổng traffic (ETV): {comp['total_traffic']}\n"
                f"  - Vị trí trung bình: {comp['avg_position']}\n"
                f"  - Top keywords: {kw_list}\n"
                f"  - Top landing pages: {lp_list}\n"
            )

        prompt = f"""Bạn là chuyên gia phân tích SEO Organic. Phân tích chiến lược SEO của các đối thủ dưới đây.

DỮ LIỆU ĐỐI THỦ:
{chr(10).join(summary_parts)}

NHIỆM VỤ:
1. Nhận diện chiến lược SEO tổng thể (Branding, Long-tail, Topic clusters...)
2. Họ đang tập trung nội dung vào chủ đề/intent gì?
3. Xác định những điểm yếu có thể khai thác (VD: thứ hạng thấp, tập trung sai chỗ)
4. Đề xuất 3-5 hành động cụ thể để qua mặt họ
5. Đánh giá tổng quan nhất về tình hình

TRẢ VỀ JSON:
{{
  "seo_strategy": "Chiến lược SEO tổng thể...",
  "content_focus": "Họ đang phủ nội dung về...",
  "weaknesses": ["Điểm yếu 1", "Điểm yếu 2"],
  "recommended_actions": ["Hành động 1", "Hành động 2"],
  "overall_assessment": "Đánh giá chung..."
}}
CHỈ TRẢ VỀ JSON."""

        raw = await _call_gemini(prompt)
        data = _extract_json(raw)
        return data

    except Exception as e:
        logger.error("AI organic strategy analysis failed: %s", e)
        return {
            "seo_strategy": "Không thể phân tích",
            "content_focus": "N/A",
            "weaknesses": [],
            "recommended_actions": ["Hãy chạy lại phân tích sau"],
            "overall_assessment": f"Lỗi AI: {str(e)}",
        }


# ══════════════════════════════════════════════════════════════════════
#  Competitor Ads Keywords (DataForSEO paid keywords)
# ══════════════════════════════════════════════════════════════════════

async def fetch_competitor_ads_keywords(request) -> dict:
    """
    Scan paid/ads keywords cho nhiều domain đối thủ.
    Phân tích chiến lược quảng cáo + AI insights.
    """
    from datetime import datetime, timezone
    import uuid
    from collections import defaultdict
    from app.services.dataforseo_service import dataforseo_service
    from app.models.database import SessionLocal
    from app.models.competitor_keywords import CompetitorAdsSnapshot

    if not dataforseo_service._configured:
        raise ValueError("DataForSEO chưa cấu hình — thêm DATAFORSEO_LOGIN/PASSWORD vào .env")

    now = datetime.now(timezone.utc)
    scan_id = str(uuid.uuid4())

    db = SessionLocal()
    competitors_result = []
    all_kw_domain_map: dict[str, list[str]] = defaultdict(list)  # keyword → [domains]

    try:
        for comp_domain in request.competitor_domains:
            comp_domain = comp_domain.strip()
            if not comp_domain:
                continue

            try:
                data = await dataforseo_service.get_paid_keywords(
                    target=comp_domain,
                    location_code=request.location_code,
                    language_code=request.language_code,
                    limit=request.limit,
                    order_by=request.order_by,
                )

                items = data.get("items", [])
    
                # Filter by min_volume if set
                if request.min_volume:
                    items = [i for i in items if (i.get("search_volume") or 0) >= request.min_volume]
    
                # Build keyword items + aggregated metrics
                keyword_items = []
                total_traffic = 0.0
                total_spend = 0.0
                total_cpc = 0.0
                total_positions = 0
                top_3 = 0
                landing_page_map: dict[str, dict] = {}  # url → {kw_count, total_spend}
                intent_dist: dict[str, int] = defaultdict(int)
    
                for item in items:
                    kw = item["keyword"]
                    all_kw_domain_map[kw].append(comp_domain)
    
                    ad_pos = item.get("ad_position", 0)
                    etv = item.get("etv", 0.0)
                    cpc = item.get("cpc", 0.0) or 0.0
                    spend = item.get("estimated_spend", 0.0)
                    url = item.get("url", "")
    
                    keyword_items.append({
                        "keyword": kw,
                        "ad_position": ad_pos,
                        "search_volume": item.get("search_volume", 0),
                        "cpc": cpc,
                        "etv": etv,
                        "estimated_spend": spend,
                        "url": url,
                        "keyword_difficulty": item.get("keyword_difficulty"),
                        "competition": item.get("competition"),
                        "competition_level": item.get("competition_level"),
                        "search_intent": item.get("search_intent"),
                        "ad_type": item.get("ad_type", "paid"),
                        "title": item.get("title", ""),
                        "description": item.get("description", ""),
                        "competitor_domain": comp_domain,
                        "monthly_searches": item.get("monthly_searches", []),
                    })
    
                    if hasattr(request, "workspace_id") and request.workspace_id:
                        snapshot = CompetitorAdsSnapshot(
                            workspace_id=request.workspace_id,
                            scan_id=scan_id,
                            competitor_domain=comp_domain,
                            keyword=kw,
                            ad_position=ad_pos,
                            search_volume=item.get("search_volume", 0),
                            cpc=cpc,
                            search_intent=item.get("search_intent", ""),
                            title=item.get("title", ""),
                            description=item.get("description", ""),
                            landing_url=url,
                            scanned_at=now,
                        )
                        db.add(snapshot)
    
                    total_traffic += etv
                    total_spend += spend
                    total_cpc += cpc
                    total_positions += ad_pos
                    if ad_pos <= 3:
                        top_3 += 1
    
                    # Landing page aggregation
                    if url:
                        if url not in landing_page_map:
                            landing_page_map[url] = {"url": url, "kw_count": 0, "total_spend": 0.0}
                        landing_page_map[url]["kw_count"] += 1
                        landing_page_map[url]["total_spend"] += spend
    
                    # Intent distribution
                    intent = item.get("search_intent") or "unknown"
                    intent_dist[intent] += 1
    
                num_kw = max(len(keyword_items), 1)
                avg_cpc = round(total_cpc / num_kw, 2)
                avg_pos = round(total_positions / num_kw, 1)
    
                # Top landing pages (sorted by kw_count desc)
                top_lps = sorted(landing_page_map.values(), key=lambda x: x["kw_count"], reverse=True)[:10]
    
                competitors_result.append({
                    "domain": comp_domain,
                    "total_ads_keywords": len(keyword_items),
                    "total_ads_traffic": round(total_traffic, 1),
                    "total_estimated_spend": round(total_spend, 2),
                    "avg_cpc": avg_cpc,
                    "avg_ad_position": avg_pos,
                    "top_3_count": top_3,
                    "top_landing_pages": top_lps,
                    "intent_distribution": dict(intent_dist),
                    "keywords": keyword_items,
                })
    
                logger.info("Competitor ads scan: %s → %d keywords, $%.2f spend",
                            comp_domain, len(keyword_items), total_spend)
    
            except Exception as e:
                logger.error("Failed to scan competitor ads %s: %s", comp_domain, e)
                competitors_result.append({
                    "domain": comp_domain,
                    "total_ads_keywords": 0,
                    "total_ads_traffic": 0.0,
                    "total_estimated_spend": 0.0,
                    "avg_cpc": 0.0,
                    "avg_ad_position": 0.0,
                    "top_3_count": 0,
                    "top_landing_pages": [],
                    "intent_distribution": {},
                    "keywords": [],
                })
    
        if hasattr(request, "workspace_id") and request.workspace_id:
            db.commit()

        # ── Cross-competitor analysis ────────────────────────────────────
        exclusive_keywords = []
        battleground_keywords = []
    
        for kw, domains in all_kw_domain_map.items():
            unique_domains = list(set(domains))
            if len(unique_domains) == 1:
                exclusive_keywords.append({"keyword": kw, "domain": unique_domains[0]})
            elif len(unique_domains) > 1:
                battleground_keywords.append({"keyword": kw, "domains": unique_domains, "competition_count": len(unique_domains)})
    
        # Sort battleground by competition_count desc
        battleground_keywords.sort(key=lambda x: x["competition_count"], reverse=True)
    
        # ── AI Strategy Analysis ─────────────────────────────────────────
        ai_insights = None
        if request.include_ai_analysis and competitors_result:
            ai_insights = await _analyze_ads_strategy(competitors_result, battleground_keywords)

        grand_total_kw = sum(c["total_ads_keywords"] for c in competitors_result)
        grand_total_spend = sum(c["total_estimated_spend"] for c in competitors_result)

        return {
            "success": True,
            "competitors": competitors_result,
            "total_ads_keywords": grand_total_kw,
            "total_estimated_spend": round(grand_total_spend, 2),
            "ai_insights": ai_insights,
            "exclusive_keywords": exclusive_keywords[:50],
            "battleground_keywords": battleground_keywords[:30],
            "scan_id": scan_id,
            "scanned_at": now.isoformat(),
        }
    
    except Exception as e:
        logger.error("fetch_competitor_ads_keywords failed: %s", e)
        raise
    finally:
        db.close()


async def _analyze_ads_strategy(competitors_data: list[dict], battleground: list[dict]) -> dict | None:
    """AI phân tích chiến lược quảng cáo đối thủ bằng Gemini."""
    try:
        # Build summary for AI
        summary_parts = []
        for comp in competitors_data:
            top_kws = comp["keywords"][:15]
            kw_list = ", ".join(k["keyword"] for k in top_kws)
            top_lps = comp.get("top_landing_pages", [])[:5]
            lp_list = ", ".join(lp["url"] for lp in top_lps)

            summary_parts.append(
                f"Domain: {comp['domain']}\n"
                f"  - Tổng keywords ads: {comp['total_ads_keywords']}\n"
                f"  - Tổng traffic ads: {comp['total_ads_traffic']}\n"
                f"  - Tổng chi phí ước tính: ${comp['total_estimated_spend']}\n"
                f"  - CPC trung bình: ${comp['avg_cpc']}\n"
                f"  - Vị trí ads trung bình: {comp['avg_ad_position']}\n"
                f"  - Intent: {comp.get('intent_distribution', {})}\n"
                f"  - Top keywords: {kw_list}\n"
                f"  - Top landing pages: {lp_list}\n"
            )

        battleground_str = ", ".join(b["keyword"] for b in battleground[:10])

        prompt = f"""Bạn là chuyên gia phân tích quảng cáo Google Ads. Phân tích chiến lược ads của đối thủ dưới đây.

DỮ LIỆU ĐỐI THỦ:
{chr(10).join(summary_parts)}

BATTLEGROUND KEYWORDS (nhiều đối thủ cùng bid):
{battleground_str or "Không có"}

NHIỆM VỤ:
1. Nhận diện chiến lược tổng thể (branding / conversion / awareness / mixed)
2. Ước tính ngân sách tháng dựa trên data
3. Nhận xét loại keyword đang target (transactional, brand, informational...)
4. Xác định 3-5 keywords "dễ ăn" (CPC thấp + volume tốt) mà ta có thể exploit
5. Đề xuất 3-5 hành động cụ thể dựa trên phân tích
6. Đánh giá tổng thể ngắn gọn

TRẢ VỀ JSON:
{{
  "campaign_strategy": "conversion-focused: đối thủ tập trung...",
  "budget_estimation": "Ước tính ~5-10 triệu VNĐ/tháng dựa trên...",
  "keyword_focus": "Tập trung keyword transactional liên quan đến...",
  "vulnerability_keywords": ["keyword1", "keyword2", "keyword3"],
  "recommended_actions": [
    "Hành động 1: ...",
    "Hành động 2: ...",
    "Hành động 3: ..."
  ],
  "overall_assessment": "Đánh giá tổng thể..."
}}
CHỈ TRẢ VỀ JSON."""

        raw = await _call_gemini(prompt)
        data = _extract_json(raw)
        return data

    except Exception as e:
        logger.error("AI ads strategy analysis failed: %s", e)
        return {
            "campaign_strategy": "Không thể phân tích",
            "budget_estimation": "N/A",
            "keyword_focus": "N/A",
            "vulnerability_keywords": [],
            "recommended_actions": ["Hãy chạy lại phân tích sau"],
            "overall_assessment": f"Lỗi AI: {str(e)}",
        }


async def get_competitor_keywords_history(workspace_id: int) -> dict:
    """Lấy lịch sử scan và so sánh keyword giữa 2 lần scan gần nhất."""
    from app.models.competitor_keywords import CompetitorKeywordSnapshot
    from app.models.database import SessionLocal
    from sqlalchemy import func

    db = SessionLocal()
    try:
        # Get distinct scan sessions
        scans_raw = db.query(
            CompetitorKeywordSnapshot.scan_id,
            func.min(CompetitorKeywordSnapshot.scanned_at).label("scanned_at"),
            func.count(CompetitorKeywordSnapshot.id).label("total_keywords"),
        ).filter(
            CompetitorKeywordSnapshot.workspace_id == workspace_id,
        ).group_by(
            CompetitorKeywordSnapshot.scan_id,
        ).order_by(
            func.min(CompetitorKeywordSnapshot.scanned_at).desc(),
        ).limit(10).all()

        scans = []
        for s in scans_raw:
            # Get domains in this scan
            domains = db.query(
                CompetitorKeywordSnapshot.competitor_domain,
            ).filter(
                CompetitorKeywordSnapshot.scan_id == s.scan_id,
            ).distinct().all()

            scans.append({
                "scan_id": s.scan_id,
                "scanned_at": s.scanned_at.isoformat() if s.scanned_at else "",
                "total_keywords": s.total_keywords,
                "domains": [d[0] for d in domains],
            })

        # Compare latest 2 scans
        changes = []
        new_count = lost_count = improved_count = declined_count = 0

        if len(scans) >= 2:
            latest_id = scans[0]["scan_id"]
            prev_id = scans[1]["scan_id"]

            latest_items = db.query(CompetitorKeywordSnapshot).filter(
                CompetitorKeywordSnapshot.scan_id == latest_id,
            ).all()
            prev_items = db.query(CompetitorKeywordSnapshot).filter(
                CompetitorKeywordSnapshot.scan_id == prev_id,
            ).all()

            latest_map = {f"{i.competitor_domain}::{i.keyword}": i for i in latest_items}
            prev_map = {f"{i.competitor_domain}::{i.keyword}": i for i in prev_items}

            # New keywords (in latest but not in prev)
            for key, item in latest_map.items():
                if key not in prev_map:
                    changes.append({
                        "keyword": item.keyword,
                        "competitor_domain": item.competitor_domain,
                        "change_type": "new",
                        "old_position": None,
                        "new_position": item.position,
                        "position_diff": None,
                        "search_volume": item.search_volume,
                        "etv": item.etv,
                    })
                    new_count += 1
                else:
                    old_pos = prev_map[key].position
                    new_pos = item.position
                    diff = old_pos - new_pos
                    if diff > 0:
                        change_type = "improved"
                        improved_count += 1
                    elif diff < 0:
                        change_type = "declined"
                        declined_count += 1
                    else:
                        continue  # no change

                    changes.append({
                        "keyword": item.keyword,
                        "competitor_domain": item.competitor_domain,
                        "change_type": change_type,
                        "old_position": old_pos,
                        "new_position": new_pos,
                        "position_diff": diff,
                        "search_volume": item.search_volume,
                        "etv": item.etv,
                    })

            # Lost keywords (in prev but not in latest)
            for key, item in prev_map.items():
                if key not in latest_map:
                    changes.append({
                        "keyword": item.keyword,
                        "competitor_domain": item.competitor_domain,
                        "change_type": "lost",
                        "old_position": item.position,
                        "new_position": None,
                        "position_diff": None,
                        "search_volume": item.search_volume,
                        "etv": item.etv,
                    })
                    lost_count += 1

        return {
            "success": True,
            "workspace_id": workspace_id,
            "scans": scans,
            "changes": changes,
            "new_keywords": new_count,
            "lost_keywords": lost_count,
            "improved_keywords": improved_count,
            "declined_keywords": declined_count,
        }

    finally:
        db.close()

async def enhance_kd_score(keyword: str, base_kd: float | None, language: str = "vi") -> dict:
    """Evaluate enhanced KD using Gemini and Top SERP results."""
    from app.services.serp_analysis import get_serp_overview
    
    serp_data = await get_serp_overview(keyword, language=language)
    top_results = serp_data.get("results", [])[:10]
    
    if not top_results:
        return {
            "enhanced_kd": base_kd or 50,
            "breakdown": {"competition": "Medium", "content_quality": "Unknown", "authority": "Unknown"},
            "reason": "Không tìm thấy dữ liệu SERP để phân tích."
        }
        
    serp_text = f"Keyword: {keyword}\nBase DataForSEO KD: {base_kd or 'N/A'}\n\nTop 10 SERP:\n"
    for r in top_results:
        serp_text += f"- Rank {r.get('rank')}: {r.get('title')} ({r.get('url')})\n"
        
    prompt = f"""Bạn là một chuyên gia đánh giá độ khó từ khóa (Keyword Difficulty) SEO.
Nhiệm vụ của bạn là đưa ra mức điểm Enhanced KD (0-100) chính xác hơn so với Base KD bằng cách quan sát Top 10 đối thủ.
1. Nếu đối thủ toàn là site lớn (Shopee, Wikipedia, Zing, VNExpress), Authority rất cao -> Tăng KD!
2. Nếu đối thủ là các forum, bài viết sơ sài, tiêu đề lệch intent -> Giảm KD!
3. Kết hợp với Base KD (nếu có).

DỮ LIỆU ĐẦU VÀO:
{serp_text}

Trình bày đầu ra BẰNG MỘT OBJECT JSON THEO CẤU TRÚC SAU:
{{
  "enhanced_kd": 75,
  "breakdown": {{
    "competition": "High",
    "content_quality": "High",
    "authority": "Very High"
  }},
  "reason": "Top 10 toàn các báo lớn và sàn TMĐT, rất khó cạnh tranh."
}}
KHÔNG trả về văn bản nào khác.
"""
    
    try:
        raw_json = await _call_gemini(prompt)
        data = _extract_json(raw_json)
        return data
    except Exception as e:
        logger.error(f"Enhanced KD AI err: {e}")
        return {
            "enhanced_kd": base_kd or 50,
            "breakdown": {"competition": "Medium", "content_quality": "Medium", "authority": "Medium"},
            "reason": f"AI Error: Lỗi phân tích ({str(e)})"
        }


# ══════════════════════════════════════════════════════════════════════
#  Keyword-First Ads Lookup
# ══════════════════════════════════════════════════════════════════════

async def fetch_keyword_ads_lookup(request) -> dict:
    """
    Tìm tất cả domain đang chạy Google Ads cho 1 keyword cụ thể.
    Dùng DataForSEO SERP API để lấy kết quả paid real-time.
    """
    from datetime import datetime, timezone
    from app.services.dataforseo_service import dataforseo_service

    if not dataforseo_service._configured:
        raise ValueError("DataForSEO chưa cấu hình — thêm DATAFORSEO_LOGIN/PASSWORD vào .env")

    now = datetime.now(timezone.utc)

    result = await dataforseo_service.get_keyword_advertisers(
        keyword=request.keyword,
        location_code=request.location_code,
        language_code=request.language_code,
    )

    return {
        "success": True,
        "keyword": result.get("keyword", request.keyword),
        "advertisers": result.get("advertisers", []),
        "total_count": result.get("total_count", 0),
        "scanned_at": now.isoformat(),
    }
