"""
Durable hosting for AI-generated content images.

`data/media/` on the backend container has no persistent volume — every
redeploy/rebuild wipes it, silently breaking every `<img src="/media/...">`
ever inserted into an article (see Content Engine image-loss incident,
2026-09-17). Route freshly generated images to storage that survives
independently of this container instead of writing them to local disk.
"""
from __future__ import annotations

import base64
import logging

from app.models.database import SessionLocal
from app.models.workspace import Workspace

logger = logging.getLogger(__name__)


async def persist_generated_image(
    image_bytes: bytes,
    workspace_id: int,
    filename: str,
    alt_text: str = "",
    mime_type: str = "image/jpeg",
) -> str:
    """
    Returns a durable `src` for a freshly generated image:
      - WordPress workspaces with configured credentials → a real Media
        Library URL (lives on the WP site, not on this server).
      - Everything else (matbao_news, missing WP creds, upload failure)
        → a base64 data: URI embedded directly in content_html, so the
        image is stored in Postgres (which is backed up) instead of on
        this container's ephemeral filesystem.
    """
    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    finally:
        db.close()

    # Gate on credentials, not platform_type. A headless site still stores its
    # media in WordPress (matbao.in serves images from image-wp.matbao.in), and
    # the old platform check sent those uploads down the base64 fallback — which
    # bloats the article and has already caused images to be dropped on reload.
    if ws and ws.wp_username and ws.wp_app_password and ws.wp_base_url:
        from app.services.wp_media import upload_to_wp_media
        result = await upload_to_wp_media(
            image_bytes=image_bytes,
            filename=filename,
            alt_text=alt_text or filename,
            index=0,
            wp_url=ws.wp_base_url,
            wp_user=ws.wp_username,
            wp_password=ws.wp_app_password,
        )
        if result.wp_url:
            return result.wp_url
        logger.warning(
            "WP media upload failed for workspace %s, falling back to base64: %s",
            workspace_id, result.error,
        )

    encoded = base64.b64encode(image_bytes).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"
