"""
GenSeo AI — Internal Link Suggester  ★  Content Engine Feature
================================================================
Fetch published posts from WordPress and suggest relevant internal
links for new content using Gemini AI semantic matching.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

import httpx
from google import genai
from google.genai import types

from app.config import get_settings
from app.services.web_scraper import block_private_targets

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  TYPES
# ══════════════════════════════════════════════════════════════════════

class InternalLinkSuggestion:
    """A single internal link suggestion.

    For NATURAL placement, `anchor_text` is a phrase copied VERBATIM from the new
    article's body, and `context_sentence` is the full sentence that contains it —
    so the editor can locate that exact text and turn it into a link in place
    (instead of dropping a floating anchor at the cursor). `anchor_in_text` says
    whether the anchor was verified to exist verbatim in the article.
    """

    def __init__(
        self,
        post_title: str,
        post_url: str,
        anchor_text: str,
        context_sentence: str,
        relevance_score: float,
        anchor_in_text: bool = False,
    ):
        self.post_title = post_title
        self.post_url = post_url
        self.anchor_text = anchor_text
        self.context_sentence = context_sentence
        self.relevance_score = relevance_score
        self.anchor_in_text = anchor_in_text

    def to_dict(self) -> dict:
        # relevance stored 0..1 → expose as 0..100 for the UI
        score = self.relevance_score
        score100 = int(round(score * 100)) if score <= 1 else int(round(score))
        return {
            # field names the frontend reads
            "title": self.post_title,
            "url": self.post_url,
            "anchor_text": self.anchor_text,
            "context": self.context_sentence,
            "context_sentence": self.context_sentence,
            "anchor_in_text": self.anchor_in_text,
            "relevance_score": score100,
        }


# ══════════════════════════════════════════════════════════════════════
#  WORDPRESS POSTS FETCHER
# ══════════════════════════════════════════════════════════════════════

async def _fetch_wp_posts(
    site_url: str,
    wp_username: Optional[str] = None,
    wp_app_password: Optional[str] = None,
    per_page: int = 50,
    public_url_pattern: Optional[str] = None,
) -> list[dict]:
    """Fetch published posts from WordPress REST API.

    ``url`` is the address a reader can open. On a headless site the WordPress
    permalink is not that address (image-wp.matbao.in/<slug>/ vs
    matbao.in/articles/<slug>), and suggesting the CMS host would put links to
    a duplicate copy of the site into freshly written articles.
    """
    from app.services.public_url import build_public_url
    api_url = f"{site_url.rstrip('/')}/wp-json/wp/v2/posts"
    params = {
        "per_page": per_page,
        "status": "publish",
        "orderby": "date",
        "order": "desc",
        "_fields": "id,title,link,slug,excerpt,date",
    }
    headers = {"Accept": "application/json"}
    auth = None
    if wp_username and wp_app_password:
        auth = (wp_username, wp_app_password.replace(" ", ""))

    try:
        async with httpx.AsyncClient(
            timeout=20, event_hooks={"request": [block_private_targets]},
        ) as client:
            response = await client.get(api_url, params=params, headers=headers, auth=auth)
            response.raise_for_status()
            posts = response.json()
            return [
                {
                    "id": p["id"],
                    "title": re.sub(r"<[^>]+>", "", p.get("title", {}).get("rendered", "")),
                    "url": (
                        build_public_url(public_url_pattern, p.get("slug", ""))
                        or p.get("link", "")
                    ),
                    "slug": p.get("slug", ""),
                    "excerpt": re.sub(r"<[^>]+>", "", p.get("excerpt", {}).get("rendered", ""))[:200],
                    "date": p.get("date", ""),
                }
                for p in posts
            ]
    except Exception as e:
        logger.warning("Failed to fetch WP posts from %s: %s", site_url, e)
        return []


# ══════════════════════════════════════════════════════════════════════
#  MAIN SUGGESTER
# ══════════════════════════════════════════════════════════════════════

async def suggest_internal_links(
    keyword: str,
    content_html: str,
    site_url: str,
    wp_username: Optional[str] = None,
    wp_app_password: Optional[str] = None,
    _posts: Optional[list] = None,
    public_url_pattern: Optional[str] = None,
) -> list[InternalLinkSuggestion]:
    """
    Fetch published posts from WordPress, then use Gemini AI to find
    the most relevant posts for internal linking based on the new content.
    `_posts`: pass already-fetched posts to skip the WP round-trip.

    Returns up to 5 link suggestions with anchor text and placement.
    """
    settings = get_settings()

    # ── 1. Fetch existing posts (or reuse pre-fetched) ──
    posts = _posts if _posts is not None else await _fetch_wp_posts(
        site_url, wp_username, wp_app_password, public_url_pattern=public_url_pattern
    )
    if not posts:
        logger.info("No published posts found for internal link suggestions")
        return []

    # ── 2. Extract headings from new content ──
    headings = []
    for m in re.finditer(r"<(h[1-4])[^>]*>(.*?)</\1>", content_html, re.I | re.S):
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        if text:
            headings.append({"level": m.group(1), "text": text})

    content_text = re.sub(r"<[^>]+>", " ", content_html)
    content_text = re.sub(r"\s+", " ", content_text).strip()[:3000]

    # ── 3. Build post catalog for AI ──
    posts_catalog = "\n".join(
        f"[{i+1}] Title: {p['title']} | URL: {p['url']} | Excerpt: {p['excerpt']}"
        for i, p in enumerate(posts[:30])  # Max 30 posts for context
    )

    headings_str = "\n".join(f"  {h['level'].upper()}: {h['text']}" for h in headings)

    # ── 4. AI suggestion ──
    if not settings.GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY not set — skipping internal link suggestion")
        return []

    prompt = f"""
