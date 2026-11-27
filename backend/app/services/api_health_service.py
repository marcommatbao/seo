"""
GenSeo AI — API Health Service  ★  v1.0
==========================================
Shared connectivity/quota check logic for every 3rd-party integration.

Extracted from app/api/routes/settings.py's `/test/*` route handlers so the
SAME logic is reused by:
  1. Settings page  → GET /settings/test/* + /settings/test-all (on-demand,
     admin-triggered — unchanged response contract).
  2. Daily quota tracker cron (app/services/quota_tracker_service.py) →
     persists one ApiHealthCheck row/service/run + alerts on OK→NOT-OK.

Each `check_*()` returns a plain dict matching the shape of
`APIConnectionStatus` in settings.py:
    {service, configured, connected, message, details}
so callers can do `APIConnectionStatus(**result)` directly.

IMPORTANT: these functions make REAL on-demand API calls (that's the point —
they're connectivity probes). They intentionally do NOT go through the
circuit breaker — a circuit breaker protects real production call sites from
cascading failures; wrapping an admin-triggered manual test would let a
single "Test connection" click flip a production circuit, which is not the
intent. See app/infrastructure/circuit_breaker.py usage at the real call
sites instead (gemini.py, dataforseo_service.py, serp_service.py,
wordpress_client.py, competitive_intel_service.py::matbao_search).
"""

from __future__ import annotations

import base64
import logging
import os
import time
from typing import Optional

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

# Pay-as-you-go balance below which a service is reported as ⚠️ (still working,
# but about to die silently). DataForSEO answers /appendix/user_data with HTTP
# 200 whether the account holds $500 or $0, so a pure connectivity probe rates a
# drained account "✅ Kết nối OK" right up until the first real task 402s — the
# ops channel then learns about it from a failed audit, not from an alert.
DATAFORSEO_LOW_BALANCE_USD = 5.0

# Prefix convention: a check that succeeded but found a degrading condition
# starts its message with this marker. quota_tracker_service derives the
# ok/warn/broken health state from it (the ApiHealthCheck table only stores
# configured/connected booleans, so the warn tier lives in the message).
WARN_PREFIX = "⚠️"


def _status(
    service: str,
    configured: bool = False,
    connected: bool = False,
    message: str = "",
    details: Optional[str] = None,
) -> dict:
    return {
        "service": service,
        "configured": configured,
        "connected": connected,
        "message": message,
        "details": details,
    }


# ══════════════════════════════════════════════════════════════════════
#  Individual checks (1:1 with settings.py's former test_* route bodies)
# ══════════════════════════════════════════════════════════════════════

async def check_gemini() -> dict:
    """Test Google Gemini API connection."""
    s = get_settings()
    if not s.GEMINI_API_KEY:
        return _status("Gemini", message="API key chưa cấu hình")
    try:
        from app.core.gemini import get_gemini_model
        model = get_gemini_model(json_mode=False, max_output_tokens=16)
        response = model.generate_content("ping")
        return _status(
            "Gemini", configured=True, connected=True,
            message=f"✅ Kết nối OK — Model: {s.GEMINI_MODEL}",
            details=response.text[:100] if response.text else "OK",
        )
    except Exception as e:
        return _status("Gemini", configured=True, connected=False, message=f"❌ {e}")


