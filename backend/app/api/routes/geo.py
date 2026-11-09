"""
GenSeo AI — GEO Monitor API Routes  ★  Module 2
==================================================
Endpoints for Generative Engine Optimization monitoring.
"""

from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.article import Article
from app.models.database import get_db
from app.middleware.auth_middleware import assert_workspace_access, get_current_active_user, require_workspace_access
from app.utils.url_validator import safe_fetch
from fastapi import Request
from app.schemas.geo import GEOMonitorRequest, GEOMonitorResponse
from app.services.geo_audit import audit_url_readiness, score_aio_signals_from_html
from app.services.geo_monitor import analyze_geo
from app.core.rate_limiter import limiter
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

router = APIRouter()

class AuditReadinessRequest(BaseModel):
    url: str

@router.post("/analyze", response_model=GEOMonitorResponse)
@limiter.limit("20/minute")
async def geo_analyze(request: Request, payload: GEOMonitorRequest):
    """
    Phân tích GEO cho thương hiệu — 4 chiều:
    1. AI Share of Voice
    2. Citation Quality Audit
    3. Sentiment & Narrative Analysis
    4. GEO Action Plan (30/60/90 ngày)
    """
    try:
        result = await analyze_geo(payload)
        return result
    except Exception as exc:
        logger.error("GEO analysis failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"GEO analysis thất bại: {str(exc)}")

@router.post("/audit-readiness")
async def audit_url_readiness_endpoint(request: AuditReadinessRequest):
    """Thực hiện GEO Readiness Audit (Phase 2)."""
    try:
        result = await audit_url_readiness(request.url)
        if "error" in result:
             raise HTTPException(status_code=400, detail=result["error"])
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("GEO audit failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Lỗi hệ thống: {str(exc)}")

class AuditToContentRequest(BaseModel):
    workspace_id: int
    url: str
    action_plan: List[str]
    title: str = "Imported GEO Article"

@router.post("/audit-to-content")
async def audit_to_content_endpoint(request: AuditToContentRequest, db: Session = Depends(get_db), current_user=Depends(get_current_active_user)):
    """Chuyển đổi Action Plan từ GEO Audit thành Article Draft để tự động sửa chữa."""
    assert_workspace_access(request.workspace_id, current_user)
    try:
        # 1. Fetch URL content
        async with httpx.AsyncClient(timeout=15.0, verify=False) as client:
            resp = await safe_fetch(client, request.url, field_name="url")
            resp.raise_for_status()
            html = resp.text
            
        # Optional: Clean HTML slightly or just store as is
        soup = BeautifulSoup(html, "html.parser")
        # Remove scripts, styles
        for ele in soup(["script", "style", "nav", "footer", "header"]):
            ele.extract()
            
        main_content = soup.find("main") or soup.find("article") or soup.find("body")
        content_html = str(main_content) if main_content else html

        # Create instructions from action plan
        instructions = "### GEO AUTO-FIX ACTION PLAN ###\n" + "\n".join([f"- {a}" for a in request.action_plan])

        # 2. Create Article Draft
        new_article = Article(
            workspace_id=request.workspace_id,
            title=request.title,
            primary_keyword=request.url, # Store URL here for reference
            content_html=content_html,
            search_intent=instructions, # Hack: pack instructions into wait search_intent or meta_description
            meta_description=instructions[:500],
            status="draft"
        )
        db.add(new_article)
        db.commit()
        db.refresh(new_article)
        
        return {"article_id": new_article.id}
        
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=400, detail=f"Không thể tải URL: {exc}")
    except Exception as exc:
        logger.error("Audit to Content failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Lỗi hệ thống: {str(exc)}")


# ── AIO Optimization Score (code-based, no AI cost) ────────────────────

class AIOScoreRequest(BaseModel):
    url: str
    keyword: Optional[str] = None


