"""
GenSeo AI — Keyword Intelligence API Routes  ★  Module 5 v4.0
================================================================
Endpoints for keyword clustering, content gap analysis,
and internal link mapping.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Optional

from app.models.auth import User
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.schemas.keyword import (
    ContentGapRequest,
    ContentGapResponse,
    CompetitorKeywordsRequest,
    CompetitorKeywordsResponse,
    CompetitorKeywordsHistoryResponse,
    CompetitorAdsKeywordsRequest,
    CompetitorAdsKeywordsResponse,
    KeywordAdsLookupRequest,
    KeywordAdsLookupResponse,
    InternalLinkMapRequest,
    InternalLinkMapResponse,
    KeywordClusterRequest,
    KeywordClusterResponse,
)
from app.services.keyword_intelligence import (
    analyze_content_gap,
    auto_discover_competitors,
    cluster_keywords,
    fetch_competitor_organic_keywords,
    fetch_competitor_ads_keywords,
    fetch_keyword_ads_lookup,
    generate_link_map,
    get_competitor_keywords_history,
)
from app.services.keyword_history import save_run, list_runs, get_run, delete_run

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/cluster", response_model=KeywordClusterResponse)
async def keyword_cluster(
    request: KeywordClusterRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Keyword Clustering — Phân nhóm keywords tự động.

    Input: Danh sách keywords hoặc domain
    Output: Topic Clusters với Pillar + Supporting Content assignment

    Pipeline:
    1. Semantic similarity grouping (AI)
    2. Pillar Content assignment (volume + intent)
    3. Content Type classification
    4. Word Count estimation
    """
    assert_workspace_access(request.workspace_id, current_user)
    try:
        if not request.keywords and not request.domain:
            raise HTTPException(
                status_code=400,
                detail="Cần nhập danh sách keywords hoặc domain để phân tích.",
            )
        result = await cluster_keywords(request)
        _user_email = getattr(current_user, "email", None)
        save_run(
            getattr(request, "workspace_id", None), "cluster",
            params=request, result=result,
            created_by=_user_email,
        )
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Keyword clustering failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Phân tích keyword thất bại: {str(exc)}",
        )


