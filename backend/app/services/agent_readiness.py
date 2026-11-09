"""
GenSeo AI — Agent Readiness Auditor  ★  AI Accessibility & Agent Readiness
==========================================================================
Site-level scan that evaluates how ready a website is for AI agents / crawlers,
then attaches REMEDIATION metadata to every finding so the Fix Center can route
each issue: AUDIT → EXPLAIN → FIX ROUTE → EXECUTE / EXPORT FIX.

Design notes
------------
- Runs ONCE per audit (site-level), not per page.
- Every check returns a result dict with `status` (pass/warning/error/
  informational) PLUS full remediation metadata. The full checklist (incl.
  passes) is stored on the session (`agent_readiness_report`) so the UI can show
  a complete picture; only non-pass checks are persisted as AuditIssue rows so
  they flow into the normal issues list + counts + Fix Center.
- No check ever raises: network/parse failures degrade to "warning" so the audit
  never crashes on a hostile/slow endpoint.
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.services.web_scraper import block_private_targets

logger = logging.getLogger(__name__)

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
AGENT_UA = "Mozilla/5.0 (compatible; GenSeoAgentBot/1.0; +https://genseo.ai/agent)"
_TIMEOUT = httpx.Timeout(12.0, connect=6.0)
_MAX_REDIRECTS = 8


# ════════════════════════════════════════════════════════════════════
#  PRIORITY TIERS  — don't scare content sites with enterprise-only items
# ════════════════════════════════════════════════════════════════════
# high_value        → matters now for almost every site
# api_dependent     → only useful if the site exposes APIs
# advanced_optional → forward-looking / agent-native, optional for most
# commerce_only     → only relevant to e-commerce / transactional sites


def _norm_base(site_url: str) -> str:
    """Return scheme://host (no trailing slash)."""
    p = urlparse(site_url if "://" in site_url else f"https://{site_url}")
    return f"{p.scheme}://{p.netloc}"


# ════════════════════════════════════════════════════════════════════
#  REDIRECT DIAGNOSTICS  — capture the full chain + likely cause
# ════════════════════════════════════════════════════════════════════

async def trace_redirects(
    url: str, client: httpx.AsyncClient, max_hops: int = _MAX_REDIRECTS
) -> dict:
    """
    Manually follow redirects to capture the full chain + diagnose the cause.
    Returns: {chain: [{url, status, location}], final_status, final_url,
              loop, hops, likely_cause}
    """
    chain: list[dict] = []
    seen: set[str] = set()
    current = url
    loop = False
    final_status: Optional[int] = None

    for _ in range(max_hops + 1):
        if current in seen:
            loop = True
            break
        seen.add(current)
        try:
            resp = await client.get(
                current,
                headers={"User-Agent": BROWSER_UA},
                follow_redirects=False,
            )
        except Exception as exc:  # noqa: BLE001
            chain.append({"url": current, "status": None, "location": None,
                          "error": str(exc)[:120]})
            final_status = None
            break

        loc = resp.headers.get("location")
        status = resp.status_code
        chain.append({"url": current, "status": status, "location": loc})
        final_status = status

        if status in (301, 302, 303, 307, 308) and loc:
            # resolve relative redirect targets
            current = str(httpx.URL(current).join(loc))
            continue
        break

    likely_cause = _diagnose_redirect_cause(chain, loop, url)
    return {
        "requested_url": url,
        "chain": chain,
        "hops": len(chain),
        "loop": loop,
        "final_status": final_status,
        "final_url": chain[-1]["url"] if chain else url,
        "likely_cause": likely_cause,
    }


def _diagnose_redirect_cause(chain: list[dict], loop: bool, original: str) -> str:
    """Heuristic root-cause from a redirect chain."""
    if not chain:
        return "no_response"
    hosts = [urlparse(h["url"]).netloc for h in chain]
    schemes = [urlparse(h["url"]).scheme for h in chain]
    paths = [urlparse(h["url"]).path for h in chain]
    is_wellknown = "/.well-known/" in (urlparse(original).path or "")

    # Auth middleware intercepting a well-known path → redirect to login/auth
    locs = " ".join((h.get("location") or "") + " " + h["url"] for h in chain).lower()
    if is_wellknown and any(k in locs for k in ("/login", "/signin", "/auth", "sso", "account/login")):
        return "auth_middleware_wellknown"

    if loop or len(chain) > _MAX_REDIRECTS:
        # classify the loop
        if any(h.startswith("www.") for h in hosts) and any(
            not h.startswith("www.") for h in hosts
        ):
            return "non_www_www_loop"
        if "http" in schemes and "https" in schemes:
            return "http_https_loop"
        # trailing slash flip-flop
        norm = [p.rstrip("/") for p in paths]
        if len(set(norm)) == 1 and len(set(paths)) > 1:
            return "trailing_slash_normalization"
        return "redirect_loop_generic"

    final = chain[-1]
    if final.get("status") in (403, 503) or final.get("error"):
        # Cloudflare / WAF challenge pages commonly 403/503 on bots
        return "cloudflare_or_waf_block"
    if final.get("status") == 404:
        return "endpoint_not_implemented"
    return "ok" if final.get("status") and final["status"] < 400 else "reverse_proxy_or_middleware"


