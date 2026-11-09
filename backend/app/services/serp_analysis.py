"""
SERP Analysis Service
=====================
Fetches and analyzes top 10 SERP results for a keyword.
Uses Serper API for real Google data.
Returns structured overview: results, content types, features, and opportunities.
"""
import os
import re
import logging
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

SERPER_URL = "https://google.serper.dev/search"

# Content type classification patterns
CONTENT_TYPE_PATTERNS = {
    "listicle": r"(top \d+|best \d+|\d+ (?:cách|mẹo|bước|loại|phần mềm|công cụ)|danh sách)",
    "guide": r"(hướng dẫn|guide|how to|cách|tutorial|từ a-z|chi tiết)",
    "review": r"(đánh giá|review|so sánh|comparison|vs\b)",
    "product": r"(giá|mua|bán|price|shop|order|đặt hàng)",
    "news": r"(tin tức|news|\d{4}|mới nhất|latest|update)",
    "definition": r"(là gì|what is|definition|nghĩa là)",
    "video": r"(video|youtube|xem ngay|watch)",
}


def _classify_content_type(title: str, snippet: str) -> str:
    """Classify content type from title and snippet."""
    text = f"{title} {snippet}".lower()
    for ctype, pattern in CONTENT_TYPE_PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            return ctype
    return "article"


def _extract_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return url