@router.post("/content-gap", response_model=ContentGapResponse)
async def content_gap_analysis(
    request: ContentGapRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Content Gap Analysis — So sánh keyword coverage với đối thủ.

    Output:
    - Content Gap: Keywords đối thủ đang rank mà mình chưa có bài
    - Optimization Gap: Keywords cả hai đang rank nhưng đối thủ cao hơn
    """
    # workspace_id drives the GSC snapshot lookup, the cache key and the
    # history row — it must be one the caller may access.
    assert_workspace_access(getattr(request, "workspace_id", None), current_user)
    try:
        result = await analyze_content_gap(request)
        _user_email = getattr(current_user, "email", None)
        save_run(
            getattr(request, "workspace_id", None), "content_gap",
            params=request, result=result,
            created_by=_user_email,
        )
        return result
    except Exception as exc:
        logger.error("Content gap analysis failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Content gap analysis thất bại",
        )


# ══════════════════════════════════════════════════════════════════════
#  Lịch sử chạy Keyword Intelligence
# ══════════════════════════════════════════════════════════════════════

@router.get("/research-history/{workspace_id}")
async def research_history(
    workspace_id: int = Depends(require_workspace_access),
    action: Optional[str] = Query(None, description="Lọc theo loại: cluster, content_gap…"),
    limit: int = Query(50, ge=1, le=200),
):
    """Danh sách lượt chạy gần nhất — không kèm payload kết quả."""
    return list_runs(workspace_id, action=action, limit=limit)


@router.get("/research-history/{workspace_id}/run/{run_id}")
async def research_history_run(
    run_id: int,
    workspace_id: int = Depends(require_workspace_access),
):
    """Một lượt chạy kèm kết quả đầy đủ, để mở lại trên giao diện."""
    result = get_run(workspace_id, run_id)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result


@router.delete("/research-history/{workspace_id}/run/{run_id}")
async def research_history_delete(
    run_id: int,
    workspace_id: int = Depends(require_workspace_access),
):
    result = delete_run(workspace_id, run_id)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result


@router.post("/auto-competitors")
async def auto_competitors(workspace_id: int = Depends(require_workspace_access)):
    """Auto-discover competitor domains using GSC keywords + Gemini."""
    try:
        competitors = await auto_discover_competitors(workspace_id)
        return {"success": True, "competitors": competitors}
    except Exception as exc:
        logger.error("Auto-competitor discovery failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Tìm đối thủ tự động thất bại: {str(exc)}",
        )


@router.post("/link-map", response_model=InternalLinkMapResponse)
async def internal_link_map(request: InternalLinkMapRequest):
    """
    Internal Link Map — Tạo sơ đồ liên kết nội bộ tối ưu.

    Output:
    - Internal link suggestions (source → target + anchor text)
    - Orphan pages detection
    - Pillar page identification
    """
    try:
        if len(request.urls) < 2:
            raise HTTPException(
                status_code=400,
                detail="Cần ít nhất 2 URLs để tạo sơ đồ internal link.",
            )
        result = await generate_link_map(request)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Link map generation failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Tạo internal link map thất bại: {str(exc)}",
        )


@router.post("/serp-overview")
async def serp_overview(keyword: str, language: str = "vi", country: str = "vn"):
    """
    SERP Overview — Phân tích top 10 Google SERP cho keyword.
    Returns: results, content types, SERP features, difficulty, opportunities.
    """
    try:
        from app.services.serp_analysis import get_serp_overview
        result = await get_serp_overview(keyword, language, country)
        return {"success": True, **result}
    except Exception as exc:
        logger.error("SERP overview failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"SERP overview thất bại: {str(exc)}",
        )


@router.post("/competitor-keywords", response_model=CompetitorKeywordsResponse)
async def competitor_keywords(
    request: CompetitorKeywordsRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Competitor Organic Keywords — Lấy tất cả keyword organic mà đối thủ đang ranking.

    Sử dụng DataForSEO Labs → Ranked Keywords API.
    Hỗ trợ scan nhiều domain → so sánh chéo.
    Lưu snapshot vào DB → so sánh theo tuần.
    """
    assert_workspace_access(request.workspace_id, current_user)
    try:
        if not request.competitor_domains:
            raise HTTPException(
                status_code=400,
                detail="Cần nhập ít nhất 1 domain đối thủ.",
            )
        result = await fetch_competitor_organic_keywords(request)
        _user_email = getattr(current_user, "email", None)
        save_run(
            getattr(request, "workspace_id", None), "competitor_organic",
            params=request, result=result,
            created_by=_user_email,
        )
        return result
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("Competitor keywords failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Scan competitor keywords thất bại: {str(exc)}",
        )


@router.get("/competitor-keywords/history/{workspace_id}",
            response_model=CompetitorKeywordsHistoryResponse)
async def competitor_keywords_history(workspace_id: int = Depends(require_workspace_access)):
    """
    Competitor Keywords History — Lịch sử scan và so sánh keyword mới/mất/tăng/giảm.
    """
    try:
        result = await get_competitor_keywords_history(workspace_id)
        return result
    except Exception as exc:
        logger.error("Competitor keywords history failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Lấy lịch sử scan thất bại: {str(exc)}",
        )

@router.post("/enhance-kd")
async def enhance_kd(request: dict):
    """
    Nâng cấp KD scoring: Kết hợp base KD với phân tích Top SERP thực tế từ Gemini.
    Input: {"keyword": str, "base_kd": float, "language": str}
    """
    keyword = request.get("keyword")
    base_kd = request.get("base_kd")
    language = request.get("language", "vi")
    
    if not keyword:
        raise HTTPException(status_code=400, detail="Missing keyword")
        
    try:
        from app.services.keyword_intelligence import enhance_kd_score
        result = await enhance_kd_score(keyword, base_kd, language)
        return {"success": True, **result}
    except Exception as exc:
        logger.error("Enhance KD failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/competitor-ads-keywords", response_model=CompetitorAdsKeywordsResponse)
async def competitor_ads_keywords(
    request: CompetitorAdsKeywordsRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Competitor Ads Keywords — Lấy tất cả keyword Google Ads mà đối thủ đang chạy.

    Sử dụng DataForSEO Labs → Ranked Keywords API (item_types: ["paid"]).
    Bao gồm AI phân tích chiến lược quảng cáo.

    Output:
    - Danh sách keyword ads per domain
    - Estimated monthly spend per keyword
    - Landing page analysis
    - AI Strategy Insights (Gemini)
    - Cross-competitor: exclusive / battleground keywords
    """
    assert_workspace_access(request.workspace_id, current_user)
    try:
        if not request.competitor_domains:
            raise HTTPException(
                status_code=400,
                detail="Cần nhập ít nhất 1 domain đối thủ.",
            )
        result = await fetch_competitor_ads_keywords(request)
        _user_email = getattr(current_user, "email", None)
        save_run(
            getattr(request, "workspace_id", None), "competitor_ads",
            params=request, result=result,
            created_by=_user_email,
        )
        return result
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("Competitor ads keywords failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Scan competitor ads keywords thất bại: {str(exc)}",
        )


@router.post("/keyword-ads-lookup", response_model=KeywordAdsLookupResponse)
async def keyword_ads_lookup(request: KeywordAdsLookupRequest):
    """
    Keyword-First Ads Lookup — Tìm ai đang chạy Google Ads cho 1 keyword.

    Input: 1 keyword (VD: 'mua tên miền')
    Output: Danh sách domain + ad copy + landing URL đang bidding trên keyword đó.
    """
    try:
        result = await fetch_keyword_ads_lookup(request)
        _user_email = None
        save_run(
            getattr(request, "workspace_id", None), "keyword_ads_lookup",
            params=request, result=result,
            created_by=_user_email,
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("Keyword ads lookup failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Keyword ads lookup thất bại: {str(exc)}",
        )


@router.post("/cannibalization")
async def keyword_cannibalization(
    request: dict,
    current_user: User = Depends(get_current_active_user),
):
    """
    Keyword Cannibalization Detector — Tìm keyword bị trùng lấn giữa nhiều URL.

    Input: {"workspace_id": int, "domain": str}
    Output: List of cannibalized keywords (keyword + competing URLs + recommended action)
    """
    workspace_id = request.get("workspace_id", 1)
    domain = request.get("domain", "")
    if not domain:
        raise HTTPException(status_code=400, detail="Cần nhập domain.")
    assert_workspace_access(workspace_id, current_user)

    try:
        from app.services.keyword_cannibalization import detect_cannibalization
        result = await detect_cannibalization(domain, workspace_id)
        return {"success": True, **result}
    except Exception as exc:
        logger.error("Cannibalization detection failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/classify-intent")
async def classify_keyword_intent(request: dict):
    """
    AI Keyword Intent Classifier — Phân loại intent chính xác hơn (TOFU/MOFU/BOFU).

    Input: {"keywords": [str], "language": str}
    Output: List of {keyword, funnel_stage, search_intent, buyer_readiness, suggested_content_type}
    """
    keywords = request.get("keywords", [])
    language = request.get("language", "vi")
    if not keywords:
        raise HTTPException(status_code=400, detail="Cần nhập keywords.")

    try:
        from app.services.keyword_intent_classifier import classify_intents
        result = await classify_intents(keywords, language)
        return {"success": True, "classifications": result}
    except Exception as exc:
        logger.error("Intent classification failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))
