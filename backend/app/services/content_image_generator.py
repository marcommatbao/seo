"""
GenSeo AI — Content Image Generator  ★  Content Engine Feature
================================================================
AI-powered image generation for content articles:
1. Analyze H2 sections → determine best image type
2. Generate images via Gemini native image generation (featured: full, section: fast)
3. Upload to WordPress Media Library (Smush/ShortPixel compatible)
4. Auto-generate SEO alt text + filenames
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import mimetypes
import re
from io import BytesIO
from typing import Optional

import httpx
from google import genai
from google.genai import types

from app.config import get_settings

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  IMAGE TYPE RULES
# ══════════════════════════════════════════════════════════════════════

IMAGE_TYPE_PATTERNS = {
    r"quy trình|bước|step|flow|triển khai|hướng dẫn|cách": "infographic_flow",
    r"so sánh|đối chiếu|khác nhau|vs|versus": "comparison_table",
    r"thống kê|số liệu|%|tăng|giảm|biểu đồ|chart": "data_visualization",
    r"giới thiệu|overview|tổng quan|là gì": "hero_illustration",
    r"lợi ích|tính năng|feature|ưu điểm": "feature_illustration",
}


def _detect_image_type(section_title: str) -> str:
    """Detect image type from section title using keyword patterns."""
    title_lower = section_title.lower()
    for pattern, img_type in IMAGE_TYPE_PATTERNS.items():
        if re.search(pattern, title_lower):
            return img_type
    return "blog_thumbnail"


# ══════════════════════════════════════════════════════════════════════
#  SECTION PARSER
# ══════════════════════════════════════════════════════════════════════

def extract_h2_sections(html: str) -> list[dict]:
    """Extract H2 sections with their content from HTML."""
    sections: list[dict] = []
    # Split by H2 tags
    parts = re.split(r"(<h2[^>]*>.*?</h2>)", html, flags=re.I | re.S)

    current_heading = None
    current_content = ""

    for part in parts:
        h2_match = re.match(r"<h2[^>]*>(.*?)</h2>", part, re.I | re.S)
        if h2_match:
            # Save previous section
            if current_heading:
                sections.append({
                    "title": current_heading,
                    "content_preview": re.sub(r"<[^>]+>", "", current_content)[:300],
                    "word_count": len(re.sub(r"<[^>]+>", "", current_content).split()),
                })
            current_heading = re.sub(r"<[^>]+>", "", h2_match.group(1)).strip()
            current_content = ""
        else:
            current_content += part

    # Last section
    if current_heading:
        sections.append({
            "title": current_heading,
            "content_preview": re.sub(r"<[^>]+>", "", current_content)[:300],
            "word_count": len(re.sub(r"<[^>]+>", "", current_content).split()),
        })

    return sections


# ══════════════════════════════════════════════════════════════════════
#  ALT TEXT & FILENAME GENERATORS
# ══════════════════════════════════════════════════════════════════════

_TYPE_PREFIX_VI = {
    "infographic_flow": "Quy trình",
    "comparison_table": "So sánh",
    "data_visualization": "Thống kê",
    "hero_illustration": "Minh họa",
    "feature_illustration": "Tính năng",
    "blog_thumbnail": "Hướng dẫn",
}


def generate_alt_text(section_title: str, keyword: str, image_type: str) -> str:
    """SEO-optimized alt text: [type prefix] [keyword]: [section]"""
    prefix = _TYPE_PREFIX_VI.get(image_type, "Hình ảnh")
    section = section_title[:50]
    return f"{prefix} {keyword}: {section}"


def generate_filename(keyword: str, index: int, image_type: str) -> str:
    """SEO-friendly filename: keyword-slug-index.jpg"""
    slug = re.sub(r"[^a-z0-9]+", "-", keyword.lower()[:30]).strip("-")
    type_short = image_type.split("_")[0][:4]
    return f"{slug}-{type_short}-{index:02d}.jpg"


# ══════════════════════════════════════════════════════════════════════
#  CONTENT IMAGE GENERATOR
# ══════════════════════════════════════════════════════════════════════

class ContentImageGenerator:
    """AI-powered image generation for content articles."""

    def __init__(self) -> None:
        self._client: genai.Client | None = None

    def _ensure_client(self) -> genai.Client:
        settings = get_settings()
        if not settings.GEMINI_API_KEY:
            raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("GEMINI_API_KEY not set.")
        from app.core.gemini import gemini_client  # client theo khoá của khách đang gọi
        return gemini_client(settings.GEMINI_API_KEY, 45000)

    # ── 1. ANALYZE SECTIONS ──────────────────────────────────────────

    async def analyze_sections_for_images(
        self,
        article_html: str,
        keyword: str,
        image_count: int = 3,
    ) -> list[dict]:
        """
        Analyze article H2 sections and determine which need images.
        Uses Gemini to intelligently select sections + image types.
        Returns sorted list of image specs (highest priority first).
        """
        h2_sections = extract_h2_sections(article_html)
        if not h2_sections:
            return []

        client = self._ensure_client()
        settings = get_settings()

        sections_json = json.dumps(h2_sections, ensure_ascii=False)

        prompt = f"""