REDIRECT_CAUSE_LABELS = {
    "non_www_www_loop": "Vòng lặp non-www ↔ www (cấu hình redirect host)",
    "http_https_loop": "Vòng lặp http ↔ https (SSL/redirect chồng nhau)",
    "trailing_slash_normalization": "Lặp do chuẩn hoá dấu / cuối URL",
    "redirect_loop_generic": "Vòng lặp redirect (rule chồng chéo)",
    "cloudflare_or_waf_block": "Cloudflare / WAF chặn bot (403/503)",
    "endpoint_not_implemented": "Endpoint chưa được tạo (404)",
    "reverse_proxy_or_middleware": "Reverse proxy / nginx / middleware redirect",
    "auth_middleware_wellknown": "App auth middleware chặn /.well-known/* (redirect về login)",
    "no_response": "Không phản hồi",
    "ok": "Bình thường",
}

# Which config layer to look at for each cause + a one-line area hint
REDIRECT_FIX_AREA = {
    "non_www_www_loop": "Host canonical redirect (DNS/CDN/server) — chọn 1 host chuẩn, đừng để www trỏ ngược về chính nó",
    "http_https_loop": "SSL/TLS termination — chỉ redirect http→https MỘT lần ở edge, app đừng redirect lại",
    "trailing_slash_normalization": "URL normalization — thống nhất có/không dấu / ở 1 lớp duy nhất",
    "redirect_loop_generic": "Rule redirect chồng chéo — rà soát thứ tự rule ở proxy + app",
    "cloudflare_or_waf_block": "Cloudflare/WAF — whitelist bot hoặc tắt challenge cho /.well-known/*",
    "endpoint_not_implemented": "Chưa có file — tạo file tĩnh tại path (xem Generated Files)",
    "reverse_proxy_or_middleware": "Reverse proxy / nginx location block cho /.well-known/*",
    "auth_middleware_wellknown": "App router/middleware — loại trừ /.well-known/* khỏi auth redirect",
}


# ════════════════════════════════════════════════════════════════════
#  LOW-LEVEL FETCH
# ════════════════════════════════════════════════════════════════════

async def _fetch(client: httpx.AsyncClient, url: str, ua: str = BROWSER_UA) -> dict:
    """GET with redirect trace. Returns {ok, status, text, headers, redirect}."""
    try:
        redirect = await trace_redirects(url, client)
        final_status = redirect["final_status"]
        text, headers = "", {}
        if final_status and final_status < 400 and not redirect["loop"]:
            resp = await client.get(
                url, headers={"User-Agent": ua}, follow_redirects=True
            )
            text = resp.text[:20000]
            headers = {k.lower(): v for k, v in resp.headers.items()}
            final_status = resp.status_code
        return {
            "ok": bool(final_status and final_status < 400 and not redirect["loop"]),
            "status": final_status,
            "text": text,
            "headers": headers,
            "redirect": redirect,
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": None, "text": "", "headers": {},
                "redirect": {"chain": [], "loop": False, "likely_cause": "no_response",
                             "requested_url": url}, "error": str(exc)[:120]}


# ════════════════════════════════════════════════════════════════════
#  RESULT BUILDER
# ════════════════════════════════════════════════════════════════════

def _result(
    key: str, title: str, status: str, endpoint: str, severity: str,
    explanation: str, why: str, fix_availability: str, fix_owner: str,
    fix_route: str, fix_mode: str, cta: str, priority_tier: str,
    generator_key: str = "", meta: Optional[dict] = None,
) -> dict:
    return {
        "key": key,
        "issue_type": f"agent_{key}",
        "category": "agent_readiness",
        "title": title,
        "status": status,                 # pass | warning | error | informational
        "severity": severity,             # critical | high | medium | low
        "affected_endpoint": endpoint,
        "explanation": explanation,
        "why_it_matters": why,
        "fix_availability": fix_availability,
        "fix_owner": fix_owner,
        "fix_route": fix_route,
        "fix_mode": fix_mode,
        "next_action_cta": cta,
        "priority_tier": priority_tier,
        "generator_key": generator_key,
        "remediation_meta": meta or {},
    }


# ════════════════════════════════════════════════════════════════════
#  INDIVIDUAL CHECKS
# ════════════════════════════════════════════════════════════════════

