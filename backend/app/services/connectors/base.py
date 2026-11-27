"""
GenSeo AI — Connector base framework  (Phase 6)
================================================
Each connector declares its CAPABILITIES and implements apply() + test().

OPERATIONS (what a connector can do):
  read_robots          read current robots.txt content
  patch_robots         append Content-Signal directives
  upload_file          upload a static file to a specific path
  purge_cache          clear CDN/cache for specific paths
  read_wellknown       read a /.well-known/* endpoint
  create_wellknown     create/overwrite a /.well-known/* file
  create_auth_md       create /auth.md file

RISK LEVELS for operations:
  low    — content-level change, append-only, no routing change, reversible
  medium — file create/overwrite; changes visible to crawlers; audited
  high   — routing, auth, server config changes (not allowed in v1 assisted apply)

Only low + medium operations are allowed via assisted apply in v1.
High risk always falls back to export / developer task.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


CAPABILITIES = {
    "read_robots":       {"label": "Đọc robots.txt",              "risk": "low"},
    "patch_robots":      {"label": "Cập nhật robots.txt",         "risk": "medium"},
    "upload_file":       {"label": "Upload file tĩnh",            "risk": "medium"},
    "purge_cache":       {"label": "Xoá CDN cache",               "risk": "low"},
    "read_wellknown":    {"label": "Đọc /.well-known/*",          "risk": "low"},
    "create_wellknown":  {"label": "Tạo /.well-known/* file",     "risk": "medium"},
    "create_auth_md":    {"label": "Tạo /auth.md",                "risk": "medium"},
    "bundle_export":     {"label": "Xuất bundle deploy",          "risk": "low"},
}
SAFE_OPS = {k for k, v in CAPABILITIES.items() if v["risk"] in ("low", "medium")}


@dataclass
class ApplyResult:
    success: bool
    detail: str
    dry_run: bool
    operation: str
    target_path: str | None = None
    content_preview: str | None = None
    rollback_note: str | None = None
    # filled in after recheck
    recheck_valid: bool | None = None
    recheck_summary: str | None = None


class ConnectorBase:
    """Abstract connector. Each concrete connector overrides test() and apply()."""

    STACK: str = "unknown"
    LABEL: str = "Unknown"
    SUPPORTED_OPS: list[str] = []
    AUTH_FIELDS: list[dict] = []   # [{key, label, type, required, hint}]

    def __init__(self, config: dict):
        self.config = config or {}

    async def test(self) -> dict:
        """Live test connection. Returns {ok, detail, capabilities}."""
        raise NotImplementedError

    async def apply(
        self,
        operation: str,
        *,
        site_url: str,
        issue_key: str | None = None,
        content: str | None = None,
        target_path: str | None = None,
        dry_run: bool = True,
    ) -> ApplyResult:
        """Execute an operation. dry_run=True never mutates anything."""
        if operation not in self.SUPPORTED_OPS:
            return ApplyResult(
                success=False, dry_run=dry_run, operation=operation,
                detail=f"Connector {self.LABEL} không hỗ trợ operation '{operation}'",
            )
        return await self._apply(operation, site_url=site_url, issue_key=issue_key,
                                 content=content, target_path=target_path, dry_run=dry_run)

    async def _apply(self, operation: str, **kwargs) -> ApplyResult:
        raise NotImplementedError

    def capability_info(self) -> list[dict]:
        return [
            {"op": op, **CAPABILITIES.get(op, {"label": op, "risk": "medium"})}
            for op in self.SUPPORTED_OPS
        ]
