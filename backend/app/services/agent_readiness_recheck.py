"""
GenSeo AI — Agent Readiness Live Recheck & Deployment Validation  (Phase 3)
===========================================================================
Closes the loop: issue detected → fix generated → deployed → VERIFIED.

After a user deploys a generated file / robots patch, this module re-fetches the
LIVE endpoint and validates it properly — not just "200 OK", but content-type,
JSON parse, required fields, schema minimums, redirect integrity, and HTML-
fallback detection (endpoint silently rewritten to homepage). It then produces a
before/after diff, a confidence level, and — when it still fails — a second-layer
"likely reason + next best fix" diagnosis.

No DB columns added: recheck state lives in AuditIssue.remediation_meta (JSON).
"""
from __future__ import annotations

import json
import logging
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.services.web_scraper import block_private_targets

from app.services.agent_readiness import (
    trace_redirects, REDIRECT_CAUSE_LABELS, _norm_base, BROWSER_UA, AGENT_UA,
)

logger = logging.getLogger(__name__)
_TIMEOUT = httpx.Timeout(12.0, connect=6.0)

# Remediation stages (lifecycle of one fix)
STAGES = [
    "not_started", "fix_prepared", "awaiting_deployment", "deployed",
    "validated", "partially_validated", "failed_validation", "skipped",
]

# Confidence in a "pass"
CONFIDENCE = {
    "validated_live": "Đã xác minh trực tiếp",
    "cache_may_delay": "Có vẻ đã fix — CDN/cache có thể trễ",
    "schema_incomplete": "Truy cập được nhưng schema chưa đủ field",
    "deployed_unverified": "Đã đánh dấu deploy, chưa recheck",
    "manual_unchecked": "Tự đánh dấu xong, chưa kiểm tra",
}


# ════════════════════════════════════════════════════════════════════
#  EXPECTATIONS  per recheck key
# ════════════════════════════════════════════════════════════════════
# kind: "json" | "robots" | "content_signal" | "sitemap" | "link_header"
#       | "markdown" | "text"
_EXPECT: dict[str, dict] = {
    "robots_txt":     {"path": "/robots.txt", "kind": "robots", "ctype": "text/plain"},
    "content_signal": {"path": "/robots.txt", "kind": "content_signal", "ctype": "text/plain"},
    "sitemap":        {"path": "/sitemap.xml", "kind": "sitemap", "ctype": "xml"},
    "link_headers":   {"path": "/", "kind": "link_header", "ctype": ""},
    "markdown_negotiation": {"path": "/", "kind": "markdown", "ctype": "markdown"},
    "api_catalog":    {"path": "/.well-known/api-catalog", "kind": "json",
                       "ctype": "json", "required": ["linkset"]},
    "openid_config":  {"path": "/.well-known/openid-configuration", "kind": "json",
                       "ctype": "json", "required": ["issuer", "token_endpoint", "jwks_uri"]},
    "oauth_as":       {"path": "/.well-known/oauth-authorization-server", "kind": "json",
                       "ctype": "json", "required": ["issuer", "token_endpoint", "jwks_uri"]},
    "oauth_protected":{"path": "/.well-known/oauth-protected-resource", "kind": "json",
                       "ctype": "json", "required": ["resource", "authorization_servers"]},
    "auth_md":        {"path": "/auth.md", "kind": "markdown", "ctype": "markdown"},
    "agent_skills":   {"path": "/.well-known/agent-skills/index.json", "kind": "json",
                       "ctype": "json", "required": ["skills"]},
    "mcp_server_card":{"path": "/.well-known/mcp/server-card.json", "kind": "json",
                       "ctype": "json", "required_any": [["serverInfo"], ["name"]],
                       "required": ["capabilities"]},
    "http_msg_sig":   {"path": "/.well-known/http-message-signatures-directory", "kind": "json",
                       "ctype": "json", "required": ["keys"]},
}

# issue_type ("agent_<key>") → key
def key_from_issue_type(issue_type: str) -> str:
    return (issue_type or "").replace("agent_", "", 1)


def _looks_like_html(text: str) -> bool:
    head = (text or "").lstrip()[:200].lower()
    return head.startswith("<!doctype html") or head.startswith("<html") or "<head" in head


# ════════════════════════════════════════════════════════════════════
#  VALIDATION
# ════════════════════════════════════════════════════════════════════

