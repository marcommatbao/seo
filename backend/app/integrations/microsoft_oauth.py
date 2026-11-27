"""
GenSeo AI — Microsoft OAuth Integration
=========================================
Handles Azure AD OAuth2 flow for Microsoft login.

Flow:
  1. GET  /api/v1/auth/microsoft/authorize  → returns authorization URL
  2. Microsoft redirects → frontend /auth/microsoft/callback?code=...
  3. POST /api/v1/auth/microsoft/exchange   → exchanges code for JWT
"""

from __future__ import annotations

import logging
from urllib.parse import urlencode

import httpx

from app.config import get_settings as _get_settings

logger = logging.getLogger(__name__)

_AUTHORITY = "https://login.microsoftonline.com"
_SCOPES    = ["openid", "profile", "email", "User.Read", "offline_access"]


def get_authorize_url(state: str = "") -> str:
    """Build the Microsoft authorization URL to redirect the user to."""
    s = _get_settings()
    if not s.MICROSOFT_CLIENT_ID:
        raise ValueError("MICROSOFT_CLIENT_ID is not configured")

    params = {
        "client_id":     s.MICROSOFT_CLIENT_ID,
        "response_type": "code",
        "redirect_uri":  s.MICROSOFT_REDIRECT_URI,
        "response_mode": "query",
        "scope":         " ".join(_SCOPES),
        "state":         state,
    }
    return f"{_AUTHORITY}/{s.MICROSOFT_TENANT_ID}/oauth2/v2.0/authorize?{urlencode(params)}"


async def exchange_code_for_token(code: str) -> dict:
    """Exchange authorization code for access + id tokens."""
    s = _get_settings()
    if not s.MICROSOFT_CLIENT_ID or not s.MICROSOFT_CLIENT_SECRET:
        raise ValueError("Microsoft OAuth not configured (MICROSOFT_CLIENT_ID / MICROSOFT_CLIENT_SECRET missing)")

    token_url = f"{_AUTHORITY}/{s.MICROSOFT_TENANT_ID}/oauth2/v2.0/token"
    payload = {
        "client_id":     s.MICROSOFT_CLIENT_ID,
        "client_secret": s.MICROSOFT_CLIENT_SECRET,
        "code":          code,
        "redirect_uri":  s.MICROSOFT_REDIRECT_URI,
        "grant_type":    "authorization_code",
        "scope":         " ".join(_SCOPES),
    }

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(token_url, data=payload)
        if resp.status_code != 200:
            logger.error("Microsoft token exchange failed: %s", resp.text)
            raise ValueError(f"Microsoft token exchange failed: {resp.json().get('error_description', resp.text)}")
        return resp.json()


async def get_microsoft_user(access_token: str) -> dict:
    """Fetch user profile from Microsoft Graph API."""
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            "https://graph.microsoft.com/v1.0/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        return resp.json()
