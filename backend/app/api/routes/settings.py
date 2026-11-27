"""
GenSeo AI — Global Settings & API Connection Test Routes  ★  v5.0
====================================================================
Endpoints to retrieve current API configuration status and
test connectivity for each integrated service.
"""

from __future__ import annotations

import logging
import os
from typing import Literal, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.middleware.auth_middleware import require_superadmin
from app.models.google_oauth_settings import GoogleOAuthSettings
from app.services.google_oauth_settings import effective_google_oauth

from app.config import get_settings
from app.middleware.auth_middleware import require_platform_admin as require_admin  # SaaS Phase 1: chỉ quản trị Mắt Bão
from app.models.auth import User
from app.services import api_health_service

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  Response Models
# ══════════════════════════════════════════════════════════════════════

class APIConnectionStatus(BaseModel):
    service: str
    configured: bool = False
    connected: bool = False
    message: str = ""
    details: Optional[str] = None


class AllConnectionsResponse(BaseModel):
    services: list[APIConnectionStatus] = []
    total_configured: int = 0
    total_connected: int = 0


class GlobalSettingsResponse(BaseModel):
    """Current global settings status (masks secrets)."""
    version: str = "5.0.0"
    gemini_configured: bool = False
    gemini_model: str = ""
    dataforseo_configured: bool = False
    gemini_image_configured: bool = False
    brightdata_configured: bool = False
    google_sa_configured: bool = False
    serpapi_configured: bool = False
    telegram_configured: bool = False
    originality_configured: bool = False
    wp_configured: bool = False
    wp_seo_plugin: str = "rankmath"
    matbao_search_configured: bool = False
    perplexity_configured: bool = False
    # DataForSEO account balance (USD) — shown at a glance so you know when to
    # top up. None if not configured / lookup failed.
    dataforseo_balance: Optional[float] = None


# ══════════════════════════════════════════════════════════════════════
#  GET Current Configuration Status
# ══════════════════════════════════════════════════════════════════════

async def _dataforseo_balance(s) -> Optional[float]:
    """Best-effort DataForSEO account balance (USD). None on any failure — must
    never block the settings page."""
    if not (s.DATAFORSEO_LOGIN and s.DATAFORSEO_PASSWORD):
        return None
    try:
        import base64
        creds = base64.b64encode(f"{s.DATAFORSEO_LOGIN}:{s.DATAFORSEO_PASSWORD}".encode()).decode()
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(
                "https://api.dataforseo.com/v3/appendix/user_data",
                headers={"Authorization": f"Basic {creds}"},
            )
            if resp.status_code == 200:
                bal = resp.json().get("tasks", [{}])[0].get("result", [{}])[0].get("money", {}).get("balance")
                return round(float(bal), 2) if bal is not None else None
    except Exception:
        return None
    return None


@router.get("/status", response_model=GlobalSettingsResponse)
async def get_settings_status(_: User = Depends(require_admin)):
    """Trả về trạng thái cấu hình hiện tại (không lộ key) + số dư DataForSEO. Yêu cầu admin."""
    s = get_settings()
    return GlobalSettingsResponse(
        version=s.APP_VERSION,
        gemini_configured=bool(s.GEMINI_API_KEY),
        gemini_model=s.GEMINI_MODEL,
        dataforseo_configured=bool(s.DATAFORSEO_LOGIN and s.DATAFORSEO_PASSWORD),
        gemini_image_configured=bool(s.GEMINI_API_KEY),
        brightdata_configured=bool(s.BRIGHTDATA_USERNAME and s.BRIGHTDATA_PASSWORD),
        google_sa_configured=bool(
            s.GOOGLE_SERVICE_ACCOUNT_PATH
            and os.path.exists(s.resolved_google_sa_path or "")
        ),
        serpapi_configured=bool(s.SERPAPI_KEY),
        telegram_configured=bool(s.TELEGRAM_BOT_TOKEN and s.TELEGRAM_CHAT_ID),
        originality_configured=bool(s.ORIGINALITY_API_KEY),
        wp_configured=bool(s.WP_SITE_URL and s.WP_USERNAME and s.WP_APP_PASSWORD),
        wp_seo_plugin=s.WP_SEO_PLUGIN,
        matbao_search_configured=bool(s.MATBAO_SEARCH_ENABLED and s.MATBAO_SEARCH_URL),
        perplexity_configured=bool(s.PERPLEXITY_API_KEY),
        dataforseo_balance=await _dataforseo_balance(s),
    )


# ══════════════════════════════════════════════════════════════════════
#  Individual Connection Tests
# ══════════════════════════════════════════════════════════════════════

