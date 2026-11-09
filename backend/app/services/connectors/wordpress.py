"""
GenSeo AI — WordPress connector  (Phase 6)
==========================================
Connects via WordPress REST API with Application Password authentication.
wp_username + wp_app_password are already stored on the Workspace model
(EncryptedString at rest). The connector config stores wp_site_url separately.

V1 capabilities (honest about what's achievable via WP REST API alone):
  read_robots    — fetch live robots.txt to detect current Content-Signal state
  read_wellknown — check if /.well-known/* paths are accessible
  patch_robots   — generate the Content-Signal patch directive + provide
                   apply instructions for Yoast/RankMath "Additional Robots" UI
                   OR download-ready patched file (NOT direct file write — too risky
                   without knowing if physical file exists and is not overridden by plugin)

V1 does NOT write to the filesystem directly. Instead it:
1. Reads current robots.txt
2. Generates the minimal append patch
3. Returns the patch + exact instructions for the WP plugin UI or file editor
4. Marks result as "instruction-based apply" (not file-system apply)

This is safe, honest, and prevents the common failure mode where we write a
physical file that a plugin then overrides on every page load.
"""
from __future__ import annotations

import logging
import httpx
from app.services.connectors.base import ConnectorBase, ApplyResult

logger = logging.getLogger(__name__)
_UA = "GenSeo-AgentReadiness/1.0"
_T  = httpx.Timeout(12.0, connect=6.0)


