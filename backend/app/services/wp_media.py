from __future__ import annotations
import base64, asyncio, mimetypes
from dataclasses import dataclass
from typing      import Optional

import httpx
import logging
from urllib.parse import urlparse

from app.services.web_scraper import SSRFBlockedError, block_private_targets
from app.utils.url_validator import host_is_blocked

logger = logging.getLogger(__name__)


def _is_public_http_url(url: str) -> bool:
    p = urlparse(url)
    return p.scheme in ("http", "https") and bool(p.hostname) and not host_is_blocked(p.hostname)


def _mime_from_filename(filename: str, fallback: str = "image/jpeg") -> str:
    """Infer MIME type from filename extension."""
    guessed, _ = mimetypes.guess_type(filename)
    return guessed if guessed and guessed.startswith("image/") else fallback


@dataclass
class WPMediaResult:
    index:     int
    wp_id:     Optional[int]
    wp_url:    Optional[str]
    alt_text:  str
    filename:  str
    error:     Optional[str] = None


async def upload_to_wp_media(
    image_bytes: bytes,
    filename:    str,
    alt_text:    str,
    index:       int,
    wp_url:      str  = "",
    wp_user:     str  = "",
    wp_password: str  = "",
) -> WPMediaResult:
    """
    Upload ảnh lên WordPress Media Library.
    Dùng Application Password (WP 5.6+).
    """
    # Credentials are only used with the URL they came with — never filled
    # from the server's WP_* env, or a caller-chosen wp_url would receive
    # the global WordPress password.
    wp_url = (wp_url or "").strip()

    if not all([wp_url, wp_user, wp_password]):
        return WPMediaResult(
            index=index, wp_id=None,
            wp_url=None, alt_text=alt_text,
            filename=filename,
            error="Thiếu WP credentials",
        )

    if not image_bytes:
        return WPMediaResult(
            index=index, wp_id=None,
            wp_url=None, alt_text=alt_text,
            filename=filename,
            error="Image bytes rỗng",
        )

    if not _is_public_http_url(wp_url):
        return WPMediaResult(
            index=index, wp_id=None,
            wp_url=None, alt_text=alt_text,
            filename=filename,
            error="WordPress URL không hợp lệ (chỉ http/https tới địa chỉ công cộng)",
        )

    credentials = base64.b64encode(
        f"{wp_user}:{wp_password}".encode()
    ).decode()

    api_base = (
        wp_url.rstrip("/")
        + "/wp-json/wp/v2"
    )

    try:
        async with httpx.AsyncClient(
            timeout=30, verify=False, follow_redirects=True,
            event_hooks={"request": [block_private_targets]},
        ) as client:
            # Upload file
            res = await client.post(
                f"{api_base}/media",
                headers={
                    "Authorization":
                        f"Basic {credentials}",
                    "Content-Disposition":
                        f'attachment; filename="{filename}"',
                    "Content-Type": _mime_from_filename(filename),
                },
                content=image_bytes,
            )
            res.raise_for_status()
            data = res.json()

            media_id  = data["id"]
            media_url = data["source_url"]

            # Update alt text + caption
            await client.post(
                f"{api_base}/media/{media_id}",
                headers={
                    "Authorization":
                        f"Basic {credentials}",
                    "Content-Type": "application/json",
                },
                json={
                    "alt_text": alt_text,
                    "caption":  alt_text,
                    "title":    filename.replace(
                        ".jpg", ""
                    ),
                },
            )

            return WPMediaResult(
                index    = index,
                wp_id    = media_id,
                wp_url   = media_url,
                alt_text = alt_text,
                filename = filename,
            )

    except httpx.HTTPStatusError as e:
        return WPMediaResult(
            index=index, wp_id=None,
            wp_url=None, alt_text=alt_text,
            filename=filename,
            error=f"WordPress trả về HTTP {e.response.status_code}",
        )
    except SSRFBlockedError:
        return WPMediaResult(
            index=index, wp_id=None,
            wp_url=None, alt_text=alt_text,
            filename=filename,
            error="WordPress URL không hợp lệ (chỉ http/https tới địa chỉ công cộng)",
        )
    except Exception as e:
        logger.warning("WP media upload failed: %s", e)
        return WPMediaResult(
            index=index, wp_id=None,
            wp_url=None, alt_text=alt_text,
            filename=filename,
            error="Upload ảnh lên WordPress thất bại",
        )


async def upload_images_batch(
    images:      list,          # list[GeneratedImage]
    keyword:     str  = "",
    wp_url:      str  = "",
    wp_user:     str  = "",
    wp_password: str  = "",
    max_concurrent: int = 2,
) -> list[WPMediaResult]:
    """Upload nhiều ảnh lên WP song song."""
    sem = asyncio.Semaphore(max_concurrent)

    async def _bounded(img) -> WPMediaResult:
        async with sem:
            slug = (
                keyword.lower()
                .replace(" ", "-")[:30]
            )
            filename = (
                f"{slug}-{img.index + 1}.jpg"
            )
            alt = (
                img.prompt[:100]
                if img.prompt
                else keyword
            )
            return await upload_to_wp_media(
                image_bytes = img.image_bytes,
                filename    = filename,
                alt_text    = alt,
                index       = img.index,
                wp_url      = wp_url,
                wp_user     = wp_user,
                wp_password = wp_password,
            )

    tasks = [
        _bounded(img)
        for img in images
        if not img.error
    ]
    return await asyncio.gather(*tasks)
