"""
GenSeo AI — AI Overview Defense Routes  ★  Module 11 v2.0
============================================================
11A: Impact  |  11B: Citation  |  11C: Zero-Click  |  11D: Entity
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.models.ai_defense import (
    AIOverviewImpact, CitationOptimization, ZeroClickKeyword, EntityAuthority,
)
from app.schemas.ai_defense import (
    AIOverviewAnalysisRequest, CitationAnalyzeRequest, CitationAutoFixRequest,
    ZeroClickAnalyzeRequest, EntityCreateRequest, EntityCheckRequest,
)
from app.services.ai_defense_service import (
    AIOverviewImpactService, CitationOptimizerService,
    ZeroClickStrategyService, EntityAuthorityService,
)
from app.models.auth import User
from app.middleware.auth_middleware import (
    require_workspace_access, assert_workspace_access, get_current_active_user,
)

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ═══════════════════════════════════════════════════════════════
# 11A — AI Overview Impact Detector
# ═══════════════════════════════════════════════════════════════

@router.post("/impact/analyze")
async def analyze_impact(
    data: AIOverviewAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Scan GSC data + Gemini AI to detect keywords impacted by AI Overviews."""
    assert_workspace_access(data.workspace_id, current_user)
    return await AIOverviewImpactService.analyze_workspace(
        data.workspace_id, data.date_range_days, data.min_impressions, db
    )