Bạn là SEO Specialist. Gợi ý internal links bằng cách BIẾN CHỮ CÓ SẴN trong bài
mới thành link — KHÔNG tự nghĩ ra anchor mới.

## BÀI VIẾT MỚI:
Keyword: {keyword}
Headings:
{headings_str}

Nội dung (nguyên văn để bạn trích anchor):
{content_text[:3000]}

## DANH SÁCH BÀI CŨ ĐÃ PUBLISH:
{posts_catalog}

## YÊU CẦU (RẤT QUAN TRỌNG):
Chọn tối đa 5 bài cũ PHÙ HỢP NHẤT để link vào bài mới. Mỗi link:
- "suggested_anchor": một cụm từ 2-6 từ ĐƯỢC COPY NGUYÊN VĂN (chính xác từng ký tự,
  kể cả dấu) từ phần "Nội dung" ở trên. TUYỆT ĐỐI KHÔNG bịa cụm không có trong bài.
  Chọn cụm danh từ tự nhiên, đúng ngữ cảnh của bài đích (không nhồi keyword).
- "context_sentence": NGUYÊN câu trong bài có chứa cụm anchor đó (copy nguyên văn,
  để xác định đúng vị trí).
- "relevance_score": 0.0 đến 1.0.

Trả về JSON array (CHỈ array, KHÔNG wrap object):
[
  {{
    "post_index": 1,
    "suggested_anchor": "chữ ký số",
    "context_sentence": "Doanh nghiệp dùng chữ ký số để xác thực giao dịch điện tử.",
    "relevance_score": 0.92
  }}
]
Nếu không tìm được cụm phù hợp CÓ THẬT trong bài cho một post → bỏ qua post đó.
Nếu không có gì liên quan → trả [].
"""

    try:
        gemini_client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)
        response = await gemini_client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.3,
                # gemini-3.5-flash is a THINKING model — thinking tokens are billed
                # against max_output_tokens; without disabling it, thinking ate the
                # 2048 budget and the JSON came back empty → no link suggestions.
                max_output_tokens=4096,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
                response_mime_type="application/json",
            ),
        )

        raw = response.text.strip()
        try:
            suggestions_data = json.loads(raw)
        except json.JSONDecodeError:
            fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw)
            if fence:
                suggestions_data = json.loads(fence.group(1))
            else:
                start = raw.find("[")
                end = raw.rfind("]")
                suggestions_data = json.loads(raw[start:end + 1]) if start != -1 else []

        # Ensure it's a list
        if isinstance(suggestions_data, dict):
            suggestions_data = suggestions_data.get("suggestions", [])

        # Lowercased haystack for verbatim verification (collapse whitespace).
        haystack = re.sub(r"\s+", " ", content_text).strip().lower()

        results: list[InternalLinkSuggestion] = []
        for item in suggestions_data[:5]:
            post_idx = item.get("post_index", 1) - 1
            if not (0 <= post_idx < len(posts)):
                continue
            post = posts[post_idx]
            anchor = (item.get("suggested_anchor") or "").strip()
            context = (item.get("context_sentence") or "").strip()
            if not anchor:
                continue

            # Verify the anchor is REAL text from the article (so the editor can
            # linkify it in place). Accept if the anchor OR its context sentence
            # is found verbatim; flag whether the anchor itself matched.
            anchor_norm = re.sub(r"\s+", " ", anchor).lower()
            context_norm = re.sub(r"\s+", " ", context).lower()
            anchor_found = anchor_norm in haystack
            context_found = bool(context_norm) and context_norm in haystack

            # Drop hallucinated suggestions where neither anchor nor context exists.
            if not anchor_found and not context_found:
                logger.info("Skip internal link (anchor not in article): '%s'", anchor)
                continue

            results.append(InternalLinkSuggestion(
                post_title=post["title"],
                post_url=post["url"],
                anchor_text=anchor,
                context_sentence=context,
                relevance_score=min(1.0, max(0.0, float(item.get("relevance_score", 0.5)))),
                anchor_in_text=anchor_found,
            ))

        logger.info("Internal link suggestions: %d links for keyword '%s'", len(results), keyword)
        return results

    except Exception as e:
        logger.error("Internal link suggestion failed: %s", e)
        return []