class WordPressConnector(ConnectorBase):
    STACK = "wordpress"
    LABEL = "WordPress"
    SUPPORTED_OPS = ["read_robots", "read_wellknown", "patch_robots", "bundle_export"]
    AUTH_FIELDS = [
        {"key": "wp_site_url",    "label": "WordPress site URL",        "type": "url",      "required": True,  "hint": "https://example.com (không có trailing slash)"},
        {"key": "wp_username",    "label": "WP Username",               "type": "text",     "required": True,  "hint": "Tài khoản WP có quyền manage_options"},
        {"key": "wp_app_password","label": "Application Password",      "type": "password", "required": True,  "hint": "Tạo tại WP Admin → Users → Edit → Application Passwords"},
    ]

    def _base(self) -> str:
        return (self.config.get("wp_site_url") or "").rstrip("/")

    def _auth(self):
        u = self.config.get("wp_username") or ""
        p = self.config.get("wp_app_password") or ""
        return (u, p) if u and p else None

    async def test(self) -> dict:
        base = self._base()
        if not base:
            return {"ok": False, "detail": "Chưa cấu hình wp_site_url", "capabilities": []}
        try:
            async with httpx.AsyncClient(timeout=_T, headers={"User-Agent": _UA}) as c:
                # 1. test WP REST API root
                r = await c.get(f"{base}/wp-json/")
                if r.status_code not in (200, 401):
                    return {"ok": False, "detail": f"WP REST API không phản hồi ({r.status_code})", "capabilities": []}
                info = r.json() if r.status_code == 200 else {}
                wp_ver = info.get("version", "?")

                # 2. test auth (if credentials provided)
                auth = self._auth()
                auth_ok = False
                auth_note = "Không có credentials"
                if auth:
                    ra = await c.get(f"{base}/wp-json/wp/v2/users/me", auth=auth)
                    auth_ok = ra.status_code == 200
                    auth_note = "Auth OK" if auth_ok else f"Auth fail ({ra.status_code}) — kiểm tra Application Password"

                # 3. test robots.txt
                rr = await c.get(f"{base}/robots.txt")
                robots_ok = rr.status_code == 200 and "text/plain" in rr.headers.get("content-type", "")

            caps = ["read_robots", "read_wellknown", "bundle_export"]
            if auth_ok:
                caps.append("patch_robots")

            return {
                "ok": True,
                "detail": f"WP {wp_ver} · {auth_note} · robots.txt {'OK' if robots_ok else 'không đọc được'}",
                "capabilities": caps,
                "wp_version": wp_ver,
                "auth_ok": auth_ok,
                "robots_reachable": robots_ok,
            }
        except Exception as e:
            return {"ok": False, "detail": str(e)[:200], "capabilities": []}

    async def _apply(self, operation: str, *, site_url: str, issue_key=None,
                     content=None, target_path=None, dry_run=True) -> ApplyResult:
        if operation == "read_robots":
            return await self._read_robots(site_url)
        if operation == "patch_robots":
            return await self._patch_robots(site_url, content, dry_run)
        if operation == "read_wellknown":
            return await self._read_wellknown(site_url, target_path)
        if operation == "bundle_export":
            return ApplyResult(success=True, dry_run=dry_run, operation=operation,
                               detail="Bundle generated — see /connector/bundle endpoint",
                               target_path="(bundle)")
        return ApplyResult(success=False, dry_run=dry_run, operation=operation,
                           detail=f"Operation '{operation}' not implemented")

    async def _read_robots(self, site_url: str) -> ApplyResult:
        base = self._base() or site_url.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=_T) as c:
                r = await c.get(f"{base}/robots.txt", follow_redirects=True)
            current = r.text[:3000] if r.status_code == 200 else ""
            has_cs = "Content-Signal" in current
            return ApplyResult(
                success=True, dry_run=True, operation="read_robots",
                target_path="/robots.txt",
                content_preview=current[:500],
                detail=f"robots.txt {len(current)} bytes · Content-Signal: {'✓ có' if has_cs else '✗ thiếu'}",
            )
        except Exception as e:
            return ApplyResult(success=False, dry_run=True, operation="read_robots",
                               detail=str(e)[:200])

    async def _patch_robots(self, site_url: str, content: str | None, dry_run: bool) -> ApplyResult:
        """
        WordPress robots.txt patching is instruction-based in v1.
        We cannot safely overwrite the file directly because:
        - The physical file may be overridden by Yoast/RankMath on every page load
        - We do not have FTP/SSH credentials
        - WP REST API does not expose a robots.txt write endpoint by default

        Instead: read current → compute minimal append → return instructions.
        """
        base = self._base() or site_url.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=_T) as c:
                r = await c.get(f"{base}/robots.txt", follow_redirects=True)
            current = r.text if r.status_code == 200 else ""
        except Exception:
            current = ""

        from app.services.agent_readiness_generators import patch_robots_content_signal
        patched = patch_robots_content_signal(current, ai_train=True, search=True, ai_input=True)
        delta = patched.replace(current, "").strip()

        if not delta:
            return ApplyResult(
                success=True, dry_run=dry_run, operation="patch_robots",
                target_path="/robots.txt",
                detail="Content-Signal đã có trong robots.txt — không cần sửa",
                content_preview=current[:300],
            )

        instructions = (
            "CÁCH ÁP DỤNG trên WordPress:\n"
            "① Yoast SEO: SEO → Tools → File editor → robots.txt → paste directive bên dưới\n"
            "② Rank Math: Rank Math → General Settings → Edit robots.txt → thêm directive\n"
            "③ Không có plugin: tải file patched, upload vào web root qua cPanel / FTP\n"
            "④ Sau khi lưu: bấm Recheck Now trong Fix Center\n\n"
            f"DIRECTIVE cần thêm:\n{delta}"
        )
        return ApplyResult(
            success=True, dry_run=dry_run, operation="patch_robots",
            target_path="/robots.txt",
            content_preview=delta[:500],
            detail="Patch directive đã chuẩn bị — xem instructions để áp dụng vào WP plugin",
            rollback_note="Xoá dòng Content-Signal trong plugin robots.txt editor để rollback",
        )

    async def _read_wellknown(self, site_url: str, path: str | None) -> ApplyResult:
        base = self._base() or site_url.rstrip("/")
        p = path or "/.well-known/api-catalog"
        try:
            async with httpx.AsyncClient(timeout=_T) as c:
                r = await c.get(f"{base}{p}", follow_redirects=True)
            ok = r.status_code == 200 and "text/html" not in r.headers.get("content-type", "")
            return ApplyResult(
                success=ok, dry_run=True, operation="read_wellknown",
                target_path=p,
                detail=f"{r.status_code} {r.headers.get('content-type','')} — {'OK' if ok else 'HTML fallback hoặc lỗi'}",
            )
        except Exception as e:
            return ApplyResult(success=False, dry_run=True, operation="read_wellknown",
                               detail=str(e)[:200], target_path=p)
