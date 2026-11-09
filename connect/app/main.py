"""
GenSeo Connect — cổng đăng nhập Google chung của Mắt Bão (thiết kế: docs/OAUTH-BROKER-DESIGN.md)
================================================================================================
Một OAuth client Google (đã xác minh) + một redirect URI cố định cho MỌI bản cài GenSeo.

  GET  /authorize   bản cài chuyển trình duyệt tới đây (tham số ký HMAC bằng bí mật của bản cài)
  GET  /callback    Google trả về; cổng giữ refresh token, trao mã dùng 1 lần cho bản cài
  POST /token       bản cài (ký HMAC) đổi mã trao tay → handle + access token, hoặc xin access token mới
  POST /revoke      bản cài ngắt kết nối → thu hồi phía Google
  /admin/...        Mắt Bão cấp / thu hồi bản cài (Bearer CONNECT_ADMIN_TOKEN)
  GET  /healthz

Nguyên tắc: refresh token và client_secret KHÔNG BAO GIỜ rời cổng; chỉ scope chỉ đọc; chỉ bản
cài đã đăng ký; mã trao tay 1 lần/60 giây; trình duyệt kết thúc phải là trình duyệt đã bắt đầu.
"""
from __future__ import annotations

import hmac
import json
import logging
import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta
from typing import Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field

from app import db as D
from app import google as G
from app import security as S
from app.config import get_settings

logger = logging.getLogger("genseo_connect")
app = FastAPI(title="GenSeo Connect", docs_url=None, redoc_url=None, openapi_url=None)

BIND_COOKIE = "gconnect_bind"


# ── tiện ích ──────────────────────────────────────────────────────────

_hits: dict[str, deque] = defaultdict(deque)
_MAX_RATE_KEYS = 20000


