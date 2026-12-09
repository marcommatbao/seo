"""
GenSeo AI — Phân giải khoá API theo khách  ★ SaaS Phase 2
=========================================================
Một nơi duy nhất quyết định khoá nào được dùng cho một lần gọi API bên ngoài.

Cách hoạt động (để không phải sửa ~240 chỗ đọc ``settings.GEMINI_API_KEY``…):
``Settings.__getattribute__`` (app/config.py) chuyển mọi lần đọc một trường khoá
sang ``resolve_field()`` ở đây. ``resolve_field`` nhìn NGỮ CẢNH KHÁCH hiện tại:

  1. Không có ngữ cảnh (job hệ thống / superadmin)  → khoá env của Mắt Bão
     (chuyển tiếp — Phase 5 gắn ngữ cảnh cho mọi job theo workspace).
  2. Khách có khoá riêng cho nhà cung cấp đó        → khoá của khách.
  3. Khách được phép dùng khoá env (account nội bộ) → khoá env.
  4. Còn lại                                       → None = "chưa cấu hình".

Ngữ cảnh được đặt trong get_current_user / get_current_user_or_api_key (async —
FastAPI giữ contextvar cho cả endpoint sync chạy trong threadpool) và bằng
``tenant_scope(...)`` cho job chạy theo workspace.
"""
from __future__ import annotations

import contextvars
import hashlib
import json
import logging
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

# provider → {trường Settings: khoá trong JSON (None = cả chuỗi là khoá)}
PROVIDERS: dict[str, dict] = {
    "gemini":      {"label": "Google Gemini", "fields": {"GEMINI_API_KEY": None},
                    "used_by": "AI nội dung, phân tích, gợi ý"},
    "dataforseo":  {"label": "DataForSEO", "fields": {"DATAFORSEO_LOGIN": "login", "DATAFORSEO_PASSWORD": "password"},
                    "used_by": "Thứ hạng, backlink, dữ liệu từ khoá"},
    "serpapi":     {"label": "SerpApi", "fields": {"SERPAPI_KEY": None}, "used_by": "Kết quả tìm kiếm Google"},
    "valueserp":   {"label": "ValueSERP", "fields": {"VALUESERP_API_KEY": None}, "used_by": "Kết quả tìm kiếm Google"},
    "serper":      {"label": "Serper", "fields": {"SERPER_API_KEY": None}, "used_by": "Phân tích SERP"},
    "psi":         {"label": "PageSpeed Insights", "fields": {"PSI_API_KEY": None}, "used_by": "Tốc độ trang (Core Web Vitals)"},
    "perplexity":  {"label": "Perplexity", "fields": {"PERPLEXITY_API_KEY": None}, "used_by": "Hiện diện trong AI (GEO)"},
    "openai":      {"label": "OpenAI", "fields": {"OPENAI_API_KEY": None}, "used_by": "Hiện diện trong AI (GEO)"},
    "deepseek":    {"label": "DeepSeek", "fields": {"DEEPSEEK_API_KEY": None}, "used_by": "Hiện diện trong AI (GEO)"},
    "grok":        {"label": "Grok", "fields": {"GROK_API_KEY": None}, "used_by": "Hiện diện trong AI (GEO)"},
    "originality": {"label": "Originality.ai", "fields": {"ORIGINALITY_API_KEY": None}, "used_by": "Kiểm tra nội dung AI/đạo văn"},
    "gptzero":     {"label": "GPTZero", "fields": {"GPTZERO_API_KEY": None}, "used_by": "Kiểm tra nội dung AI"},
    "copyleaks":   {"label": "Copyleaks", "fields": {"COPYLEAKS_EMAIL": "email", "COPYLEAKS_API_KEY": "key"},
                    "used_by": "Kiểm tra đạo văn"},
}

# Public configuration catalog is separate from the security registry above.
# Retired providers retain field resolution/isolation for legacy credentials.
CONFIGURABLE_PROVIDERS: dict[str, dict] = {
    p: spec for p, spec in PROVIDERS.items()
    if p not in {"originality", "gptzero", "copyleaks"}
}

# Trường khoá nhà cung cấp → provider
FIELD_TO_PROVIDER: dict[str, str] = {f: p for p, spec in PROVIDERS.items() for f in spec["fields"]}