async def _check_robots(client, base) -> tuple[dict, dict]:
    """robots.txt availability + Content-Signal directives. Returns (robots_result, content_signal_result)."""
    url = f"{base}/robots.txt"
    r = await _fetch(client, url)
    text = r.get("text", "") or ""

    if not r["ok"] or r["status"] == 404 or not text.strip():
        robots = _result(
            "robots_txt", "robots.txt", "error", url, "high",
            "Website không có robots.txt — agent/crawler không có hướng dẫn truy cập.",
            "robots.txt là điểm khởi đầu mọi crawler/agent đọc trước tiên. Thiếu nó, "
            "agent phải đoán, và bạn mất khả năng khai báo sitemap + Content-Signal.",
            "can_fix_in_tool", "SEO",
            "SEO Audit → Agent Readiness → Bot Access Control → Robots.txt Fixer",
            "auto_fix", "Fix robots.txt", "high_value",
            generator_key="robots_txt",
            meta={"redirect": r.get("redirect")},
        )
        # content-signal can't exist without robots.txt
        cs = _result(
            "content_signal", "Content-Signal directives", "warning", url, "medium",
            "Chưa có robots.txt nên cũng chưa khai báo Content-Signal (ai-train / search / ai-input).",
            "Content-Signal cho phép bạn nói rõ AI được dùng nội dung để TRAIN hay chỉ để "
            "trả lời (ai-input) — kiểm soát cách AI engine dùng nội dung của bạn.",
            "can_fix_in_tool", "SEO",
            "SEO Audit → Agent Readiness → Bot Access Control → Robots.txt Fixer",
            "auto_fix", "Add Content-Signal", "high_value",
            generator_key="content_signal",
            meta={"robots_present": False},
        )
        return robots, cs

    robots = _result(
        "robots_txt", "robots.txt", "pass", url, "low",
        "robots.txt tồn tại và phản hồi 200.",
        "robots.txt là điểm khởi đầu mọi crawler/agent.",
        "informational_only", "SEO", "SEO Audit → Agent Readiness",
        "external_instruction", "View robots.txt", "high_value",
        meta={"has_sitemap_line": "sitemap:" in text.lower()},
    )

    has_cs = "content-signal" in text.lower()
    if has_cs:
        cs = _result(
            "content_signal", "Content-Signal directives", "pass", url, "low",
            "robots.txt đã khai báo Content-Signal.",
            "Bạn đã kiểm soát cách AI dùng nội dung (train/search/ai-input).",
            "informational_only", "SEO", "SEO Audit → Agent Readiness",
            "external_instruction", "Review Content-Signal", "high_value",
            meta={"robots_present": True},
        )
    else:
        cs = _result(
            "content_signal", "Content-Signal directives", "warning", url, "medium",
            "robots.txt có nhưng CHƯA khai báo Content-Signal — chưa kiểm soát AI train/search/ai-input.",
            "Content-Signal cho phép bạn nói rõ AI được TRAIN hay chỉ trả lời từ nội dung của bạn. "
            "Đây là tín hiệu quan trọng nhất cho AI accessibility hiện nay.",
            "can_fix_in_tool", "SEO",
            "SEO Audit → Agent Readiness → Bot Access Control → Robots.txt Fixer",
            "copy_snippet", "Add Content-Signal", "high_value",
            generator_key="content_signal",
            meta={"robots_present": True, "current_robots": text[:4000]},
        )
    return robots, cs


async def _check_sitemap(client, base, robots_text: str) -> dict:
    url = f"{base}/sitemap.xml"
    r = await _fetch(client, url)
    has_robots_line = "sitemap:" in (robots_text or "").lower()
    if r["ok"] and ("<urlset" in r["text"].lower() or "<sitemapindex" in r["text"].lower()):
        return _result(
            "sitemap", "XML Sitemap", "pass", url, "low",
            "Sitemap tồn tại và hợp lệ.",
            "Sitemap giúp agent khám phá toàn bộ URL nhanh, không phải crawl mò.",
            "informational_only", "SEO", "SEO Audit → Agent Readiness",
            "external_instruction", "View sitemap", "high_value",
        )
    return _result(
        "sitemap", "XML Sitemap", "error" if not has_robots_line else "warning",
        url, "high",
        "Không tìm thấy sitemap.xml hợp lệ tại /sitemap.xml" +
        ("" if has_robots_line else " và robots.txt cũng không khai báo Sitemap:"),
        "Thiếu sitemap, agent có thể bỏ sót nhiều trang, đặc biệt trang sâu / ít internal link.",
        "guided_fix_only", "SEO",
        "SEO Audit → Fix Center → Developer Tasks → Content Discovery",
        "export_config", "Export dev task", "high_value",
        meta={"redirect": r.get("redirect")},
    )


