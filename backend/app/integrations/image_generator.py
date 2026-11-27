# backend/app/integrations/image_generator.py
# Gemini native image generation (Imagen predict API was removed from the
# Gemini Developer API by Google — it now requires Vertex AI/Enterprise
# Agent Platform mode — so this uses generate_content with a gemini-*-image
# model instead).

from google import genai
from google.genai import types

from app.config import get_settings


async def generate_featured_image(
    keyword: str,
    niche: str = "SEO Blog"
) -> bytes:
    """
    Generate featured image dùng Gemini native image generation.
    Model: settings.IMAGE_MODEL_FEATURED (mặc định gemini-3-pro-image)
    """
    settings = get_settings()
    client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)

    prompt = (
        f"Professional blog featured image. "
        f"Topic: '{keyword}'. "
        f"Style: modern flat design, clean minimal. "
        f"Color: blue-white professional. "
        f"No text, no watermark. "
        f"Suitable for Vietnamese business blog."
    )

    response = await client.aio.models.generate_content(
        model=settings.IMAGE_MODEL_FEATURED,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["IMAGE"],
            image_config=types.ImageConfig(aspect_ratio="16:9"),
        ),
    )

    parts = response.candidates[0].content.parts if response.candidates else []
    image_part = next((p for p in (parts or []) if p.inline_data), None)
    if image_part is None:
        raise ValueError("Không có ảnh trong response (có thể bị safety filter chặn)")
    return image_part.inline_data.data