Phân tích các H2 sections sau và quyết định loại ảnh phù hợp nhất cho từng section.

Keyword bài viết: {keyword}
Số ảnh tối đa: {image_count}

H2 Sections:
{sections_json}

Với mỗi section được chọn, trả về JSON array:
[
  {{
    "section_title": "tiêu đề H2 gốc",
    "image_type": "infographic_flow|comparison_table|data_visualization|hero_illustration|feature_illustration|blog_thumbnail",
    "image_prompt_en": "Detailed English prompt for image generation (professional, modern flat design)",
    "placement": "after_heading",
    "priority": 1,
    "is_featured": true
  }}
]

QUY TẮC:
1. Section đầu tiên nên là Featured Image (is_featured: true), chỉ 1 ảnh featured
2. Sections có "quy trình/bước" → infographic_flow
3. Sections có số liệu → data_visualization  
4. Chỉ chọn TỐI ĐA {image_count} sections có priority cao nhất
5. Priority từ 1 (cao nhất) đến 10 (thấp nhất)
6. image_prompt_en phải chi tiết style: modern flat design, professional, clean, minimalist, 800x600

CHỈ trả về JSON array, không giải thích thêm.
"""
        try:
            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                    temperature=0.3,
                    max_output_tokens=2048,
                    response_mime_type="application/json",
                ),
            )

            raw = response.text.strip()
            try:
                specs = json.loads(raw)
            except json.JSONDecodeError:
                fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw)
                if fence:
                    specs = json.loads(fence.group(1))
                else:
                    start, end = raw.find("["), raw.rfind("]")
                    specs = json.loads(raw[start:end + 1]) if start != -1 else []

            if isinstance(specs, dict):
                specs = specs.get("images", specs.get("sections", []))

            # Ensure list and limit
            specs = specs[:image_count]

            # Enrich with alt text and filenames
            for i, spec in enumerate(specs):
                img_type = spec.get("image_type", "blog_thumbnail")
                section_title = spec.get("section_title", f"Section {i + 1}")
                spec["alt_text"] = generate_alt_text(section_title, keyword, img_type)
                spec["file_name"] = generate_filename(keyword, i + 1, img_type)

            logger.info(
                "Image analysis: %d specs for keyword '%s' (%d H2 sections)",
                len(specs), keyword, len(h2_sections),
            )
            return specs

        except Exception as e:
            logger.error("Section image analysis failed: %s", e)
            # Fallback: use regex-based detection
            return self._fallback_analysis(h2_sections, keyword, image_count)

    def _fallback_analysis(
        self, sections: list[dict], keyword: str, image_count: int
    ) -> list[dict]:
        """Fallback if Gemini fails: use regex patterns."""
        specs = []
        for i, sec in enumerate(sections[:image_count]):
            img_type = _detect_image_type(sec["title"])
            specs.append({
                "section_title": sec["title"],
                "image_type": img_type,
                "image_prompt_en": (
                    f"Professional modern flat design illustration for: {sec['title']}. "
                    f"Topic: {keyword}. Clean minimalist style, blue and white color scheme. "
                    f"800x600 resolution, high quality."
                ),
                "placement": "after_heading",
                "priority": i + 1,
                "is_featured": i == 0,
                "alt_text": generate_alt_text(sec["title"], keyword, img_type),
                "file_name": generate_filename(keyword, i + 1, img_type),
            })
        return specs

    # ── 2. GENERATE IMAGES ───────────────────────────────────────────

    _MAX_RETRIES = 2  # total attempts = _MAX_RETRIES + 1
    _CALL_TIMEOUT_SECONDS = 40

    async def generate_single_image(self, spec: dict) -> dict:
        """
        Generate a single image using Gemini native image generation.
        Routes:
          - Featured images  → IMAGE_MODEL_FEATURED (highest quality)
          - Section images   → IMAGE_MODEL_SECTION (faster)

        Google removed Imagen (predict-based) access from the Gemini Developer
        API — it now requires Vertex AI ("Enterprise Agent Platform") mode —
        so this uses generate_content with a gemini-*-image model instead.

        Bounded by a per-attempt timeout (Google's API has no client-side
        timeout of its own — a hang here used to block indefinitely) and
        retries transient errors (503/overloaded/quota) with backoff, same
        error classification already used by imagen_service.py.
        """
        client = self._ensure_client()
        settings = get_settings()

        # Route model based on featured vs section
        is_featured = spec.get("is_featured", False)
        model = settings.IMAGE_MODEL_FEATURED if is_featured else settings.IMAGE_MODEL_SECTION

        prompt = spec.get("image_prompt_en", "Professional blog illustration")

        for attempt in range(self._MAX_RETRIES + 1):
            try:
                response = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            response_modalities=["IMAGE"],
                            image_config=types.ImageConfig(aspect_ratio="16:9"),
                        ),
                    ),
                    timeout=self._CALL_TIMEOUT_SECONDS,
                )

                parts = response.candidates[0].content.parts if response.candidates else []
                image_part = next((p for p in (parts or []) if p.inline_data), None)

                if image_part is not None:
                    image_bytes = image_part.inline_data.data
                    mime_type = image_part.inline_data.mime_type or "image/jpeg"
                    image_b64 = base64.b64encode(image_bytes).decode("utf-8")

                    logger.info(
                        "Generated image with model=%s featured=%s section='%s'",
                        model, is_featured, spec.get("section_title", "?")[:40],
                    )

                    return {
                        "status": "success",
                        "image_bytes": image_bytes,
                        "image_base64": image_b64,
                        "mime_type": mime_type,
                        "model_used": model,
                    }
                else:
                    return {"status": "failed", "error": "No image generated"}

            except asyncio.TimeoutError:
                if attempt < self._MAX_RETRIES:
                    await asyncio.sleep(2 ** attempt)
                    continue
                logger.error("Image generation timed out for '%s' (model=%s)", spec.get("section_title"), model)
                return {"status": "failed", "error": "Quá thời gian chờ Gemini Image API. Vui lòng thử lại."}

            except Exception as e:
                err_str = str(e)
                is_retryable = any(code in err_str for code in ["503", "UNAVAILABLE", "overloaded", "quota"])
                if is_retryable and attempt < self._MAX_RETRIES:
                    await asyncio.sleep(2 ** attempt)
                    continue
                logger.error("Image generation failed for '%s' (model=%s): %s", spec.get("section_title"), model, e)
                if "503" in err_str or "UNAVAILABLE" in err_str:
                    friendly = "Gemini Image API đang quá tải (503). Vui lòng thử lại sau."
                elif "quota" in err_str.lower():
                    friendly = "Hết quota Gemini Image API hôm nay."
                elif "safety" in err_str.lower():
                    friendly = "Nội dung bị từ chối bởi safety filter. Thử prompt khác."
                else:
                    friendly = f"Tạo ảnh lỗi: {err_str[:150]}"
                return {"status": "failed", "error": friendly}

        # Unreachable, satisfies type checker
        return {"status": "failed", "error": "Tạo ảnh thất bại sau nhiều lần thử"}

    async def generate_all_images(
        self,
        image_specs: list[dict],
        keyword: str,
    ) -> list[dict]:
        """
        Generate all images concurrently, bounded by a semaphore so a
        many-image article (up to 10 per request) can't fire unlimited
        parallel Imagen calls and trip Google's rate limit.
        """
        semaphore = asyncio.Semaphore(3)

        async def _bounded(spec: dict) -> dict:
            async with semaphore:
                return await self.generate_single_image(spec)

        tasks = [_bounded(spec) for spec in image_specs]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        generated: list[dict] = []
        for spec, result in zip(image_specs, results):
            if isinstance(result, Exception):
                generated.append({
                    **spec,
                    "status": "failed",
                    "error": str(result),
                    "image_base64": None,
                })
            elif isinstance(result, dict):
                generated.append({
                    **spec,
                    "status": result.get("status", "failed"),
                    "image_base64": result.get("image_base64"),
                    "error": result.get("error"),
                })
            else:
                generated.append({
                    **spec,
                    "status": "failed",
                    "error": "Unexpected result type",
                    "image_base64": None,
                })

        success_count = sum(1 for g in generated if g["status"] == "success")
        logger.info(
            "Image generation complete: %d/%d success for keyword '%s'",
            success_count, len(image_specs), keyword,
        )
        return generated

    # ── 3. UPLOAD TO WORDPRESS ───────────────────────────────────────

    async def upload_images_to_wordpress(
        self,
        images: list[dict],
        site_url: str,
        wp_username: str,
        wp_app_password: str,
    ) -> list[dict]:
        """
        Upload generated images to WordPress Media Library.
        Compatible with Smush/ShortPixel — uploads high-quality JPEG,
        lets compression plugins handle optimization.
        """
        api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/media"
        auth = (wp_username, wp_app_password.replace(" ", ""))
        uploaded: list[dict] = []

        async with httpx.AsyncClient(timeout=30) as client:
            for img in images:
                if img.get("status") != "success" or not img.get("image_base64"):
                    uploaded.append({**img, "wp_media_id": None, "wp_media_url": None})
                    continue

                try:
                    image_bytes = base64.b64decode(img["image_base64"])
                except Exception as e:
                    logger.error("Failed to decode base64: %s", e)
                    uploaded.append({**img, "wp_media_id": None, "wp_media_url": None, "error": "Invalid base64"})
                    continue

                filename = img.get("file_name", "image.jpg")
                alt_text = img.get("alt_text", "")
                
                media_id = None
                media_url = None
                upload_error = None

                try:
                    response = await client.post(
                        api_url,
                        content=image_bytes,
                        auth=auth,
                        headers={
                            "Content-Type": mimetypes.guess_type(filename)[0] or "image/jpeg",
                            "Content-Disposition": f'attachment; filename="{filename}"',
                        },
                    )

                    if response.status_code in (200, 201):
                        media = response.json()
                        media_id = media.get("id", 0)
                        media_url = media.get("source_url", "")

                        # Update alt text
                        if alt_text and media_id:
                            try:
                                await client.post(
                                    f"{api_url}/{media_id}",
                                    json={"alt_text": alt_text},
                                    auth=auth,
                                    headers={"Content-Type": "application/json"},
                                )
                            except Exception:
                                pass  # Non-critical
                        
                        logger.info("Uploaded image to WP: %s → %s", filename, media_url)
                    else:
                        error_msg = response.text[:200]
                        upload_error = f"WP upload failed: {response.status_code} {error_msg}"
                        logger.warning(upload_error)

                except Exception as e:
                    upload_error = f"WP media upload error: {str(e)}"
                    logger.error(upload_error)

                # Fallback to local storage if WP upload failed
                if not media_url:
                    try:
                        import os, time
                        from app.config import get_settings
                        settings = get_settings()
                        os.makedirs("data/media", exist_ok=True)
                        fallback_filename = f"{int(time.time())}_{filename}"
                        # clean up spaces in filename
                        fallback_filename = fallback_filename.replace(" ", "_")
                        local_path = os.path.join("data/media", fallback_filename)
                        with open(local_path, "wb") as f:
                            f.write(image_bytes)
                        
                        base_url = settings.BACKEND_API_URL.rstrip('/')
                        media_url = f"{base_url}/media/{fallback_filename}"
                        logger.info("Saved image to local fallback: %s -> %s", filename, media_url)
                        
                        # Add a note that WP upload failed but fallback succeeded
                        if upload_error:
                            upload_error += " (Used local fallback)"
                    except Exception as fallback_e:
                        logger.error("Local fallback failed as well: %s", fallback_e)
                        upload_error = (upload_error or "") + f" AND Local fallback failed: {str(fallback_e)}"

                uploaded.append({
                    **img,
                    "wp_media_id": media_id,
                    "wp_media_url": media_url,
                    "image_base64": None,  # Clear to reduce response size
                    "error": upload_error,
                })

        return uploaded

    # ── 4. INJECT IMAGES INTO HTML ───────────────────────────────────

    @staticmethod
    def inject_images_into_html(
        html: str,
        images: list[dict],
    ) -> str:
        """
        Insert generated images into article HTML at appropriate positions.
        Places images after their corresponding H2 headings.
        """
        for img in images:
            url = img.get("wp_media_url") or (
                f"data:image/jpeg;base64,{img['image_base64']}"
                if img.get("image_base64") else None
            )
            if not url or img.get("status") != "success":
                continue

            alt = img.get("alt_text", "")
            section_title = img.get("section_title", "")
            is_featured = img.get("is_featured", False)

            img_tag = (
                f'<figure class="content-image{"featured-image" if is_featured else ""}">'
                f'<img src="{url}" alt="{alt}" loading="lazy" '
                f'width="800" height="450" style="width:100%;height:auto;border-radius:8px;" />'
                f'<figcaption>{alt}</figcaption>'
                f'</figure>'
            )

            # Find the H2 heading and insert image after it
            pattern = re.compile(
                rf"(<h2[^>]*>[^<]*{re.escape(section_title[:20])}[^<]*</h2>)",
                re.I,
            )
            match = pattern.search(html)
            if match:
                insert_pos = match.end()
                html = html[:insert_pos] + "\n" + img_tag + "\n" + html[insert_pos:]
            elif is_featured:
                # Featured image goes at the very top
                html = img_tag + "\n" + html

        return html


# ══════════════════════════════════════════════════════════════════════
#  Module-level convenience
# ══════════════════════════════════════════════════════════════════════

_generator = ContentImageGenerator()


async def analyze_and_generate_images(
    article_html: str,
    keyword: str,
    image_count: int = 3,
) -> list[dict]:
    """Analyze sections + generate all images. Returns specs with base64 data."""
    specs = await _generator.analyze_sections_for_images(article_html, keyword, image_count)
    if not specs:
        return []
    return await _generator.generate_all_images(specs, keyword)


async def generate_and_upload_images(
    article_html: str,
    keyword: str,
    image_count: int,
    site_url: str,
    wp_username: str,
    wp_app_password: str,
) -> tuple[list[dict], str]:
    """Full pipeline: analyze → generate → upload → inject into HTML."""
    images = await analyze_and_generate_images(article_html, keyword, image_count)
    if not images:
        return [], article_html

    # Upload to WP
    uploaded = await _generator.upload_images_to_wordpress(
        images, site_url, wp_username, wp_app_password,
    )

    # Inject into HTML
    enriched_html = ContentImageGenerator.inject_images_into_html(article_html, uploaded)

    return uploaded, enriched_html
