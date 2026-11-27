"""
Service for Auditing GEO Readiness of a URL.
"""

from __future__ import annotations
import json
import logging
import re
from datetime import datetime, timedelta, timezone

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings
from app.utils.url_validator import safe_fetch

logger = logging.getLogger(__name__)

async def audit_url_readiness(url: str) -> dict:
    import google.genai as genai
    from google.genai import types

    settings = get_settings()

    # 1. Fetch HTML
    try:
        async with httpx.AsyncClient(timeout=15.0, verify=False) as client:
            resp = await safe_fetch(client, url, field_name="url")
            resp.raise_for_status()
            html = resp.text
    except Exception as e:
        logger.error(f"Failed to fetch {url}: {e}")
        return {
            "error": f"Không thể thu thập dữ liệu từ URL: {e}",
            "readiness_score": 0,
            "checklist": []
        }

    # 2. Parse basic info
    soup = BeautifulSoup(html, "html.parser")
    text_content = soup.get_text(separator=" ", strip=True)
    
    # Truncate text to avoid token limits ( Gemini can handle large context, but let's keep it reasonable )
    text_content = text_content[:20000] 

    title = soup.title.string if soup.title else ""
    h1s = [h.get_text(strip=True) for h in soup.find_all("h1")]
    h2s = [h.get_text(strip=True) for h in soup.find_all("h2")]
    
    schemas = []
    for script in soup.find_all("script", type="application/ld+json"):
        if script.string:
            try:
                schemas.append(json.loads(script.string))
            except json.JSONDecodeError:
                pass

    # 3. Analyze with Gemini
    gemini_client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)
    
    prompt = f"""
Bạn là một chuyên gia Generative Engine Optimization (GEO). Hãy kiểm toán trang web sau đây để đánh giá mức độ sẵn sàng hiển thị trên các công cụ tìm kiếm AI (như Google AI Overview, ChatGPT, Perplexity).

URL: {url}
Title: {title}
H1: {h1s}
H2: {h2s}
Schemas detected: {len(schemas)} (Ví dụ: FAQ, Article, Organization)

Nội dung rút gọn:
{text_content[:10000]}

Đánh giá 5 tiêu chí sau (chấm điểm từ 0-100 cho mỗi tiêu chí) và trả về JSON:
1. direct_answer (Câu trả lời trực tiếp / Featured Snippet pattern)
2. qa_format (Cấu trúc Heading Q&A để AI dễ trích xuất)
3. eeat_signals (Tín hiệu Expertise, Author bio, Trust)
4. information_density (Mật độ thông tin, sự súc tích)
5. schema_markup (Có schema chuẩn để AI đọc hay không)

JSON CHUẨN ĐẦU RA:
{{
  "readiness_score": 85, 
  "checklist": [
    {{
      "criteria": "Direct Answer Chunks",
      "status": "passed", // passed, warning, failed
      "score": 90,
      "feedback": "Có đoạn văn tóm tắt ngắn ở đầu bài rất chuẩn để AI trích xuất."
    }},
    {{
      "criteria": "Q&A Heading Format",
      "status": "warning",
      "score": 60,
      "feedback": "Nên đổi H2 thành dạng câu hỏi (Ví dụ: 'Cách tối ưu SEO là gì?') thay vì tiêu đề ngắn."
    }}
  ],
  "action_plan": [
    "Thêm FAQ Schema",
    "Bổ sung tác giả bài viết để tăng E-E-A-T"
  ]
}}
"""

    try:
        response = await gemini_client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=1024),
                temperature=0.2,
                max_output_tokens=4096,  # explicit headroom for thinking + answer
                response_mime_type="application/json",
            ),
        )
        data = json.loads(response.text)
        # Ensure default fields
        if "readiness_score" not in data:
            data["readiness_score"] = 0
            
        # Give url details
        data["url_details"] = {
            "url": url,
            "title": title,
            "h1_count": len(h1s),
            "schema_count": len(schemas)
        }    
        return data
        
    except Exception as e:
        logger.error(f"Gemini Audit failed: {e}")
        return {
            "error": "Lỗi khi phân tích bằng AI",
            "readiness_score": 0,
            "url_details": {"url": url, "title": title}
        }


# ═══════════════════════════════════════════════════════════════
# Shared: AIO Optimization Score (code-based, no AI cost)
# Used by: geo.py /aio-score endpoint  AND  articles.py /aio-score
# ═══════════════════════════════════════════════════════════════

_AUTH_DOMAIN_RE = re.compile(
    r"\.(gov|edu|org)\b|wikipedia\.org|who\.int|reuters\.com|bbc\.com|"
    r"vnexpress\.net|tuoitre\.vn|thanhnien\.vn|dantri\.com\.vn",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"\b(20\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])\b|"
    r"\b(0[1-9]|[12]\d|3[01])[-/](0[1-9]|1[0-2])[-/](20\d{2})\b"
)


