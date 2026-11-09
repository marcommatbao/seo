"""
GenSeo AI — Competitive Intelligence Service  ★  Module 14  (LIVE DATA)
========================================================================
14A: Competitor Content Radar  → RSS/Sitemap real fetch
14B: SERP Share of Voice       → SerpApi live SERP
14C: Predictive Keyword Trend  → SerpApi Google Trends
14D: Content Gap Auto-Queue    → SerpApi + Gemini AI
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

import feedparser
import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

# ── Default configuration ────────────────────────────────────────
DEFAULT_SITE_URL = "https://matbao.in"
DEFAULT_COMPETITORS = [
    {"domain": "meinvoice.vn", "name": "MISA MeInvoice",
     "rss_url": "https://www.meinvoice.vn/tin-tuc/feed/",
     "sitemap_url": "https://www.meinvoice.vn/sitemap.xml"},
]

DEFAULT_KEYWORDS_VN = [
    "hóa đơn điện tử",
    "chữ ký số",
    "hóa đơn ecom",
    "hóa đơn đầu ra",
    "phần mềm hóa đơn điện tử",
    "hóa đơn điện tử là gì",
    "tra cứu hóa đơn điện tử",
    "cách xuất hóa đơn điện tử",
    "hóa đơn điện tử giá rẻ",
    "đăng ký hóa đơn điện tử",
    "mua chữ ký số",
    "phần mềm kế toán",
    "hóa đơn VAT điện tử",
    "hóa đơn đầu vào",
    "chuyển đổi hóa đơn điện tử",
    "hóa đơn điện tử theo nghị định 123",
    "so sánh phần mềm hóa đơn điện tử",
    "mẫu hóa đơn điện tử",
    "phần mềm xuất hóa đơn",
    "hóa đơn điện tử matbao",
]


# ═══════════════════════════════════════════════════════════════
#  Workspace-aware helpers  (query real DB data)
# ═══════════════════════════════════════════════════════════════

def _get_workspace_site_url(workspace_id: int, db) -> str:
    """Get actual site_url from workspace DB, fallback to DEFAULT."""
    try:
        from app.models.workspace import Workspace
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if ws and ws.site_url:
            return ws.site_url.rstrip("/")
    except Exception as e:
        logger.warning("Failed to get workspace site_url: %s", e)
    return DEFAULT_SITE_URL


# Số từ khoá kiểm mỗi lượt Scan Gaps. Trước đây ghim cứng 6 — quá ít để tìm ra
# cơ hội thật trên một website có hàng trăm từ khoá theo dõi.
#
# Chi phí KHÔNG phẳng theo con số này: mỗi từ khoá tốn một lượt tra SERP (Matbao
# Search, lùi về SerpApi khi lỗi). Chỉ phần DataForSEO (lượt tìm + độ khó) mới
# gộp chung một lệnh gọi nên gần như không đổi giá. Vì vậy đừng nâng vô tội vạ.
GAP_KEYWORD_LIMIT = 40
# Số lượt tra SERP chạy cùng lúc. Trước đây bắn hết một lượt — chịu được ở mức 6
# từ khoá, nhưng ở mức vài chục là tự dội vào dịch vụ tìm kiếm của chính mình.
GAP_SEARCH_CONCURRENCY = 8


def _get_workspace_keywords(workspace_id: int, db, limit: int = 20) -> list[str]:
    """Get tracked keywords from Rank Tracker DB, fallback to DEFAULT."""
    try:
        from app.models.rank_tracker import TrackedKeyword
        rows = db.query(TrackedKeyword.keyword).filter(
            TrackedKeyword.workspace_id == workspace_id,
        ).distinct().limit(limit).all()
        kws = [r[0] for r in rows if r[0]]
        if kws:
            logger.info("📌 Using %d keywords from Rank Tracker for ws=%d", len(kws), workspace_id)
            return kws
    except Exception as e:
        logger.warning("Failed to get workspace keywords: %s", e)
    logger.info("📌 No tracked keywords for ws=%d, using defaults (%d)", workspace_id, len(DEFAULT_KEYWORDS_VN))
    return DEFAULT_KEYWORDS_VN


def normalize_competitor_domain(raw: str) -> str:
    """Bóc tên miền trần từ thứ người dùng gõ vào.

    Ô nhập ghi "Domain đối thủ" nhưng người dùng rất tự nhiên dán cả URL. Mã cũ
    ghép thẳng `f"https://{domain}/feed"`, nên "https://www.pavietnam.vn/" thành
    "https://https://www.pavietnam.vn//feed" — không bao giờ tải được, mà vẫn
    lưu thành công và báo "✅ Đã thêm". Người dùng thấy danh sách trống rồi
    tưởng là không lưu được.

    Trả về chuỗi rỗng nếu không bóc ra được thứ gì giống tên miền.
    """
    d = (raw or "").strip().lower()
    if not d:
        return ""
    d = re.sub(r"^[a-z][a-z0-9+.-]*://", "", d)   # bỏ https:// , http:// ...
    d = d.split("/", 1)[0]                          # bỏ đường dẫn
    d = d.split("?", 1)[0].split("#", 1)[0]
    d = d.split("@")[-1]                            # bỏ user:pass@
    d = d.split(":", 1)[0]                          # bỏ cổng
    d = d.strip(".")
    if d.startswith("www."):
        d = d[4:]
    # Tên miền hợp lệ: ít nhất một dấu chấm, chỉ chữ/số/gạch ngang/chấm.
    if "." not in d or not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", d):
        return ""
    return d


def competitor_display_name(domain: str) -> str:
    """"nhanhoa.com" → "Nhanhoa". Mã cũ làm split(".")[0] trên chuỗi thô nên
    URL đầy đủ ra cái tên "Https://www"."""
    return (domain.split(".")[0] or domain).capitalize()


def _get_workspace_competitors(workspace_id: int, db) -> tuple[list[dict], str]:
    """Get the workspace's REAL competitors from Competitor Radar (CompetitorWatch).

    Returns ``(competitors, source)`` where ``source`` is:
      • ``"configured"``      — the list came from this workspace's own
                                Competitor Radar entries.
      • ``"default_fallback"`` — nothing is configured, so DEFAULT_COMPETITORS
                                is used. That list is a Mắt Bão-specific
                                placeholder and is almost certainly NOT this
                                workspace's competitor, so callers must
                                disclose it rather than present it as a finding.
    """
    try:
        from app.models.competitive_intel import CompetitorWatch
        rows = db.query(
            CompetitorWatch.competitor_domain, CompetitorWatch.competitor_name,
        ).filter(
            CompetitorWatch.workspace_id == workspace_id,
        ).distinct().all()
        seen: dict[str, dict] = {}
        for domain, name in rows:
            key = (domain or "").strip().lower().replace("www.", "")
            if not key or key in seen:
                continue
            seen[key] = {"domain": key, "name": (name or "").strip() or key}
        if seen:
            logger.info("📌 Using %d configured competitor(s) from Competitor Radar for ws=%d",
                        len(seen), workspace_id)
            return list(seen.values()), "configured"
    except Exception as e:
        logger.warning("Failed to get workspace competitors: %s", e)
    logger.info("📌 No competitors configured for ws=%d — falling back to DEFAULT_COMPETITORS (%d)",
                workspace_id, len(DEFAULT_COMPETITORS))
    return DEFAULT_COMPETITORS, "default_fallback"


# ═══════════════════════════════════════════════════════════════
#  Matbao Search Helper  (priority provider)
# ═══════════════════════════════════════════════════════════════

async def matbao_search(query: str, max_results: int = 20) -> dict:
    """Call Matbao Search API and return SerpApi-compatible dict."""
    from app.infrastructure.circuit_breaker import CircuitBreaker, CircuitOpenError

    cb = CircuitBreaker.for_api("matbao_search")
    if not cb.can_execute():
        raise CircuitOpenError("matbao_search circuit is OPEN — no fallback configured")

    settings = get_settings()
    url = settings.MATBAO_SEARCH_URL.rstrip("/")
    headers = {"Content-Type": "application/json"}
    if settings.MATBAO_SEARCH_KEY:
        headers["Authorization"] = f"Bearer {settings.MATBAO_SEARCH_KEY}"
    payload = {"query": query, "max_results": max_results}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(f"{url}/search", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        cb.record_failure()
        raise
    cb.record_success()
    # Normalize to SerpApi-compatible structure
    organic = [
        {
            "position": i + 1,
            "title": r.get("title", ""),
            "link": r.get("url", r.get("link", "")),
            "snippet": r.get("snippet", r.get("description", "")),
        }
        for i, r in enumerate(data.get("results", []))
    ]
    return {"organic_results": organic, "_provider": data.get("provider", "matbao")}


# ═══════════════════════════════════════════════════════════════
#  SerpApi Helper  (shared across services)
# ═══════════════════════════════════════════════════════════════

# Nhà cung cấp nào đã phục vụ lượt tra gần nhất — để báo cáo nói được app đang
# chạy bằng nguồn nào thay vì để người dùng đoán.
LAST_SERP_PROVIDER: dict[str, int] = {}


async def serpapi_search(query: str, **kwargs) -> dict:
    """Tra SERP Google. Thứ tự ưu tiên, và VÌ SAO theo thứ tự đó:

    1. **Matbao Search** — nội bộ, không tốn tiền. Chỉ thử khi bật và khi cầu
       dao còn đóng. Đo 22-09-2026: dịch vụ đang trả **503 "no available
       server"** trên mọi đường dẫn, nên cầu dao mở sau vài lần và các lượt sau
       bỏ qua ngay, không ngồi chờ.
    2. **DataForSEO** (serp/google/organic/live/regular) — nguồn CHÍNH hiện nay.
       Trả tiền theo lượt, **$0,0035 mỗi từ khoá**, không có bức tường hạn mức.
       Đo thật: 5,8s và 19 kết quả organic.
    3. **SerpApi** — chỉ còn là phương án cuối. Gói Free **250 lượt/THÁNG**;
       một lượt Scan Gaps 40 từ khoá ăn mất 16% hạn mức cả tháng, nên không thể
       làm nguồn chính.

    (ValueSERP đã bỏ khỏi đường này theo yêu cầu — khoá được cấp không hợp lệ
    với ValueSERP; nó là khoá SerpApi.)
    """
    settings = get_settings()
    num = kwargs.get("num", 20)
    errors: list[str] = []

    if settings.MATBAO_SEARCH_ENABLED:
        try:
            out = await matbao_search(query, max_results=num)
            LAST_SERP_PROVIDER["matbao_search"] = LAST_SERP_PROVIDER.get("matbao_search", 0) + 1
            return out
        except Exception as e:
            errors.append(f"matbao_search: {type(e).__name__}")
            logger.warning("Matbao Search hỏng, chuyển sang DataForSEO: %s", e)

    if settings.DATAFORSEO_LOGIN and settings.DATAFORSEO_PASSWORD:
        try:
            from app.services.dataforseo_service import DataForSEOService
            out = await DataForSEOService().get_serp_organic(query, depth=num)
            LAST_SERP_PROVIDER["dataforseo"] = LAST_SERP_PROVIDER.get("dataforseo", 0) + 1
            return out
        except Exception as e:
            errors.append(f"dataforseo: {type(e).__name__}")
            logger.warning("DataForSEO SERP hỏng, chuyển sang SerpApi: %s", e)

    api_key = settings.SERPAPI_KEY
    if not api_key:
        raise ValueError(
            "Không có nguồn tra SERP nào dùng được. Cần DATAFORSEO_LOGIN/PASSWORD "
            "hoặc SERPAPI_KEY. Đã thử: " + (", ".join(errors) or "không có")
        )

    params = {
        "engine": kwargs.get("engine", "google"),
        "q": query,
        "api_key": api_key,
        "google_domain": "google.com.vn",
        "gl": "vn",
        "hl": "vi",
        "num": num,
    }
    params.update({k: v for k, v in kwargs.items() if k not in ("engine",)})

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get("https://serpapi.com/search.json", params=params)
        resp.raise_for_status()
        LAST_SERP_PROVIDER["serpapi"] = LAST_SERP_PROVIDER.get("serpapi", 0) + 1
        return resp.json()


async def serpapi_google_trends(keyword: str) -> dict:
    """Use SerpApi Google Trends engine."""
    settings = get_settings()
    api_key = settings.SERPAPI_KEY
    if not api_key:
        raise ValueError("SERPAPI_KEY not configured")

    params = {
        "engine": "google_trends",
        "q": keyword,
        "api_key": api_key,
        "geo": "VN",
        "data_type": "TIMESERIES",
        "date": "today 3-m",  # last 3 months
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get("https://serpapi.com/search.json", params=params)
        resp.raise_for_status()
        return resp.json()


# ═══════════════════════════════════════════════════════════════
#  Gemini AI Helper
# ═══════════════════════════════════════════════════════════════

async def call_gemini_json(prompt: str) -> dict:
    """Call Gemini API and parse JSON from response."""
    settings = get_settings()
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        return {}

    # khoá trong header, không trong URL: lỗi HTTP in nguyên URL → khoá lộ ra log/thông báo
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 4096},
    }

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(url, json=payload, headers={"x-goog-api-key": api_key})
        resp.raise_for_status()
        data = resp.json()

    text = ""
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        return {}

    # Extract JSON from response
    json_match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
    if json_match:
        return json.loads(json_match.group(1))
    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object/array
        for pattern in [r'\{.*\}', r'\[.*\]']:
            m = re.search(pattern, text, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group())
                except json.JSONDecodeError:
                    continue
    return {}


# ═══════════════════════════════════════════════════════════════
# 14A — Competitor Content Radar  (LIVE RSS + AI Analysis)
# ═══════════════════════════════════════════════════════════════

class CompetitorRadarService:
    """Monitor competitor content via real RSS/Sitemap feeds + AI."""

    @staticmethod
    async def add_competitor(workspace_id: int, domain: str, name: str,
                             rss_url: str, sitemap_url: str, db) -> dict:
        from app.models.competitive_intel import CompetitorWatch

        clean = normalize_competitor_domain(domain)
        if not clean:
            return {"error": f"Không đọc được tên miền từ \"{domain}\". "
                             f"Nhập dạng nhanhoa.com (không cần https:// hay đường dẫn)."}

        # Thêm trùng thì báo luôn, thay vì lặng lẽ tạo dòng thứ hai rồi quét hai lần.
        dup = db.query(CompetitorWatch).filter(
            CompetitorWatch.workspace_id == workspace_id,
            CompetitorWatch.competitor_domain == clean,
            CompetitorWatch.content_title.is_(None),
        ).first()
        if dup:
            return {"id": dup.id, "domain": clean, "status": "already_monitoring",
                    "note": f"{clean} đã có trong danh sách theo dõi."}

        watch = CompetitorWatch(
            workspace_id=workspace_id, competitor_domain=clean,
            competitor_name=name or competitor_display_name(clean),
            rss_url=rss_url or f"https://{clean}/feed",
            sitemap_url=sitemap_url or f"https://{clean}/sitemap.xml",
        )
        db.add(watch)
        db.commit()
        db.refresh(watch)
        return {"id": watch.id, "domain": clean, "status": "monitoring_started",
                "normalized_from": domain if domain.strip() != clean else None}

    @staticmethod
    async def _fetch_rss(rss_url: str) -> list[dict]:
        """Fetch and parse RSS feed. Tries multiple common paths."""
        # Build list of URLs to try
        base_domain = rss_url.split("/")[2] if "/" in rss_url else rss_url
        urls_to_try = [
            rss_url,
            f"https://{base_domain}/feed",
            f"https://{base_domain}/feed/",
            f"https://{base_domain}/rss",
            f"https://{base_domain}/blog/feed/",
            f"https://{base_domain}/tin-tuc/feed/",
            f"https://www.{base_domain}/feed",
            f"https://www.{base_domain}/feed/",
        ]
        # Deduplicate
        seen = set()
        urls_to_try = [u for u in urls_to_try if u not in seen and not seen.add(u)]

        from app.services.web_scraper import block_private_targets

        for url in urls_to_try:
            try:
                async with httpx.AsyncClient(
                    timeout=10, follow_redirects=True,
                    event_hooks={"request": [block_private_targets]},
                ) as client:
                    resp = await client.get(url, headers={
                        "User-Agent": "GenSeo AI Bot/1.0"
                    })
                    if resp.status_code != 200:
                        continue
                    
                    content_type = resp.headers.get("content-type", "")
                    text = resp.text
                    
                    # Check if it looks like RSS/XML
                    if "<rss" not in text and "<feed" not in text and "<channel" not in text:
                        continue

                    feed = feedparser.parse(text)
                    if not feed.entries:
                        continue

                    articles = []
                    for entry in feed.entries[:10]:
                        published = None
                        if hasattr(entry, 'published_parsed') and entry.published_parsed:
                            published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                        elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
                            published = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)

                        articles.append({
                            "title": getattr(entry, 'title', 'No title'),
                            "url": getattr(entry, 'link', ''),
                            "published": published,
                            "summary": getattr(entry, 'summary', '')[:500],
                        })

                    logger.info("✅ Found RSS feed at %s with %d entries", url, len(articles))
                    return articles

            except Exception as e:
                logger.debug("RSS try failed for %s: %s", url, e)
                continue

        logger.warning("No RSS feed found for %s across %d URLs", base_domain, len(urls_to_try))
        return []

    @staticmethod
    async def _fetch_sitemap_urls(sitemap_url: str) -> list[dict]:
        """Fetch sitemap.xml and extract recent URLs."""
        from app.services.web_scraper import block_private_targets

        try:
            async with httpx.AsyncClient(
                timeout=15, follow_redirects=True,
                event_hooks={"request": [block_private_targets]},
            ) as client:
                resp = await client.get(sitemap_url, headers={
                    "User-Agent": "GenSeo AI Bot/1.0"
                })
                resp.raise_for_status()
                text = resp.text

            # Simple XML parsing for <url><loc>...</loc><lastmod>...</lastmod></url>
            urls = []
            import xml.etree.ElementTree as ET
            root = ET.fromstring(text)
            ns = {'sm': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

            for url_elem in root.findall('.//sm:url', ns):
                loc = url_elem.find('sm:loc', ns)
                lastmod = url_elem.find('sm:lastmod', ns)
                if loc is not None:
                    urls.append({
                        "url": loc.text,
                        "lastmod": lastmod.text if lastmod is not None else None,
                    })

            # Sort by lastmod desc and return recent ones
            urls.sort(key=lambda x: x.get("lastmod") or "", reverse=True)
            return urls[:15]
        except Exception as e:
            logger.warning("Sitemap fetch failed for %s: %s", sitemap_url, e)
            return []

    @staticmethod
    async def _analyze_content_with_ai(title: str, url: str, our_domain: str) -> dict:
        """Use Gemini AI to analyze competitor content strengths/weaknesses."""
        prompt = f"""Bạn là SEO analyst. Phân tích bài viết đối thủ dưới đây và so sánh với website {our_domain}.

