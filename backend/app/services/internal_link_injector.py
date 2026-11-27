"""
GenSeo AI — Internal Link Auto-Injector  ★  v5.0
===================================================
Automatically injects internal links into article HTML.
Rules: cluster-only links, ≥3 / ≤7 per article,
1+ Pillar link, diverse anchors.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from app.config import get_settings

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  Get Published URLs in Same Cluster
# ══════════════════════════════════════════════════════════════════════

def get_cluster_published_urls(
    db_session,
    cluster_id: int,
    workspace_id: int,
    exclude_entry_id: int = 0,
) -> list[dict]:
    """
    Get all published URLs within the same cluster.
    Returns list of {url, title, keyword, is_pillar}.
    """
    from app.models.calendar import CalendarEntry

    entries = (
        db_session.query(CalendarEntry)
        .filter(
            CalendarEntry.workspace_id == workspace_id,
            CalendarEntry.cluster_id == cluster_id,
            CalendarEntry.status == "published",
            CalendarEntry.wp_post_url.isnot(None),
            CalendarEntry.id != exclude_entry_id,
        )
        .all()
    )

    return [
        {
            "url": e.wp_post_url,
            "title": e.title,
            "keyword": e.keyword,
            "is_pillar": e.is_pillar,
        }
        for e in entries
    ]


# ══════════════════════════════════════════════════════════════════════
#  AI Link Injection
# ══════════════════════════════════════════════════════════════════════

async def inject_internal_links(
    html_content: str,
    cluster_urls: list[dict],
    article_keyword: str,
    article_title: str,
) -> dict:
    """
    Use AI to find natural positions in HTML to inject internal links.
    
    Args:
        html_content: The article HTML
        cluster_urls: List of {url, title, keyword, is_pillar} from same cluster
        article_keyword: Primary keyword of this article
        article_title: Title of this article
    
    Returns:
        {
            "html": modified HTML with links,
            "links_injected": [{anchor, target_url, position}],
            "pillar_linked": bool
        }
    """
    if not cluster_urls:
        return {
            "html": html_content,
            "links_injected": [],
            "pillar_linked": False,
        }

    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        logger.warning("Gemini API key not set, skip link injection")
        return {"html": html_content, "links_injected": [], "pillar_linked": False}

    from app.core.gemini import get_gemini_model
    model = get_gemini_model(json_mode=True)

    # Build URL list for AI
    url_list = "\n".join([
        f"- {'[PILLAR] ' if u['is_pillar'] else ''}{u['title']} | URL: {u['url']} | KW: {u['keyword']}"
        for u in cluster_urls[:10]  # limit to 10 URLs
    ])

    # Truncate HTML for AI context
    html_truncated = html_content[:8000] if len(html_content) > 8000 else html_content

    prompt = f"""Bạn là SEO specialist. Phân tích bài viết HTML dưới đây và tìm vị trí phù hợp
để chèn internal links. Chỉ link đến bài cùng cluster.

BÀI VIẾT HIỆN TẠI:
- Tiêu đề: {article_title}
- Keyword: {article_keyword}

DANH SÁCH BÀI CÙNG CLUSTER CÓ THỂ LINK TỚI:
{url_list}

QUY TẮC BẮT BUỘC:
1. Tối thiểu 3 links, tối đa 7 links
2. Phải có ít nhất 1 link đến bài PILLAR (nếu có)
3. Anchor text đa dạng, KHÔNG dùng exact match keyword lặp lại
4. Vị trí tự nhiên, không gượng ép
5. Không link 2 lần đến cùng 1 URL
6. Anchor text phải liên quan ngữ nghĩa với bài đích

HTML BÀI VIẾT:
{html_truncated}

Trả về JSON:
{{
  "links": [
    {{
      "anchor_text": "văn bản anchor tự nhiên",
      "target_url": "URL bài đích",
      "insert_after_text": "đoạn text ngắn 10-20 từ HIỆN CÓ trong bài mà sau đó sẽ chèn link",
      "is_pillar_link": true/false
    }}
  ]
}}

Chỉ trả về JSON, không giải thích."""

    try:
        response = model.generate_content(prompt)
        text = response.text.strip()
        text = re.sub(r"^```json\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        data = json.loads(text)
        links = data.get("links", [])
    except Exception as e:
        logger.error("AI link injection failed: %s", e)
        return {"html": html_content, "links_injected": [], "pillar_linked": False}

    # Apply links to HTML
    modified_html = html_content
    injected = []
    pillar_linked = False

    for link in links[:7]:  # enforce max 7
        anchor = link.get("anchor_text", "")
        target_url = link.get("target_url", "")
        insert_after = link.get("insert_after_text", "")

        if not anchor or not target_url or not insert_after:
            continue

        # Check if target_url is in our cluster
        valid_url = any(u["url"] == target_url for u in cluster_urls)
        if not valid_url:
            continue

        # Find and inject
        html_link = f'<a href="{target_url}" title="{anchor}">{anchor}</a>'

        if insert_after in modified_html:
            modified_html = modified_html.replace(
                insert_after,
                f"{insert_after} {html_link}",
                1,  # only first occurrence
            )
            injected.append({
                "anchor_text": anchor,
                "target_url": target_url,
                "position": insert_after[:50],
            })
            if link.get("is_pillar_link"):
                pillar_linked = True

    return {
        "html": modified_html,
        "links_injected": injected,
        "pillar_linked": pillar_linked,
    }
