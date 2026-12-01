"""
GenSeo AI — Application Configuration  ★  v7.1
=================================================
Loads settings from environment variables (Pydantic Settings).

REQUIRED vars (app refuses to start if missing):
  JWT_SECRET_KEY  — generate: openssl rand -hex 32
  DATABASE_URL    — postgresql://user:pass@host:5432/db  (SQLite for local dev)

Khoá nhà cung cấp (Gemini, DataForSEO…) là khoá CỦA MẮT BÃO cho account nội bộ;
khách dùng khoá tự nhập — xem app/core/credentials.py (SaaS Phase 2).

All other vars are optional — features degrade gracefully if missing.
Coolify: set secrets in the project's Environment Variables panel.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

import os

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Trường khoá đọc THEO KHÁCH (SaaS Phase 2) — đồng bộ với app/core/credentials.py
# (TENANT_SCOPED_FIELDS). Liệt kê ở đây để __getattribute__ không phải import lúc đọc.
_TENANT_SCOPED_FIELDS = frozenset({
    "GEMINI_API_KEY", "DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD", "SERPAPI_KEY",
    "VALUESERP_API_KEY", "SERPER_API_KEY", "PSI_API_KEY", "PERPLEXITY_API_KEY",
    "OPENAI_API_KEY", "DEEPSEEK_API_KEY", "GROK_API_KEY", "ORIGINALITY_API_KEY",
    "GPTZERO_API_KEY", "COPYLEAKS_API_KEY", "COPYLEAKS_EMAIL",
    "BRIGHTDATA_USERNAME", "BRIGHTDATA_PASSWORD", "MATBAO_SEARCH_KEY",
    "MATBAO_SEARCH_ENABLED", "MATBAO_SEARCH_URL",
    "GOOGLE_SERVICE_ACCOUNT_PATH", "GOOGLE_APPLICATION_CREDENTIALS",
    "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "WP_SITE_URL", "WP_USERNAME", "WP_APP_PASSWORD",
    "BLOGGER_BLOG_ID", "TUMBLR_CONSUMER_KEY", "TUMBLR_CONSUMER_SECRET",
    "TUMBLR_OAUTH_TOKEN", "TUMBLR_OAUTH_SECRET", "NANO_BANANA_API_KEY",
})


class Settings(BaseSettings):
    def __getattribute__(self, name):
        value = super().__getattribute__(name)
        if name in _TENANT_SCOPED_FIELDS:
            # Mọi chỗ đọc settings.X (kể cả `settings` chụp lúc import) đều đi qua
            # đây → khoá của khách đang gọi, hoặc None = "chưa cấu hình".
            from app.core.credentials import resolve_field
            return resolve_field(name, value)
        return value

    model_config = SettingsConfigDict(
        env_file=os.path.join(BASE_DIR, ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ───────────────────────────────────────────────────
    APP_NAME: str = "GenSeo AI"
    APP_VERSION: str = "7.1.0"
    DEBUG: bool = False

    # ── Chế độ triển khai (Phase 7) ───────────────────────────────────
    # "saas"     = bản Mắt Bão vận hành (Coolify): đăng ký, gói, console khách, webhook.
    # "template" = bản khách tự cài từ thư mục mẫu Vibe Host vào tài khoản của họ: MỘT tổ
    #              chức, không đăng ký công khai / gói / console / webhook; khách trả hosting.
    DEPLOY_MODE: str = "saas"
    ORG_NAME: str = ""                   # tên tổ chức của bản cài (template); trống = giữ tên cũ

    @property
    def is_template(self) -> bool:
        return (self.DEPLOY_MODE or "").strip().lower() == "template"

    # ── Auth / JWT ────────────────────────────────────────────────────
    JWT_SECRET_KEY: str = Field(
        ...,
        description="REQUIRED — JWT signing secret. Generate: openssl rand -hex 32",
    )
    ADMIN_EMAIL: str = "admin@genseo.ai"
    ADMIN_INITIAL_PASSWORD: Optional[str] = None

    # ── Google Gemini ─────────────────────────────────────────────────
    # SaaS Phase 2: KHÔNG còn bắt buộc lúc boot — khách tự nhập khoá Gemini; env này
    # chỉ là khoá của Mắt Bão cho account nội bộ (allow_env_fallback).
    GEMINI_API_KEY: str = Field(
        "",
        description="Khoá Gemini của Mắt Bão (account nội bộ): https://aistudio.google.com/apikey",
    )
    GEMINI_MODEL: str = "gemini-3.5-flash"
    GEMINI_TEMPERATURE: float = 0.4
    GEMINI_MAX_OUTPUT_TOKENS: int = 16384
    GEMINI_PROMPT_MODEL: str = "gemini-3.1-flash-lite"

    # GEO Visibility auto-scan (Mon/Thu full + Tue–Sun quick) calls Gemini/OpenAI/
    # Perplexity for EVERY workspace automatically on boot — it silently burns the
    # Gemini quota (the free tier is only 20 req/day). OFF by default; flip to true
    # (env GEO_AUTO_SCAN_ENABLED=true) once billing is enabled on the Gemini key.
    GEO_AUTO_SCAN_ENABLED: bool = False

    # ── Database ──────────────────────────────────────────────────────
    DATABASE_URL: str = Field(
        ...,
        description="REQUIRED — PostgreSQL URL (production) or sqlite:///./genseo.db (local dev)",
    )

    # ── Redis / Celery (v7.0 Infrastructure) ──────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    @model_validator(mode="after")
    def _resolve_celery_urls(self) -> Settings:
        # Resolve after all settings sources/defaults have been validated.
        # Copy the server URL verbatim: credentials, TLS, DB and query are opaque.
        redis_configured = "REDIS_URL" in self.model_fields_set
        for field, local_default in (
            ("CELERY_BROKER_URL", "redis://localhost:6379/0"),
            ("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
        ):
            if not getattr(self, field).strip():
                setattr(self, field, self.REDIS_URL if redis_configured else local_default)
        return self

    # ── Frontend URL & CORS ───────────────────────────────────────────
    # Production: set FRONTEND_URL=https://app.genseo.ai in your .env
    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    # ── Backend Self-Reference URL ────────────────────────────────────
    # Production: set BACKEND_API_URL=https://api.genseo.ai in your .env
    BACKEND_API_URL: str = "http://localhost:8000"

    # ── DataForSEO ────────────────────────────────────────────────────
    DATAFORSEO_LOGIN: Optional[str] = None
    DATAFORSEO_PASSWORD: Optional[str] = None

    # ── Gemini Image Generation ─────────────────────────────────────────
    # Imagen (predict API) was removed from the Gemini Developer API by
    # Google — it now requires Vertex AI/Enterprise Agent Platform mode —
    # so these default to native Gemini image models via generate_content.
    IMAGE_PROVIDER: str = "gemini"
    IMAGE_MODEL_FEATURED: str = "gemini-3-pro-image"
    IMAGE_MODEL_SECTION: str = "gemini-3.1-flash-image"

    @field_validator("IMAGE_MODEL_FEATURED", "IMAGE_MODEL_SECTION", mode="after")
    @classmethod
    def _reject_legacy_imagen_model(cls, v: str) -> str:
        # A stale "imagen-*" value (e.g. from an old Coolify env var) would
        # crash every call — Imagen's predict API is Vertex-AI-only now.
        # Self-heal to a working native Gemini image model instead.
        if v and "imagen" in v.lower():
            return "gemini-3.1-flash-image"
        return v

    # ── Auto-Post Social Publisher ────────────────────────────────────
    BLOGGER_BLOG_ID: Optional[str] = None
    TUMBLR_CONSUMER_KEY: Optional[str] = None
    TUMBLR_CONSUMER_SECRET: Optional[str] = None
    TUMBLR_OAUTH_TOKEN: Optional[str] = None
    TUMBLR_OAUTH_SECRET: Optional[str] = None


    # ── BrightData (Proxy Rotation) ───────────────────────────────────
    BRIGHTDATA_USERNAME: Optional[str] = None
    BRIGHTDATA_PASSWORD: Optional[str] = None
    BRIGHTDATA_HOST: str = "brd.superproxy.io"
    BRIGHTDATA_PORT: int = 22225

    # ── Google Service Account + OAuth2 ───────────────────────────────
    GOOGLE_SERVICE_ACCOUNT_PATH: Optional[str] = None
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    GSC_CLIENT_SECRET_PATH: Optional[str] = "./keys/client_secret.json"
    GSC_CLIENT_ID: Optional[str] = None
    GSC_CLIENT_SECRET: Optional[str] = None
    # SaaS Phase 3: đường callback OAuth Google — phải TRÙNG redirect URI đã đăng ký trên
    # Google Cloud (client hiện tại đăng ký đường này, nên giữ mặc định để khỏi sửa console).
    GOOGLE_OAUTH_REDIRECT_PATH: str = "/api/v1/gsc-command/oauth/callback"
    # Kết nối Google qua CỔNG CHUNG của Mắt Bão (GenSeo Connect, connect/ trong repo):
    #   "direct" = OAuth client riêng (GSC_CLIENT_ID/SECRET) như trước
    #   "broker" = qua cổng — bản cài KHÔNG giữ client_secret lẫn refresh token
    GOOGLE_AUTH_MODE: str = "direct"
    CONNECT_URL: Optional[str] = None          # https://<cổng>
    CONNECT_ID: Optional[str] = None           # mã bản cài do Mắt Bão cấp
    CONNECT_SECRET: Optional[str] = None       # bí mật bản cài (chỉ hiện một lần lúc cấp)

    # ── SaaS Phase 4: đăng ký / dùng thử / email / thanh toán ─────────
    SIGNUP_ENABLED: bool = True          # tắt để đóng đăng ký công khai
    TRIAL_DAYS: int = 14
    # SMTP của Mắt Bão (hộp thư gửi, vd no-reply@…). Chưa đặt → không gửi được mail:
    # link xác minh / lời mời hiện cho superadmin ở Console tài khoản khách để gửi tay.
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: Optional[str] = None      # vd "GenSeo AI <no-reply@ten-mien>"
    SMTP_STARTTLS: bool = True
    SMTP_SSL: bool = False               # cổng 465
    # Cổng bán hàng gọi webhook kích hoạt gói, ký HMAC-SHA256 bằng bí mật này.
    BILLING_WEBHOOK_SECRET: Optional[str] = None

    # Rate limiting (slowapi). Default applies to every route per user / API
    # key / client IP; paid-API routes add tighter per-route limits.
    RATE_LIMIT_DEFAULT: str = "300/minute"
    # None = use REDIS_URL; "" = in-process memory only.
    RATE_LIMIT_STORAGE_URI: Optional[str] = None

    # Paid-API / crawl budgets per workspace (0 = unlimited).
    MAX_TRACKED_KEYWORDS_PER_WORKSPACE: int = 2000
    MAX_AUDIT_SCHEDULES_PER_WORKSPACE: int = 10
    MAX_SCHEDULED_CRAWL_PAGES: int = 5000

    # A staff session can be refreshed for at most this long after login.
    SESSION_MAX_AGE_HOURS: int = 168

    @property
    def resolved_google_sa_path(self) -> Optional[str]:
        p = self.GOOGLE_SERVICE_ACCOUNT_PATH
        if p is None:
            return None
        import os
        if os.path.isabs(p):
            return p
        return os.path.abspath(os.path.join(BASE_DIR, p.replace('./', '')))

    # ── Matbao Search API (internal unified search with auto-fallback) ──
    MATBAO_SEARCH_ENABLED: bool = False
    MATBAO_SEARCH_URL: str = "https://search-api.manager.dev.matbao.ai"
    MATBAO_SEARCH_KEY: Optional[str] = None

    # ── SerpApi & Other SERP/Audit APIs ────────────────────────────────
    SERPAPI_KEY: Optional[str] = None
    SERPER_API_KEY: Optional[str] = None
    VALUESERP_API_KEY: Optional[str] = None
    PSI_API_KEY: Optional[str] = None

    # ── Perplexity AI (SERP Research) ────────────────────────────────
    PERPLEXITY_API_KEY: Optional[str] = None

    # ── OpenAI (AI Visibility Monitor) ────────────────────────────────
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4o-mini"

    # ── DeepSeek (AI Visibility Monitor — OpenAI-compatible API) ──────
    DEEPSEEK_API_KEY: Optional[str] = None
    DEEPSEEK_MODEL: str = "deepseek-chat"

    # ── Grok / xAI (AI Visibility Monitor — OpenAI-compatible API) ────
    GROK_API_KEY: Optional[str] = None
    GROK_MODEL: str = "grok-2-latest"

    # ── Telegram Bot ──────────────────────────────────────────────────
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_CHAT_ID: Optional[str] = None

    # Aliases used by infrastructure layer
    @property
    def TELEGRAM_DEFAULT_BOT_TOKEN(self) -> Optional[str]:
        return self.TELEGRAM_BOT_TOKEN

    @property
    def TELEGRAM_DEFAULT_CHAT_ID(self) -> Optional[str]:
        return self.TELEGRAM_CHAT_ID

    # ── Originality.ai ────────────────────────────────────────────────
    ORIGINALITY_API_KEY: Optional[str] = None

    # ── Content Quality — AI Detection & Plagiarism ───────────────────
    GPTZERO_API_KEY: Optional[str] = None        # free 10k words/tháng tại gptzero.me
    COPYLEAKS_API_KEY: Optional[str] = None
    COPYLEAKS_EMAIL: Optional[str] = None
    COPYLEAKS_WEBHOOK_URL: Optional[str] = None

    # ── Key Encryption (GSC token at-rest encryption) ────────────────
    # Generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    KEY_ENCRYPTION_SECRET: Optional[str] = None

    # ── Microsoft OAuth (SSO) ─────────────────────────────────────────
    MICROSOFT_CLIENT_ID: Optional[str] = None
    MICROSOFT_CLIENT_SECRET: Optional[str] = None
    MICROSOFT_TENANT_ID: str = "common"
    MICROSOFT_REDIRECT_URI: str = "http://localhost:3000/auth/microsoft/callback"

    # ── Nano Banana (legacy — optional) ──────────────────────────────
    NANO_BANANA_API_KEY: Optional[str] = None
    NANO_BANANA_API_URL: str = "https://api.nano-banana.pro/v1"

    # ── WordPress REST API (Legacy — per-workspace) ──────────────────
    WP_SITE_URL: Optional[str] = None
    WP_USERNAME: Optional[str] = None
    WP_APP_PASSWORD: Optional[str] = None
    WP_SEO_PLUGIN: str = "rankmath"
    WP_MAX_AUTOFIX_PER_MIN: int = 10

    # ── Scheduler ─────────────────────────────────────────────────────
    PUBLISH_CHECK_INTERVAL_MINUTES: int = 5
    MAX_PUBLISH_PER_CYCLE: int = 10

    # ── Rank Tracker Cost Guard ────────────────────────────────────────
    # Giới hạn số keywords check per ngày (0 = không giới hạn)
    RANK_DAILY_KEYWORD_CAP: int = 500

    # ── GEO Visibility Auto-Scan Cost Guard ─────────────────────────────
    # Giới hạn số lượt gọi Gemini/ngày cho GEO auto-scan (0 = không giới hạn).
    # Chỉ workspace có geo_scan_enabled=True mới được scan; cap này là lưới
    # an toàn thứ 2 phòng khi nhiều workspace cùng bật.
    GEO_SCAN_DAILY_GEMINI_CAP: int = 300


# SDK google-genai / openai TỰ ĐỌC biến môi trường khi nhận api_key rỗng/None
# (google/genai/_api_client.py: api_key or get_env_api_key()). Khách chưa nhập khoá
# → settings trả None → SDK vẫn gọi bằng khoá Mắt Bão. Nên: Settings đọc xong thì
# GỠ các biến này khỏi os.environ; giá trị giữ trong _ENV_SNAPSHOT để mọi lần tạo
# lại Settings (vd sau cache_clear) vẫn có khoá cho account nội bộ.
_SDK_FALLBACK_ENV = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY")
_ENV_SNAPSHOT: dict[str, str] = {}


def _scrub_sdk_fallback_env() -> None:
    for name in _SDK_FALLBACK_ENV:
        val = os.environ.pop(name, None)
        if val and name in Settings.model_fields and name not in _ENV_SNAPSHOT:
            _ENV_SNAPSHOT[name] = val


@lru_cache()
def get_settings() -> Settings:
    """Cached singleton — call this instead of ``Settings()``."""
    _scrub_sdk_fallback_env()
    s = Settings(**_ENV_SNAPSHOT)
    _scrub_sdk_fallback_env()  # env_file (.env) có thể vừa nạp lại — gỡ lần nữa
    return s
