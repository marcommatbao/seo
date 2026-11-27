"""
GenSeo AI — SEO Audit Crawler Engine  ★  Module 1B
====================================================
Multi-page site crawler that combines:
  1. Direct HTTP crawl → parse on-page SEO
  2. GSC Search Analytics → traffic data per URL
  3. Sitemap XML → discover all URLs
  4. PageSpeed Insights → Core Web Vitals (optional)

Saves results into audit_sessions / audit_page_results / audit_issues tables.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from app.models.seo_audit import AuditSession, AuditPageResult, AuditIssue


# Upper bound on bytes read per crawled page (sites are tenant-chosen).
MAX_PAGE_BYTES = 3 * 1024 * 1024

logger = logging.getLogger(__name__)


_SCORE_WEIGHTS = {"onpage": 0.35, "technical": 0.30, "speed": 0.25, "links": 0.10}


def _weighted_overall(onpage: float, technical: float, speed: Optional[float], links: float) -> float:
    """Weighted overall score. When speed data isn't available (check_speed
    off / no PSI_API_KEY / PSI call failed), redistribute its weight across
    the other components proportionally instead of assuming a fake score."""
    parts = {"onpage": onpage, "technical": technical, "speed": speed, "links": links}
    available = {k: v for k, v in parts.items() if v is not None}
    weight_sum = sum(_SCORE_WEIGHTS[k] for k in available)
    if not weight_sum:
        return 0.0
    return round(sum(v * _SCORE_WEIGHTS[k] for k, v in available.items()) / weight_sum, 1)


# SSRF guard — shared with every other real outbound fetch (content
# scoring, AIO intelligence, AI visibility) via web_scraper.py so the
# protection can't drift between the two implementations.
from app.services.web_scraper import SSRFBlockedError, block_private_targets as _block_private_targets  # noqa: E402,F401

# ── Constants ───────────────────────────────────────────────────
USER_AGENT = "Mozilla/5.0 (compatible; GenSeoBot/2.0; +https://genseo.ai)"
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
PSI_API_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"


async def _fetch_psi(client: httpx.AsyncClient, url: str) -> Optional[dict]:
    """Real PageSpeed Insights call (mobile, performance category only).
    Returns None if no PSI_API_KEY is configured or the call fails — callers
    must treat that as "speed data unavailable", never fabricate a score."""
    from app.config import get_settings

    api_key = get_settings().PSI_API_KEY
    if not api_key:
        return None
    try:
        resp = await client.get(
            PSI_API_URL,
            params={"url": url, "strategy": "mobile", "category": "performance"},
            headers={"x-goog-api-key": api_key},
            timeout=httpx.Timeout(30.0, connect=10.0),
        )
        if resp.status_code != 200:
            logger.warning("PSI call failed for %s: HTTP %s", url, resp.status_code)
            return None
        data = resp.json()
        audits = data.get("lighthouseResult", {}).get("audits", {})
        perf = data.get("lighthouseResult", {}).get("categories", {}).get("performance", {}).get("score")

        def _numeric(audit_key: str) -> Optional[float]:
            return audits.get(audit_key, {}).get("numericValue")

        lcp_ms = _numeric("largest-contentful-paint")
        ttfb_ms = _numeric("server-response-time")
        fid_ms = _numeric("max-potential-fid")
        cls = _numeric("cumulative-layout-shift")

        return {
            "psi_mobile_score": round(perf * 100) if perf is not None else None,
            "psi_lcp": round(lcp_ms / 1000, 2) if lcp_ms is not None else None,
            "psi_cls": round(cls, 3) if cls is not None else None,
            "psi_ttfb": round(ttfb_ms, 1) if ttfb_ms is not None else None,
            "psi_fid": round(fid_ms, 1) if fid_ms is not None else None,
        }
    except Exception as e:
        logger.warning("PSI call error for %s: %s", url, e)
        return None

# Issue type registry (type → metadata)
ISSUE_REGISTRY = {
    # On-page
    "missing_title":           {"cat": "onpage", "sev": "critical", "title": "Missing title tag",          "fix": "Add a <title> tag with target keyword, 50-60 characters."},
    "title_too_long":          {"cat": "onpage", "sev": "medium",   "title": "Title too long",              "fix": "Shorten title to under 60 characters to prevent SERP truncation."},
    "title_too_short":         {"cat": "onpage", "sev": "medium",   "title": "Title too short",             "fix": "Expand title to 50-60 characters with relevant keywords."},
    "missing_meta_desc":       {"cat": "onpage", "sev": "high",     "title": "Missing meta description",    "fix": "Add meta description 140-160 characters with CTA and keyword."},
    "meta_desc_too_long":      {"cat": "onpage", "sev": "low",      "title": "Meta description too long",   "fix": "Trim meta description to under 160 characters."},
    "meta_desc_too_short":     {"cat": "onpage", "sev": "low",      "title": "Meta description too short",  "fix": "Expand meta description to 140-160 characters."},
    "missing_h1":              {"cat": "onpage", "sev": "critical", "title": "Missing H1 tag",              "fix": "Add exactly one H1 tag containing the primary keyword."},
    "multiple_h1":             {"cat": "onpage", "sev": "medium",   "title": "Multiple H1 tags",            "fix": "Keep only one H1 tag and convert others to H2."},
    "thin_content":            {"cat": "onpage", "sev": "high",     "title": "Thin content (< 300 words)",  "fix": "Expand content to at least 800+ words with relevant information."},
    "missing_alt_text":        {"cat": "onpage", "sev": "medium",   "title": "Images missing alt text",     "fix": "Add descriptive alt text to all images."},
    "missing_canonical":       {"cat": "onpage", "sev": "high",     "title": "Missing canonical tag",       "fix": "Add self-referencing <link rel='canonical'> tag."},
    "missing_schema":          {"cat": "onpage", "sev": "low",      "title": "No structured data",          "fix": "Add JSON-LD schema markup (Article, FAQ, BreadcrumbList)."},
    "missing_og_tags":         {"cat": "onpage", "sev": "low",      "title": "Missing Open Graph tags",     "fix": "Add og:title, og:description, og:image for social sharing."},
    # Technical
    "redirect_loop":           {"cat": "technical", "sev": "critical", "title": "Too many redirects",         "fix": "Page is stuck in an infinite redirect loop. Check server configuration."},
    "connection_error":        {"cat": "technical", "sev": "critical", "title": "Connection Error",           "fix": "Crawler couldn't reach the page. Check if server is down or blocking bots."},
    "http_404":                {"cat": "technical", "sev": "critical", "title": "Page not found (404)",       "fix": "Restore the page or set up a 301 redirect."},
    "http_5xx":                {"cat": "technical", "sev": "critical", "title": "Server error (5xx)",         "fix": "Fix server-side error, check logs."},
    "no_https":                {"cat": "technical", "sev": "high",     "title": "Not using HTTPS",            "fix": "Install SSL certificate and redirect HTTP to HTTPS."},

    "noindex_detected":        {"cat": "technical", "sev": "high",     "title": "Noindex directive found",    "fix": "Remove noindex if this page should be indexed."},
    "large_page":              {"cat": "technical", "sev": "medium",   "title": "Page too large (> 500 KB)",  "fix": "Compress images, minify CSS/JS, enable gzip."},
    # Speed
    "slow_lcp":                {"cat": "speed", "sev": "high",   "title": "Slow LCP (> 2.5s)",           "fix": "Optimize images, preload LCP element, reduce server response time."},
    "high_cls":                {"cat": "speed", "sev": "medium", "title": "High CLS (> 0.1)",             "fix": "Set width/height on images, avoid dynamic content injection."},
    "poor_performance":        {"cat": "speed", "sev": "medium", "title": "Poor performance score",       "fix": "Review Lighthouse report: reduce JS, optimize fonts, enable caching."},
    # Links
    "broken_link":             {"cat": "links", "sev": "high",   "title": "Broken internal link(s)",      "fix": "Fix or remove broken links. Update to correct URLs."},
    "no_internal_links":       {"cat": "links", "sev": "medium", "title": "No internal links on page",    "fix": "Add internal links to related pages to improve crawlability."},
    "few_internal_links":      {"cat": "links", "sev": "low",    "title": "Too few internal links",       "fix": "Add 3+ internal links to relevant pages."},
}


class SEOAuditCrawler:
    """
    Multi-page SEO audit crawler engine.
    Fetches URLs from GSC + Sitemap, crawls each page,
    runs on-page/technical/links/speed checks,
    saves results to DB.
    """

    def __init__(
        self,
        session_id: int,
        workspace_id: int,
        site_url: str,
        crawl_limit: int = 100,
        check_speed: bool = True,
        check_links: bool = True,
        db: Session = None,
    ):
        self.session_id = session_id
        self.workspace_id = workspace_id
        self.site_url = site_url.rstrip("/")
        self.crawl_limit = crawl_limit
        self.check_speed = check_speed
        self.check_links = check_links
        self.db = db

        self._gsc_data: dict[str, dict] = {}
        self._results: list[dict] = []
        self._all_issues: list[dict] = []

    # ══════════════════════════════════════════════════════════════
    #  MAIN ENTRY POINT
    # ══════════════════════════════════════════════════════════════

    async def run(self) -> dict:
        """
        Execute full audit pipeline:
          1. Collect URLs from GSC + Sitemap
          2. Crawl pages in parallel batches (10 at a time)
          3. Optionally check PageSpeed Insights
          4. Calculate scores + detect issues
          5. Save everything to DB
        """
        start_time = time.time()

        # Update session status → running
        self._update_session(status="running", started_at=datetime.now(timezone.utc))

        try:
            # Step 1: Collect URLs
            urls = await self._collect_urls()
            total = len(urls)
            self._update_session(total_pages=total)
            logger.info("📡 Collected %d URLs for audit on %s", total, self.site_url)

            if total == 0:
                self._update_session(
                    status="completed",
                    completed_at=datetime.now(timezone.utc),
                    progress=100,
                    overall_score=0,
                )
                return {"overall_score": 0, "total_pages": 0}

            # Step 2: Crawl in batches (small + random delay = anti-spam)
            batch_size = 5  # Small batches to avoid rate limiting
            completed = 0

            async with httpx.AsyncClient(
                timeout=httpx.Timeout(20.0, connect=10.0),
                headers={"User-Agent": BROWSER_UA},
                follow_redirects=True,
                event_hooks={"request": [_block_private_targets]},
            ) as client:

                for i in range(0, len(urls), batch_size):
                    batch = urls[i:i + batch_size]

                    tasks = [self._audit_page(client, url) for url in batch]
                    batch_results = await asyncio.gather(*tasks, return_exceptions=True)

                    for result in batch_results:
                        if isinstance(result, Exception):
                            logger.warning("Page audit error: %s", result)
                            continue
                        if result:
                            self._results.append(result)

                    completed += len(batch)
                    progress = min(int(completed / total * 85), 85)
                    self._update_session(progress=progress, pages_crawled=completed)

                    # Anti-spam: random delay 1.5-3s (mimics human browsing)
                    if i + batch_size < len(urls):
                        import random
                        delay = random.uniform(1.5, 3.0)
                        await asyncio.sleep(delay)

            # Step 3: Calculate inlinks + link_health (cross-reference)
            self._calculate_inlinks_and_health()
            self._update_session(progress=90)

            # Step 4: Save all page results to DB
            for r in self._results:
                self._save_page_result(r)

            # Step 5: Calculate scores
            summary = self._calculate_scores()

            # Step 5b: Agent Readiness (AI accessibility) — site-level scan
            try:
                from app.services.agent_readiness import run_agent_readiness_audit
                ar = await run_agent_readiness_audit(self.site_url)
                self._agent_readiness_report = ar["report"]
                self._all_issues.extend(ar["issues"])
                summary["score_agent_readiness"] = ar["report"]["score"]
                summary["agent_readiness_report"] = ar["report"]
                # recount severities to include agent-readiness issues
                for iss in ar["issues"]:
                    sev = iss.get("severity", "low")
                    key = f"{sev}_count"
                    if key in summary:
                        summary[key] = summary.get(key, 0) + 1
            except Exception as ar_err:
                logger.warning("⚠️ Agent Readiness scan failed: %s", ar_err)
                self._agent_readiness_report = None

            # Step 6: Save all issues to DB
            self._save_all_issues()

            # Step 5: Finalize session
            elapsed = round(time.time() - start_time, 1)
            self._update_session(
                status="completed",
                completed_at=datetime.now(timezone.utc),
                progress=100,
                **summary,
            )

            logger.info(
                "✅ Audit completed: %s | Score: %.1f | %d pages | %d issues | %.1fs",
                self.site_url, summary["overall_score"],
                len(self._results), len(self._all_issues), elapsed,
            )
            return summary

        except Exception as e:
            logger.error("❌ Audit failed for %s: %s", self.site_url, e, exc_info=True)
            self._update_session(status="failed")
            return {"overall_score": 0, "error": str(e)}

    # ══════════════════════════════════════════════════════════════
    #  URL COLLECTION (GSC + Sitemap)
    # ══════════════════════════════════════════════════════════════

    async def _collect_urls(self) -> list[str]:
        """
        Collect URLs from two sources:
          1. GSC Search Analytics (pages with traffic data)
          2. Sitemap XML (may have pages without search traffic)
        Merge, deduplicate, sort by clicks desc, apply crawl_limit.
        """
        urls_with_data: dict[str, dict] = {}

        # Source 1: GSC pages. Users often verify a different GSC property
        # variant than the workspace site_url (e.g. site_url=https://matbao.net
        # but only sc-domain:matbao.net or https://www.matbao.net is authed),
        # so retry common variants until we get a non-empty result.
        try:
            from app.integrations.gsc_client import get_all_pages
            parsed = urlparse(self.site_url)
            host = parsed.netloc.replace("sc-domain:", "")
            root = host[4:] if host.startswith("www.") else host
            scheme = parsed.scheme or "https"
            variants = [
                self.site_url,
                f"{scheme}://{root}",
                f"{scheme}://www.{root}",
                f"sc-domain:{root}",
            ]
            # Preserve order, drop dups while keeping the workspace URL first
            seen = set()
            ordered = []
            for v in variants:
                if v not in seen:
                    seen.add(v)
                    ordered.append(v)

            for variant in ordered:
                gsc_result = await get_all_pages(variant, workspace_id=self.workspace_id)
                pages = gsc_result.get("pages", [])
                if pages:
                    logger.info("✅ GSC matched %d pages for property %s", len(pages), variant)
                    for page in pages:
                        url = page["page"]
                        urls_with_data[url] = {
                            "clicks": page.get("clicks", 0),
                            "impressions": page.get("impressions", 0),
                            "position": page.get("position", 0),
                            "ctr": page.get("ctr", 0),
                        }
                    break
            else:
                logger.warning("GSC: no variant returned pages for %s (tried %s)",
                               self.site_url, ordered)
        except Exception as e:
            logger.warning("GSC data unavailable: %s", e)

        # Source 2: Sitemap
        try:
            from app.services.sitemap_crawler import detect_and_get_urls
            sitemap_entries = await detect_and_get_urls(self.site_url)
            for entry in sitemap_entries:
                url = entry["url"]
                if url not in urls_with_data:
                    urls_with_data[url] = {
                        "clicks": 0, "impressions": 0,
                        "position": 0, "ctr": 0,
                    }
        except Exception as e:
            logger.warning("Sitemap crawl failed: %s", e)

        # Filter: only same-domain URLs
        parsed_site = urlparse(self.site_url)
        site_domain = parsed_site.netloc.replace("sc-domain:", "")
        filtered = {}
        for url, data in urls_with_data.items():
            parsed = urlparse(url)
            if site_domain in parsed.netloc:
                filtered[url] = data

        # Sort by clicks (highest first = most important pages first)
        sorted_urls = sorted(
            filtered.keys(),
            key=lambda u: filtered[u]["clicks"],
            reverse=True,
        )

        # Apply crawl limit (0 = unlimited)
        if self.crawl_limit > 0:
            sorted_urls = sorted_urls[:self.crawl_limit]

        # Store GSC data for later use
        self._gsc_data = filtered
        return sorted_urls

    # ══════════════════════════════════════════════════════════════
    #  PER-PAGE AUDIT
    # ══════════════════════════════════════════════════════════════

    async def _audit_page(self, client: httpx.AsyncClient, url: str) -> Optional[dict]:
        """
        Full audit of a single page:
          - HTTP fetch → parse HTML
          - On-page checks (title, meta, H1, content, schema, images)
          - Link checks (internal, external, broken)
          - Technical checks (status, HTTPS, robots)
        """
        try:
            # Stream the page: skip non-HTML before reading the body and stop
            # at MAX_PAGE_BYTES — a crawled site controls both.
            async with client.stream("GET", url, timeout=httpx.Timeout(15.0, connect=8.0)) as resp:
                status = resp.status_code
                content_type = resp.headers.get("content-type", "")
                # Only audit HTML pages
                if "text/html" not in content_type:
                    return None
                buf = bytearray()
                async for chunk in resp.aiter_bytes():
                    buf.extend(chunk)
                    if len(buf) >= MAX_PAGE_BYTES:
                        break
                html = bytes(buf[:MAX_PAGE_BYTES]).decode(resp.encoding or "utf-8", errors="replace")
            page_size_kb = round(len(buf) / 1024, 1)

            # HTML parsing + on-page checks are CPU-bound: keep them off the
            # API event loop so one heavy page does not stall every request.
            def _parse_and_check():
                _soup = BeautifulSoup(html, "html.parser")
                return _soup, self._check_onpage(_soup, url)

            soup, onpage = await asyncio.to_thread(_parse_and_check)

            # Link checks
            links = {}
            if self.check_links:
                links = await self._check_links(soup, url, client)

            # Merge with GSC data
            gsc = self._gsc_data.get(url, {})

            # Detect page type
            page_type = self._detect_page_type(url)

            # PageSpeed Insights (real call, only when enabled + API key configured)
            psi = {}
            if self.check_speed:
                psi = await _fetch_psi(client, url) or {}

            return {
                "url": url,
                "page_type": page_type,
                "http_status": status,
                "page_size_kb": page_size_kb,
                "has_https": url.startswith("https"),
                **onpage,
                **links,
                **psi,
                "gsc_clicks": gsc.get("clicks", 0),
                "gsc_impressions": gsc.get("impressions", 0),
                "gsc_position": gsc.get("position", 0),
                "gsc_ctr": gsc.get("ctr", 0),
            }

        except httpx.TimeoutException:
            return {
                "url": url, "page_type": "other",
                "http_status": 408, "error": "timeout",
                "page_size_kb": 0, "has_https": url.startswith("https"),
            }
        except Exception as e:
            logger.debug("Audit page error %s: %s", url, e)
            return {
                "url": url, "page_type": "other",
                "http_status": 0, "error": str(e),
                "page_size_kb": 0, "has_https": url.startswith("https"),
            }

    # ══════════════════════════════════════════════════════════════
    #  ON-PAGE CHECKS
    # ══════════════════════════════════════════════════════════════

    def _check_onpage(self, soup: BeautifulSoup, url: str) -> dict:
        """Parse and check all on-page SEO elements."""

        # Title
        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""
        title_len = len(title)

        # Meta description
        meta_tag = soup.find("meta", attrs={"name": "description"})
        meta_desc = meta_tag.get("content", "").strip() if meta_tag else ""
        meta_len = len(meta_desc)

        # Headings
        h1_tags = soup.find_all("h1")
        h2_tags = soup.find_all("h2")
        h3_tags = soup.find_all("h3")

        # Canonical
        canonical_tag = soup.find("link", attrs={"rel": "canonical"})
        canonical_url = canonical_tag.get("href", "") if canonical_tag else ""

        # Schema (JSON-LD)
        schema_scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
        schema_types = []
        for tag in schema_scripts:
            try:
                data = json.loads(tag.string or "{}")
                t = data.get("@type", "")
                if t:
                    schema_types.append(t) if isinstance(t, str) else schema_types.extend(t)
            except (json.JSONDecodeError, AttributeError):
                pass

        # Open Graph
        og_title = soup.find("meta", property="og:title")

        # Robots meta
        robots_tag = soup.find("meta", attrs={"name": "robots"})
        robots_content = robots_tag.get("content", "") if robots_tag else ""

        # Images
        images = soup.find_all("img")
        no_alt = [img for img in images if not img.get("alt", "").strip()]

        # Word count
        body = soup.find("body")
        text = body.get_text(separator=" ", strip=True) if body else ""
        word_count = len(text.split())

        # Hreflang
        hreflang = soup.find("link", attrs={"rel": "alternate", "hreflang": True})

        return {
            "title": title[:600],
            "title_length": title_len,
            "meta_desc": meta_desc[:500],
            "meta_desc_length": meta_len,
            "h1_count": len(h1_tags),
            "h1_text": h1_tags[0].get_text(strip=True)[:500] if h1_tags else "",
            "h2_count": len(h2_tags),
            "h3_count": len(h3_tags),
            "word_count": word_count,
            "has_canonical": bool(canonical_tag),
            "canonical_url": canonical_url[:500],
            "has_schema": len(schema_scripts) > 0,
            "schema_types": schema_types[:10],
            "has_og_tags": bool(og_title),
            "has_robots_meta": bool(robots_tag),
            "robots_content": robots_content[:100],
            "image_count": len(images),
            "images_missing_alt": len(no_alt),
            "has_hreflang": bool(hreflang),
        }

    # ══════════════════════════════════════════════════════════════
    #  LINK CHECKS
    # ══════════════════════════════════════════════════════════════

    async def _check_links(
        self, soup: BeautifulSoup, page_url: str, client: httpx.AsyncClient
    ) -> dict:
        """Check internal/external links and detect broken links."""
        all_links = soup.find_all("a", href=True)
        internal = []
        external = []
        broken = []

        parsed_site = urlparse(self.site_url)
        site_domain = parsed_site.netloc.replace("sc-domain:", "")

        for a in all_links:
            href = a.get("href", "").strip()
            if not href or href.startswith("#") or href.startswith("javascript:"):
                continue

            full_url = urljoin(page_url, href)
            parsed = urlparse(full_url)

            if site_domain in parsed.netloc:
                internal.append(full_url)
            else:
                external.append(full_url)

        # Check a sample of internal links for broken ones (max 15)
        links_to_check = list(set(internal))[:15]
        if links_to_check:
            check_tasks = [self._check_url_status(client, link) for link in links_to_check]
            statuses = await asyncio.gather(*check_tasks, return_exceptions=True)

            for link, status in zip(links_to_check, statuses):
                if isinstance(status, Exception):
                    broken.append(link)
                elif status in (404, 410, 500, 502, 503):
                    broken.append(link)

        return {
            "internal_links_count": len(internal),
            "internal_links_urls": list(set(internal)),
            "external_links_count": len(external),
            "broken_links_count": len(broken),
            "broken_links_urls": broken[:10],
        }

    async def _check_url_status(self, client: httpx.AsyncClient, url: str) -> int:
        """Quick HEAD request to check URL status."""
        try:
            resp = await client.head(url, timeout=httpx.Timeout(5.0))
            return resp.status_code
        except Exception:
            return 0

    # ══════════════════════════════════════════════════════════════
    #  INLINKS + LINK HEALTH (post-crawl cross-reference)
    # ══════════════════════════════════════════════════════════════

    def _calculate_inlinks_and_health(self):
        """
        After ALL pages are crawled, cross-reference outlinks to count inlinks.
        Then calculate link_health badge for each page.
        """
        # Build inlinks map: target_url → count of pages linking to it
        inlinks_map: dict[str, int] = {}
        for r in self._results:
            outlinks = r.get("internal_links_urls", [])
            source_url = r.get("url", "")
            for target_url in outlinks:
                # Normalize URL (remove trailing slash, fragments)
                normalized = target_url.split("#")[0].split("?")[0].rstrip("/")
                if normalized and normalized != source_url.rstrip("/"):
                    inlinks_map[normalized] = inlinks_map.get(normalized, 0) + 1

        # Apply inlinks + link_health to each result
        for r in self._results:
            url_normalized = r.get("url", "").split("#")[0].split("?")[0].rstrip("/")
            inlinks = inlinks_map.get(url_normalized, 0)
            r["inlinks_count"] = inlinks

            # Calculate link_health badge
            word_count = r.get("word_count", 0)
            if inlinks == 0 and word_count > 300:
                r["link_health"] = "orphan"
            elif inlinks == 0:
                r["link_health"] = "weak"
            elif inlinks < 3:
                r["link_health"] = "weak"
            elif inlinks <= 15:
                r["link_health"] = "good"
            else:
                r["link_health"] = "pillar"

        logger.info(
            "🔗 Inlinks calculated: %d pages, orphan=%d, weak=%d, good=%d, pillar=%d",
            len(self._results),
            sum(1 for r in self._results if r.get("link_health") == "orphan"),
            sum(1 for r in self._results if r.get("link_health") == "weak"),
            sum(1 for r in self._results if r.get("link_health") == "good"),
            sum(1 for r in self._results if r.get("link_health") == "pillar"),
        )

    # ══════════════════════════════════════════════════════════════
    #  SCORING ENGINE
    # ══════════════════════════════════════════════════════════════

    def _calculate_scores(self) -> dict:
        """
        Calculate aggregate scores from all page results.
        Weights: On-page 35% | Technical 30% | Speed 25% | Links 10%
        """
        if not self._results:
            return {
                "overall_score": 0, "score_onpage": 0, "score_technical": 0,
                "score_links": 0, "score_speed": 0,
                "critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0,
            }

        scores = {"onpage": [], "technical": [], "speed": [], "links": []}
        counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}

        for r in self._results:
            op = self._score_onpage(r)
            tc = self._score_technical(r)
            sp = r.get("psi_mobile_score")  # None when check_speed off / no PSI_API_KEY / call failed
            lk = self._score_links(r)

            scores["onpage"].append(op)
            scores["technical"].append(tc)
            if sp is not None:
                scores["speed"].append(sp)
            scores["links"].append(lk)

            # Detect and count issues
            issues = self._detect_issues(r)
            for issue in issues:
                sev = issue["severity"]
                if sev in counts:
                    counts[sev] += 1
                self._all_issues.append(issue)

        def avg(lst):
            return round(sum(lst) / len(lst), 1) if lst else 0

        s_onpage = avg(scores["onpage"])
        s_tech = avg(scores["technical"])
        s_speed = avg(scores["speed"]) if scores["speed"] else None
        s_links = avg(scores["links"])

        overall = _weighted_overall(s_onpage, s_tech, s_speed, s_links)

        return {
            "overall_score": overall,
            "score_onpage": s_onpage,
            "score_technical": s_tech,
            "score_links": s_links,
            "score_speed": s_speed,
            "critical_count": counts["critical"],
            "high_count": counts["high"],
            "medium_count": counts["medium"],
            "low_count": counts["low"],
        }

    def _score_onpage(self, r: dict) -> float:
        """Score on-page SEO factors for one page (0-100)."""
        score = 100.0
        if not r.get("title"):
            score -= 20
        elif r.get("title_length", 0) > 60:
            score -= 8
        elif r.get("title_length", 0) < 30:
            score -= 8

        if not r.get("meta_desc"):
            score -= 15
        elif r.get("meta_desc_length", 0) > 160:
            score -= 5

        if r.get("h1_count", 0) == 0:
            score -= 15
        elif r.get("h1_count", 0) > 1:
            score -= 8

        if not r.get("has_canonical"):
            score -= 10
        if not r.get("has_schema"):
            score -= 5
        if r.get("word_count", 0) < 300:
            score -= 10

        missing_alt = r.get("images_missing_alt", 0)
        if missing_alt > 0:
            score -= min(missing_alt * 2, 10)

        return max(score, 0)

    def _score_technical(self, r: dict) -> float:
        """Score technical SEO factors (0-100)."""
        score = 100.0
        status = r.get("http_status", 200)
        if status == 404:
            return 0
        if status >= 500:
            score -= 50
        if not r.get("has_https", True):
            score -= 30
        robots = r.get("robots_content", "")
        if "noindex" in robots.lower():
            score -= 40
        if r.get("page_size_kb", 0) > 500:
            score -= 10
        return max(score, 0)

    def _score_links(self, r: dict) -> float:
        """Score link health (0-100)."""
        score = 100.0
        broken = r.get("broken_links_count", 0)
        if broken > 0:
            score -= min(broken * 10, 50)
        internal = r.get("internal_links_count", 0)
        if internal == 0:
            score -= 20
        elif internal < 3:
            score -= 10
        return max(score, 0)

    # ══════════════════════════════════════════════════════════════
    #  ISSUE DETECTION
    # ══════════════════════════════════════════════════════════════

    def _detect_issues(self, r: dict) -> list[dict]:
        """Detect all SEO issues for a single page result."""
        issues = []
        url = r.get("url", "")
        status = r.get("http_status", 200)
        error_msg = r.get("error", "")

        def add(issue_type: str, value: str = ""):
            meta = ISSUE_REGISTRY.get(issue_type)
            if meta:
                issues.append({
                    "issue_type": issue_type,
                    "category": meta["cat"],
                    "severity": meta["sev"],
                    "title": meta["title"],
                    "fix_guide": meta["fix"],
                    "affected_url": url,
                    "affected_value": value,
                })

        # ── Technical (HTTP & Loading errors) ──
        if status == 0:
            if "redirect" in error_msg.lower() or "too many" in error_msg.lower():
                add("redirect_loop", error_msg)
            else:
                add("connection_error", error_msg)
        elif status == 404:
            add("http_404")
        elif status >= 500:
            add("http_5xx", f"HTTP {status}")

        if not r.get("has_https", True):
            add("no_https")

        robots = r.get("robots_content", "")
        if "noindex" in robots.lower():
            add("noindex_detected", robots)

        if r.get("page_size_kb", 0) > 500:
            add("large_page", f"{r['page_size_kb']} KB")

        # ── On-page (Only check if page loaded successfully) ──
        if status not in (0, 404) and status < 500:
            if not r.get("title"):
                add("missing_title")
            elif r.get("title_length", 0) > 60:
                add("title_too_long", f"{r['title_length']} chars")
            elif r.get("title_length", 0) < 30:
                add("title_too_short", f"{r['title_length']} chars")

            if not r.get("meta_desc"):
                add("missing_meta_desc")
            elif r.get("meta_desc_length", 0) > 160:
                add("meta_desc_too_long", f"{r['meta_desc_length']} chars")
            elif r.get("meta_desc_length", 0) < 80:
                add("meta_desc_too_short", f"{r['meta_desc_length']} chars")

            if r.get("h1_count", 0) == 0:
                add("missing_h1")
            elif r.get("h1_count", 0) > 1:
                add("multiple_h1", f"{r['h1_count']} H1 tags")

            if r.get("word_count", 0) < 300:
                add("thin_content", f"{r.get('word_count', 0)} words")

            missing_alt = r.get("images_missing_alt", 0)
            if missing_alt > 0:
                add("missing_alt_text", f"{missing_alt}/{r.get('image_count', 0)} images")

            if not r.get("has_canonical"):
                add("missing_canonical")

            if not r.get("has_schema"):
                add("missing_schema")

            if not r.get("has_og_tags"):
                add("missing_og_tags")

        # ── Speed (only when PSI data was actually fetched) ──
        if r.get("psi_lcp") is not None and r["psi_lcp"] > 2.5:
            add("slow_lcp", f"{r['psi_lcp']}s")
        if r.get("psi_cls") is not None and r["psi_cls"] > 0.1:
            add("high_cls", f"{r['psi_cls']}")
        if r.get("psi_mobile_score") is not None and r["psi_mobile_score"] < 50:
            add("poor_performance", f"{r['psi_mobile_score']}/100")

        # ── Links ──
        broken = r.get("broken_links_count", 0)
        if broken > 0:
            add("broken_link", f"{broken} broken links")

        if status not in (0, 404) and status < 500:
            internal = r.get("internal_links_count", 0)
            if internal == 0:
                add("no_internal_links")
            elif internal < 3:
                add("few_internal_links", f"{internal} links")

        return issues


    # ══════════════════════════════════════════════════════════════
    #  DATABASE PERSISTENCE
    # ══════════════════════════════════════════════════════════════

    def _update_session(self, **kwargs):
        """Update session fields in DB."""
        if not self.db:
            return
        try:
            session = self.db.query(AuditSession).filter(AuditSession.id == self.session_id).first()
            if session:
                for k, v in kwargs.items():
                    setattr(session, k, v)
                self.db.commit()
        except Exception as e:
            logger.error("Failed to update session: %s", e)
            self.db.rollback()

    def _save_page_result(self, r: dict):
        """Save a single page audit result to DB."""
        if not self.db:
            return
        try:
            page = AuditPageResult(
                session_id=self.session_id,
                workspace_id=self.workspace_id,
                url=r.get("url", "")[:500],
                page_type=r.get("page_type", "other"),
                http_status=r.get("http_status"),
                # On-page
                title=r.get("title", "")[:600],
                title_length=r.get("title_length"),
                meta_desc=r.get("meta_desc", ""),
                meta_desc_length=r.get("meta_desc_length"),
                h1_count=r.get("h1_count", 0),
                h1_text=r.get("h1_text", "")[:500],
                h2_count=r.get("h2_count", 0),
                h3_count=r.get("h3_count", 0),
                word_count=r.get("word_count", 0),
                has_canonical=r.get("has_canonical", False),
                canonical_url=r.get("canonical_url", "")[:500],
                has_schema=r.get("has_schema", False),
                schema_types=r.get("schema_types", []),
                has_og_tags=r.get("has_og_tags", False),
                has_robots_meta=r.get("has_robots_meta", False),
                robots_content=r.get("robots_content", "")[:100],
                # Technical
                is_mobile_friendly=r.get("is_mobile_friendly"),
                has_https=r.get("has_https", True),
                has_hreflang=r.get("has_hreflang", False),
                page_size_kb=r.get("page_size_kb"),
                # PageSpeed Insights (null when check_speed off / no PSI_API_KEY / call failed)
                psi_mobile_score=r.get("psi_mobile_score"),
                psi_lcp=r.get("psi_lcp"),
                psi_cls=r.get("psi_cls"),
                psi_ttfb=r.get("psi_ttfb"),
                psi_fid=r.get("psi_fid"),
                image_count=r.get("image_count", 0),
                images_missing_alt=r.get("images_missing_alt", 0),
                # Links
                internal_links_count=r.get("internal_links_count", 0),
                inlinks_count=r.get("inlinks_count", 0),
                external_links_count=r.get("external_links_count", 0),
                broken_links_count=r.get("broken_links_count", 0),
                broken_links_urls=r.get("broken_links_urls", []),
                link_health=r.get("link_health", "unknown"),
                # GSC Metrics
                gsc_clicks=r.get("gsc_clicks", 0),
                gsc_impressions=r.get("gsc_impressions", 0),
                gsc_position=r.get("gsc_position", 0),
                gsc_ctr=r.get("gsc_ctr", 0),
                # Scores
                page_score=self._page_overall_score(r),
                score_onpage=self._score_onpage(r),
                score_technical=self._score_technical(r),
                score_links=self._score_links(r),
            )
            self.db.add(page)
            self.db.commit()
        except Exception as e:
            logger.error("Failed to save page result: %s", e)
            self.db.rollback()

    def _save_all_issues(self):
        """Bulk save all detected issues to DB."""
        if not self.db or not self._all_issues:
            return
        try:
            for issue_data in self._all_issues:
                issue = AuditIssue(
                    session_id=self.session_id,
                    workspace_id=self.workspace_id,
                    category=issue_data["category"],
                    issue_type=issue_data["issue_type"],
                    severity=issue_data["severity"],
                    title=issue_data["title"],
                    description=issue_data.get("description"),
                    fix_guide=issue_data.get("fix_guide"),
                    affected_url=(issue_data.get("affected_url") or "")[:500],
                    affected_value=issue_data.get("affected_value", ""),
                    # ── remediation metadata (Agent Readiness; null for legacy issues) ──
                    fix_availability=issue_data.get("fix_availability"),
                    fix_owner=issue_data.get("fix_owner"),
                    fix_route=issue_data.get("fix_route"),
                    fix_mode=issue_data.get("fix_mode"),
                    next_action_cta=issue_data.get("next_action_cta"),
                    priority_tier=issue_data.get("priority_tier"),
                    why_it_matters=issue_data.get("why_it_matters"),
                    generator_key=issue_data.get("generator_key"),
                    remediation_meta=issue_data.get("remediation_meta"),
                )
                self.db.add(issue)
            self.db.commit()
            logger.info("💾 Saved %d issues to DB", len(self._all_issues))
        except Exception as e:
            logger.error("Failed to save issues: %s", e)
            self.db.rollback()

    def _page_overall_score(self, r: dict) -> float:
        """Calculate overall score for a single page."""
        op = self._score_onpage(r)
        tc = self._score_technical(r)
        sp = r.get("psi_mobile_score")
        lk = self._score_links(r)
        return _weighted_overall(op, tc, sp, lk)

    # ══════════════════════════════════════════════════════════════
    #  HELPERS
    # ══════════════════════════════════════════════════════════════

    @staticmethod
    def _detect_page_type(url: str) -> str:
        """Detect page type from URL pattern."""
        path = urlparse(url).path.lower()
        if any(p in path for p in ["/blog", "/bai-viet", "/tin-tuc", "/news", "/article"]):
            return "blog"
        if any(p in path for p in ["/dich-vu", "/service", "/solutions"]):
            return "service"
        if any(p in path for p in ["/san-pham", "/product", "/shop"]):
            return "product"
        if any(p in path for p in ["/tool", "/cong-cu", "/calculator"]):
            return "tool"
        if path in ("", "/", "/index.html"):
            return "homepage"
        if any(p in path for p in ["/lien-he", "/contact", "/about", "/gioi-thieu"]):
            return "info"
        return "other"