async def _check_link_headers(client, base) -> dict:
    url = base + "/"
    r = await _fetch(client, url)
    link_hdr = r.get("headers", {}).get("link", "")
    if link_hdr:
        return _result(
            "link_headers", "HTTP Link headers", "pass", url, "low",
            "Trang chủ trả về HTTP Link header để hỗ trợ discovery.",
            "Link headers giúp agent khám phá tài nguyên (sitemap, api-catalog, alternate) ngay từ header.",
            "informational_only", "Developer", "SEO Audit → Agent Readiness",
            "external_instruction", "Review Link headers", "advanced_optional",
        )
    return _result(
        "link_headers", "HTTP Link headers", "informational", url, "low",
        "Trang chủ không có HTTP Link header cho discovery.",
        "Link headers (rel=\"sitemap\", rel=\"api-catalog\") là cách nhẹ để agent khám phá tài nguyên "
        "mà không cần parse HTML.",
        "can_generate_fix", "Developer",
        "SEO Audit → Fix Center → Generated Files → HTTP Headers",
        "copy_snippet", "Generate Link headers", "advanced_optional",
        generator_key="link_headers",
    )


async def _check_llms_txt(client, base) -> dict:
    """Real HTTP check: does /llms.txt actually exist and look like a real
    llms.txt (llmstxt.org — starts with a markdown H1), not just any 200."""
    url = f"{base}/llms.txt"
    r = await _fetch(client, url)
    text = (r.get("text") or "").strip()
    if r["ok"] and text.startswith("#"):
        return _result(
            "llms_txt", "llms.txt", "pass", url, "low",
            "llms.txt tồn tại tại domain root, đúng định dạng markdown.",
            "llms.txt (chuẩn llmstxt.org) giúp AI/LLM crawler hiểu nhanh site này là gì và "
            "trang nào quan trọng nhất, thay vì phải tự suy luận từ HTML.",
            "informational_only", "SEO", "SEO Audit → Agent Readiness",
            "external_instruction", "View llms.txt", "high_value",
        )
    return _result(
        "llms_txt", "llms.txt", "informational", url, "low",
        "Chưa có file llms.txt tại domain root (hoặc không đúng định dạng markdown).",
        "llms.txt là chuẩn đang nổi năm 2026 cho GEO — một markdown ngắn liệt kê các trang "
        "quan trọng nhất để AI/LLM crawler đọc thẳng, không cần tự suy luận từ HTML.",
        "can_generate_fix", "SEO",
        "SEO Audit → Fix Center → Generated Files → llms.txt",
        "copy_snippet", "Generate llms.txt", "high_value",
        generator_key="llms_txt",
    )


async def _check_markdown_negotiation(client, base) -> dict:
    """Agents may request text/markdown. Best-effort detection."""
    url = base + "/"
    try:
        resp = await client.get(
            url, headers={"User-Agent": AGENT_UA, "Accept": "text/markdown"},
            follow_redirects=True,
        )
        ctype = resp.headers.get("content-type", "").lower()
        if "markdown" in ctype or "text/plain" in ctype:
            return _result(
                "markdown_negotiation", "Markdown content negotiation", "pass", url, "low",
                "Site phục vụ markdown khi agent yêu cầu (Accept: text/markdown).",
                "Markdown sạch giúp LLM đọc nội dung chính xác hơn HTML nhiều noise.",
                "informational_only", "Developer", "SEO Audit → Agent Readiness",
                "external_instruction", "Review negotiation", "advanced_optional",
            )
    except Exception:  # noqa: BLE001
        pass
    return _result(
        "markdown_negotiation", "Markdown content negotiation", "informational", url, "low",
        "Site chưa hỗ trợ trả markdown cho agent (Accept: text/markdown).",
        "Cho phép agent lấy markdown thay vì HTML giúp LLM hiểu nội dung tốt hơn. "
        "Tuỳ chọn nâng cao, không bắt buộc cho site nội dung.",
        "guided_fix_only", "Developer",
        "SEO Audit → Fix Center → Developer Tasks → Content Negotiation",
        "external_instruction", "View implementation note", "advanced_optional",
        generator_key="markdown_negotiation",
    )


