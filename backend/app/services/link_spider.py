"""
Custom Spider: check live status của từng backlink.
Nhẹ, không cần Selenium — chỉ HTTP HEAD/GET.
"""

from __future__ import annotations
import asyncio, logging, re
from html.parser import HTMLParser
from datetime import datetime, timezone
from typing   import Optional
import httpx

from app.models.link_building import LinkStatus, LinkType
from app.services.web_scraper import block_private_targets

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; "
        "AISEOBot/1.0; "
        "+https://aiseo.app/bot)"
    ),
}


MAX_SOURCE_PAGE_BYTES = 2 * 1024 * 1024


async def _read_capped_text(client: httpx.AsyncClient, url: str) -> str:
    """GET the page but stop reading after MAX_SOURCE_PAGE_BYTES."""
    buf = bytearray()
    async with client.stream("GET", url) as resp:
        async for chunk in resp.aiter_bytes():
            buf.extend(chunk)
            if len(buf) >= MAX_SOURCE_PAGE_BYTES:
                break
        encoding = resp.encoding or "utf-8"
    return bytes(buf[:MAX_SOURCE_PAGE_BYTES]).decode(encoding, errors="replace")


async def check_single_backlink(
    source_url:  str,
    target_url:  str,
    timeout:     int = 15,
) -> dict:
    """
    Check 1 backlink:
    1. HEAD source_url → lấy HTTP status
    2. Nếu 200 → GET full HTML → tìm target_url
    3. Parse link_type (dofollow/nofollow)
    """
    result = {
        "source_url":   source_url,
        "target_url":   target_url,
        "status":       LinkStatus.broken,
        "link_type":    LinkType.unknown,
        "http_status":  None,
        "anchor_text":  None,
        "response_ms":  None,
        "error":        None,
    }

    start = datetime.now(timezone.utc)

    try:
        async with httpx.AsyncClient(
            timeout        = timeout,
            headers        = HEADERS,
            event_hooks    = {"request": [block_private_targets]},
            follow_redirects= True,
            max_redirects  = 5,
        ) as client:

            # ── 1. HEAD check ─────────────────
            try:
                head = await client.head(source_url)
                result["http_status"] = head.status_code
            except Exception:
                head = None

            # Source page không tồn tại
            if not head or head.status_code >= 400:
                result["status"]      = LinkStatus.broken
                result["http_status"] = (
                    head.status_code if head else 0
                )
                return result

            # ── 2. GET HTML ───────────────────
            html = await _read_capped_text(client, source_url)

            ms = int(
                (datetime.now(timezone.utc) - start)
                .total_seconds() * 1000
            )
            result["response_ms"] = ms

            # ── 3. Tìm link target trong HTML ─
            link_info = _find_link_in_html(
                html, target_url
            )

            if not link_info["found"]:
                result["status"] = LinkStatus.lost
                return result

            result["anchor_text"] = link_info["anchor"]
            result["link_type"]   = link_info["link_type"]

            if link_info["link_type"] == LinkType.nofollow:
                result["status"] = LinkStatus.nofollow
            else:
                result["status"] = LinkStatus.active

            return result

    except httpx.TimeoutException:
        result["error"] = "timeout"
        return result
    except Exception as e:
        result["error"] = str(e)[:100]
        return result


class _AnchorCollector(HTMLParser):
    """Single linear pass over the page collecting (href, rel, text) per <a>.

    Replaces a lazy-DOTALL regex that rescanned to end-of-input for every
    unclosed <a> — quadratic on hostile pages, run on the API event loop.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str, str]] = []
        self._cur: list | None = None

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        if self._cur is not None:
            self._close()
        a = dict(attrs)
        self._cur = [(a.get("href") or "").strip(), (a.get("rel") or ""), []]

    def handle_data(self, data):
        if self._cur is not None and len(self._cur[2]) < 50:
            self._cur[2].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._cur is not None:
            self._close()

    def _close(self):
        href, rel, parts = self._cur
        self.links.append((href, rel, "".join(parts).strip()))
        self._cur = None


def _find_link_in_html(
    html:       str,
    target_url: str,
) -> dict:
    """
    Parse HTML tìm link trỏ tới target_url.
    Trả về: {found, anchor, link_type}
    """
    not_found = {
        "found":     False,
        "anchor":    None,
        "link_type": LinkType.unknown,
        "rel":       "",
    }
    # Normalize target
    target_clean = (target_url or "").rstrip("/").lower()
    if not target_clean:
        # An empty target used to match the first link on any page.
        return not_found
    # Xử lý cả trường hợp www vs non-www
    target_variants = {
        target_clean,
        target_clean.replace(
            "https://", "https://www."
        ),
        target_clean.replace(
            "https://www.", "https://"
        ),
    }

    parser = _AnchorCollector()
    try:
        parser.feed(html or "")
        parser.close()
    except Exception:
        pass
    if parser._cur is not None:
        parser._close()

    for href_raw, rel_raw, anchor in parser.links:
        href_clean = href_raw.lower().rstrip("/")
        if not href_clean:
            continue
        # Check nếu href match target
        if not any(
            t in href_clean or href_clean in t
            for t in target_variants
        ):
            continue

        rel = (rel_raw or "").lower()
        link_type = LinkType.dofollow

        if "nofollow" in rel:
            link_type = LinkType.nofollow
        elif "ugc" in rel:
            link_type = LinkType.ugc
        elif "sponsored" in rel:
            link_type = LinkType.sponsored

        return {
            "found":     True,
            "anchor":    anchor[:500] if anchor else None,
            "link_type": link_type,
            "rel":       rel,
        }

    return not_found


async def check_backlinks_batch(
    backlinks:      list[dict],  # [{source_url, target_url, id}]
    max_concurrent: int = 10,
) -> list[dict]:
    """Check nhiều backlinks song song."""
    sem = asyncio.Semaphore(max_concurrent)

    async def _bounded(bl: dict) -> dict:
        async with sem:
            result = await check_single_backlink(
                source_url = bl["source_url"],
                target_url = bl["target_url"],
            )
            result["id"] = bl["id"]
            return result

    tasks = [_bounded(bl) for bl in backlinks]
    return await asyncio.gather(*tasks)