# Tài nguyên CỦA MẮT BÃO, không có bản cho khách: khách (không allow_env_fallback)
# luôn nhận None — không bao giờ dùng service account, proxy, kênh ops của hệ thống.
PLATFORM_ONLY_FIELDS: frozenset[str] = frozenset({
    "BRIGHTDATA_USERNAME", "BRIGHTDATA_PASSWORD",
    "MATBAO_SEARCH_KEY", "MATBAO_SEARCH_ENABLED", "MATBAO_SEARCH_URL",
    "GOOGLE_SERVICE_ACCOUNT_PATH", "GOOGLE_APPLICATION_CREDENTIALS",
    "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
    "WP_SITE_URL", "WP_USERNAME", "WP_APP_PASSWORD",
    "BLOGGER_BLOG_ID", "TUMBLR_CONSUMER_KEY", "TUMBLR_CONSUMER_SECRET",
    "TUMBLR_OAUTH_TOKEN", "TUMBLR_OAUTH_SECRET",
    "NANO_BANANA_API_KEY",
})

TENANT_SCOPED_FIELDS: frozenset[str] = frozenset(FIELD_TO_PROVIDER) | PLATFORM_ONLY_FIELDS


def fingerprint(secret: str) -> str:
    """'ab12·3f9c1e' — 4 ký tự cuối (chỉ khi khoá đủ dài) + 6 ký tự HMAC bằng bí mật của
    server: phân biệt được khoá mà không cho dò ngược offline (mật khẩu DataForSEO do
    người dùng đặt sẽ không lộ đuôi)."""
    import hmac
    import os
    s = secret or ""
    pepper = (os.getenv("KEY_ENCRYPTION_SECRET") or os.getenv("JWT_SECRET_KEY") or "genseo").encode()
    tag = hmac.new(pepper, s.encode(), hashlib.sha256).hexdigest()[:6]
    tail = s[-4:] if len(s) >= 20 else "····"
    return f"{tail}·{tag}"


@dataclass
class _TenantCtx:
    account_id: int
    allow_env: Optional[bool] = None             # nạp lười
    creds: Optional[dict[str, str]] = None       # provider → secret (nạp lười, một lần/ngữ cảnh)
    loaded: bool = field(default=False)


_NO_ACCOUNT = 0  # account không tồn tại → _load cho allow_env=False, creds={} → mọi khoá None

_ctx: contextvars.ContextVar[Optional[_TenantCtx]] = contextvars.ContextVar("genseo_tenant", default=None)


def set_tenant_context(user) -> None:
    """Gọi sau khi xác thực. superadmin (không thuộc khách) → không đặt ngữ cảnh = khoá Mắt Bão."""
    if getattr(user, "role", None) == "superadmin":
        _ctx.set(None)
        return
    from app.models.account import INTERNAL_ACCOUNT_ID
    _ctx.set(_TenantCtx(account_id=getattr(user, "account_id", None) or INTERNAL_ACCOUNT_ID))


@contextmanager
def tenant_scope(account_id: Optional[int] = None, workspace_id: Optional[int] = None):
    """Cho job chạy theo khách/workspace: ``with tenant_scope(workspace_id=ws): ...``"""
    if account_id is None and workspace_id is not None:
        from app.core.tenant import workspace_owner
        owner = workspace_owner(workspace_id)
        # Website không còn tồn tại → ngữ cảnh "không khách nào" (account 0: không khoá,
        # không fallback) thay vì None = khoá Mắt Bão. Fail-closed.
        account_id = owner[0] if owner else _NO_ACCOUNT
    token = _ctx.set(_TenantCtx(account_id=account_id) if account_id is not None else None)
    try:
        yield
    finally:
        _ctx.reset(token)


def current_account_id() -> Optional[int]:
    c = _ctx.get()
    return c.account_id if c else None


def cache_scope() -> str:
    """Tiền tố khoá cache theo khách (SaaS Phase 6, R5): ``a{account_id}``, hoặc ``ap``
    khi không có ngữ cảnh (job hệ thống / superadmin). Khoá cache chứa dữ liệu do khách
    nhập hoặc trả về từ khoá API của khách PHẢI mang tiền tố này — không thì khách B
    nhập cùng tham số sẽ đọc được kết quả của khách A."""
    acc = current_account_id()
    return f"a{acc}" if acc is not None else "ap"


# Cache kho khoá theo account (TTL ngắn) — tránh mở thêm kết nối DB ở MỌI request.
# PUT/DELETE khoá gọi invalidate_account() (cùng process); process khác thấy sau ≤ TTL.
_CACHE_TTL = 30.0
_cache: dict[int, tuple[float, bool, dict[str, str]]] = {}


