"""
GenSeo AI — Global Settings & API Connection Test Routes  ★  v5.0
====================================================================
Endpoints to retrieve current API configuration status and
test connectivity for each integrated service.
"""

from __future__ import annotations

import logging
import os
from typing import Optional

import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel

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