def _validate(key: str, status: Optional[int], text: str, headers: dict,
              redirect: dict, link_header: str = "") -> dict:
    """Full deployment validation for one rechecked endpoint."""
    spec = _EXPECT.get(key, {})
    kind = spec.get("kind", "text")
    ctype = (headers or {}).get("content-type", "").lower()
    v: dict = {
        "reachable": bool(status and status < 400),
        "status": status,
        "final_url": redirect.get("final_url"),
        "redirect_loop": bool(redirect.get("loop")),
        "redirect_hops": redirect.get("hops", 0),
        "content_type": ctype,
        "content_type_ok": False,
        "parse_ok": None,
        "required_fields_ok": None,
        "missing_fields": [],
        "html_fallback": False,
        "problems": [],
    }

    # redirected away from its own path → likely rewrite fallback
    fp = urlparse(redirect.get("final_url") or "").path.rstrip("/")
    expected_path = spec.get("path", "").rstrip("/")
    stayed = (not expected_path) or fp.endswith(expected_path) or kind in ("link_header", "markdown")
    if redirect.get("loop"):
        v["problems"].append("redirect_loop")
    if not v["reachable"]:
        v["problems"].append("unreachable")

    if kind == "robots":
        v["content_type_ok"] = ("text/plain" in ctype) or (ctype == "")
        ok_syntax = any(t in (text or "").lower() for t in ("user-agent", "disallow", "allow", "sitemap"))
        v["parse_ok"] = ok_syntax
        if not v["content_type_ok"]:
            v["problems"].append("wrong_content_type")
        if not ok_syntax:
            v["problems"].append("invalid_robots_syntax")

    elif kind == "content_signal":
        has_cs = "content-signal" in (text or "").lower()
        v["content_type_ok"] = ("text/plain" in ctype) or (ctype == "")
        v["parse_ok"] = has_cs
        v["required_fields_ok"] = has_cs
        # parse the directive values for the before/after summary
        for line in (text or "").splitlines():
            if line.strip().lower().startswith("content-signal:"):
                v["content_signal_value"] = line.split(":", 1)[1].strip()
                break
        if not has_cs:
            v["problems"].append("content_signal_missing")

    elif kind == "sitemap":
        low = (text or "").lower()
        v["content_type_ok"] = ("xml" in ctype) or ("<urlset" in low or "<sitemapindex" in low)
        v["parse_ok"] = ("<urlset" in low or "<sitemapindex" in low)
        if not v["parse_ok"]:
            v["problems"].append("invalid_sitemap")

    elif kind == "link_header":
        present = bool(link_header)
        v["content_type_ok"] = True
        v["parse_ok"] = present
        v["link_header"] = link_header[:300]
        if not present:
            v["problems"].append("link_header_missing")

    elif kind == "markdown":
        is_html = _looks_like_html(text)
        v["html_fallback"] = is_html
        v["content_type_ok"] = ("markdown" in ctype or "text/plain" in ctype) and not is_html
        v["parse_ok"] = (not is_html) and bool((text or "").strip())
        if is_html:
            v["problems"].append("html_fallback")
        elif not v["content_type_ok"]:
            v["problems"].append("wrong_content_type")

    elif kind == "json":
        is_html = _looks_like_html(text)
        v["html_fallback"] = is_html
        v["content_type_ok"] = ("json" in ctype) and not is_html
        obj = None
        try:
            obj = json.loads(text)
            v["parse_ok"] = True
        except Exception:  # noqa: BLE001
            v["parse_ok"] = False
        if is_html:
            v["problems"].append("html_fallback")
        if not v["parse_ok"]:
            v["problems"].append("invalid_json")
        if isinstance(obj, dict):
            missing = [f for f in spec.get("required", []) if f not in obj]
            # required_any: at least one group fully present
            ra = spec.get("required_any")
            ra_ok = True
            if ra:
                ra_ok = any(all(f in obj for f in grp) for grp in ra)
                if not ra_ok:
                    missing.append("|".join("/".join(g) for g in ra))
            v["missing_fields"] = missing
            v["required_fields_ok"] = (not missing) and ra_ok
            if missing:
                v["problems"].append("missing_required_fields")
        elif v["parse_ok"]:
            v["required_fields_ok"] = False
            v["problems"].append("not_an_object")

    if not stayed and kind in ("json", "markdown"):
        v["html_fallback"] = v["html_fallback"] or True
        if "rewritten_to_other_path" not in v["problems"]:
            v["problems"].append("rewritten_to_other_path")

    # ── overall outcome + confidence ──
    v["valid"] = _overall_valid(v)
    v["outcome"] = ("validated" if v["valid"]
                    else "partially_validated" if (v["reachable"] and v["parse_ok"])
                    else "failed_validation")
    v["confidence"] = (
        "validated_live" if v["valid"]
        else "schema_incomplete" if (v["reachable"] and v["parse_ok"] and v.get("missing_fields"))
        else "cache_may_delay" if (not v["reachable"] and not v["redirect_loop"])
        else "deployed_unverified"
    )
    diag = _diagnose_failure(key, v)
    v.update(diag)
    return v


