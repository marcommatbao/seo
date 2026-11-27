"""
GenSeo AI — Deploy bundle generator  (Phase 6)
===============================================
Generates a ZIP archive of all generated Agent Readiness files at correct
deployment paths, with a manifest, README, and stack-specific extras.

Bundle modes:
  static    — public root layout: /robots.txt, /auth.md, /.well-known/*
  nextjs    — /public/* layout + middleware_patch.ts + route handler examples
  wordpress — /web-root/* layout + apply_instructions.txt + plugin_checklist.txt
  generic   — all files + DEPLOY_README.md + content_type_config.json

Bundle always includes:
  deploy_manifest.json  — list of files with expected path + content-type
  DEPLOY_CHECKLIST.md   — post-deploy checklist per issue
  content_type_config.json — MIME hints for static host configuration
"""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime, timezone

from app.services.connectors.base import ConnectorBase, ApplyResult

_MIDDLEWARE_SNIPPET = """\
// middleware.ts — Add this to exclude /.well-known/* from your auth redirect
// Place BEFORE any auth logic that redirects to login

import { NextRequest, NextResponse } from 'next/server'

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl

  // ⚠️ GenSeo AI Agent Readiness — exclude well-known paths from auth redirect
  const WELLKNOWN_BYPASS = [
    '/.well-known/',
    '/robots.txt',
    '/auth.md',
    '/sitemap.xml',
  ]
  if (WELLKNOWN_BYPASS.some(p => pathname.startsWith(p))) {
    return NextResponse.next()  // skip auth/redirect for these paths
  }

  // ... your existing auth logic below
}

export const config = {
  matcher: [
    '/((?!_next/static|_next/image|favicon.ico).*)',
  ],
}
"""

_PLUGIN_CHECKLIST = """\
# WordPress — Apply Checklist (GenSeo AI Agent Readiness)

## robots.txt / Content-Signal
- [ ] Yoast SEO: SEO → Tools → File editor → robots.txt → paste directive
      OR Rank Math: General Settings → Edit robots.txt
- [ ] Verify /robots.txt returns Content-Signal directives (text/plain, no plugin override)
- [ ] If physical file exists in web root AND plugin generates virtual robots.txt →
      either disable plugin virtual output or delete physical file (one source of truth)

## /.well-known/* files
- [ ] Upload files to web root /.well-known/ (NOT as WP pages — they must be static files)
- [ ] Add .htaccess rule to serve /.well-known/ directly (bypass WP rewrite):
      # In .htaccess, ABOVE the WordPress block:
      RewriteCond %{REQUEST_URI} ^/.well-known/
      RewriteRule ^ - [L]
- [ ] Verify content-type is application/json (not text/html)

## After all changes
- [ ] Run Live Recheck in Fix Center
- [ ] Compare score before/after
"""

_NGINX_CONF_HINT = """\
# Nginx configuration hint — serve well-known paths directly
# Add this BEFORE your main location block

location ^~ /.well-known/ {
    default_type application/json;
    try_files $uri =404;
    # No auth redirect here
}

location = /robots.txt {
    default_type text/plain;
    try_files $uri =404;
}

location = /auth.md {
    default_type text/markdown;
    try_files $uri =404;
}
"""


class BundleConnector(ConnectorBase):
    STACK = "static_bundle"
    LABEL = "Deploy Bundle"
    SUPPORTED_OPS = ["bundle_export"]
    AUTH_FIELDS = []   # no auth needed — local bundle generation

    async def test(self) -> dict:
        return {"ok": True, "detail": "Bundle generation luôn available — không cần auth",
                "capabilities": ["bundle_export"]}

    async def _apply(self, operation: str, *, site_url: str, issue_key=None,
                     content=None, target_path=None, dry_run=True) -> ApplyResult:
        return ApplyResult(success=True, dry_run=dry_run, operation=operation,
                           detail="Dùng /connector/bundle để tạo ZIP bundle", target_path="(bundle)")