@router.post("/test/gemini", response_model=APIConnectionStatus)
async def test_gemini(_: User = Depends(require_admin)):
    """Test Google Gemini API connection. Yêu cầu admin — tránh trigger API call + lộ model name."""
    return APIConnectionStatus(**await api_health_service.check_gemini())


@router.post("/test/dataforseo", response_model=APIConnectionStatus)
async def test_dataforseo(_: User = Depends(require_admin)):
    """Test DataForSEO API connection. Yêu cầu admin — response lộ account balance."""
    return APIConnectionStatus(**await api_health_service.check_dataforseo())


@router.post("/test/perplexity", response_model=APIConnectionStatus)
async def test_perplexity(_: User = Depends(require_admin)):
    """Test Perplexity (Sonar) API connection. Yêu cầu admin."""
    return APIConnectionStatus(**await api_health_service.check_perplexity())


@router.post("/test/gemini-image", response_model=APIConnectionStatus)
async def test_gemini_image(_: User = Depends(require_admin)):
    """Test Gemini Image API connection. Yêu cầu admin."""
    return APIConnectionStatus(**await api_health_service.check_gemini_image())


@router.post("/test/brightdata", response_model=APIConnectionStatus)
async def test_brightdata(_: User = Depends(require_admin)):
    """Test BrightData proxy connection. Yêu cầu admin."""
    return APIConnectionStatus(**await api_health_service.check_brightdata())


@router.post("/test/serpapi", response_model=APIConnectionStatus)
async def test_serpapi(_: User = Depends(require_admin)):
    """Test SerpApi connection. Yêu cầu admin — response lộ searches remaining."""
    return APIConnectionStatus(**await api_health_service.check_serpapi())


@router.post("/test/telegram", response_model=APIConnectionStatus)
async def test_telegram(_: User = Depends(require_admin)):
    """Test Telegram Bot connection + send test message. Yêu cầu admin — tránh spam bot."""
    return APIConnectionStatus(**await api_health_service.check_telegram())


@router.post("/test/google-sa", response_model=APIConnectionStatus)
async def test_google_service_account(_: User = Depends(require_admin)):
    """Test Google Service Account file exists and is valid. Yêu cầu admin — lộ SA email + project ID."""
    return APIConnectionStatus(**await api_health_service.check_google_sa())


@router.post("/test/originality", response_model=APIConnectionStatus)
async def test_originality(_: User = Depends(require_admin)):
    """Test Originality.ai API connection. Yêu cầu admin — lộ credit balance."""
    return APIConnectionStatus(**await api_health_service.check_originality())


@router.post("/test/wordpress", response_model=APIConnectionStatus)
async def test_wordpress(_: User = Depends(require_admin)):
    """Test WordPress REST API connection and authentication. Yêu cầu admin."""
    return APIConnectionStatus(**await api_health_service.check_wordpress())


@router.post("/test/matbao-search", response_model=APIConnectionStatus)
async def test_matbao_search(_: User = Depends(require_admin)):
    """Test Matbao Search API — health check + live search timing. Yêu cầu admin."""
    return APIConnectionStatus(**await api_health_service.check_matbao_search())


@router.post("/test/valueserp", response_model=APIConnectionStatus)
async def test_valueserp(_: User = Depends(require_admin)):
    """Test ValueSERP account connection — real GET /account balance check. Yêu cầu admin."""
    return APIConnectionStatus(**await api_health_service.check_valueserp())


# ══════════════════════════════════════════════════════════════════════
#  Test ALL connections at once
# ══════════════════════════════════════════════════════════════════════

@router.post("/test-all", response_model=AllConnectionsResponse)
async def test_all_connections(_: User = Depends(require_admin)):
    """Run connection tests for all configured services. Yêu cầu admin.

    NOTE: previously missing Perplexity from this batch — fixed here now that
    it goes through the shared api_health_service.ALL_CHECKS list (also used
    by the daily quota-tracker cron, see quota_tracker_service.py).
    """
    results = []
    for result_dict in await api_health_service.check_all():
        results.append(APIConnectionStatus(**result_dict))

    return AllConnectionsResponse(
        services=results,
        total_configured=sum(1 for r in results if r.configured),
        total_connected=sum(1 for r in results if r.connected),
    )


