"""
GenSeo AI — Stack-Specific Assisted Deployment  (Phase 4)
==========================================================
Make Agent Readiness remediation stack-aware: detect the website stack, then
give deployment guidance tailored to it so generated fixes don't fail in
production because of middleware, routing, CDN, or content-type behaviour.

NO fake one-click deploy. Output modes are: guided deployment, stack-aware
export, config hint, stack-specific dev task, post-deploy checklist.
"""
from __future__ import annotations

import logging
from urllib.parse import urlparse

import httpx

from app.services.web_scraper import block_private_targets

logger = logging.getLogger(__name__)
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
_TIMEOUT = httpx.Timeout(10.0, connect=6.0)

STACKS = ["wordpress", "nextjs", "static", "nginx", "cloudflare", "unknown"]
STACK_LABELS = {
    "wordpress": "WordPress", "nextjs": "Next.js", "static": "Static / static hosting",
    "nginx": "Nginx / reverse proxy", "cloudflare": "Cloudflare-fronted",
    "unknown": "Custom / unknown stack",
}

# issue key → logical group used by the guide knowledge base
_GROUP = {
    "robots_txt": "robots", "content_signal": "robots",
    "sitemap": "sitemap", "link_headers": "link_headers",
    "markdown_negotiation": "markdown", "auth_md": "auth_md",
    "api_catalog": "wellknown_json", "openid_config": "wellknown_json",
    "oauth_as": "wellknown_json", "oauth_protected": "wellknown_json",
    "agent_skills": "wellknown_json", "mcp_server_card": "wellknown_json",
    "http_msg_sig": "wellknown_json",
}
_PATHS = {
    "robots_txt": "/robots.txt", "content_signal": "/robots.txt",
    "sitemap": "/sitemap.xml", "link_headers": "/", "markdown_negotiation": "/",
    "api_catalog": "/.well-known/api-catalog",
    "openid_config": "/.well-known/openid-configuration",
    "oauth_as": "/.well-known/oauth-authorization-server",
    "oauth_protected": "/.well-known/oauth-protected-resource",
    "auth_md": "/auth.md",
    "agent_skills": "/.well-known/agent-skills/index.json",
    "mcp_server_card": "/.well-known/mcp/server-card.json",
    "http_msg_sig": "/.well-known/http-message-signatures-directory",
}
_CTYPE = {
    "robots_txt": "text/plain", "content_signal": "text/plain",
    "sitemap": "application/xml", "auth_md": "text/markdown",
    "markdown_negotiation": "text/markdown", "link_headers": "(HTTP response header)",
    "api_catalog": "application/linkset+json", "openid_config": "application/json",
    "oauth_as": "application/json", "oauth_protected": "application/json",
    "agent_skills": "application/json", "mcp_server_card": "application/json",
    "http_msg_sig": "application/json",
}


def issue_group(key: str) -> str:
    return _GROUP.get(key, "wellknown_json")


def _base(site_url: str) -> str:
    p = urlparse(site_url if "://" in site_url else f"https://{site_url}")
    return f"{p.scheme}://{p.netloc}"


# ════════════════════════════════════════════════════════════════════
#  STACK DETECTION
# ════════════════════════════════════════════════════════════════════

