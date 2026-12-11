"""
GenSeo AI — AI Visibility API Routes
======================================
Endpoints for AI Visibility monitoring in GEO Monitor.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.schemas.ai_visibility import AIVisibilityScanRequest
from app.schemas.aio_pilot import PilotPreview
from app.services.ai_visibility_service import ai_visibility_service
from app.models.auth import User
from app.middleware.auth_middleware import (
    require_workspace_access, assert_workspace_access, get_current_active_user,
)

import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/geo/visibility", tags=["GEO - AI Visibility"])


@router.get("/pilot/manifest", response_model=PilotPreview)
def get_pilot_manifest(workspace_id: int = Depends(require_workspace_access)):
    """Read-only proposed matbao.net cohort. No execution, storage or paid calls."""
    if workspace_id <= 0:
        raise HTTPException(status_code=422, detail="workspace_id must be positive")
    from app.services.aio_pilot import preview
    return preview(workspace_id)


@router.get("/pilot/budget")
def get_pilot_budget(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Read current Vietnam calendar month; no lazy initialization or execution."""
    if workspace_id <= 0:
        raise HTTPException(status_code=422, detail="workspace_id must be positive")
    from datetime import datetime, timezone
    from app.services.aio_pilot_budget import month_at, read
    month = month_at(datetime.now(timezone.utc))
    budget = read(db, workspace_id, month)
    return {"workspace_id": workspace_id, "month": month,
            "timezone": "Asia/Ho_Chi_Minh", "currency": "USD",
            "unit": "micro_usd", "budget": budget,
            "status": "NOT_ACTIVATED", "paid_execution_available": False,
            "legacy_scans_protected": False}