# --- well-known endpoints: (key, path, title, severity, why, generator, route, mode, cta, owner, tier, availability) ---
_WELLKNOWN = [
    dict(key="api_catalog", path="/.well-known/api-catalog",
         title="API Catalog (/.well-known/api-catalog)", severity="medium",
         why="api-catalog (RFC 9727) liệt kê các API endpoint để agent tự khám phá và gọi đúng.",
         generator="api_catalog", tier="api_dependent",
         route="SEO Audit → Fix Center → Generated Files → API Discovery",
         mode="form_based_generate", cta="Generate API Catalog", owner="Developer",
         availability="can_generate_fix"),
    dict(key="openid_config", path="/.well-known/openid-configuration",
         title="OpenID Configuration", severity="medium",
         why="OIDC discovery cho phép agent xác thực người dùng qua chuẩn OpenID Connect.",
         generator="openid_config", tier="api_dependent",
         route="SEO Audit → Fix Center → Generated Files → Auth Discovery",
         mode="form_based_generate", cta="Generate OIDC metadata", owner="Developer",
         availability="can_generate_fix"),
    dict(key="oauth_as", path="/.well-known/oauth-authorization-server",
         title="OAuth Authorization Server", severity="medium",
         why="OAuth AS metadata (RFC 8414) để agent biết cách lấy token truy cập API có bảo vệ.",
         generator="oauth_as", tier="api_dependent",
         route="SEO Audit → Fix Center → Generated Files → Auth Discovery",
         mode="form_based_generate", cta="Generate OAuth metadata", owner="Developer",
         availability="can_generate_fix"),
    dict(key="oauth_protected", path="/.well-known/oauth-protected-resource",
         title="OAuth Protected Resource", severity="low",
         why="Khai báo resource server (RFC 9728) để agent biết endpoint nào cần token nào.",
         generator="oauth_protected", tier="api_dependent",
         route="SEO Audit → Fix Center → Generated Files → Auth Discovery",
         mode="form_based_generate", cta="Generate Protected Resource", owner="Developer",
         availability="can_generate_fix"),
    dict(key="auth_md", path="/auth.md",
         title="auth.md (agent auth guide)", severity="low",
         why="auth.md mô tả bằng ngôn ngữ tự nhiên cách agent xác thực với site của bạn.",
         generator="auth_md", tier="advanced_optional",
         route="SEO Audit → Fix Center → Generated Files → Auth Discovery",
         mode="form_based_generate", cta="Create auth.md", owner="Developer",
         availability="can_generate_fix"),
    dict(key="agent_skills", path="/.well-known/agent-skills/index.json",
         title="Agent Skills index", severity="low",
         why="agent-skills/index.json công bố các 'skill' (hành động) mà agent có thể thực hiện trên site.",
         generator="agent_skills", tier="advanced_optional",
         route="SEO Audit → Fix Center → Generated Files → Agent Discovery",
         mode="form_based_generate", cta="Generate Agent Skills", owner="Developer",
         availability="can_generate_fix"),
    dict(key="mcp_server_card", path="/.well-known/mcp/server-card.json",
         title="MCP Server Card", severity="low",
         why="server-card.json khai báo MCP server để agent kết nối qua Model Context Protocol.",
         generator="mcp_server_card", tier="advanced_optional",
         route="SEO Audit → Fix Center → Generated Files → Agent Discovery",
         mode="form_based_generate", cta="Generate MCP Server Card", owner="Developer",
         availability="can_generate_fix"),
    dict(key="http_msg_sig", path="/.well-known/http-message-signatures-directory",
         title="HTTP Message Signatures (Web Bot Auth)", severity="low",
         why="JWKS directory cho Web Bot Auth — cho phép xác minh chữ ký request của bot hợp lệ.",
         generator="http_msg_sig", tier="advanced_optional",
         route="SEO Audit → Fix Center → Developer Tasks → Well-known Files",
         mode="export_config", cta="Export JWKS config", owner="DevOps",
         availability="can_generate_fix"),
]


async def _check_wellknown(client, base, spec: dict) -> dict:
    url = base + spec["path"]
    r = await _fetch(client, url)
    redirect = r.get("redirect", {})
    final_status = redirect.get("final_status")
    # Redirect INTEGRITY problem = a genuine loop, OR a long chain that ends BROKEN
    # (>=400/no response). A well-known path that simply redirects to a valid 200
    # page (homepage catch-all) is NOT a redirect error — it just means the endpoint
    # isn't implemented → handled by the "absent" branch below (don't over-flag).
    broken_final = (final_status is None) or (final_status is not None and final_status >= 400)
    if redirect.get("loop") or (redirect.get("hops", 0) > 3 and broken_final):
        cause = redirect.get("likely_cause", "redirect_loop_generic")
        return _result(
            spec["key"], spec["title"], "error", url,
            "high" if spec["tier"] == "high_value" else "medium",
            f"Redirect lỗi trên {spec['path']} — {REDIRECT_CAUSE_LABELS.get(cause, cause)}.",
            spec["why"] + " Redirect loop khiến agent không truy cập được endpoint này.",
            "guided_fix_only", "DevOps",
            "SEO Audit → Fix Center → Developer Tasks → Redirect Fixes",
            "external_instruction", "View redirect chain", spec["tier"],
            generator_key=spec["generator"],
            meta={"redirect": redirect, "likely_cause": cause,
                  "likely_cause_label": REDIRECT_CAUSE_LABELS.get(cause, cause)},
        )
    # True "present" = 200 AND it didn't redirect away to another path (e.g. homepage
    # catch-all). A path that 200s only after redirecting to "/" is NOT the file.
    final_url = redirect.get("final_url") or url
    final_path = urlparse(final_url).path.rstrip("/")
    stayed = final_path.endswith(spec["path"].rstrip("/"))
    if r["ok"] and stayed:
        return _result(
            spec["key"], spec["title"], "pass", url, "low",
            f"{spec['path']} tồn tại và phản hồi 200.", spec["why"],
            "informational_only", spec["owner"], "SEO Audit → Agent Readiness",
            "external_instruction", "Review", spec["tier"],
        )
    # Absent (404, or redirected away to homepage) — for content sites many of these
    # are optional → informational, but still routed (never a dead-end).
    status = "informational" if spec["tier"] in ("api_dependent", "advanced_optional") else "warning"
    return _result(
        spec["key"], spec["title"], status, url, spec["severity"],
        f"Không tìm thấy {spec['path']} (HTTP {r.get('status')}).",
        spec["why"],
        spec["availability"], spec["owner"], spec["route"], spec["mode"],
        spec["cta"], spec["tier"], generator_key=spec["generator"],
        meta={"redirect": redirect},
    )