async def check_dataforseo() -> dict:
    """Test DataForSEO API connection."""
    s = get_settings()
    if not s.DATAFORSEO_LOGIN or not s.DATAFORSEO_PASSWORD:
        return _status("DataForSEO", message="Login/Password chưa cấu hình")
    try:
        creds = base64.b64encode(f"{s.DATAFORSEO_LOGIN}:{s.DATAFORSEO_PASSWORD}".encode()).decode()
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://api.dataforseo.com/v3/appendix/user_data",
                headers={"Authorization": f"Basic {creds}"},
            )
            if resp.status_code == 200:
                data = resp.json()
                money = data.get("tasks", [{}])[0].get("result", [{}])[0].get("money", {}) or {}
                balance = money.get("balance", "N/A")
                try:
                    bal = float(balance)
                except (TypeError, ValueError):
                    # Balance unreadable — auth clearly works, don't invent a verdict.
                    return _status(
                        "DataForSEO", configured=True, connected=True,
                        message=f"✅ Kết nối OK — Balance: ${balance}",
                    )
                if bal <= 0:
                    return _status(
                        "DataForSEO", configured=True, connected=False,
                        message=(
                            f"❌ Hết tiền — balance ${bal:.4f}. Mọi task SERP/keyword/backlink "
                            f"sẽ fail cho tới khi nạp tại app.dataforseo.com → Balance top-up."
                        ),
                        details=f"total_deposited: ${money.get('total', '?')}",
                    )
                if bal < DATAFORSEO_LOW_BALANCE_USD:
                    return _status(
                        "DataForSEO", configured=True, connected=True,
                        message=(
                            f"{WARN_PREFIX} Sắp hết tiền — balance ${bal:.4f} "
                            f"(ngưỡng cảnh báo ${DATAFORSEO_LOW_BALANCE_USD:.0f}). Nạp thêm trước khi "
                            f"job tự động chạy tiếp."
                        ),
                    )
                return _status(
                    "DataForSEO", configured=True, connected=True,
                    message=f"✅ Kết nối OK — Balance: ${bal:.2f}",
                )
            return _status(
                "DataForSEO", configured=True, connected=False,
                message=f"❌ HTTP {resp.status_code}: {resp.text[:200]}",
            )
    except Exception as e:
        return _status("DataForSEO", configured=True, connected=False, message=f"❌ {e}")


async def check_perplexity() -> dict:
    """Test Perplexity (Sonar) API connection."""
    s = get_settings()
    if not s.PERPLEXITY_API_KEY:
        return _status("Perplexity", message="API key chưa cấu hình")
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://api.perplexity.ai/chat/completions",
                headers={"Authorization": f"Bearer {s.PERPLEXITY_API_KEY}", "Content-Type": "application/json"},
                json={"model": "sonar", "messages": [{"role": "user", "content": "ping"}], "max_tokens": 16},
            )
            if resp.status_code == 200:
                return _status(
                    "Perplexity", configured=True, connected=True,
                    message="✅ Kết nối OK — Sonar sẵn sàng (AI Visibility / GEO / Content Decay)",
                )
            # Perplexity does NOT use one status code per failure cause: an
            # account with no API credit left answers HTTP 401 with
            # error.type == "insufficient_quota" — the exact same code as a
            # revoked/typo'd key. Mapping on the status code alone (the old
            # behaviour) reported "hết credit" for a bad key and "key sai" for
            # an empty balance, sending ops to check the wrong thing. Read
            # error.type from the body and only fall back to the status code.
            err_type, err_msg = "", ""
            try:
                err = (resp.json() or {}).get("error") or {}
                if isinstance(err, dict):
                    err_type = str(err.get("type") or "")
                    err_msg = str(err.get("message") or "")
                elif isinstance(err, str):
                    err_msg = err
            except Exception:
                pass

            if err_type == "insufficient_quota" or resp.status_code == 402:
                return _status(
                    "Perplexity", configured=True, connected=False,
                    message=(
                        f"❌ Tài khoản gắn với API key này đã hết credit "
                        f"(HTTP {resp.status_code} · insufficient_quota). Nạp credit ĐÚNG "
                        f"account/organization đã tạo key tại console.perplexity.ai — "
                        f"số dư của account khác không dùng được."
                    ),
                    details=err_msg[:300] or None,
                )
            if resp.status_code == 429:
                return _status(
                    "Perplexity", configured=True, connected=False,
                    message="❌ Vượt rate limit (HTTP 429) — giảm số call đồng thời rồi thử lại",
                    details=err_msg[:300] or None,
                )
            if resp.status_code in (401, 403):
                return _status(
                    "Perplexity", configured=True, connected=False,
                    message=f"❌ Key sai/không hợp lệ hoặc bị thu hồi (HTTP {resp.status_code})",
                    details=err_msg[:300] or None,
                )
            return _status("Perplexity", configured=True, connected=False,
                            message=f"❌ HTTP {resp.status_code}: {resp.text[:160]}")
    except Exception as e:
        return _status("Perplexity", configured=True, connected=False, message=f"❌ {e}")


