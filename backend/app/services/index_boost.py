"""
GenSeo AI — Ép index trang trên website của chính khách (15/10/2026)
====================================================================
Chỉ dùng kênh chính thống, cho URL thuộc website đã kết nối:

1. **IndexNow** (Bing, Yandex, Naver, Seznam…): cần tệp khoá trên chính website.
   - WordPress: plugin `wordpress-helper/genseo-indexnow.php` phục vụ /{key}.txt (khoá đặt qua
     REST bằng tài khoản ứng dụng); hoặc khách tự tải tệp lên gốc website.
   - Next.js: route mẫu `nextjs-api-templates/app-router/indexnow-key` (biến GENSEO_INDEXNOW_KEY).
   - Website làm bằng AI / tĩnh: tải tệp khoá về, đặt ở gốc website.
   Google KHÔNG tham gia IndexNow.
2. **Trang "Bài viết mới"** (HTML sitemap, index + follow) liên kết tới các URL cần index —
   Googlebot tìm tới URL qua liên kết nội bộ. WordPress: GenSeo tự tạo/cập nhật trang qua REST.
   Next.js / website AI: mẫu trang hoặc đoạn HTML để khách gắn.
3. **Google Indexing API** chỉ khi website được dùng kênh gửi trực tiếp (service account).

Đo hiệu quả: ~20% URL vào nhóm ĐỐI CHỨNG (không tác động). Kiểm index ở ngày 2, 5, 10, 14 bằng
Search Console URL Inspection (kết nối Google của khách) — không có thì DataForSEO `site:`;
không có cách nào thì ghi "unknown", KHÔNG đoán.
"""
from __future__ import annotations

import asyncio
import hashlib
import re
import html
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.models.index_boost import IndexBoostConfig, IndexBoostItem

logger = logging.getLogger(__name__)

INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"
CHECK_OFFSETS_DAYS = (2, 5, 10, 14)
MAX_URLS_PER_RUN = 200
HUB_SLUG = "bai-viet-moi"
HUB_MAX_LINKS = 100


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    """Giờ lưu là UTC không kèm múi giờ → thêm 'Z' để trình duyệt hiển thị đúng giờ địa phương."""
    return dt.isoformat() + "Z" if dt else None


def _http(timeout: float = 20.0) -> httpx.AsyncClient:
    from app.services.web_scraper import block_private_targets
    return httpx.AsyncClient(timeout=timeout, follow_redirects=True,
                             event_hooks={"request": [block_private_targets]})


def _origin(url: str) -> str:
    p = urlparse(url if "://" in url else f"https://{url}")
    return f"{p.scheme or 'https'}://{p.netloc}"


def wp_on_site(ws) -> bool:
    """WordPress chạy TRÊN CHÍNH tên miền website (có tài khoản ứng dụng) → GenSeo tự đăng trang Bài viết
    mới. WordPress headless ở tên miền khác (vd matbao.in ↔ image-wp.matbao.in): trang đăng ở đó
    không giúp Google tìm URL của website → dùng nguồn công khai như website không phải WordPress."""
    if not (ws.wp_username and ws.wp_app_password and ws.wp_base_url):
        return False
    a = urlparse(ws.wp_base_url).netloc.lower().removeprefix("www.")
    b = urlparse(_origin(ws.site_url)).netloc.lower().removeprefix("www.")
    return a == b


def own_urls(ws, urls: list[str]) -> list[str]:
    """Chỉ URL thuộc tên miền website (site_url / gsc_property), bỏ trùng, giữ thứ tự."""
    from app.utils.domain_match import normalize_domain, url_on_site
    hosts = {normalize_domain((r or "").replace("sc-domain:", "")) for r in (ws.site_url, ws.gsc_property)}
    hosts.discard("")
    seen, out = set(), []
    for u in urls:
        u = (u or "").strip()
        if u and u not in seen and any(url_on_site(h, u) for h in hosts):
            seen.add(u)
            out.append(u)
    return out


# ── Cấu hình + khoá IndexNow ───────────────────────────────────────────

def get_config(db, ws) -> IndexBoostConfig:
    cfg = db.query(IndexBoostConfig).filter(IndexBoostConfig.workspace_id == ws.id).first()
    if cfg is None:
        cfg = IndexBoostConfig(workspace_id=ws.id, indexnow_key=secrets.token_hex(16))
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def key_location(ws, cfg) -> str:
    return cfg.key_location or f"{_origin(ws.site_url)}/{cfg.indexnow_key}.txt"


