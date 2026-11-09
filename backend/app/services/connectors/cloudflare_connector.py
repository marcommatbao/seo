"""
GenSeo AI — Cloudflare connector  (Phase 6)
============================================
Real Cloudflare cache purge via the Cloudflare API.
Requires: cf_zone_id + cf_api_token (stored in ConnectorConfig.config_json).

V1 capabilities:
  purge_cache    — POST /zones/{zone_id}/purge_cache with specific URLs
  read_wellknown — live fetch of /.well-known/* through Cloudflare edge
  bundle_export  — returns a CF rule review checklist for the site

Does NOT modify Redirect Rules / Page Rules / Transform Rules — those
require deep zone access and are high-risk in v1. Those fall back to
"rule review checklist export" (read-only advisory).
"""
from __future__ import annotations

import logging
import httpx
from app.services.connectors.base import ConnectorBase, ApplyResult

logger = logging.getLogger(__name__)
CF_API = "https://api.cloudflare.com/client/v4"
_T     = httpx.Timeout(15.0, connect=6.0)


class CloudflareConnector(ConnectorBase):
    STACK = "cloudflare"
    LABEL = "Cloudflare"
    SUPPORTED_OPS = ["purge_cache", "read_wellknown", "bundle_export"]
    AUTH_FIELDS = [
        {"key": "cf_zone_id",   "label": "Zone ID",   "type": "text",     "required": True,
         "hint": "Cloudflare Dashboard → chọn domain → Overview (góc phải)"},
        {"key": "cf_api_token", "label": "API Token", "type": "password", "required": True,
         "hint": "My Profile → API Tokens → Cache Purge token (quyền Zone.Cache Purge)"},
    ]

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.config.get('cf_api_token', '')}",
                "Content-Type": "application/json"}

    async def test(self) -> dict:
        zone_id = self.config.get("cf_zone_id") or ""
        token   = self.config.get("cf_api_token") or ""
        if not zone_id or not token:
            return {"ok": False, "detail": "Thiếu cf_zone_id hoặc cf_api_token", "capabilities": []}
        try:
            async with httpx.AsyncClient(timeout=_T) as c:
                r = await c.get(f"{CF_API}/zones/{zone_id}", headers=self._headers())
            if r.status_code == 200:
                z = r.json().get("result", {})
                return {"ok": True,
                        "detail": f"Zone {z.get('name','?')} · Plan: {z.get('plan',{}).get('name','?')} · Status: {z.get('status','?')}",
                        "capabilities": self.SUPPORTED_OPS, "zone_name": z.get("name")}
            return {"ok": False, "detail": f"CF API error {r.status_code}: {r.text[:100]}", "capabilities": []}
        except Exception as e:
            return {"ok": False, "detail": str(e)[:200], "capabilities": []}

    async def _apply(self, operation: str, *, site_url: str, issue_key=None,
                     content=None, target_path=None, dry_run=True) -> ApplyResult:
        if operation == "purge_cache":
            return await self._purge(site_url, target_path, dry_run)
        if operation == "read_wellknown":
            return await self._read_wellknown(site_url, target_path)
        if operation == "bundle_export":
            return ApplyResult(success=True, dry_run=dry_run, operation=operation,
                               detail="CF rule review checklist: xem /connector/bundle?stack=cloudflare",
                               target_path="(checklist)")
        return ApplyResult(success=False, dry_run=dry_run, operation=operation,
                           detail=f"Op '{operation}' not supported")

    async def _purge(self, site_url: str, target_path: str | None, dry_run: bool) -> ApplyResult:
        zone_id = self.config.get("cf_zone_id") or ""
        from urllib.parse import urlparse
        p = urlparse(site_url if "://" in site_url else f"https://{site_url}")
        base  = f"{p.scheme}://{p.netloc}"
        paths = [target_path] if target_path else [
            "/robots.txt", "/auth.md",
            "/.well-known/api-catalog", "/.well-known/openid-configuration",
            "/.well-known/oauth-authorization-server", "/.well-known/oauth-protected-resource",
            "/.well-known/agent-skills/index.json",
        ]
        urls = [base + path for path in paths]

        if dry_run:
            return ApplyResult(
                success=True, dry_run=True, operation="purge_cache",
                detail=f"[DRY RUN] Sẽ purge {len(urls)} URLs: {', '.join(paths[:3])}{'...' if len(paths)>3 else ''}",
                content_preview="\n".join(urls),
                rollback_note="Cache tự rebuild sau purge — không thể rollback",
            )

        try:
            async with httpx.AsyncClient(timeout=_T) as c:
                r = await c.post(
                    f"{CF_API}/zones/{zone_id}/purge_cache",
                    headers=self._headers(),
                    json={"files": urls},
                )
            if r.status_code == 200 and r.json().get("success"):
                return ApplyResult(
                    success=True, dry_run=False, operation="purge_cache",
                    detail=f"✅ Purge thành công {len(urls)} URLs",
                    content_preview="\n".join(urls),
                    rollback_note="Cache tự rebuild sau purge",
                )
            return ApplyResult(success=False, dry_run=False, operation="purge_cache",
                               detail=f"CF purge error {r.status_code}: {r.text[:200]}")
        except Exception as e:
            return ApplyResult(success=False, dry_run=False, operation="purge_cache",
                               detail=str(e)[:200])

    async def _read_wellknown(self, site_url: str, path: str | None) -> ApplyResult:
        from urllib.parse import urlparse
        p = urlparse(site_url if "://" in site_url else f"https://{site_url}")
        base  = f"{p.scheme}://{p.netloc}"
        ep    = path or "/.well-known/api-catalog"
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0), follow_redirects=True) as c:
                r = await c.get(base + ep)
            cf = r.headers.get("cf-cache-status", "")
            ok = r.status_code == 200 and "text/html" not in r.headers.get("content-type", "")
            return ApplyResult(
                success=ok, dry_run=True, operation="read_wellknown",
                target_path=ep,
                detail=f"{r.status_code} · CF-Cache-Status: {cf or '—'} · CT: {r.headers.get('content-type','?')}",
            )
        except Exception as e:
            return ApplyResult(success=False, dry_run=True, operation="read_wellknown",
                               detail=str(e)[:200], target_path=ep)
