"""
GenSeo AI — WordPress Publisher Service  ★  Content Engine Feature
===================================================================
Publish or schedule articles to WordPress via REST API.
Supports Rank Math & Yoast SEO meta injection.
Full image upload pipeline: upload → inject → publish.
"""

from app.services.publication_permission import PublicationHeld, require_publication_check
import asyncio
import base64
import json
import logging
import mimetypes
import os
import re
import subprocess
import tempfile
from datetime import datetime
from typing import Optional


def _is_public_http_url(url: str) -> bool:
    """curl gets the URL as-is: only http(s) to a public host may reach it."""
    from urllib.parse import urlparse
    from app.utils.url_validator import host_is_blocked
    p = urlparse(url or "")
    return p.scheme in ("http", "https") and bool(p.hostname) and not host_is_blocked(p.hostname)


def _mime_from_filename(filename: str, fallback: str = "image/jpeg") -> str:
    guessed, _ = mimetypes.guess_type(filename)
    return guessed if guessed and guessed.startswith("image/") else fallback

logger = logging.getLogger(__name__)


class WPPublishResult:
    """Result of a WordPress publish/schedule operation."""

    def __init__(
        self,
        success: bool = False,
        post_id: int = 0,
        post_url: str = "",
        status: str = "",
        error: str = "",
        images_uploaded: int = 0,
        schema_meta_sync: str = "",
    ):
        self.success = success
        self.post_id = post_id
        self.post_url = post_url
        self.status = status
        self.error = error
        self.images_uploaded = images_uploaded
        # "" (n/a) | success | warning (helper not installed → meta dropped)
        self.schema_meta_sync = schema_meta_sync

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "post_id": self.post_id,
            "post_url": self.post_url,
            "status": self.status,
            "error": self.error,
            "images_uploaded": self.images_uploaded,
            "schema_meta_sync": self.schema_meta_sync,
        }


# ══════════════════════════════════════════════════════════════════════
#  IMAGE UPLOAD TO WP MEDIA LIBRARY
# ══════════════════════════════════════════════════════════════════════

async def upload_media_to_wp(
    site_url: str,
    wp_username: str,
    wp_app_password: str,
    image_bytes: bytes,
    filename: str,
    alt_text: str = "",
    title: str = "",
) -> dict:
    """
    Upload a single image to WordPress Media Library.
    Returns: { id, source_url } or raises Exception.
    """
    if not _is_public_http_url(site_url):
        raise ValueError("WordPress site URL không hợp lệ (chỉ http/https tới địa chỉ công cộng)")
    api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/media"
    auth_str = f"{wp_username}:{wp_app_password.replace(' ', '')}"

    # Write image bytes to temp file
    tmp_file = None
    try:
        tmp_file = tempfile.NamedTemporaryFile(delete=False, suffix=f"_{filename}")
        tmp_file.write(image_bytes)
        tmp_file.close()

        # Use curl to upload
        cmd = [
            "curl", "-s", "-k", "--proto", "=http,https", "--proto-redir", "=http,https",
            "-X", "POST",
            "-u", auth_str,
            "-H", f'Content-Disposition: attachment; filename="{filename}"',
            "-H", f"Content-Type: {_mime_from_filename(filename)}",
            "--data-binary", f"@{tmp_file.name}",
            "--max-time", "60",
            api_url,
        ]

        def run_curl_upload():
            return subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace'
            )

        proc = await asyncio.to_thread(run_curl_upload)

        if proc.returncode != 0:
            raise Exception(f"curl upload failed (rc={proc.returncode}): {proc.stderr[:300]}")

        response_text = proc.stdout
        media = json.loads(response_text)

        if "id" not in media:
            raise Exception(f"WP media upload failed: {response_text[:300]}")

        media_id = media.get("id", 0)
        source_url = media.get("source_url", "")

        # Update alt text + title
        if media_id and (alt_text or title):
            try:
                update_body = {}
                if alt_text:
                    update_body["alt_text"] = alt_text
                if title:
                    update_body["title"] = title
                update_json = json.dumps(update_body)
                update_cmd = [
                    "curl", "-s", "-k", "--proto", "=http,https", "--proto-redir", "=http,https",
                    "-X", "POST",
                    "-u", auth_str,
                    "-H", "Content-Type: application/json",
                    "-d", update_json,
                    "--max-time", "15",
                    f"{api_url}/{media_id}",
                ]
                def run_curl_update():
                    return subprocess.run(update_cmd, capture_output=True)
                await asyncio.to_thread(run_curl_update)
            except Exception:
                pass  # Non-critical

        logger.info("Uploaded media to WP: %s → id=%d url=%s", filename, media_id, source_url)
        return {"id": media_id, "source_url": source_url}

    finally:
        if tmp_file and os.path.exists(tmp_file.name):
            try:
                os.unlink(tmp_file.name)
            except Exception:
                pass