async def verify_key(db, ws, cfg) -> bool:
    """Tải tệp khoá từ chính website; khớp nội dung → đánh dấu đã xác minh."""
    loc = key_location(ws, cfg)
    if urlparse(loc).netloc.lower() != urlparse(_origin(ws.site_url)).netloc.lower():
        cfg.key_verified_at, cfg.key_last_error = None, "Tệp khoá phải nằm trên chính tên miền website"
        db.commit()
        return False
    try:
        async with _http(15) as c:
            r = await c.get(loc)
        ok = r.status_code == 200 and r.text.strip() == cfg.indexnow_key
        err = None if ok else ("Tệp khoá có nhưng nội dung không khớp khoá" if r.status_code == 200
                               else "Không tìm thấy tệp khoá tại địa chỉ này")
    except Exception as exc:  # mạng / chặn địa chỉ nội bộ — KHÔNG trả chi tiết (tránh dò mạng nội bộ)
        logger.info("verify IndexNow key ws=%s: %s", ws.id, type(exc).__name__)
        ok, err = False, "Không tải được tệp khoá (website không phản hồi hoặc địa chỉ không hợp lệ)"
    cfg.key_verified_at = _now() if ok else None
    cfg.key_last_error = err
    db.commit()
    return ok


async def push_wp_key(ws, cfg) -> tuple[bool, str]:
    """WordPress có plugin GenSeo IndexNow Key → đặt khoá qua REST (tài khoản ứng dụng, quyền quản trị)."""
    if not (ws.wp_username and ws.wp_app_password and ws.wp_base_url):
        return False, "website chưa nối WordPress"
    import base64
    from app.services.wordpress_client import _is_public_http_url
    base = ws.wp_base_url.rstrip("/")
    if not _is_public_http_url(base):
        return False, "địa chỉ WordPress không hợp lệ"
    token = base64.b64encode(f"{ws.wp_username}:{ws.wp_app_password.replace(' ', '')}".encode()).decode()
    try:
        async with _http(20) as c:
            r = await c.post(f"{base}/wp-json/genseo/v1/indexnow-key", json={"key": cfg.indexnow_key},
                             headers={"Authorization": f"Basic {token}"})
        if r.status_code == 404:
            return False, "chưa cài plugin GenSeo IndexNow Key trên WordPress"
        if r.status_code in (401, 403):
            return False, "tài khoản ứng dụng WordPress cần quyền quản trị"
        return r.status_code == 200, f"WordPress HTTP {r.status_code}"
    except Exception as exc:
        return False, f"WordPress lỗi: {str(exc)[:120]}"


async def indexnow_submit(ws, cfg, urls: list[str]) -> tuple[bool, str]:
    """Gửi IndexNow thật. 200/202 = đã nhận. Trả (ok, mô tả)."""
    if not urls:
        return False, "không có URL"
    host = urlparse(_origin(ws.site_url)).netloc
    body = {"host": host, "key": cfg.indexnow_key, "keyLocation": key_location(ws, cfg), "urlList": urls[:10000]}
    try:
        async with _http(20) as c:
            r = await c.post(INDEXNOW_ENDPOINT, json=body)
        return (r.status_code in (200, 202)), f"IndexNow HTTP {r.status_code}"
    except Exception as exc:
        return False, f"IndexNow lỗi mạng: {str(exc)[:120]}"


# ── Trang "Bài viết mới" trên WordPress ───────────────────────────────

def hub_html(urls: list[str]) -> str:
    items = "\n".join(f'<li><a href="{html.escape(u, quote=True)}">{html.escape(u)}</a></li>' for u in urls)
    return f"<p>Các bài viết và trang mới cập nhật trên website.</p>\n<ul>\n{items}\n</ul>"