async def detect_stack(site_url: str) -> dict:
    """
    Lightweight stack detection from headers + HTML signatures.
    Returns {stack, confidence (detected|likely|possible), cdn, signals, candidates}.
    Cloudflare is reported as a `cdn` flag — it can front any stack.
    """
    base = _base(site_url)
    headers: dict = {}
    html = ""
    final_url = base
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT, verify=False,
                                     headers={"User-Agent": BROWSER_UA},
                                     follow_redirects=True,
                                     event_hooks={"request": [block_private_targets]}) as client:
            r = await client.get(base + "/")
            headers = {k.lower(): v.lower() for k, v in r.headers.items()}
            html = (r.text or "")[:60000].lower()
            final_url = str(r.url)
    except Exception as e:  # noqa: BLE001
        logger.warning("[Stack] fetch %s failed: %s", base, e)
        return {"stack": "unknown", "confidence": "possible", "cdn": None,
                "signals": ["không fetch được trang chủ"], "candidates": {},
                "label": STACK_LABELS["unknown"]}

    server = headers.get("server", "")
    powered = headers.get("x-powered-by", "")
    signals: list[str] = []
    scores: dict[str, int] = {s: 0 for s in STACKS if s not in ("unknown",)}

    cdn = None
    if "cloudflare" in server or "cf-ray" in headers or "cf-cache-status" in headers:
        cdn = "cloudflare"
        scores["cloudflare"] += 2
        signals.append("Cloudflare (cf-ray/server)")

    # WordPress
    if ("/wp-content/" in html or "/wp-includes/" in html or "wp-json" in html
            or 'name="generator" content="wordpress' in html
            or "api.w.org" in html):
        scores["wordpress"] += 3
        signals.append("WordPress (wp-content / wp-json / generator)")

    # Next.js
    if ("/_next/" in html or "__next_data__" in html or "next.js" in powered
            or "x-nextjs-cache" in headers or "x-nextjs-prerender" in headers):
        scores["nextjs"] += 3
        signals.append("Next.js (_next / __NEXT_DATA__)")
    if "vercel" in server or "x-vercel-id" in headers:
        scores["nextjs"] += 1
        signals.append("Vercel hosting (thường là Next.js)")

    # Static hosting providers
    if ("github.com" in server or "netlify" in server or "x-nf-request-id" in headers
            or "x-vercel-id" in headers and "/_next/" not in html
            or "amazons3" in server or "x-amz-" in " ".join(headers.keys())):
        scores["static"] += 2
        signals.append("Static hosting (GitHub Pages/Netlify/S3/…)")

    # Nginx / Apache reverse proxy
    if "nginx" in server:
        scores["nginx"] += 2
        signals.append("Nginx (server header)")
    if "apache" in server:
        scores["nginx"] += 1
        signals.append("Apache (xem như reverse-proxy/custom)")

    # plain static if minimal framework signals
    if not any(scores[s] for s in ("wordpress", "nextjs")) and "<html" in html:
        scores["static"] += 1

    # pick best non-cdn candidate
    ranked = sorted(
        [(s, sc) for s, sc in scores.items() if s != "cloudflare"],
        key=lambda kv: kv[1], reverse=True,
    )
    best_stack, best_score = (ranked[0] if ranked else ("unknown", 0))
    if best_score == 0:
        # only cloudflare detected, or nothing
        best_stack = "cloudflare" if cdn else "unknown"
        best_score = scores.get("cloudflare", 0)

    confidence = ("detected" if best_score >= 3
                  else "likely" if best_score == 2
                  else "possible")

    return {
        "stack": best_stack,
        "label": STACK_LABELS.get(best_stack, best_stack),
        "confidence": confidence,
        "cdn": cdn,
        "signals": signals or ["không có dấu hiệu rõ ràng"],
        "candidates": {s: sc for s, sc in scores.items() if sc > 0},
        "final_url": final_url,
    }


# ════════════════════════════════════════════════════════════════════
#  STACK DEPLOYMENT KNOWLEDGE BASE
# ════════════════════════════════════════════════════════════════════
# STACK_GUIDES[stack][group] = {where, mistakes[], checklist[], warnings[], dev_note}
# file_path/content_type/url are computed per-issue in guidance().

