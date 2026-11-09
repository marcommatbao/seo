"""Gọi Google OAuth (đổi mã, làm mới, thu hồi, xác minh id_token)."""
from __future__ import annotations

import base64
import hashlib
from urllib.parse import urlencode

import httpx

from app.config import get_settings

AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"
REVOKE_URI = "https://oauth2.googleapis.com/revoke"
TIMEOUT = 20.0


class GoogleError(RuntimeError):
    def __init__(self, msg: str, *, reauth: bool = False):
        super().__init__(msg)
        self.reauth = reauth


def pkce_challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


def auth_url(state: str, verifier: str, nonce: str) -> str:
    s = get_settings()
    return AUTH_URI + "?" + urlencode({
        "client_id": s.google_client_id, "redirect_uri": s.redirect_uri, "response_type": "code",
        "scope": " ".join(s.allowed_scopes), "access_type": "offline", "prompt": "consent",
        "include_granted_scopes": "false", "state": state, "nonce": nonce,
        "code_challenge": pkce_challenge(verifier), "code_challenge_method": "S256",
    })


async def exchange_code(code: str, verifier: str) -> dict:
    s = get_settings()
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        r = await c.post(TOKEN_URI, data={
            "code": code, "client_id": s.google_client_id, "client_secret": s.google_client_secret,
            "redirect_uri": s.redirect_uri, "grant_type": "authorization_code", "code_verifier": verifier})
    if r.status_code != 200:
        raise GoogleError(f"Google token HTTP {r.status_code}")
    return r.json()


async def refresh(refresh_token: str, scopes: list[str]) -> dict:
    s = get_settings()
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        r = await c.post(TOKEN_URI, data={
            "client_id": s.google_client_id, "client_secret": s.google_client_secret,
            "refresh_token": refresh_token, "grant_type": "refresh_token",
            # chỉ xin lại đúng các scope đã cấp và được phép — access token mới không rộng hơn
            "scope": " ".join(sc for sc in scopes if sc in s.allowed_scopes)})
    if r.status_code == 400 and "invalid_grant" in r.text:
        raise GoogleError("Google từ chối làm mới (đã gỡ quyền / đổi mật khẩu)", reauth=True)
    if r.status_code != 200:
        raise GoogleError(f"Google refresh HTTP {r.status_code}")
    return r.json()


async def revoke(token: str) -> None:
    async with httpx.AsyncClient(timeout=TIMEOUT) as c:
        r = await c.post(REVOKE_URI, data={"token": token})
    if r.status_code != 200 and not (r.status_code == 400 and "invalid_token" in r.text):
        raise GoogleError(f"Google revoke HTTP {r.status_code}")


def verify_id_token(token: str, nonce: str) -> dict:
    from google.auth.transport import requests as ga_requests
    from google.oauth2 import id_token
    claims = id_token.verify_oauth2_token(token, ga_requests.Request(), get_settings().google_client_id)
    if claims.get("nonce") != nonce:
        raise GoogleError("nonce không khớp")
    if not claims.get("sub"):
        raise GoogleError("id_token thiếu sub")
    return claims
