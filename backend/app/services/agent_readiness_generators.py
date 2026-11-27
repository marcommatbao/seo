"""
GenSeo AI — Agent Readiness File Generators
============================================
Produces production-ready DRAFT files for the Fix Center "Generated Files" tab,
plus the robots.txt Content-Signal patcher (append-only, never overwrites).

Each generator returns:
{
  "filename": "<deploy path>",
  "content": "<file body>",
  "content_type": "application/json | text/plain | text/markdown",
  "deploy_note": "<where + how to deploy>",
  "owner": "Developer | DevOps | SEO",
}

IMPORTANT: these are DRAFTS. We never claim auto-deploy unless the platform truly
supports writes (only WordPress, and not for these server-level files). The UI
offers copy/download + a deployment note.
"""
from __future__ import annotations

import json
from typing import Optional
from urllib.parse import urlparse


def _base(site_url: str) -> str:
    p = urlparse(site_url if "://" in site_url else f"https://{site_url}")
    return f"{p.scheme}://{p.netloc}"


def _host(site_url: str) -> str:
    return urlparse(_base(site_url)).netloc


# ════════════════════════════════════════════════════════════════════
#  ROBOTS.TXT CONTENT-SIGNAL PATCHER  (append-only)
# ════════════════════════════════════════════════════════════════════

CONTENT_SIGNAL_VALUES = {
    "ai-train": ["yes", "no"],
    "search": ["yes", "no"],
    "ai-input": ["yes", "no"],
}


def patch_robots_content_signal(
    current_robots: str,
    ai_train: str = "no",
    search: str = "yes",
    ai_input: str = "yes",
) -> dict:
    """
    Append Content-Signal directives to existing robots.txt WITHOUT touching
    existing rules. If a Content-Signal block already exists, it is replaced
    (not duplicated). Returns {original, patched, added_block, changed}.
    """
    current = (current_robots or "").rstrip()
    directive = (
        "# Content-Signal — added by GenSeo AI Agent Readiness\n"
        f"Content-Signal: ai-train={ai_train}, search={search}, ai-input={ai_input}"
    )

    lines = current.splitlines()
    out: list[str] = []
    skip_existing = False
    for ln in lines:
        low = ln.strip().lower()
        if low.startswith("# content-signal"):
            skip_existing = True
            continue
        if skip_existing and low.startswith("content-signal:"):
            skip_existing = False
            continue
        skip_existing = False
        if low.startswith("content-signal:"):
            continue  # drop any stray existing directive
        out.append(ln)

    body = "\n".join(out).rstrip()
    patched = (body + "\n\n" + directive + "\n") if body else (directive + "\n")
    return {
        "original": current_robots or "",
        "patched": patched,
        "added_block": directive,
        "changed": patched.strip() != (current_robots or "").strip(),
        "filename": "/robots.txt",
        "content_type": "text/plain",
        "deploy_note": (
            "Thay thế nội dung robots.txt hiện tại bằng phiên bản đã patch ở trên. "
            "Mọi rule cũ được giữ nguyên, chỉ thêm/cập nhật khối Content-Signal ở cuối. "
            "Với WordPress + Rank Math/Yoast: dán vào mục 'Edit robots.txt'."
        ),
    }


# ════════════════════════════════════════════════════════════════════
#  WELL-KNOWN FILE GENERATORS
# ════════════════════════════════════════════════════════════════════

def _json_file(path: str, obj: dict, note: str, owner: str = "Developer") -> dict:
    return {
        "filename": path,
        "content": json.dumps(obj, indent=2, ensure_ascii=False),
        "content_type": "application/json",
        "deploy_note": note,
        "owner": owner,
    }


def gen_api_catalog(site_url: str, opts: Optional[dict] = None) -> dict:
    base = _base(site_url)
    opts = opts or {}
    apis = opts.get("apis") or [
        {"name": "Public API", "base_path": "/api/v1",
         "spec": f"{base}/openapi.json"},
    ]
    obj = {
        "linkset": [{
            "anchor": base,
            "api-catalog": [
                {"href": a.get("spec", f"{base}/openapi.json"),
                 "title": a.get("name", "API"),
                 "type": "application/openapi+json"}
                for a in apis
            ],
        }],
    }
    return _json_file(
        "/.well-known/api-catalog", obj,
        "Đặt file tại /.well-known/api-catalog, trả về Content-Type: application/linkset+json. "
        "Theo RFC 9727. Cập nhật href trỏ tới OpenAPI spec thật của bạn.",
    )