_G: dict = {
    "wordpress": {
        "robots": {
            "where": "robots.txt của WordPress thường là VIRTUAL (do core/SEO plugin sinh ra). "
                     "Ưu tiên: (1) sửa qua Rank Math/Yoast → 'Edit robots.txt', hoặc (2) tạo file vật lý /robots.txt ở web root.",
            "mistakes": ["Tạo file vật lý nhưng plugin vẫn override → bản hiển thị khác bản upload",
                         "Sửa trong theme thay vì plugin/root"],
            "warnings": ["WordPress có thể sinh robots.txt động — file vật lý của bạn có thể bị ghi đè bởi output của plugin."],
            "checklist": ["Mở /robots.txt trên trình duyệt xem có đúng bản đã sửa",
                          "Xác nhận khối Content-Signal được giữ nguyên (không bị plugin xoá)",
                          "Content-Type là text/plain",
                          "Recheck trong tool"],
            "dev_note": "Với WordPress: xác nhận robots.txt không bị plugin SEO ghi đè; ưu tiên sửa qua plugin hoặc file root + tắt virtual robots.",
        },
        "wellknown_json": {
            "where": "File /.well-known/* cần phục vụ TĨNH. WordPress dùng rewrite (index.php) nên app routing có thể nuốt path. "
                     "Đặt file vật lý vào web root /.well-known/ và thêm rule cho web server bỏ qua rewrite cho /.well-known/.",
            "mistakes": ["Đặt nội dung vào 1 'page' WordPress → trả HTML, sai content-type",
                         "Để .htaccess/WordPress rewrite bắt /.well-known/* → 404/redirect homepage"],
            "warnings": ["WordPress app routing (index.php rewrite) có thể chặn /.well-known/* và trả HTML trang chủ thay vì JSON."],
            "checklist": ["File nằm ở web root /.well-known/, không phải trong theme",
                          ".htaccess/nginx loại trừ /.well-known/ khỏi rewrite",
                          "Content-Type application/json (không phải text/html)",
                          "Live recheck trả JSON hợp lệ, không HTML fallback"],
            "dev_note": "Với WordPress: đảm bảo /.well-known/* phục vụ file tĩnh, KHÔNG đi qua index.php rewrite (thêm RewriteCond loại trừ).",
        },
        "auth_md": {
            "where": "Đặt /auth.md là file vật lý ở web root, phục vụ text/markdown — KHÔNG tạo thành 'page' WordPress (sẽ ra HTML).",
            "mistakes": ["Tạo page /auth-md → trả HTML theme thay vì markdown"],
            "warnings": ["Nếu để WordPress xử lý, /auth.md có thể trả HTML trang chủ/theme."],
            "checklist": ["File /auth.md ở web root", "Content-Type text/markdown hoặc text/plain",
                          "Không phải HTML theme", "Recheck"],
            "dev_note": "Với WordPress: phục vụ /auth.md trực tiếp như file, không qua page render.",
        },
        "link_headers": {
            "where": "Link header phải đặt ở tầng server (nginx/Apache add_header) hoặc plugin chèn header — KHÔNG đặt trong theme PHP echo.",
            "mistakes": ["Echo trong theme (không phải HTTP header thật)"],
            "warnings": ["Theme PHP không tạo được HTTP response header đúng cách — cần cấu hình server."],
            "checklist": ["curl -I trang chủ thấy Link header", "Cú pháp đúng", "Recheck"],
            "dev_note": "Với WordPress: thêm Link header ở nginx/Apache, không trong theme.",
        },
        "markdown": {
            "where": "Content negotiation (Accept: text/markdown) khó làm thuần WordPress — cần plugin hoặc server rewrite. Đây là mục tuỳ chọn.",
            "mistakes": [], "warnings": ["Mặc định WordPress luôn trả HTML."],
            "checklist": ["Server/plugin trả markdown khi Accept: text/markdown"],
            "dev_note": "Với WordPress: cần plugin/middleware riêng để negotiate markdown — ưu tiên thấp.",
        },
    },
    "nextjs": {
        "robots": {
            "where": "Đặt public/robots.txt (Next.js phục vụ tĩnh từ /public). Hoặc app/robots.ts nếu muốn động — nhưng tĩnh đơn giản hơn.",
            "mistakes": ["Vừa có public/robots.txt vừa có app/robots.ts → xung đột"],
            "warnings": ["Nếu dùng app/robots.ts động, đảm bảo nó trả đủ Content-Signal."],
            "checklist": ["public/robots.txt tồn tại", "Deploy lại (Vercel/host)",
                          "Content-Type text/plain", "Recheck"],
            "dev_note": "Với Next.js: dùng public/robots.txt (tĩnh) thay vì route động cho đơn giản.",
        },
        "wellknown_json": {
            "where": "Đặt file trong public/.well-known/ (vd public/.well-known/api-catalog). Next.js phục vụ tĩnh đúng path. "
                     "Nếu cần động → route handler app/.well-known/[file]/route.ts trả NextResponse với Content-Type đúng.",
            "mistakes": ["middleware.ts bắt /.well-known/* và redirect/auth → trả HTML trang chủ",
                         "Quên đặt header Content-Type trong route handler"],
            "warnings": ["Next.js middleware có thể intercept /.well-known/* và trả HTML trang chủ (homepage fallback rewrite)."],
            "checklist": ["File trong public/.well-known/ HOẶC route handler trả JSON",
                          "middleware.ts loại trừ /.well-known/* (matcher hoặc early-return)",
                          "Content-Type application/json", "Không HTML fallback",
                          "Live recheck trả JSON hợp lệ"],
            "dev_note": "Với Next.js: loại trừ /.well-known/* khỏi middleware.ts auth redirect; đặt file ở public/.well-known/ hoặc route handler trả đúng content-type.",
        },
        "auth_md": {
            "where": "public/auth.md (tĩnh) — đơn giản nhất. Hoặc route handler trả text/markdown nếu động.",
            "mistakes": ["Để middleware redirect /auth.md về login"],
            "warnings": ["middleware có thể bắt /auth.md nếu matcher quá rộng."],
            "checklist": ["public/auth.md tồn tại", "Content-Type text/markdown", "Không HTML", "Recheck"],
            "dev_note": "Với Next.js: public/auth.md hoặc route handler text/markdown; loại trừ khỏi middleware.",
        },
        "link_headers": {
            "where": "Thêm Link header trong next.config.js (headers()) hoặc middleware.ts (NextResponse headers).",
            "mistakes": ["Đặt trong component (không phải HTTP header)"],
            "warnings": ["Header set trong React component không thành HTTP response header."],
            "checklist": ["next.config headers() có Link", "curl -I thấy header", "Recheck"],
            "dev_note": "Với Next.js: dùng next.config.js headers() để set Link header cho '/'.",
        },
        "markdown": {
            "where": "middleware.ts kiểm tra Accept: text/markdown rồi rewrite sang route /md/* trả markdown. Đặt Vary: Accept.",
            "mistakes": ["Quên Vary: Accept → cache lẫn HTML/markdown"],
            "warnings": [], "checklist": ["middleware negotiate đúng", "Vary: Accept", "Recheck với Accept header"],
            "dev_note": "Với Next.js: middleware rewrite theo Accept: text/markdown + Vary: Accept.",
        },
    },
    "static": {
        "robots": {
            "where": "Upload /robots.txt vào đúng thư mục public root của host. Host tĩnh phục vụ trực tiếp.",
            "mistakes": ["Sai thư mục public", "Host set sai MIME"],
            "warnings": ["Một số host tĩnh trả text/html cho file nếu không cấu hình MIME."],
            "checklist": ["/robots.txt mở được", "Content-Type text/plain", "Recheck"],
            "dev_note": "Với static hosting: upload đúng public path; kiểm tra MIME text/plain.",
        },
        "wellknown_json": {
            "where": "Upload file vào public/.well-known/ với ĐÚNG tên (không thêm .json nếu path không có). "
                     "Đảm bảo host trả application/json + không có index.html fallback nuốt file.",
            "mistakes": ["index.html fallback (SPA) trả HTML cho mọi path không tồn tại",
                         "Host gắn .json/.txt sai hoặc trả text/html"],
            "warnings": ["Static hosting có thể trả text/html cho file JSON nếu content-type không được cấu hình; "
                         "SPA fallback (index.html) có thể nuốt /.well-known/*."],
            "checklist": ["File ở đúng public path", "Content-Type application/json",
                          "Không bị index.html fallback", "Live recheck JSON hợp lệ"],
            "dev_note": "Với static hosting: upload đúng path; cấu hình MIME application/json; loại /.well-known/* khỏi SPA fallback.",
        },
        "auth_md": {
            "where": "Upload /auth.md; cấu hình host trả text/markdown (hoặc text/plain).",
            "mistakes": ["SPA fallback trả index.html"],
            "warnings": ["SPA fallback có thể trả HTML thay vì markdown."],
            "checklist": ["/auth.md mở được", "Content-Type markdown/plain", "Không HTML", "Recheck"],
            "dev_note": "Với static hosting: upload /auth.md, set MIME markdown, loại khỏi SPA fallback.",
        },
        "link_headers": {
            "where": "Cần cấu hình header ở tầng host/CDN (vd _headers của Netlify, vercel.json headers). Host tĩnh thuần không tự thêm.",
            "mistakes": ["Không host nào tự thêm Link header"],
            "warnings": ["Host tĩnh thuần thường không hỗ trợ custom response header — cần file cấu hình host (_headers/vercel.json)."],
            "checklist": ["File cấu hình header của host có Link", "curl -I thấy header", "Recheck"],
            "dev_note": "Với static hosting: dùng _headers (Netlify) hoặc vercel.json headers để set Link.",
        },
        "markdown": {
            "where": "Khó với host tĩnh thuần (không negotiate được). Có thể serve sẵn bản .md song song. Tuỳ chọn.",
            "mistakes": [], "warnings": ["Host tĩnh không content-negotiate được."],
            "checklist": ["Có bản markdown phục vụ được"], "dev_note": "Với static: cân nhắc bỏ qua hoặc serve .md song song.",
        },
    },
    "nginx": {
        "robots": {
            "where": "Đặt /robots.txt ở web root nginx phục vụ. Hoặc location = /robots.txt { ... } trả file.",
            "mistakes": ["try_files nuốt robots.txt", "redirect www/non-www áp lên robots"],
            "warnings": ["Rule redirect www/non-www có thể áp nhầm lên /robots.txt."],
            "checklist": ["/robots.txt trả 200 text/plain", "Không redirect", "Recheck"],
            "dev_note": "Với nginx: phục vụ /robots.txt trực tiếp; loại khỏi redirect host.",
        },
        "wellknown_json": {
            "where": "Thêm location block phục vụ /.well-known/ TRƯỚC các rewrite chung:\n"
                     "location ^~ /.well-known/ { default_type application/json; try_files $uri =404; }",
            "mistakes": ["Đặt location sau rewrite chung → bị nuốt",
                         "Không set default_type → trả sai content-type",
                         "Redirect loop www/non-www áp lên well-known"],
            "warnings": ["Reverse proxy normalization (www/non-www, trailing slash) có thể tạo redirect loop cho /.well-known/*."],
            "checklist": ["location ^~ /.well-known/ đặt trước rewrite", "default_type application/json",
                          "try_files trả file, không redirect", "Live recheck JSON hợp lệ, không loop"],
            "dev_note": "Với nginx: thêm location ^~ /.well-known/ TRƯỚC rewrite chung, set default_type application/json, không redirect.",
        },
        "auth_md": {
            "where": "location = /auth.md { default_type text/markdown; try_files $uri =404; }",
            "mistakes": ["Sai content-type", "bị auth/redirect áp lên"],
            "warnings": ["Auth redirect chung có thể áp lên /auth.md."],
            "checklist": ["/auth.md trả 200 text/markdown", "Không redirect login", "Recheck"],
            "dev_note": "Với nginx: location = /auth.md với default_type text/markdown.",
        },
        "link_headers": {
            "where": "add_header Link '<...>; rel=\"sitemap\"' always; trong server/location của trang chủ.",
            "mistakes": ["Quên 'always' → header mất ở một số response code", "CDN strip header"],
            "warnings": ["CDN phía trước có thể strip custom header."],
            "checklist": ["add_header ... always", "curl -I thấy Link", "CDN không strip", "Recheck"],
            "dev_note": "Với nginx: add_header Link '...' always; ở location '/'.",
        },
        "markdown": {
            "where": "map $http_accept + rewrite sang bản .md; set Content-Type text/markdown + Vary: Accept.",
            "mistakes": ["Quên Vary: Accept"], "warnings": [],
            "checklist": ["Negotiate đúng theo Accept", "Vary: Accept", "Recheck"],
            "dev_note": "Với nginx: map $http_accept để serve markdown + Vary: Accept.",
        },
    },
    "cloudflare": {
        "robots": {
            "where": "robots.txt vẫn do origin phục vụ; sau khi sửa origin, PURGE cache Cloudflare cho /robots.txt.",
            "mistakes": ["Quên purge cache → vẫn thấy bản cũ"],
            "warnings": ["Cloudflare có thể cache bản robots.txt cũ sau khi bạn deploy."],
            "checklist": ["Sửa ở origin", "Purge cache /robots.txt", "Recheck sau vài phút"],
            "dev_note": "Với Cloudflare: sau khi cập nhật origin, purge cache cho /robots.txt.",
        },
        "wellknown_json": {
            "where": "File do origin phục vụ; review Page Rules / Redirect Rules / Transform Rules để KHÔNG redirect hay rewrite /.well-known/*. "
                     "Bỏ qua cache hoặc purge sau deploy.",
            "mistakes": ["Page Rule/Bulk Redirect áp lên /.well-known/*",
                         "Cloudflare cache 404/HTML cũ", "'Always Use HTTPS' + origin redirect → loop"],
            "warnings": ["Cloudflare có thể cache 404/HTML fallback cũ; Page/Redirect Rules có thể bắt /.well-known/*; "
                         "HTTP→HTTPS + www normalization có thể tạo loop."],
            "checklist": ["Không Page/Redirect Rule nào khớp /.well-known/*",
                          "Cache bypass hoặc purge cho path", "Không redirect loop (http/https, www)",
                          "Live recheck JSON hợp lệ"],
            "dev_note": "Với Cloudflare: review Page/Redirect/Transform Rules cho /.well-known/*; purge cache; tránh loop http↔https & www.",
        },
        "auth_md": {
            "where": "Origin phục vụ /auth.md text/markdown; purge Cloudflare cache sau khi publish.",
            "mistakes": ["Cache HTML cũ"], "warnings": ["Cloudflare cache có thể trả bản cũ/HTML."],
            "checklist": ["Origin trả markdown", "Purge cache /auth.md", "Recheck"],
            "dev_note": "Với Cloudflare: purge cache cho /auth.md sau khi publish.",
        },
        "link_headers": {
            "where": "Có thể set qua Transform Rules (Modify Response Header) ở edge, hoặc để origin set rồi đảm bảo CF không strip.",
            "mistakes": ["CF Transform Rule ghi đè/strip header"],
            "warnings": ["Cloudflare Transform Rules có thể can thiệp response header."],
            "checklist": ["Header xuất hiện sau CF", "curl -I qua domain CF", "Recheck"],
            "dev_note": "Với Cloudflare: set Link qua Transform Rules hoặc đảm bảo CF không strip header origin.",
        },
        "markdown": {
            "where": "Cần origin content-negotiate + Vary: Accept; cấu hình CF cache key tôn trọng Vary để không lẫn HTML/markdown.",
            "mistakes": ["CF cache bỏ qua Vary → trả nhầm HTML"],
            "warnings": ["Cloudflare cache có thể bỏ qua Vary: Accept và trả nhầm phiên bản."],
            "checklist": ["Origin negotiate đúng", "CF tôn trọng Vary hoặc bypass cache", "Recheck"],
            "dev_note": "Với Cloudflare: đảm bảo cache tôn trọng Vary: Accept cho markdown negotiation.",
        },
    },
}