async def check_gemini_image() -> dict:
    """
    Test Gemini Image API connection.

    Creating the client always "succeeds" even with a dead/wrong-scope key or
    a model the key can't use — it doesn't touch the network. So this lists
    the account's actual models (free metadata call) and confirms
    IMAGE_MODEL_FEATURED / IMAGE_MODEL_SECTION are both in it, instead of
    just checking the client object was constructed.
    """
    s = get_settings()
    if not s.GEMINI_API_KEY:
        return _status("Gemini Image", message="GEMINI_API_KEY chưa cấu hình")
    try:
        from google import genai
        client = genai.Client(api_key=s.GEMINI_API_KEY, http_options={"api_version": "v1beta"})
        available = {m.name.split("/")[-1] async for m in await client.aio.models.list(config={"page_size": 200})}
        missing = [m for m in (s.IMAGE_MODEL_FEATURED, s.IMAGE_MODEL_SECTION) if m not in available]
        if missing:
            return _status(
                "Gemini Image", configured=True, connected=False,
                message=f"❌ Model không khả dụng với API key này: {', '.join(missing)}",
                details="Imagen (predict API) đã bị Google gỡ khỏi Gemini Developer API — chỉ dùng được model gemini-*-image qua generate_content.",
            )
        return _status(
            "Gemini Image", configured=True, connected=True,
            message=f"✅ Gemini Image API sẵn sàng — Featured: {s.IMAGE_MODEL_FEATURED}, Section: {s.IMAGE_MODEL_SECTION}",
        )
    except Exception as e:
        return _status("Gemini Image", configured=True, connected=False, message=f"❌ {e}")


async def check_brightdata() -> dict:
    """Test BrightData proxy connection."""
    s = get_settings()
    if not s.BRIGHTDATA_USERNAME or not s.BRIGHTDATA_PASSWORD:
        return _status("BrightData", message="Credentials chưa cấu hình")
    try:
        proxy_url = f"http://{s.BRIGHTDATA_USERNAME}:{s.BRIGHTDATA_PASSWORD}@{s.BRIGHTDATA_HOST}:{s.BRIGHTDATA_PORT}"
        async with httpx.AsyncClient(proxies=proxy_url, timeout=20.0) as client:
            resp = await client.get("https://lumtest.com/myip.json")
            if resp.status_code == 200:
                ip_data = resp.json()
                return _status(
                    "BrightData", configured=True, connected=True,
                    message=f"✅ Proxy OK — IP: {ip_data.get('ip', 'N/A')} ({ip_data.get('country', '')})",
                )
            return _status("BrightData", configured=True, connected=False, message=f"❌ HTTP {resp.status_code}")
    except Exception as e:
        return _status("BrightData", configured=True, connected=False, message=f"❌ {e}")


async def check_serpapi() -> dict:
    """Test SerpApi connection."""
    s = get_settings()
    if not s.SERPAPI_KEY:
        return _status("SerpApi", message="API key chưa cấu hình")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://serpapi.com/account.json",
                params={"api_key": s.SERPAPI_KEY},
            )
            if resp.status_code == 200:
                data = resp.json()
                remaining = data.get("total_searches_left", "N/A")
                return _status(
                    "SerpApi", configured=True, connected=True,
                    message=f"✅ Kết nối OK — Remaining: {remaining} searches",
                )
            return _status("SerpApi", configured=True, connected=False, message=f"❌ HTTP {resp.status_code}")
    except Exception as e:
        return _status("SerpApi", configured=True, connected=False, message=f"❌ {e}")


