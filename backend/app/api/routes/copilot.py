"""
GenSeo AI — AI Co-Pilot API Routes  ★  Module 2B v3.0
=======================================================
Endpoints for AI SEO Co-Pilot Auto-Fix Engine + WordPress Auto-Apply.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.schemas.copilot import (
    CoPilotFixRequest,
    CoPilotFixResponse,
    ScoreSimulatorRequest,
    ScoreSimulatorResult,
)
from app.services.ai_copilot import (
    generate_copilot_fix,
    simulate_copilot_score,
)
from app.services.wordpress_client import WordPressClient

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  AI Co-Pilot Endpoints (existing)
# ══════════════════════════════════════════════════════════════════════

@router.post("/fix", response_model=CoPilotFixResponse)
async def copilot_fix(request: CoPilotFixRequest):
    """
    AI Co-Pilot Fix — Tạo nội dung fix cho SEO issue.
    Hỗ trợ 7 loại: title, meta_description, headings,
    image_alt, schema_markup, internal_links, cwv
    """
    try:
        result = await generate_copilot_fix(request)
        return result
    except Exception as exc:
        logger.error("Co-Pilot fix failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"AI Co-Pilot fix thất bại: {str(exc)}")


@router.post("/simulate-score", response_model=ScoreSimulatorResult)
async def simulate_score(request: ScoreSimulatorRequest):
    """Score Simulator — Dự đoán điểm SEO sau khi áp dụng fixes."""
    try:
        result = simulate_copilot_score(request)
        return result
    except Exception as exc:
        logger.error("Score simulation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Score simulation thất bại: {str(exc)}")


# ══════════════════════════════════════════════════════════════════════
#  WordPress Auto-Apply Endpoints  ★  NEW v3.0
# ══════════════════════════════════════════════════════════════════════

# ── Schemas for WP endpoints ──

class WPSettingsRequest(BaseModel):
    site_url: str = Field(..., description="WordPress site URL, e.g. https://domain.vn")
    username: str = Field(..., description="WordPress admin username")
    app_password: str = Field(..., description="Application Password (from WP Admin → Profile)")
    seo_plugin: str = Field("yoast", description="yoast | rankmath")


class WPAutoApplyRequest(BaseModel):
    """Request để auto-apply fix lên WordPress."""
    url: str = Field(..., description="URL bài viết trên WordPress")
    fix_type: str = Field(..., description="seo_title_meta | content | alt_text | schema | categories_tags")

    # SEO Title & Meta
    new_title: Optional[str] = None
    new_meta_desc: Optional[str] = None

    # Content
    new_content: Optional[str] = None
    new_h1: Optional[str] = None

    # Alt Text
    media_id: Optional[int] = None
    alt_text: Optional[str] = None
    caption: Optional[str] = None

    # Schema
    schema_jsonld: Optional[str] = None

    # Categories & Tags
    category_ids: Optional[list[int]] = None
    tag_ids: Optional[list[int]] = None

    # WordPress credentials of the target site — all three are required;
    # there is no fallback to the server's .env credentials.
    wp_site_url: Optional[str] = None
    wp_username: Optional[str] = None
    wp_app_password: Optional[str] = None
    wp_seo_plugin: str = "yoast"


class WPUndoRequest(BaseModel):
    post_id: int
    field: str = Field(..., description="seo_title_meta | content | schema")
    wp_site_url: Optional[str] = None
    wp_username: Optional[str] = None
    wp_app_password: Optional[str] = None


# ── Endpoints ──

@router.post("/wp/test-connection")
async def wp_test_connection(request: WPSettingsRequest):
    """Test kết nối WordPress API với Application Password."""
    try:
        client = WordPressClient(
            site_url=request.site_url,
            username=request.username,
            app_password=request.app_password,
            seo_plugin=request.seo_plugin,
        )
        result = await client.test_connection()
        return result
    except Exception as exc:
        logger.error("WP connection test failed: %s", exc)
        return {"connected": False, "error": str(exc)}


@router.post("/wp/apply-fix")
async def wp_auto_apply(request: WPAutoApplyRequest):
    """
    Auto-apply AI fix trực tiếp lên WordPress.

    Luồng:
    1. Tìm Post ID từ URL (GET /wp-json/wp/v2/posts?slug=...)
    2. Lưu snapshot nội dung gốc (cho undo)
    3. PATCH request với nội dung AI đã tạo
    4. Trả về kết quả + timestamp
    """
    try:
        client = WordPressClient(
            site_url=request.wp_site_url,
            username=request.wp_username,
            app_password=request.wp_app_password,
            seo_plugin=request.wp_seo_plugin,
        )

        # Step 1: Get post ID from URL
        post = await client.get_post_by_url(request.url)
        if not post:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài viết trên WordPress cho URL này")

        post_id = post["id"]

        # Step 2-3: Apply fix based on type
        if request.fix_type == "seo_title_meta":
            result = await client.fix_seo_title_meta(
                post_id, new_title=request.new_title, new_meta_desc=request.new_meta_desc,
            )
        elif request.fix_type == "content":
            result = await client.fix_content(
                post_id, new_content=request.new_content, new_h1=request.new_h1,
            )
        elif request.fix_type == "alt_text":
            if not request.media_id or not request.alt_text:
                raise HTTPException(status_code=400, detail="Cần media_id và alt_text")
            result = await client.fix_alt_text(
                request.media_id, request.alt_text, caption=request.caption,
            )
        elif request.fix_type == "schema":
            if not request.schema_jsonld:
                raise HTTPException(status_code=400, detail="Cần schema_jsonld")
            result = await client.fix_schema(post_id, request.schema_jsonld)
        elif request.fix_type == "categories_tags":
            result = await client.fix_categories_tags(
                post_id, category_ids=request.category_ids, tag_ids=request.tag_ids,
            )
        else:
            raise HTTPException(status_code=400, detail=f"Fix type '{request.fix_type}' không được hỗ trợ")

        return {**result, "post_id": post_id, "post_title": post.get("title", {}).get("rendered", "")}

    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("WP auto-apply failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Auto-apply thất bại: {str(exc)}")


@router.post("/wp/undo")
async def wp_undo_fix(request: WPUndoRequest):
    """Hoàn tác fix — Restore từ snapshot đã lưu."""
    try:
        client = WordPressClient(
            site_url=request.wp_site_url,
            username=request.wp_username,
            app_password=request.wp_app_password,
        )
        result = await client.undo_fix(request.post_id, request.field)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("WP undo failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Hoàn tác thất bại: {str(exc)}")

