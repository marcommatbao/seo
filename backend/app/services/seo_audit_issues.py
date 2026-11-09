"""
GenSeo AI — SEO Audit Issue Detector  ★  Module 1C
====================================================
Comprehensive issue detection system covering:
  - On-page SEO (title, meta, headings, content, schema, images)
  - Technical SEO (HTTP status, HTTPS, robots, page size)
  - Speed (LCP, CLS, TTFB, mobile score)
  - Links (broken, internal, orphan pages)

Each issue includes Vietnamese fix guides and impact descriptions.
Supports duplicate detection across pages (duplicate titles, etc.).
"""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)


class IssueDetector:
    """
    Detects and classifies all SEO issues from per-page crawl results.
    Returns structured issue objects ready for DB storage and UI display.
    """

    # ══════════════════════════════════════════════════════════════
    #  MASTER ISSUE DEFINITIONS
    # ══════════════════════════════════════════════════════════════

    ISSUE_DEFINITIONS = {

        # ── ON-PAGE ISSUES ───────────────────────────────────────

        "missing_title": {
            "category": "onpage",
            "severity": "critical",
            "title":    "Thiếu Title Tag",
            "desc":     "Trang không có <title> tag. Google không biết đặt tên trang này.",
            "fix":      "Thêm <title> tag trong <head>. Độ dài lý tưởng: 50-60 ký tự. "
                        "Bắt đầu bằng keyword chính.",
            "impact":   "Mất hoàn toàn khả năng rank cho keyword target.",
        },
        "title_too_long": {
            "category": "onpage",
            "severity": "high",
            "title":    "Title quá dài",
            "desc":     "Title dài hơn 60 ký tự — Google sẽ cắt bớt trên SERP.",
            "fix":      "Rút ngắn title xuống 50-60 ký tự. Đặt keyword quan trọng lên đầu.",
            "impact":   "CTR giảm vì title bị cắt, users không thấy đầy đủ ý nghĩa.",
        },
        "title_too_short": {
            "category": "onpage",
            "severity": "medium",
            "title":    "Title quá ngắn",
            "desc":     "Title ít hơn 30 ký tự — không khai thác hết không gian SERP.",
            "fix":      "Mở rộng title thêm keyword phụ hoặc brand name. "
                        "VD: 'Hosting giá rẻ - Tốc độ cao | Mạt Bảo'",
            "impact":   "Bỏ phí cơ hội rank thêm keywords phụ.",
        },
        "duplicate_title": {
            "category": "onpage",
            "severity": "high",
            "title":    "Title bị trùng lặp",
            "desc":     "Nhiều trang đang dùng cùng 1 title — gây confusion cho Google.",
            "fix":      "Mỗi trang phải có title độc nhất. Thêm keyword đặc trưng của trang đó. "
                        "Kiểm tra Yoast/RankMath SEO settings.",
            "impact":   "Cannibalization — các trang tự đấu nhau trên SERP.",
        },
        "missing_meta_description": {
            "category": "onpage",
            "severity": "high",
            "title":    "Thiếu Meta Description",
            "desc":     "Không có meta description — Google tự chọn đoạn text bất kỳ hiển thị trên SERP.",
            "fix":      "Thêm meta description 140-160 ký tự. Bao gồm: keyword chính + "
                        "benefit + CTA (Xem ngay, Đăng ký ngay...).",
            "impact":   "CTR thấp hơn 5-10% so với trang có meta description tốt.",
        },
        "meta_description_too_long": {
            "category": "onpage",
            "severity": "medium",
            "title":    "Meta Description quá dài",
            "desc":     "Dài hơn 160 ký tự — Google cắt bớt phần cuối.",
            "fix":      "Rút gọn xuống 140-160 ký tự. Đảm bảo CTA nằm trong 160 ký tự đầu.",
            "impact":   "CTA bị cắt → CTR giảm.",
        },
        "meta_description_too_short": {
            "category": "onpage",
            "severity": "low",
            "title":    "Meta Description quá ngắn",
            "desc":     "Ít hơn 80 ký tự — chưa khai thác hết SERP snippet.",
            "fix":      "Mở rộng meta description lên 140-160 ký tự. Thêm CTA hấp dẫn.",
            "impact":   "Bỏ phí cơ hội thu hút clicks từ SERP.",
        },
        "missing_h1": {
            "category": "onpage",
            "severity": "critical",
            "title":    "Thiếu H1 Tag",
            "desc":     "Trang không có <h1>. H1 là tín hiệu quan trọng nhất cho Google hiểu chủ đề trang.",
            "fix":      "Thêm đúng 1 thẻ <h1> chứa keyword chính. H1 nên khác title nhưng cùng chủ đề.",
            "impact":   "Giảm 15-20% khả năng rank cho keyword chính.",
        },
        "multiple_h1": {
            "category": "onpage",
            "severity": "medium",
            "title":    "Nhiều hơn 1 H1 Tag",
            "desc":     "Có nhiều <h1> — Google không biết đâu là heading chính.",
            "fix":      "Giữ đúng 1 <h1>. Chuyển các <h1> phụ thành <h2>.",
            "impact":   "Dilute keyword signal, giảm relevance.",
        },
        "no_h2_headings": {
            "category": "onpage",
            "severity": "low",
            "title":    "Không có H2 Headings",
            "desc":     "Trang không có <h2> tag — nội dung thiếu cấu trúc.",
            "fix":      "Thêm 2-5 thẻ <h2> để chia nội dung thành sections. "
                        "Đưa keyword phụ vào H2.",
            "impact":   "Khó rank cho long-tail keywords, UX kém.",
        },
        "missing_canonical": {
            "category": "onpage",
            "severity": "medium",
            "title":    "Thiếu Canonical Tag",
            "desc":     "Không có canonical — Google có thể index phiên bản duplicate.",
            "fix":      "Thêm <link rel='canonical' href='URL'> trỏ về URL chính thức. "
                        "Dùng Yoast SEO hoặc RankMath.",
            "impact":   "Duplicate content — phân tán ranking signals.",
        },
        "missing_schema": {
            "category": "onpage",
            "severity": "low",
            "title":    "Thiếu Schema Markup",
            "desc":     "Không có JSON-LD schema — bỏ lỡ rich snippets trên SERP.",
            "fix":      "Thêm Schema phù hợp: Article (blog), Product (dịch vụ), "
                        "FAQPage (trang FAQ), BreadcrumbList (tất cả trang).",
            "impact":   "Bỏ lỡ featured snippet, sao đánh giá, FAQ trên SERP.",
        },
        "thin_content": {
            "category": "onpage",
            "severity": "high",
            "title":    "Nội dung quá mỏng (< 300 từ)",
            "desc":     "Trang có ít hơn 300 từ — Google coi là low-quality content.",
            "fix":      "Mở rộng nội dung lên tối thiểu 800 từ. Thêm: FAQ, examples, "
                        "data tables, hình ảnh có alt text.",
            "impact":   "Không rank được từ khóa cạnh tranh.",
        },
        "missing_alt_text": {
            "category": "onpage",
            "severity": "medium",
            "title":    "Ảnh thiếu Alt Text",
            "desc":     "Có ảnh không có alt text — Google không hiểu nội dung ảnh.",
            "fix":      "Thêm alt text mô tả nội dung ảnh và có keyword tự nhiên. "
                        "VD: alt='Hosting giá rẻ tại Việt Nam'",
            "impact":   "Mất traffic từ Google Image Search.",
        },
        "missing_og_tags": {
            "category": "onpage",
            "severity": "low",
            "title":    "Thiếu Open Graph Tags",
            "desc":     "Không có og:title, og:description — ảnh hưởng khi share lên Facebook/Zalo.",
            "fix":      "Thêm og:title, og:description, og:image vào <head>. "
                        "Dùng Yoast/RankMath để tự động generate.",
            "impact":   "Link share trên mạng xã hội hiển thị xấu.",
        },

        # ── TECHNICAL ISSUES ─────────────────────────────────────

        "page_not_found": {
            "category": "technical",
            "severity": "critical",
            "title":    "Trang 404 Not Found",
            "desc":     "URL trả về 404 — Google sẽ deindex trang này.",
            "fix":      "Restore trang hoặc redirect 301 về URL mới nhất. "
                        "Submit lại lên GSC sau khi sửa.",
            "impact":   "Mất hoàn toàn traffic và rankings.",
        },
        "server_error": {
            "category": "technical",
            "severity": "critical",
            "title":    "Server Error (5xx)",
            "desc":     "Server trả về lỗi 5xx — Google không thể crawl trang.",
            "fix":      "Kiểm tra server logs. Liên hệ hosting support. "
                        "Phổ biến: timeout, PHP memory limit, database connection.",
            "impact":   "Google ngừng crawl → mất index dần.",
        },
        "redirect_detected": {
            "category": "technical",
            "severity": "medium",
            "title":    "Trang bị Redirect (301/302)",
            "desc":     "URL redirect sang trang khác — nên update link gốc.",
            "fix":      "Thay thế tất cả internal links trỏ về URL gốc → URL đích redirect. "
                        "Giúp tiết kiệm crawl budget.",
            "impact":   "Mất 1 hop crawl, chậm index nhẹ.",
        },
        "no_https": {
            "category": "technical",
            "severity": "critical",
            "title":    "Không có HTTPS",
            "desc":     "Trang dùng HTTP thay vì HTTPS — Google đánh dấu 'Not Secure'.",
            "fix":      "Cài SSL certificate. Tại hosting control panel → SSL/TLS. "
                        "Redirect HTTP → HTTPS toàn site.",
            "impact":   "Google penalize + user bounce rate tăng.",
        },
        "noindex_detected": {
            "category": "technical",
            "severity": "critical",
            "title":    "Trang bị Noindex",
            "desc":     "Meta robots có 'noindex' — Google sẽ không index trang này.",
            "fix":      "Nếu cố ý → OK (trang admin, thank-you). "
                        "Nếu nhầm → xóa noindex trong Yoast/RankMath settings.",
            "impact":   "Trang không bao giờ xuất hiện trên Google.",
        },
        "page_too_large": {
            "category": "technical",
            "severity": "medium",
            "title":    "Trang quá nặng (> 500 KB)",
            "desc":     "Kích thước HTML > 500KB — ảnh hưởng tốc độ tải.",
            "fix":      "Minify HTML/CSS/JS. Lazy load images. Xóa unused scripts. "
                        "Compress images sang WebP.",
            "impact":   "LCP tăng → Core Web Vitals kém.",
        },
        "missing_hreflang": {
            "category": "technical",
            "severity": "low",
            "title":    "Thiếu Hreflang Tag",
            "desc":     "Nên có hreflang='vi' để xác nhận target thị trường Việt Nam.",
            "fix":      "Thêm <link rel='alternate' hreflang='vi' href='URL'> vào <head>. "
                        "Nếu có bản EN, thêm cả hreflang='en'.",
            "impact":   "Google có thể show sai phiên bản ngôn ngữ.",
        },
        "blocked_by_robots": {
            "category": "technical",
            "severity": "critical",
            "title":    "Bị chặn bởi robots.txt",
            "desc":     "URL bị chặn trong robots.txt — Google không crawl được.",
            "fix":      "Kiểm tra robots.txt. Xóa directive Disallow cho URL này nếu cần index.",
            "impact":   "Trang hoàn toàn ẩn khỏi Google.",
        },

        # ── SPEED ISSUES ─────────────────────────────────────────

        "slow_lcp": {
            "category": "speed",
            "severity": "critical",
            "title":    "LCP quá chậm (> 4s)",
            "desc":     "Largest Contentful Paint > 4s — Core Web Vitals FAIL.",
            "fix":      "Optimize: hero image (WebP, srcset), server response time (TTFB < 800ms), "
                        "remove render-blocking CSS/JS. Dùng CDN.",
            "impact":   "Google giảm ranking trực tiếp cho mobile search.",
        },
        "poor_lcp": {
            "category": "speed",
            "severity": "high",
            "title":    "LCP cần cải thiện (2.5-4s)",
            "desc":     "LCP nằm trong khoảng 2.5-4s — Core Web Vitals 'Needs Improvement'.",
            "fix":      "Preload hero image. Dùng CDN. Enable GZIP/Brotli compression. "
                        "Lazy load below-the-fold images.",
            "impact":   "Ranking bị ảnh hưởng nhẹ, nhưng thua đối thủ có LCP tốt.",
        },
        "high_cls": {
            "category": "speed",
            "severity": "high",
            "title":    "CLS cao (Layout Shift > 0.1)",
            "desc":     "Cumulative Layout Shift > 0.1 — trang bị dịch chuyển khi load.",
            "fix":      "Set width/height cho img và ads. Tránh inject content phía trên fold. "
                        "Dùng font-display: swap cho web fonts.",
            "impact":   "UX kém + Core Web Vitals FAIL.",
        },
        "slow_ttfb": {
            "category": "speed",
            "severity": "high",
            "title":    "TTFB chậm (> 800ms)",
            "desc":     "Time to First Byte > 800ms — server phản hồi chậm.",
            "fix":      "Enable caching (Redis/Memcached). Upgrade hosting plan. "
                        "Dùng CDN Cloudflare. Optimize database queries.",
            "impact":   "Ảnh hưởng toàn bộ speed metrics.",
        },
        "low_mobile_score": {
            "category": "speed",
            "severity": "high",
            "title":    "Mobile Speed Score thấp (< 50)",
            "desc":     "PageSpeed Insights mobile score < 50 — trải nghiệm mobile kém.",
            "fix":      "Optimize images cho mobile. Reduce JavaScript payload. "
                        "Enable text compression. Minimize main-thread work.",
            "impact":   "70%+ traffic VN từ mobile — ảnh hưởng rất lớn.",
        },
        "low_desktop_score": {
            "category": "speed",
            "severity": "medium",
            "title":    "Desktop Speed Score thấp (< 50)",
            "desc":     "PageSpeed desktop score < 50 — trang chậm trên desktop.",
            "fix":      "Review Lighthouse report: reduce unused JS, optimize images, "
                        "enable browser caching.",
            "impact":   "UX kém cho desktop users, bounce rate cao.",
        },

        # ── LINK ISSUES ──────────────────────────────────────────

        "broken_links": {
            "category": "links",
            "severity": "high",
            "title":    "Có Broken Links (404)",
            "desc":     "Trang có link trỏ về URL không tồn tại.",
            "fix":      "Cập nhật hoặc xóa các link bị hỏng. Dùng Redirect 301 nếu URL đã đổi. "
                        "Kiểm tra bằng Screaming Frog hoặc công cụ audit.",
            "impact":   "Crawl budget lãng phí + UX kém + mất link juice.",
        },
        "no_internal_links": {
            "category": "links",
            "severity": "medium",
            "title":    "Không có Internal Links (Orphan Page)",
            "desc":     "Trang này là 'orphan page' — Google khó tìm thấy và crawl.",
            "fix":      "Thêm ít nhất 3-5 internal links từ các trang có traffic cao "
                        "trỏ về trang này. Dùng sidebar hoặc related posts.",
            "impact":   "Trang không được crawl thường xuyên, khó index.",
        },
        "few_internal_links": {
            "category": "links",
            "severity": "low",
            "title":    "Ít Internal Links (< 3)",
            "desc":     "Ít hơn 3 internal links — chưa tận dụng hết link juice.",
            "fix":      "Thêm internal links liên quan từ blog posts hoặc service pages. "
                        "Target anchor text chứa keyword.",
            "impact":   "PageRank distribution không tối ưu.",
        },
        "too_many_external_links": {
            "category": "links",
            "severity": "low",
            "title":    "Quá nhiều External Links (> 50)",
            "desc":     "Trang có quá nhiều outbound links — phân tán authority.",
            "fix":      "Giữ external links < 30. Thêm rel='nofollow' cho links không cần thiết. "
                        "Ưu tiên link đến nguồn uy tín.",
            "impact":   "Leaked PageRank, giảm authority nội bộ.",
        },
    }

    # ══════════════════════════════════════════════════════════════
    #  DETECT ALL ISSUES FOR ONE PAGE
    # ══════════════════════════════════════════════════════════════

    def detect_issues(
        self,
        page_result: dict,
        all_titles: Optional[list[str]] = None,
    ) -> list[dict]:
        """
        Run all checks for a single page.
        Returns list of issue dicts ready for DB storage.

        Args:
            page_result: Dict with all crawl data for one page.
            all_titles: List of all page titles (for duplicate detection).
        """
        issues = []
        url = page_result.get("url", "")
        title = page_result.get("title", "")
        if all_titles is None:
            all_titles = []

        # ── ON-PAGE CHECKS ───────────────────────────────────────

        # Title
        if not title:
            issues.append(self._make("missing_title", url))
        else:
            title_len = page_result.get("title_length", len(title))
            if title_len > 60:
                issues.append(self._make(
                    "title_too_long", url,
                    value=f"{title_len} ký tự: '{title[:50]}...'",
                ))
            elif title_len < 30:
                issues.append(self._make(
                    "title_too_short", url,
                    value=f"{title_len} ký tự: '{title}'",
                ))
            # Duplicate title
            if title and all_titles.count(title) > 1:
                issues.append(self._make(
                    "duplicate_title", url,
                    value=f"'{title[:60]}' — {all_titles.count(title)} trang trùng",
                ))

        # Meta description
        meta = page_result.get("meta_desc", "")
        meta_len = page_result.get("meta_desc_length", len(meta) if meta else 0)
        if not meta:
            issues.append(self._make("missing_meta_description", url))
        else:
            if meta_len > 160:
                issues.append(self._make(
                    "meta_description_too_long", url, value=f"{meta_len} ký tự",
                ))
            elif meta_len < 80:
                issues.append(self._make(
                    "meta_description_too_short", url, value=f"{meta_len} ký tự",
                ))

        # H1
        h1_count = page_result.get("h1_count", 0)
        if h1_count == 0:
            issues.append(self._make("missing_h1", url))
        elif h1_count > 1:
            issues.append(self._make(
                "multiple_h1", url, value=f"{h1_count} H1 tags",
            ))

        # H2
        h2_count = page_result.get("h2_count", 0)
        if h2_count == 0 and page_result.get("word_count", 0) > 300:
            issues.append(self._make("no_h2_headings", url))

        # Canonical
        if not page_result.get("has_canonical"):
            issues.append(self._make("missing_canonical", url))

        # Schema
        if not page_result.get("has_schema"):
            issues.append(self._make("missing_schema", url))

        # Word count
        wc = page_result.get("word_count", 0)
        if wc < 300:
            issues.append(self._make(
                "thin_content", url, value=f"Chỉ {wc} từ",
            ))

        # Images alt text
        missing_alt = page_result.get("images_missing_alt", 0)
        total_img = page_result.get("image_count", 0)
        if missing_alt > 0:
            issues.append(self._make(
                "missing_alt_text", url,
                value=f"{missing_alt}/{total_img} ảnh thiếu alt",
                desc_override=f"Có {missing_alt} ảnh (trên tổng {total_img}) không có alt text.",
            ))

        # OG tags
        if not page_result.get("has_og_tags"):
            issues.append(self._make("missing_og_tags", url))

        # ── TECHNICAL CHECKS ─────────────────────────────────────

        status = page_result.get("http_status", 200)
        if status == 404:
            issues.append(self._make("page_not_found", url, value=f"HTTP {status}"))
        elif status >= 500:
            issues.append(self._make("server_error", url, value=f"HTTP {status}"))
        elif status in (301, 302, 307, 308):
            issues.append(self._make("redirect_detected", url, value=f"HTTP {status}"))

        if not page_result.get("has_https", True):
            issues.append(self._make("no_https", url))

        robots = page_result.get("robots_content", "")
        if robots and "noindex" in robots.lower():
            issues.append(self._make(
                "noindex_detected", url, value=f"robots: {robots}",
            ))

        if page_result.get("page_size_kb", 0) > 500:
            issues.append(self._make(
                "page_too_large", url, value=f"{page_result['page_size_kb']} KB",
            ))

        # Hreflang (important for VN market)
        if not page_result.get("has_hreflang"):
            issues.append(self._make("missing_hreflang", url))

        # ── SPEED CHECKS (when PSI data available) ───────────────

        lcp = page_result.get("psi_lcp") or 0
        if lcp > 4.0:
            issues.append(self._make("slow_lcp", url, value=f"LCP: {lcp}s"))
        elif lcp > 2.5:
            issues.append(self._make("poor_lcp", url, value=f"LCP: {lcp}s"))

        cls_val = page_result.get("psi_cls") or 0
        if cls_val > 0.1:
            issues.append(self._make("high_cls", url, value=f"CLS: {cls_val}"))

        ttfb = page_result.get("psi_ttfb") or 0
        if ttfb > 800:
            issues.append(self._make("slow_ttfb", url, value=f"TTFB: {ttfb}ms"))

        mobile_score = page_result.get("psi_mobile_score")
        if mobile_score is not None and mobile_score < 50:
            issues.append(self._make(
                "low_mobile_score", url, value=f"Score: {mobile_score}/100",
            ))

        desktop_score = page_result.get("psi_desktop_score")
        if desktop_score is not None and desktop_score < 50:
            issues.append(self._make(
                "low_desktop_score", url, value=f"Score: {desktop_score}/100",
            ))

        # ── LINK CHECKS ──────────────────────────────────────────

        broken = page_result.get("broken_links_count", 0)
        if broken > 0:
            broken_urls = page_result.get("broken_links_urls", [])
            issues.append(self._make(
                "broken_links", url,
                value=f"{broken} broken links",
                desc_override=(
                    f"Trang có {broken} link bị hỏng: "
                    f"{', '.join(broken_urls[:3])}"
                    f"{'...' if len(broken_urls) > 3 else ''}"
                ),
            ))

        internal = page_result.get("internal_links_count", 0)
        if internal == 0:
            issues.append(self._make("no_internal_links", url))
        elif internal < 3:
            issues.append(self._make(
                "few_internal_links", url, value=f"Chỉ {internal} internal links",
            ))

        external = page_result.get("external_links_count", 0)
        if external > 50:
            issues.append(self._make(
                "too_many_external_links", url, value=f"{external} external links",
            ))

        return issues

    # ══════════════════════════════════════════════════════════════
    #  BATCH DETECTION (all pages at once)
    # ══════════════════════════════════════════════════════════════

    def detect_all_issues(self, page_results: list[dict]) -> list[dict]:
        """
        Run issue detection across all pages.
        Enables cross-page checks (duplicate titles, etc.).
        """
        # Collect all titles for duplicate detection
        all_titles = [r.get("title", "") for r in page_results if r.get("title")]

        all_issues = []
        for result in page_results:
            page_issues = self.detect_issues(result, all_titles=all_titles)
            all_issues.extend(page_issues)

        return all_issues

    # ══════════════════════════════════════════════════════════════
    #  SUMMARY & GROUPING
    # ══════════════════════════════════════════════════════════════

    @staticmethod
    def get_issue_summary(issues: list[dict]) -> dict:
        """
        Aggregate issues by severity and category.
        Returns structured summary for dashboard display.
        """
        summary = {
            "total": len(issues),
            "by_severity": {
                "critical": [], "high": [], "medium": [], "low": [],
            },
            "by_category": {
                "onpage": [], "technical": [], "speed": [], "links": [],
            },
            "counts": {
                "critical": 0, "high": 0, "medium": 0, "low": 0,
            },
            "category_counts": {
                "onpage": 0, "technical": 0, "speed": 0, "links": 0,
            },
        }

        for issue in issues:
            sev = issue.get("severity", "low")
            cat = issue.get("category", "onpage")

            if sev in summary["by_severity"]:
                summary["by_severity"][sev].append(issue)
                summary["counts"][sev] += 1
            if cat in summary["by_category"]:
                summary["by_category"][cat].append(issue)
                summary["category_counts"][cat] += 1

        return summary

    @staticmethod
    def group_issues_by_type(issues: list[dict]) -> list[dict]:
        """
        Group issues by issue_type for UI display.
        Returns: [{issue_type, title, severity, category, count, affected_urls, fix_guide}, ...]
        Sorted by severity (critical first), then by count (highest first).
        """
        groups: dict[str, dict] = {}
        for issue in issues:
            itype = issue.get("issue_type", "")
            if itype not in groups:
                groups[itype] = {
                    "issue_type": itype,
                    "title": issue.get("title", ""),
                    "severity": issue.get("severity", "low"),
                    "category": issue.get("category", ""),
                    "fix_guide": issue.get("fix_guide", ""),
                    "impact": issue.get("impact", ""),
                    "count": 0,
                    "affected_urls": [],
                }
            groups[itype]["count"] += 1
            url = issue.get("affected_url", "")
            if url and url not in groups[itype]["affected_urls"]:
                groups[itype]["affected_urls"].append(url)

        # Sort: critical > high > medium > low, then by count desc
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        result = sorted(
            groups.values(),
            key=lambda g: (severity_order.get(g["severity"], 9), -g["count"]),
        )
        return result

    # ══════════════════════════════════════════════════════════════
    #  HELPERS
    # ══════════════════════════════════════════════════════════════

    def _make(
        self,
        issue_type: str,
        url: str,
        value: str = "",
        desc_override: str = "",
    ) -> dict:
        """Build an issue dict from the definition registry."""
        defn = self.ISSUE_DEFINITIONS.get(issue_type, {})
        return {
            "issue_type":     issue_type,
            "category":       defn.get("category", "onpage"),
            "severity":       defn.get("severity", "low"),
            "title":          defn.get("title", issue_type),
            "description":    desc_override or defn.get("desc", ""),
            "fix_guide":      defn.get("fix", ""),
            "impact":         defn.get("impact", ""),
            "affected_url":   url,
            "affected_value": value,
            "is_fixed":       False,
        }

    @classmethod
    def get_all_issue_types(cls) -> list[dict]:
        """Return metadata for all known issue types (for admin/docs)."""
        return [
            {
                "type": k,
                "category": v["category"],
                "severity": v["severity"],
                "title": v["title"],
                "impact": v.get("impact", ""),
            }
            for k, v in cls.ISSUE_DEFINITIONS.items()
        ]
