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
    """
    Fetch top SERP results via the shared DataForSEO → SerpAPI → Serper.dev
    fallback chain (app/services/web_scraper.py::get_serp_data), then scrape
    the real competitor pages to compute REAL word counts — instead of the
    old snippet-length guess (`len(snippet.split()) * 12`).
    """
    from app.services.web_scraper import get_serp_data, scrape_url

    location_code = 2704 if country == "vn" else 2840 if country == "us" else 2704

    serp_data = await get_serp_data(keyword, location_code=location_code, language_code=lang)

    if serp_data.get("_no_provider"):
        logger.warning("No SERP provider configured — using default benchmarks for '%s'", keyword)
        return {"avg_word_count": 1500, "results": [], "features": []}

    organic_results = serp_data.get("organic_results", []) or []
    if not organic_results:
        logger.warning("SERP fetch returned no organic results for '%s'", keyword)
        return {
            "avg_word_count": 1500, "results": [], "features": [],
            "ai_overview_detected": serp_data.get("has_ai_overview", False),
            "ai_overview_status": "AI Overview Detected" if serp_data.get("has_ai_overview") else "Not Detected",
            "competitor_benchmark": [],
        }

    try:
        # Scrape top 5-10 competitor pages for real word counts (bounded cost/latency,
        # matches aio_intelligence_service.py's own competitor scrape cap).
        to_scrape = organic_results[:10]
        scrape_tasks = [scrape_url(item["url"], max_content_chars=None) for item in to_scrape if item.get("url")]
        scraped_pages = await asyncio.gather(*scrape_tasks, return_exceptions=True)

        results = []
        word_counts = []
        for i, (item, scraped) in enumerate(zip(to_scrape, scraped_pages)):
            title = item.get("title", "")
            snippet = item.get("description", "")
            real_wc = 0
            if not isinstance(scraped, Exception) and scraped.get("scrape_status") == "done":
                real_wc = scraped.get("word_count", 0)

            # Fallback to the old snippet-length heuristic only if the real scrape failed
            wc = real_wc if real_wc > 0 else max(500, len(snippet.split()) * 12)
            word_counts.append(wc)

            headings_count = (
                len(scraped.get("headings", []))
                if not isinstance(scraped, Exception)
                else 0
            )

            results.append({
                "position": item.get("position", i + 1),
                "title": title,
                "url": item.get("url", ""),
                "domain": item.get("domain", "") or _extract_domain(item.get("url", "")),
                "snippet": snippet,
                "estimated_word_count": wc,
                "headings_count": headings_count,
            })

        features = list(serp_data.get("serp_features") or [])
        ai_overview_detected = bool(serp_data.get("has_ai_overview"))
        ai_overview_status = "AI Overview Detected" if ai_overview_detected else "Not Detected"
        if ai_overview_detected and "ai_overview" not in features:
            features.append("ai_overview")

        avg_wc = round(sum(word_counts) / len(word_counts)) if word_counts else 1500

        competitor_benchmark = []
        for r in results[:5]:
            competitor_benchmark.append({
                "domain": r["domain"],
                "url": r["url"],
                "title": r["title"][:50] + "..." if len(r["title"]) > 50 else r["title"],
                "content_type": "article",  # heuristic fallback (không xác định được loại trang từ scrape)
                "word_count": r["estimated_word_count"],
                "headings_est": r["headings_count"] or max(3, r["estimated_word_count"] // 250),
                "sitelinks_count": len(r.get("sitelinks", [])),
            })

        return {
            "avg_word_count": avg_wc,
            "results": results[:10],
            "features": features,
            "top_titles": [r["title"] for r in results[:5]],
            "ai_overview_detected": ai_overview_detected,
            "ai_overview_status": ai_overview_status,
            "competitor_benchmark": competitor_benchmark,
        }
    except Exception as e:
        logger.error("SERP benchmark fetch error: %s", e)
        return {
            "avg_word_count": 1500, "results": [], "features": [],
            "ai_overview_detected": False, "ai_overview_status": "Error",
            "competitor_benchmark": []
        }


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
        scraped = await scrape_url(url, max_content_chars=8000)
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

    # Fallback: extract topics from snippets if page fetch failed
    if len(all_topics) < 5:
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
    avg_serp_wc = serp.get("avg_word_count", 1500)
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
    if kw_lower in h1_text:
        kw_score += 5
        kw_details.append("✓ H1")
    else:
        suggestions.append(f"Thêm từ khoá \"{keyword}\" vào thẻ H1")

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
    if meta_match and kw_lower in meta_match.group(1).lower():
        kw_score += 2
        kw_details.append("✓ Meta desc")
    elif not meta_match:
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
    ratio = word_count / max(1, avg_serp_wc)
    if ratio >= 1.0:
        length_score = 15
    elif ratio >= 0.8:
        length_score = 12
    elif ratio >= 0.6:
        length_score = 8
    elif ratio >= 0.4:
        length_score = 4
    else:
        length_score = 1

    if ratio < 0.8:
        gap = avg_serp_wc - word_count
        suggestions.append(f"Bài viết ngắn hơn top 10 SERP ~{gap:,} từ (avg SERP: {avg_serp_wc:,}). Nên bổ sung nội dung")

    breakdown.append({
        "metric": "Content Length vs SERP",
        "score": length_score,
        "max": 15,
        "details": f"{word_count:,} từ / avg SERP: {avg_serp_wc:,} từ ({ratio:.0%})",
        "status": "good" if length_score >= 12 else "warning" if length_score >= 8 else "error",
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
        suggestions.append("Thiếu thẻ H1 — Thêm tiêu đề chính cho bài viết")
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
    imgs_with_kw_alt = sum(1 for img in images if kw_lower in (re.search(r'alt="([^"]+)"', img) or ("",))[0 if isinstance((re.search(r'alt="([^"]+)"', img) or ("",)), tuple) else 1:][0].lower() if re.search(r'alt="([^"]+)"', img))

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
    title_text = h1_text or ""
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
        suggestions.append("Thiếu tiêu đề (H1). Thêm tiêu đề hấp dẫn chứa từ khoá")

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
                topic_coverage = await _compute_topic_coverage(html, serp_results)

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
            logger.warning("NLP bonus scoring error: %s", e)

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

    return {
        "total_score": total,
        "grade": grade,
        "breakdown": breakdown,
        "suggestions": suggestions[:12],  # Top 12 suggestions (more with new metrics)
        "serp_benchmark": {
            "avg_word_count": avg_serp_wc,
            "your_word_count": word_count,
            "serp_features": serp.get("features", []),
            "top_results": serp.get("results", [])[:5],
            "ai_overview_detected": serp.get("ai_overview_detected", False),
            "ai_overview_status": serp.get("ai_overview_status", "Not Detected"),
            "competitor_benchmark": serp.get("competitor_benchmark", []),
        },
        "topic_coverage": topic_coverage,
        "lsi_coverage": lsi_coverage,
        "word_count": word_count,
        "keyword": keyword,
    }
