"""
GenSeo AI — Ép index cho MỌI loại website (không chỉ WordPress)
================================================================
Ba thứ cần có trên website của khách, mỗi thứ đều có cách làm không cần WordPress:

1. Tệp khoá IndexNow (Bing, Yandex, Naver, Seznam — Google không dùng IndexNow):
   tệp `/<khoá>.txt` hoặc một đường bất kỳ trên CHÍNH tên miền trả về đúng khoá.
2. Danh sách URL mới để Googlebot thấy:
   a. **Sitemap GenSeo** (mọi nền tảng sửa được robots.txt): khách thêm MỘT dòng
      `Sitemap: <url sitemap GenSeo>` vào robots.txt. Giao thức sitemap cho phép khai sitemap
      đặt ở tên miền khác qua robots.txt (cross-submit, sitemaps.org). GenSeo tự cập nhật nội dung.
   b. **Trang "Bài viết mới"** (HTML sitemap, index + follow) — khách gắn nguồn HTML/JSON của
      GenSeo vào một trang (Next.js/Nuxt lấy phía server; PHP include; website tĩnh dán HTML).
3. Kiểm lại index (Search Console URL Inspection / DataForSEO) — không phụ thuộc nền tảng.

Nguồn công khai theo `public_token` khó đoán, chỉ chứa URL thuộc chính website (đã lọc khi nhận).
"""
from __future__ import annotations

import html
import re
import secrets
from datetime import timedelta
from typing import Optional
from urllib.parse import urlparse

from app.services import index_boost as core

PLATFORMS = {
    "wordpress": "WordPress",
    "nextjs": "Next.js",
    "nuxt": "Nuxt",
    "shopify": "Shopify",
    "wix": "Wix",
    "haravan": "Haravan",
    "php": "PHP / Laravel",
    "static": "Website tĩnh / làm bằng AI / React-Vite",
    "other": "Khác",
}

HUB_MARKER = "data-genseo-hub"


def ensure_token(db, cfg) -> str:
    if not cfg.public_token:
        cfg.public_token = secrets.token_urlsafe(24)
        db.commit()
    return cfg.public_token


def public_base() -> str:
    from app.config import get_settings
    return f"{get_settings().BACKEND_API_URL.rstrip('/')}/api/v1/public/index-boost"


def feed_urls(token: str) -> dict:
    b = f"{public_base()}/{token}"
    return {"sitemap": f"{b}/sitemap.xml", "hub_html": f"{b}/hub.html", "hub_json": f"{b}/hub.json",
            "key_txt": f"{b}/key.txt"}


# ── Nhận diện nền tảng ────────────────────────────────────────────────

_MARKERS = [
    ("wordpress", (r"/wp-content/", r"/wp-includes/", r"wp-json")),
    ("shopify", (r"cdn\.shopify\.com", r"Shopify\.theme")),
    ("wix", (r"static\.wixstatic\.com", r"wix-warmup-data", r"X-Wix-")),
    ("haravan", (r"haravan\.com", r"hstatic\.net")),
    ("nextjs", (r"/_next/static/", r"__NEXT_DATA__", r"x-powered-by: next\.js")),
    ("nuxt", (r"/_nuxt/", r"__NUXT__")),
    ("php", (r"x-powered-by: php", r"laravel_session", r"PHPSESSID")),
]


async def detect_platform(ws) -> str:
    """Đọc trang chủ (qua bộ chặn địa chỉ nội bộ) và đoán nền tảng; không chắc → 'other'."""
    try:
        async with core._http(15) as c:
            r = await c.get(core._origin(ws.site_url) + "/")
        blob = r.text[:400000] + "\n" + "\n".join(f"{k}: {v}" for k, v in r.headers.items())
    except Exception:
        return "other"
    for name, pats in _MARKERS:
        if any(re.search(p, blob, re.I) for p in pats):
            return name
    return "static" if "<html" in blob.lower() else "other"


# ── Nội dung nguồn công khai ──────────────────────────────────────────

def recent_items(db, ws_id: int, limit: int = 1000) -> list[tuple[str, object]]:
    """(url, lần đầu đưa vào) của nhóm ÉP (không gồm nhóm đối chứng), mới nhất trước, 60 ngày."""
    from app.models.index_boost import IndexBoostItem
    since = core._now() - timedelta(days=60)
    rows = (db.query(IndexBoostItem.url, IndexBoostItem.created_at)
            .filter(IndexBoostItem.workspace_id == ws_id, IndexBoostItem.cohort == "boost",
                    IndexBoostItem.created_at >= since)
            .order_by(IndexBoostItem.created_at.desc()).all())
    seen, out = set(), []
    for u, at in rows:
        if u not in seen:
            seen.add(u)
            out.append((u, at))
        if len(out) >= limit:
            break
    return out


