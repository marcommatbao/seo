"""
GenSeo AI — Content Engine API Routes  ★  Module 4 v5.0
=========================================================
Endpoints for E-E-A-T Content Generation + Content Decay Detection
+ Competitor Analysis + Internal Link Suggestions.
"""

from __future__ import annotations

from app.services.publication_permission import PublicationHeld, HOLD_REASON, publication_check
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from app.core.credentials import tenant_scope
from app.core.geo_scan_context import scan_account_id
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.utils.url_validator import validate_external_url
from app.models.auth import User
from app.middleware.auth_middleware import (
    require_workspace_access, assert_workspace_access, get_current_active_user,
)
from app.schemas.content import ContentRequest, ContentResponse
from app.services.content_engine import generate_content
# Legacy content decay functions removed from app.services.content_decay
# from app.services.content_decay import (
#     ContentDecayRequest,
#     ContentDecayResult,
#     RewriteDecisionRequest,
#     RewriteDecision,
#     detect_content_decay,
#     decide_rewrite_or_new,
# )

logger = logging.getLogger(__name__)

router = APIRouter()


# ── Request/Response schemas for new endpoints ──

class CompetitorAnalyzeRequest(BaseModel):
    url: str = Field(..., description="URL bài đối thủ cần phân tích")
    keyword: str = Field(..., description="Từ khóa target")

class SerpAdvisorRequest(BaseModel):
    keyword: str = Field(..., description="Từ khóa cần phân tích SERP")


class CopilotChatRequest(BaseModel):
    question: str = Field(..., description="Câu hỏi SEO của user")
    keyword: str = Field(..., description="Từ khóa mục tiêu của bài")
    content_html_preview: str = Field("", description="Draft bài viết hiện tại (để lấy context)")
    current_score: int = Field(0, description="Điểm SERP score hiện tại")


class InternalLinkRequest(BaseModel):
    keyword: str = Field(..., description="Từ khóa bài viết mới")
    content_html: str = Field(..., description="HTML nội dung bài mới")
    workspace_id: Optional[int] = Field(None, description="Lấy WP config từ workspace này (ưu tiên)")
    site_url: Optional[str] = Field(None, description="WP site URL (nếu khác default)")
    wp_username: Optional[str] = None
    wp_app_password: Optional[str] = None


class UploadWPRequest(BaseModel):
    workspace_id: int = Field(..., description="Workspace ID (chứa WP credentials)")
    title: str = Field(..., description="Tiêu đề bài viết")
    html_content: str = Field(..., description="HTML nội dung")
    meta_title: str = Field("", description="SEO title (Rank Math / Yoast) — fallback to title nếu trống")
    meta_description: str = Field("", description="Meta description SEO")
    focus_keyword: str = Field("", description="Từ khóa chính")
    schema_json: str = Field("", description="JSON-LD schema")
    publish_now: bool = Field(True, description="True=publish ngay, False=schedule")
    scheduled_at: Optional[str] = Field(None, description="ISO datetime cho schedule")
    images: Optional[list[dict]] = Field(None, description="Approved images from Image Manager (base64 + metadata)")


class ImageGenerateRequest(BaseModel):
    keyword: str = Field(..., description="Từ khóa bài viết")
    html_content: str = Field(..., description="HTML nội dung bài viết")
    image_count: int = Field(3, ge=1, le=10, description="Số ảnh cần tạo")
    workspace_id: Optional[int] = Field(None, description="Workspace ID (nếu muốn upload lên WP)")


@router.post("/generate", response_model=ContentResponse)
async def content_generate(request: ContentRequest):
    """
    Tạo nội dung E-E-A-T qua pipeline 7 bước AI.
    Hỗ trợ cả NEW Article và Rewrite Mode.
    """
    try:
        result = await generate_content(request)
        return result
    except Exception as exc:
        logger.error("Content generation failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Content generation thất bại: {str(exc)}",
        )