async def publish_wp_hub(db, ws, cfg, urls: list[str]) -> tuple[bool, str]:
    """Tạo/cập nhật trang "Bài viết mới" (index, follow) qua WP REST bằng tài khoản ứng dụng."""
    if not (ws.wp_username and ws.wp_app_password and ws.wp_base_url):
        return False, "website chưa nối WordPress (tài khoản ứng dụng)"
    import base64
    from app.services.wordpress_client import _is_public_http_url
    base = ws.wp_base_url.rstrip("/")
    if not _is_public_http_url(base):
        return False, "địa chỉ WordPress không hợp lệ"
    token = base64.b64encode(f"{ws.wp_username}:{ws.wp_app_password.replace(' ', '')}".encode()).decode()
    headers = {"Authorization": f"Basic {token}"}
    payload = {"title": "Bài viết mới", "slug": HUB_SLUG, "status": "publish", "content": hub_html(urls[:HUB_MAX_LINKS])}
    try:
        async with _http(30) as c:
            if cfg.hub_page_id:
                r = await c.post(f"{base}/wp-json/wp/v2/pages/{cfg.hub_page_id}", json=payload, headers=headers)
                if r.status_code == 404:          # trang đã bị xoá phía WordPress → tạo lại
                    cfg.hub_page_id = None
            if not cfg.hub_page_id:
                r = await c.post(f"{base}/wp-json/wp/v2/pages", json=payload, headers=headers)
        if r.status_code not in (200, 201):
            return False, f"WordPress HTTP {r.status_code}"
        data = r.json()
        cfg.hub_page_id = str(data.get("id") or cfg.hub_page_id or "")
        cfg.hub_url = data.get("link") or cfg.hub_url
        db.commit()
        return True, f"trang {cfg.hub_url}"
    except Exception as exc:
        return False, f"WordPress lỗi: {str(exc)[:120]}"


# ── Một lượt ép index ─────────────────────────────────────────────────

PREFLIGHT_MAX_BYTES = 200 * 1024