async def check_valueserp() -> dict:
    """Test ValueSERP account connection — real GET /account balance check."""
    s = get_settings()
    if not s.VALUESERP_API_KEY:
        return _status("ValueSERP", message="API key chưa cấu hình")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://api.valueserp.com/account",
                params={"api_key": s.VALUESERP_API_KEY},
            )
            if resp.status_code == 200:
                data = resp.json()
                credits = data.get("account_info", {}).get("topup_credits_remaining", "N/A")
                return _status(
                    "ValueSERP", configured=True, connected=True,
                    message=f"✅ Kết nối OK — Credits còn lại: {credits}",
                )
            return _status("ValueSERP", configured=True, connected=False, message=f"❌ HTTP {resp.status_code}: {resp.text[:200]}")
    except Exception as e:
        return _status("ValueSERP", configured=True, connected=False, message=f"❌ {e}")


async def check_telegram(send_test_message: bool = True) -> dict:
    """Test Telegram Bot connection, optionally sending a test message.

    `send_test_message=False` is used by the unattended daily sweep: posting
    "✅ Telegram connection test OK!" into the ops channel every run is noise
    that buries the alerts the channel exists for. getMe still proves the token
    works; the sweep's own alert path proves sendMessage works.
    """
    s = get_settings()
    if not s.TELEGRAM_BOT_TOKEN:
        return _status("Telegram", message="Bot Token chưa cấu hình")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"https://api.telegram.org/bot{s.TELEGRAM_BOT_TOKEN}/getMe")
            if resp.status_code != 200:
                return _status(
                    "Telegram", configured=True, connected=False,
                    message=f"❌ Invalid bot token (HTTP {resp.status_code})",
                )
            bot_info = resp.json().get("result", {})
            bot_name = bot_info.get("username", "unknown")

            if s.TELEGRAM_CHAT_ID and send_test_message:
                msg_resp = await client.post(
                    f"https://api.telegram.org/bot{s.TELEGRAM_BOT_TOKEN}/sendMessage",
                    json={
                        "chat_id": s.TELEGRAM_CHAT_ID,
                        "text": "🤖 <b>Antigravity SEO v5.0</b>\n✅ Telegram connection test OK!",
                        "parse_mode": "HTML",
                    },
                )
                if msg_resp.status_code == 200:
                    return _status(
                        "Telegram", configured=True, connected=True,
                        message=f"✅ Bot @{bot_name} — Test message sent!",
                    )
                return _status(
                    "Telegram", configured=True, connected=False,
                    message="❌ Bot OK nhưng send message thất bại (chat_id sai?)",
                )
            if not s.TELEGRAM_CHAT_ID:
                return _status(
                    "Telegram", configured=True, connected=True,
                    message=f"✅ Bot @{bot_name} OK — Chat ID chưa cấu hình",
                )
            return _status(
                "Telegram", configured=True, connected=True,
                message=f"✅ Bot @{bot_name} OK (không gửi tin nhắn test)",
            )
    except Exception as e:
        return _status("Telegram", configured=True, connected=False, message=f"❌ {e}")


async def check_google_sa() -> dict:
    """Test Google Service Account file exists and is valid."""
    s = get_settings()
    sa_path = s.resolved_google_sa_path
    if not sa_path:
        return _status("Google SA", message="Service Account path chưa cấu hình")
    if not os.path.exists(sa_path):
        return _status("Google SA", configured=True, connected=False, message=f"❌ File không tồn tại: {sa_path}")
    try:
        import json
        with open(sa_path, "r") as f:
            sa_data = json.load(f)
        email = sa_data.get("client_email", "N/A")
        project = sa_data.get("project_id", "N/A")
        return _status(
            "Google SA", configured=True, connected=True,
            message=f"✅ SA file OK — {email}",
            details=f"Project: {project}",
        )
    except Exception as e:
        return _status("Google SA", configured=True, connected=False, message=f"❌ File lỗi: {e}")


async def check_originality() -> dict:
    """Test Originality.ai API connection."""
    s = get_settings()
    if not s.ORIGINALITY_API_KEY:
        return _status("Originality.ai", message="API key chưa cấu hình")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://api.originality.ai/api/v1/account/credits/balance",
                headers={"X-OAI-API-KEY": s.ORIGINALITY_API_KEY},
            )
            if resp.status_code == 200:
                data = resp.json()
                credits = data.get("credits", "N/A")
                return _status(
                    "Originality.ai", configured=True, connected=True,
                    message=f"✅ Kết nối OK — Credits: {credits}",
                )
            return _status("Originality.ai", configured=True, connected=False, message=f"❌ HTTP {resp.status_code}")
    except Exception as e:
        return _status("Originality.ai", configured=True, connected=False, message=f"❌ {e}")