def gen_openid_config(site_url: str, opts: Optional[dict] = None) -> dict:
    base = _base(site_url)
    o = opts or {}
    issuer = o.get("issuer") or base
    obj = {
        "issuer": issuer,
        "authorization_endpoint": o.get("authorization_endpoint") or f"{issuer}/oauth/authorize",
        "token_endpoint": o.get("token_endpoint") or f"{issuer}/oauth/token",
        "userinfo_endpoint": o.get("userinfo_endpoint") or f"{issuer}/oauth/userinfo",
        "jwks_uri": o.get("jwks_uri") or f"{issuer}/.well-known/jwks.json",
        "response_types_supported": ["code", "token", "id_token"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["RS256"],
        "scopes_supported": o.get("scopes") or ["openid", "profile", "email"],
        "token_endpoint_auth_methods_supported": ["client_secret_basic", "client_secret_post"],
    }
    return _json_file(
        "/.well-known/openid-configuration", obj,
        "Đặt tại /.well-known/openid-configuration. Cập nhật các endpoint cho khớp "
        "identity provider thật. Cần JWKS tại jwks_uri.",
    )


def gen_oauth_as(site_url: str, opts: Optional[dict] = None) -> dict:
    base = _base(site_url)
    o = opts or {}
    issuer = o.get("issuer") or base
    obj = {
        "issuer": issuer,
        "authorization_endpoint": o.get("authorization_endpoint") or f"{issuer}/oauth/authorize",
        "token_endpoint": o.get("token_endpoint") or f"{issuer}/oauth/token",
        "jwks_uri": o.get("jwks_uri") or f"{issuer}/.well-known/jwks.json",
        "registration_endpoint": o.get("registration_endpoint") or f"{issuer}/oauth/register",
        "scopes_supported": o.get("scopes") or ["read", "write"],
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "client_credentials", "refresh_token"],
        "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt"],
        "code_challenge_methods_supported": ["S256"],
    }
    return _json_file(
        "/.well-known/oauth-authorization-server", obj,
        "Đặt tại /.well-known/oauth-authorization-server (RFC 8414). PKCE (S256) "
        "được khuyến nghị cho agent. Cập nhật endpoint cho khớp OAuth server thật.",
    )


def gen_oauth_protected(site_url: str, opts: Optional[dict] = None) -> dict:
    base = _base(site_url)
    o = opts or {}
    resource = o.get("resource") or o.get("api_base") or base
    auth_server = o.get("authorization_server") or base
    obj = {
        "resource": resource,
        "authorization_servers": [auth_server],
        "scopes_supported": o.get("scopes") or ["read", "write"],
        "bearer_methods_supported": ["header"],
        "resource_documentation": f"{base}/auth.md",
    }
    return _json_file(
        "/.well-known/oauth-protected-resource", obj,
        "Đặt tại /.well-known/oauth-protected-resource (RFC 9728). Khai báo resource "
        "server này được bảo vệ bởi authorization_servers nào.",
    )


def gen_auth_md(site_url: str, opts: Optional[dict] = None) -> dict:
    base = _base(site_url)
    o = opts or {}
    if o.get("issuer"):
        base = o["issuer"]
    content = f"""# Authentication Guide for Agents

> Machine + human readable auth guide for **{_host(site_url)}**.

## Overview
This site exposes protected resources that require OAuth 2.1 access tokens.

## Discovery
- Authorization Server Metadata: `{base}/.well-known/oauth-authorization-server`
- Protected Resource Metadata: `{base}/.well-known/oauth-protected-resource`

## How to authenticate
1. Register a client at `{base}/oauth/register` (Dynamic Client Registration) or obtain credentials from the site owner.
2. Run the Authorization Code + PKCE (S256) flow against `{base}/oauth/authorize`.
3. Exchange the code at `{base}/oauth/token` for an access token.
4. Call protected endpoints with `Authorization: Bearer <token>`.

## Scopes
| Scope | Description |
|-------|-------------|
| read  | Read public + user data |
| write | Create / modify resources |

## Rate limits
Honor `RateLimit` / `Retry-After` response headers.

## Contact
For access issues, contact the site administrator.
"""
    return {
        "filename": "/auth.md",
        "content": content,
        "content_type": "text/markdown",
        "deploy_note": "Đặt tại root /auth.md, phục vụ Content-Type: text/markdown. "
                       "Sửa các bước cho khớp luồng auth thật của bạn.",
        "owner": "Developer",
    }