# ══════════════════════════════════════════════════════════════════════
#  INJECT IMAGES INTO HTML CONTENT
# ══════════════════════════════════════════════════════════════════════

def inject_images_into_html(
    html_content: str,
    uploaded_images: list[dict],
) -> str:
    """
    Insert <figure><img/></figure> after each matching H2 heading.
    Featured image is skipped here — it's set via featured_media on the post.
    """
    for img in uploaded_images:
        if img.get("is_featured"):
            continue  # Featured image handled via WP featured_media

        wp_url = img.get("wp_media_url") or img.get("source_url", "")
        if not wp_url:
            continue

        alt = img.get("alt_text", "")
        section_title = img.get("section_title", "")
        media_id = img.get("wp_media_id") or img.get("id", 0)

        figure_html = (
            f'\n<figure class="wp-block-image size-full">'
            f'<img src="{wp_url}" alt="{alt}" '
            f'class="wp-image-{media_id}" '
            f'loading="lazy" width="800" height="450" '
            f'style="width:100%;height:auto;border-radius:8px;" />'
            f'<figcaption>{alt}</figcaption>'
            f'</figure>\n'
        )

        # Find matching H2 and insert after it
        if section_title:
            escaped = re.escape(section_title[:20])
            pattern = re.compile(
                rf"(<h2[^>]*>[^<]*{escaped}[^<]*</h2>)",
                re.I,
            )
            match = pattern.search(html_content)
            if match:
                insert_pos = match.end()
                html_content = html_content[:insert_pos] + figure_html + html_content[insert_pos:]

    return html_content


# ══════════════════════════════════════════════════════════════════════
#  MAIN PUBLISH FUNCTION
# ══════════════════════════════════════════════════════════════════════