def _overall_valid(v: dict) -> bool:
    if not v["reachable"] or v["redirect_loop"] or v["html_fallback"]:
        return False
    if v["content_type_ok"] is False:
        return False
    if v["parse_ok"] is False:
        return False
    if v["required_fields_ok"] is False:
        return False
    return True


_FAILURE_DIAG = {
    "html_fallback": ("File bị rewrite về HTML trang chủ — không phải file thật",
                      "Loại trừ path khỏi SPA/app router rewrite; phục vụ file tĩnh tại đúng path."),
    "rewritten_to_other_path": ("Endpoint redirect sang path khác (thường là homepage)",
                                "Đảm bảo path trả file trực tiếp, không redirect về '/'."),
    "wrong_content_type": ("File tồn tại nhưng sai Content-Type",
                           "Đặt header Content-Type đúng (JSON: application/json, MD: text/markdown)."),
    "invalid_json": ("File tồn tại nhưng JSON không hợp lệ",
                     "Validate lại JSON (thiếu dấu phẩy/ngoặc). Dùng file generate trong tool."),
    "missing_required_fields": ("JSON hợp lệ nhưng thiếu field bắt buộc",
                                "Thêm các field còn thiếu (xem danh sách bên dưới)."),
    "invalid_robots_syntax": ("robots.txt không có cú pháp hợp lệ",
                              "robots.txt cần có ít nhất User-agent/Disallow/Sitemap."),
    "content_signal_missing": ("Chưa thấy Content-Signal trong robots.txt",
                               "Deploy lại robots.txt đã patch (Quick Wins → Robots Fixer)."),
    "invalid_sitemap": ("sitemap.xml không parse được",
                        "Đảm bảo sitemap có <urlset> hoặc <sitemapindex> hợp lệ."),
    "link_header_missing": ("Trang chủ chưa có HTTP Link header",
                            "Thêm Link header ở server/middleware (Generated Files → HTTP Headers)."),
    "redirect_loop": ("Vẫn còn vòng lặp redirect",
                      "Xem Redirect & Delivery → server config hint cho nguyên nhân."),
    "unreachable": ("Endpoint không truy cập được (timeout/lỗi mạng/CDN)",
                    "Kiểm tra file đã deploy đúng môi trường production + CDN đã propagate."),
    "not_an_object": ("JSON hợp lệ nhưng không phải object",
                      "File well-known phải là JSON object, không phải array/string."),
}


def _diagnose_failure(key: str, v: dict) -> dict:
    """Second-layer 'likely reason + next best fix' when still failing."""
    if v.get("valid"):
        return {"failure_reason": None, "next_best_fix": None,
                "failure_reasons": []}
    reasons = []
    for p in v.get("problems", []):
        if p in _FAILURE_DIAG:
            why, fix = _FAILURE_DIAG[p]
            reasons.append({"code": p, "why": why, "next_best_fix": fix})
    # cache hint: reachable + parse ok but content-signal still missing → CDN cache
    if v.get("reachable") and key == "content_signal" and "content_signal_missing" in v.get("problems", []):
        reasons.append({"code": "stale_cache",
                        "why": "File đã deploy nhưng có thể CDN/Cloudflare còn cache bản cũ",
                        "next_best_fix": "Purge cache CDN cho /robots.txt rồi recheck lại sau ít phút."})
    primary = reasons[0] if reasons else None
    return {
        "failure_reason": primary["why"] if primary else "Chưa xác định",
        "next_best_fix": primary["next_best_fix"] if primary else "Xem lại deployment target.",
        "failure_reasons": reasons,
    }


# ════════════════════════════════════════════════════════════════════
#  LIVE RECHECK
# ════════════════════════════════════════════════════════════════════

async def recheck_one(key: str, site_url: str, client: httpx.AsyncClient) -> dict:
    """Fetch the live endpoint + validate. Returns validation dict (+ response summary)."""
    spec = _EXPECT.get(key)
    if not spec:
        return {"valid": False, "outcome": "failed_validation",
                "problems": ["unsupported"], "failure_reason": "Không hỗ trợ recheck loại này",
                "next_best_fix": None, "reachable": False}
    base = _norm_base(site_url)
    path = spec["path"]
    url = f"{base}{path}"
    kind = spec["kind"]

    redirect = await trace_redirects(url, client)
    status = redirect.get("final_status")
    text, headers, link_header = "", {}, ""
    try:
        if kind == "markdown" and path == "/":
            resp = await client.get(url, headers={"User-Agent": AGENT_UA, "Accept": "text/markdown"},
                                    follow_redirects=True)
        else:
            resp = await client.get(url, headers={"User-Agent": BROWSER_UA}, follow_redirects=True)
        text = resp.text[:20000]
        headers = {k.lower(): v for k, v in resp.headers.items()}
        status = resp.status_code
        link_header = headers.get("link", "")
    except Exception as e:  # noqa: BLE001
        logger.warning("[Recheck] fetch %s failed: %s", url, e)

    v = _validate(key, status, text, headers, redirect, link_header)
    v["key"] = key
    v["endpoint"] = url
    v["redirect"] = redirect
    if redirect.get("likely_cause"):
        v["likely_cause_label"] = REDIRECT_CAUSE_LABELS.get(redirect["likely_cause"], redirect["likely_cause"])
    v["response_summary"] = _summary(key, v)
    return v


