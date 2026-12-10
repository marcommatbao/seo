"""
Content Scoring Service — On-Page SEO Grader
=============================================
Scores article HTML against real SERP data (DataForSEO → SerpAPI → Serper.dev
fallback chain, via app/services/web_scraper.py) and real scraped competitor
pages (word counts, headings, body text) instead of snippet-length guesses.
Returns 0-100 score with per-metric breakdown and actionable suggestions.

v2.0 — Added NLP Topic Coverage + LSI Semantic Keyword scoring.
v2.1 — SERP benchmark + competitor topics now backed by real scraped pages
        via the shared web_scraper.py module (was: Serper-only + snippet-
        length word-count guess + thin regex H2/H3/bold-only topic extraction).
"""
import os
import re
import logging
import asyncio
from typing import Optional
from html import unescape
from collections import Counter

logger = logging.getLogger(__name__)
SERP_TIMEOUT_SECONDS = 25
PAGE_TIMEOUT_SECONDS = 12
TOPIC_TIMEOUT_SECONDS = 15
MAX_PAGE_CHARS = 50000

# Vietnamese + English stopwords to filter from LSI extraction
_STOPWORDS = {
    "và", "của", "là", "có", "không", "được", "cho", "với", "trong", "để",
    "các", "một", "những", "này", "đó", "khi", "như", "tại", "từ", "về",
    "theo", "sau", "trên", "lên", "ra", "hay", "hoặc", "nhưng", "thì",
    "bạn", "tôi", "họ", "chúng", "mình", "nếu", "vì", "nên", "cũng",
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "have", "has", "had", "do", "does", "did", "will", "would", "can",
    "could", "should", "may", "might", "that", "this", "these", "those",
    "it", "its", "they", "their", "we", "our", "you", "your", "he", "she",
}


def _strip_html(html: str) -> str:
    """Strip HTML tags and return plain text."""
    text = re.sub(r"<[^>]+>", " ", html)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _count_words(text: str) -> int:
    return len(text.split())


async def _fetch_serp_benchmark(keyword: str, lang: str = "vi", country: str = "vn") -> dict:
    from datetime import datetime, timezone
    from app.services.web_scraper import get_serp_data, scrape_url
    result = {"avg_word_count": None, "results": [], "features": [], "competitor_benchmark": [],
              "provenance": {"status": "unavailable", "source": "serp_provider_chain+page_scrape", "successpages": 0,
                             "fetched_at": datetime.now(timezone.utc).isoformat()}}
    try:
        data = await asyncio.wait_for(get_serp_data(keyword, location_code=2704 if country == "vn" else 2840, language_code=lang, depth=10), timeout=SERP_TIMEOUT_SECONDS)
        if data.get("_no_provider"):
            result["provenance"]["code"] = "SERP_PROVIDER_UNAVAILABLE"
        items = [r for r in (data.get("organic_results") or [])[:10] if r.get("url")]
        pages = await asyncio.gather(*(asyncio.wait_for(scrape_url(r["url"], max_content_chars=MAX_PAGE_CHARS), timeout=PAGE_TIMEOUT_SECONDS) for r in items), return_exceptions=True)
        if "has_ai_overview" in data:
            result["ai_overview_detected"] = bool(data["has_ai_overview"])
            result["ai_overview_status"] = "Detected" if data["has_ai_overview"] else "Not Detected"
        counts = []
        for i, (item, page) in enumerate(zip(items, pages)):
            observed = isinstance(page, dict) and page.get("scrape_status") == "done" and isinstance(page.get("word_count"), (int, float)) and page["word_count"] >= 0
            wc = page["word_count"] if observed else None
            if observed:
                counts.append(wc)
            row = {"position": item.get("position", i + 1), "title": item.get("title", ""),
                   "url": item["url"], "domain": item.get("domain") or _extract_domain(item["url"]),
                   "snippet": item.get("description", ""), "word_count": wc, "estimated_word_count": None,
                   "headings_count": len(page["headings"]) if observed and isinstance(page.get("headings"), list) else None,
                   "measurement_status": "observed" if observed else "unavailable"}
            result["results"].append(row)
            result["competitor_benchmark"].append({**row, "content_type": None, "headings_est": None})
        result["avg_word_count"] = round(sum(counts) / len(counts)) if counts else None
        result["features"] = data.get("serp_features") or []
        result["provenance"].update(status=("observed" if len(counts) == len(items) else "partial") if counts else "unavailable", successpages=len(counts))
        result["top_titles"] = [r["title"] for r in result["results"][:5]]
    except Exception:
        result["provenance"]["code"] = "SERP_BENCHMARK_UNAVAILABLE"
        logger.warning("SERP_BENCHMARK_UNAVAILABLE")
    return result