def build_bundle(
    *,
    site_url: str,
    stack: str,
    files: list[dict],   # [{key, filename, content, content_type, public_path, description}]
    checklist_by_key: dict[str, list[str]],
) -> bytes:
    """
    Build an in-memory ZIP archive and return raw bytes.
    `files` is a list of generated file dicts from the generate() dispatcher.
    """
    buf = io.BytesIO()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:

        # ── core files ──
        for f in files:
            key      = f.get("key", "unknown")
            filename = f.get("filename") or f.get("key", "file")
            content  = f.get("content", "")
            pub_path = f.get("public_path") or f.get("path", f"/{filename}")

            # compute zip internal path per stack
            if stack == "nextjs":
                # Next.js: files go into public/
                zip_path = f"public{pub_path}"
            elif stack in ("static", "generic"):
                zip_path = pub_path.lstrip("/")
            else:
                # wordpress, nginx: web_root/
                zip_path = f"web-root{pub_path}"

            zf.writestr(zip_path, content)

        # ── stack extras ──
        if stack == "nextjs":
            zf.writestr("middleware_patch.ts", _MIDDLEWARE_SNIPPET)
            zf.writestr("ROUTE_HANDLER_EXAMPLE.md", _nextjs_route_handler_examples(files))
        elif stack == "wordpress":
            zf.writestr("APPLY_INSTRUCTIONS.txt", _PLUGIN_CHECKLIST)
        elif stack == "nginx":
            zf.writestr("nginx_hint.conf", _NGINX_CONF_HINT)

        # ── deploy manifest ──
        manifest = {
            "generated_at": now,
            "site_url": site_url,
            "stack": stack,
            "files": [
                {
                    "key": f.get("key", "?"),
                    "public_url": (site_url.rstrip("/") + (f.get("public_path") or "/")),
                    "expected_content_type": f.get("content_type", "application/json"),
                    "redirects_allowed": False,
                    "description": f.get("description", ""),
                }
                for f in files
            ],
        }
        zf.writestr("deploy_manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))

        # ── content-type manifest (for static hosts) ──
        ctype_map = {f.get("public_path", "/"): f.get("content_type", "application/json") for f in files}
        zf.writestr("content_type_config.json", json.dumps({
            "description": "Configure your static host to serve these MIME types",
            "mappings": ctype_map,
            "netlify_headers_hint": _netlify_headers(files),
            "vercel_json_hint": _vercel_headers(files),
        }, indent=2, ensure_ascii=False))

        # ── post-deploy checklist ──
        cl_lines = [f"# Deploy Checklist — {site_url}\n", f"Generated: {now}\nStack: {stack}\n\n"]
        for f in files:
            key   = f.get("key", "?")
            path  = f.get("public_path") or "/"
            ctype = f.get("content_type", "?")
            cl_lines.append(f"## {key} → {path}\n")
            cl_lines.append(f"- [ ] File deployed to: {site_url.rstrip('/')}{path}\n")
            cl_lines.append(f"- [ ] Content-Type: {ctype}\n")
            cl_lines.append(f"- [ ] No redirect loop — resolves directly\n")
            for c in (checklist_by_key.get(key) or []):
                cl_lines.append(f"- [ ] {c}\n")
            cl_lines.append("\n")
        cl_lines.append("## After all files deployed\n- [ ] Run Live Recheck in Fix Center\n- [ ] Verify score improved\n")
        zf.writestr("DEPLOY_CHECKLIST.md", "".join(cl_lines))

        # ── README ──
        readme = _readme(site_url, stack, files, now)
        zf.writestr("DEPLOY_README.md", readme)

    return buf.getvalue()


def _nextjs_route_handler_examples(files: list[dict]) -> str:
    lines = ["# Next.js Route Handler Examples\n\n"]
    lines.append("If you need dynamic content-type control beyond static public/ files,\n")
    lines.append("create route handlers. Place in app/.well-known/<path>/route.ts\n\n")
    for f in files:
        p = (f.get("public_path") or "/").lstrip("/")
        ct = f.get("content_type", "application/json")
        lines.append(f"## {p}\n")
        lines.append(f"```typescript\n// app/{p}/route.ts\n")
        lines.append("import { NextResponse } from 'next/server'\n\n")
        lines.append("export async function GET() {\n")
        lines.append(f"  const content = `{f.get('content','')[:200]}...` // your content\n")
        lines.append(f"  return new NextResponse(content, {{\n")
        lines.append(f"    headers: {{ 'Content-Type': '{ct}' }}\n")
        lines.append(f"  }})\n}}\n```\n\n")
    return "".join(lines)


def _netlify_headers(files: list[dict]) -> str:
    lines = ["# Netlify _headers file snippet\n"]
    for f in files:
        path = f.get("public_path") or "/"
        ct   = f.get("content_type") or "application/json"
        lines.append(f"{path}\n  Content-Type: {ct}\n")
    return "\n".join(lines)


def _vercel_headers(files: list[dict]) -> list[dict]:
    return [
        {"source": f.get("public_path") or "/",
         "headers": [{"key": "Content-Type", "value": f.get("content_type") or "application/json"}]}
        for f in files
    ]


def _readme(site_url: str, stack: str, files: list[dict], now: str) -> str:
    return f"""# Deploy Bundle — Agent Readiness Fix
Generated by GenSeo AI at {now}

## Target
Site: {site_url}
Stack: {stack}

## Files in this bundle
{chr(10).join(f"- {f.get('key','?')} → {f.get('public_path','?')} ({f.get('content_type','?')})" for f in files)}

## How to deploy

### Static / generic
Upload all files in this bundle to your web root, preserving the directory structure.
Configure your host to serve the correct Content-Type for each file (see content_type_config.json).

### Next.js
Copy all files from the `public/` folder in this bundle into your project's `public/` directory.
Apply the middleware patch from `middleware_patch.ts` to prevent auth redirects on well-known paths.

### WordPress
Follow APPLY_INSTRUCTIONS.txt for robots.txt via plugin UI.
Upload /.well-known/* files to web root and add .htaccess bypass rule.

### Nginx
Apply nginx_hint.conf location blocks before your main rewrite/proxy rules.

## After deploy
1. Open Fix Center → Live Recheck
2. Run bulk recheck for all deployed issues
3. Check Recovery Progress panel for score improvement

## Files
deploy_manifest.json    — complete file list with expected content-types and URLs
DEPLOY_CHECKLIST.md     — post-deploy verification checklist per file
content_type_config.json — MIME config hints for Netlify, Vercel, other static hosts
"""
