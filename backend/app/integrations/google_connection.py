"""
GenSeo AI — OAuth Google hợp nhất (GSC + GA4, chỉ đọc)  ★ SaaS Phase 3
======================================================================
Một lần "Kết nối Google" của khách cấp cả Search Console lẫn Analytics (chỉ đọc).
Token lưu trong bảng google_connections (mã hoá), KHÔNG còn file /app/keys.

- build_auth_url / exchange_code / verify_id_token: luồng OAuth (state + PKCE S256 + nonce)
- upsert_connection: lưu/ cập nhật kết nối theo (account, tài khoản Google)
- get_credentials: Credentials sẵn dùng, tự refresh (khoá Redis chống 2 worker refresh đua)
- revoke: thu hồi phía Google + đánh dấu revoked
- list_gsc_sites / list_ga4_properties: cho khách chọn property
"""
from __future__ import annotations

import base64
import hashlib
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode

import httpx

logger = logging.getLogger(__name__)

SCOPE_GSC = "https://www.googleapis.com/auth/webmasters.readonly"
SCOPE_GA4 = "https://www.googleapis.com/auth/analytics.readonly"
OAUTH_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    SCOPE_GSC,
    SCOPE_GA4,
]
TOKEN_URI = "https://oauth2.googleapis.com/token"
AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
REVOKE_URI = "https://oauth2.googleapis.com/revoke"
_HTTP_TIMEOUT = 30.0


class GoogleNotConnected(ValueError):
    """Website chưa gắn kết nối Google nào — trạng thái "chưa cấu hình"."""


class GoogleReauthRequired(ValueError):
    """Google từ chối refresh (khách đổi mật khẩu / gỡ quyền) — cần kết nối lại."""


class GoogleTemporarilyUnavailable(ValueError):
    """Không làm mới được quyền lúc này (Google 5xx/429, mạng, cấu hình) — thử lại sau,
    KHÔNG bắt khách kết nối lại."""


class GoogleConfigurationError(GoogleTemporarilyUnavailable):
    """Administrator must repair OAuth configuration; reconnecting cannot fix it."""


def error_detail(exc):
    code = ("GOOGLE_OAUTH_CONFIG_INVALID" if isinstance(exc, GoogleConfigurationError) else
            "GOOGLE_REAUTH_REQUIRED" if isinstance(exc, GoogleReauthRequired) else
            "GOOGLE_NOT_CONNECTED" if isinstance(exc, GoogleNotConnected) else
            "GOOGLE_TEMPORARILY_UNAVAILABLE")
    return {"code": code, "message": str(exc)}


def refresh_credentials(creds):
    from google.auth.transport.requests import Request
    from google.auth.exceptions import RefreshError
    class BoundedRequest(Request):
        def __call__(self, *args, **kwargs):
            kwargs["timeout"] = _HTTP_TIMEOUT
            return super().__call__(*args, **kwargs)
    try:
        creds.refresh(BoundedRequest())
    except RefreshError as exc:
        # Classify only; provider descriptions can contain tokens or secrets.
        if "invalid_client" in str(exc):
            raise GoogleConfigurationError("Cần quản trị viên kiểm tra OAuth client ID và secret") from None
        if "invalid_grant" in str(exc):
            raise GoogleReauthRequired("Quyền Google đã hết hiệu lực — cần kết nối lại") from None
        raise GoogleTemporarilyUnavailable("Tạm thời không làm mới được quyền Google — thử lại sau") from None
    except Exception:
        raise GoogleTemporarilyUnavailable("Tạm thời không kết nối được Google — thử lại sau") from None


def readonly_scopes(scopes) -> list[str]:
    """Chỉ giữ scope chỉ đọc mà app xin. Google có thể trả thêm scope cũ đã cấp trước đây
    (vd `webmasters` có quyền ghi từ luồng cũ) — không bao giờ lưu/dùng chúng."""
    allowed = set(OAUTH_SCOPES)
    return [x for x in (scopes or []) if x in allowed]


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _client_config() -> tuple[str, str]:
    from app.services.google_oauth_settings import effective_google_oauth
    try:
        s = effective_google_oauth()
    except ValueError:
        raise GoogleConfigurationError("Cần quản trị viên kiểm tra cấu hình mã hóa Google OAuth") from None
    if not s.client_id or not s.client_secret:
        raise GoogleConfigurationError("Cần quản trị viên cấu hình Google OAuth")
    return s.client_id, s.client_secret


