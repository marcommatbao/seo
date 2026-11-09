"""
GenSeo AI — Sitemap Crawler  ★  v2.0
=======================================
Smart sitemap crawler with auto-detection + metadata.
Supports: sitemap.xml, sitemap_index.xml, wp-sitemap.xml, robots.txt fallback.
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional

import httpx
from app.services.web_scraper import block_private_targets

logger = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(30.0, connect=10.0)
USER_AGENT = (
    "Mozilla/5.0 (compatible; GenSeoBot/2.0; +https://genseo.ai)"
)
NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

# ── Sitemap URL candidates ──────────────────────────────────────────

SITEMAP_CANDIDATES = [
    "/sitemap.xml",
    "/sitemap_index.xml",
    "/wp-sitemap.xml",
    "/post-sitemap.xml",
    "/page-sitemap.xml",
]


# ══════════════════════════════════════════════════════════════════════
#  Public API
# ══════════════════════════════════════════════════════════════════════


async def detect_and_get_urls(site_url: str) -> list[dict]:
    """
    Auto-detect sitemap format and extract all URLs with metadata.

    Try order:
      1. /sitemap.xml
      2. /sitemap_index.xml
      3. /wp-sitemap.xml
      4. Parse robots.txt → Sitemap: directive

    Returns list of dicts sorted by published_date (newest first):
    {
        "url": "https://...",
        "published_date": "2026-03-27" | None,
        "priority": 0.8 | None,
        "changefreq": "weekly" | None,
    }
    """
    base = site_url.rstrip("/")
    urls: list[dict] = []

    async with httpx.AsyncClient(
        timeout=TIMEOUT,
        headers={"User-Agent": USER_AGENT},
        event_hooks={"request": [block_private_targets]},
        follow_redirects=True,
    ) as client:

        # 1. Try standard sitemap candidates
        for path in SITEMAP_CANDIDATES:
            candidate = base + path
            try:
                resp = await client.get(candidate)
                if resp.status_code == 200 and _looks_like_xml(resp.text):
                    logger.info("📡 Found sitemap: %s", candidate)
                    urls = await _parse_sitemap_recursive(client, candidate, resp.text)
                    if urls:
                        break
            except Exception as exc:
                logger.debug("Sitemap candidate %s failed: %s", candidate, exc)

        # 2. Fallback: robots.txt
        if not urls:
            robots_sitemap = await get_sitemap_from_robots(base, client)
            if robots_sitemap:
                logger.info("📡 Found sitemap from robots.txt: %s", robots_sitemap)
                try:
                    resp = await client.get(robots_sitemap)
                    if resp.status_code == 200:
                        urls = await _parse_sitemap_recursive(
                            client, robots_sitemap, resp.text
                        )
                except Exception as exc:
                    logger.warning("Robots.txt sitemap failed: %s", exc)

    if not urls:
        logger.warning("⚠️ No URLs found for %s", site_url)
        return []

    # Sort: newest published_date first, None at end
    urls.sort(
        key=lambda u: u.get("published_date") or "0000-00-00",
        reverse=True,
    )

    logger.info("✅ Sitemap crawl: found %d URLs for %s", len(urls), site_url)
    return urls


async def get_sitemap_from_robots(
    site_url: str,
    client: httpx.AsyncClient | None = None,
) -> str | None:
    """Parse robots.txt to find Sitemap: directive."""
    robots_url = f"{site_url.rstrip('/')}/robots.txt"
    close_client = False

    if client is None:
        client = httpx.AsyncClient(
            timeout=TIMEOUT, headers={"User-Agent": USER_AGENT},
            event_hooks={"request": [block_private_targets]},
        )
        close_client = True

    try:
        resp = await client.get(robots_url)
        if resp.status_code != 200:
            return None

        for line in resp.text.splitlines():
            line = line.strip()
            if line.lower().startswith("sitemap:"):
                sitemap_url = line.split(":", 1)[1].strip()
                if sitemap_url.startswith("http"):
                    return sitemap_url
    except Exception as exc:
        logger.debug("robots.txt parse failed: %s", exc)
    finally:
        if close_client:
            await client.aclose()

    return None


async def get_all_urls_from_sitemap(
    site_url: str, _is_index: bool = False
) -> list[str]:
    """Legacy wrapper — returns flat URL list for backward compat."""
    results = await detect_and_get_urls(site_url)
    return [r["url"] for r in results]


# ══════════════════════════════════════════════════════════════════════
#  Internal helpers
# ══════════════════════════════════════════════════════════════════════


def _looks_like_xml(text: str) -> bool:
    """Quick check if response looks like XML/sitemap."""
    stripped = text.strip()[:200]
    return "<?xml" in stripped or "<urlset" in stripped or "<sitemapindex" in stripped


async def _parse_sitemap_recursive(
    client: httpx.AsyncClient,
    sitemap_url: str,
    xml_text: str,
    depth: int = 0,
) -> list[dict]:
    """
    Parse sitemap XML recursively.
    Handles both sitemap index (nested sitemaps) and regular sitemaps.
    Max recursion depth: 3.
    """
    if depth > 3:
        logger.warning("⚠️ Max sitemap recursion depth reached: %s", sitemap_url)
        return []

    urls: list[dict] = []

    try:
        # Clean BOM / encoding issues
        clean_text = xml_text.lstrip("\ufeff").strip()
        root = ET.fromstring(clean_text)
    except ET.ParseError as exc:
        logger.warning("❌ XML parse error for %s: %s", sitemap_url, exc)
        return []

    # Detect namespace from root tag
    ns = _detect_namespace(root)

    # ── Sitemap Index ────────────────────────────────────────────
    sitemaps = root.findall(f"{ns}sitemap")
    if sitemaps:
        for sm_elem in sitemaps:
            loc_elem = sm_elem.find(f"{ns}loc")
            if loc_elem is None or not loc_elem.text:
                continue

            child_url = loc_elem.text.strip()
            try:
                resp = await client.get(child_url)
                if resp.status_code == 200:
                    child_urls = await _parse_sitemap_recursive(
                        client, child_url, resp.text, depth + 1
                    )
                    urls.extend(child_urls)
            except Exception as exc:
                logger.debug("Child sitemap %s failed: %s", child_url, exc)

        return urls

    # ── Regular sitemap ──────────────────────────────────────────
    url_elements = root.findall(f"{ns}url")
    for url_elem in url_elements:
        loc = url_elem.find(f"{ns}loc")
        if loc is None or not loc.text:
            continue

        entry: dict = {"url": loc.text.strip()}

        # Extract <lastmod>
        lastmod = url_elem.find(f"{ns}lastmod")
        if lastmod is not None and lastmod.text:
            entry["published_date"] = _parse_date(lastmod.text.strip())
        else:
            entry["published_date"] = None

        # Extract <priority>
        prio = url_elem.find(f"{ns}priority")
        if prio is not None and prio.text:
            try:
                entry["priority"] = float(prio.text.strip())
            except ValueError:
                entry["priority"] = None
        else:
            entry["priority"] = None

        # Extract <changefreq>
        freq = url_elem.find(f"{ns}changefreq")
        if freq is not None and freq.text:
            entry["changefreq"] = freq.text.strip()
        else:
            entry["changefreq"] = None

        urls.append(entry)

    return urls


def _detect_namespace(root: ET.Element) -> str:
    """Extract namespace prefix from root element tag."""
    tag = root.tag
    match = re.match(r"\{(.+?)\}", tag)
    if match:
        return f"{{{match.group(1)}}}"
    return ""


def _parse_date(date_str: str) -> str | None:
    """Parse various date formats from sitemap to YYYY-MM-DD string."""
    # Try ISO formats
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d",
    ):
        try:
            dt = datetime.strptime(date_str[:len(fmt) + 5], fmt)
            return dt.strftime("%Y-%m-%d")
        except (ValueError, IndexError):
            continue

    # Fallback: try to extract YYYY-MM-DD pattern
    match = re.search(r"(\d{4}-\d{2}-\d{2})", date_str)
    if match:
        return match.group(1)

    return None