def _rate(key: str, limit: int, window: int = 60) -> None:
    """Giới hạn đơn giản trong tiến trình (1 bản chạy). Vượt → 429. Số khoá có trần."""
    now = time.monotonic()
    if key not in _hits and len(_hits) >= _MAX_RATE_KEYS:
        for k in [k for k, q in list(_hits.items()) if not q or q[-1] < now - window][: _MAX_RATE_KEYS // 2]:
            _hits.pop(k, None)
        if len(_hits) >= _MAX_RATE_KEYS:
            raise HTTPException(429, "Quá nhiều yêu cầu, thử lại sau")
    q = _hits[key]
    while q and q[0] < now - window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Quá nhiều yêu cầu, thử lại sau")
    q.append(now)


def _ip(request: Request) -> str:
    """IP khách theo số proxy TIN CẬY đứng trước (CONNECT_TRUSTED_PROXY_HOPS) — phần đầu của
    X-Forwarded-For do khách tự điền nên không tin."""
    hops = max(0, get_settings().trusted_proxy_hops)
    parts = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    ip = parts[-hops] if hops and len(parts) >= hops else (request.client.host if request.client else "")
    return ip[:64]


def _audit(s, action: str, *, instance_id=None, connection_id=None, ok=True, detail=None, ip=None) -> None:
    s.add(D.Audit(action=action, instance_id=instance_id, connection_id=connection_id, ok=ok,
                  detail=(detail or "")[:300] or None, ip=ip))


def _with_params(url: str, **params) -> str:
    p = urlparse(url)
    q = parse_qsl(p.query, keep_blank_values=True) + [(k, v) for k, v in params.items() if v is not None]
    return urlunparse(p._replace(query=urlencode(q)))


_NO_STORE = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


def _error_page(msg: str, status: int = 400) -> HTMLResponse:
    from html import escape
    return HTMLResponse(f"<!doctype html><meta charset=utf-8><title>GenSeo Connect</title>"
                        f"<p style='font-family:sans-serif'>{escape(msg)}</p>", status_code=status,
                        headers=_NO_STORE)


def _json_body(raw: bytes) -> dict:
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        raise HTTPException(400, "Body không phải JSON")
    if not isinstance(body, dict):
        raise HTTPException(400, "Body phải là đối tượng JSON")
    return body


def _not_found() -> JSONResponse:
    return JSONResponse({"code": "CONNECTION_NOT_FOUND"}, status_code=404)


def _other_holders(s, conn) -> int:
    """Số kết nối KHÁC (mọi bản cài) cùng tài khoản Google còn giữ refresh token. Thu hồi phía
    Google huỷ cả quyền của OAuth client chung cho tài khoản đó → chỉ thu hồi khi không còn ai dùng."""
    return s.query(D.Connection).filter(D.Connection.google_sub == conn.google_sub, D.Connection.id != conn.id,
                                        D.Connection.refresh_token_enc.isnot(None)).count()


def _instance(s, cid: str) -> D.Instance:
    inst = s.query(D.Instance).filter(D.Instance.cid == cid).first()
    if inst is None or inst.status != "active":
        raise HTTPException(403, "Bản cài không hợp lệ hoặc đã bị thu hồi")
    return inst


async def _signed_instance(s, request: Request, cid: Optional[str], ts: Optional[str], sig: Optional[str]):
    """Xác thực request của bản cài: chữ ký trên (ts, METHOD, path, sha256(body))."""
    if not (cid and ts and sig):
        raise HTTPException(401, "Thiếu chữ ký")
    _rate(f"ip:{_ip(request)}", 600)
    inst = _instance(s, cid)
    _rate(f"cid:{inst.cid}", 300)          # chỉ tạo khoá cho bản cài CÓ THẬT
    body = await request.body()
    import hashlib as _hashlib
    if not S.verify_signature(S.decrypt(inst.secret_enc), sig, ts, request.method, request.url.path,
                              _hashlib.sha256(body).hexdigest()):
        raise HTTPException(401, "Chữ ký không hợp lệ")
    return inst, body


# ── luồng đăng nhập ───────────────────────────────────────────────────

@app.get("/authorize")
def authorize(request: Request, cid: str, state: str, return_url: str, ts: str, sig: str):
    _rate(f"ip:{_ip(request)}", 60)
    s = D.session()
    try:
        inst = _instance(s, cid)
        if len(state) > 200 or not S.verify_signature(S.decrypt(inst.secret_enc), sig, ts,
                                                      "authorize", cid, state, return_url):
            return _error_page("Yêu cầu kết nối không hợp lệ hoặc đã hết hạn — quay lại ứng dụng và thử lại.")
        if not S.same_origin_prefix(return_url, inst.base_url, get_settings().instance_callback_path):
            return _error_page("Địa chỉ quay về không khớp bản cài đã đăng ký.")
        cutoff = D.now() - timedelta(days=1)       # dọn luồng / mã trao tay đã hết hạn
        s.query(D.Flow).filter(D.Flow.expires_at < cutoff).delete(synchronize_session=False)
        s.query(D.Handoff).filter(D.Handoff.expires_at < cutoff).delete(synchronize_session=False)
        flow_id, verifier, nonce, binding = (secrets.token_urlsafe(32), secrets.token_urlsafe(64),
                                             secrets.token_urlsafe(24), secrets.token_urlsafe(32))
        s.add(D.Flow(id=flow_id, instance_id=inst.id, return_url=return_url, instance_state=state,
                     code_verifier=verifier, nonce=nonce, binding_hash=S.sha256(binding),
                     expires_at=D.now() + timedelta(seconds=get_settings().flow_ttl)))
        _audit(s, "authorize", instance_id=inst.id, ip=_ip(request))
        s.commit()
        resp = RedirectResponse(G.auth_url(flow_id, verifier, nonce), status_code=302)
        resp.set_cookie(BIND_COOKIE, binding, max_age=get_settings().flow_ttl, httponly=True,
                        secure=get_settings().public_url.startswith("https://"), samesite="lax", path="/callback")
        return resp
    finally:
        s.close()


@app.get("/callback")
async def callback(request: Request, state: Optional[str] = None, code: Optional[str] = None,
                   error: Optional[str] = None):
    _rate(f"ip:{_ip(request)}", 60)
    s = D.session()
    try:
        flow = s.query(D.Flow).filter(D.Flow.id == (state or "")).first() if state else None
        if flow is None or flow.expires_at < D.now():
            return _error_page("Phiên kết nối đã hết hạn — quay lại ứng dụng và thử lại.")
        back = lambda **p: RedirectResponse(_with_params(flow.return_url, state=flow.instance_state, **p), 302,  # noqa: E731
                                            headers=_NO_STORE)
        cookie = request.cookies.get(BIND_COOKIE) or ""
        if not hmac.compare_digest(S.sha256(cookie), flow.binding_hash):
            # trình duyệt khác: KHÔNG tiêu luồng (người biết state không phá được luồng của nạn nhân)
            return back(error="browser_mismatch")
        # lấy-và-đánh-dấu NGUYÊN TỬ: hai callback cùng state không thể cùng qua
        if s.query(D.Flow).filter(D.Flow.id == flow.id, D.Flow.used == False).update(  # noqa: E712
                {"used": True}, synchronize_session=False) != 1:
            s.commit()
            return _error_page("Phiên kết nối đã được dùng — quay lại ứng dụng và thử lại.")
        s.commit()
        if error or not code:
            return back(error="access_denied" if error else "no_code")
        try:
            import asyncio as _asyncio
            tokens = await G.exchange_code(code, flow.code_verifier)
            claims = await _asyncio.to_thread(G.verify_id_token, tokens.get("id_token") or "", flow.nonce)
        except Exception as exc:
            logger.warning("exchange/verify failed: %s", type(exc).__name__)
            _audit(s, "callback", instance_id=flow.instance_id, ok=False, detail=type(exc).__name__, ip=_ip(request))
            s.commit()
            return back(error="exchange_failed")
        granted = (tokens.get("scope") or "").split()
        allowed = set(get_settings().allowed_scopes)
        if any(sc not in allowed for sc in granted):
            # Google cấp scope ngoài danh sách → không giữ token. Chỉ thu hồi phía Google khi tài
            # khoản này không còn kết nối nào khác (thu hồi huỷ cả quyền của client chung).
            others = s.query(D.Connection).filter(D.Connection.google_sub == claims["sub"],
                                                  D.Connection.refresh_token_enc.isnot(None)).count()
            if not others:
                try:
                    await G.revoke(tokens.get("refresh_token") or tokens.get("access_token") or "")
                except Exception:
                    pass
            return back(error="scope_not_allowed")
        inst = s.get(D.Instance, flow.instance_id)
        if inst is None or inst.status != "active":
            return back(error="instance_revoked")
        conn = s.query(D.Connection).filter(D.Connection.instance_id == inst.id,
                                            D.Connection.google_sub == claims["sub"]).first()
        if conn is None:
            from sqlalchemy.exc import IntegrityError
            conn = D.Connection(instance_id=inst.id, google_sub=claims["sub"], handle=secrets.token_urlsafe(24))
            s.add(conn)
            try:
                s.flush()
            except IntegrityError:            # hai callback song song cùng tài khoản → dùng dòng đã có
                s.rollback()
                conn = s.query(D.Connection).filter(D.Connection.instance_id == inst.id,
                                                    D.Connection.google_sub == claims["sub"]).one()
        conn.email, conn.name, conn.scopes, conn.status = claims.get("email"), claims.get("name"), granted, "active"
        if tokens.get("refresh_token"):
            conn.refresh_token_enc = S.encrypt(tokens["refresh_token"])
        if not conn.refresh_token_enc:
            s.commit()
            return back(error="no_refresh_token")
        s.flush()
        code_handoff = secrets.token_urlsafe(32)
        s.add(D.Handoff(code_hash=S.sha256(code_handoff), connection_id=conn.id, instance_id=inst.id,
                        access_token_enc=S.encrypt(tokens.get("access_token") or ""),
                        expires_in=int(tokens.get("expires_in") or 3600),
                        expires_at=D.now() + timedelta(seconds=get_settings().handoff_ttl)))
        _audit(s, "connect", instance_id=inst.id, connection_id=conn.id, ip=_ip(request))
        s.commit()
        resp = back(handoff=code_handoff)
        resp.delete_cookie(BIND_COOKIE, path="/callback")
        return resp
    finally:
        s.close()


# ── API cho bản cài (ký HMAC) ─────────────────────────────────────────

@app.post("/token")
async def token(request: Request, x_connect_id: Optional[str] = Header(None),
                x_connect_ts: Optional[str] = Header(None), x_connect_signature: Optional[str] = Header(None)):
    s = D.session()
    try:
        inst, raw = await _signed_instance(s, request, x_connect_id, x_connect_ts, x_connect_signature)
        body = _json_body(raw)
        if body.get("handoff"):
            h = s.get(D.Handoff, S.sha256(str(body["handoff"])))
            if h is None or h.instance_id != inst.id or h.expires_at < D.now():
                raise HTTPException(400, "Mã trao tay không hợp lệ hoặc đã hết hạn")
            if s.query(D.Handoff).filter(D.Handoff.code_hash == h.code_hash, D.Handoff.used == False).update(  # noqa: E712
                    {"used": True, "access_token_enc": None}, synchronize_session=False) != 1:
                s.commit()
                raise HTTPException(400, "Mã trao tay đã được dùng")
            access = S.decrypt(h.access_token_enc) if h.access_token_enc else ""
            conn = s.get(D.Connection, h.connection_id)
            _audit(s, "handoff", instance_id=inst.id, connection_id=conn.id, ip=_ip(request))
            s.commit()
            return {"connection": conn.handle, "sub": conn.google_sub, "email": conn.email, "name": conn.name,
                    "scopes": conn.scopes or [], "access_token": access, "expires_in": h.expires_in}
        handle = str(body.get("connection") or "")
        conn = s.query(D.Connection).filter(D.Connection.handle == handle,
                                            D.Connection.instance_id == inst.id).first()
        if conn is None or conn.status == "revoked":
            return _not_found()
        if conn.status == "needs_reauth" or not conn.refresh_token_enc:
            return JSONResponse({"code": "REAUTH_REQUIRED"}, status_code=409)
        try:
            t = await G.refresh(S.decrypt(conn.refresh_token_enc), conn.scopes or [])
        except G.GoogleError as exc:
            if exc.reauth:
                conn.status = "needs_reauth"
                _audit(s, "refresh", instance_id=inst.id, connection_id=conn.id, ok=False, detail="reauth")
                s.commit()
                return JSONResponse({"code": "REAUTH_REQUIRED"}, status_code=409)
            _audit(s, "refresh", instance_id=inst.id, connection_id=conn.id, ok=False, detail=str(exc))
            s.commit()
            return JSONResponse({"code": "GOOGLE_UNAVAILABLE"}, status_code=503)
        if t.get("refresh_token"):  # Google xoay refresh token
            conn.refresh_token_enc = S.encrypt(t["refresh_token"])
        _audit(s, "refresh", instance_id=inst.id, connection_id=conn.id)
        s.commit()
        return {"access_token": t.get("access_token"), "expires_in": int(t.get("expires_in") or 3600),
                "scopes": conn.scopes or []}
    finally:
        s.close()


@app.post("/revoke")
async def revoke(request: Request, x_connect_id: Optional[str] = Header(None),
                 x_connect_ts: Optional[str] = Header(None), x_connect_signature: Optional[str] = Header(None)):
    s = D.session()
    try:
        inst, raw = await _signed_instance(s, request, x_connect_id, x_connect_ts, x_connect_signature)
        handle = str(_json_body(raw).get("connection") or "")
        conn = s.query(D.Connection).filter(D.Connection.handle == handle,
                                            D.Connection.instance_id == inst.id).first()
        if conn is None:
            return _not_found()
        if conn.refresh_token_enc and not _other_holders(s, conn):
            try:
                await G.revoke(S.decrypt(conn.refresh_token_enc))
            except G.GoogleError:
                return JSONResponse({"code": "GOOGLE_UNAVAILABLE"}, status_code=503)  # giữ token để thu hồi lại
        conn.refresh_token_enc, conn.status = None, "revoked"
        _audit(s, "revoke", instance_id=inst.id, connection_id=conn.id)
        s.commit()
        return {"ok": True}
    finally:
        s.close()


# ── Quản trị (Mắt Bão) ───────────────────────────────────────────────

def _admin(authorization: Optional[str]) -> None:
    tok = get_settings().admin_token
    if len(tok) < 32:
        raise HTTPException(503, "CONNECT_ADMIN_TOKEN chưa cấu hình (≥ 32 ký tự)")
    given = (authorization or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), tok.encode()):
        raise HTTPException(401, "Sai mã quản trị")


class InstanceIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    base_url: str = Field(..., max_length=300)


def _check_base_url(url: str) -> str:
    p = urlparse(url.strip())
    if p.scheme != "https" or not p.netloc or p.path not in ("", "/") or p.query or p.username:
        raise HTTPException(400, "base_url phải dạng https://tên-miền (không đường dẫn)")
    return f"https://{p.netloc.lower()}"


@app.post("/admin/instances")
def create_instance(body: InstanceIn, request: Request, authorization: Optional[str] = Header(None)):
    _admin(authorization)
    s = D.session()
    try:
        secret = secrets.token_urlsafe(48)
        inst = D.Instance(cid="gc_" + secrets.token_hex(12), secret_enc=S.encrypt(secret),
                          name=body.name.strip(), base_url=_check_base_url(body.base_url))
        s.add(inst)
        s.flush()
        _audit(s, "admin_create", instance_id=inst.id, ip=_ip(request))
        s.commit()
        # Bí mật chỉ hiện MỘT lần — khách điền vào CONNECT_SECRET của bản cài
        return {"cid": inst.cid, "secret": secret, "base_url": inst.base_url, "name": inst.name}
    finally:
        s.close()


@app.get("/admin/instances")
def list_instances(authorization: Optional[str] = Header(None)):
    _admin(authorization)
    s = D.session()
    try:
        out = []
        for i in s.query(D.Instance).order_by(D.Instance.id).all():
            n = s.query(D.Connection).filter(D.Connection.instance_id == i.id, D.Connection.status != "revoked").count()
            out.append({"cid": i.cid, "name": i.name, "base_url": i.base_url, "status": i.status,
                        "connections": n, "created_at": i.created_at.isoformat()})
        return out
    finally:
        s.close()