def gen_agent_skills(site_url: str, opts: Optional[dict] = None) -> dict:
    base = _base(site_url)
    opts = opts or {}
    skills = opts.get("skills") or [
        {"name": "search_content", "description": "Search site content",
         "endpoint": f"{base}/api/v1/search", "method": "GET"},
    ]
    obj = {
        "version": "1.0",
        "site": base,
        "skills": [
            {
                "name": s.get("name"),
                "description": s.get("description", ""),
                "endpoint": s.get("endpoint"),
                "method": s.get("method", "GET"),
                "auth": s.get("auth", "none"),
            }
            for s in skills
        ],
    }
    return _json_file(
        "/.well-known/agent-skills/index.json", obj,
        "Đặt tại /.well-known/agent-skills/index.json. Liệt kê các hành động agent có "
        "thể thực hiện. Cập nhật endpoint + auth cho khớp API thật.",
    )


def gen_mcp_server_card(site_url: str, opts: Optional[dict] = None) -> dict:
    base = _base(site_url)
    o = opts or {}
    obj = {
        "schema_version": "2025-06-18",
        "name": o.get("server_name") or _host(site_url),
        "description": o.get("description") or f"MCP server for {_host(site_url)}",
        "version": o.get("version") or "1.0.0",
        "url": o.get("url") or f"{base}/mcp",
        "transport": o.get("transport") or "streamable-http",
        "capabilities": {"tools": True, "resources": True, "prompts": False},
        "authentication": {
            "type": "oauth2",
            "authorization_server": f"{base}/.well-known/oauth-authorization-server",
        },
    }
    return _json_file(
        "/.well-known/mcp/server-card.json", obj,
        "Đặt tại /.well-known/mcp/server-card.json. Khai báo MCP server để agent kết "
        "nối. Cần triển khai MCP endpoint thật tại 'url'.",
    )


def gen_http_msg_sig(site_url: str, opts: Optional[dict] = None) -> dict:
    o = opts or {}
    obj = {
        "keys": [
            {
                "kty": "OKP",
                "crv": "Ed25519",
                "kid": o.get("kid") or "genseo-bot-key-1",
                "x": o.get("public_key") or "REPLACE_WITH_BASE64URL_PUBLIC_KEY",
                "use": "sig",
            }
        ],
        "purpose": "web-bot-auth",
    }
    return _json_file(
        "/.well-known/http-message-signatures-directory", obj,
        "Web Bot Auth (JWKS directory). Thay 'x' bằng public key Ed25519 base64url thật. "
        "Bot ký request bằng private key; server xác minh qua file này. "
        "Triển khai cần backend ký HTTP Message Signatures (RFC 9421).",
        owner="DevOps",
    )


def gen_link_headers(site_url: str, opts: Optional[dict] = None) -> dict:
    base = _base(site_url)
    snippet = (
        f'Link: <{base}/sitemap.xml>; rel="sitemap"\n'
        f'Link: <{base}/.well-known/api-catalog>; rel="api-catalog"\n'
        f'Link: <{base}/llms.txt>; rel="llms"'
    )
    nginx = (
        'add_header Link \'<%s/sitemap.xml>; rel="sitemap"\' always;\n'
        'add_header Link \'<%s/.well-known/api-catalog>; rel="api-catalog"\' always;'
        % (base, base)
    )
    return {
        "filename": "HTTP Link headers",
        "content": f"# Raw header values\n{snippet}\n\n# nginx\n{nginx}",
        "content_type": "text/plain",
        "deploy_note": "Thêm các Link header này vào response trang chủ (nginx/Apache/"
                       "framework middleware) để agent khám phá tài nguyên từ header.",
        "owner": "Developer",
    }