async def _check_dns_aid(client, base) -> dict:
    """DNS-based Agent Interface Discovery — best-effort via DNS-over-HTTPS TXT lookup."""
    host = urlparse(base).netloc.split(":")[0]
    found = False
    records: list[str] = []
    for name in (f"_agent.{host}", f"_mcp.{host}", host):
        try:
            resp = await client.get(
                "https://cloudflare-dns.com/dns-query",
                params={"name": name, "type": "TXT"},
                headers={"accept": "application/dns-json"},
            )
            data = resp.json()
            for ans in data.get("Answer", []) or []:
                txt = ans.get("data", "")
                if any(k in txt.lower() for k in ("agent", "mcp", "aid=", "_aid")):
                    found = True
                    records.append(txt[:120])
        except Exception:  # noqa: BLE001
            continue
    if found:
        return _result(
            "dns_aid", "DNS-based discovery (DNS-AID)", "pass",
            f"TXT {host}", "low",
            "Phát hiện TXT record liên quan agent/MCP discovery.",
            "DNS-AID cho phép agent khám phá interface ngay từ DNS, không cần tải trang.",
            "informational_only", "DevOps", "SEO Audit → Agent Readiness",
            "external_instruction", "Review DNS records", "advanced_optional",
            meta={"records": records},
        )
    return _result(
        "dns_aid", "DNS-based discovery (DNS-AID)", "informational",
        f"TXT {host}", "low",
        "Không có TXT record cho agent/MCP discovery.",
        "DNS-AID là cách nâng cao để agent khám phá interface qua DNS. Tuỳ chọn, "
        "chủ yếu cho site có API/agent endpoint.",
        "external_fix_required", "DevOps",
        "SEO Audit → Fix Center → Developer Tasks → DNS Discovery",
        "external_instruction", "View required DNS records", "advanced_optional",
        generator_key="dns_aid",
        meta={"host": host},
    )


# ════════════════════════════════════════════════════════════════════
#  PRIORITY / IMPACT ENGINE  (Phase 2)
# ════════════════════════════════════════════════════════════════════
# Per-check static profile. relevance_kind decides when an item matters:
#   all → always essential · content → content sites · api → needs APIs
#   auth → needs auth/APIs · agent → agent platforms · advanced → always optional
_PHASE2: dict[str, dict] = {
    "robots_txt":          {"effort": "low",    "impact": "high",   "kind": "all"},
    "content_signal":      {"effort": "low",    "impact": "high",   "kind": "all"},
    "sitemap":             {"effort": "medium", "impact": "high",   "kind": "all"},
    "link_headers":        {"effort": "low",    "impact": "medium", "kind": "content"},
    "markdown_negotiation":{"effort": "high",   "impact": "medium", "kind": "content"},
    "api_catalog":         {"effort": "medium", "impact": "medium", "kind": "api"},
    "openid_config":       {"effort": "high",   "impact": "medium", "kind": "auth"},
    "oauth_as":            {"effort": "high",   "impact": "medium", "kind": "auth"},
    "oauth_protected":     {"effort": "medium", "impact": "low",    "kind": "auth"},
    "auth_md":             {"effort": "low",    "impact": "low",    "kind": "agent"},
    "agent_skills":        {"effort": "medium", "impact": "low",    "kind": "agent"},
    "mcp_server_card":     {"effort": "high",   "impact": "low",    "kind": "agent"},
    "http_msg_sig":        {"effort": "high",   "impact": "low",    "kind": "advanced"},
    "dns_aid":             {"effort": "medium", "impact": "low",    "kind": "advanced"},
}