def invalidate_account(account_id: int) -> None:
    _cache.pop(account_id, None)


def _load(c: _TenantCtx) -> None:
    if c.loaded:
        return
    import time
    hit = _cache.get(c.account_id)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL:
        c.allow_env, c.creds, c.loaded = hit[1], dict(hit[2]), True
        return
    from app.models.account import Account
    from app.models.database import SessionLocal
    from app.models.tenant_credential import TenantCredential
    s = None
    try:
        s = SessionLocal()  # mở phiên trong try: DB/pool lỗi → fail-closed, không ném lỗi thô
        c.allow_env = bool(s.query(Account.allow_env_fallback).filter(Account.id == c.account_id).scalar())
        c.creds = {r.provider: r.secret for r in
                   s.query(TenantCredential).filter(TenantCredential.account_id == c.account_id).all()
                   if r.status != "invalid"}
        _cache[c.account_id] = (time.monotonic(), c.allow_env, dict(c.creds))
    except Exception as exc:
        # FAIL-CLOSED cho khách: không đọc được kho khoá thì KHÔNG rơi về khoá Mắt Bão
        logger.error("tenant credential load failed for account=%s: %s", c.account_id, exc)
        c.allow_env, c.creds = False, {}
    finally:
        if s is not None:
            s.close()
    c.loaded = True


def _provider_value(secret: str, json_key: Optional[str]) -> Optional[str]:
    if json_key is None:
        return secret
    try:
        return (json.loads(secret) or {}).get(json_key)
    except (ValueError, TypeError):
        return None


def resolve_field(name: str, env_value):
    """Giá trị hiệu lực của trường khoá ``name`` cho ngữ cảnh hiện tại (xem docstring module)."""
    c = _ctx.get()
    if c is None:
        return env_value
    _load(c)
    provider = FIELD_TO_PROVIDER.get(name)
    if provider and provider in (c.creds or {}):
        return _provider_value(c.creds[provider], PROVIDERS[provider]["fields"][name])
    if c.allow_env:
        return env_value
    return None


def platform_resource_allowed() -> bool:
    """Được dùng tài nguyên RIÊNG của Mắt Bão nằm ngoài Settings (vd file service account
    data/service_account.json)? Có: job hệ thống / superadmin / account nội bộ. Khách: không."""
    c = _ctx.get()
    if c is None:
        return True
    _load(c)
    return bool(c.allow_env)


def workspace_allows_platform(workspace_id: Optional[int]) -> bool:
    """Website này được dùng tài nguyên Mắt Bão (SA, khoá env) không — theo KHÁCH SỞ HỮU
    website, không theo ngữ cảnh (job nền không có ngữ cảnh vẫn bị chặn với website khách)."""
    if not workspace_id:
        return platform_resource_allowed()
    from app.models.account import Account
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace
    s = SessionLocal()
    try:
        acc_id = s.query(Workspace.account_id).filter(Workspace.id == workspace_id).scalar()
        allow = s.query(Account.allow_env_fallback).filter(Account.id == (acc_id or 1)).scalar()
        return bool(allow) and platform_resource_allowed()
    except Exception:
        return False  # không tra được → fail-closed
    finally:
        s.close()


def resolved_secret(provider: str) -> Optional[str]:
    """Khoá chính (trường đầu) của provider cho ngữ cảnh hiện tại — dùng cho cache client."""
    from app.config import get_settings
    first_field = next(iter(PROVIDERS[provider]["fields"]))
    return getattr(get_settings(), first_field)


# Tên circuit phụ dùng chung khoá với một provider
_CIRCUIT_ALIASES = {"gemini_image": "gemini", "imagen": "gemini", "originality_ai": "originality",
                    "serp_api": "serpapi"}


def circuit_scope(api_name: str) -> Optional[str]:
    """Phạm vi circuit breaker: khoá của khách → fingerprint (khách khoá sai không làm hỏng
    khách khác); khoá Mắt Bão → None (giữ khoá Redis cũ cho dashboard Health)."""
    c = _ctx.get()
    provider = _CIRCUIT_ALIASES.get(api_name, api_name)
    if c is None or provider not in PROVIDERS:
        return None
    _load(c)
    secret = (c.creds or {}).get(provider)
    return fingerprint(secret) if secret else None


def invalidate_context() -> None:
    """Sau khi khách thêm/sửa/xoá khoá: lần đọc kế tiếp trong request nạp lại."""
    c = _ctx.get()
    if c is not None:
        c.loaded = False
        invalidate_account(c.account_id)