@router.post("/aio-score")
async def aio_score_endpoint(request: AIOScoreRequest):
    """
    Kiểm tra 7 tín hiệu AIO Optimization cho một URL.
    Pure code-based — không dùng AI, không tốn token.
    Trả về điểm 0-100 và danh sách fix theo độ ưu tiên.
    """
    try:
        async with httpx.AsyncClient(timeout=15.0, verify=False) as client:
            resp = await safe_fetch(
                client, request.url,
                headers={"User-Agent": "Mozilla/5.0 GenSeoBot"},
                field_name="url",
            )
            resp.raise_for_status()
            html = resp.text
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Không thể tải URL: {exc}")

    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""

    try:
        result = score_aio_signals_from_html(html, keyword=request.keyword or "")
    except Exception as exc:
        logger.error("AIO score failed for %s: %s", request.url, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Lỗi phân tích: {str(exc)}")

    return {
        "url": request.url,
        "keyword": request.keyword,
        "title": title,
        **result,
    }


# ── AIO Pattern Analysis — học từ những bài đã được AIO cite ──────────

@router.get("/aio-patterns")
async def aio_patterns_endpoint(
    workspace_id: int = Depends(require_workspace_access),
    days: int = 90,
    db: Session = Depends(get_db),
):
    """
    Phân tích pattern của những URL đã được Google AIO cite.
    Crawl và chấm điểm từng URL đã cite → tìm điểm chung → tạo template.
    """
    from app.models.ai_visibility import AIVisibilityResult

    cutoff = __import__("datetime").datetime.now(__import__("datetime").timezone.utc) - \
             __import__("datetime").timedelta(days=days)

    cited_rows = (
        db.query(AIVisibilityResult)
        .filter(
            AIVisibilityResult.workspace_id == workspace_id,
            AIVisibilityResult.platform == "ai_overview",
            AIVisibilityResult.is_cited == True,
            AIVisibilityResult.citation_url.isnot(None),
            AIVisibilityResult.created_at >= cutoff,
        )
        .order_by(AIVisibilityResult.created_at.desc())
        .limit(20)
        .all()
    )

    if not cited_rows:
        return {
            "workspace_id": workspace_id,
            "cited_urls_found": 0,
            "message": "Chưa có dữ liệu AIO citation. Chạy GEO Monitor scan để thu thập data.",
            "patterns": {},
            "template": [],
        }

    # Crawl + score mỗi cited URL
    scored: list[dict] = []
    async with httpx.AsyncClient(timeout=10.0, verify=False, follow_redirects=True) as client:
        for row in cited_rows:
            url = row.citation_url
            try:
                resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0 GenSeoBot"})
                resp.raise_for_status()
                result = score_aio_signals_from_html(resp.text, keyword=row.prompt or "")
                scored.append({"url": url, "prompt": row.prompt, **result})
            except Exception:
                pass

    if not scored:
        return {
            "workspace_id": workspace_id,
            "cited_urls_found": len(cited_rows),
            "message": "Không crawl được các URL cited (có thể bị block).",
            "patterns": {},
            "template": [],
        }

    # Tổng hợp pattern: tần suất mỗi signal PASSED
    signal_names = [s["signal"] for s in scored[0]["signals"]]
    pass_counts = {name: 0 for name in signal_names}
    avg_score = sum(s["aio_score"] for s in scored) / len(scored)
    avg_words = sum(s["word_count"] for s in scored) / len(scored)

    for page in scored:
        for sig in page["signals"]:
            if sig["passed"]:
                pass_counts[sig["signal"]] = pass_counts.get(sig["signal"], 0) + 1

    total = len(scored)
    patterns = {
        name: {"pass_rate": round(count / total * 100), "count": count, "total": total}
        for name, count in pass_counts.items()
    }

    # Template: signal nào pass ≥ 70% ở pages được cite → BẮT BUỘC có
    must_have = [name for name, v in patterns.items() if v["pass_rate"] >= 70]
    nice_to_have = [name for name, v in patterns.items() if 40 <= v["pass_rate"] < 70]

    return {
        "workspace_id": workspace_id,
        "cited_urls_analyzed": total,
        "avg_aio_score": round(avg_score, 1),
        "avg_word_count": round(avg_words),
        "patterns": patterns,
        "winning_template": {
            "must_have": must_have,
            "nice_to_have": nice_to_have,
            "insight": (
                f"Các bài được AIO cite trung bình {round(avg_words):,} từ, "
                f"điểm AIO {round(avg_score)}/100. "
                f"{'FAQ Schema' if 'FAQ Schema (JSON-LD)' in must_have else 'Không cần FAQ Schema'} "
                f"là yếu tố {'bắt buộc' if 'FAQ Schema (JSON-LD)' in must_have else 'không bắt buộc'} "
                f"dựa trên {total} bài đã được cite."
            ),
        },
        "cited_pages": [{"url": s["url"], "aio_score": s["aio_score"], "word_count": s["word_count"]} for s in scored],
    }