class BaseUrlIn(BaseModel):
    base_url: str = Field(..., max_length=300)


@app.patch("/admin/instances/{cid}")
def update_instance(cid: str, body: BaseUrlIn, request: Request, authorization: Optional[str] = Header(None)):
    """Tên miền bản cài đổi (Vibe Host từng tự đổi) → cập nhật để địa chỉ quay về khớp."""
    _admin(authorization)
    s = D.session()
    try:
        inst = s.query(D.Instance).filter(D.Instance.cid == cid).first()
        if inst is None:
            raise HTTPException(404, "Không có bản cài")
        inst.base_url = _check_base_url(body.base_url)
        _audit(s, "admin_update", instance_id=inst.id, ip=_ip(request), detail=inst.base_url)
        s.commit()
        return {"cid": inst.cid, "base_url": inst.base_url}
    finally:
        s.close()


@app.post("/admin/instances/{cid}/revoke")
async def revoke_instance(cid: str, request: Request, authorization: Optional[str] = Header(None)):
    """Khách ngừng dịch vụ: chặn bản cài + thu hồi MỌI quyền Google của nó phía Google."""
    _admin(authorization)
    s = D.session()
    try:
        inst = s.query(D.Instance).filter(D.Instance.cid == cid).first()
        if inst is None:
            raise HTTPException(404, "Không có bản cài")
        inst.status, inst.revoked_at = "revoked", D.now()
        failed = 0
        for c in s.query(D.Connection).filter(D.Connection.instance_id == inst.id).all():
            if c.refresh_token_enc and _other_holders(s, c):
                c.refresh_token_enc, c.status = None, "revoked"   # bản cài khác còn dùng → chỉ bỏ bản của mình
            elif c.refresh_token_enc:
                try:
                    await G.revoke(S.decrypt(c.refresh_token_enc))
                    c.refresh_token_enc = None
                    c.status = "revoked"
                except G.GoogleError:
                    failed += 1          # giữ lại để chạy thu hồi lần nữa
            else:
                c.status = "revoked"
        _audit(s, "admin_revoke", instance_id=inst.id, ok=failed == 0, detail=f"failed={failed}", ip=_ip(request))
        s.commit()
        return {"cid": cid, "status": "revoked", "google_revoke_failed": failed}
    finally:
        s.close()


@app.get("/healthz")
def healthz():
    st = get_settings()
    db_ok = True
    try:
        s = D.session()
        s.query(D.Instance.id).first()
        s.close()
    except Exception:
        db_ok = False
    try:
        S._fernet()
        enc_ok = True
    except S.ConfigError:
        enc_ok = False
    configured = {"database": db_ok, "encryption": enc_ok, "google_client": bool(st.google_client_id and st.google_client_secret),
                  "public_url": st.public_url.startswith("https://"), "admin_token": len(st.admin_token) >= 32}
    ok = all(configured.values())
    return JSONResponse({"ok": ok, "checks": configured}, status_code=200 if db_ok else 503)


@app.exception_handler(S.ConfigError)
async def _config_error(request: Request, exc: S.ConfigError):
    logger.error("config error: %s", exc)
    return JSONResponse({"code": "SERVER_CONFIG"}, status_code=503)
