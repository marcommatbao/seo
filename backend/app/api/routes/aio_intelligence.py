"""
GenSeo AI — AIO Intelligence API Routes  ★  Module 11E
=======================================================
Endpoints:
  POST /api/v1/aio/analyze          — single keyword (async background)
  POST /api/v1/aio/batch            — batch keywords (runs sequentially)
  GET  /api/v1/aio/results          — list results for workspace
  GET  /api/v1/aio/results/{id}     — single result detail
  DELETE /api/v1/aio/results/{id}   — delete one analysis
  GET  /api/v1/aio/export/excel     — export all results to Excel
  POST /api/v1/aio/to-content-engine/{id} — 1-click → Content Engine draft
"""

from __future__ import annotations

import io
import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import (
    require_workspace_access, assert_workspace_access, get_current_active_user,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# ─── Schemas ─────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    workspace_id: int
    keyword: str = Field(..., min_length=1, max_length=500)
    location_code: int = 2704       # Vietnam default
    language_code: str = "vi"


class BatchAnalyzeRequest(BaseModel):
    workspace_id: int
    keywords: list[str] = Field(..., min_length=1, max_items=50)
    location_code: int = 2704
    language_code: str = "vi"


class ToContentEngineRequest(BaseModel):
    workspace_id: int


class OptimizeRequest(BaseModel):
    workspace_id: int
    keyword: str = Field(..., min_length=1, max_length=500)
    analysis_id: Optional[int] = None
    target_url: Optional[str] = None
    article_id: Optional[str] = None
    location_code: int = 2704
    language_code: str = "vi"


# ─── Background runner ───────────────────────────────────────

async def _run_pipeline(analysis_id: int, keyword: str, workspace_id: int,
                        location_code: int, language_code: str):
    from app.services.aio_intelligence_service import AIOIntelligenceService
    try:
        await AIOIntelligenceService.run_analysis(
            analysis_id, keyword, workspace_id, location_code, language_code
        )
    except Exception as e:
        logger.error("Background AIO pipeline failed id=%d: %s", analysis_id, e)


# ─── Routes ──────────────────────────────────────────────────

@router.post("/analyze")
async def analyze_keyword(
    req: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Trigger AIO Intelligence analysis for a single keyword.
    Returns immediately with analysis_id; pipeline runs in background.
    Poll GET /results/{id} for status updates.
    """
    assert_workspace_access(req.workspace_id, current_user)
    from app.models.geo_intelligence import GEOAnalysis

    analysis = GEOAnalysis(
        workspace_id=req.workspace_id,
        keyword=req.keyword.strip(),
        location_code=req.location_code,
        language_code=req.language_code,
        status="running",
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    background_tasks.add_task(
        _run_pipeline,
        analysis.id, req.keyword.strip(),
        req.workspace_id, req.location_code, req.language_code,
    )

    return {
        "analysis_id": analysis.id,
        "keyword": req.keyword,
        "status": "running",
        "message": "Phân tích đã bắt đầu. Kiểm tra kết quả tại GET /aio/results/{id}",
    }


@router.post("/batch")
async def batch_analyze(
    req: BatchAnalyzeRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Analyze multiple keywords sequentially.
    Synchronous — waits for all to complete (up to 50 keywords).
    Use for small batches; large batches should use Celery (future).
    """
    assert_workspace_access(req.workspace_id, current_user)
    from app.services.aio_intelligence_service import AIOIntelligenceService

    keywords = [k.strip() for k in req.keywords if k.strip()]
    if not keywords:
        raise HTTPException(status_code=400, detail="Danh sách keyword trống")
    if len(keywords) > 50:
        raise HTTPException(status_code=400, detail="Tối đa 50 keywords mỗi batch")

    try:
        results = await AIOIntelligenceService.run_batch(
            keywords, req.workspace_id, req.location_code, req.language_code
        )
        return {
            "total": len(keywords),
            "completed": sum(1 for r in results if r.get("status") == "completed"),
            "failed": sum(1 for r in results if r.get("status") == "failed"),
            "results": results,
        }
    except Exception as e:
        logger.error("Batch analyze error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/results")
def list_results(
    workspace_id: int = Depends(require_workspace_access),
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    """List all AIO analyses for a workspace."""
    from app.models.geo_intelligence import GEOAnalysis

    q = db.query(GEOAnalysis).filter(GEOAnalysis.workspace_id == workspace_id)
    if status:
        q = q.filter(GEOAnalysis.status == status)
    total = q.count()
    analyses = q.order_by(GEOAnalysis.created_at.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "items": [
            {
                "id": a.id,
                "keyword": a.keyword,
                "status": a.status,
                "has_ai_overview": a.has_ai_overview,
                "citation_count": a.citation_count,
                "ai_provider": a.ai_provider,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            }
            for a in analyses
        ],
    }


@router.get("/results/{analysis_id}")
def get_result(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get full detail of one AIO analysis including citations."""
    from app.models.geo_intelligence import GEOAnalysis, GEOCitation

    analysis = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis không tìm thấy")
    assert_workspace_access(analysis.workspace_id, current_user)

    citations = (
        db.query(GEOCitation)
        .filter(GEOCitation.analysis_id == analysis_id)
        .order_by(GEOCitation.citation_position)
        .all()
    )

    return {
        "id": analysis.id,
        "keyword": analysis.keyword,
        "workspace_id": analysis.workspace_id,
        "status": analysis.status,
        "has_ai_overview": analysis.has_ai_overview,
        "citation_count": analysis.citation_count,
        "serp_features": analysis.serp_features or [],
        "citations": [
            {
                "id": c.id,
                "position": c.citation_position,
                "domain": c.domain,
                "url": c.url,
                "page_title": c.page_title,
                "word_count": c.word_count,
                "has_tables": c.has_tables,
                "has_lists": c.has_lists,
                "headings": (c.headings or [])[:30],
                "scrape_status": c.scrape_status,
                "content_text": (c.content_text or "")[:1500],
            }
            for c in citations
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
        "created_at": analysis.created_at.isoformat() if analysis.created_at else None,
        "completed_at": analysis.completed_at.isoformat() if analysis.completed_at else None,
    }



@router.delete("/results/{analysis_id}")
def delete_result(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Delete an AIO analysis and its citations."""
    from app.models.geo_intelligence import GEOAnalysis, GEOCitation, GEOOptimizeResult

    analysis = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis không tìm thấy")
    assert_workspace_access(analysis.workspace_id, current_user)

    db.query(GEOOptimizeResult).filter(GEOOptimizeResult.analysis_id == analysis_id).delete()
    db.query(GEOCitation).filter(GEOCitation.analysis_id == analysis_id).delete()
    count = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).delete()
    db.commit()

    if not count:
        raise HTTPException(status_code=404, detail="Analysis không tìm thấy")
    return {"deleted": True}


# ─── Optimize background runner ───────────────────────────────

async def _run_optimize_pipeline(
    optimize_id: int, keyword: str, target_url: str,
    article_id: str, analysis_id: int, workspace_id: int,
):
    from app.services.aio_intelligence_service import AIOIntelligenceService
    try:
        await AIOIntelligenceService.run_optimize_analysis(
            optimize_id, keyword, target_url, article_id, analysis_id, workspace_id
        )
    except Exception as e:
        logger.error("Optimize pipeline failed id=%d: %s", optimize_id, e)


# ─── Optimize routes ──────────────────────────────────────────

@router.post("/optimize")
async def optimize_article(
    req: OptimizeRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Compare target article vs AIO competitors for gap analysis."""
    assert_workspace_access(req.workspace_id, current_user)
    from app.models.geo_intelligence import GEOAnalysis, GEOOptimizeResult

    if not req.target_url and not req.article_id:
        raise HTTPException(status_code=400, detail="Cần target_url hoặc article_id")

    if req.analysis_id:
        analysis = db.query(GEOAnalysis).filter(
            GEOAnalysis.id == req.analysis_id,
            GEOAnalysis.workspace_id == req.workspace_id,
        ).first()
    else:
        analysis = (
            db.query(GEOAnalysis)
            .filter(
                GEOAnalysis.workspace_id == req.workspace_id,
                GEOAnalysis.keyword == req.keyword.strip(),
                GEOAnalysis.status == "completed",
            )
            .order_by(GEOAnalysis.created_at.desc())
            .first()
        )
    if not analysis:
        raise HTTPException(
            status_code=404,
            detail=f"Chưa có phân tích GEO nào hoàn thành cho keyword '{req.keyword}'. Chạy GEO Tấn Công trước.",
        )

    opt = GEOOptimizeResult(
        workspace_id=req.workspace_id,
        analysis_id=analysis.id,
        keyword=req.keyword.strip(),
        target_url=req.target_url,
        article_id=req.article_id,
        status="running",
    )
    db.add(opt)
    db.commit()
    db.refresh(opt)

    background_tasks.add_task(
        _run_optimize_pipeline,
        opt.id, req.keyword.strip(),
        req.target_url or "", req.article_id or "",
        analysis.id, req.workspace_id,
    )

    return {
        "optimize_id": opt.id,
        "keyword": req.keyword,
        "status": "running",
        "message": "Đang phân tích gap. Poll GET /aio/optimize/{id} để xem kết quả.",
    }


@router.get("/optimize/{optimize_id}")
def get_optimize_result(
    optimize_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get result of an optimize run."""
    from app.models.geo_intelligence import GEOOptimizeResult

    opt = db.query(GEOOptimizeResult).filter(GEOOptimizeResult.id == optimize_id).first()
    if not opt:
        raise HTTPException(status_code=404, detail="Optimize result không tìm thấy")
    assert_workspace_access(opt.workspace_id, current_user)

    return {
        "id": opt.id,
        "keyword": opt.keyword,
        "target_url": opt.target_url,
        "article_id": opt.article_id,
        "status": opt.status,
        "error_message": opt.error_message,
        "missing_entities": opt.missing_entities or [],
        "missing_h2_topics": opt.missing_h2_topics or [],
        "schema_suggestions": opt.schema_suggestions or [],
        "faq_suggestions": opt.faq_suggestions or [],
        "gap_checklist": opt.gap_checklist or [],
        "improvement_plan": opt.improvement_plan or "",
        "created_at": opt.created_at.isoformat() if opt.created_at else None,
        "completed_at": opt.completed_at.isoformat() if opt.completed_at else None,
    }


@router.get("/optimize")
def list_optimize_results(
    workspace_id: int = Depends(require_workspace_access),
    keyword: Optional[str] = None,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    """List recent optimize runs for a workspace."""
    from app.models.geo_intelligence import GEOOptimizeResult

    q = db.query(GEOOptimizeResult).filter(GEOOptimizeResult.workspace_id == workspace_id)
    if keyword:
        q = q.filter(GEOOptimizeResult.keyword == keyword)
    results = q.order_by(GEOOptimizeResult.created_at.desc()).limit(limit).all()

    return [
        {
            "id": r.id,
            "keyword": r.keyword,
            "target_url": r.target_url,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in results
    ]


@router.get("/citation-signals/{analysis_id}")
async def get_citation_signals(
    analysis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Gemini: per-citation analysis explaining WHY Google AIO chose each competitor.
    One Gemini call covering all citations — returns list of {domain, reason, key_signals, aio_score}.
    """
    from app.models.geo_intelligence import GEOAnalysis, GEOCitation
    from app.services.aio_intelligence_service import run_citation_signals

    analysis = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis không tìm thấy")
    assert_workspace_access(analysis.workspace_id, current_user)

    # Include all citations that have any content — not just scrape_status="done"
    citations = (
        db.query(GEOCitation)
        .filter(GEOCitation.analysis_id == analysis_id)
        .order_by(GEOCitation.citation_position)
        .all()
    )
    # Filter to those with actual headings or content
    usable = [c for c in citations if (c.headings and len(c.headings) > 0) or c.word_count > 0]

    if not usable:
        return {
            "signals": [],
            "error": "Chưa có dữ liệu scrape (headings/word_count = 0). Các trang đối thủ chưa được scrape thành công.",
        }

    signals = await run_citation_signals(
        analysis.keyword, analysis.aio_text or "", usable
    )
    return {"signals": signals, "citation_count": len(usable)}


@router.post("/score-my-url")
async def score_my_url(
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Scrape user's URL, compute AIO signal score vs competitor average.
    Body: {analysis_id, url}
    """
    from app.models.geo_intelligence import GEOAnalysis, GEOCitation
    from app.services.aio_intelligence_service import score_my_url as _score

    analysis_id = body.get("analysis_id")
    url = (body.get("url") or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="url là bắt buộc")

    analysis = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis không tìm thấy")
    assert_workspace_access(analysis.workspace_id, current_user)

    citations = db.query(GEOCitation).filter(GEOCitation.analysis_id == analysis_id).all()
    result = await _score(url, analysis.keyword, citations)
    return result


@router.post("/aio-snippet-preview")
async def aio_snippet_preview(
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Generate a simulated AIO snippet for user's URL.
    Body: {analysis_id, url}
    """
    from app.models.geo_intelligence import GEOAnalysis
    from app.services.aio_intelligence_service import aio_snippet_preview as _preview

    analysis_id = body.get("analysis_id")
    url = (body.get("url") or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="url là bắt buộc")

    analysis = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis không tìm thấy")
    assert_workspace_access(analysis.workspace_id, current_user)

    result = await _preview(url, analysis.keyword, analysis.aio_text or "")
    return result


@router.get("/export/excel")
def export_excel(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Export all completed AIO analyses to Excel file."""
    from app.models.geo_intelligence import GEOAnalysis, GEOCitation

    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="openpyxl chưa được cài đặt. Thêm 'openpyxl' vào requirements.txt"
        )

    analyses = (
        db.query(GEOAnalysis)
        .filter(
            GEOAnalysis.workspace_id == workspace_id,
            GEOAnalysis.status == "completed",
        )
        .order_by(GEOAnalysis.created_at.desc())
        .all()
    )

    wb = openpyxl.Workbook()

    # ── Sheet 1: Summary ──────────────────────────────────────
    ws1 = wb.active
    ws1.title = "AIO Analysis Summary"
    header_fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    headers = [
        "ID", "Từ Khóa", "Có AI Overview", "Số Citations",
        "Search Intent", "Khoảng Trống Thông Tin",
        "Advice 1", "Advice 2", "Advice 3",
        "AI Provider", "Ngày Phân Tích",
    ]
    for col, h in enumerate(headers, 1):
        cell = ws1.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(wrap_text=True)

    for row, a in enumerate(analyses, 2):
        advice = a.actionable_advice or []
        ws1.cell(row=row, column=1, value=a.id)
        ws1.cell(row=row, column=2, value=a.keyword)
        ws1.cell(row=row, column=3, value="Có" if a.has_ai_overview else "Không")
        ws1.cell(row=row, column=4, value=a.citation_count or 0)
        ws1.cell(row=row, column=5, value=a.search_intent_analysis or "")
        ws1.cell(row=row, column=6, value=a.information_gap or "")
        ws1.cell(row=row, column=7, value=advice[0] if len(advice) > 0 else "")
        ws1.cell(row=row, column=8, value=advice[1] if len(advice) > 1 else "")
        ws1.cell(row=row, column=9, value=advice[2] if len(advice) > 2 else "")
        ws1.cell(row=row, column=10, value=a.ai_provider or "gemini")
        ws1.cell(row=row, column=11, value=a.completed_at.strftime("%d/%m/%Y %H:%M") if a.completed_at else "")

    for col in ws1.columns:
        ws1.column_dimensions[col[0].column_letter].width = 30

    # ── Sheet 2: Citations ────────────────────────────────────
    ws2 = wb.create_sheet("Citations")
    cit_headers = ["Keyword", "Position", "Domain", "URL", "Page Title",
                   "Word Count", "Có Bảng", "Có List", "Scrape Status"]
    for col, h in enumerate(cit_headers, 1):
        cell = ws2.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill

    row = 2
    for a in analyses:
        citations = (
            db.query(GEOCitation)
            .filter(GEOCitation.analysis_id == a.id)
            .order_by(GEOCitation.citation_position)
            .all()
        )
        for c in citations:
            ws2.cell(row=row, column=1, value=a.keyword)
            ws2.cell(row=row, column=2, value=c.citation_position)
            ws2.cell(row=row, column=3, value=c.domain)
            ws2.cell(row=row, column=4, value=c.url)
            ws2.cell(row=row, column=5, value=c.page_title)
            ws2.cell(row=row, column=6, value=c.word_count)
            ws2.cell(row=row, column=7, value="Có" if c.has_tables else "Không")
            ws2.cell(row=row, column=8, value="Có" if c.has_lists else "Không")
            ws2.cell(row=row, column=9, value=c.scrape_status)
            row += 1

    for col in ws2.columns:
        ws2.column_dimensions[col[0].column_letter].width = 25

    # ── Sheet 3: Entities ─────────────────────────────────────
    ws3 = wb.create_sheet("Common Entities")
    ent_headers = ["Keyword", "Entity"]
    for col, h in enumerate(ent_headers, 1):
        cell = ws3.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill

    row = 2
    for a in analyses:
        for entity in (a.common_entities or []):
            ws3.cell(row=row, column=1, value=a.keyword)
            ws3.cell(row=row, column=2, value=entity)
            row += 1

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename=aio_intelligence_ws{workspace_id}.xlsx"
        },
    )


@router.post("/to-content-engine/{analysis_id}")
def push_to_content_engine(
    analysis_id: int,
    req: ToContentEngineRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    1-click: Đẩy kết quả phân tích AIO sang Content Engine làm Article draft.
    Điền sẵn: keyword, search_intent, actionable_advice làm brief cho AI writer.
    """
    from app.models.geo_intelligence import GEOAnalysis
    from app.models.article import Article

    analysis = db.query(GEOAnalysis).filter(GEOAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis không tìm thấy")
    # Read-side: the analysis (and its GEO content) belongs to analysis.workspace_id.
    assert_workspace_access(analysis.workspace_id, current_user)
    # Write-side: the new Article is created under req.workspace_id — a client
    # could otherwise pull data from one workspace into an Article under a
    # DIFFERENT workspace_id. Require the caller to have access to that target
    # workspace too, and it must actually match where the analysis came from.
    assert_workspace_access(req.workspace_id, current_user)
    if req.workspace_id != analysis.workspace_id:
        raise HTTPException(
            status_code=400,
            detail="workspace_id không khớp với workspace của analysis",
        )
    if analysis.status != "completed":
        raise HTTPException(status_code=400, detail="Analysis chưa hoàn thành")

    advice_text = "\n".join(
        f"- {a}" for a in (analysis.actionable_advice or [])
    )
    entities_text = ", ".join(analysis.common_entities or [])

    brief_content = (
        f"### GEO Intelligence Brief — Từ khóa: {analysis.keyword}\n\n"
        f"**Search Intent Analysis:**\n{analysis.search_intent_analysis}\n\n"
        f"**Common Entities cần đề cập:**\n{entities_text}\n\n"
        f"**Content Structure cần có:**\n{analysis.content_structure}\n\n"
        f"**Information Gap (điểm khác biệt):**\n{analysis.information_gap}\n\n"
        f"**Action Plan 3 bước:**\n{advice_text}\n"
    )

    # search_intent column is VARCHAR(50) — truncate to fit
    intent_short = (analysis.search_intent_analysis or "")[:50]

    article = Article(
        workspace_id=req.workspace_id,
        title=f"[GEO] {analysis.keyword}",
        primary_keyword=(analysis.keyword or "")[:255],
        search_intent=intent_short,
        meta_description=brief_content[:500],
        content_html=f"<pre>{brief_content}</pre>",
        status="draft",
    )
    db.add(article)
    db.commit()
    db.refresh(article)

    return {
        "article_id": article.id,
        "keyword": analysis.keyword,
        "message": "Đã tạo Article draft trong Content Engine. Mở AI Writer để generate bài.",
    }