@router.get("/impact/results")
def get_impact_results(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    results = db.query(AIOverviewImpact).filter(
        AIOverviewImpact.workspace_id == workspace_id
    ).order_by(AIOverviewImpact.traffic_lost_estimate.desc()).all()

    return [
        {
            "id": r.id,
            "keyword": r.keyword,
            "url": r.url,
            "impressions": r.impressions_current,
            "clicks": r.clicks_current,
            "ctr_current": r.ctr_current,
            "ctr_previous": r.ctr_previous,
            "ctr_drop_pct": r.ctr_drop_pct,
            "position": r.position_current,
            "has_ai_overview": r.has_ai_overview,
            # Provenance — FE dùng để hiện badge "verified real data" (DataForSEO)
            # thay vì ước tính Gemini. Thiếu các field này thì dữ liệu thật và
            # dữ liệu ước tính trông y hệt nhau trên UI.
            "data_source": r.data_source,
            "is_brand_cited": r.is_brand_cited,
            "ai_overview_references": r.ai_overview_references or [],
            "ai_overview_source_count": r.ai_overview_source_count,
            "traffic_lost_estimate": r.traffic_lost_estimate,
            "severity": r.severity,
        }
        for r in results
    ]


@router.get("/impact/summary")
def get_impact_summary(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    results = db.query(AIOverviewImpact).filter(
        AIOverviewImpact.workspace_id == workspace_id
    ).all()
    if not results:
        return {"total_keywords_analyzed": 0}

    return {
        "total_keywords_analyzed": len(results),
        "keywords_with_ai_overview": sum(1 for r in results if r.has_ai_overview),
        "keywords_with_ctr_drop": sum(1 for r in results if (r.ctr_drop_pct or 0) < -2),
        "total_traffic_lost": sum(r.traffic_lost_estimate or 0 for r in results),
        "total_revenue_impact": round(sum(r.traffic_lost_estimate or 0 for r in results) * 0.5, 2),
        "severity_breakdown": {
            "critical": sum(1 for r in results if r.severity == "critical"),
            "high": sum(1 for r in results if r.severity == "high"),
            "medium": sum(1 for r in results if r.severity == "medium"),
            "low": sum(1 for r in results if r.severity == "low"),
        },
    }


# ═══════════════════════════════════════════════════════════════
# 11B — AI Citation Optimizer
# ═══════════════════════════════════════════════════════════════

@router.post("/citation/analyze")
async def analyze_citation(
    data: CitationAnalyzeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Crawl URL + Gemini AI to analyze citation readiness."""
    assert_workspace_access(data.workspace_id, current_user)
    return await CitationOptimizerService.analyze_url(data.workspace_id, data.url, data.keyword, db)


@router.get("/citation/results")
def get_citation_results(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    results = db.query(CitationOptimization).filter(
        CitationOptimization.workspace_id == workspace_id
    ).order_by(CitationOptimization.citation_readiness_score).all()

    return [
        {
            "id": r.id,
            "url": r.url,
            "keyword": r.keyword,
            "page_title": r.page_title,
            "citation_readiness_score": r.citation_readiness_score,
            "has_direct_answer": r.has_direct_answer,
            "has_faq_schema": r.has_faq_schema,
            "has_definition_box": r.has_definition_box,
            "has_authoritative_sources": r.has_authoritative_sources,
            "has_eeat_signals": r.has_eeat_signals,
            "has_table_data": r.has_table_data,
            "has_list_format": r.has_list_format,
            "has_recent_update": r.has_recent_update,
            "currently_cited": r.currently_cited,
            "cited_competitors": r.cited_competitors,
            "auto_fix_applied": r.auto_fix_applied,
        }
        for r in results
    ]


@router.post("/citation/auto-fix")
async def auto_fix_citation(
    data: CitationAutoFixRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    opt = db.query(CitationOptimization).filter(
        CitationOptimization.id == data.optimization_id
    ).first()
    if not opt:
        raise HTTPException(status_code=404, detail="Optimization không tìm thấy")
    assert_workspace_access(opt.workspace_id, current_user)
    return await CitationOptimizerService.auto_fix(data.optimization_id, data.fix_types, db)


@router.get("/citation/checklist")
def get_checklist():
    return CitationOptimizerService.CHECKLIST


# ═══════════════════════════════════════════════════════════════
# 11C — Zero-Click Strategy Builder
# ═══════════════════════════════════════════════════════════════

@router.post("/zero-click/analyze")
async def analyze_zero_click(
    data: ZeroClickAnalyzeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Analyze keywords for zero-click risk using GSC + Gemini AI."""
    assert_workspace_access(data.workspace_id, current_user)
    return await ZeroClickStrategyService.analyze_keywords(data.workspace_id, data.keywords, db)


@router.get("/zero-click/results")
def get_zero_click_results(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    results = db.query(ZeroClickKeyword).filter(
        ZeroClickKeyword.workspace_id == workspace_id
    ).order_by(ZeroClickKeyword.opportunity_score.desc()).all()

    return [
        {
            "id": r.id,
            "keyword": r.keyword,
            "search_volume": r.search_volume,
            "intent_type": r.intent_type,
            "has_ai_overview": r.has_ai_overview,
            "has_featured_snippet": r.has_featured_snippet,
            "has_knowledge_panel": r.has_knowledge_panel,
            "has_paa": r.has_paa,
            # Provenance — PHẠM VI HẸP: data_source == "dataforseo" chỉ khẳng định 4 cờ
            # SERP feature ở trên (has_ai_overview / has_featured_snippet /
            # has_knowledge_panel / has_paa) được ĐO THẬT. search_volume, zero_click_risk,
            # estimated_ctr, recommended_action, opportunity_score LUÔN là ước tính Gemini
            # (không có API volume/CTR nào trong luồng này). FE phải nói rõ phạm vi đó khi
            # hiện chấm xanh — đừng gắn nhãn "dữ liệu thật" cho cả dòng.
            # Lưu ý: ZeroClickKeyword chỉ có data_source; các field is_brand_cited /
            # ai_overview_references / ai_overview_source_count thuộc về
            # AIOverviewImpact, model này không lưu nên không trả ra ở đây.
            "data_source": r.data_source,
            # ai_estimated == False: Gemini lỗi / không trả về keyword này →
            # search_volume, zero_click_risk, estimated_ctr, recommended_action,
            # opportunity_score là HẰNG SỐ mặc định, không phải ước tính của AI.
            # data_source KHÔNG nói được điều này (nó chỉ nói về 4 cờ SERP), nên
            # FE phải dán nhãn riêng cho đúng dòng đó.
            # None = dòng tạo trước khi có cột này (migration backfill DEFAULT TRUE,
            # và nhánh thường vẫn là gọi Gemini thật) → coi như True.
            "ai_estimated": True if r.ai_estimated is None else bool(r.ai_estimated),
            "zero_click_risk": r.zero_click_risk,
            "estimated_ctr": r.estimated_ctr,
            "recommended_action": r.recommended_action,
            "pivot_suggestion": r.pivot_suggestion,
            "opportunity_score": r.opportunity_score,
        }
        for r in results
    ]


@router.get("/zero-click/clusters")
def get_clusters(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    keywords = db.query(ZeroClickKeyword).filter(
        ZeroClickKeyword.workspace_id == workspace_id
    ).all()
    boost = [k for k in keywords if k.recommended_action == "boost"]
    pivot = [k for k in keywords if k.recommended_action == "pivot"]
    depri = [k for k in keywords if k.recommended_action == "deprioritize"]
    keep = [k for k in keywords if k.recommended_action == "keep"]
    return {
        "boost": {"count": len(boost), "keywords": [k.keyword for k in boost]},
        "pivot": {"count": len(pivot), "keywords": [k.keyword for k in pivot]},
        "deprioritize": {"count": len(depri), "keywords": [k.keyword for k in depri]},
        "keep": {"count": len(keep), "keywords": [k.keyword for k in keep]},
    }


# ═══════════════════════════════════════════════════════════════
# 11D — Entity & Brand Authority Builder
# ═══════════════════════════════════════════════════════════════

@router.get("/entity/list")
def list_entities(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    entities = db.query(EntityAuthority).filter(
        EntityAuthority.workspace_id == workspace_id
    ).all()
    return [
        {
            "id": e.id,
            "entity_name": e.entity_name,
            "entity_type": e.entity_type,
            "authority_score": e.authority_score,
            "total_mentions": e.total_mentions,
            "last_checked_at": str(e.last_checked_at) if e.last_checked_at else None,
        }
        for e in entities
    ]


@router.post("/entity/create")
def create_entity(
    data: EntityCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    assert_workspace_access(data.workspace_id, current_user)
    entity = EntityAuthority(
        workspace_id=data.workspace_id,
        entity_name=data.entity_name,
        entity_type=data.entity_type,
    )
    db.add(entity)
    db.commit()
    db.refresh(entity)
    return {
        "id": entity.id,
        "entity_name": entity.entity_name,
        "entity_type": entity.entity_type,
    }


@router.post("/entity/check")
async def check_entity(
    data: EntityCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Check entity authority using real website crawl + Gemini AI."""
    entity = db.query(EntityAuthority).filter(EntityAuthority.id == data.entity_id).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity không tìm thấy")
    assert_workspace_access(entity.workspace_id, current_user)
    return await EntityAuthorityService.check_entity(data.entity_id, data.platforms, db)


@router.get("/entity/{entity_id}/schema")
def get_entity_schema(
    entity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    entity = db.query(EntityAuthority).filter(EntityAuthority.id == entity_id).first()
    if not entity:
        raise HTTPException(status_code=404, detail="Entity không tìm thấy")
    assert_workspace_access(entity.workspace_id, current_user)
    jsonld = EntityAuthorityService.generate_entity_schema(entity_id, db)
    return {"jsonld": jsonld}