def gen_dns_aid(site_url: str, opts: Optional[dict] = None) -> dict:
    host = _host(site_url)
    base = _base(site_url)
    content = (
        f"# DNS records for Agent Interface Discovery (DNS-AID)\n\n"
        f"# TXT record at _agent.{host}\n"
        f'_agent.{host}.  IN  TXT  "aid=1; uri={base}/.well-known/agent-skills/index.json"\n\n'
        f"# TXT record at _mcp.{host}\n"
        f'_mcp.{host}.  IN  TXT  "v=mcp1; url={base}/mcp"\n'
    )
    return {
        "filename": "DNS records (TXT)",
        "content": content,
        "content_type": "text/plain",
        "deploy_note": "Thêm các bản ghi TXT này vào DNS zone của domain (Cloudflare / "
                       "nhà cung cấp DNS). Agent có thể khám phá interface qua DNS mà không "
                       "cần tải trang. Đây là cấu hình DNS, không phải file trên server.",
        "owner": "DevOps",
    }


def gen_llms_txt(site_url: str, opts: Optional[dict] = None) -> dict:
    """
    llms.txt — emerging (llmstxt.org) convention: a curated markdown index
    telling LLM/agent crawlers what a site is and which pages matter most,
    so they don't have to guess from raw HTML. Same DRAFT philosophy as every
    other generator in this file: we template real structure from real inputs
    (site_name/description/pages the user supplies), we never invent page
    titles or URLs — this codebase has no reliable field mapping an Article
    row to its live published URL (no slug/published_url column, only an
    opaque wp_post_id), so guessing a URL here would be exactly the kind of
    fabricated data this product refuses to ship. If the caller doesn't pass
    real pages, the output is an honest placeholder section the owner fills
    in with their own real top pages before deploying — never fake ones.
    """
    o = opts or {}
    host = _host(site_url)
    site_name = (o.get("site_name") or host or "Site").strip()
    description = (o.get("description") or "").strip()

    pages = o.get("pages") or []
    optional_pages = o.get("optional_pages") or []

    def _section(title: str, items: list, placeholder_note: str) -> str:
        if not items:
            return f"## {title}\n\n<!-- {placeholder_note} -->\n"
        lines = [f"## {title}", ""]
        for p in items:
            url = (p.get("url") or "").strip()
            label = (p.get("title") or url or "Untitled").strip()
            note = (p.get("description") or "").strip()
            if not url:
                continue
            lines.append(f"- [{label}]({url})" + (f": {note}" if note else ""))
        lines.append("")
        return "\n".join(lines)

    parts = [f"# {site_name}", ""]
    if description:
        parts += [f"> {description}", ""]
    else:
        parts += ["> <!-- Thêm 1-2 câu mô tả ngắn site này làm gì, cho ai. -->", ""]

    parts.append(_section(
        "Docs",
        pages,
        "Thêm các trang QUAN TRỌNG NHẤT của site thật (URL thật) — vd trang chủ, "
        "sản phẩm/dịch vụ chính, bài hướng dẫn cốt lõi. KHÔNG để trống khi deploy thật.",
    ))
    parts.append(_section(
        "Optional",
        optional_pages,
        "Các trang phụ, ít quan trọng hơn nhưng vẫn nên để agent biết tới (tuỳ chọn).",
    ))

    content = "\n".join(parts).rstrip() + "\n"

    return {
        "filename": "/llms.txt",
        "content": content,
        "content_type": "text/plain",
        "deploy_note": (
            "Đặt tại domain root: /llms.txt (Content-Type: text/plain hoặc text/markdown). "
            "QUAN TRỌNG: đây là bản DRAFT có cấu trúc đúng chuẩn llmstxt.org — bạn PHẢI tự điền "
            "URL thật của các trang quan trọng nhất (mục Docs) trước khi deploy, hệ thống không "
            "tự đoán URL vì không có dữ liệu URL bài viết thật đã publish đáng tin cậy. "
            "Đã có sẵn Link header rel=\"llms\" trỏ tới file này (xem generator 'link_headers')."
        ),
        "owner": "SEO",
    }