async def check_wordpress() -> dict:
    """Test WordPress REST API connection and authentication."""
    s = get_settings()
    if not s.WP_SITE_URL or not s.WP_USERNAME or not s.WP_APP_PASSWORD:
        return _status("WordPress", message="WP credentials chưa cấu hình")
    try:
        from app.services.wordpress_client import WordPressClient
        client = WordPressClient(
            site_url=s.WP_SITE_URL,
            username=s.WP_USERNAME,
            app_password=s.WP_APP_PASSWORD,
            seo_plugin=s.WP_SEO_PLUGIN,
        )
        result = await client.test_connection()
        if result.get("connected"):
            return _status(
                "WordPress", configured=True, connected=True,
                message=f"✅ Kết nối OK — User: {result.get('user', 'N/A')} | SEO: {s.WP_SEO_PLUGIN}",
                details=f"Site: {s.WP_SITE_URL}",
            )
        return _status("WordPress", configured=True, connected=False, message=f"❌ {result.get('error', 'Unknown error')}")
    except Exception as e:
        return _status("WordPress", configured=True, connected=False, message=f"❌ {e}")


async def check_matbao_search() -> dict:
    """Test Matbao Search API — health check + live search timing."""
    s = get_settings()
    if not s.MATBAO_SEARCH_ENABLED:
        return _status("Matbao Search", message="MATBAO_SEARCH_ENABLED chưa bật")
    url = s.MATBAO_SEARCH_URL.rstrip("/")
    headers = {"Content-Type": "application/json"}
    if s.MATBAO_SEARCH_KEY:
        headers["Authorization"] = f"Bearer {s.MATBAO_SEARCH_KEY}"
    try:
        t0 = time.monotonic()
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(f"{url}/search", json={"query": "seo", "max_results": 3}, headers=headers)
            elapsed = round(time.monotonic() - t0, 2)
            if resp.status_code == 200:
                data = resp.json()
                results_count = len(data.get("results", []))
                return _status(
                    "Matbao Search", configured=True, connected=True,
                    message=f"✅ POST /search OK — {results_count} kết quả trong {elapsed}s",
                    details=f"provider: {data.get('provider_used','?')} | latency_ms: {data.get('latency_ms','?')}",
                )
            return _status(
                "Matbao Search", configured=True, connected=False,
                message=f"❌ Search API trả về lỗi: HTTP {resp.status_code} ({elapsed}s)",
            )
    except Exception as e:
        return _status("Matbao Search", configured=True, connected=False, message=f"❌ {e}")


# ══════════════════════════════════════════════════════════════════════
#  Run everything — shared by settings.py /test-all + the daily quota job
# ══════════════════════════════════════════════════════════════════════

ALL_CHECKS = [
    check_gemini,
    check_dataforseo,
    check_perplexity,
    check_gemini_image,
    check_brightdata,
    check_serpapi,
    check_valueserp,
    check_matbao_search,
    check_telegram,
    check_google_sa,
    check_originality,
    check_wordpress,
]


async def check_all(quiet: bool = False) -> list[dict]:
    """Run every check_* above. Never raises — a per-service exception is
    downgraded to a `connected=False` result so one bad integration never
    aborts the whole sweep.

    `quiet=True` (unattended cron sweep) suppresses side effects that a human
    clicking "Test all" wants but a daily job shouldn't spam — currently the
    Telegram test message.
    """
    results = []
    for fn in ALL_CHECKS:
        try:
            if quiet and fn is check_telegram:
                results.append(await fn(send_test_message=False))
            else:
                results.append(await fn())
        except Exception as e:
            name = fn.__name__.replace("check_", "").replace("_", " ").title()
            results.append(_status(name, configured=False, connected=False, message=f"❌ Check error: {e}"))
    return results