async def publish_to_wordpress(
    site_url: str,
    wp_username: str,
    wp_app_password: str,
    title: str,
    html_content: str,
    meta_title: str = "",
    meta_description: str = "",
    slug: str = "",
    categories: list[int] | None = None,
    tags: list[int] | None = None,
    publish_now: bool = True,
    scheduled_at: Optional[str] = None,
    seo_plugin: str = "rankmath",
    focus_keyword: str = "",
    schema_json: str = "",
    images: list[dict] | None = None,
    override_featured_media_id: int = 0,
    schema_meta: dict | None = None,
    publication_check=None,
) -> WPPublishResult:
    """
    Full publish pipeline:
    1. Upload images to WP Media Library
    2. Inject images into HTML content
    3. Create/schedule post
    4. Set featured image
    5. Inject SEO meta
    """
    require_publication_check(publication_check)
    if not _is_public_http_url(site_url):
        return WPPublishResult(
            success=False,
            error="WordPress site URL không hợp lệ (chỉ http/https tới địa chỉ công cộng)",
        )
    api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/posts"
    auth = (wp_username, wp_app_password.replace(" ", ""))

    # ── STEP 1: Upload images ──
    uploaded_images: list[dict] = []
    featured_media_id: int = override_featured_media_id
    images_to_process = images or []

    # Honor images already uploaded to WP (wp_media_id set, image_base64 cleared).
    # This happens when /generate-images with workspace_id pre-uploads images.
    if not featured_media_id:
        for img in images_to_process:
            if img.get("is_featured") and img.get("wp_media_id"):
                featured_media_id = int(img["wp_media_id"])
                break

    # Also collect pre-uploaded images into uploaded_images for HTML injection
    for img in images_to_process:
        if img.get("wp_media_id") and not img.get("image_base64"):
            uploaded_images.append(img)

    for img in images_to_process:
        # Only process approved + successful images
        if img.get("status") != "success":
            continue

        # Get image bytes from base64
        image_b64 = img.get("image_base64", "")
        if not image_b64:
            continue

        try:
            image_bytes = base64.b64decode(image_b64)
            media = await upload_media_to_wp(
                site_url=site_url,
                wp_username=wp_username,
                wp_app_password=wp_app_password,
                image_bytes=image_bytes,
                filename=img.get("file_name", "image.jpg"),
                alt_text=img.get("alt_text", ""),
                title=img.get("section_title", ""),
            )

            uploaded = {
                **img,
                "wp_media_id": media["id"],
                "wp_media_url": media["source_url"],
            }
            uploaded_images.append(uploaded)

            if img.get("is_featured"):
                featured_media_id = media["id"]

            logger.info(
                "Image uploaded: %s → media_id=%d featured=%s",
                img.get("file_name"), media["id"], img.get("is_featured"),
            )
            # Sleep 1.5s to avoid triggering LiteSpeed anti-bot RC=35 on consecutive curl requests
            await asyncio.sleep(1.5)
        except PublicationHeld:
            raise
        except Exception as e:
            logger.error("Failed to upload image %s: %s", img.get("file_name"), e)
            # Continue with other images

    # ── STEP 2: Inject images into HTML ──
    content_with_images = html_content
    if uploaded_images:
        content_with_images = inject_images_into_html(html_content, uploaded_images)

    # ── STEP 3: Build post payload ──
    post_data: dict = {
        "title": title,
        "content": content_with_images,
        "status": "publish" if publish_now else "future",
        "format": "standard",
    }

    if featured_media_id:
        post_data["featured_media"] = featured_media_id

    if slug:
        post_data["slug"] = slug

    if categories:
        post_data["categories"] = categories

    if tags:
        post_data["tags"] = tags

    # Schedule post
    if not publish_now and scheduled_at:
        post_data["status"] = "future"
        post_data["date"] = scheduled_at

    # ── SEO meta (Rank Math / Yoast) ──
    meta_fields = {}

    if seo_plugin == "rankmath":
        if meta_title:
            meta_fields["rank_math_title"] = meta_title
        elif title:
            meta_fields["rank_math_title"] = title
            
        if focus_keyword:
            meta_fields["rank_math_focus_keyword"] = focus_keyword
        if meta_description:
            meta_fields["rank_math_description"] = meta_description
        if schema_json:
            meta_fields["rank_math_schema"] = schema_json
    elif seo_plugin == "yoast":
        if meta_title:
            meta_fields["_yoast_wpseo_title"] = meta_title
        elif title:
            meta_fields["_yoast_wpseo_title"] = title
            
        if focus_keyword:
            meta_fields["_yoast_wpseo_focuskw"] = focus_keyword
        if meta_description:
            meta_fields["_yoast_wpseo_metadesc"] = meta_description

    # GenSeo schema via post meta (rendered by the WP helper at wp_head).
    # Requires the helper to have registered these keys for REST write.
    if schema_meta:
        meta_fields.update(schema_meta)

    if meta_fields:
        post_data["meta"] = meta_fields

    # ── STEP 4: Send to WordPress via curl ──
    api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/posts"
    auth_str = f"{wp_username}:{wp_app_password.replace(' ', '')}"
    payload_json = json.dumps(post_data, ensure_ascii=False)

    try:
        # Sleep slightly before the final post publish to avoid curl rc=35 block
        await asyncio.sleep(1.5)
        
        cmd = [
            "curl", "-s", "-k", "--proto", "=http,https", "--proto-redir", "=http,https",
            "-X", "POST",
            "-u", auth_str,
            "-H", "Content-Type: application/json",
            "-d", payload_json,
            "--max-time", "60",
            api_url,
        ]

        def run_curl_publish():
            require_publication_check(publication_check)
            return subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='replace'
            )

        proc = await asyncio.to_thread(run_curl_publish)

        if proc.returncode != 0:
            logger.error("WordPress curl failed (rc=%d): %s", proc.returncode, proc.stderr[:300])
            return WPPublishResult(
                success=False,
                error=f"Curl error: {proc.stderr[:300]}",
                images_uploaded=len(uploaded_images),
            )

        response_text = proc.stdout

        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            logger.error("Invalid JSON from WP: %s", response_text[:300])
            return WPPublishResult(
                success=False,
                error="WordPress trả về phản hồi không hợp lệ (không phải JSON)",
                images_uploaded=len(uploaded_images),
            )

        # Check for WP error response
        if "code" in result and "message" in result:
            error_code = result.get("code", "")
            error_msg = result.get("message", "")
            logger.error("WordPress publish failed: %s — %s", error_code, error_msg)
            return WPPublishResult(
                success=False,
                error=f"WP Error: {error_code} — {error_msg}",
                images_uploaded=len(uploaded_images),
            )

        # Success
        post_url = result.get("link", "")
        post_id = result.get("id", 0)
        status = result.get("status", "")

        # Verify schema-meta sync: WP echoes back registered meta in the create
        # response. If we sent _genseo_schema_* but it didn't come back, the keys
        # aren't registered (helper not installed) → WP silently dropped them.
        schema_meta_sync = ""
        if schema_meta:
            returned_meta = result.get("meta") or {}
            if isinstance(returned_meta, dict) and returned_meta.get("_genseo_schema_jsonld"):
                schema_meta_sync = "success"
            else:
                schema_meta_sync = "warning"
                logger.warning(
                    "Schema meta NOT persisted on %s (post %s) — WP site chưa register "
                    "_genseo_schema_* (cài GenSeo Schema Helper).", site_url, post_id)

        logger.info(
            "WordPress publish success: post_id=%d url=%s status=%s images=%d schema_meta=%s",
            post_id, post_url, status, len(uploaded_images), schema_meta_sync or "n/a",
        )

        return WPPublishResult(
            success=True,
            post_id=post_id,
            post_url=post_url,
            status=status,
            images_uploaded=len(uploaded_images),
            schema_meta_sync=schema_meta_sync,
        )

    except PublicationHeld:
        raise
    except Exception as e:
        logger.error("WordPress publish exception: %s", e, exc_info=True)  # TODO: verify no sensitive data in response body
        return WPPublishResult(
            success=False,
            error=f"Lỗi không xác định: {str(e)}",
            images_uploaded=len(uploaded_images),
        )


async def fetch_wp_categories(
    site_url: str,
    wp_username: str,
    wp_app_password: str
) -> list[dict]:
    """Fetch all categories from WordPress via REST API."""
    import subprocess
    import asyncio
    import json
    
    if not _is_public_http_url(site_url):
        return []
    api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/categories?per_page=100"
    auth_str = f"{wp_username}:{wp_app_password.replace(' ', '')}"
    
    cmd = [
        "curl", "-s", "-k", "--proto", "=http,https", "--proto-redir", "=http,https",
        "-u", auth_str,
        "--max-time", "15",
        api_url,
    ]
    
    def run_fetch():
        return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        
    proc = await asyncio.to_thread(run_fetch)
    if proc.returncode != 0:
        logger.error(f"Failed to fetch WP categories: {proc.stderr[:200]}")
        return []
        
    try:
        data = json.loads(proc.stdout)
        if isinstance(data, list):
            return [{"id": c["id"], "name": c["name"]} for c in data if "id" in c and "name" in c]
    except Exception as e:
        logger.error(f"Error parsing WP categories: {e}")
        
    return []