def gen_markdown_negotiation(site_url: str, opts: Optional[dict] = None) -> dict:
    content = """# Markdown Content Negotiation — implementation note

Goal: when an agent sends `Accept: text/markdown`, serve a clean markdown
version of the page instead of full HTML.

## Next.js (App Router)
```ts
// middleware.ts
export function middleware(req: Request) {
  const accept = req.headers.get('accept') || ''
  if (accept.includes('text/markdown')) {
    // rewrite to a /md/* route that renders markdown for the same content
    const url = new URL(req.url)
    url.pathname = '/md' + url.pathname
    return NextResponse.rewrite(url)
  }
}
```

## nginx (static .md mirror)
```nginx
location / {
  if ($http_accept ~* "text/markdown") {
    rewrite ^/(.*)$ /md/$1.md break;
  }
}
```

## Notes
- Set `Content-Type: text/markdown; charset=utf-8` on the markdown response.
- Add `Vary: Accept` so caches don't mix HTML/markdown.
- Optional but high-value for LLM comprehension.
"""
    return {
        "filename": "markdown-negotiation.md",
        "content": content,
        "content_type": "text/markdown",
        "deploy_note": "Hướng dẫn triển khai cho dev — chọn stack phù hợp (Next.js/nginx). "
                       "Không phải file deploy trực tiếp.",
        "owner": "Developer",
    }


# ════════════════════════════════════════════════════════════════════
#  REDIRECT SERVER-CONFIG HINTS  (Phase 2)
# ════════════════════════════════════════════════════════════════════
# Small, copy-pasteable guidance per redirect root-cause. We DON'T auto-apply
# server routing — these are review snippets for the responsible owner.

def redirect_config_hints(cause: str, site_url: str) -> dict:
    host = _host(site_url)

    nginx = (
        f"# Serve /.well-known/* directly, bypass app redirects\n"
        f"location ^~ /.well-known/ {{\n"
        f"    try_files $uri =404;        # no redirect, no auth\n"
        f"    default_type application/json;\n"
        f"}}"
    )
    nextjs = (
        "// middleware.ts — exclude /.well-known/* from auth/redirect logic\n"
        "export const config = {\n"
        "  matcher: ['/((?!_next|.well-known|favicon.ico).*)'],\n"
        "}\n"
        "// or early-return inside middleware():\n"
        "if (req.nextUrl.pathname.startsWith('/.well-known/')) return NextResponse.next()"
    )
    cloudflare = (
        "Cloudflare → Rules → Redirect/Page Rules:\n"
        f"• Tìm rule khớp {host}/.well-known/* hoặc www↔non-www\n"
        "• Thêm exception: Skip cho path bắt đầu /.well-known/\n"
        "• Bulk Redirects: bỏ /.well-known/* khỏi danh sách redirect\n"
        "• Tắt 'Always Use HTTPS' loop nếu origin cũng tự redirect https"
    )
    generic = (
        "App router (Express/Laravel/Django…):\n"
        "• Đăng ký route /.well-known/* TRƯỚC middleware auth\n"
        "• Trả file tĩnh 200, KHÔNG redirect về login/home\n"
        "• Đảm bảo chỉ MỘT lớp xử lý http→https và www canonical"
    )

    cause_specific = {
        "non_www_www_loop": f"Chọn 1 host chuẩn (vd https://{host}). Đảm bảo www → non-www (hoặc ngược lại) chỉ redirect MỘT chiều, không để đích tự redirect lại.",
        "http_https_loop": "Chỉ redirect http→https ở MỘT nơi (CDN/edge). Origin app đừng redirect lại — gây vòng lặp.",
        "trailing_slash_normalization": "Thống nhất 1 dạng URL (có hoặc không dấu /) ở 1 lớp duy nhất.",
        "auth_middleware_wellknown": "Loại trừ /.well-known/* khỏi middleware auth (xem snippet Next.js/Generic). Agent cần đọc file này KHÔNG cần đăng nhập.",
        "cloudflare_or_waf_block": "WAF đang chặn bot. Whitelist user-agent agent hoặc tắt challenge cho /.well-known/*.",
        "reverse_proxy_or_middleware": "Thêm location block phục vụ /.well-known/* trực tiếp (xem snippet nginx).",
    }

    return {
        "cause": cause,
        "fix_area": (cause_specific.get(cause)
                     or "Rà soát thứ tự rule redirect ở proxy + app cho /.well-known/*."),
        "snippets": [
            {"layer": "nginx / reverse proxy", "lang": "nginx", "code": nginx},
            {"layer": "Next.js middleware", "lang": "ts", "code": nextjs},
            {"layer": "Cloudflare / Page Rules", "lang": "text", "code": cloudflare},
            {"layer": "Generic app router", "lang": "text", "code": generic},
        ],
        "note": "Đây là gợi ý review — tool KHÔNG tự sửa routing server của bạn.",
    }