def _extract_domain(url: str) -> str:
    try:
        from urllib.parse import urlparse
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return url


def _extract_ngrams(text: str, n: int = 2) -> list[str]:
    """Extract n-grams from text, filtering stopwords."""
    words = [w.lower().strip(".,!?\"'()[]{}") for w in text.split() if len(w) > 2]
    words = [w for w in words if w not in _STOPWORDS and w.isalpha()]
    if n == 1:
        return words
    return [" ".join(words[i:i+n]) for i in range(len(words) - n + 1)]


async def _fetch_competitor_page_topics(url: str) -> list[str]:
    """
    Fetch a single competitor URL and extract topic signals for
    `_compute_topic_coverage()`. Uses the shared web scraper (real
    httpx+BeautifulSoup scrape) instead of a thin regex-only GET so topics
    come from the real H2/H3 headings AND real body paragraph text — not
    just headings + bold text from a raw regex pass.
    """
    from app.services.web_scraper import scrape_url

    try:
        scraped = await asyncio.wait_for(scrape_url(url, max_content_chars=8000), timeout=PAGE_TIMEOUT_SECONDS)
        if scraped.get("scrape_status") != "done":
            return []

        topics: list[str] = []

        # Real headings (H1-H4) from the scraper
        for h in scraped.get("headings", []):
            cleaned = (h.get("text") or "").strip()
            if 3 <= len(cleaned) <= 120:
                topics.append(cleaned.lower())

        # Real body text — split into sentences/lines as additional topic signals
        # (bù cho việc trước đây chỉ lấy H2/H3/bold, bỏ qua toàn bộ nội dung đoạn văn)
        content_text = scraped.get("content_text") or ""
        for line in re.split(r"[\n.!?]+", content_text):
            cleaned = line.strip()
            if 15 <= len(cleaned) <= 150:
                topics.append(cleaned.lower())

        return topics[:60]
    except Exception:
        return []


async def _compute_topic_coverage(
    html: str,
    serp_results: list[dict],
) -> dict:
    """
    Compare article content against competitor topic signals.
    Returns coverage score (0-15) and topic lists.
    """
    if not serp_results:
        return {"score": 0, "covered": [], "missing": [], "score_pct": 0.0, "max": 15}

    # Fetch topics from top 5 competitor URLs in parallel
    top_urls = [r.get("url", "") for r in serp_results[:5] if r.get("url")]
    tasks = [_fetch_competitor_page_topics(url) for url in top_urls]
    results_raw = await asyncio.gather(*tasks, return_exceptions=True)

    # Collect all competitor topics
    all_topics: list[str] = []
    for res in results_raw:
        if isinstance(res, list):
            all_topics.extend(res)

    topic_source = "scraped_pages"
    # Fallback: extract topics from snippets if page fetch failed
    if len(all_topics) < 5:
        topic_source = "scraped_pages+serp_snippets" if all_topics else "serp_snippets"
        for r in serp_results[:5]:
            snippet = r.get("snippet", "")
            if snippet:
                all_topics.append(snippet.lower())

    # Deduplicate and filter short topics
    seen: set[str] = set()
    unique_topics: list[str] = []
    for t in all_topics:
        key = t[:50]
        if key not in seen and len(t) >= 5:
            seen.add(key)
            unique_topics.append(t)

    if not unique_topics:
        return {"score": 0, "covered": [], "missing": [], "score_pct": 0.0, "max": 15}

    # Check which topics are covered in the article
    article_text = _strip_html(html).lower()
    covered: list[str] = []
    missing: list[str] = []

    for topic in unique_topics[:30]:  # Limit to top 30 topics
        # Use word-level overlap (Jaccard-like) for better matching
        topic_words = set(topic.split())
        article_words = set(article_text.split())
        overlap = len(topic_words & article_words) / max(1, len(topic_words))
        if overlap >= 0.6 or topic in article_text:
            covered.append(topic)
        else:
            missing.append(topic)

    total_topics = len(covered) + len(missing)
    if total_topics == 0:
        return {"score": 0, "covered": [], "missing": [], "score_pct": 0.0, "max": 15}

    coverage_pct = len(covered) / total_topics * 100

    # Score: 15pts for ≥70% coverage
    if coverage_pct >= 70:
        score = 15
    elif coverage_pct >= 50:
        score = 10
    elif coverage_pct >= 30:
        score = 6
    else:
        score = 2

    return {
        "source": topic_source,
        "score": score,
        "covered": [t[:80] for t in covered[:10]],
        "missing": [t[:80] for t in missing[:10]],
        "score_pct": round(coverage_pct, 1),
        "max": 15,
    }