def redirect_uri() -> str:
    from app.config import get_settings
    s = get_settings()
    return f"{s.BACKEND_API_URL.rstrip('/')}{s.GOOGLE_OAUTH_REDIRECT_PATH}"


def pkce_challenge(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


# ── Chế độ cổng chung (GenSeo Connect) ────────────────────────────────

def broker_mode() -> bool:
    from app.services.google_oauth_settings import effective_google_oauth
    return effective_google_oauth().auth_mode == "broker"


def _broker_config() -> tuple[str, str, str]:
    from app.config import get_settings
    s = get_settings()
    url = (s.CONNECT_URL or "").rstrip("/")
    if not (url.startswith("https://") and s.CONNECT_ID and s.CONNECT_SECRET):
        raise ValueError("Máy chủ chưa cấu hình cổng kết nối Google (CONNECT_URL/CONNECT_ID/CONNECT_SECRET)")
    return url, s.CONNECT_ID, s.CONNECT_SECRET


def _broker_sign(secret: str, *parts: str) -> str:
    import hmac as _hmac
    mac = _hmac.new(secret.encode(), "\n".join(parts).encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def broker_post(path: str, body: dict) -> tuple[int, dict]:
    """POST có chữ ký tới cổng (đồng bộ — dùng được cả trong get_credentials). Lỗi mạng → (0, {})."""
    import json as _json
    import time as _time
    url, cid, secret = _broker_config()
    raw = _json.dumps(body)
    ts = str(int(_time.time()))
    sig = _broker_sign(secret, ts, "POST", path, hashlib.sha256(raw.encode()).hexdigest())
    try:
        with httpx.Client(timeout=_HTTP_TIMEOUT) as c:
            r = c.post(f"{url}{path}", content=raw, headers={
                "Content-Type": "application/json", "X-Connect-Id": cid,
                "X-Connect-Ts": ts, "X-Connect-Signature": sig})
    except httpx.HTTPError:
        return 0, {}
    try:
        data = r.json()
    except ValueError:
        data = {}
    return r.status_code, data if isinstance(data, dict) else {}


def build_auth_url(state: str, code_verifier: str, nonce: str) -> str:
    if broker_mode():
        # Cổng tự làm PKCE/nonce với Google; bản cài ký (state, địa chỉ quay về) để cổng tin.
        import time as _time
        url, cid, secret = _broker_config()
        ret, ts = redirect_uri(), str(int(_time.time()))
        return f"{url}/authorize?" + urlencode({
            "cid": cid, "state": state, "return_url": ret, "ts": ts,
            "sig": _broker_sign(secret, ts, "authorize", cid, state, ret)})
    client_id, _ = _client_config()
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": " ".join(OAUTH_SCOPES),
        "access_type": "offline",
        # KHÔNG include_granted_scopes: không gộp scope ghi đã cấp cho client này trước đây
        "prompt": "consent",          # luôn nhận refresh_token, kể cả khi đã từng đồng ý
        "state": state,
        "nonce": nonce,
        "code_challenge": pkce_challenge(code_verifier),
        "code_challenge_method": "S256",
    }
    return f"{AUTH_URI}?{urlencode(params)}"


async def exchange_code(code: str, code_verifier: str) -> dict:
    client_id, client_secret = _client_config()
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as c:
        r = await c.post(TOKEN_URI, data={
            "code": code, "client_id": client_id, "client_secret": client_secret,
            "redirect_uri": redirect_uri(), "grant_type": "authorization_code",
            "code_verifier": code_verifier,
        })
    if r.status_code != 200:
        raise ValueError(f"Google từ chối đổi mã (HTTP {r.status_code})")
    return r.json()


def verify_id_token(token: str, nonce: str) -> dict:
    """Xác minh chữ ký + audience + nonce của id_token → claims (sub, email, name)."""
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token as google_id_token
    client_id, _ = _client_config()
    claims = google_id_token.verify_oauth2_token(token, Request(), audience=client_id,
                                                 clock_skew_in_seconds=10)
    if claims.get("nonce") != nonce:
        raise ValueError("id_token nonce không khớp")
    return claims


def upsert_connection(db, *, account_id: int, user_id: Optional[int], claims: dict, tokens: dict):
    """Lưu kết nối theo (account, tài khoản Google). Kết nối lại cùng tài khoản → cập nhật dòng cũ."""
    from app.core.key_manager import require_encryption_for
    from app.models.google_connection import STATUS_ACTIVE, GoogleConnection
    require_encryption_for(account_id)  # không lưu refresh token của khách dạng thô
    sub = claims.get("sub")
    row = db.query(GoogleConnection).filter(GoogleConnection.account_id == account_id,
                                            GoogleConnection.google_sub == sub).first()
    if row is None:
        # SaaS Phase 4: số tài khoản Google theo gói (kết nối lại cùng tài khoản không tính thêm)
        from app.services.plan_limits import check_or_raise
        check_or_raise(db, account_id, "google_connections")
        row = GoogleConnection(account_id=account_id, google_sub=sub)
        db.add(row)
    row.user_id = user_id
    row.google_email = claims.get("email")
    row.google_name = claims.get("name")
    if tokens.get("broker_connection"):  # qua cổng: chỉ giữ handle, refresh token ở cổng
        row.broker_connection_id = tokens["broker_connection"]
        row.refresh_token = None
    else:
        row.broker_connection_id = None
        if tokens.get("refresh_token"):
            row.refresh_token = tokens["refresh_token"]
    row.access_token = tokens.get("access_token")
    row.access_token_expires_at = _now() + timedelta(seconds=int(tokens.get("expires_in") or 3600))
    row.granted_scopes = readonly_scopes((tokens.get("scope") or "").split())
    row.status = STATUS_ACTIVE
    row.last_error = None
    row.revoked_at = None
    db.commit()
    db.refresh(row)
    return row


def _lock(conn_id: int):
    """Khoá Redis ngắn để chỉ một worker refresh token của một kết nối tại một thời điểm.
    → (redis, key, token) — token để chỉ xoá đúng khoá của mình."""
    import secrets as _secrets
    try:
        from app.infrastructure import get_redis
        r = get_redis()
        key = f"gconn:refresh:{conn_id}"
        tok = _secrets.token_hex(8)
        for _ in range(50):  # tối đa ~10s
            if r.set(key, tok, nx=True, ex=30):
                return r, key, tok
            time.sleep(0.2)
    except Exception:
        pass
    return None, None, None


def _unlock(r, key, tok) -> None:
    if r is None:
        return
    try:
        cur = r.get(key)
        if (cur.decode() if isinstance(cur, (bytes, bytearray)) else cur) == tok:
            r.delete(key)
    except Exception:
        pass


def get_credentials(connection_id: int, db=None):
    """google.oauth2.credentials.Credentials của kết nối, đã refresh nếu sắp hết hạn."""
    from google.oauth2.credentials import Credentials
    from app.models.database import SessionLocal
    from app.models.google_connection import STATUS_ACTIVE, STATUS_REAUTH, GoogleConnection

    owned = db is None
    s = SessionLocal() if owned else db
    try:
        row = s.query(GoogleConnection).filter(GoogleConnection.id == connection_id).first()
        if row is None or row.status == "revoked":
            raise GoogleNotConnected("Kết nối Google không còn tồn tại")
        if row.status == STATUS_REAUTH:
            raise GoogleReauthRequired("Kết nối Google cần cấp lại quyền")
        if row.broker_connection_id:
            return _broker_credentials(s, row)
        client_id, client_secret = _client_config()

        def make(r):
            # scopes chỉ đọc → refresh yêu cầu đúng các scope này: access token mới CHỈ ĐỌC
            # kể cả khi refresh token cũ từng có quyền ghi.
            return Credentials(token=r.access_token, refresh_token=r.refresh_token, token_uri=TOKEN_URI,
                               client_id=client_id, client_secret=client_secret,
                               scopes=readonly_scopes(r.granted_scopes) or None,
                               expiry=r.access_token_expires_at)

        creds = make(row)
        fresh = row.access_token and row.access_token_expires_at and \
            row.access_token_expires_at > _now() + timedelta(seconds=60)
        if fresh:
            return creds
        if not row.refresh_token:
            row.status, row.last_error = STATUS_REAUTH, "Thiếu refresh token — cần kết nối lại"
            s.commit()
            raise GoogleReauthRequired(row.last_error)

        r, key, tok = _lock(connection_id)
        try:
            s.refresh(row)  # worker khác có thể vừa refresh xong
            if row.status == STATUS_REAUTH:
                raise GoogleReauthRequired("Kết nối Google cần cấp lại quyền")
            if row.status != STATUS_ACTIVE:
                raise GoogleNotConnected("Kết nối Google không còn tồn tại")
            creds = make(row)
            if row.access_token_expires_at and row.access_token_expires_at > _now() + timedelta(seconds=60):
                return make(row)
            try:
                refresh_credentials(creds)
            except GoogleReauthRequired as exc:
                row.status, row.last_error = STATUS_REAUTH, str(exc)
                s.commit()
                raise
            except GoogleTemporarilyUnavailable as exc:
                row.last_error = str(exc)
                s.commit()
                raise
            row.access_token = creds.token
            row.access_token_expires_at = (creds.expiry.replace(tzinfo=None) if creds.expiry
                                           else _now() + timedelta(seconds=3500))
            row.last_refresh_at = _now()
            row.status = STATUS_ACTIVE
            row.last_error = None
            s.commit()
            return creds
        finally:
            _unlock(r, key, tok)
    finally:
        if owned:
            s.close()


# Còn ít hơn ngưỡng này thì xin token mới. google-auth coi token "hết hạn" khi còn < 180 giây
# (REFRESH_THRESHOLD) — dùng 60 giây như bản đầu thì thư viện tự gọi refresh() và sập vì
# không có refresh token (review 15/10). Thêm lớp _BrokerCredentials để refresh() đi qua cổng.
_BROKER_MIN_TTL = timedelta(seconds=300)
_REAUTH_CODES = ("REAUTH_REQUIRED", "CONNECTION_NOT_FOUND")


def _broker_fetch(s, row, force: bool = False) -> None:
    """Xin cổng access token mới cho kết nối (có khoá Redis), cập nhật row. Chỉ coi là cần cấp lại
    quyền khi CỔNG trả mã lỗi rõ ràng — 404/409 từ proxy hay cổng đang deploy là lỗi TẠM."""
    from app.models.google_connection import STATUS_ACTIVE, STATUS_REAUTH
    r, key, tok = _lock(row.id)
    try:
        s.refresh(row)
        if not force and row.access_token_expires_at and row.access_token_expires_at > _now() + _BROKER_MIN_TTL:
            return  # worker khác vừa lấy xong
        status, data = broker_post("/token", {"connection": row.broker_connection_id})
        if (data or {}).get("code") in _REAUTH_CODES:
            row.status = STATUS_REAUTH
            row.last_error = "Cổng kết nối Google báo cần cấp lại quyền — cần kết nối lại"
            s.commit()
            raise GoogleReauthRequired(row.last_error)
        if status != 200 or not (data or {}).get("access_token"):
            row.last_error = "Tạm thời không lấy được quyền Google qua cổng — sẽ thử lại"
            s.commit()
            raise GoogleTemporarilyUnavailable(row.last_error)
        row.access_token = data["access_token"]
        row.access_token_expires_at = _now() + timedelta(seconds=int(data.get("expires_in") or 3600))
        row.last_refresh_at = _now()
        row.status = STATUS_ACTIVE
        row.last_error = None
        s.commit()
    finally:
        _unlock(r, key, tok)


def _broker_credentials(s, row):
    """Kết nối qua cổng: access token còn đủ hạn thì dùng; không thì xin cổng (cổng giữ refresh token)."""
    if not (row.access_token and row.access_token_expires_at
            and row.access_token_expires_at > _now() + _BROKER_MIN_TTL):
        _broker_fetch(s, row)
    return _BrokerCredentials.from_row(row)


def _broker_credentials_class():
    from google.oauth2.credentials import Credentials

    class BrokerCredentials(Credentials):
        """Credentials không có refresh token: refresh() xin access token mới qua cổng chung —
        thư viện Google tự gọi refresh() khi token sắp hết hạn giữa chừng (client dùng lâu)."""

        @classmethod
        def from_row(cls, row):
            c = cls(token=row.access_token, expiry=row.access_token_expires_at,
                    scopes=readonly_scopes(row.granted_scopes) or None)
            c._genseo_connection_id = row.id
            return c

        def refresh(self, request):  # noqa: ARG002 — không dùng request của google-auth
            from google.auth.exceptions import RefreshError
            from app.models.database import SessionLocal
            from app.models.google_connection import GoogleConnection
            db = SessionLocal()
            try:
                row = db.query(GoogleConnection).filter(GoogleConnection.id == self._genseo_connection_id).first()
                if row is None or not row.broker_connection_id:
                    raise RefreshError("Kết nối Google không còn tồn tại")
                try:
                    _broker_fetch(db, row, force=True)  # thư viện Google đã quyết token cần thay
                except (GoogleReauthRequired, GoogleTemporarilyUnavailable) as exc:
                    raise RefreshError(str(exc)) from exc
                self.token = row.access_token
                self.expiry = row.access_token_expires_at
            finally:
                db.close()

    return BrokerCredentials


class _LazyBrokerCredentials:
    _cls = None

    def from_row(self, row):
        if _LazyBrokerCredentials._cls is None:
            _LazyBrokerCredentials._cls = _broker_credentials_class()
        return _LazyBrokerCredentials._cls.from_row(row)


_BrokerCredentials = _LazyBrokerCredentials()


async def broker_exchange(handoff: str) -> tuple[dict, dict]:
    """Đổi mã trao tay của cổng → (claims, tokens) cùng dạng luồng trực tiếp."""
    import asyncio as _asyncio
    status, data = await _asyncio.to_thread(broker_post, "/token", {"handoff": handoff})
    if status != 200 or not (data or {}).get("sub") or not data.get("connection"):
        raise ValueError(f"Cổng kết nối Google từ chối mã trao tay (HTTP {status})")
    claims = {"sub": data["sub"], "email": data.get("email"), "name": data.get("name")}
    tokens = {"access_token": data.get("access_token"), "expires_in": data.get("expires_in"),
              "scope": " ".join(data.get("scopes") or []), "broker_connection": data["connection"]}
    return claims, tokens


async def revoke(db, row) -> None:
    """Thu hồi phía Google rồi đánh dấu revoked + gỡ khỏi các website. Google CHƯA xác nhận
    thu hồi (lỗi mạng/5xx) → giữ token và báo lỗi, để còn thu hồi lại được."""
    from app.models.google_connection import STATUS_REVOKED
    from app.models.workspace import Workspace
    token = row.refresh_token or row.access_token
    if row.broker_connection_id:
        import asyncio as _asyncio
        status, data = await _asyncio.to_thread(broker_post, "/revoke", {"connection": row.broker_connection_id})
        gone = (data or {}).get("code") == "CONNECTION_NOT_FOUND"   # cổng đã không còn kết nối này
        if not ((status == 200 and (data or {}).get("ok")) or gone):
            raise GoogleTemporarilyUnavailable("Cổng kết nối Google chưa thu hồi được quyền — thử lại sau")
        token = None  # cổng đã thu hồi phía Google
    if token:
        try:
            async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as c:
                resp = await c.post(REVOKE_URI, data={"token": token})
        except httpx.HTTPError as exc:
            raise GoogleTemporarilyUnavailable("Không liên lạc được Google để thu hồi quyền — thử lại sau") from exc
        # 200 = đã thu hồi; 400 invalid_token = token đã chết sẵn ở Google → coi như xong
        if resp.status_code != 200 and not (resp.status_code == 400 and "invalid_token" in resp.text):
            raise GoogleTemporarilyUnavailable(f"Google chưa thu hồi được quyền (HTTP {resp.status_code}) — thử lại sau")
    row.status = STATUS_REVOKED
    row.revoked_at = _now()
    row.refresh_token = None
    row.access_token = None
    db.query(Workspace).filter(Workspace.google_connection_id == row.id).update(
        {"google_connection_id": None}, synchronize_session=False)
    db.commit()


async def list_gsc_sites(access_token: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as c:
        r = await c.get("https://searchconsole.googleapis.com/webmasters/v3/sites",
                        headers={"Authorization": f"Bearer {access_token}"})
    if r.status_code != 200:
        raise ValueError(f"Search Console trả HTTP {r.status_code}")
    return [{"site_url": e.get("siteUrl"), "permission": e.get("permissionLevel")}
            for e in (r.json().get("siteEntry") or [])
            if e.get("permissionLevel") != "siteUnverifiedUser"]


async def list_ga4_properties(access_token: str) -> list[dict]:
    out: list[dict] = []
    page_token = None
    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT) as c:
        for _ in range(20):
            params = {"pageSize": 200, **({"pageToken": page_token} if page_token else {})}
            r = await c.get("https://analyticsadmin.googleapis.com/v1beta/accountSummaries",
                            params=params, headers={"Authorization": f"Bearer {access_token}"})
            if r.status_code != 200:
                raise ValueError(f"Google Analytics trả HTTP {r.status_code}")
            body = r.json()
            for acc in body.get("accountSummaries") or []:
                for p in acc.get("propertySummaries") or []:
                    out.append({"property_id": (p.get("property") or "").split("/")[-1],
                                "display_name": p.get("displayName"),
                                "account": acc.get("displayName")})
            page_token = body.get("nextPageToken")
            if not page_token:
                break
    return out