# ════════════════════════════════════════════════════════════════════
#  REGISTRY  — generator_key → function
# ════════════════════════════════════════════════════════════════════

GENERATORS = {
    "api_catalog": gen_api_catalog,
    "openid_config": gen_openid_config,
    "oauth_as": gen_oauth_as,
    "oauth_protected": gen_oauth_protected,
    "auth_md": gen_auth_md,
    "agent_skills": gen_agent_skills,
    "mcp_server_card": gen_mcp_server_card,
    "http_msg_sig": gen_http_msg_sig,
    "link_headers": gen_link_headers,
    "dns_aid": gen_dns_aid,
    "markdown_negotiation": gen_markdown_negotiation,
    "llms_txt": gen_llms_txt,
}


def generate(generator_key: str, site_url: str, opts: Optional[dict] = None) -> dict:
    fn = GENERATORS.get(generator_key)
    if not fn:
        raise ValueError(f"Unknown generator: {generator_key}")
    return fn(site_url, opts)


# Form fields per generator (drives the form-based UI). Empty = no inputs needed.
GENERATOR_FIELDS: dict[str, list[dict]] = {
    "api_catalog": [{"name": "api_base", "label": "API base URL", "placeholder": "https://site.com/api/v1"}],
    "openid_config": [
        {"name": "issuer", "label": "Issuer URL", "placeholder": "https://site.com"},
        {"name": "authorization_endpoint", "label": "Authorization endpoint", "placeholder": "https://site.com/oauth/authorize"},
        {"name": "token_endpoint", "label": "Token endpoint", "placeholder": "https://site.com/oauth/token"},
        {"name": "jwks_uri", "label": "JWKS URI", "placeholder": "https://site.com/.well-known/jwks.json"},
    ],
    "oauth_as": [
        {"name": "issuer", "label": "Issuer URL", "placeholder": "https://site.com"},
        {"name": "authorization_endpoint", "label": "Authorization endpoint", "placeholder": "https://site.com/oauth/authorize"},
        {"name": "token_endpoint", "label": "Token endpoint", "placeholder": "https://site.com/oauth/token"},
        {"name": "jwks_uri", "label": "JWKS URI", "placeholder": "https://site.com/.well-known/jwks.json"},
    ],
    "oauth_protected": [
        {"name": "resource", "label": "Resource (API base)", "placeholder": "https://site.com/api"},
        {"name": "authorization_server", "label": "Authorization server", "placeholder": "https://site.com"},
    ],
    "auth_md": [{"name": "issuer", "label": "Base URL", "placeholder": "https://site.com"}],
    "mcp_server_card": [
        {"name": "server_name", "label": "Server name", "placeholder": "my-site"},
        {"name": "version", "label": "Version", "placeholder": "1.0.0"},
        {"name": "url", "label": "MCP URL", "placeholder": "https://site.com/mcp"},
    ],
    "http_msg_sig": [
        {"name": "kid", "label": "Key ID", "placeholder": "genseo-bot-key-1"},
        {"name": "public_key", "label": "Public key (base64url Ed25519)", "placeholder": "MCowBQYDK2..."},
    ],
    "agent_skills": [],
    "link_headers": [],
    "dns_aid": [],
    "markdown_negotiation": [],
    "llms_txt": [
        {"name": "site_name", "label": "Tên site", "placeholder": "Mắt Bão Invoice"},
        {"name": "description", "label": "Mô tả ngắn (1-2 câu)", "placeholder": "Nền tảng xuất hoá đơn điện tử cho doanh nghiệp..."},
    ],
}

# When is each generated file actually needed? (drives relevance labels in UI)
GENERATOR_RELEVANCE: dict[str, str] = {
    "api_catalog": "api",           # useful if site has APIs
    "openid_config": "auth",
    "oauth_as": "auth",
    "oauth_protected": "auth",
    "auth_md": "agent",
    "agent_skills": "agent",
    "mcp_server_card": "agent",
    "http_msg_sig": "advanced",
    "link_headers": "content",      # high practical value
    "dns_aid": "advanced",
    "markdown_negotiation": "content",
    "llms_txt": "content",          # high practical value — emerging GEO standard, 2026
}