def _compute_lsi_coverage(html: str, serp_results: list[dict]) -> dict:
    """
    Extract LSI/semantic keywords from SERP snippets and check coverage in article.
    Returns coverage score (0-10) and keyword lists.
    """
    if not serp_results:
        return {"score": 0, "present": [], "missing_suggestions": [], "score_pct": 0.0, "max": 10}

    # Extract bigrams + trigrams from all competitor snippets
    all_snippet_text = " ".join(r.get("snippet", "") for r in serp_results[:10])
    all_snippet_text += " ".join(r.get("title", "") for r in serp_results[:10])

    bigrams = _extract_ngrams(all_snippet_text, 2)
    trigrams = _extract_ngrams(all_snippet_text, 3)

    # Count frequency
    freq = Counter(bigrams + trigrams)
    # Take top 20 most frequent phrases (exclude very short or generic ones)
    top_lsi = [phrase for phrase, _ in freq.most_common(40) if len(phrase) >= 6][:20]

    if not top_lsi:
        return {"score": 0, "present": [], "missing_suggestions": [], "score_pct": 0.0, "max": 10}

    article_text = _strip_html(html).lower()

    present: list[str] = []
    missing: list[str] = []
    for phrase in top_lsi:
        if phrase in article_text:
            present.append(phrase)
        else:
            missing.append(phrase)

    coverage_pct = len(present) / len(top_lsi) * 100

    # Score: proportional, max 10pts
    score = round(coverage_pct / 100 * 10)

    return {
        "score": score,
        "present": present[:10],
        "missing_suggestions": missing[:8],
        "score_pct": round(coverage_pct, 1),
        "max": 10,
    }