# @router.post("/detect-decay", response_model=ContentDecayResult)
# async def content_decay(request: ContentDecayRequest):
#     """
#     Content Decay Detector — Phát hiện bài viết đang bị suy giảm.
# 
#     Phân tích:
#     - Traffic drop >20% trong 30 ngày
#     - Root cause: Algorithm update / New competitor / Stale / Thin
#     - Action: Rewrite / Partial update / New article / Merge / No action
#     """
#     try:
#         result = await detect_content_decay(request)
#         return result
#     except Exception as exc:
#         logger.error("Content decay detection failed: %s", exc, exc_info=True)
#         raise HTTPException(
#             status_code=500,
#             detail=f"Content decay detection thất bại: {str(exc)}",
#         )
# 
# 
#     """
#     pass


# ═══════════════════════════════════════════════════════════════════
#  FEATURE: SEO Knowledge AI Copilot (Chat)
# ═══════════════════════════════════════════════════════════════════

@router.post("/seo-copilot")
async def seo_copilot_chat(request: CopilotChatRequest):
    """
    Hỏi đáp trực tiếp với AI chuyên gia SEO trong lúc viết bài.
    """
    try:
        from app.services.ai_copilot import ask_copilot_question
        answer = await ask_copilot_question(
            question=request.question,
            keyword=request.keyword,
            current_content=request.content_html_preview,
            current_score=request.current_score
        )
        return {"success": True, "answer": answer}
    except Exception as exc:
        logger.error("SEO Copilot chat failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Trò chuyện AI thất bại: {str(exc)}",
        )


# ═══════════════════════════════════════════════════════════════════
#  FEATURE: Competitor URL Analysis
# ═══════════════════════════════════════════════════════════════════

@router.post("/analyze-competitor")
async def analyze_competitor(request: CompetitorAnalyzeRequest):
    """
    Crawl và phân tích bài đối thủ.
    Trả về: title, headings, word_count, schema, strengths, weaknesses,
    missing_topics, better_angle, recommended_word_count, sections_to_add.
    """
    try:
        from app.services.competitor_analyzer import analyze_competitor_url
        result = await analyze_competitor_url(request.url, request.keyword)
        return {"success": True, **result.to_dict()}
    except Exception as exc:
        logger.error("Competitor analysis failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Phân tích đối thủ thất bại: {str(exc)}",
        )

# ═══════════════════════════════════════════════════════════════════
#  FEATURE: SERP Analysis Content Advisor
# ═══════════════════════════════════════════════════════════════════

@router.post("/serp-advisor")
async def extract_serp_insights(request: SerpAdvisorRequest):
    """
    Phân tích Top 10 SERP cho keyword và dùng AI đưa ra gợi ý Content Gaps + Outline.
    """
    try:
        from app.services.serp_content_advisor import analyze_serp_for_content
        result = await analyze_serp_for_content(keyword=request.keyword)
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "Unknown error"))
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("SERP Advisor failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Gợi ý từ SERP thất bại: {str(exc)}",
        )

# ═══════════════════════════════════════════════════════════════════
#  FEATURE: Internal Link Suggester
# ═══════════════════════════════════════════════════════════════════