_IMPACT_ORDER = {"low": 0, "medium": 1, "high": 2}


def _relevance_for_site(kind: str, flags: dict) -> str:
    """essential | useful | optional | not_relevant — given site type flags."""
    if kind == "all":
        return "essential"
    if kind == "content":
        return "essential" if flags.get("content_only") else "useful"
    if kind == "api":
        return "useful" if flags.get("has_api") else "not_relevant"
    if kind == "auth":
        if flags.get("has_auth") or flags.get("has_api"):
            return "useful"
        return "not_relevant"
    if kind == "agent":
        return "useful" if flags.get("agent_platform") else "optional"
    return "optional"  # advanced


def classify_check(check: dict, flags: dict) -> dict:
    """
    Compute Phase-2 prioritization for one check result.
    Returns {effort, score_impact, fixability, relevance, bucket}.
    """
    key = check.get("key", "")
    prof = _PHASE2.get(key, {"effort": "medium", "impact": "low", "kind": "advanced"})
    effort = prof["effort"]
    impact = prof["impact"]
    fa = check.get("fix_availability", "")
    fixability = ("in_tool" if fa == "can_fix_in_tool"
                  else "dev_assisted" if fa in ("can_generate_fix", "guided_fix_only")
                  else "external_only" if fa == "external_fix_required"
                  else "none")
    relevance = _relevance_for_site(prof["kind"], flags)

    # Redirect failure on a discovery endpoint that the site ACTUALLY needs = high
    # impact, blocks agents → Dev Required. On endpoints the site doesn't need
    # (e.g. oauth on a content-only site) a redirect loop is moot — the file isn't
    # required anyway — so we DON'T promote it; relevance stays as-is.
    is_redirect_err = (
        check.get("status") == "error"
        and (check.get("remediation_meta") or {}).get("redirect", {}).get("chain")
    )
    redirect_blocks_needed = is_redirect_err and relevance in ("essential", "useful")
    if redirect_blocks_needed:
        impact = "high"
        effort = "medium"

    # ── bucket ──
    if relevance == "not_relevant":
        bucket = "not_relevant"
    elif fixability == "in_tool" and effort == "low":
        bucket = "quick_win"
    elif redirect_blocks_needed or (fixability in ("dev_assisted", "external_only")
                                    and _IMPACT_ORDER[impact] >= 1
                                    and relevance == "essential"):
        bucket = "dev_required"
    elif effort == "low" and _IMPACT_ORDER[impact] >= 1 and relevance in ("essential", "useful"):
        bucket = "quick_win"
    else:
        bucket = "optional_advanced"

    return {
        "effort": effort,
        "score_impact": impact,
        "fixability": fixability,
        "relevance": relevance,
        "bucket": bucket,
    }


BUCKET_LABELS = {
    "quick_win": "Quick Win",
    "dev_required": "Dev Required",
    "optional_advanced": "Optional Advanced",
    "not_relevant": "Not Relevant Now",
}


async def _detect_site_type(client, base, results: list[dict]) -> dict:
    """Heuristic site-type detection to tailor relevance."""
    flags = {"has_api": False, "has_auth": False, "agent_platform": False,
             "content_only": True, "site_type": "content"}
    # passing discovery files signal capabilities
    passed = {r["key"] for r in results if r.get("status") == "pass"}
    if {"api_catalog"} & passed:
        flags["has_api"] = True
    if {"openid_config", "oauth_as", "oauth_protected"} & passed:
        flags["has_auth"] = True
    if {"mcp_server_card", "agent_skills"} & passed:
        flags["agent_platform"] = True

    # probe a couple of common API signals
    for path in ("/openapi.json", "/api", "/swagger.json", "/.well-known/jwks.json"):
        try:
            redirect = await trace_redirects(f"{base}{path}", client, max_hops=3)
            fs = redirect.get("final_status")
            if fs and fs < 400 and not redirect.get("loop"):
                flags["has_api"] = True
                break
        except Exception:  # noqa: BLE001
            continue
    for path in ("/login", "/oauth/authorize", "/auth/login"):
        try:
            redirect = await trace_redirects(f"{base}{path}", client, max_hops=3)
            fs = redirect.get("final_status")
            if fs and fs < 400 and not redirect.get("loop"):
                flags["has_auth"] = True
                break
        except Exception:  # noqa: BLE001
            continue

    flags["content_only"] = not (flags["has_api"] or flags["has_auth"] or flags["agent_platform"])
    flags["site_type"] = (
        "agent_platform" if flags["agent_platform"]
        else "api_platform" if flags["has_api"]
        else "auth_enabled" if flags["has_auth"]
        else "content"
    )
    return flags


# ════════════════════════════════════════════════════════════════════
#  ORCHESTRATOR
# ════════════════════════════════════════════════════════════════════