async def score_content(
    html: str,
    keyword: str,
    language: str = "vi",
    site_url: Optional[str] = None,
    lsi_keywords: Optional[list] = None,
    include_topic_coverage: bool = True,
    meta_description: Optional[str] = None,
    title: Optional[str] = None,
    meta_title: Optional[str] = None,
) -> dict:
    """
    Score article HTML against real SERP data.

    v2.0: Added topic_coverage and lsi_coverage as bonus metrics (can push score above
    base total, capped at 100).

    Returns:
        {
            "total_score": 0-100,
            "grade": "A+" | "A" | "B" | "C" | "F",
            "breakdown": [...],
            "suggestions": [...],
            "serp_benchmark": {...},
            "topic_coverage": {"score": int, "covered": [...], "missing": [...], "score_pct": float},
            "lsi_coverage": {"score": int, "present": [...], "missing_suggestions": [...], "score_pct": float},
        }
    """
    plain_text = _strip_html(html)
    word_count = _count_words(plain_text)
    text_lower = plain_text.lower()
    html_lower = html.lower()
    kw_lower = keyword.lower().strip()

    # Fetch SERP benchmark (real data)
    serp = await _fetch_serp_benchmark(keyword, language)
    avg_serp_wc = serp.get("avg_word_count")
    serp_results = serp.get("results", [])

    breakdown = []
    suggestions = []
    total = 0

    # ── 1. Keyword Presence (20 points) ──
    kw_score = 0
    kw_details = []

    # In title/H1
    h1_match = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.IGNORECASE | re.DOTALL)
    h1_text = _strip_html(h1_match.group(1)).lower() if h1_match else ""
    effective_title = meta_title or (title if title is not None else h1_text)
    if kw_lower and kw_lower in effective_title.lower():
        kw_score += 5
        kw_details.append("✓ Title")
    else:
        suggestions.append(f"Thêm từ khoá \"{keyword}\" vào tiêu đề bài viết")

    # In H2s
    h2_matches = re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.IGNORECASE | re.DOTALL)
    h2_with_kw = sum(1 for h in h2_matches if kw_lower in _strip_html(h).lower())
    if h2_with_kw > 0:
        kw_score += 4
        kw_details.append(f"✓ H2 ({h2_with_kw}x)")
    else:
        suggestions.append(f"Thêm từ khoá vào ít nhất 1 thẻ H2")

    # In first 100 words
    first_100 = " ".join(text_lower.split()[:100])
    if kw_lower in first_100:
        kw_score += 4
        kw_details.append("✓ 100 từ đầu")
    else:
        suggestions.append("Đặt từ khoá trong 100 từ đầu tiên của bài")

    # Keyword density (0.5-2.5% is ideal)
    kw_count = text_lower.count(kw_lower)
    kw_density = (kw_count * len(kw_lower.split())) / max(1, word_count) * 100
    if 0.5 <= kw_density <= 2.5:
        kw_score += 5
        kw_details.append(f"✓ Density {kw_density:.1f}%")
    elif kw_density < 0.5:
        kw_score += 1
        suggestions.append(f"Mật độ từ khoá quá thấp ({kw_density:.1f}%). Thêm keyword tự nhiên vào nội dung")
    else:
        kw_score += 2
        suggestions.append(f"Mật độ từ khoá hơi cao ({kw_density:.1f}%). Giảm để tránh over-optimization")

    # In meta description (if available in HTML)
    meta_match = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', html, re.IGNORECASE)
    keyword_meta = meta_description if meta_description is not None else meta_match.group(1) if meta_match else None
    if keyword_meta is not None and kw_lower and kw_lower in keyword_meta.lower():
        kw_score += 2
        kw_details.append("✓ Meta desc")
    elif keyword_meta is None:
        kw_score += 1  # Don't penalize if no meta in body HTML

    breakdown.append({
        "metric": "Keyword Presence",
        "score": kw_score,
        "max": 20,
        "details": ", ".join(kw_details) if kw_details else "Chưa tối ưu",
        "status": "good" if kw_score >= 14 else "warning" if kw_score >= 8 else "error",
    })
    total += kw_score

    # ── 2. Content Length vs SERP (15 points) ──
    length_score = 0
    ratio = word_count / avg_serp_wc if avg_serp_wc is not None and avg_serp_wc > 0 else None
    if ratio is None:
        length_score = 0
    elif ratio >= 1.0:
        length_score = 15
    elif ratio >= 0.8:
        length_score = 12
    elif ratio >= 0.6:
        length_score = 8
    elif ratio >= 0.4:
        length_score = 4
    else:
        length_score = 1

    if ratio is not None and ratio < 0.8:
        gap = avg_serp_wc - word_count
        suggestions.append(f"Bài viết ngắn hơn top 10 SERP ~{gap:,} từ (avg SERP: {avg_serp_wc:,}). Nên bổ sung nội dung")

    breakdown.append({
        "metric": "Content Length vs SERP",
        "score": length_score if ratio is not None else None,
        "max": 15,
        "details": f"{word_count:,} từ / avg SERP: {avg_serp_wc:,} từ ({ratio:.0%})" if ratio is not None else "Benchmark unavailable or zero denominator",
        "status": "unavailable" if ratio is None else "good" if length_score >= 12 else "warning" if length_score >= 8 else "error",
    })
    total += length_score

    # ── 3. Heading Structure (15 points) ──
    heading_score = 0
    h1_count = len(re.findall(r"<h1", html, re.IGNORECASE))
    h2_count = len(h2_matches)
    h3_count = len(re.findall(r"<h3", html, re.IGNORECASE))

    if h1_count == 1:
        heading_score += 5
    elif h1_count == 0:
        suggestions.append("Body không có H1; cần kiểm tra template CMS có render tiêu đề trước khi thay đổi nội dung")
    else:
        heading_score += 2
        suggestions.append(f"Có {h1_count} thẻ H1. Chỉ nên có đúng 1 thẻ H1")

    if h2_count >= 3:
        heading_score += 5
    elif h2_count >= 1:
        heading_score += 3
        suggestions.append(f"Chỉ có {h2_count} thẻ H2. Nên thêm để chia cấu trúc bài (>= 3)")
    else:
        suggestions.append("Không có thẻ H2 nào. Cần thêm để Google hiểu cấu trúc bài")

    if h3_count >= 2:
        heading_score += 5
    elif h3_count >= 1:
        heading_score += 3
    else:
        heading_score += 1

    breakdown.append({
        "metric": "Heading Structure",
        "score": heading_score,
        "max": 15,
        "details": f"H1: {h1_count}, H2: {h2_count}, H3: {h3_count}",
        "status": "good" if heading_score >= 12 else "warning" if heading_score >= 8 else "error",
    })
    total += heading_score

    # ── 4. Readability (10 points) ──
    sentences = [s.strip() for s in re.split(r"[.!?]+", plain_text) if len(s.strip()) > 5]
    avg_sentence_len = sum(len(s.split()) for s in sentences) / max(1, len(sentences))
    long_sentences = sum(1 for s in sentences if len(s.split()) > 25)

    read_score = 0
    if avg_sentence_len <= 20:
        read_score += 5
    elif avg_sentence_len <= 25:
        read_score += 3
    else:
        read_score += 1
        suggestions.append(f"Câu trung bình {avg_sentence_len:.0f} từ — quá dài. Nên giữ dưới 20 từ/câu")

    # Check paragraphs (not too long)
    paragraphs = re.findall(r"<p[^>]*>(.*?)</p>", html, re.IGNORECASE | re.DOTALL)
    long_paras = sum(1 for p in paragraphs if _count_words(_strip_html(p)) > 150)
    if long_paras == 0:
        read_score += 3
    elif long_paras <= 2:
        read_score += 2
    else:
        read_score += 1
        suggestions.append(f"Có {long_paras} đoạn quá dài (>150 từ). Nên chia nhỏ")

    # Has lists/tables
    has_lists = bool(re.search(r"<(ul|ol)", html, re.IGNORECASE))
    if has_lists:
        read_score += 2
    else:
        suggestions.append("Chưa có danh sách (bullet/numbered list). Thêm list giúp tăng readability")

    breakdown.append({
        "metric": "Readability",
        "score": read_score,
        "max": 10,
        "details": f"Avg {avg_sentence_len:.0f} từ/câu, {long_sentences} câu dài, {'có' if has_lists else 'chưa có'} list",
        "status": "good" if read_score >= 8 else "warning" if read_score >= 5 else "error",
    })
    total += read_score

    # ── 5. Internal Links (10 points) ──
    links = re.findall(r'href="([^"]+)"', html)
    internal_links = [l for l in links if not l.startswith("http") or (site_url and site_url in l)]
    external_links = [l for l in links if l.startswith("http") and (not site_url or site_url not in l)]

    link_score = 0
    if len(internal_links) >= 3:
        link_score += 5
    elif len(internal_links) >= 1:
        link_score += 3
        suggestions.append(f"Chỉ có {len(internal_links)} internal link. Nên có ≥ 3 liên kết nội bộ")
    else:
        suggestions.append("Không có internal link. Thêm liên kết đến bài viết liên quan trên site")

    if len(external_links) >= 1:
        link_score += 3
    else:
        suggestions.append("Chưa có external link. Thêm 1-2 link đến nguồn uy tín")

    # Anchor text diversity
    anchors = re.findall(r"<a[^>]+>(.*?)</a>", html, re.IGNORECASE | re.DOTALL)
    unique_anchors = set(_strip_html(a).lower() for a in anchors if _strip_html(a))
    if len(unique_anchors) >= 3:
        link_score += 2
    elif len(unique_anchors) >= 1:
        link_score += 1

    breakdown.append({
        "metric": "Internal Links",
        "score": link_score,
        "max": 10,
        "details": f"{len(internal_links)} internal, {len(external_links)} external",
        "status": "good" if link_score >= 8 else "warning" if link_score >= 5 else "error",
    })
    total += link_score

    # ── 6. Media / Images (10 points) ──
    images = re.findall(r"<img[^>]+>", html, re.IGNORECASE)
    imgs_with_alt = sum(1 for img in images if re.search(r'alt="[^"]+"', img))
    image_alt_values = [match.group(1) for img in images if (match := re.search(r'alt="([^"]+)"', img))]
    imgs_with_kw_alt = sum(kw_lower in alt.lower() for alt in image_alt_values)

    media_score = 0
    if len(images) >= 3:
        media_score += 4
    elif len(images) >= 1:
        media_score += 2
    else:
        suggestions.append("Bài viết chưa có hình ảnh. Thêm ≥ 3 ảnh minh họa")

    if imgs_with_alt == len(images) and len(images) > 0:
        media_score += 3
    elif imgs_with_alt > 0:
        media_score += 1
        suggestions.append(f"Thiếu alt text cho {len(images) - imgs_with_alt} ảnh")

    # Check for video embed
    has_video = bool(re.search(r"<(video|iframe[^>]+youtube|iframe[^>]+vimeo)", html, re.IGNORECASE))
    if has_video:
        media_score += 3
    else:
        media_score += 1

    breakdown.append({
        "metric": "Media & Images",
        "score": media_score,
        "max": 10,
        "details": f"{len(images)} ảnh, {imgs_with_alt} có alt text",
        "status": "good" if media_score >= 8 else "warning" if media_score >= 5 else "error",
    })
    total += media_score

    # ── 7. Meta Tags (10 points) ──
    meta_score = 0

    # Title tag or H1 length
    title_text = effective_title or ""
    title_len = len(title_text)
    if 30 <= title_len <= 65:
        meta_score += 4
    elif title_len > 0:
        meta_score += 2
        if title_len < 30:
            suggestions.append(f"Tiêu đề quá ngắn ({title_len} ký tự). Nên 50-60 ký tự")
        elif title_len > 65:
            suggestions.append(f"Tiêu đề quá dài ({title_len} ký tự). Google sẽ cắt ngắn")
    else:
        suggestions.append("Chưa có tiêu đề; kiểm tra metadata và template CMS")

    # Meta description (6 points) — REAL check against the article's actual
    # meta description, passed in by the caller. This used to be a flat
    # "+3 partial credit" awarded unconditionally, plus another unconditional
    # "+3 URL-friendly" for a URL this function never receives. Both were free
    # points no article earned. The URL/slug check is gone entirely (no slug
    # data exists on the Article model to check against); meta description is
    # now scored only when we genuinely have it.
    meta_desc = (meta_description or "").strip()
    meta_desc_len = len(meta_desc)
    if meta_desc_len == 0:
        meta_detail = "chưa có meta description"
        suggestions.append(
            "Thiếu meta description. Thêm mô tả 120-160 ký tự chứa từ khoá chính"
        )
    else:
        if 120 <= meta_desc_len <= 160:
            meta_score += 4
        else:
            meta_score += 2
            if meta_desc_len < 120:
                suggestions.append(
                    f"Meta description quá ngắn ({meta_desc_len} ký tự). Nên 120-160 ký tự"
                )
            else:
                suggestions.append(
                    f"Meta description quá dài ({meta_desc_len} ký tự). Google sẽ cắt ngắn"
                )
        if kw_lower and kw_lower in meta_desc.lower():
            meta_score += 2
        else:
            suggestions.append("Thêm từ khoá chính vào meta description")
        meta_detail = f"Meta desc: {meta_desc_len} chars"

    breakdown.append({
        "metric": "Meta Tags",
        "score": meta_score,
        "max": 10,
        "details": f"Title: {title_len} chars, {meta_detail}",
        "status": "good" if meta_score >= 8 else "warning" if meta_score >= 5 else "error",
    })
    total += meta_score

    # ── 8. E-E-A-T Signals (10 points — bonus) ──
    eeat_score = 0

    # Author mention
    if re.search(r"(tác giả|author|expert|chuyên gia|bác sĩ|kỹ sư|ts\.|ths\.)", text_lower):
        eeat_score += 3
    else:
        suggestions.append("Thêm thông tin tác giả/chuyên gia để tăng E-E-A-T")

    # Data/statistics mentions
    stat_patterns = len(re.findall(r"\d+%|\d+\.\d+|\d{4,}", plain_text))
    if stat_patterns >= 3:
        eeat_score += 3
    elif stat_patterns >= 1:
        eeat_score += 1
    else:
        suggestions.append("Bổ sung số liệu thống kê cụ thể (%, con số) để tăng độ tin cậy")

    # FAQ / Q&A section
    if re.search(r"(faq|câu hỏi thường gặp|hỏi đáp|q&a)", text_lower):
        eeat_score += 2
    else:
        suggestions.append("Thêm mục FAQ/Câu hỏi thường gặp giúp nắm bắt People Also Ask")

    # Sources / References
    if len(external_links) >= 2:
        eeat_score += 2
    elif len(external_links) >= 1:
        eeat_score += 1

    breakdown.append({
        "metric": "E-E-A-T Signals",
        "score": eeat_score,
        "max": 10,
        "details": f"Stats: {stat_patterns}, External refs: {len(external_links)}",
        "status": "good" if eeat_score >= 7 else "warning" if eeat_score >= 4 else "error",
    })
    total += eeat_score

    # ── NLP Bonus: Topic Coverage + LSI Keywords ──
    topic_coverage: dict = {"score": 0, "covered": [], "missing": [], "score_pct": 0.0, "max": 15}
    lsi_coverage: dict = {"score": 0, "present": [], "missing_suggestions": [], "score_pct": 0.0, "max": 10}

    if html and len(html) > 100:
        try:
            if include_topic_coverage and serp_results:
                topic_coverage = await asyncio.wait_for(_compute_topic_coverage(html, serp_results), timeout=TOPIC_TIMEOUT_SECONDS)

            lsi_coverage = _compute_lsi_coverage(html, serp_results)

            # Add topic coverage as bonus metric row in breakdown
            breakdown.append({
                "metric": "Topic Coverage",
                "score": topic_coverage.get("score", 0),
                "max": 15,
                "details": f"{topic_coverage.get('score_pct', 0):.0f}% topics từ top SERP ({len(topic_coverage.get('covered', []))} covered)",
                "status": "good" if topic_coverage.get("score_pct", 0) >= 70 else "warning" if topic_coverage.get("score_pct", 0) >= 40 else "error",
            })
            breakdown.append({
                "metric": "LSI / Semantic Keywords",
                "score": lsi_coverage.get("score", 0),
                "max": 10,
                "details": f"{lsi_coverage.get('score_pct', 0):.0f}% semantic phrases ({len(lsi_coverage.get('present', []))} present)",
                "status": "good" if lsi_coverage.get("score_pct", 0) >= 60 else "warning" if lsi_coverage.get("score_pct", 0) >= 30 else "error",
            })

            # Add missing topics to suggestions
            for t in topic_coverage.get("missing", [])[:3]:
                suggestions.append(f"Chưa cover topic từ đối thủ: \"{t[:60]}\"")
            for lsi in lsi_coverage.get("missing_suggestions", [])[:3]:
                suggestions.append(f"Thêm từ khoá LSI: \"{lsi}\"")

            # Apply bonus points (capped at 100)
            total = total + topic_coverage.get("score", 0) + lsi_coverage.get("score", 0)
        except Exception as e:
            logger.warning("CONTENT_TOPIC_COVERAGE_UNAVAILABLE")

    local_total = min(100, total - length_score - topic_coverage.get("score", 0) - lsi_coverage.get("score", 0))
    # ── Grade ──
    total = min(100, total)
    if total >= 90:
        grade = "A+"
    elif total >= 80:
        grade = "A"
    elif total >= 70:
        grade = "B"
    elif total >= 50:
        grade = "C"
    else:
        grade = "F"

    for metric, data, available in (
        ("Topic Coverage", topic_coverage, include_topic_coverage and bool(topic_coverage.get("covered") or topic_coverage.get("missing"))),
        ("LSI / Semantic Keywords", lsi_coverage, bool(lsi_coverage.get("present") or lsi_coverage.get("missing_suggestions"))),
    ):
        data["status"] = "observed" if available else "unavailable"
        data.setdefault("source", "serp_titles+snippets" if metric.startswith("LSI") else None)
        if not available:
            data["score"] = data["score_pct"] = None
            for row in breakdown:
                if row["metric"] == metric:
                    row.update(score=None, status="unavailable", details="No comparison data")
    return {
        "total_score": total if ratio is not None else None,
        "score_kind": "serp_informed_heuristic" if ratio is not None else "local_heuristic_only",
        "local_heuristic_score": local_total,
        "local_heuristic_max": 85,
        "body_h1": {"count": h1_count, "template_status": "unknown"},
        "grade": grade if ratio is not None else None,
        "breakdown": breakdown,
        "suggestions": suggestions[:12],  # Top 12 suggestions (more with new metrics)
        "serp_benchmark": {
            "avg_word_count": avg_serp_wc,
            "provenance": serp.get("provenance"),
            "your_word_count": word_count,
            "serp_features": serp.get("features", []),
            "top_results": serp.get("results", [])[:5],
            "ai_overview_detected": serp.get("ai_overview_detected"),
            "ai_overview_status": serp.get("ai_overview_status", "Unavailable"),
            "competitor_benchmark": serp.get("competitor_benchmark", []),
        },
        "topic_coverage": topic_coverage,
        "lsi_coverage": lsi_coverage,
        "word_count": word_count,
        "keyword": keyword,
    }
