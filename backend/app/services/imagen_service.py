from __future__ import annotations
import os, io, base64, asyncio
from dataclasses import dataclass
from typing      import Optional

from google import genai
from google.genai import types as genai_types

IMAGEN_MODEL   = os.getenv(
    "IMAGEN_MODEL",
    "gemini-3.1-flash-image"
)


from app.config import get_settings

@dataclass
class GeneratedImage:
    index:       int
    prompt:      str
    image_bytes: bytes
    mime_type:   str = "image/jpeg"
    wp_url:      Optional[str] = None
    wp_id:       Optional[int] = None
    error:       Optional[str] = None


def _get_client() -> tuple[genai.Client, str]:
    settings = get_settings()
    api_key = settings.GEMINI_API_KEY or ""  # khoá theo khách; không rơi về env thô
    model = settings.IMAGE_MODEL_SECTION or "gemini-3.1-flash-image"

    # Google removed Imagen (predict-based) access from the Gemini Developer
    # API — it now requires Vertex AI ("Enterprise Agent Platform") mode.
    # Auto-fix any leftover "imagen-*" config to the native Gemini image model.
    if "imagen" in model.lower():
        model = "gemini-3.1-flash-image"

    if not api_key:
        raise __import__("app.core.gemini", fromlist=["GeminiNotConfigured"]).GeminiNotConfigured("Chưa cấu hình khoá Google Gemini cho tài khoản này")
        
    if not api_key:  # khoá rỗng: SDK sẽ tự tìm khoá trong env — không cho
        from app.core.gemini import GeminiNotConfigured
        raise GeminiNotConfigured("Chưa cấu hình khoá Google Gemini cho tài khoản này")
    client = genai.Client(
        api_key=api_key,
        http_options={'api_version': 'v1beta'}
    )
    return client, model


async def generate_image(
    prompt:       str,
    index:        int  = 0,
    aspect_ratio: str  = "16:9",
) -> GeneratedImage:
    """
    Generate 1 ảnh bằng Gemini native image generation (Imagen predict API đã
    bị Google gỡ khỏi Gemini Developer API — giờ chỉ còn qua Vertex AI/Enterprise
    Agent Platform, nên dùng generate_content với model gemini-*-image thay thế).
    aspect_ratio: "16:9" | "1:1" | "4:3"
    """
    client, model = _get_client()

    # Thêm quality modifiers vào prompt
    enhanced = (
        prompt.strip().rstrip(".")
        + ", professional editorial photography, clean composition, "
          "sharp focus, soft studio lighting, 8K resolution"
    )

    loop = asyncio.get_event_loop()
    MAX_RETRIES = 2

    for attempt in range(MAX_RETRIES + 1):
        try:
            def _run():
                return client.models.generate_content(
                    model   = model,
                    contents = enhanced,
                    config   = genai_types.GenerateContentConfig(
                        response_modalities = ["IMAGE"],
                        image_config        = genai_types.ImageConfig(aspect_ratio=aspect_ratio),
                    ),
                )

            response = await asyncio.wait_for(loop.run_in_executor(None, _run), timeout=40)
            if not response.candidates:
                raise ValueError("SAFETY: không có candidate nào trong response (bị chặn trước khi tạo ảnh)")
            parts = response.candidates[0].content.parts or []
            image_part = next((p for p in parts if p.inline_data), None)
            if image_part is None:
                raise ValueError("SAFETY: không có ảnh trong response (có thể bị safety filter chặn)")

            return GeneratedImage(
                index       = index,
                prompt      = enhanced,
                image_bytes = image_part.inline_data.data,
                mime_type   = image_part.inline_data.mime_type or "image/jpeg",
            )

        except Exception as e:
            is_timeout = isinstance(e, asyncio.TimeoutError)
            err_str = str(e)
            # Retry on 503 (overloaded), quota, or a timeout — all
            # transient-load symptoms — with exponential backoff.
            is_retryable = is_timeout or any(code in err_str for code in ["503", "UNAVAILABLE", "overloaded", "quota"])
            if is_retryable and attempt < MAX_RETRIES:
                wait_sec = 2 ** attempt  # 1s, 2s
                await asyncio.sleep(wait_sec)
                continue
            # Build user-friendly error message
            if is_timeout:
                friendly = "Quá thời gian chờ Gemini Image API. Vui lòng thử lại."
            elif "503" in err_str or "UNAVAILABLE" in err_str:
                friendly = "Gemini Image API đang quá tải (503). Thử lại sau vài giây."
            elif "quota" in err_str.lower():
                friendly = "Hết quota Gemini Image API hôm nay."
            elif "SAFETY" in err_str or "safety" in err_str:
                friendly = "Nội dung bị từ chối bởi safety filter. Thử prompt khác."
            else:
                friendly = f"Tạo ảnh lỗi: {err_str[:150]}"
            return GeneratedImage(
                index=index, prompt=prompt, image_bytes=b"", error=friendly
            )

    # Should never reach here, but satisfies type checker
    return GeneratedImage(index=index, prompt=prompt, image_bytes=b"", error="Tạo ảnh thất bại sau nhiều lần thử")


async def generate_images_batch(
    prompts: list[dict],    # [{index, prompt, type}]
    max_concurrent: int = 3,
) -> list[GeneratedImage]:
    """Generate nhiều ảnh song song."""
    sem = asyncio.Semaphore(max_concurrent)

    async def _bounded(p: dict) -> GeneratedImage:
        async with sem:
            ratio = (
                "16:9"
                if p.get("type") == "cover"
                else "16:9"
            )
            return await generate_image(
                prompt       = p["prompt"],
                index        = p["index"],
                aspect_ratio = ratio,
            )

    tasks  = [_bounded(p) for p in prompts]
    return await asyncio.gather(*tasks)