_STATUS_WEIGHT = {"pass": 1.0, "informational": 0.85, "warning": 0.4, "error": 0.0}
# advanced/optional checks count less toward the score so content sites aren't punished
_TIER_WEIGHT = {"high_value": 1.0, "api_dependent": 0.4,
                "advanced_optional": 0.25, "commerce_only": 0.2}


async def run_agent_readiness_audit(site_url: str) -> dict:
    """
    Run the full Agent Readiness scan.
    Returns {report: {...}, issues: [...]} where issues are non-pass checks
    ready to persist as AuditIssue rows.
    """
    base = _norm_base(site_url)
    results: list[dict] = []

    async with httpx.AsyncClient(
        timeout=_TIMEOUT, headers={"User-Agent": BROWSER_UA}, verify=False,
        event_hooks={"request": [block_private_targets]},
    ) as client:
        # robots.txt first (content-signal depends on it; sitemap reads its text)
        robots_res, cs_res = await _check_robots(client, base)
        robots_text = robots_res.get("remediation_meta", {}).get("current_robots", "")
        if not robots_text and robots_res["status"] == "pass":
            # re-read robots text for sitemap check
            rr = await _fetch(client, f"{base}/robots.txt")
            robots_text = rr.get("text", "")

        # remaining checks in parallel
        wellknown_tasks = [_check_wellknown(client, base, spec) for spec in _WELLKNOWN]
        other = await asyncio.gather(
            _check_sitemap(client, base, robots_text),
            _check_link_headers(client, base),
            _check_markdown_negotiation(client, base),
            _check_dns_aid(client, base),
            _check_llms_txt(client, base),
            *wellknown_tasks,
            return_exceptions=True,
        )

    results.append(robots_res)
    results.append(cs_res)
    for item in other:
        if isinstance(item, dict):
            results.append(item)
        else:
            logger.warning("[AgentReadiness] check failed: %s", item)

    # ── Phase 2: site-type detection + per-check prioritization ──
    async with httpx.AsyncClient(
        timeout=_TIMEOUT, headers={"User-Agent": BROWSER_UA}, verify=False,
        event_hooks={"request": [block_private_targets]},
    ) as client2:
        site_flags = await _detect_site_type(client2, base, results)
    for r in results:
        cls = classify_check(r, site_flags)
        r.update(cls)
        meta = r.get("remediation_meta") or {}
        meta.update(cls)
        r["remediation_meta"] = meta

    # ── score + summary ──────────────────────────
    num = den = 0.0
    counts = {"pass": 0, "warning": 0, "error": 0, "informational": 0}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
        w = _TIER_WEIGHT.get(r["priority_tier"], 0.5)
        num += _STATUS_WEIGHT.get(r["status"], 0.5) * w
        den += w
    score = round((num / den) * 100, 1) if den else 0.0

    # ── issues = non-pass checks (these get persisted + routed) ──
    issues: list[dict] = []
    for r in results:
        if r["status"] == "pass":
            continue
        issues.append({
            "issue_type": r["issue_type"],
            "category": "agent_readiness",
            "severity": r["severity"],
            "title": r["title"],
            "description": r["explanation"],
            "fix_guide": r["why_it_matters"],
            "affected_url": r["affected_endpoint"],
            "affected_value": r["status"],
            "fix_availability": r["fix_availability"],
            "fix_owner": r["fix_owner"],
            "fix_route": r["fix_route"],
            "fix_mode": r["fix_mode"],
            "next_action_cta": r["next_action_cta"],
            "priority_tier": r["priority_tier"],
            "why_it_matters": r["why_it_matters"],
            "generator_key": r["generator_key"],
            "remediation_meta": r["remediation_meta"],
            "is_fixed": False,
        })

    # bucket counts over the actionable (non-pass) issues
    bucket_counts = {"quick_win": 0, "dev_required": 0, "optional_advanced": 0, "not_relevant": 0}
    for iss in issues:
        b = (iss.get("remediation_meta") or {}).get("bucket")
        if b in bucket_counts:
            bucket_counts[b] += 1

    report = {
        "score": score,
        "base_url": base,
        "checks": results,
        "site_type": site_flags.get("site_type"),
        "site_flags": site_flags,
        "buckets": bucket_counts,
        "summary": {
            "total_checks": len(results),
            "pass": counts.get("pass", 0),
            "warning": counts.get("warning", 0),
            "error": counts.get("error", 0),
            "informational": counts.get("informational", 0),
        },
    }
    logger.info("[AgentReadiness] %s → score=%.1f, type=%s, %d issues (qw=%d dev=%d)",
                base, score, site_flags.get("site_type"), len(issues),
                bucket_counts["quick_win"], bucket_counts["dev_required"])
    return {"report": report, "issues": issues}