Bài viết đối thủ:
- Tiêu đề: {title}
- URL: {url}

Trả về JSON với format:
{{
    "matched_cluster": "topic cluster phù hợp (VD: Hóa đơn điện tử, Chữ ký số, Kế toán...)",
    "matched_keyword": "từ khóa chính của bài viết này",
    "estimated_word_count": 2000,
    "strengths": ["điểm mạnh 1", "điểm mạnh 2", "điểm mạnh 3"],
    "weaknesses": ["điểm yếu 1", "điểm yếu 2"],
    "gap_opportunities": ["cơ hội 1 cho {our_domain}", "cơ hội 2"],
    "alert_priority": "critical|high|medium|low"
}}

CHỈ trả JSON, không giải thích thêm."""

        try:
            result = await call_gemini_json(prompt)
            return result if isinstance(result, dict) else {}
        except Exception as e:
            logger.warning("AI analysis failed: %s", e)
            return {}

    @staticmethod
    async def scan_competitors(workspace_id: int, db) -> dict:
        from app.models.competitive_intel import CompetitorWatch

        # Get all tracked competitors from DB
        existing = db.query(CompetitorWatch).filter(
            CompetitorWatch.workspace_id == workspace_id,
            CompetitorWatch.content_title.is_(None),
        ).all()

        if not existing:
            # No competitors configured for this workspace — report that
            # honestly instead of silently substituting an unrelated
            # workspace's placeholder competitor into real DB rows.
            return {"detected": 0, "alerts": [], "error": "Chưa cấu hình đối thủ nào cho workspace này."}

        # Dòng lưu TRƯỚC bản vá có thể chứa cả URL ("https://www.pavietnam.vn/")
        # nên rss_url thành "https://https://...". Chuẩn hoá lại tại đây và ghi
        # đè, để những dòng cũ tự lành chứ không phải xoá đi thêm lại.
        competitors_to_scan = []
        repaired = 0
        for watch in existing:
            clean = normalize_competitor_domain(watch.competitor_domain)
            if not clean:
                logger.warning("Bỏ qua đối thủ không đọc được tên miền: %r", watch.competitor_domain)
                continue
            if clean != watch.competitor_domain:
                watch.competitor_domain = clean
                watch.competitor_name = competitor_display_name(clean)
                watch.rss_url = f"https://{clean}/feed"
                watch.sitemap_url = f"https://{clean}/sitemap.xml"
                repaired += 1
            competitors_to_scan.append({
                "domain": clean,
                "name": watch.competitor_name,
                "rss_url": watch.rss_url or f"https://{clean}/feed",
                "sitemap_url": watch.sitemap_url or f"https://{clean}/sitemap.xml",
            })
        if repaired:
            db.commit()
            logger.info("Đã chuẩn hoá lại %d đối thủ lưu sai định dạng", repaired)

        if not competitors_to_scan:
            return {"detected": 0, "alerts": [],
                    "error": "Danh sách đối thủ có nhưng không dòng nào đọc được tên miền."}

        results = []
        # Đối thủ nào không lấy được bài nào — im lặng bỏ qua thì lượt quét ra 0
        # và giao diện báo thành công, không ai biết là không tải được gì.
        no_content: list[str] = []

        for comp in competitors_to_scan:
            logger.info("🔍 Scanning competitor: %s", comp["domain"])

            # Try RSS first, then sitemap
            articles = await CompetitorRadarService._fetch_rss(comp["rss_url"])

            if not articles:
                # Fallback to sitemap
                sitemap_urls = await CompetitorRadarService._fetch_sitemap_urls(comp["sitemap_url"])
                articles = [{"title": u["url"].split("/")[-2].replace("-", " ").title() if "/" in u["url"] else u["url"],
                             "url": u["url"],
                             "published": None,
                             "summary": ""} for u in sitemap_urls[:5]]

            if not articles:
                # Đo thật 22-09-2026: pavietnam.vn không có RSS và sitemap.xml
                # trả 406 (chặn bot) → không có cách nào lấy bài.
                no_content.append(comp["domain"])
                logger.warning("Không lấy được bài nào từ %s (cả RSS lẫn sitemap)", comp["domain"])
                continue

            # AI analyze top articles (limit to 3 per competitor to save tokens)
            for article in articles[:3]:
                our_site = _get_workspace_site_url(workspace_id, db)
                ai_data = await CompetitorRadarService._analyze_content_with_ai(
                    article["title"], article["url"], our_site
                )

                now = datetime.now(timezone.utc)
                watch = CompetitorWatch(
                    workspace_id=workspace_id,
                    competitor_domain=comp["domain"],
                    competitor_name=comp["name"],
                    content_title=article["title"],
                    content_url=article["url"],
                    matched_cluster=ai_data.get("matched_cluster", ""),
                    matched_keyword=ai_data.get("matched_keyword", ""),
                    word_count=ai_data.get("estimated_word_count", 0),
                    strengths=ai_data.get("strengths", []),
                    weaknesses=ai_data.get("weaknesses", []),
                    gap_opportunities=ai_data.get("gap_opportunities", []),
                    alert_priority=ai_data.get("alert_priority", "medium"),
                    alert_sent=True,
                    published_at=article.get("published") or now,
                )
                db.add(watch)
                results.append({
                    "competitor": comp["name"],
                    "title": article["title"],
                    "url": article["url"],
                    "priority": ai_data.get("alert_priority", "medium"),
                })

        db.commit()
        logger.info("🔍 Quét %d bài từ %d/%d đối thủ (LIVE)",
                    len(results), len(competitors_to_scan) - len(no_content), len(competitors_to_scan))

        out = {
            "detected": len(results),
            "alerts": results,
            "competitors_total": len(competitors_to_scan),
            "competitors_with_content": len(competitors_to_scan) - len(no_content),
            "competitors_no_content": no_content,
        }
        if no_content:
            out["warning"] = (
                "Không lấy được bài nào từ: " + ", ".join(no_content) +
                ". Những site này không có RSS và cũng chặn/không đọc được sitemap.xml."
            )
            if len(no_content) == len(competitors_to_scan):
                out["error"] = (
                    "Không lấy được bài nào từ đối thủ nào (" + ", ".join(no_content) +
                    "). Đây KHÔNG phải kết quả 'đối thủ chưa đăng bài mới'."
                )
        return out


# ═══════════════════════════════════════════════════════════════
# 14B — SERP Share of Voice Tracker  (LIVE SerpApi)
# ═══════════════════════════════════════════════════════════════

class SerpSOVService:
    """Calculate SERP Share of Voice using real SerpApi data."""

    @staticmethod
    async def calculate_sov(workspace_id: int, period: str, db) -> dict:
        from app.models.competitive_intel import SerpShareOfVoice

        if not period:
            period = datetime.now(timezone.utc).strftime("%Y-%m")

        settings = get_settings()
        our_site = _get_workspace_site_url(workspace_id, db)
        keywords = _get_workspace_keywords(workspace_id, db)
        our_domain = our_site.replace("https://", "").replace("http://", "").rstrip("/")
        keyword_source = "rank_tracker" if keywords != DEFAULT_KEYWORDS_VN else "default"
        # Use the workspace's REAL Competitor Radar entries when it has any —
        # SOV used to be hardwired to DEFAULT_COMPETITORS for every workspace.
        competitors_list, competitor_source = _get_workspace_competitors(workspace_id, db)

        # Track rankings
        our_rankings = 0
        competitor_rankings: dict[str, dict] = {}
        keyword_breakdown = []

        # SerpApi free = 100/month. Batch first 10 keywords only to save quota
        keywords_to_check = keywords[:10]
        logger.info("📊 Checking SOV for %d keywords via SerpApi", len(keywords_to_check))

        for kw in keywords_to_check:
            try:
                serp = await serpapi_search(kw, num=20)
                organic = serp.get("organic_results", [])

                kw_data: dict = {"keyword": kw, "your_rank": 0}
                for idx, result in enumerate(organic, 1):
                    link = result.get("link", "")
                    domain = result.get("displayed_link", "").split(" ")[0].replace("https://", "").replace("http://", "").split("/")[0]

                    # Check if it's our site
                    if our_domain in link or our_domain in domain:
                        kw_data["your_rank"] = idx
                        our_rankings += 1

                    # Check competitors
                    for comp in competitors_list:
                        comp_domain = comp["domain"].replace("www.", "")
                        if comp_domain in link or comp_domain in domain:
                            if comp["name"] not in competitor_rankings:
                                competitor_rankings[comp["name"]] = {
                                    "name": comp["name"], "domain": comp["domain"],
                                    "rankings": 0, "sov_percent": 0.0,
                                }
                            competitor_rankings[comp["name"]]["rankings"] += 1
                            kw_data[comp["name"].lower().replace(" ", "_")] = idx

                keyword_breakdown.append(kw_data)

                # Small delay to respect rate limits
                await asyncio.sleep(0.5)

            except Exception as e:
                logger.warning("SerpApi failed for keyword '%s': %s", kw, e)
                keyword_breakdown.append({"keyword": kw, "your_rank": 0, "error": str(e)})

        # Calculate SOV percentages
        total_checked = len(keywords_to_check)
        your_sov = round((our_rankings / total_checked) * 100, 1) if total_checked > 0 else 0

        competitors_data = []
        for name, data in competitor_rankings.items():
            data["sov_percent"] = round((data["rankings"] / total_checked) * 100, 1)
            competitors_data.append(data)

        # Determine trend
        sov_change = 0.0
        prev_sov = db.query(SerpShareOfVoice).filter(
            SerpShareOfVoice.workspace_id == workspace_id
        ).order_by(SerpShareOfVoice.created_at.desc()).first()
        if prev_sov:
            sov_change = round(your_sov - (prev_sov.your_sov_percent or 0), 1)
        trend = "rising" if sov_change > 0 else "declining" if sov_change < 0 else "stable"

        # Save to DB
        sov = SerpShareOfVoice(
            workspace_id=workspace_id, period=period,
            total_keywords=total_checked, your_rankings=our_rankings,
            your_sov_percent=your_sov, competitors=competitors_data,
            keyword_breakdown=keyword_breakdown,
            sov_change=sov_change, trend_direction=trend,
        )
        db.add(sov)
        db.commit()
        db.refresh(sov)

        logger.info("📊 SOV calculated: You=%.1f%%, checked %d keywords (LIVE)", your_sov, total_checked)

        return {
            "period": period, "total_keywords": total_checked,
            "your_rankings": our_rankings, "your_sov_percent": your_sov,
            "competitors": competitors_data,
            "keyword_breakdown": keyword_breakdown,
            "sov_change": sov_change, "trend": trend,
            "our_domain": our_domain,
            "keyword_source": keyword_source,
            "keywords_used": [k["keyword"] for k in keyword_breakdown],
            # "configured" = this workspace's own Competitor Radar entries.
            # "default_fallback" = nobody configured any, so a built-in
            # placeholder list was compared instead — the UI must say so.
            "competitor_source": competitor_source,
            "competitors_used": [c["domain"] for c in competitors_list],
        }


# ═══════════════════════════════════════════════════════════════
# 14C — Predictive Keyword Trend  (SerpApi Google Trends)
# ═══════════════════════════════════════════════════════════════

class PredictiveKeywordService:
    """Detect trending keywords using SerpApi Google Trends."""

    @staticmethod
    async def scan_trends(workspace_id: int, keywords: list, db) -> dict:
        from app.models.competitive_intel import KeywordTrend

        kw_list = keywords if keywords else _get_workspace_keywords(workspace_id, db, limit=8)
        keyword_source = "custom" if keywords else ("rank_tracker" if kw_list != DEFAULT_KEYWORDS_VN[:8] else "default")
        results = []

        logger.info("📈 Scanning trends for %d keywords", len(kw_list))

        for kw in kw_list:
            try:
                trends_data = await serpapi_google_trends(kw)

                # Extract interest over time
                timeline = trends_data.get("interest_over_time", {}).get("timeline_data", [])

                if not timeline:
                    logger.info("No trend data for: %s", kw)
                    continue

                # Calculate change: compare last vs first period
                values = []
                for point in timeline:
                    for val in point.get("values", []):
                        try:
                            values.append(int(val.get("extracted_value", 0)))
                        except (ValueError, TypeError):
                            pass

                if len(values) < 2:
                    continue

                # Split into first half and second half
                mid = len(values) // 2
                first_half_avg = sum(values[:mid]) / max(len(values[:mid]), 1)
                second_half_avg = sum(values[mid:]) / max(len(values[mid:]), 1)
                current_score = values[-1] if values else 0

                change_pct = 0.0
                if first_half_avg > 0:
                    change_pct = round(((second_half_avg - first_half_avg) / first_half_avg) * 100, 1)

                # Determine direction
                if change_pct > 200:
                    direction = "breakout"
                elif change_pct > 50:
                    direction = "rising"
                elif change_pct > 0:
                    direction = "stable"
                else:
                    direction = "declining"

                # Estimate opportunity window based on change rate
                if change_pct > 200:
                    window = "1-2 tuần"
                elif change_pct > 100:
                    window = "2-3 tuần"
                elif change_pct > 50:
                    window = "3-4 tuần"
                else:
                    window = "4-6 tuần"

                trend = KeywordTrend(
                    workspace_id=workspace_id, keyword=kw,
                    cluster="",  # AI can fill this later
                    current_volume=int(second_half_avg * 100),  # Estimated
                    previous_volume=int(first_half_avg * 100),
                    volume_change_pct=change_pct,
                    google_trends_score=current_score,
                    trend_direction=direction,
                    current_kd=0,  # Would need another API
                    predicted_kd_30d=0,
                    opportunity_window=window,
                    alert_sent=True,
                )
                db.add(trend)
                results.append({
                    "keyword": kw,
                    "change_pct": change_pct,
                    "direction": direction,
                    "google_trends_score": current_score,
                })

                await asyncio.sleep(0.5)

            except Exception as e:
                logger.warning("Trends scan failed for '%s': %s", kw, e)

        db.commit()
        logger.info("📈 Scanned %d trending keywords (LIVE)", len(results))
        return {
            "trending_count": len(results), "keywords": results,
            "keyword_source": keyword_source,
            "keywords_scanned": [kw for kw in kw_list],
        }


# ═══════════════════════════════════════════════════════════════
# 14D — Content Gap Auto-Queue  (SerpApi + AI)
# ═══════════════════════════════════════════════════════════════

class ContentGapService:
    """Find content gaps using real SERP data + Gemini AI analysis."""

    @staticmethod
    async def find_gaps(workspace_id: int, competitor_domain: str, db) -> dict:
        import traceback
        from app.models.competitive_intel import ContentGap

        if not competitor_domain:
            return {"gaps_found": 0, "gaps": [], "error": "Chưa chọn đối thủ để phân tích content gap."}
        comp_domain = competitor_domain
        our_site = _get_workspace_site_url(workspace_id, db)
        our_domain = our_site.replace("https://", "").replace("http://", "").rstrip("/")
        comp_domain_clean = comp_domain.replace("www.", "")

        # Read keywords upfront before long async ops
        keywords_to_check = _get_workspace_keywords(workspace_id, db, limit=GAP_KEYWORD_LIMIT)
        results = []
        candidates: list[dict] = []

        logger.info("🔍 Finding content gaps vs %s for %d keywords (song song %d)",
                    comp_domain, len(keywords_to_check), GAP_SEARCH_CONCURRENCY)

        # Mỗi từ khoá tốn MỘT lượt tra SERP — đây mới là phần đắt và chậm, không
        # phải lệnh gọi DataForSEO (lệnh đó tính phí theo lượt gọi, gộp chung một
        # lần cho mọi từ khoá). Nên số lượt tra SERP tăng tuyến tính theo limit.
        #
        # Chạy tất cả cùng lúc như trước chỉ chịu được ở mức 6 từ khoá; ở mức vài
        # chục là dội hết một lúc vào dịch vụ tìm kiếm. Giới hạn số lượt chạy
        # đồng thời để không tự làm sập nguồn dữ liệu của chính mình.
        sem = asyncio.Semaphore(GAP_SEARCH_CONCURRENCY)
        search_errors: dict[str, str] = {}
        LAST_SERP_PROVIDER.clear()   # đếm lại từ đầu cho riêng lượt quét này

        async def _search_one(kw: str):
            async with sem:
                try:
                    return kw, await serpapi_search(kw, num=20)
                except Exception as e:
                    logger.warning("Gap search failed for '%s': %s", kw, e)
                    # Nuốt lỗi rồi báo "0 gaps" khiến người dùng tưởng đã quét
                    # xong và không có cơ hội nào — trong khi thật ra KHÔNG quét
                    # được gì. Giữ lại để nói thật ở kết quả trả về.
                    search_errors[kw] = f"{type(e).__name__}: {e}"[:200]
                    return kw, None

        search_results = await asyncio.gather(*[_search_one(kw) for kw in keywords_to_check])

        for kw, serp in search_results:
            if not serp:
                continue
            organic = serp.get("organic_results", [])
            our_rank = 0
            comp_rank = 0
            comp_url = ""

            for idx, result in enumerate(organic, 1):
                link = result.get("link", "")
                if our_domain in link:
                    our_rank = idx
                if comp_domain_clean in link:
                    comp_rank = idx
                    comp_url = link

            is_gap = (comp_rank > 0 and comp_rank <= 10) and (our_rank == 0 or our_rank > comp_rank + 5)

            if is_gap:
                candidates.append({
                    "keyword": kw,
                    "comp_rank": comp_rank,
                    "our_rank": our_rank,
                    "comp_url": comp_url,
                })

        # ── Lượt tìm & độ khó THẬT từ DataForSEO ────────────────────────
        # Trước đây traffic_potential tính từ `estimated_volume = 1000` ghi
        # cứng, nên hai từ khoá có cùng hạng đối thủ LUÔN ra cùng một con số —
        # chỉ số đó không mang thông tin gì. KD thì do Gemini đoán rồi hiện ra
        # y như số đo.
        #
        # Endpoint volume tính phí THEO LƯỢT GỌI ($0,09 dù 1 hay 1.000 từ khoá,
        # đo thật 22-09-2026), nên gom tất cả từ khoá vào MỘT lệnh gọi.
        # KD: $0,012 mỗi lượt + $0,00012 mỗi từ khoá.
        volume_map, kd_map_real = {}, {}
        data_source = "unavailable"
        if candidates:
            kws = [c["keyword"] for c in candidates]
            try:
                from app.services.dataforseo_service import DataForSEOService
                dfs = DataForSEOService()
                vol_rows, kd_rows = await asyncio.gather(
                    dfs.get_keyword_data(kws),
                    dfs.get_keyword_difficulty(kws),
                    return_exceptions=True,
                )
                if isinstance(vol_rows, list):
                    volume_map = {
                        r.get("keyword"): r.get("search_volume")
                        for r in vol_rows if r.get("keyword")
                    }
                else:
                    logger.warning("DataForSEO volume lỗi: %s", vol_rows)
                if isinstance(kd_rows, list):
                    kd_map_real = {
                        r.get("keyword"): r.get("difficulty")
                        for r in kd_rows if r.get("keyword")
                    }
                else:
                    logger.warning("DataForSEO KD lỗi: %s", kd_rows)
                if volume_map or kd_map_real:
                    data_source = "dataforseo"
            except Exception as e:
                # Không lấy được số thật thì để TRỐNG, tuyệt đối không quay lại
                # gán hằng số — một con số bịa nguy hiểm hơn một ô trống.
                logger.warning("Không lấy được volume/KD từ DataForSEO: %s", e)

        for c in candidates:
            kw, comp_rank, our_rank = c["keyword"], c["comp_rank"], c["our_rank"]
            volume = volume_map.get(kw)
            # Không có lượt tìm thật thì không có cách nào ước lượng traffic.
            traffic_potential = (
                int(volume * (1 / max(comp_rank, 1)) * 0.3) if volume else None
            )
            priority = round(min(100, (10 - comp_rank + 1) * 10 + (20 if our_rank == 0 else 5)), 1)

            gap = ContentGap(
                workspace_id=workspace_id, keyword=kw,
                search_volume=volume,
                keyword_difficulty=kd_map_real.get(kw),
                data_source=data_source if volume is not None or kd_map_real.get(kw) is not None else "unavailable",
                competitor_domain=comp_domain,
                competitor_url=c["comp_url"],
                competitor_rank=comp_rank,
                your_rank=our_rank,
                priority_score=priority,
                traffic_potential=traffic_potential,
            )
            db.add(gap)
            results.append({
                "keyword": kw,
                "competitor_rank": comp_rank,
                "your_rank": our_rank,
                "priority": priority,
                "search_volume": volume,
                "traffic_potential": traffic_potential,
            })

        # ĐÃ GỠ: đoạn nhờ Gemini "ước tính Keyword Difficulty" rồi ghi thẳng vào
        # cột keyword_difficulty. Con số đó là phỏng đoán nhưng hiện ra y hệt số
        # đo, người dùng không có cách nào phân biệt. KD nay lấy từ
        # dataforseo_labs/google/bulk_keyword_difficulty ở trên; không lấy được
        # thì để trống và cột data_source ghi "unavailable".

        try:
            db.commit()
        except Exception as e:
            logger.error("DB commit failed in find_gaps: %s\n%s", e, traceback.format_exc())
            try:
                db.rollback()
            except Exception:
                pass

        searched_ok = len(keywords_to_check) - len(search_errors)
        logger.info("🔍 Found %d content gaps (tra được %d/%d từ khoá)",
                    len(results), searched_ok, len(keywords_to_check))

        out = {
            "gaps_found": len(results),
            "gaps": results,
            # Giao diện cần phân biệt "quét xong, không có cơ hội nào" với
            # "không quét được gì" — hai chuyện này cùng ra 0 gaps.
            "keywords_total": len(keywords_to_check),
            "keywords_searched": searched_ok,
            "keywords_failed": len(search_errors),
            "volume_source": data_source,
            # Nguồn nào đã tra SERP, đếm theo từng nguồn — để người dùng biết
            # app đang chạy bằng gì thay vì phải đoán.
            "serp_providers": dict(LAST_SERP_PROVIDER),
        }
        if search_errors:
            out["search_error_sample"] = next(iter(search_errors.values()))
            if searched_ok == 0:
                out["error"] = (
                    f"Không tra được SERP cho từ khoá nào ({len(search_errors)}/"
                    f"{len(keywords_to_check)}). Dịch vụ tìm kiếm đang lỗi — "
                    f"đây KHÔNG phải kết quả 'không có cơ hội nào'."
                )
        return out

    @staticmethod
    async def queue_to_calendar(gap_id: int, db) -> dict:
        from app.models.competitive_intel import ContentGap

        gap = db.query(ContentGap).filter(ContentGap.id == gap_id).first()
        if not gap:
            return {"error": "Gap not found"}

        gap.status = "queued"
        gap.queued_to_calendar = True
        db.commit()

        logger.info("📅 Gap queued to calendar: %s", gap.keyword)
        return {
            "id": gap.id, "keyword": gap.keyword,
            "status": "queued", "message": "Added to Content Calendar",
        }
