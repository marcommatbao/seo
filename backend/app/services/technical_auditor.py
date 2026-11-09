"""
GenSeo AI — Technical SEO Auditor Service  ★  Module 1A
=========================================================
Single URL Deep Audit: Crawlability → On-Page → CWV → Schema.
Fetches page HTML and runs 4-layer analysis.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.utils.url_validator import validate_external_url
from app.schemas.audit import (
    URLAuditRequest,
    URLAuditResponse,
    CrawlabilityResult,
    OnPageResult,
    CoreWebVitalsResult,
    SchemaAuditResult,
    AuditIssue,
    AuditPriority,
)

logger = logging.getLogger(__name__)

# Google PageSpeed Insights API (miễn phí, không cần key cho cơ bản)
PSI_API_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeedtest"

# User-Agent giả lập Googlebot cho chính xác
USER_AGENT = (
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
)
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


class TechnicalAuditor:
    """
    Performs a comprehensive 4-layer SEO audit on a single URL.
    """

    def __init__(self) -> None:
        self._timeout = httpx.Timeout(15.0, connect=10.0)

    # ══════════════════════════════════════════════════════════════════
    #  PUBLIC API
    # ══════════════════════════════════════════════════════════════════

    async def audit_url(self, request: URLAuditRequest) -> URLAuditResponse:
        """Run full 4-layer audit on a URL."""
        start_time = time.time()
        issues: list[AuditIssue] = []

        url = str(request.url).rstrip("/")
        keyword = (request.target_keyword or "").lower().strip()

        # ── Fetch page HTML ──────────────────────────────────────────
        html, final_url, status_code, redirect_chain = await self._fetch_url(url)

        if html is None:
            return URLAuditResponse(
                success=False,
                url=url,
                overall_score=0,
                grade="F",
                issues=[AuditIssue(
                    priority=AuditPriority.CRITICAL,
                    layer="crawlability",
                    title="Không thể truy cập URL",
                    description=f"Không thể fetch URL. Status code: {status_code}",
                    action_item="Kiểm tra URL có hoạt động không, server có online không.",
                )],
                summary=["URL không thể truy cập — không thể thực hiện audit."],
                scan_duration_ms=int((time.time() - start_time) * 1000),
            )

        soup = BeautifulSoup(html, "html.parser")

        # ── Layer 1: Crawlability ────────────────────────────────────
        crawl_result = await self._check_crawlability(
            url, soup, status_code, redirect_chain
        )
        issues.extend(self._crawlability_issues(crawl_result))

        # ── Layer 2: On-Page ─────────────────────────────────────────
        onpage_result = self._check_on_page(soup, keyword)
        issues.extend(self._on_page_issues(onpage_result, keyword))

        # ── Layer 3: Core Web Vitals ─────────────────────────────────
        cwv_result = CoreWebVitalsResult()
        if request.check_cwv:
            cwv_result = await self._check_cwv(url)
            issues.extend(self._cwv_issues(cwv_result))

        # ── Layer 4: Schema ──────────────────────────────────────────
        schema_result = SchemaAuditResult()
        if request.check_schema:
            schema_result = self._check_schema(soup)
            issues.extend(self._schema_issues(schema_result))

        # ── Calculate Score & Grade ──────────────────────────────────
        score = self._calculate_score(issues)
        grade = self._score_to_grade(score)

        # ── Summary (top 3) ──────────────────────────────────────────
        summary = self._generate_summary(issues, score)

        return URLAuditResponse(
            success=True,
            url=final_url or url,
            overall_score=score,
            grade=grade,
            crawlability=crawl_result,
            on_page=onpage_result,
            core_web_vitals=cwv_result,
            schema_audit=schema_result,
            issues=issues,
            summary=summary,
            scan_duration_ms=int((time.time() - start_time) * 1000),
        )

    # ══════════════════════════════════════════════════════════════════
    #  LAYER 1: CRAWLABILITY & INDEXABILITY
    # ══════════════════════════════════════════════════════════════════

    async def _fetch_url(
        self, url: str
    ) -> tuple[Optional[str], Optional[str], int, list[str]]:
        """Fetch URL, follow redirects, track chain."""
        redirect_chain: list[str] = []
        try:
            validate_external_url(url, field_name="url")
            async with httpx.AsyncClient(
                timeout=self._timeout,
                follow_redirects=False,
                headers={"User-Agent": BROWSER_UA},
            ) as client:
                current_url = url
                for _ in range(10):  # Max 10 redirects
                    resp = await client.get(current_url)
                    if resp.is_redirect:
                        redirect_chain.append(current_url)
                        location = resp.headers.get("location", "")
                        current_url = urljoin(current_url, location)
                        # Re-validate every hop — a public URL can 302 to an
                        # internal/metadata address, so the initial check alone
                        # is not enough (SSRF via redirect).
                        validate_external_url(current_url, field_name="url")
                    else:
                        return resp.text, current_url, resp.status_code, redirect_chain
                return None, current_url, 0, redirect_chain
        except Exception as exc:
            logger.error("Fetch URL failed: %s — %s", url, exc)
            return None, None, 0, redirect_chain

    async def _check_crawlability(
        self,
        url: str,
        soup: BeautifulSoup,
        status_code: int,
        redirect_chain: list[str],
    ) -> CrawlabilityResult:
        """Layer 1: Check robots.txt, canonical, redirects."""
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

        # ── Robots.txt ───────────────────────────────────────────────
        robots_status = "not_found"
        robots_content = None
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                r = await client.get(robots_url, headers={"User-Agent": BROWSER_UA})
                if r.status_code == 200:
                    robots_content = r.text[:2000]
                    # Simple check if URL path is disallowed
                    path = parsed.path or "/"
                    if f"Disallow: {path}" in r.text or "Disallow: /" in r.text:
                        robots_status = "disallow"
                    else:
                        robots_status = "allow"
                else:
                    robots_status = "not_found"
        except Exception:
            robots_status = "error"

        # ── Meta robots ──────────────────────────────────────────────
        meta_robots = None
        meta_tag = soup.find("meta", attrs={"name": re.compile(r"robots", re.I)})
        if meta_tag:
            meta_robots = meta_tag.get("content", "")

        # ── Canonical ────────────────────────────────────────────────
        canonical_tag = soup.find("link", attrs={"rel": "canonical"})
        canonical_url = canonical_tag.get("href", "").strip() if canonical_tag else None
        canonical_is_self = False
        canonical_conflict = False

        if canonical_url:
            norm_canonical = canonical_url.rstrip("/")
            norm_url = url.rstrip("/")
            canonical_is_self = norm_canonical == norm_url
            if not canonical_is_self and canonical_url:
                canonical_conflict = True

        # ── Soft 404 check ───────────────────────────────────────────
        is_soft_404 = False
        title_tag = soup.find("title")
        if title_tag and title_tag.string:
            title_lower = title_tag.string.lower()
            if any(kw in title_lower for kw in ["404", "not found", "không tìm thấy"]):
                is_soft_404 = True

        # ── Hreflang (v2) ────────────────────────────────────────────
        hreflang_tags: list[dict] = []
        hreflang_errors: list[str] = []
        hreflang_links = soup.find_all("link", attrs={"rel": "alternate", "hreflang": True})
        for hl in hreflang_links:
            lang = hl.get("hreflang", "")
            href = hl.get("href", "")
            hreflang_tags.append({"lang": lang, "href": href})

        # Check for x-default
        if hreflang_tags:
            x_defaults = [h for h in hreflang_tags if h["lang"] == "x-default"]
            if not x_defaults:
                hreflang_errors.append("Thiếu x-default trong hreflang tags.")
            # Check self-reference
            self_ref = any(
                h["href"].rstrip("/") == url.rstrip("/")
                for h in hreflang_tags
            )
            if not self_ref:
                hreflang_errors.append("Hreflang không có self-referencing tag.")

        return CrawlabilityResult(
            robots_txt_status=robots_status,
            robots_txt_content=robots_content,
            meta_robots=meta_robots,
            canonical_url=canonical_url,
            canonical_is_self=canonical_is_self,
            canonical_conflict=canonical_conflict,
            redirect_chain=redirect_chain,
            redirect_count=len(redirect_chain),
            is_soft_404=is_soft_404,
            final_status_code=status_code,
            hreflang_tags=hreflang_tags,
            has_hreflang=len(hreflang_tags) > 0,
            hreflang_errors=hreflang_errors,
        )

    def _crawlability_issues(self, result: CrawlabilityResult) -> list[AuditIssue]:
        """Generate issues from crawlability check."""
        issues: list[AuditIssue] = []

        if result.robots_txt_status == "not_found":
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="crawlability",
                title="Thiếu file robots.txt",
                description="Website không có file robots.txt.",
                action_item="Tạo file robots.txt với directive phù hợp cho Googlebot.",
            ))
        elif result.robots_txt_status == "disallow":
            issues.append(AuditIssue(
                priority=AuditPriority.CRITICAL,
                layer="crawlability",
                title="URL bị chặn bởi robots.txt",
                description="Robots.txt đang chặn Googlebot truy cập URL này.",
                action_item="Cập nhật robots.txt để cho phép Googlebot crawl URL.",
            ))

        if result.meta_robots and "noindex" in result.meta_robots.lower():
            issues.append(AuditIssue(
                priority=AuditPriority.CRITICAL,
                layer="crawlability",
                title="Meta Robots chặn index",
                description=f"Meta robots directive: {result.meta_robots}",
                current_value=result.meta_robots,
                expected_value="index, follow",
                action_item="Xóa directive noindex nếu muốn trang được index.",
            ))

        if result.canonical_conflict:
            issues.append(AuditIssue(
                priority=AuditPriority.CRITICAL,
                layer="crawlability",
                title="Canonical tag không trỏ về chính trang",
                description=f"Canonical trỏ đến: {result.canonical_url}",
                current_value=result.canonical_url,
                expected_value="Self-referencing canonical",
                action_item="Kiểm tra và sửa canonical tag cho đúng URL trang hiện tại.",
            ))

        if not result.canonical_url:
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="crawlability",
                title="Thiếu Canonical tag",
                description="Trang không có self-referencing canonical tag.",
                action_item="Thêm <link rel='canonical'> trỏ về URL chính của trang.",
            ))

        if result.redirect_count > 1:
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="crawlability",
                title=f"Chuỗi Redirect dài ({result.redirect_count} bước)",
                description=f"Redirect chain: {' → '.join(result.redirect_chain)}",
                current_value=f"{result.redirect_count} redirects",
                expected_value="Tối đa 1 redirect",
                action_item="Rút gọn redirect chain, trỏ thẳng đến URL cuối cùng.",
            ))

        if result.is_soft_404:
            issues.append(AuditIssue(
                priority=AuditPriority.CRITICAL,
                layer="crawlability",
                title="Phát hiện Soft 404",
                description="Trang trả về status 200 nhưng nội dung giống trang 404.",
                action_item="Trả về status code 404 thực hoặc cập nhật nội dung trang.",
            ))

        return issues

    # ══════════════════════════════════════════════════════════════════
    #  LAYER 2: ON-PAGE OPTIMIZATION
    # ══════════════════════════════════════════════════════════════════

    def _check_on_page(self, soup: BeautifulSoup, keyword: str) -> OnPageResult:
        """Layer 2: Title, Meta Desc, Headings, Images."""
        # ── Title ────────────────────────────────────────────────────
        title_tag = soup.find("title")
        title = title_tag.string.strip() if title_tag and title_tag.string else None
        title_length = len(title) if title else 0
        title_has_kw = keyword.lower() in (title or "").lower() if keyword else False

        # ── Meta Description ─────────────────────────────────────────
        meta_tag = soup.find("meta", attrs={"name": re.compile(r"description", re.I)})
        meta_desc = meta_tag.get("content", "").strip() if meta_tag else None
        meta_desc_length = len(meta_desc) if meta_desc else 0
        meta_desc_has_kw = keyword.lower() in (meta_desc or "").lower() if keyword else False

        # CTA check (simplified)
        cta_words = ["tìm hiểu", "xem ngay", "khám phá", "click", "mua ngay",
                     "đăng ký", "learn more", "discover", "get started", "try"]
        meta_desc_has_cta = any(
            cta in (meta_desc or "").lower() for cta in cta_words
        )

        # ── Headings ─────────────────────────────────────────────────
        h1_tags = [h.get_text(strip=True) for h in soup.find_all("h1")]
        heading_hierarchy: list[dict] = []
        heading_has_kw = False
        for level in range(1, 7):
            for h in soup.find_all(f"h{level}"):
                text = h.get_text(strip=True)
                heading_hierarchy.append({"level": f"h{level}", "text": text})
                if keyword and keyword.lower() in text.lower():
                    heading_has_kw = True

        # ── Images ───────────────────────────────────────────────────
        images = soup.find_all("img")
        images_total = len(images)
        images_without_alt = sum(1 for img in images if not img.get("alt", "").strip())
        images_with_kw_alt = 0
        if keyword:
            images_with_kw_alt = sum(
                1 for img in images
                if keyword.lower() in img.get("alt", "").lower()
            )

        # ── Internal & Outbound Links (v2) ───────────────────────────
        all_links = soup.find_all("a", href=True)
        internal_links_count = 0
        internal_anchors: list[str] = []
        outbound_total = 0
        outbound_nofollow = 0

        page_domain = urlparse("").netloc  # Will be set from URL context
        # We don't have URL here, so use domain from any link
        for link in all_links:
            href = link.get("href", "")
            anchor = link.get_text(strip=True)
            rel = link.get("rel", [])

            if href.startswith("#") or href.startswith("javascript:"):
                continue

            parsed_href = urlparse(href)
            if not parsed_href.netloc or parsed_href.netloc == page_domain:
                internal_links_count += 1
                if anchor and anchor not in ["#", ""]:
                    internal_anchors.append(anchor[:50])
            else:
                outbound_total += 1
                if "nofollow" in rel:
                    outbound_nofollow += 1

        return OnPageResult(
            title=title,
            title_length=title_length,
            title_has_keyword=title_has_kw,
            meta_description=meta_desc,
            meta_desc_length=meta_desc_length,
            meta_desc_has_keyword=meta_desc_has_kw,
            meta_desc_has_cta=meta_desc_has_cta,
            h1_tags=h1_tags,
            h1_count=len(h1_tags),
            heading_hierarchy=heading_hierarchy,
            heading_has_keyword=heading_has_kw,
            images_total=images_total,
            images_without_alt=images_without_alt,
            images_with_keyword_alt=images_with_kw_alt,
            internal_links_count=internal_links_count,
            internal_links_anchors=internal_anchors[:20],
            outbound_links_count=outbound_total,
            outbound_nofollow_count=outbound_nofollow,
            outbound_dofollow_count=outbound_total - outbound_nofollow,
        )


    def _on_page_issues(
        self, result: OnPageResult, keyword: str
    ) -> list[AuditIssue]:
        """Generate issues from on-page analysis."""
        issues: list[AuditIssue] = []

        # Title checks
        if not result.title:
            issues.append(AuditIssue(
                priority=AuditPriority.CRITICAL,
                layer="on_page",
                title="Thiếu thẻ Title",
                description="Trang không có thẻ <title>.",
                action_item="Thêm thẻ <title> chứa từ khóa chính, 50-60 ký tự.",
            ))
        else:
            if result.title_length < 30:
                issues.append(AuditIssue(
                    priority=AuditPriority.WARNING,
                    layer="on_page",
                    title="Title quá ngắn",
                    description=f"Title hiện tại: {result.title_length} ký tự.",
                    current_value=f"{result.title_length} ký tự",
                    expected_value="50-60 ký tự",
                    action_item="Mở rộng title, thêm power words và từ khóa phụ.",
                ))
            elif result.title_length > 60:
                issues.append(AuditIssue(
                    priority=AuditPriority.WARNING,
                    layer="on_page",
                    title="Title quá dài",
                    description=f"Title hiện tại: {result.title_length} ký tự, sẽ bị cắt trên SERP.",
                    current_value=f"{result.title_length} ký tự",
                    expected_value="50-60 ký tự",
                    action_item="Rút gọn title xuống dưới 60 ký tự.",
                ))

            if keyword and not result.title_has_keyword:
                issues.append(AuditIssue(
                    priority=AuditPriority.WARNING,
                    layer="on_page",
                    title="Title không chứa từ khóa chính",
                    description=f"Từ khóa '{keyword}' không có trong title.",
                    current_value=result.title,
                    expected_value=f"Title chứa '{keyword}'",
                    action_item="Đưa từ khóa chính vào đầu title.",
                ))

        # Meta Description checks
        if not result.meta_description:
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="on_page",
                title="Thiếu Meta Description",
                description="Trang không có meta description.",
                action_item="Thêm meta description 150-160 ký tự, có CTA và từ khóa.",
            ))
        else:
            if result.meta_desc_length < 120:
                issues.append(AuditIssue(
                    priority=AuditPriority.OPPORTUNITY,
                    layer="on_page",
                    title="Meta Description quá ngắn",
                    description=f"Meta description hiện tại: {result.meta_desc_length} ký tự.",
                    current_value=f"{result.meta_desc_length} ký tự",
                    expected_value="150-160 ký tự",
                    action_item="Mở rộng meta description, thêm CTA hấp dẫn.",
                ))
            elif result.meta_desc_length > 160:
                issues.append(AuditIssue(
                    priority=AuditPriority.OPPORTUNITY,
                    layer="on_page",
                    title="Meta Description quá dài",
                    description=f"Meta description: {result.meta_desc_length} ký tự, sẽ bị cắt.",
                    current_value=f"{result.meta_desc_length} ký tự",
                    expected_value="150-160 ký tự",
                    action_item="Rút gọn meta description xuống dưới 160 ký tự.",
                ))

        # H1 checks
        if result.h1_count == 0:
            issues.append(AuditIssue(
                priority=AuditPriority.CRITICAL,
                layer="on_page",
                title="Thiếu thẻ H1",
                description="Trang không có thẻ H1.",
                action_item="Thêm đúng 1 thẻ H1 chứa từ khóa chính.",
            ))
        elif result.h1_count > 1:
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="on_page",
                title=f"Nhiều thẻ H1 ({result.h1_count})",
                description=f"Trang có {result.h1_count} thẻ H1: {', '.join(result.h1_tags[:3])}",
                current_value=f"{result.h1_count} H1 tags",
                expected_value="Đúng 1 H1 tag",
                action_item="Giữ lại 1 H1 duy nhất, chuyển các H1 còn lại thành H2.",
            ))

        # Image alt checks
        if result.images_without_alt > 0:
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="on_page",
                title=f"{result.images_without_alt} hình ảnh thiếu Alt Text",
                description=f"{result.images_without_alt}/{result.images_total} hình ảnh không có alt text.",
                current_value=f"{result.images_without_alt} thiếu alt",
                expected_value="Tất cả hình ảnh có alt text mô tả",
                action_item="Thêm alt text mô tả cho tất cả hình ảnh.",
            ))

        return issues

    # ══════════════════════════════════════════════════════════════════
    #  LAYER 3: CORE WEB VITALS
    # ══════════════════════════════════════════════════════════════════

    async def _check_cwv(self, url: str) -> CoreWebVitalsResult:
        """Layer 3: Call Google PageSpeed Insights API."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as client:
                params = {
                    "url": url,
                    "strategy": "mobile",
                    "category": "performance",
                }
                resp = await client.get(PSI_API_URL, params=params)
                if resp.status_code != 200:
                    logger.warning("PSI API returned %d for %s", resp.status_code, url)
                    return CoreWebVitalsResult()

                data = resp.json()

            # Extract Lab Data
            lighthouse = data.get("lighthouseResult", {})
            audits = lighthouse.get("audits", {})
            categories = lighthouse.get("categories", {})

            perf_score = None
            perf_cat = categories.get("performance", {})
            if perf_cat.get("score") is not None:
                perf_score = int(perf_cat["score"] * 100)

            # LCP
            lcp_audit = audits.get("largest-contentful-paint", {})
            lcp_val = lcp_audit.get("numericValue")
            lcp_seconds = round(lcp_val / 1000, 2) if lcp_val else None
            lcp_status = "unknown"
            if lcp_seconds is not None:
                lcp_status = "good" if lcp_seconds < 2.5 else ("needs_improvement" if lcp_seconds < 4.0 else "poor")

            # CLS
            cls_audit = audits.get("cumulative-layout-shift", {})
            cls_val = cls_audit.get("numericValue")
            cls_score = round(cls_val, 3) if cls_val is not None else None
            cls_status = "unknown"
            if cls_score is not None:
                cls_status = "good" if cls_score < 0.1 else ("needs_improvement" if cls_score < 0.25 else "poor")

            # INP (may not always be available — use TBT as proxy)
            inp_val = None
            inp_status = "unknown"
            # Try field data first
            field = data.get("loadingExperience", {}).get("metrics", {})
            inp_field = field.get("INTERACTION_TO_NEXT_PAINT", {})
            if inp_field.get("percentile"):
                inp_val = float(inp_field["percentile"])
                inp_status = "good" if inp_val < 200 else ("needs_improvement" if inp_val < 500 else "poor")

            return CoreWebVitalsResult(
                lcp_seconds=lcp_seconds,
                lcp_status=lcp_status,
                cls_score=cls_score,
                cls_status=cls_status,
                inp_ms=inp_val,
                inp_status=inp_status,
                performance_score=perf_score,
                is_mobile_friendly=perf_score is not None and perf_score >= 50,
            )

        except Exception as exc:
            logger.error("CWV check failed for %s: %s", url, exc)
            return CoreWebVitalsResult()

    def _cwv_issues(self, result: CoreWebVitalsResult) -> list[AuditIssue]:
        """Generate issues from CWV checks."""
        issues: list[AuditIssue] = []

        if result.lcp_status == "poor":
            issues.append(AuditIssue(
                priority=AuditPriority.CRITICAL,
                layer="cwv",
                title=f"LCP quá chậm: {result.lcp_seconds}s",
                description="Largest Contentful Paint vượt ngưỡng 4.0s.",
                current_value=f"{result.lcp_seconds}s",
                expected_value="< 2.5s",
                action_item="Tối ưu hình ảnh, lazy load, giảm CSS/JS blocking.",
            ))
        elif result.lcp_status == "needs_improvement":
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="cwv",
                title=f"LCP cần cải thiện: {result.lcp_seconds}s",
                description="LCP nằm trong khoảng 2.5–4.0s.",
                current_value=f"{result.lcp_seconds}s",
                expected_value="< 2.5s",
                action_item="Tối ưu server response time, preload LCP element.",
            ))

        if result.cls_status == "poor":
            issues.append(AuditIssue(
                priority=AuditPriority.CRITICAL,
                layer="cwv",
                title=f"CLS quá cao: {result.cls_score}",
                description="Cumulative Layout Shift vượt ngưỡng 0.25.",
                current_value=str(result.cls_score),
                expected_value="< 0.1",
                action_item="Set width/height cho images, tránh inject content động.",
            ))
        elif result.cls_status == "needs_improvement":
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="cwv",
                title=f"CLS cần cải thiện: {result.cls_score}",
                description="CLS nằm trong khoảng 0.1–0.25.",
                current_value=str(result.cls_score),
                expected_value="< 0.1",
                action_item="Kiểm tra font loading và ad elements gây layout shift.",
            ))

        if result.inp_status == "poor":
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="cwv",
                title=f"INP quá chậm: {result.inp_ms}ms",
                description="Interaction to Next Paint vượt 500ms.",
                current_value=f"{result.inp_ms}ms",
                expected_value="< 200ms",
                action_item="Tối ưu JavaScript, break long tasks, dùng web workers.",
            ))

        if result.performance_score is not None and result.performance_score < 50:
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="cwv",
                title=f"Performance Score thấp: {result.performance_score}/100",
                description="Điểm hiệu suất Lighthouse dưới 50.",
                current_value=f"{result.performance_score}/100",
                expected_value=">= 90/100",
                action_item="Xem chi tiết Lighthouse report để tối ưu từng mục.",
            ))

        return issues

    # ══════════════════════════════════════════════════════════════════
    #  LAYER 4: STRUCTURED DATA & SCHEMA
    # ══════════════════════════════════════════════════════════════════

    def _check_schema(self, soup: BeautifulSoup) -> SchemaAuditResult:
        """Layer 4: Parse JSON-LD structured data."""
        existing_schemas: list[str] = []
        schema_details: list[dict] = []
        schema_errors: list[str] = []

        jsonld_scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
        for script in jsonld_scripts:
            try:
                data = json.loads(script.string or "{}")
                if isinstance(data, list):
                    for item in data:
                        schema_type = item.get("@type", "Unknown")
                        existing_schemas.append(schema_type)
                        schema_details.append(item)
                else:
                    schema_type = data.get("@type", "Unknown")
                    existing_schemas.append(schema_type)
                    schema_details.append(data)
            except json.JSONDecodeError as e:
                schema_errors.append(f"JSON-LD parse error: {str(e)[:100]}")

        # Recommend schemas based on page content
        recommended: list[str] = []
        page_text = soup.get_text(separator=" ").lower()

        # Check for article-like content
        if soup.find("article") or len(page_text) > 500:
            if "Article" not in existing_schemas and "BlogPosting" not in existing_schemas:
                recommended.append("Article")

        # FAQ detection
        has_faq_content = bool(
            soup.find_all(re.compile(r"h[2-4]"), string=re.compile(r"\?"))
        )
        if has_faq_content and "FAQPage" not in existing_schemas:
            recommended.append("FAQPage")

        # Breadcrumb
        if "BreadcrumbList" not in existing_schemas:
            breadcrumb_nav = soup.find("nav", attrs={"aria-label": re.compile(r"breadcrumb", re.I)})
            # Also check for breadcrumb-looking elements
            breadcrumb_class = soup.find(class_=re.compile(r"breadcrumb", re.I))
            if breadcrumb_nav or breadcrumb_class:
                recommended.append("BreadcrumbList")

        # Product detection
        price_patterns = soup.find_all(string=re.compile(r"(?:\$|€|£|₫|VND|đ)\s*[\d.,]+"))
        if price_patterns and "Product" not in existing_schemas:
            recommended.append("Product")

        return SchemaAuditResult(
            existing_schemas=existing_schemas,
            schema_details=schema_details,
            recommended_schemas=recommended,
            schema_errors=schema_errors,
        )

    def _schema_issues(self, result: SchemaAuditResult) -> list[AuditIssue]:
        """Generate issues from schema analysis."""
        issues: list[AuditIssue] = []

        if not result.existing_schemas:
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="schema",
                title="Thiếu Schema Markup (JSON-LD)",
                description="Trang không có structured data nào.",
                action_item="Thêm JSON-LD schema phù hợp (Article, FAQ, BreadcrumbList...).",
            ))

        for schema_type in result.recommended_schemas:
            issues.append(AuditIssue(
                priority=AuditPriority.OPPORTUNITY,
                layer="schema",
                title=f"Nên thêm Schema: {schema_type}",
                description=f"Phát hiện nội dung phù hợp cho schema {schema_type} nhưng chưa có.",
                action_item=f"Thêm JSON-LD schema type {schema_type} vào trang.",
            ))

        for error in result.schema_errors:
            issues.append(AuditIssue(
                priority=AuditPriority.WARNING,
                layer="schema",
                title="Schema JSON-LD lỗi cú pháp",
                description=error,
                action_item="Sửa lỗi JSON-LD syntax, validate tại schema.org validator.",
            ))

        return issues

    # ══════════════════════════════════════════════════════════════════
    #  SCORING & SUMMARY
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def _calculate_score(issues: list[AuditIssue]) -> int:
        """Calculate overall SEO score based on issues found."""
        score = 100
        penalty_map = {
            AuditPriority.CRITICAL: 15,
            AuditPriority.WARNING: 7,
            AuditPriority.OPPORTUNITY: 3,
            AuditPriority.PASSED: 0,
        }
        for issue in issues:
            score -= penalty_map.get(issue.priority, 0)
        return max(0, min(100, score))

    @staticmethod
    def _score_to_grade(score: int) -> str:
        if score >= 95:
            return "A+"
        elif score >= 85:
            return "A"
        elif score >= 70:
            return "B"
        elif score >= 50:
            return "C"
        elif score >= 30:
            return "D"
        return "F"

    @staticmethod
    def _generate_summary(issues: list[AuditIssue], score: int) -> list[str]:
        """Generate top 3 bullet points."""
        critical_count = sum(1 for i in issues if i.priority == AuditPriority.CRITICAL)
        warning_count = sum(1 for i in issues if i.priority == AuditPriority.WARNING)
        opp_count = sum(1 for i in issues if i.priority == AuditPriority.OPPORTUNITY)

        summary = []

        if critical_count > 0:
            summary.append(
                f"⚠️ Phát hiện {critical_count} vấn đề NGHIÊM TRỌNG cần sửa ngay lập tức."
            )
        if warning_count > 0:
            summary.append(
                f"🔶 Có {warning_count} cảnh báo nên được xử lý để cải thiện SEO."
            )
        if opp_count > 0:
            summary.append(
                f"💡 Có {opp_count} cơ hội tối ưu có thể tăng thêm điểm SEO."
            )

        if not summary:
            summary.append("✅ Trang đạt chuẩn SEO tốt, không phát hiện lỗi nghiêm trọng.")

        # Add score summary
        summary.insert(0, f"📊 Điểm SEO tổng thể: {score}/100")

        return summary[:3]


# ══════════════════════════════════════════════════════════════════════
#  Module-level convenience
# ══════════════════════════════════════════════════════════════════════

_auditor = TechnicalAuditor()


async def audit_single_url(request: URLAuditRequest) -> URLAuditResponse:
    """Module-level convenience wrapper."""
    return await _auditor.audit_url(request)