class _HeadSignals(HTMLParser):
    """Đọc <meta name=robots|googlebot> và <link rel=canonical> — không phụ thuộc thứ tự thuộc tính / kiểu ngoặc."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.robots: list[str] = []
        self.canonical: Optional[str] = None

    def handle_starttag(self, tag, attrs):
        a = {(k or "").lower(): (v or "") for k, v in attrs}
        if tag == "meta" and a.get("name", "").strip().lower() in ("robots", "googlebot"):
            self.robots.append(a.get("content", ""))
        elif tag == "link" and self.canonical is None and "canonical" in a.get("rel", "").lower().split():
            self.canonical = a.get("href", "").strip() or None

    handle_startendtag = handle_starttag


def _has_noindex(value: str) -> bool:
    # "noindex", "none", "googlebot: noindex", "noindex, nofollow"
    tokens = re.split(r"[\s,;:]+", (value or "").lower())
    return "noindex" in tokens or "none" in tokens


def _norm_url(value: str) -> tuple:
    p = urlparse(value)
    scheme = "web" if p.scheme.lower() in ("http", "https") else p.scheme.lower()
    host = (p.hostname or "").lower().removeprefix("www.")
    port = p.port if p.port not in (80, 443) else None
    return scheme, host, port, p.path.rstrip("/") or "/", p.query


async def preflight(url: str) -> dict:
    """Kiểm tra nhanh khả năng index của URL; không để lỗi mạng thoát ra ngoài.

    Chặn khi: HTTP cuối không phải 2xx, X-Robots-Tag/meta robots có noindex, canonical trỏ URL khác.
    Lỗi mạng → "unreachable", chỉ ghi tên loại lỗi vào log (không lộ chi tiết mạng nội bộ)."""
    result = {"url": url, "ok": False, "http_status": None, "blockers": [], "detail": ""}
    try:
        async with _http(20) as client:
            async with client.stream("GET", url) as response:
                result["http_status"] = response.status_code
                final_url = str(response.url)
                robots_header = response.headers.get("x-robots-tag", "")
                chunks, size = [], 0
                async for chunk in response.aiter_bytes():
                    chunks.append(chunk)
                    size += len(chunk)
                    if size >= PREFLIGHT_MAX_BYTES:
                        break
                encoding = response.encoding or "utf-8"
        body = b"".join(chunks)[:PREFLIGHT_MAX_BYTES].decode(encoding, errors="replace")
    except Exception as exc:
        logger.info("index boost preflight %s: %s", url, type(exc).__name__)
        result["blockers"] = ["unreachable"]
        result["detail"] = PREFLIGHT_LABELS["unreachable"]
        return result

    if not 200 <= result["http_status"] < 300:
        result["blockers"].append("http_error")
    signals = _HeadSignals()
    try:
        signals.feed(body)
    except Exception:  # HTML hỏng: vẫn dùng những gì đã đọc được
        pass
    if _has_noindex(robots_header) or any(_has_noindex(v) for v in signals.robots):
        result["blockers"].append("noindex")
    if signals.canonical:
        from urllib.parse import urljoin
        if _norm_url(urljoin(final_url, signals.canonical)) != _norm_url(url):
            result["blockers"].append("canonical_mismatch")

    result["ok"] = not result["blockers"]
    result["detail"] = "; ".join(
        PREFLIGHT_LABELS[c].format(status=result["http_status"]) for c in result["blockers"]) or "OK"
    return result


PREFLIGHT_LABELS = {
    "http_error": "Trang trả lỗi HTTP {status}",
    "noindex": "Có thẻ noindex",
    "canonical_mismatch": "Canonical trỏ sang URL khác",
    "unreachable": "Không truy cập được",
}


def _cohort(url: str, n: int) -> str:
    """~20% vào nhóm đối chứng, cố định theo URL (không ngẫu nhiên mỗi lần). Dưới 5 URL: không chia."""
    if n < 5:
        return "boost"
    return "control" if int(hashlib.sha256(url.encode()).hexdigest(), 16) % 5 == 0 else "boost"


def _recent_boost_urls(db, ws_id: int, days: int = 30) -> list[str]:
    since = _now() - timedelta(days=days)
    rows = (db.query(IndexBoostItem.url).filter(IndexBoostItem.workspace_id == ws_id,
                                                IndexBoostItem.cohort == "boost",
                                                IndexBoostItem.created_at >= since)
            .order_by(IndexBoostItem.created_at.desc()).all())
    seen, out = set(), []
    for (u,) in rows:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


async def start_run(db, ws, urls: list[str]) -> dict:
    cfg = get_config(db, ws)
    urls = own_urls(ws, urls)[:MAX_URLS_PER_RUN]
    if not urls:
        return {"run_id": None, "accepted": 0, "message": "Không có URL nào thuộc tên miền website"}
    run_id = str(uuid.uuid4())
    now = _now()
    semaphore = asyncio.Semaphore(5)
    async def checked(u):
        async with semaphore:
            return await preflight(u)
    preflights = await asyncio.gather(*(checked(u) for u in urls))
    passed = [r["url"] for r in preflights if r["ok"]]
    items = []
    for r in preflights:
        blocked = not r["ok"]
        items.append(IndexBoostItem(workspace_id=ws.id, run_id=run_id, url=r["url"],
                                    cohort=_cohort(r["url"], len(passed)) if not blocked else "boost",
                                    status="blocked" if blocked else "waiting",
                                    actions=[{"action": "preflight", "ok": r["ok"], "detail": r["detail"], "at": _iso(now)}],
                                    checks=[], check_round=0,
                                    next_check_at=None if blocked else now + timedelta(days=CHECK_OFFSETS_DAYS[0])))
    db.add_all(items)
    db.commit()
    boost = [i for i in items if i.cohort == "boost" and i.status != "blocked"]
    boost_urls = [i.url for i in boost]
    done: list[dict] = []

    # Xác minh chỉ còn giá trị khi tệp khoá vẫn nằm trên ĐÚNG tên miền hiện tại của website
    key_host_ok = urlparse(key_location(ws, cfg)).netloc.lower() == urlparse(_origin(ws.site_url)).netloc.lower()
    if cfg.key_verified_at and key_host_ok:
        ok, detail = await indexnow_submit(ws, cfg, boost_urls)
        done.append({"action": "indexnow", "ok": ok, "detail": detail})
    else:
        done.append({"action": "indexnow", "ok": False, "detail": "chưa xác minh tệp khoá IndexNow trên website"})

    if wp_on_site(ws):
        hub_list = boost_urls + [u for u in _recent_boost_urls(db, ws.id) if u not in set(boost_urls)]
        ok, detail = await publish_wp_hub(db, ws, cfg, hub_list)
        done.append({"action": "hub_page", "ok": ok, "detail": detail})
    else:
        # Website không phải WordPress (hoặc WordPress headless ở tên miền khác): sitemap + trang
        # Bài viết mới lấy nội dung TỰ ĐỘNG từ nguồn công khai — chỉ ghi nhận đúng trạng thái cài đặt.
        done.append({"action": "genseo_sitemap", "ok": bool(cfg.sitemap_verified_at),
                     "detail": "robots.txt đã khai sitemap GenSeo — sitemap đã có URL mới" if cfg.sitemap_verified_at
                     else "robots.txt chưa khai sitemap GenSeo (Kiểm tra cài đặt)"})
        if cfg.hub_url:
            done.append({"action": "hub_page", "ok": bool(cfg.hub_verified_at),
                         "detail": f"trang {cfg.hub_url} tự lấy danh sách mới" if cfg.hub_verified_at
                         else "trang Bài viết mới chưa hiển thị nội dung GenSeo (Kiểm tra cài đặt)"})

    from app.core.credentials import workspace_allows_platform
    from app.services.index_manager import _manager
    api_ok: dict[str, bool] = {}
    if workspace_allows_platform(ws.id) and _manager.has_service_account():
        for u in boost_urls:
            api_ok[u] = await _manager._submit_google_indexing_api(u)
            await asyncio.sleep(0.5)

    stamp = _iso(now)
    for it in boost:
        acts = list(it.actions or []) + [{**d, "at": stamp} for d in done]
        if it.url in api_ok:
            acts.append({"action": "google_indexing_api", "ok": api_ok[it.url],
                         "detail": "Google nhận" if api_ok[it.url] else "Google từ chối", "at": stamp})
        it.actions = acts
    db.commit()
    return {
        "run_id": run_id, "accepted": len(items),
        "boost": len(boost), "control": len([i for i in items if i.cohort == "control"]),
        "blocked": len(items) - len(boost) - len([i for i in items if i.cohort == "control"]),
        "blocked_reasons": [{"url": r["url"], "reasons": r["blockers"], "detail": r["detail"]} for r in preflights if not r["ok"]],
        "actions": done, "indexing_api_ok": sum(api_ok.values()),
        "first_check_at": _iso(now + timedelta(days=CHECK_OFFSETS_DAYS[0])),
    }


# ── Kiểm index định kỳ ────────────────────────────────────────────────

async def _check_one(ws, url: str) -> tuple[str, str, str]:
    """(status, method, detail) — indexed | not_indexed | unknown. Không đoán."""
    from app.services.index_manager import _manager
    if _manager.can_inspect(ws.id):
        r = await _manager.inspect_url_via_gsc(url, ws.gsc_property or ws.site_url, ws.id)
        if r.get("success") and r.get("status") in ("indexed", "not_indexed"):
            return r["status"], "gsc_url_inspection", r.get("coverage_state") or ""
    from app.services.dataforseo_service import dataforseo_service
    if dataforseo_service._configured:
        from app.services.social_backlink_service import SocialBacklinkService
        found = await SocialBacklinkService.serp_index_check([url])
        if url in found:
            return ("indexed" if found[url] else "not_indexed"), "serp_site", ""
    return "unknown", "none", "chưa kết nối Search Console và chưa có khoá DataForSEO"


async def recheck_due(db, ws, limit: int = 100) -> int:
    now = _now()
    due = (db.query(IndexBoostItem).filter(IndexBoostItem.workspace_id == ws.id,
                                           IndexBoostItem.next_check_at.isnot(None),
                                           IndexBoostItem.next_check_at <= now)
           .order_by(IndexBoostItem.next_check_at).limit(limit).all())
    for it in due:
        status, method, detail = await _check_one(ws, it.url)
        it.checks = list(it.checks or []) + [{"at": _iso(now), "status": status, "method": method,
                                              "detail": detail, "round": it.check_round + 1}]
        it.check_round += 1
        if status == "indexed":
            it.status = "indexed"
            it.first_indexed_at = it.first_indexed_at or now
            it.next_check_at = None
        else:
            it.status = status if it.check_round >= len(CHECK_OFFSETS_DAYS) else "waiting"
            it.next_check_at = (it.created_at + timedelta(days=CHECK_OFFSETS_DAYS[it.check_round])
                                if it.check_round < len(CHECK_OFFSETS_DAYS) else None)
    db.commit()
    return len(due)


def report(db, ws_id: int, run_id: Optional[str] = None) -> dict:
    q = db.query(IndexBoostItem).filter(IndexBoostItem.workspace_id == ws_id)
    if run_id:
        q = q.filter(IndexBoostItem.run_id == run_id)
    items = q.order_by(IndexBoostItem.created_at.desc()).limit(2000).all()
    groups = {}
    for cohort in ("boost", "control", "blocked"):
        # Bị chặn preflight là một nhóm riêng — không tính vào nhóm ép index hay đối chứng
        g = [i for i in items if (i.status == "blocked" if cohort == "blocked"
                                   else i.cohort == cohort and i.status != "blocked")]
        checked = [i for i in g if i.check_round > 0 and i.status != "blocked"]
        indexed = [i for i in g if i.status == "indexed"]
        groups[cohort] = {
            "total": len(g), "checked": len(checked), "indexed": len(indexed),
            # Tỉ lệ chỉ tính trên URL ĐÃ kiểm — chưa kiểm thì không có số
            "index_rate": round(len(indexed) / len(checked), 3) if checked else None,
        }
    return {
        "groups": groups,
        "items": [{"url": i.url, "cohort": i.cohort, "status": i.status, "run_id": i.run_id,
                   "actions": i.actions or [], "checks": i.checks or [],
                   "created_at": _iso(i.created_at),
                   "next_check_at": _iso(i.next_check_at)}
                  for i in items[:500]],
    }
