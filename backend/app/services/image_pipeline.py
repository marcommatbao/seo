"""
GenSeo AI — AI Image Pipeline  ★  v6.0
=========================================
Gemini Image API integration for AI-generated SEO images.
Generates featured images and in-content images, then uploads
to WordPress via REST API.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  Gemini Image API
# ══════════════════════════════════════════════════════════════════════

async def generate_image(
    prompt: str,
    width: int = 1200,
    height: int = 630,
    style: str = "professional",
) -> Optional[bytes]:
    """
    Generate image via Gemini Image API.
    Returns image bytes or None if API not configured / fails.
    """
    import os
    from google import genai
    from google.genai import types as genai_types

    settings = get_settings()
    api_key = settings.GEMINI_API_KEY

    if not api_key:
        logger.warning("GEMINI_API_KEY chưa cấu hình, skip image generation")
        return None

    # Determine aspect ratio from dimensions
    if width > height * 1.5:
        aspect_ratio = "16:9"
    elif width > height:
        aspect_ratio = "3:2"
    elif height > width:
        aspect_ratio = "9:16"
    else:
        aspect_ratio = "1:1"

    try:
        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(api_key, 45000)
        response = await client.aio.models.generate_content(
            model=settings.IMAGE_MODEL_FEATURED,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=genai_types.ImageConfig(aspect_ratio=aspect_ratio),
            ),
        )
        parts = response.candidates[0].content.parts if response.candidates else []
        image_part = next((p for p in (parts or []) if p.inline_data), None)
        if image_part is not None:
            return image_part.inline_data.data
        logger.error("Gemini Image API returned no images")
        return None
    except Exception as e:
        logger.error("Image generation failed: %s", e)
        return None


# ══════════════════════════════════════════════════════════════════════
#  Prompt Builder
# ══════════════════════════════════════════════════════════════════════

def build_featured_image_prompt(
    title: str,
    keyword: str,
    niche: str = "",
    content_type: str = "article",
    brand_colors: str = "",
) -> str:
    """Build prompt for featured image (OG: 1200x630)."""
    color_hint = f"Color scheme: {brand_colors}." if brand_colors else ""
    short_title = title[:60] if len(title) > 60 else title

    return (
        f"Create a professional blog featured image for an article about "
        f"'{keyword}' in the {niche or 'general'} niche. "
        f"Style: Clean, modern, professional SEO blog aesthetic. "
        f"Type: {content_type}. "
        f"Text overlay: '{short_title}'. "
        f"No watermarks, no stock photo feel. "
        f"{color_hint} "
        f"High quality, web-optimized."
    )


def build_content_image_prompt(
    heading: str,
    keyword: str,
    niche: str = "",
) -> str:
    """Build prompt for in-content image (800x450)."""
    return (
        f"Create an illustrative image for a blog section about '{heading}' "
        f"related to '{keyword}' in {niche or 'general'} niche. "
        f"Style: Informative, clean infographic style. No text overlay. "
        f"Professional, minimal design."
    )


# ══════════════════════════════════════════════════════════════════════
#  SEO Image Optimization
# ══════════════════════════════════════════════════════════════════════

def generate_image_filename(keyword: str, index: int = 1) -> str:
    """Generate SEO-friendly filename: keyword-slug-N.webp"""
    slug = re.sub(r"[^a-z0-9\-]", "", keyword.lower().replace(" ", "-"))
    slug = re.sub(r"-+", "-", slug).strip("-")
    if not slug:
        slug = "image"
    return f"{slug}-{index}.webp"


def generate_alt_text(keyword: str, context: str = "") -> str:
    """Generate descriptive alt text for SEO."""
    if context:
        return f"{keyword} - {context}"
    return keyword


def generate_caption(keyword: str, context: str = "") -> str:
    """Generate image caption."""
    if context:
        return f"Minh họa: {context} về {keyword}"
    return f"Hình ảnh minh họa về {keyword}"


# ══════════════════════════════════════════════════════════════════════
#  WordPress Media Upload
# ══════════════════════════════════════════════════════════════════════

async def upload_image_to_wordpress(
    site_url: str,
    username: str,
    app_password: str,
    image_bytes: bytes,
    filename: str,
    alt_text: str = "",
    caption: str = "",
) -> Optional[dict]:
    """
    Upload image to WordPress Media Library.
    Returns: {id, url, alt_text} or None.
    """
    import base64

    api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/media"
    creds = base64.b64encode(f"{username}:{app_password}".encode()).decode()

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                api_url,
                headers={
                    "Authorization": f"Basic {creds}",
                    "Content-Disposition": f'attachment; filename="{filename}"',
                    "Content-Type": "image/webp",
                },
                content=image_bytes,
            )
            if resp.status_code in (200, 201):
                media = resp.json()
                media_id = media.get("id")

                # Update alt text + caption
                if alt_text or caption:
                    update_body = {}
                    if alt_text:
                        update_body["alt_text"] = alt_text
                    if caption:
                        update_body["caption"] = caption
                    await client.patch(
                        f"{api_url}/{media_id}",
                        json=update_body,
                        headers={
                            "Authorization": f"Basic {creds}",
                            "Content-Type": "application/json",
                        },
                    )

                return {
                    "id": media_id,
                    "url": media.get("source_url", ""),
                    "alt_text": alt_text,
                }
            logger.error("WP media upload error: %s %s", resp.status_code, resp.text[:200])  # TODO: verify no sensitive data in response body
            return None
    except Exception as e:
        logger.error("WP media upload failed: %s", e)
        return None


# ══════════════════════════════════════════════════════════════════════
#  Full Pipeline: Generate + Upload
# ══════════════════════════════════════════════════════════════════════

async def generate_and_upload_featured_image(
    workspace,
    title: str,
    keyword: str,
) -> Optional[dict]:
    """
    Full pipeline: Build prompt → Generate image (Gemini) → Upload to WP.
    Returns {id, url, alt_text} or None.
    """
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        logger.info("GEMINI_API_KEY not configured, skip image generation")
        return None

    from app.integrations.image_generator import generate_featured_image
    
    image_bytes = await generate_featured_image(
        keyword=keyword,
        niche=workspace.niche or "SEO Blog"
    )
    if not image_bytes:
        return None

    filename = generate_image_filename(keyword, index=1)
    alt_text = generate_alt_text(keyword, title)

    if not workspace.wp_username or not workspace.wp_app_password:
        logger.warning("WP credentials not set, can't upload image")
        return None

    result = await upload_image_to_wordpress(
        site_url=workspace.wp_base_url,
        username=workspace.wp_username,
        app_password=workspace.wp_app_password,
        image_bytes=image_bytes,
        filename=filename,
        alt_text=alt_text,
        caption=generate_caption(keyword, title),
    )
    return result