@router.post("/suggest-internal-links")
async def suggest_links(
    request: InternalLinkRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Gợi ý internal links dựa trên bài viết mới và posts đã publish trên WP.
    Trả về danh sách link suggestions với anchor text + relevance score.
    """
    try:
        if request.workspace_id:
            assert_workspace_access(request.workspace_id, current_user)
        from app.services.internal_link_suggester import suggest_internal_links, _fetch_wp_posts

        # With a workspace, URL and credentials come from that workspace only
        # (the suggester must scan the site you're publishing to). Without
        # one, use exactly what the caller sent — never the global WP_* env,
        # and never a stored password with a caller-chosen URL.
        site_url = request.site_url
        wp_user = request.wp_username
        wp_pass = request.wp_app_password
        platform = "wordpress"
        news_api_url = None
        news_api_key = None
        public_url_pattern = None
        if request.workspace_id:
            from app.models.database import SessionLocal
            from app.models.workspace import Workspace
            _db = SessionLocal()
            try:
                ws = _db.query(Workspace).filter(Workspace.id == request.workspace_id).first()
                if ws:
                    site_url = ws.wp_base_url
                    wp_user = ws.wp_username
                    wp_pass = ws.wp_app_password  # EncryptedString → auto-decrypts
                    platform = getattr(ws, "platform_type", "wordpress") or "wordpress"
                    news_api_url = getattr(ws, "news_api_url", None)
                    news_api_key = getattr(ws, "news_api_key", None)
                    public_url_pattern = getattr(ws, "public_url_pattern", None)
            finally:
                _db.close()
        if not site_url and platform != "matbao_news":
            raise HTTPException(status_code=400, detail="Workspace chưa cấu hình site URL / WordPress")
        if site_url and platform != "matbao_news":
            validate_external_url(site_url, field_name="site_url")

        # Diagnose so the UI can explain an empty result instead of a silent blank.
        if platform == "matbao_news":
            from app.services.news_publisher_service import list_news, DEFAULT_NEWS_API_URL
            n_url = news_api_url or DEFAULT_NEWS_API_URL
            if not news_api_key:
                return {
                    "success": True, "suggestions": [], "total": 0,
                    "reason": "no_news_key",
                    "message": "Workspace chưa cấu hình API key matbao.net News — vào Workspaces → matbao.net News để thêm key.",
                }
            news_res = await list_news(n_url, news_api_key, pagesize=50)
            if not news_res.get("success"):
                return {
                    "success": True, "suggestions": [], "total": 0,
                    "reason": "news_fetch_failed",
                    "message": f"Không lấy được bài từ matbao.net News: {news_res.get('error', '')}",
                }
            posts = [
                {
                    "id": item.get("id") or item.get("Id", 0),
                    "title": item.get("tieude") or item.get("Tieude") or "",
                    "url": item.get("link") or item.get("Link") or "",
                    "slug": "",
                    "excerpt": (item.get("tongquat") or item.get("Tongquat") or "")[:200],
                    "date": item.get("ngaytao") or item.get("NgayTao") or "",
                }
                for item in news_res.get("items", [])
                if (item.get("tieude") or item.get("Tieude")) and (item.get("link") or item.get("Link"))
            ]
            if not posts:
                return {
                    "success": True, "suggestions": [], "total": 0,
                    "reason": "no_news_posts",
                    "message": "Không có bài nào trong matbao.net News (hoặc chưa publish bài nào).",
                }
        else:
            posts = await _fetch_wp_posts(
                site_url, wp_user, wp_pass, public_url_pattern=public_url_pattern
            )
            if not posts:
                return {
                    "success": True, "suggestions": [], "total": 0,
                    "reason": "no_wp_posts",
                    "message": f"Không lấy được bài đã publish từ {site_url} — kiểm tra site có phải WordPress, "
                               f"URL/credentials đúng chưa, hoặc site đã có bài chưa.",
                }

        suggestions = await suggest_internal_links(
            keyword=request.keyword,
            content_html=request.content_html,
            site_url=site_url,
            wp_username=wp_user,
            wp_app_password=wp_pass,
            _posts=posts,
            public_url_pattern=public_url_pattern,
        )
        return {
            "success": True,
            "suggestions": [s.to_dict() for s in suggestions],
            "total": len(suggestions),
            "posts_scanned": len(posts),
            "reason": "ok" if suggestions else "no_relevant",
            "message": None if suggestions else f"Đã quét {len(posts)} bài nhưng AI chưa tìm thấy bài đủ liên quan để gắn link.",
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Internal link suggestion failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Gợi ý internal links thất bại: {str(exc)}",
        )


# ═══════════════════════════════════════════════════════════════════
#  FEATURE: Upload to WordPress
# ═══════════════════════════════════════════════════════════════════

@router.post("/upload-wp")
async def upload_to_wordpress(
    request: UploadWPRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Upload hoặc lên lịch bài viết lên WordPress.
    Tự động inject SEO meta (Rank Math / Yoast).
    """
    # Verify access BEFORE reading WP credentials or making any external call.
    assert_workspace_access(request.workspace_id, current_user)

    from app.models.database import SessionLocal
    from app.models.workspace import Workspace
    from app.services.wp_publisher import publish_to_wordpress

    # 1. Lấy workspace credentials
    db = SessionLocal()
    try:
        workspace = db.query(Workspace).filter(
            Workspace.id == request.workspace_id,
            Workspace.is_active == True,
        ).first()

        if not workspace:
            raise HTTPException(404, "Workspace không tồn tại hoặc đã bị xóa")

        check = publication_check(db, request.workspace_id)
        check()

        platform_type = getattr(workspace, "platform_type", "wordpress") or "wordpress"

        # ── matbao.net News path ──
        if platform_type == "matbao_news":
            from app.services.news_publisher_service import publish_content_to_news, DEFAULT_NEWS_API_URL

            news_api_key = getattr(workspace, "news_api_key", None)
            if not news_api_key:
                raise HTTPException(
                    400,
                    f"Workspace '{workspace.name}' chưa cấu hình API key matbao.net News. "
                    "Vào Settings → Workspaces → điền X-Api-Key.",
                )
            news_api_url = getattr(workspace, "news_api_url", None) or DEFAULT_NEWS_API_URL
            machuyenmuc = getattr(workspace, "news_default_machuyenmuc", None)
            servicetype = getattr(workspace, "news_default_servicetype", None)
        else:
            if not workspace.wp_username or not workspace.wp_app_password:
                raise HTTPException(
                    400,
                    f"WordPress chưa được kết nối cho workspace '{workspace.name}'. "
                    "Vào Settings → Workspaces → điền WP Username + App Password.",
                )
            site_url = workspace.wp_base_url
            wp_username = workspace.wp_username
            wp_app_password = workspace.wp_app_password
            seo_plugin = workspace.seo_plugin or "rankmath"
    finally:
        db.close()

    # 2a. matbao.net News publish
    if platform_type == "matbao_news":
        news_result = await publish_content_to_news(
            news_api_url,
            news_api_key,
            title=request.title,
            html_content=request.html_content,
            meta_description=request.meta_description,
            focus_keyword=request.focus_keyword,
            images=request.images,
            machuyenmuc=machuyenmuc,
            servicetype=servicetype,
            publication_check=check,
        )
        if not news_result.get("success"):
            raise HTTPException(502, detail=news_result.get("error", "Publish News thất bại."))
        return {
            "success": True,
            "post_id": news_result.get("post_id") or 0,
            "post_url": news_result.get("post_url") or "",
            "status": "publish",
            "error": "",
            "images_uploaded": 1 if request.images else 0,
            "schema_meta_sync": "",
        }

    # 2b. WordPress publish / Schedule (with images if provided)
    result = await publish_to_wordpress(
        site_url=site_url,
        wp_username=wp_username,
        wp_app_password=wp_app_password,
        title=request.title,
        html_content=request.html_content,
        meta_title=request.meta_title or request.title,
        meta_description=request.meta_description,
        publish_now=request.publish_now,
        scheduled_at=request.scheduled_at,
        seo_plugin=seo_plugin,
        focus_keyword=request.focus_keyword,
        schema_json=request.schema_json,
        images=request.images,
        publication_check=check,
    )

    if not result.success:
        raise HTTPException(502, detail=result.error)

    return result.to_dict()


# ═══════════════════════════════════════════════════════════════════
#  FEATURE: Image Generation
# ═══════════════════════════════════════════════════════════════════

@router.post("/generate-images")
async def generate_content_images(
    request: ImageGenerateRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Phân tích H2 sections → Tạo ảnh AI cho bài viết.
    Nếu có workspace_id → tự động upload lên WP Media Library.
    Trả về: images[] với base64 hoặc wp_media_url.
    """
    try:
        from app.services.content_image_generator import (
            analyze_and_generate_images,
            generate_and_upload_images,
        )

        if request.workspace_id:
            assert_workspace_access(request.workspace_id, current_user)
            # Full pipeline: generate + upload to WP
            from app.models.database import SessionLocal
            from app.models.workspace import Workspace

            db = SessionLocal()
            try:
                workspace = db.query(Workspace).filter(
                    Workspace.id == request.workspace_id,
                    Workspace.is_active == True,
                ).first()

                if not workspace or not workspace.wp_username:
                    raise HTTPException(400, "Workspace chưa kết nối WordPress")

                images, enriched_html = await generate_and_upload_images(
                    article_html=request.html_content,
                    keyword=request.keyword,
                    image_count=request.image_count,
                    site_url=workspace.wp_base_url,
                    wp_username=workspace.wp_username,
                    wp_app_password=workspace.wp_app_password,
                )
            finally:
                db.close()

            return {
                "success": True,
                "images": [{k: v for k, v in img.items() if k != "image_bytes"} for img in images],
                "enriched_html": enriched_html,
                "total": len(images),
                "uploaded_to_wp": True,
            }
        else:
            # Generate only (return base64)
            images = await analyze_and_generate_images(
                article_html=request.html_content,
                keyword=request.keyword,
                image_count=request.image_count,
            )

            return {
                "success": True,
                "images": [{k: v for k, v in img.items() if k != "image_bytes"} for img in images],
                "total": len(images),
                "uploaded_to_wp": False,
            }

    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Image generation failed: %s", exc, exc_info=True)
        return {
            "success": False,
            "error": f"Image generation thất bại: {str(exc)}",
            "images": [],
            "total": 0,
        }


# ═══════════════════════════════════════════════════════════════════
#  FEATURE: Content Score / On-Page SEO Grader
# ═══════════════════════════════════════════════════════════════════

class ContentScoreRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=1000)
    meta_title: Optional[str] = Field(None, max_length=1000)
    html: str = Field(..., max_length=500000, description="HTML nội dung bài viết")
    keyword: str = Field(..., description="Từ khoá chính")
    language: str = Field("vi", description="Ngôn ngữ nội dung")
    site_url: Optional[str] = Field(None, description="Domain site (để phân biệt internal/external links)")
    include_topic_coverage: bool = Field(True, description="Bật NLP Topic Coverage (fetch competitor URLs)")
    article_id: Optional[str] = Field(None, description="ID bài viết để lưu lịch sử")
    meta_description: Optional[str] = Field(
        None,
        description="Meta description thật của bài (để chấm Meta Tags). "
                    "Bỏ trống + có article_id → lấy từ bài đã lưu.",
    )

    @field_validator("language")
    @classmethod
    def provider_language(cls, value):
        aliases = {"tiếng việt": "vi", "vietnamese": "vi", "vi-vn": "vi", "vn": "vi", "tiếng anh": "en", "english": "en", "en-us": "en"}
        normalized = value.strip().lower()
        return aliases.get(normalized, normalized or "vi")


@router.post("/score")
async def content_score(
    request: ContentScoreRequest,
    current_user: User = Depends(get_current_active_user),
    workspace_id: Optional[int] = Query(None, gt=0),
    db: Session = Depends(get_db),
):
    """
    On-Page SEO Grader — Chấm điểm bài viết 0-100 + NLP bonus:
    1. Keyword Presence (H1, H2, first 100 words, density)
    2. Content Length vs SERP benchmark
    3. Heading Structure
    4. Readability
    5. Internal & External Links
    6. Media & Images
    7. Meta Tags
    8. E-E-A-T Signals
    9. [BONUS] Topic Coverage vs competitor pages (+15pts)
    10. [BONUS] LSI / Semantic Keywords (+10pts)
    """
    # Ownership check happens BEFORE the broad try/except below so a 404/403
    # here surfaces with its real status code instead of being rewrapped as 500.
    _title, _meta_title = request.title, request.meta_title
    owner_workspace = workspace_id
    _meta_description = request.meta_description
    if request.article_id:
        from app.models.database import SessionLocal as _SL
        from app.models.article import Article
        _db = _SL()
        try:
            article = _db.query(Article).filter(Article.id == request.article_id).first()
            if article is not None:
                assert_workspace_access(article.workspace_id, current_user)
                if workspace_id is not None and workspace_id != article.workspace_id:
                    raise HTTPException(404, "Không tìm thấy bài viết trong website")
                owner_workspace = article.workspace_id
                if _title is None:
                    _title = article.title
                if _meta_title is None:
                    _meta_title = article.meta_title
            # Read the real meta description while the session is still open.
            if article is not None and _meta_description is None:
                _meta_description = article.meta_description or ""
        finally:
            _db.close()
        if not article:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài viết")
        assert_workspace_access(article.workspace_id, current_user)

    if owner_workspace is None:
        raise HTTPException(400, detail={"code": "WORKSPACE_REQUIRED"})
    assert_workspace_access(owner_workspace, current_user, db)
    account_id = scan_account_id(owner_workspace, db)

    try:
        from app.services.content_scoring import score_content
        with tenant_scope(account_id=account_id):
            result = await score_content(
                html=request.html,
                keyword=request.keyword,
                language=request.language,
                site_url=request.site_url,
                include_topic_coverage=request.include_topic_coverage,
                meta_description=_meta_description,
                title=_title, meta_title=_meta_title,
            )

        if request.article_id and result.get("total_score") is not None:
            from app.models.database import SessionLocal
            from app.models.article import SerpScoreHistory
            from datetime import datetime, timezone

            db = SessionLocal()
            try:
                history_entry = SerpScoreHistory(
                    article_id=request.article_id,
                    score=result.get("total_score", 0),
                    grade=result.get("grade", "F"),
                    breakdown_json=result.get("breakdown", []),
                    checked_at=datetime.now(timezone.utc)
                )
                db.add(history_entry)
                db.commit()
            except Exception as e:
                logger.error("CONTENT_SCORE_HISTORY_SAVE_FAILED")
            finally:
                db.close()

        return {"success": True, **result}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("CONTENT_SCORING_FAILED")
        raise HTTPException(
            status_code=500,
            detail={"code": "CONTENT_SCORING_FAILED", "message": "Không chấm điểm được nội dung. Vui lòng thử lại."},
        )


class RescoreRequest(BaseModel):
    article_id: str = Field(..., description="Article UUID")
    workspace_id: int = Field(..., description="Workspace ID")
    include_topic_coverage: bool = Field(True, description="Bật NLP Topic Coverage")


@router.post("/rescore")
async def rescore_article(
    request: RescoreRequest,
    db=Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Re-run NLP scoring cho một bài đã lưu và persist kết quả vào DB.
    """
    assert_workspace_access(request.workspace_id, current_user)
    try:
        from app.services.content_scoring import score_content
        from app.models.article import Article
        from datetime import datetime, timezone

        article = db.query(Article).filter(
            Article.id == request.article_id,
            Article.workspace_id == request.workspace_id,
        ).first()
        if not article:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài viết")

        with tenant_scope(account_id=scan_account_id(request.workspace_id, db)):
            result = await score_content(
                html=article.content_html or "",
                keyword=article.primary_keyword or article.focus_keyword or "",
                language="vi",
                include_topic_coverage=request.include_topic_coverage,
                meta_description=article.meta_description or "",
                title=article.title, meta_title=article.meta_title,
            )

        # Persist score to DB
        article.nlp_score_total = result.get("total_score", 0)
        article.nlp_score_grade = result.get("grade", "F")
        article.nlp_score_breakdown = result.get("breakdown", [])
        article.nlp_topic_coverage = result.get("topic_coverage", {})
        article.nlp_lsi_coverage = result.get("lsi_coverage", {})
        article.nlp_scored_at = datetime.now(timezone.utc)
        db.commit()

        return {"success": True, "article_id": request.article_id, **result}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("CONTENT_RESCORE_FAILED")
        raise HTTPException(status_code=500, detail={"code": "CONTENT_RESCORE_FAILED"})


@router.get("/serp-history/{article_id}")
async def get_serp_history(
    article_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Lấy danh sách điểm SERP theo thời gian của một bài viết."""
    from app.models.article import Article, SerpScoreHistory
    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài viết")
    assert_workspace_access(article.workspace_id, current_user)

    history = db.query(SerpScoreHistory).filter(SerpScoreHistory.article_id == article_id).order_by(SerpScoreHistory.checked_at.asc()).all()
    return {"success": True, "history": [h.to_dict() for h in history]}


# ═══════════════════════════════════════════════════════════════════
#  FEATURE: AI Auto-Improve Content
# ═══════════════════════════════════════════════════════════════════

class AutoImproveRequest(BaseModel):
    html: str = Field(..., description="HTML nội dung bài viết gốc")
    keyword: str = Field(..., description="Từ khoá chính")
    suggestions: list[str] = Field(..., description="Danh sách gợi ý từ content scorer")
    language: str = Field("vi", description="Ngôn ngữ nội dung")


@router.post("/auto-improve")
async def auto_improve_content(request: AutoImproveRequest):
    """
    AI Auto-Improve — Dựa trên danh sách gợi ý từ Content Scorer,
    dùng Gemini để tự động cải thiện nội dung HTML:
    - Tối ưu E-E-A-T: thêm thông tin tác giả, số liệu, FAQ
    - Thêm keyword vào H1/H2 nếu thiếu
    - Bổ sung danh sách (bullet/numbered list) nếu thiếu
    - Tóm tắt nội dung cần thay đổi để người dùng review

    Returns: {improved_html, changes_summary, eeat_additions}
    """
    try:
        import logging
        from google import genai
        from google.genai import types
        from app.config import get_settings
        settings = get_settings()
        logger = logging.getLogger(__name__)

        if not settings.GEMINI_API_KEY:
            raise HTTPException(503, "GEMINI_API_KEY chưa cấu hình")

        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)

        suggestions_text = "\n".join(f"- {s}" for s in request.suggestions[:8])

        prompt = f"""Nguyên tắc tối thượng: BẠN PHẢI GIỮ LẠI NGUYÊN VẸN 100% nội dung, ý nghĩa, hình ảnh, văn phong và CẤU TRÚC HTML gốc của bài viết. BẠN TUYỆT ĐỐI KHÔNG ĐƯỢC tự ý viết lại bài, KHÔNG cắt bớt, KHÔNG làm sai lệch bố cục.

Nhiệm vụ của bạn: Chỉ áp dụng một cách khéo léo ("surgically") các gợi ý SEO dưới đây vào bài viết HTML gốc để tăng điểm mà KHÔNG phá vỡ nội dung gốc.

Từ khoá chính: "{request.keyword}"
Ngôn ngữ: {request.language}

DANH SÁCH GỢI Ý CẦN THỰC HIỆN:
{suggestions_text}

BÀI VIẾT HTML GỐC:
{request.html[:8000]}

QUY TẮC BẮT BUỘC (NẾU VI PHẠM SẼ BỊ PHẠT):
1. GIỮ NGUYÊN HTML: Không xóa bất kỳ tag <p>, <h2>, <img> nào. Chỉ thêm nội dung MỚI vào.
2. CHÈN TỪ KHÓA TỰ NHIÊN: Nếu cần thêm từ khóa vào H1/H2 hoặc 100 từ đầu, hãy chèn một cách mượt mà nhất.
3. E-E-A-T (Chuyên gia/Số liệu): Nếu yêu cầu thêm dữ liệu/kinh nghiệm, hãy chèn thêm 1-2 câu chứa số liệu hợp lý hoặc nhắc đến "theo kinh nghiệm thực tế..." vào cuối các đoạn văn liên quan. Cấm bịa đặt số liệu phi logic.
4. THÊM DANH SÁCH: Nếu yêu cầu thêm <ul>/<ol>, tìm một đoạn văn liệt kê dài dòng và chuyển nó thành tag <ul>.
5. FAQ: Nếu yêu cầu thêm FAQ, CHỈ THÊM vào cuối bài dưới dạng cấu trúc: <h2>Câu hỏi thường gặp (FAQ)</h2><ul><li>...</li></ul>...

Trả về JSON với format (không có backticks, không markdown bao quanh):
{{
  "improved_html": "< HTML đã được CHÈN MƯỢT MÀ, GIỮ GỐC ĐẾN TỪNG CHỮ >",
  "changes_summary": ["Mô tả thay đổi 1", "Mô tả thay đổi 2", ...],
  "eeat_score_gain": "<ước tính điểm tăng thêm (+X điểm)>"
}}

CHỈ trả về ĐÚNG chuỗi JSON hợp lệ, không giải thích gì thêm."""

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                temperature=0.4,
                max_output_tokens=8192,
                response_mime_type="application/json",
            ),
        )

        import json as _json
        raw = response.text.strip()
        try:
            result = _json.loads(raw)
        except Exception as e:
            logger.error(f"JSON decode failed in auto-improve: {e} - Raw: {raw[:200]}")
            import re
            fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw)
            result = _json.loads(fence.group(1)) if fence else {"improved_html": request.html, "changes_summary": [], "eeat_score_gain": "+0"}

        return {
            "success": True,
            "improved_html": result.get("improved_html", request.html),
            "changes_summary": result.get("changes_summary", []),
            "eeat_score_gain": result.get("eeat_score_gain", ""),
        }

    except HTTPException:
        raise
    except Exception as exc:
        import logging
        logger = logging.getLogger(__name__)
        logger.error("Auto-improve failed: %s", exc, exc_info=True)
        raise HTTPException(500, f"Auto-improve failed: {str(exc)}")