# Google OAuth platform configuration (separate from provider connection tests).
class _GoogleOAuthRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def safe_handler(request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # FastAPI normally echoes invalid input; even malformed secrets
                # must remain write-only. Do not include input, body, or context.
                return JSONResponse(status_code=422, content={"detail": [
                    {"loc": list(error["loc"]), "type": error["type"],
                     "msg": "Giá trị cấu hình không hợp lệ"}
                    for error in exc.errors()
                ]})
        return safe_handler


_google_oauth_router = APIRouter(route_class=_GoogleOAuthRoute)


class GoogleOAuthUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: Optional[str] = Field(default=None, max_length=1024)
    client_secret: Optional[SecretStr] = None
    auth_mode: Optional[Literal["direct", "broker"]] = None


class GoogleOAuthStatus(BaseModel):
    client_id: str
    secret_configured: bool
    auth_mode: str


def _google_oauth_status(db):
    config = effective_google_oauth(db)
    return GoogleOAuthStatus(client_id=config.client_id,
                             secret_configured=bool(config.client_secret),
                             auth_mode=config.auth_mode)


@_google_oauth_router.get("/google-oauth", response_model=GoogleOAuthStatus,
            dependencies=[Depends(require_admin), Depends(require_superadmin)])
def get_google_oauth_settings(db: Session = Depends(get_db)):
    return _google_oauth_status(db)


@_google_oauth_router.put("/google-oauth", response_model=GoogleOAuthStatus,
            dependencies=[Depends(require_admin), Depends(require_superadmin)])
def save_google_oauth_settings(body: GoogleOAuthUpdate, db: Session = Depends(get_db),
                               current_user: User = Depends(require_superadmin)):
    from app.core.key_manager import key_manager
    from app.models.google_connection import GoogleConnection, STATUS_ACTIVE, STATUS_REAUTH
    from app.services.audit_log_service import log_action
    def fail(code, message, status=422):
        raise HTTPException(status, {"code": code, "message": message})
    before = effective_google_oauth(db)
    client_id = (body.client_id or "").strip() or before.client_id
    secret = body.client_secret.get_secret_value() if body.client_secret else ""
    mode = body.auth_mode or before.auth_mode
    if mode == "broker":
        from app.integrations.google_connection import _broker_config
        try:
            _broker_config()
        except ValueError:
            fail("GOOGLE_BROKER_CONFIG_INVALID", "Cổng kết nối Google chưa được cấu hình đầy đủ")
    if mode == "direct":
        if not client_id or not (secret or before.client_secret):
            fail("GOOGLE_OAUTH_CONFIG_INVALID", "Cần cấu hình đầy đủ OAuth client ID và secret")
    if client_id != before.client_id and not secret:
        fail("GOOGLE_OAUTH_CLIENT_PAIR_REQUIRED", "Đổi client ID cần nhập secret tương ứng")
    if secret and not key_manager.encryption_enabled:
        fail("GOOGLE_OAUTH_ENCRYPTION_REQUIRED", "Máy chủ chưa bật mã hóa cấu hình", 503)
    changed = []
    if client_id != before.client_id:
        changed.append("client_id")
    if secret and secret != before.client_secret:
        changed.append("client_secret")
    if mode != before.auth_mode:
        changed.append("auth_mode")
    try:
        row = db.get(GoogleOAuthSettings, 1)
        if row is None:
            row = GoogleOAuthSettings(id=1)
            db.add(row)
        if (body.client_id or "").strip():
            row.client_id = client_id
        if secret:
            row.client_secret_encrypted = key_manager.encrypt_value(secret)
        if body.auth_mode is not None:
            row.auth_mode = mode
        invalidated = 0
        query = db.query(GoogleConnection).filter(GoogleConnection.status == STATUS_ACTIVE)
        if "auth_mode" in changed:
            # Moving to broker affects direct grants; moving to direct affects broker handles.
            query = query.filter(GoogleConnection.broker_connection_id.is_(None) if mode == "broker"
                                 else GoogleConnection.broker_connection_id.isnot(None))
        elif "client_id" in changed:
            query = query.filter(GoogleConnection.broker_connection_id.is_(None))
        else:
            query = None
        if query is not None:
            # A simultaneous mode/client change also affects existing direct grants.
            if "auth_mode" in changed and "client_id" in changed and mode == "direct":
                query = db.query(GoogleConnection).filter(GoogleConnection.status == STATUS_ACTIVE)
            invalidated = query.update({GoogleConnection.status: STATUS_REAUTH,
                                       GoogleConnection.last_error: "Cấu hình OAuth thay đổi — cần kết nối lại"},
                                      synchronize_session=False)
        if changed:
            log_action(db, "UPDATE_GOOGLE_OAUTH_SETTINGS", transactional=True,
                       user_id=getattr(current_user, "id", None),
                       user_email=getattr(current_user, "email", None), user_role=current_user.role,
                       entity_type="google_oauth_settings", entity_id="1",
                       payload_after={"changed_fields": changed, "invalidated_count": invalidated})
        db.commit()
    except Exception:
        db.rollback()
        fail("GOOGLE_OAUTH_UPDATE_FAILED", "Không lưu được cấu hình OAuth — thử lại hoặc liên hệ quản trị viên", 503)
    return _google_oauth_status(db)


router.include_router(_google_oauth_router)
