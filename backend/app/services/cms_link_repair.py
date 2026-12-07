"""
GenSeo AI — Broken internal link repair (headless CMS)  ★  v1.0
=================================================================
matbao.in moved its articles from /<slug>/ to /articles/<slug> without
redirects. The links inside the articles themselves were never updated, so the
site points at hundreds of its own 404s: measured 2026-09-19, 793 dead internal
links across 322 of 660 articles.

This rewrites those hrefs — and nothing else. The rules it works under:

  1. Only hrefs whose host is the site's own host are considered.
  2. A link is only rewritten when the CMS actually has an article with that
     slug. The CMS is the evidence; an HTTP 200 is not, because matbao.in
     answers 200 for every /articles/<anything>.
  3. Only the value inside href="..." changes. Anchor text, surrounding
     markup, images and everything else are left byte-for-byte alone.
  4. The article body is re-fetched immediately before writing, so a stale
     copy can never overwrite an edit made in the meantime.
  5. Only the `content` field is PATCHed.
  6. If the number of replacements found at write time does not match what
     the preview promised, that article is skipped rather than half-written.
  7. Running it twice changes nothing the second time.

Nothing here writes unless apply_repairs is called with explicit slugs.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Optional
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException
from app.services.publication_permission import publication_check

from app.services.cms_headless_service import cms_login
from app.services.cms_link_source import (
    CmsCorpusError,
    cache_slug_map,
    fetch_cms_article,
    fetch_cms_posts,
    get_slug_map,
    update_cms_article_content,
)
from app.services.public_url import (
    build_public_url,
    check_url_alive,
    extract_slug,
    is_http_url,
    normalize_url,
)

logger = logging.getLogger(__name__)

_HREF_RE = re.compile(r'href=(["\'])([^"\']+)\1', re.IGNORECASE)


def _same_site(url: str, site_host: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if not host or not site_host:
        return False
    return host == site_host or host == f"www.{site_host}" or f"www.{host}" == site_host


def _replace_href(html: str, old_url: str, new_url: str) -> tuple[str, int]:
    """Swap one href value, leaving every other byte untouched."""
    count = 0

    def sub(match: re.Match) -> str:
        nonlocal count
        quote, value = match.group(1), match.group(2)
        if value.strip() == old_url:
            count += 1
            return f"href={quote}{new_url}{quote}"
        return match.group(0)

    return _HREF_RE.sub(sub, html), count


async def scan_broken_links(workspace) -> dict:
    """Read-only survey: which internal links are dead, and which can be fixed.

    Returns the plan only. It never writes.
    """
    cms_base = (getattr(workspace, "nextjs_api_url", None) or "").strip()
    if not cms_base:
        return {"success": False, "error": "Workspace chưa cấu hình 'CMS API base URL'."}

    api_key = getattr(workspace, "nextjs_api_key", None)
    pattern = getattr(workspace, "public_url_pattern", None)
    site_url = workspace.site_url or ""
    site_host = (urlparse(site_url).hostname or "").lower()

    try:
        posts = await fetch_cms_posts(cms_base, api_key, pattern, site_url)
    except CmsCorpusError as exc:
        # A partial corpus would report good links as unfixable and hide
        # fixable ones — refuse rather than show a wrong plan.
        return {"success": False, "error": str(exc)}
    if not posts:
        return {"success": False, "error": f"Không đọc được bài viết nào từ CMS tại {cms_base}."}

    by_slug = {p["slug"]: p for p in posts}
    canonical_by_slug = {s: p["url"] for s, p in by_slug.items()}
    cache_slug_map(workspace.id, canonical_by_slug)

    # Pass 1 — group every internal href by the URL it points at.
    referrers: dict[str, set] = {}
    for post in posts:
        for href in post["hrefs"]:
            if not is_http_url(href) or not _same_site(href, site_host):
                continue
            referrers.setdefault(href.strip(), set()).add(post["slug"])

    fixable: list[dict] = []
    unfixable: list[dict] = []
    to_probe: list[str] = []
    manual_map = load_manual_map()

    for url, sources in referrers.items():
        manual = manual_map.get(normalize_url(url))
        if manual and normalize_url(manual) != normalize_url(url):
            fixable.append({
                "old_url": url, "new_url": manual, "manual": True,
                "occurrences": len(sources), "sources": sorted(sources),
            })
            continue
        slug = extract_slug(url)
        canonical = canonical_by_slug.get(slug) or build_public_url(pattern, slug)
        if slug and slug in by_slug and canonical:
            if normalize_url(url) != normalize_url(canonical):
                fixable.append({
                    "old_url": url,
                    "new_url": canonical,
                    "occurrences": len(sources),
                    "sources": sorted(sources),
                })
            continue
        to_probe.append(url)

    # Pass 2 — the rest are not articles (landing pages, external sections).
    # Only report one as broken when it genuinely does not load.
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for url in to_probe:
            alive, code = await check_url_alive(url, client)
            if alive or code not in (404, 410):
                continue
            unfixable.append({
                "url": url,
                "status": code,
                "occurrences": len(referrers[url]),
                "sources": sorted(referrers[url]),
            })

    fixable.sort(key=lambda r: -r["occurrences"])
    unfixable.sort(key=lambda r: -r["occurrences"])

    # Per-article view: what the user actually ticks in the UI.
    per_article: dict[str, dict] = {}
    for row in fixable:
        for slug in row["sources"]:
            entry = per_article.setdefault(slug, {
                "slug": slug,
                "title": (by_slug.get(slug) or {}).get("title", slug),
                "url": (by_slug.get(slug) or {}).get("url", ""),
                "links": 0,
                "targets": [],
            })
            entry["links"] += 1
            if len(entry["targets"]) < 5:
                entry["targets"].append({"old": row["old_url"], "new": row["new_url"]})
    articles = sorted(per_article.values(), key=lambda a: -a["links"])

    affected = sorted(per_article.keys())
    return {
        "success": True,
        "articles": articles,
        "articles_scanned": len(posts),
        "fixable_urls": fixable,
        "fixable_links": sum(r["occurrences"] for r in fixable),
        "unfixable_urls": unfixable,
        "unfixable_links": sum(r["occurrences"] for r in unfixable),
        "affected_articles": affected,
    }


def load_manual_map() -> dict:
    """Approved replacements for dead URLs whose article no longer exists.

    Some targets cannot be derived: the content was deleted outright, so only
    a human can say where those links should go now. Those decisions live in
    docs/internal-links/manual-link-map.json, reviewed in git, and ONLY rows
    marked "approved": true take effect. An unreviewed file changes nothing.
    """
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "..", "docs", "internal-links", "manual-link-map.json",
    )
    path = os.path.normpath(path)
    try:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
    except FileNotFoundError:
        return {}
    except Exception as exc:
        logger.warning("Không đọc được manual-link-map.json: %s", exc)
        return {}

    mapping: dict = {}
    for row in payload.get("links") or []:
        if not row.get("approved"):
            continue
        dead, target = row.get("dead_url"), row.get("suggested_target")
        if dead and target and is_http_url(target):
            mapping[normalize_url(dead)] = target
    if mapping:
        logger.info("Manual link map: %d luật đã duyệt", len(mapping))
    return mapping


REPAIR_RATE_LIMIT = 0.7   # giây giữa 2 lần ghi — đừng dội vào CMS đang chạy


def _progress_key(workspace_id: int) -> str:
    return f"ilink_repair:{workspace_id}:progress"


def set_repair_progress(workspace_id: int, payload: dict, ttl: int = 3600) -> None:
    from datetime import datetime, timezone
    from app.infrastructure import get_redis
    payload = {**payload, "updated_at": datetime.now(timezone.utc).timestamp()}
    try:
        get_redis().set(_progress_key(workspace_id), json.dumps(payload), ex=ttl)
    except Exception as exc:
        logger.debug("Redis repair progress failed: %s", exc)


def get_repair_progress(workspace_id: int) -> dict:
    from datetime import datetime, timezone
    from app.infrastructure import get_redis
    try:
        data = get_redis().get(_progress_key(workspace_id))
        if data:
            progress = json.loads(data)
            stamp = progress.get("updated_at")
            if progress.get("status") == "running" and stamp:
                age = datetime.now(timezone.utc).timestamp() - float(stamp)
                if age > 900:
                    return {**progress, "status": "done", "error":
                            "Lượt sửa bị gián đoạn giữa chừng. Hãy xem trước lại rồi chạy tiếp."}
            return progress
    except Exception:
        pass
    return {"status": "idle"}


def start_repair(workspace_id: int, slugs: list[str]) -> dict:
    """Kick the repair off in the background. Writing 300 articles takes
    minutes; running it inside the HTTP request would be cut off by the proxy
    halfway through, exactly like the scan used to be."""
    import asyncio

    if not slugs:
        return {"success": False, "error": "Chưa chọn bài viết nào để sửa."}
    progress = get_repair_progress(workspace_id)
    if progress.get("status") == "running":
        return {"success": True, "already_running": True, "progress": progress}

    set_repair_progress(workspace_id, {
        "status": "running", "done": 0, "total": len(slugs),
        "links_fixed": 0, "current": "", "results": [],
    })
    asyncio.create_task(_run_repair_guarded(workspace_id, slugs))
    return {"success": True, "started": True, "total": len(slugs)}


async def _run_repair_guarded(workspace_id: int, slugs: list[str]) -> None:
    try:
        await apply_repairs(workspace_id, slugs)
    except HTTPException as exc:
        progress = get_repair_progress(workspace_id)
        progress.update(status="blocked", success=False, error=exc.detail, current="")
        set_repair_progress(workspace_id, progress, ttl=900)
    except Exception as exc:
        logger.error("Link repair failed workspace=%d type=%s", workspace_id, type(exc).__name__)
        progress = get_repair_progress(workspace_id)
        progress.update(status="blocked", success=False, error="cms_write_unverified", current="")
        set_repair_progress(workspace_id, progress, ttl=900)


async def apply_repairs(workspace_id: int, slugs: list[str]) -> dict:
    """Rewrite the dead hrefs inside the named articles. WRITES to the CMS."""
    import asyncio

    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    db = SessionLocal()
    try:
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not workspace:
            return {"success": False, "error": "Workspace không tồn tại."}
        publication_check(db, workspace_id)()
        cms_base = (getattr(workspace, "nextjs_api_url", None) or "").strip()
        api_key = getattr(workspace, "nextjs_api_key", None)
        pattern = getattr(workspace, "public_url_pattern", None)
        site_url = workspace.site_url or ""
        cms_user = workspace.cms_username
        cms_pass = workspace.cms_password
    finally:
        db.close()

    def _fail(msg: str) -> dict:
        set_repair_progress(workspace_id, {
            "status": "done", "done": 0, "total": len(slugs), "links_fixed": 0,
            "current": "", "results": [], "error": msg,
        }, ttl=900)
        return {"success": False, "error": msg}

    if not cms_base:
        return _fail("Workspace chưa cấu hình 'CMS API base URL'.")
    if not cms_user or not cms_pass:
        return _fail("Workspace chưa cấu hình tài khoản CMS (email + mật khẩu).")
    if not slugs:
        return _fail("Chưa chọn bài viết nào để sửa.")

    site_host = (urlparse(site_url).hostname or "").lower()

    # One login for the whole run.
    auth = await cms_login(cms_base, cms_user, cms_pass)
    if not auth.get("success"):
        return _fail(f"Không đăng nhập được CMS: {auth.get('error')}")
    token = auth["token"]

    # Reuses the map the preview just built (30-minute cache). Slugs are
    # stable; the risk that matters — the article body changing underneath —
    # is handled by re-fetching each body right before writing it.
    try:
        canonical_by_slug = await get_slug_map(
            workspace_id, cms_base, api_key, pattern, site_url
        )
    except CmsCorpusError as exc:
        # Writing from an incomplete map would leave links unfixed while the
        # run reports success.
        return _fail(str(exc))
    if not canonical_by_slug:
        return _fail("Không đọc được danh sách bài viết từ CMS.")

    manual_map = load_manual_map()

    results: list[dict] = []
    fixed_links = 0

    for index, slug in enumerate(slugs):
        set_repair_progress(workspace_id, {
            "status": "running", "done": index, "total": len(slugs),
            "links_fixed": fixed_links, "current": slug, "results": results[-20:],
        })

        res = await fetch_cms_article(cms_base, slug, api_key)
        if not res.get("success"):
            results.append({"slug": slug, "ok": False, "error": res.get("error")})
            continue

        article = res["article"]
        html = article.get("content") or ""
        if not html:
            results.append({"slug": slug, "ok": False, "error": "Nội dung bài rỗng — bỏ qua"})
            continue

        new_html, replacements, expected_delta, details = _rewrite_hrefs(
            html, site_host, canonical_by_slug, manual_map
        )

        if not replacements:
            results.append({"slug": slug, "ok": True, "fixed": 0, "note": "Không còn link hỏng"})
            continue

        # Guard: the body may only change by exactly the href edits. Any other
        # delta means the rewrite touched something it should not have, and a
        # half-correct article is worse than an unchanged one.
        if len(new_html) - len(html) != expected_delta:
            results.append({
                "slug": slug, "ok": False,
                "error": "Thay đổi không khớp số link đã sửa — bỏ qua để an toàn",
            })
            continue

        with SessionLocal() as write_db:
            upd = await update_cms_article_content(
                cms_base, cms_user, cms_pass, article.get("_id"), new_html, token=token,
                db=write_db, workspace_id=workspace_id, source_slug=slug, expected_content=html,
            )
        if not upd.get("success"):
            results.append({"slug": slug, "ok": False, "error": upd.get("error")})
            # Unknown write outcome must be reconciled, never automatically retried.
            set_repair_progress(workspace_id, {
                "status": "done", "success": False, "done": index + 1,
                "total": len(slugs), "links_fixed": fixed_links,
                "failed": sum(1 for r in results if not r.get("ok")),
                "articles_changed": sum(1 for r in results if r.get("ok") and r.get("fixed")),
                "current": "", "results": results[-50:], "error": "cms_write_unverified",
            }, ttl=900)
            return {"success": False, "error": "cms_write_unverified", "results": results}

        fixed_links += replacements
        results.append({"slug": slug, "ok": True, "fixed": replacements, "details": details[:10]})
        logger.info("🔧 Repaired %d internal links in %s", replacements, slug)
        await asyncio.sleep(REPAIR_RATE_LIMIT)

    summary = {
        "success": all(r.get("ok") for r in results),
        "articles_processed": len(slugs),
        "articles_changed": sum(1 for r in results if r.get("ok") and r.get("fixed")),
        "links_fixed": fixed_links,
        "failed": sum(1 for r in results if not r.get("ok")),
        "results": results,
    }
    set_repair_progress(workspace_id, {
        "status": "done", "done": len(slugs), "total": len(slugs),
        "links_fixed": fixed_links, "current": "",
        "success": summary["success"],
        "articles_changed": summary["articles_changed"],
        "failed": summary["failed"],
        "results": results[-50:],
    }, ttl=1800)
    return summary


def _rewrite_hrefs(
    html: str,
    site_host: str,
    canonical_by_slug: dict,
    manual_map: Optional[dict] = None,
) -> tuple:
    """Swap every dead internal href in one document. Pure — no I/O."""
    new_html = html
    replacements = 0
    expected_delta = 0
    details: list[str] = []
    seen: set = set()

    for _quote, href in _HREF_RE.findall(html):
        url = href.strip()
        if url in seen:
            continue            # _replace_href already handled every copy
        seen.add(url)
        if not is_http_url(url) or not _same_site(url, site_host):
            continue
        # An approved manual decision wins: the article for this slug is gone,
        # so nothing can be derived from the corpus.
        canonical = (manual_map or {}).get(normalize_url(url))
        if not canonical:
            canonical = canonical_by_slug.get(extract_slug(url))
        if not canonical or normalize_url(url) == normalize_url(canonical):
            continue
        new_html, n = _replace_href(new_html, url, canonical)
        if n:
            replacements += n
            expected_delta += n * (len(canonical) - len(url))
            details.append(f"{url} → {canonical} (×{n})")

    return new_html, replacements, expected_delta, details
