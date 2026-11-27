from __future__ import annotations
import asyncio
import re
from dataclasses import dataclass, field
from typing      import Optional

import httpx
from bs4 import BeautifulSoup
from app.services.web_scraper import block_private_targets


@dataclass
class CompetitorPage:
    url:          str
    title:        str
    headings:     list[str]      = field(default_factory=list)
    word_count:   int            = 0
    meta_desc:    str            = ""
    body_preview: str            = ""   # first 1500 chars
    error:        Optional[str]  = None


_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
}

_SKIP_TAGS = {
    "script", "style", "nav", "footer",
    "header", "aside", "form", "noscript",
    "advertisement",
}


def _clean_text(soup: BeautifulSoup) -> str:
    """Trích text sạch, bỏ noise."""
    for tag in soup(list(_SKIP_TAGS)):
        tag.decompose()
    text = soup.get_text(separator=" ", strip=True)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def _extract_headings(soup: BeautifulSoup) -> list[str]:
    headings = []
    for tag in soup.find_all(["h1","h2","h3","h4"]):
        text = tag.get_text(strip=True)
        if text and len(text) < 200:
            level = tag.name.upper()
            headings.append(f"[{level}] {text}")
    return headings[:30]   # cap 30 headings


async def scrape_url(
    client: httpx.AsyncClient,
    url:    str,
) -> CompetitorPage:
    try:
        res = await client.get(
            url,
            headers=_HEADERS,
            follow_redirects=True,
            timeout=12,
        )
        res.raise_for_status()

        soup     = BeautifulSoup(
            res.text, "html.parser"
        )
        title_tag = soup.find("title")
        title     = (
            title_tag.get_text(strip=True)
            if title_tag else url
        )

        # Meta description
        meta = soup.find(
            "meta", attrs={"name": "description"}
        )
        meta_desc = (
            meta.get("content", "")
            if meta else ""
        )

        headings  = _extract_headings(soup)
        body_text = _clean_text(soup)
        word_count= len(body_text.split())

        return CompetitorPage(
            url          = url,
            title        = title[:200],
            headings     = headings,
            word_count   = word_count,
            meta_desc    = meta_desc[:300],
            body_preview = body_text[:1500],
        )

    except Exception as e:
        return CompetitorPage(
            url=url, title=url,
            error=str(e)[:200],
        )


async def scrape_competitors(
    urls: list[str],
    max_concurrent: int = 4,
) -> list[CompetitorPage]:
    """
    Scrape nhiều URL song song.
    Giới hạn concurrency để tránh bị block.
    """
    sem = asyncio.Semaphore(max_concurrent)

    async def _bounded(
        client: httpx.AsyncClient, url: str
    ) -> CompetitorPage:
        async with sem:
            return await scrape_url(client, url)

    async with httpx.AsyncClient(event_hooks={"request": [block_private_targets]}) as client:
        tasks = [
            _bounded(client, url)
            for url in urls[:8]   # max 8 URLs
        ]
        return await asyncio.gather(*tasks)