def sitemap_xml(items) -> str:
    rows = "\n".join(
        f"  <url><loc>{html.escape(u)}</loc><lastmod>{at.strftime('%Y-%m-%dT%H:%M:%SZ')}</lastmod></url>"
        for u, at in items)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "\n</urlset>\n")


def hub_fragment(urls: list[str]) -> str:
    items = "\n".join(f'  <li><a href="{html.escape(u, quote=True)}">{html.escape(u)}</a></li>' for u in urls)
    return (f'<section {HUB_MARKER}="1">\n<h2>Bài viết mới</h2>\n<ul>\n{items}\n</ul>\n</section>')


# ── Hướng dẫn theo nền tảng (mã điền sẵn khoá / đường dẫn thật) ──────

def setup_guide(ws, cfg, platform: str) -> dict:
    key = cfg.indexnow_key
    origin = core._origin(ws.site_url)
    f = feed_urls(cfg.public_token)
    robots_line = f"Sitemap: {f['sitemap']}"
    key_steps: list[dict] = []
    hub_steps: list[dict] = []

    if platform == "wordpress":
        key_steps.append({"title": "Cài plugin GenSeo IndexNow Key",
                          "text": "Chép wordpress-helper/genseo-indexnow.php vào wp-content/mu-plugins/ rồi bấm Kiểm tra — GenSeo tự đặt khoá qua tài khoản ứng dụng WordPress."})
        hub_steps.append({"title": "Trang Bài viết mới",
                          "text": "GenSeo tự tạo và cập nhật trang /bai-viet-moi trên WordPress mỗi lần chạy."})
    else:
        key_steps.append({"title": "Cách nhanh nhất — thả tệp khoá ở thư mục gốc",
                          "text": f"Tạo tệp {key}.txt có nội dung đúng một dòng là khoá, đặt ở thư mục phục vụ gốc "
                                  f"để mở được {origin}/{key}.txt. Next.js / Nuxt / Vite / React: thư mục public/. "
                                  "PHP / HTML tĩnh: thư mục gốc web. Vercel / Netlify: thư mục public/ hoặc dist/.",
                          "filename": f"{key}.txt", "code": key})
        if platform == "nextjs":
            key_steps.append({"title": "Hoặc route Next.js (App Router)",
                              "text": f"Tạo app/{key}.txt/route.ts (thư mục tên đúng như vậy):",
                              "code": f'export function GET() {{\n  return new Response("{key}", {{ headers: {{ "Content-Type": "text/plain" }} }});\n}}\n'})
        if platform == "php":
            key_steps.append({"title": "Hoặc route Laravel",
                              "text": "Thêm vào routes/web.php:",
                              "code": f"Route::get('/{key}.txt', fn () => response('{key}', 200)->header('Content-Type', 'text/plain'));"})
        key_steps.append({"title": "Hoặc cấu hình nginx (không sửa code website)",
                          "code": f"location = /{key}.txt {{\n    default_type text/plain;\n    return 200 '{key}';\n}}"})
        key_steps.append({"title": "Hoặc Cloudflare Worker (website đi qua Cloudflare)",
                          "text": f"Tạo Worker, gắn route {urlparse(origin).netloc}/{key}.txt:",
                          "code": f'export default {{\n  fetch() {{\n    return new Response("{key}", {{ headers: {{ "Content-Type": "text/plain" }} }});\n  }}\n}};'})
        if platform in ("shopify", "wix", "haravan"):
            key_steps.append({"title": f"Lưu ý {PLATFORMS[platform]}",
                              "text": "Nền tảng này thường không cho đặt tệp .txt ở gốc tên miền. Nếu website đi qua "
                                      "Cloudflare, dùng cách Worker ở trên; nếu không, bỏ qua IndexNow (chỉ ảnh hưởng "
                                      "Bing/Yandex) — phần Sitemap GenSeo bên dưới vẫn dùng được cho Google."})

        if platform == "nextjs":
            hub_steps.append({"title": "Trang Bài viết mới — Next.js (App Router, render phía server)",
                              "text": "Tạo app/bai-viet-moi/page.tsx rồi đặt liên kết tới /bai-viet-moi ở chân trang:",
                              "code": _NEXT_HUB.replace("__HUB_JSON__", f["hub_json"])})
        elif platform == "nuxt":
            hub_steps.append({"title": "Trang Bài viết mới — Nuxt",
                              "text": "Tạo pages/bai-viet-moi.vue rồi đặt liên kết ở chân trang:",
                              "code": _NUXT_HUB.replace("__HUB_JSON__", f["hub_json"])})
        elif platform == "php":
            hub_steps.append({"title": "Trang Bài viết mới — PHP",
                              "text": "Trong trang bai-viet-moi.php:",
                              "code": f"<?php echo @file_get_contents('{f['hub_html']}') ?: ''; ?>"})
        hub_steps.append({"title": "Website tĩnh / làm bằng AI / nền tảng kéo thả",
                          "text": "Tải đoạn HTML (nút Lấy HTML) và dán vào một trang có liên kết từ chân trang; cập nhật "
                                  "lại sau mỗi lần ép index. Phần Sitemap GenSeo tự cập nhật nên không bắt buộc trang này."})

    return {
        "platform": platform,
        "platform_label": PLATFORMS.get(platform, platform),
        "feeds": f,
        "robots_line": robots_line,
        "steps": {
            "sitemap": [{"title": "Thêm 1 dòng vào robots.txt (bắt buộc với website không phải WordPress)",
                         "text": "Google, Bing đọc sitemap khai trong robots.txt kể cả khi sitemap nằm ở tên miền khác. "
                                 "GenSeo tự cập nhật danh sách URL trong sitemap này.",
                         "code": robots_line}],
            "key": key_steps,
            "hub": hub_steps,
        },
    }