# generic fallback for unknown stack / missing combo
_GENERIC = {
    "where": "Phục vụ file tại đúng path công khai, đúng content-type, KHÔNG redirect, không để middleware/auth bắt path.",
    "mistakes": ["Sai content-type", "Redirect/loop", "App routing trả HTML thay vì file"],
    "warnings": ["Middleware/app routing có thể trả HTML trang chủ thay vì file thật."],
    "checklist": ["Path trả 200", "Đúng content-type", "Không redirect/loop", "Live recheck hợp lệ"],
    "dev_note": "Phục vụ file trực tiếp tại path, đúng content-type, loại khỏi auth/redirect.",
}

_SITEMAP_GENERIC = {
    "where": "Tạo sitemap.xml hợp lệ tại /sitemap.xml và khai báo trong robots.txt (Sitemap:).",
    "mistakes": ["XML lỗi", "Quên khai báo trong robots.txt"],
    "warnings": [], "checklist": ["/sitemap.xml hợp lệ", "Khai báo trong robots.txt", "Recheck"],
    "dev_note": "Tạo sitemap.xml hợp lệ + khai báo trong robots.txt.",
}


def guidance(stack: str, key: str, site_url: str) -> dict:
    """Full stack-aware guidance for one issue key. Never empty (generic fallback)."""
    group = issue_group(key)
    sg = _G.get(stack, {})
    g = sg.get(group)
    if not g:
        g = _SITEMAP_GENERIC if group == "sitemap" else _GENERIC

    base = _base(site_url)
    path = _PATHS.get(key, "/")
    is_wellknown = path.startswith("/.well-known/") or path in ("/auth.md",)
    return {
        "stack": stack,
        "stack_label": STACK_LABELS.get(stack, stack),
        "group": group,
        "url": f"{base}{path}",
        "file_path": _fs_path(stack, key, path),
        "content_type": _CTYPE.get(key, "application/json"),
        "redirects_allowed": False if is_wellknown or key in ("robots_txt", "content_signal") else True,
        "middleware_bypass": is_wellknown,
        "where": g["where"],
        "common_mistakes": g.get("mistakes", []),
        "risk_warnings": g.get("warnings", []),
        "post_deploy_checklist": g.get("checklist", []),
        "dev_note": g.get("dev_note", _GENERIC["dev_note"]),
    }


def _fs_path(stack: str, key: str, path: str) -> str:
    """Suggested filesystem path / logical route per stack."""
    if key in ("link_headers", "markdown_negotiation"):
        return "(HTTP response header / middleware — không phải file)"
    if stack == "nextjs":
        return f"public{path}"
    if stack == "static":
        return f"<public_root>{path}"
    if stack in ("nginx", "wordpress"):
        return f"<web_root>{path}"
    return f"<public_root>{path}"


def assisted_note(stack: str, key: str, site_url: str) -> str:
    """One-line stack-aware deploy note appended to generated files."""
    g = guidance(stack, key, site_url)
    return f"[{STACK_LABELS.get(stack, stack)}] Đặt tại {g['file_path']} · {g['content_type']} · {g['dev_note']}"