def score_aio_signals_from_html(html: str, keyword: str = "") -> dict:
    """
    Pure code-based AIO Optimization Score (0-100).
    Checks 7 signals without any AI/API call.
    Usable on both published URLs (via httpx) and in-DB article HTML.
    """
    soup = BeautifulSoup(html, "html.parser")
    signals: list[dict] = []

    # 1. FAQ JSON-LD schema (20 pts)
    faq_found = False
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
            t = data.get("@type", "")
            faq_found = ("FAQPage" in t) if isinstance(t, list) else (t == "FAQPage")
            if faq_found:
                break
        except Exception:
            pass
    signals.append({
        "signal": "FAQ Schema (JSON-LD)",
        "weight": 20,
        "passed": faq_found,
        "score": 20 if faq_found else 0,
        "fix": None if faq_found else "Thêm FAQ Schema JSON-LD — AIO ưu tiên cite trang có FAQ.",
    })

    # 2. Direct answer in first 200 words (15 pts)
    body = soup.find("article") or soup.find("main") or soup.body
    first_text = (body.get_text(" ", strip=True) if body else "")[:1200]
    first_200 = " ".join(first_text.split()[:200])
    has_direct = bool(re.search(
        r"(là\s|là:|được\s+định\s+nghĩa|có\s+nghĩa\s+là|refers?\s+to|defined?\s+as|is\s+a\s+|are\s+a\s+)",
        first_200, re.IGNORECASE,
    ))
    signals.append({
        "signal": "Câu trả lời trực tiếp (200 từ đầu)",
        "weight": 15,
        "passed": has_direct,
        "score": 15 if has_direct else 0,
        "fix": None if has_direct else "Mở đầu bài bằng đoạn định nghĩa/trả lời trực tiếp keyword trong 200 từ đầu.",
    })

    # 3. Structured list or table (15 pts)
    has_list = bool(soup.find("ul") or soup.find("ol") or soup.find("table"))
    signals.append({
        "signal": "Danh sách / Bảng dữ liệu có cấu trúc",
        "weight": 15,
        "passed": has_list,
        "score": 15 if has_list else 0,
        "fix": None if has_list else "Chuyển các điểm liệt kê thành <ul> hoặc <table> để AI dễ extract.",
    })

    # 4. E-E-A-T signals: author + date (15 pts)
    author_tags = [
        soup.find(attrs={"class": re.compile(r"author|byline|writer", re.I)}),
        soup.find("meta", attrs={"name": re.compile(r"author", re.I)}),
        soup.find(itemprop="author"),
    ]
    has_author = any(t for t in author_tags)
    date_matches = _DATE_RE.findall(html)
    has_date = bool(date_matches)
    eeat_score = (8 if has_author else 0) + (7 if has_date else 0)
    signals.append({
        "signal": "E-E-A-T: Tác giả + Ngày đăng",
        "weight": 15,
        "passed": has_author and has_date,
        "score": eeat_score,
        "fix": None if (has_author and has_date) else (
            ("Thêm tên tác giả. " if not has_author else "")
            + ("Thêm ngày đăng bài." if not has_date else "")
        ).strip() or None,
    })

    # 5. Authoritative outbound links (10 pts)
    hrefs = [a.get("href", "") for a in soup.find_all("a", href=True)]
    has_authority = any(_AUTH_DOMAIN_RE.search(h) for h in hrefs)
    signals.append({
        "signal": "Link đến nguồn uy tín (.gov/.edu/báo lớn)",
        "weight": 10,
        "passed": has_authority,
        "score": 10 if has_authority else 0,
        "fix": None if has_authority else "Thêm 1-2 link đến nguồn uy tín (Wikipedia, báo lớn, tổ chức chính phủ).",
    })

    # 6. Content length 600-4000 words (10 pts)
    word_count = len(soup.get_text(" ", strip=True).split())
    length_ok = 600 <= word_count <= 4000
    signals.append({
        "signal": f"Độ dài nội dung ({word_count:,} từ — lý tưởng 600-4000)",
        "weight": 10,
        "passed": length_ok,
        "score": 10 if length_ok else (5 if word_count > 200 else 0),
        "fix": None if length_ok else (
            "Nội dung quá ngắn, bổ sung thêm thông tin." if word_count < 600
            else "Nội dung quá dài, cân nhắc chia thành nhiều bài."
        ),
    })

    # 7. Recently updated within 180 days (15 pts)
    cutoff = datetime.now(timezone.utc) - timedelta(days=180)
    recent = False
    for mg in date_matches:
        parts = [p for p in mg if p]
        if len(parts) == 3:
            try:
                if len(parts[0]) == 4:
                    dt = datetime(int(parts[0]), int(parts[1]), int(parts[2]), tzinfo=timezone.utc)
                else:
                    dt = datetime(int(parts[2]), int(parts[1]), int(parts[0]), tzinfo=timezone.utc)
                if dt >= cutoff:
                    recent = True
                    break
            except Exception:
                pass
    signals.append({
        "signal": "Cập nhật gần đây (trong 180 ngày)",
        "weight": 15,
        "passed": recent,
        "score": 15 if recent else 0,
        "fix": None if recent else "Cập nhật hoặc làm mới bài — AIO ưu tiên nội dung có ngày gần đây.",
    })

    total = sum(s["score"] for s in signals)
    fixes = [s["fix"] for s in signals if s["fix"]]

    grade = "Xuất sắc" if total >= 85 else "Tốt" if total >= 65 else "Trung bình" if total >= 45 else "Cần cải thiện"

    return {
        "aio_score": total,
        "grade": grade,
        "word_count": word_count,
        "keyword": keyword,
        "signals": signals,
        "priority_fixes": fixes,
    }