def _summary(key: str, v: dict) -> str:
    """Human-scannable one-liner of the current response."""
    if not v["reachable"]:
        return f"Không truy cập được (HTTP {v['status']})"
    if v.get("redirect_loop"):
        return "Vòng lặp redirect"
    if v.get("html_fallback"):
        return "Trả về HTML trang chủ (không phải file)"
    parts = [f"HTTP {v['status']}"]
    if v.get("content_type"):
        parts.append(v["content_type"].split(";")[0])
    if key == "content_signal" and v.get("content_signal_value"):
        parts.append(f"Content-Signal: {v['content_signal_value']}")
    elif v.get("missing_fields"):
        parts.append(f"thiếu: {', '.join(v['missing_fields'])}")
    elif v.get("parse_ok"):
        parts.append("schema hợp lệ" if v.get("valid") else "parse OK")
    return ", ".join(parts)


def compare(before: dict, after: dict) -> dict:
    """Before/after diff for the UI."""
    b = before or {}
    return {
        "prev_status": b.get("status"),
        "curr_status": after.get("status"),
        "prev_summary": b.get("response_summary") or b.get("status_label") or _before_summary(b),
        "curr_summary": after.get("response_summary"),
        "prev_content_type": b.get("content_type"),
        "curr_content_type": after.get("content_type"),
        "prev_redirect_loop": bool((b.get("redirect") or {}).get("loop")),
        "curr_redirect_loop": bool((after.get("redirect") or {}).get("loop")),
        "improved": (not (before or {}).get("valid", False)) and after.get("valid", False),
        "redirect_change": _redirect_change(b.get("redirect"), after.get("redirect")),
    }


def _before_summary(b: dict) -> str:
    redirect = b.get("redirect") or {}
    if redirect.get("loop"):
        return "Vòng lặp redirect (trước fix)"
    if b.get("status") and b["status"] >= 400:
        return f"HTTP {b['status']} (trước fix)"
    return "Chưa đạt (trước fix)"


def _redirect_change(before: Optional[dict], after: Optional[dict]) -> str:
    b_loop = bool((before or {}).get("loop"))
    a_loop = bool((after or {}).get("loop"))
    b_hops = (before or {}).get("hops", 0)
    a_hops = (after or {}).get("hops", 0)
    if b_loop and not a_loop:
        return "Đã hết vòng lặp"
    if not b_loop and a_loop:
        return "Mới phát sinh vòng lặp"
    if b_hops and a_hops and a_hops < b_hops:
        return f"Giảm hop {b_hops}→{a_hops}"
    if b_hops != a_hops:
        return f"Thay đổi hop {b_hops}→{a_hops}"
    return "Không đổi"


def estimate_score(report_checks: list[dict], validated_keys: set[str]) -> float:
    """
    Re-derive the agent-readiness score using the ORIGINAL check weights, but
    treating now-validated keys as 'pass'. Faithful 'estimated recovered score'.
    """
    from app.services.agent_readiness import _STATUS_WEIGHT, _TIER_WEIGHT
    num = den = 0.0
    for c in report_checks or []:
        status = "pass" if c.get("key") in validated_keys else c.get("status", "warning")
        w = _TIER_WEIGHT.get(c.get("priority_tier"), 0.5)
        num += _STATUS_WEIGHT.get(status, 0.5) * w
        den += w
    return round((num / den) * 100, 1) if den else 0.0


async def recheck_keys(keys: list[str], site_url: str) -> dict[str, dict]:
    """Recheck many keys concurrently. Returns {key: validation}."""
    import asyncio
    out: dict[str, dict] = {}
    async with httpx.AsyncClient(timeout=_TIMEOUT, verify=False,
                                 headers={"User-Agent": BROWSER_UA},
                                 event_hooks={"request": [block_private_targets]}) as client:
        results = await asyncio.gather(
            *[recheck_one(k, site_url, client) for k in keys],
            return_exceptions=True,
        )
    for k, r in zip(keys, results):
        out[k] = r if isinstance(r, dict) else {
            "valid": False, "outcome": "failed_validation", "reachable": False,
            "problems": ["error"], "failure_reason": str(r)[:120], "key": k}
    return out