@router.post("/scan")
async def scan_visibility(
    request: AIVisibilityScanRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Run full AI Visibility scan across all providers."""
    assert_workspace_access(request.workspace_id, current_user, db)
    if request.workspace_id <= 0:
        raise HTTPException(status_code=422, detail="workspace_id must be positive")
    from app.models.workspace import Workspace
    if db.query(Workspace.id).filter(Workspace.id == request.workspace_id).first() is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    try:
        from app.core.geo_scan_context import geo_scan_scope
        with geo_scan_scope(request.workspace_id, db):
            # Get domain from workspace if not provided
            domain = request.domain
            if not domain:
                from app.models.workspace import Workspace
                ws = db.query(Workspace).filter(Workspace.id == request.workspace_id).first()
                if ws and ws.site_url:
                    domain = ws.site_url.replace("https://", "").replace("http://", "").split("/")[0]

            # Cost control: default to the cheap engines (AI Overview + Gemini);
            # only fan out to OpenAI + Perplexity when the user ticks "full scan".
            engines = None if request.full_scan else ["ai_overview", "gemini"]

            result = await ai_visibility_service.scan_visibility(
                workspace_id=request.workspace_id,
                brand_name=request.brand_name,
                domain=domain,
                prompts=request.prompts,
                auto_generate_prompts=request.auto_generate_prompts,
                industry=request.industry,
                competitors=request.competitors,
                engines=engines,
                db=db,
            )
            return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"AI Visibility scan error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/overview")
async def get_overview(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Get latest AI Visibility overview from cached DB data."""
    result = ai_visibility_service.get_latest_overview(workspace_id, db)
    if not result:
        return {
            "workspace_id": workspace_id,
            "visibility_score": None,
            "geo_score": None,
            "scores_available": False,
            "measurement_complete": False,
            "measurement_coverage": {"valid_count": 0, "missing_count": 0, "error_count": 0,
                                     "feature_valid_count": 0, "citation_valid_count": 0, "mention_valid_count": 0},
            "total_mentions": 0,
            "total_citations": 0,
            "cited_pages_count": 0,
            "distribution_by_llm": [],
            "topics": [],
            "results": [],
            "total_prompts_scanned": 0,
            "error": "Chưa có dữ liệu. Nhấn 'Scan AI Visibility' để bắt đầu."
        }
    return result


@router.get("/topics")
async def get_topics(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Get topic analysis for AI Visibility."""
    from app.models.ai_visibility import AIVisibilityTopic, AIVisibilitySnapshot
    from sqlalchemy import desc

    snapshot = (
        db.query(AIVisibilitySnapshot)
        .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
        .order_by(desc(AIVisibilitySnapshot.scan_date))
        .first()
    )
    if not snapshot:
        return []

    topics = db.query(AIVisibilityTopic).filter(
        AIVisibilityTopic.snapshot_id == snapshot.id
    ).order_by(AIVisibilityTopic.visibility_score.desc()).all()

    # Lượt tìm của chủ đề tính lại từ lượt tìm THẬT từng prompt (DataForSEO) đã lưu.
    # Không dùng cột ai_volume cũ: các lần quét trước 09-11-2026 lưu số Gemini tự ước tính.
    from app.models.ai_visibility import AIVisibilityResult
    measured: dict[str, int] = {}
    for prompt, vol in (db.query(AIVisibilityResult.prompt, AIVisibilityResult.search_volume)
                        .filter(AIVisibilityResult.snapshot_id == snapshot.id).all()):
        if vol:  # 0/NULL ở dữ liệu cũ không phân biệt được "đo được 0" với "chưa đo"
            measured[prompt] = vol

    def _topic_volume(t):
        vols = [measured[p] for p in (t.topic_prompts or []) if p in measured]
        return sum(vols) if vols else None

    return [
        {
            "topic_name": t.topic_name,
            "topic_name_vi": t.topic_name_vi,
            "visibility_score": t.visibility_score,
            "your_mentions": t.your_mentions,
            "competitor_mentions": t.competitor_mentions,
            "ai_volume": _topic_volume(t),
            "ai_volume_source": "dataforseo_search_volume",
            "prompts_count": t.prompts_count,
            "topic_prompts": t.topic_prompts or [],
            "intent_distribution": t.intent_distribution,
        } for t in topics
    ]


@router.get("/aio-keywords")
async def get_aio_keywords(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Return all prompts checked against Google AI Overview, sorted by priority (volume × AIO × gap)."""
    from app.models.ai_visibility import AIVisibilityResult, AIVisibilitySnapshot
    from sqlalchemy import desc

    snapshot = (
        db.query(AIVisibilitySnapshot)
        .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
        .order_by(desc(AIVisibilitySnapshot.scan_date))
        .first()
    )
    if not snapshot:
        return []

    aio_results = db.query(AIVisibilityResult).filter(
        AIVisibilityResult.snapshot_id == snapshot.id,
        AIVisibilityResult.platform == "ai_overview",
    ).all()

    from app.services.aio_integrity import keyword_row
    rows = [keyword_row(r) for r in aio_results]
    for row in rows:
        present = row["has_ai_overview"]
        row["priority_score"] = (round(row["search_volume"] * (1.5 if present else 0.3)
            * (0.6 if row["is_cited"] else 1.0))
            if present is not None and row["is_cited"] is not None else None)
    rows.sort(key=lambda x: (x["has_ai_overview"] is not True, -(x["priority_score"] or 0)))
    return rows


@router.get("/history")
async def get_history(
    workspace_id: int = Depends(require_workspace_access),
    days: int = Query(30, ge=7, le=180),
    db: Session = Depends(get_db),
):
    """Get historical visibility data for line chart."""
    return ai_visibility_service.get_history(workspace_id, days, db)


@router.get("/suggest-prompts")
async def suggest_prompts(
    brand: str = Query(...),
    industry: str = Query(""),
):
    """Suggest popular AI prompts for user's brand in Vietnamese."""
    prompts = await ai_visibility_service.suggest_prompts(industry, brand)
    return {"prompts": prompts}


# ══════════════════════════════════════════════════════════════════════
#  Phase 3 Actions
# ══════════════════════════════════════════════════════════════════════

@router.post("/toggle-monitor")
async def toggle_monitor(
    workspace_id: int = Depends(require_workspace_access),
    prompt: str = Query(...),
    db: Session = Depends(get_db),
):
    """Toggle monitoring status for a specific prompt."""
    from app.models.ai_visibility import AIVisibilityPromptConfig

    existing = db.query(AIVisibilityPromptConfig).filter(
        AIVisibilityPromptConfig.workspace_id == workspace_id,
        AIVisibilityPromptConfig.prompt == prompt,
    ).first()

    if existing:
        # Toggle is_active
        existing.is_active = not existing.is_active
        status = existing.is_active
    else:
        # Create new monitored prompt
        new_config = AIVisibilityPromptConfig(
            workspace_id=workspace_id,
            prompt=prompt,
            is_active=True,
        )
        db.add(new_config)
        status = True

    db.commit()
    return {"prompt": prompt, "is_monitored": status}


@router.get("/monitored-prompts")
async def get_monitored_prompts(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Get list of monitored prompts for a workspace."""
    from app.models.ai_visibility import AIVisibilityPromptConfig

    configs = db.query(AIVisibilityPromptConfig).filter(
        AIVisibilityPromptConfig.workspace_id == workspace_id,
        AIVisibilityPromptConfig.is_active == True,
    ).all()

    return [{"prompt": c.prompt, "is_active": c.is_active} for c in configs]


@router.post("/generate-brief")
async def generate_brief(
    workspace_id: int = Depends(require_workspace_access),
    prompt: str = Query(...),
    brand: str = Query(""),
    industry: str = Query(""),
):
    """Generate a GEO-optimized content brief from a prompt using Gemini."""
    from app.config import get_settings
    settings = get_settings()

    try:
        from google import genai
        from google.genai import types

        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)

        system_prompt = f"""Bạn là một chuyên gia SEO và Content Marketing cao cấp. Hãy tạo một Content Brief (dàn ý viết bài) chuẩn GEO (Generative Engine Optimization) cho câu hỏi/keyword dưới đây.

Thương hiệu: {brand or 'N/A'}
Ngành nghề: {industry or 'N/A'}

Yêu cầu:
1. Đề xuất Title (H1) tối ưu cho cả SEO truyền thống và AI
2. Đề xuất Meta Description
3. Dàn ý gồm 5-8 mục H2/H3 dạng câu hỏi (Q&A format) để AI dễ trích xuất
4. Mỗi H2/H3 kèm gợi ý nội dung ngắn (2-3 bullet points)
5. Đề xuất Schema Markup nên dùng (FAQPage, HowTo, Article...)
6. Đề xuất Direct Answer Snippet (đoạn trả lời trực tiếp 50-80 từ nên đặt đầu bài)
7. Gợi ý Internal/External link

Trả về dạng Markdown có format đẹp.
"""

        response = await client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=f"Tạo Content Brief cho keyword/prompt: \"{prompt}\"",
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                system_instruction=system_prompt,
                temperature=0.6,
                max_output_tokens=3000,
            ),
        )

        return {
            "prompt": prompt,
            "brief": response.text,
            "model": settings.GEMINI_MODEL,
        }
    except Exception as e:
        logger.error(f"Brief generation error: {e}")
        raise HTTPException(status_code=500, detail=f"Lỗi tạo Content Brief: {str(e)}")


@router.get("/find-contacts")
async def find_contacts(domain: str = Query(...)):
    """Scrape contact information (email, phone, social) from a domain."""
    from app.services.contact_finder import contact_finder_service

    try:
        result = await contact_finder_service.find_contacts(domain)
        return result
    except Exception as e:
        logger.error(f"Contact finder error for {domain}: {e}")
        raise HTTPException(status_code=500, detail=f"Lỗi tìm liên hệ: {str(e)}")


@router.get("/heatmap-history")
async def get_heatmap_history(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Get heatmap data grouped by scan date for historical comparison."""
    from app.models.ai_visibility import AIVisibilityHeatmap, AIVisibilitySnapshot

    snapshots = (
        db.query(AIVisibilitySnapshot)
        .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
        .order_by(AIVisibilitySnapshot.scan_date.desc())
        .limit(10)
        .all()
    )

    if not snapshots:
        return {"scans": []}

    result_scans = []
    for snap in snapshots:
        heatmap_rows = (
            db.query(AIVisibilityHeatmap)
            .filter(AIVisibilityHeatmap.snapshot_id == snap.id)
            .all()
        )

        cells = []
        for row in heatmap_rows:
            cells.append({
                "topic_name": row.topic_name,
                "competitor_name": row.competitor_name,
                "overlap_count": row.overlap_count,
                "your_brand_count": row.your_brand_count,
            })

        result_scans.append({
            "snapshot_id": snap.id,
            "scan_date": snap.scan_date.isoformat() if snap.scan_date else None,
            "brand_name": snap.brand_name,
            "cells": cells,
        })

    return {"scans": result_scans}


@router.get("/ads-intelligence")
async def get_ads_intelligence(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Get competitor ads data for Ads Intelligence Dashboard."""
    from app.models.competitor_keywords import CompetitorAdsSnapshot

    ads = (
        db.query(CompetitorAdsSnapshot)
        .filter(CompetitorAdsSnapshot.workspace_id == workspace_id)
        .order_by(CompetitorAdsSnapshot.scanned_at.desc())
        .limit(200)
        .all()
    )

    if not ads:
        return {
            "total_ad_keywords": 0,
            "avg_cpc": 0,
            "total_estimated_spend": 0,
            "keywords": [],
            "scan_timeline": [],
        }

    # Aggregate metrics
    total_keywords = len(ads)
    total_cpc = sum(a.cpc or 0 for a in ads)
    avg_cpc = round(total_cpc / max(total_keywords, 1), 2)
    total_spend = sum((a.cpc or 0) * (a.search_volume or 0) for a in ads)

    # Group by scan_id for timeline
    scan_groups: dict = {}
    for a in ads:
        sid = a.scan_id
        if sid not in scan_groups:
            scan_groups[sid] = {
                "scan_id": sid,
                "date": a.scanned_at.isoformat() if a.scanned_at else None,
                "keyword_count": 0,
                "total_spend": 0,
            }
        scan_groups[sid]["keyword_count"] += 1
        scan_groups[sid]["total_spend"] += (a.cpc or 0) * (a.search_volume or 0)

    keywords_list = []
    for a in ads[:100]:  # top 100
        keywords_list.append({
            "keyword": a.keyword,
            "competitor_domain": a.competitor_domain,
            "ad_position": a.ad_position,
            "search_volume": a.search_volume,
            "cpc": a.cpc,
            "search_intent": a.search_intent,
            "title": a.title,
            "description": a.description,
            "landing_url": a.landing_url,
            "scanned_at": a.scanned_at.isoformat() if a.scanned_at else None,
        })

    return {
        "total_ad_keywords": total_keywords,
        "avg_cpc": avg_cpc,
        "total_estimated_spend": round(total_spend, 2),
        "keywords": keywords_list,
        "scan_timeline": list(scan_groups.values()),
    }


from app.models.ai_visibility import GEOSavedPromptSet
from app.schemas.geo_prompt_sets import SavedPromptSetCreate


def _prompt_set_workspace(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    if workspace_id <= 0:
        raise HTTPException(status_code=422, detail="workspace_id must be positive")
    from app.models.workspace import Workspace
    if db.query(Workspace.id).filter(Workspace.id == workspace_id).first() is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return workspace_id


def _prompt_set_view(row):
    return {"id": row.id, "workspace_id": row.workspace_id,
            "name": row.name, "prompts": row.prompts}


@router.get("/prompt-sets")
def list_prompt_sets(workspace_id: int = Depends(_prompt_set_workspace), db: Session = Depends(get_db)):
    return [_prompt_set_view(row) for row in db.query(GEOSavedPromptSet).filter_by(
        workspace_id=workspace_id).order_by(GEOSavedPromptSet.name, GEOSavedPromptSet.id).all()]


@router.post("/prompt-sets", status_code=201)
def create_prompt_set(request: SavedPromptSetCreate,
                      workspace_id: int = Depends(_prompt_set_workspace), db: Session = Depends(get_db)):
    from uuid import uuid4
    row = GEOSavedPromptSet(id=str(uuid4()), workspace_id=workspace_id,
                            name=request.name, prompts=request.prompts)
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except Exception:
        db.rollback()
        raise
    return _prompt_set_view(row)


@router.delete("/prompt-sets/{set_id}")
def delete_prompt_set(set_id: str, workspace_id: int = Depends(_prompt_set_workspace), db: Session = Depends(get_db)):
    row = db.query(GEOSavedPromptSet).filter_by(id=set_id, workspace_id=workspace_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Prompt set not found")
    db.delete(row)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"deleted": set_id}

# Registration through the existing router, including immutable dataset models.
from app.geo_evaluations.routes import router as geo_evaluations_router
router.include_router(geo_evaluations_router)

# Internal aggregate CDP evidence: no publishing or generation integration.
from app.cdp.routes import router as cdp_router
router.include_router(cdp_router)