_NEXT_HUB = '''export const revalidate = 3600; // làm mới mỗi giờ

type Hub = { urls: string[] };

export default async function Page() {
  let data: Hub = { urls: [] };
  try {
    const r = await fetch("__HUB_JSON__", { next: { revalidate: 3600 } });
    if (r.ok) data = await r.json();
  } catch {}
  return (
    <main>
      <h1>Bài viết mới</h1>
      <ul>
        {data.urls.map((u) => (
          <li key={u}><a href={u}>{u}</a></li>
        ))}
      </ul>
    </main>
  );
}
'''

_NUXT_HUB = '''<script setup lang="ts">
const { data } = await useFetch<{ urls: string[] }>("__HUB_JSON__", { server: true });
</script>

<template>
  <main>
    <h1>Bài viết mới</h1>
    <ul>
      <li v-for="u in data?.urls ?? []" :key="u"><a :href="u">{{ u }}</a></li>
    </ul>
  </main>
</template>
'''


# ── Kiểm tra cài đặt ──────────────────────────────────────────────────

async def check_setup(db, ws, cfg, hub_url: Optional[str] = None) -> dict:
    """Kiểm thật trên website: tệp khoá, dòng sitemap trong robots.txt, trang Bài viết mới."""
    out: dict = {}
    out["key"] = {"ok": await core.verify_key(db, ws, cfg), "detail": cfg.key_last_error}

    sitemap = feed_urls(ensure_token(db, cfg))["sitemap"]
    try:
        async with core._http(15) as c:
            r = await c.get(core._origin(ws.site_url) + "/robots.txt")
        lines = [ln.strip() for ln in r.text.splitlines()] if r.status_code == 200 else []
        found = any(ln.lower().startswith("sitemap:") and ln.split(":", 1)[1].strip() == sitemap for ln in lines)
        detail = None if found else ("robots.txt chưa có dòng Sitemap của GenSeo" if r.status_code == 200
                                     else "Không đọc được robots.txt của website")
    except Exception:
        found, detail = False, "Không đọc được robots.txt của website"
    cfg.sitemap_verified_at = core._now() if found else None
    out["sitemap"] = {"ok": found, "detail": detail}

    if hub_url is not None:
        cfg.hub_url = (hub_url or "").strip() or cfg.hub_url
    if cfg.hub_url and not cfg.hub_page_id:   # trang do khách tự gắn (không phải WordPress do GenSeo đăng)
        ok, detail = False, None
        if urlparse(cfg.hub_url).netloc.lower() != urlparse(core._origin(ws.site_url)).netloc.lower():
            detail = "Trang Bài viết mới phải nằm trên chính tên miền website"
        else:
            try:
                async with core._http(15) as c:
                    r = await c.get(cfg.hub_url)
                recent = [u for u, _ in recent_items(db, ws.id, 50)]
                ok = r.status_code == 200 and (HUB_MARKER in r.text or any(u in r.text for u in recent))
                detail = None if ok else "Trang chưa hiển thị danh sách URL của GenSeo"
            except Exception:
                detail = "Không mở được trang Bài viết mới"
        cfg.hub_verified_at = core._now() if ok else None
        out["hub"] = {"ok": ok, "detail": detail}
    db.commit()
    return out
