"""
GenSeo AI — Public URL Resolver  ★  v1.0
==========================================
In a headless setup the same article is reachable under three different URLs.
For matbao.in:

  • WP REST ``link``     https://image-wp.matbao.in/<slug>/    (CMS host, not public)
  • public page          https://matbao.in/articles/<slug>     (what readers see)
  • legacy indexed URL   https://matbao.in/<slug>/             (still in GSC, now 404)

Internal Link Automation used to treat those as interchangeable strings, so
every URL comparison it made silently failed (category match, duplicate-link
guard, self-exclusion, anti-spam counting) and it proposed — and would have
injected — links pointing at 404 pages.

Everything in this module exists to collapse the three forms onto the public
one, and to refuse a target that does not actually resolve.
"""

from __future__ import annotations

import logging
from typing import Optional, Tuple
from urllib.parse import urlparse, urlunparse

import httpx

logger = logging.getLogger(__name__)

# Browser-ish UA: some edges (Cloudflare, Vercel) answer 403 to bare clients,
# which would read as "dead" and block a perfectly good target.
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)

SLUG_TOKEN = "{slug}"


def is_http_url(value: Optional[str]) -> bool:
    """True only for an absolute http(s) URL with a host.

    Guards against a keyword or a relative path being stored as a link target
    (a real bug: the Keyword Intel "Bơm Link" button used to pass a keyword).
    """
    if not value or not isinstance(value, str):
        return False
    try:
        p = urlparse(value.strip())
    except Exception:
        return False
    return p.scheme in ("http", "https") and bool(p.netloc)


def extract_slug(url: Optional[str]) -> str:
    """Last non-empty path segment, e.g. .../articles/abc-def/ → 'abc-def'."""
    if not url:
        return ""
    try:
        path = urlparse(url.strip()).path
    except Exception:
        return ""
    parts = [seg for seg in path.split("/") if seg]
    return parts[-1] if parts else ""


def normalize_url(url: Optional[str]) -> str:
    """Canonical form for *comparison only* — never store this.

    Lowercases scheme+host, drops query/fragment and the trailing slash, so
    ``https://Site.vn/a/`` and ``http://site.vn/a?utm=x`` compare equal.
    """
    if not url:
        return ""
    try:
        p = urlparse(url.strip())
    except Exception:
        return url.strip().rstrip("/").lower()
    if not p.netloc:
        return url.strip().rstrip("/").lower()
    return urlunparse((
        p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", "", "",
    ))


def build_public_url(pattern: Optional[str], slug: str) -> Optional[str]:
    """Render a workspace's public URL pattern for one slug.

    ``pattern`` looks like ``https://matbao.in/articles/{slug}``. Returns None
    when unconfigured or unusable, so callers keep the original URL instead of
    inventing one.
    """
    if not pattern or not slug or SLUG_TOKEN not in pattern:
        return None
    candidate = pattern.strip().replace(SLUG_TOKEN, slug)
    return candidate if is_http_url(candidate) else None


def to_public_url(pattern: Optional[str], url: Optional[str]) -> str:
    """Map any known form of an article URL onto the public one.

    Falls back to the input untouched when no pattern is configured — that
    keeps every plain-WordPress workspace behaving exactly as before.
    """
    if not url:
        return url or ""
    mapped = build_public_url(pattern, extract_slug(url))
    return mapped or url


def is_definitely_missing(status_code: int) -> bool:
    """Only 404/410 prove a page is gone.

    A 403, 429, 5xx or a timeout means we could not look — treating those as
    "dead" would break every site behind a bot-protecting edge, so callers
    must not refuse a target on that basis alone.
    """
    return status_code in (404, 410)


async def check_url_alive(
    url: str,
    client: Optional[httpx.AsyncClient] = None,
    timeout: float = 12.0,
) -> Tuple[bool, int]:
    """Return (alive, status_code). HEAD first, GET only if HEAD is refused.

    status_code is 0 when the request could not be completed at all (DNS,
    TLS, timeout) — that is reported as "not alive" but distinguishable from
    a real 404 by the caller's message.
    """
    if not is_http_url(url):
        return False, 0

    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient(timeout=timeout, follow_redirects=True)
    try:
        headers = {"User-Agent": _UA}
        try:
            resp = await client.head(url, headers=headers, follow_redirects=True)
            # Some servers do not implement HEAD — retry those with GET.
            if resp.status_code in (403, 405, 501):
                raise httpx.HTTPError("HEAD refused")
            return 200 <= resp.status_code < 300, resp.status_code
        except httpx.HTTPError:
            # Stream so a 2.7 MB article body is never fully downloaded.
            async with client.stream("GET", url, headers=headers, follow_redirects=True) as resp:
                return 200 <= resp.status_code < 300, resp.status_code
    except Exception as exc:
        logger.debug("URL liveness check failed for %s: %s", url, exc)
        return False, 0
    finally:
        if owns_client:
            await client.aclose()