async def get_serp_overview(
    keyword: str,
    language: str = "vi",
    country: str = "vn",
) -> dict:
    """
    Fetch complete SERP overview for a keyword.

    Returns:
        {
            "keyword": str,
            "results": [{position, title, url, domain, snippet, content_type, estimated_word_count}],
            "serp_features": [str],
            "content_type_distribution": {type: count},
            "avg_word_count": int,
            "dominant_content_type": str,
            "featured_snippet": {title, url} | null,
            "ai_overview_detected": bool,
            "ai_overview_status": str,
            "people_also_ask": [str],
            "related_searches": [str],
            "difficulty_signal": "easy" | "medium" | "hard",
            "opportunity_notes": [str],
            "competitor_benchmark": [{domain, title, url, content_type, word_count, sitelinks_count}],
        }
    """
    from app.config import get_settings
    serper_api_key = get_settings().SERPER_API_KEY

    if not serper_api_key:
        raise ValueError("SERPER_API_KEY must be set to use real SERP data")

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(
                SERPER_URL,
                headers={
                    "X-API-KEY": serper_api_key,
                    "Content-Type": "application/json",
                },
                json={
                    "q": keyword,
                    "gl": country,
                    "hl": language,
                    "num": 10,
                },
            )
            r.raise_for_status()
            data = r.json()

        # Process organic results
        results = []
        word_counts = []
        content_types = {}
        domains = set()

        for i, item in enumerate(data.get("organic", [])):
            title = item.get("title", "")
            snippet = item.get("snippet", "")
            url = item.get("link", "")
            domain = _extract_domain(url)
            content_type = _classify_content_type(title, snippet)

            # Estimate word count from snippet (rough heuristic)
            estimated_wc = max(500, len(snippet.split()) * 12)
            word_counts.append(estimated_wc)
            domains.add(domain)

            content_types[content_type] = content_types.get(content_type, 0) + 1

            results.append({
                "position": item.get("position", i + 1),
                "title": title,
                "url": url,
                "domain": domain,
                "snippet": snippet,
                "content_type": content_type,
                "estimated_word_count": estimated_wc,
                "date": item.get("date"),
                "sitelinks": item.get("sitelinks", []),
            })

        # SERP features detection
        serp_features = []
        featured_snippet = None
        if data.get("answerBox"):
            serp_features.append("featured_snippet")
            ab = data["answerBox"]
            featured_snippet = {
                "title": ab.get("title", ""),
                "snippet": ab.get("snippet", ab.get("answer", "")),
                "url": ab.get("link", ""),
            }

        if data.get("peopleAlsoAsk"):
            serp_features.append("people_also_ask")
        if data.get("videos"):
            serp_features.append("video_carousel")
        if data.get("images"):
            serp_features.append("image_pack")
        if data.get("knowledgeGraph"):
            serp_features.append("knowledge_graph")
        if data.get("topStories"):
            serp_features.append("top_stories")
        if data.get("shopping"):
            serp_features.append("shopping")

        # PAA & Related
        paa = [q["question"] for q in data.get("peopleAlsoAsk", []) if "question" in q]
        related = [s["query"] for s in data.get("relatedSearches", []) if "query" in s]

        # Dominant content type (compute early — needed by AI Overview heuristic)
        dominant = max(content_types, key=content_types.get) if content_types else "article"

        # AI Overview Detection
        ai_overview_detected = False
        ai_overview_status = "Not Detected"
        if data.get("aiOverview") or (data.get("answerBox") and "ai" in str(data.get("answerBox")).lower()):
            ai_overview_detected = True
            ai_overview_status = "AI Overview Detected"
            serp_features.append("ai_overview")
        
        # We can also heuristically predict it based on intent.
        if dominant in ["definition", "guide"] and not ai_overview_detected:
            # Informational queries often trigger SGE.
            ai_overview_detected = True
            ai_overview_status = "AI Overview Likely (Informational SGE Sensed)"
            serp_features.append("ai_overview")

        # Avg word count
        avg_wc = round(sum(word_counts) / len(word_counts)) if word_counts else 1500

        # Competitor Benchmark (Top 5)
        competitor_benchmark = []
        for r in results[:5]:
            competitor_benchmark.append({
                "domain": r["domain"],
                "url": r["url"],
                "title": r["title"][:50] + "..." if len(r["title"]) > 50 else r["title"],
                "content_type": r["content_type"],
                "word_count": r["estimated_word_count"],
                "headings_est": max(3, r["estimated_word_count"] // 250), # rough estimation
                "sitelinks_count": len(r.get("sitelinks", [])),
            })

        # dominant already computed above (before AI Overview detection)

        # Difficulty signal
        big_domains = {"wikipedia.org", "youtube.com", "amazon.com", "facebook.com", "tiki.vn", "shopee.vn"}
        big_count = sum(1 for d in domains if d in big_domains)
        if big_count >= 3:
            difficulty = "hard"
        elif big_count >= 1:
            difficulty = "medium"
        else:
            difficulty = "easy"

        # Opportunity notes
        opportunities = []
        if ai_overview_detected:
            opportunities.append("Khuyến nghị tối ưu Citation: Cần Definition Box + FAQ Schema + Nguồn .gov/.edu")
        if "featured_snippet" not in serp_features:
            opportunities.append("Chưa có Featured Snippet — cơ hội chiếm vị trí #0 bằng FAQ schema")
        if "video_carousel" not in serp_features:
            opportunities.append("Chưa có Video Carousel — tạo video ngắn để dominate SERP")
        if dominant == "listicle":
            opportunities.append("SERP thiên về listicle — viết bài dạng 'Top X...' sẽ phù hợp nhất")
        elif dominant == "guide":
            opportunities.append("SERP thiên về guide/hướng dẫn — viết bài chi tiết từ A-Z")
        if avg_wc < 1500:
            opportunities.append(f"Avg word count thấp ({avg_wc}) — bài 2000+ từ sẽ có lợi thế")

        logger.info("SERP overview: %d results, features=%s for '%s'", len(results), serp_features, keyword)

        return {
            "keyword": keyword,
            "results": results,
            "serp_features": serp_features,
            "content_type_distribution": content_types,
            "avg_word_count": avg_wc,
            "dominant_content_type": dominant,
            "featured_snippet": featured_snippet,
            "ai_overview_detected": ai_overview_detected,
            "ai_overview_status": ai_overview_status,
            "people_also_ask": paa,
            "related_searches": related,
            "difficulty_signal": difficulty,
            "opportunity_notes": opportunities,
            "competitor_benchmark": competitor_benchmark,
            "total_results": len(results),
        }

    except Exception as e:
        logger.error("SERP overview error for '%s': %s", keyword, e)
        raise


 
