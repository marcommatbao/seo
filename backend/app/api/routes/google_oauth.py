"""
GenSeo AI — Kết nối Google của khách  ★ SaaS Phase 3
====================================================
POST   /api/v1/google/oauth/start                      → auth_url (state + PKCE + nonce trong Redis)
GET    <GOOGLE_OAUTH_REDIRECT_PATH>                     → callback (public; Google gọi) — xem handle_callback
GET    /api/v1/google/connections                      → kết nối của khách (không trả token)
DELETE /api/v1/google/connections/{id}                 → thu hồi phía Google + gỡ khỏi website
GET    /api/v1/google/connections/{id}/gsc-sites       → property Search Console để chọn
GET    /api/v1/google/connections/{id}/ga4-properties  → property GA4 để chọn
PUT    /api/v1/google/workspaces/{workspace_id}        → website dùng kết nối/property nào

Mọi kết nối thuộc một khách; website chỉ gắn được kết nối CÙNG KHÁCH.
"""
from __future__ import annotations

import json
import logging
import secrets
from typing import Optional
from urllib.parse import urlencode

import asyncio
import hashlib

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.tenant import is_superadmin, user_account_id
from app.integrations import google_connection as gc
from app.middleware.auth_middleware import assert_workspace_access, get_current_active_user, get_db
from app.models.account import INTERNAL_ACCOUNT_ID
from app.models.auth import User
from app.models.google_connection import GoogleConnection
from app.models.workspace import Workspace

logger = logging.getLogger(__name__)
router = APIRouter()

_FLOW_KEY = "oauth_flow:{state}"
_FLOW_TTL = 600  # 10 phút để hoàn tất màn đồng ý của Google
# Cookie gắn luồng OAuth với TRÌNH DUYỆT đã bấm "Kết nối": người khác mở auth_url
# (vd kẻ xấu gửi link cho nạn nhân) thì callback không có cookie khớp → từ chối, tránh
# việc tài khoản Google của nạn nhân bị nối vào tài khoản của kẻ xấu.
_BIND_COOKIE = "genseo_goauth"


def _bind_hash(v: str) -> str:
    return hashlib.sha256((v or "").encode()).hexdigest()


def set_binding_cookie(response: Response, binding: str) -> None:
    from app.config import get_settings
    secure = get_settings().BACKEND_API_URL.startswith("https://")
    response.set_cookie(_BIND_COOKIE, binding, max_age=_FLOW_TTL, httponly=True,
                        secure=secure, samesite="lax", path="/api/v1")


class StartIn(BaseModel):
    workspace_id: Optional[int] = None
    return_to: Optional[str] = Field(None, max_length=200)


class BindIn(BaseModel):
    connection_id: Optional[int] = None   # None = bỏ gắn kết nối
    gsc_property: Optional[str] = Field(None, max_length=500)
    ga4_property_id: Optional[str] = Field(None, max_length=50)


def _safe_return_to(value: Optional[str]) -> str:
    """Chỉ đường dẫn nội bộ ("/..."), không cho chuyển hướng ra domain khác."""
    v = (value or "").strip()
    if not v.startswith("/") or v.startswith("//") or "\\" in v or "://" in v:
        return "/settings/google"
    return v


def _redirect(return_to: str, **params) -> RedirectResponse:
    from app.config import get_settings
    sep = "&" if "?" in return_to else "?"
    return RedirectResponse(url=f"{get_settings().FRONTEND_URL}{return_to}{sep}{urlencode(params)}")


def _own_connection(db: Session, conn_id: int, user) -> GoogleConnection:
    row = db.query(GoogleConnection).filter(GoogleConnection.id == conn_id).first()
    if row is None or (not is_superadmin(user) and
                       (row.account_id or INTERNAL_ACCOUNT_ID) != user_account_id(user)):
        raise HTTPException(status_code=404, detail="Không tìm thấy kết nối Google")
    return row


def _conn_out(db: Session, row: GoogleConnection, allowed_ws: Optional[list[int]] = None) -> dict:
    q = db.query(Workspace.site_url).filter(Workspace.google_connection_id == row.id)
    if allowed_ws is not None:  # chỉ hiện website người gọi được xem
        q = q.filter(Workspace.id.in_(allowed_ws or [-1]))
    sites = [w for (w,) in q.all()]
    return {
        "id": row.id, "google_email": row.google_email, "google_name": row.google_name,
        "status": row.status, "last_error": row.last_error,
        "has_gsc": row.has_scope(gc.SCOPE_GSC), "has_ga4": row.has_scope(gc.SCOPE_GA4),
        "websites": sites, "created_at": row.created_at.isoformat() if row.created_at else None,
    }


# ── Bắt đầu OAuth ───────────────────────────────────────────────────────

def start_flow(user, *, workspace_id: Optional[int], return_to: Optional[str], db: Session,
               response: Response) -> dict:
    """Dùng chung cho /google/oauth/start và route cũ /gsc-command/oauth/authorize.
    Đặt cookie gắn luồng với trình duyệt này (xem _BIND_COOKIE)."""
    from app.infrastructure import get_redis
    if user.role == "viewer":
        raise HTTPException(status_code=403, detail="Tài khoản chỉ xem không được kết nối Google")
    account_id = user_account_id(user)
    if workspace_id is not None:
        if workspace_id <= 0:
            raise HTTPException(status_code=400, detail="workspace_id không hợp lệ")
        assert_workspace_access(workspace_id, user, db)
        if is_superadmin(user):  # superadmin kết nối cho website của khách → kết nối thuộc khách đó
            ws_acc = db.query(Workspace.account_id).filter(Workspace.id == workspace_id).scalar()
            account_id = ws_acc or INTERNAL_ACCOUNT_ID
    verifier, state, nonce = secrets.token_urlsafe(64), secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    binding = secrets.token_urlsafe(32)
    try:
        url = gc.build_auth_url(state, verifier, nonce)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=gc.error_detail(exc))
    get_redis().setex(_FLOW_KEY.format(state=state), _FLOW_TTL, json.dumps({
        "kind": "google", "user_id": user.id, "account_id": account_id,
        "workspace_id": workspace_id, "return_to": _safe_return_to(return_to),
        "code_verifier": verifier, "nonce": nonce, "binding": _bind_hash(binding),
    }))
    set_binding_cookie(response, binding)
    return {"auth_url": url, "state": state}


@router.post("/oauth/start")
def oauth_start(body: StartIn, response: Response, db: Session = Depends(get_db),
                current_user: User = Depends(get_current_active_user)):
    return start_flow(current_user, workspace_id=body.workspace_id, return_to=body.return_to, db=db,
                      response=response)


# ── Callback (public) ──────────────────────────────────────────────────

def _pop_flow(state: str) -> Optional[dict]:
    from app.infrastructure import get_redis
    r = get_redis()
    key = _FLOW_KEY.format(state=state)
    try:  # lấy-và-xoá NGUYÊN TỬ: hai callback cùng state không thể cùng qua
        raw = r.getdel(key)
    except AttributeError:  # client Redis cũ / giả lập trong test
        raw = r.get(key)
        r.delete(key)
    if not raw:
        return None
    try:
        return json.loads(raw.decode() if isinstance(raw, (bytes, bytearray)) else raw)
    except (ValueError, TypeError):
        return None


async def _auto_pick_gsc_property(conn: GoogleConnection, ws: Workspace) -> None:
    """Website chưa chọn property GSC → chọn property khớp tên miền (ưu tiên sc-domain)."""
    if ws.gsc_property or not conn.access_token:
        return
    try:
        sites = await gc.list_gsc_sites(conn.access_token)
    except ValueError:
        return
    from urllib.parse import urlparse
    host = (urlparse(ws.site_url).hostname or ws.site_url or "").lower().removeprefix("www.")

    def same_host(u: str) -> bool:  # khớp chính xác (www. hoặc không) — "shop.com" ≠ "myshop.com"
        h = (urlparse(u).hostname or "").lower().removeprefix("www.")
        return u == f"sc-domain:{host}" or h == host
    ranked = sorted((s["site_url"] for s in sites if host and same_host(s["site_url"])),
                    key=lambda u: (not u.startswith("sc-domain:"), len(u)))
    if ranked:
        ws.gsc_property = ranked[0]


async def handle_callback(code: Optional[str], state: Optional[str], error: Optional[str] = None,
                          binding_cookie: Optional[str] = None, handoff: Optional[str] = None):
    """Google chuyển về đây sau màn đồng ý. Lấy user/khách/website TỪ BẢN GHI state,
    không bao giờ từ query string; trình duyệt phải là trình duyệt đã bắt đầu luồng."""
    import hmac
    from app.models.database import SessionLocal
    flow = _pop_flow(state) if state else None
    if not flow or flow.get("kind") != "google" or not flow.get("code_verifier"):
        return _redirect("/settings/google", google="error", reason="invalid_state")
    if not binding_cookie or not hmac.compare_digest(_bind_hash(binding_cookie), flow.get("binding") or ""):
        return _redirect(_safe_return_to(flow.get("return_to")), google="error", reason="browser_mismatch")
    return_to = _safe_return_to(flow.get("return_to"))
    via_broker = gc.broker_mode()
    if error or not (handoff if via_broker else code):
        reason = {"scope_not_allowed": "scope_denied", "browser_mismatch": "browser_mismatch"}.get(error or "", "")
        return _redirect(return_to, google="error", reason=reason or ("access_denied" if error else "no_code"))

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == flow.get("user_id"), User.is_active == True).first()  # noqa: E712
        if user is None or user.role == "viewer":
            return _redirect(return_to, google="error", reason="invalid_state")
        ws_id = flow.get("workspace_id")
        if ws_id:
            try:
                assert_workspace_access(ws_id, user, db)  # quyền có thể đã bị thu hồi trong 10 phút
            except HTTPException:
                return _redirect(return_to, google="error", reason="invalid_state")
        try:
            if via_broker:  # cổng đã đổi mã với Google + xác minh id_token; ta đổi mã trao tay
                claims, tokens = await gc.broker_exchange(handoff)
            else:
                tokens = await gc.exchange_code(code, flow["code_verifier"])
                claims = await asyncio.to_thread(gc.verify_id_token, tokens.get("id_token") or "", flow["nonce"])
        except Exception as exc:
            logger.warning("google oauth exchange/verify failed: %s", type(exc).__name__)
            return _redirect(return_to, google="error", reason="exchange_failed")

        try:
            conn = gc.upsert_connection(db, account_id=flow["account_id"], user_id=user.id,
                                        claims=claims, tokens=tokens)
        except HTTPException as exc:
            if exc.status_code == 402:  # vượt số tài khoản Google của gói
                return _redirect(return_to, google="error", reason="plan_limit")
            if exc.status_code == 503:  # máy chủ chưa bật mã hoá lưu trữ
                return _redirect(return_to, google="error", reason="server_config")
            raise
        if not conn.has_scope(gc.SCOPE_GSC) and not conn.has_scope(gc.SCOPE_GA4):
            return _redirect(return_to, google="error", reason="scope_denied", connection_id=conn.id)
        if ws_id:
            ws = db.query(Workspace).filter(Workspace.id == ws_id).first()
            if ws is not None and (ws.account_id or INTERNAL_ACCOUNT_ID) == conn.account_id:
                if ws.google_connection_id and ws.google_connection_id != conn.id:
                    # đổi sang tài khoản Google khác → property cũ có thể không thuộc tài khoản mới
                    ws.gsc_property = None
                    ws.ga4_property_id = None
                ws.google_connection_id = conn.id
                await _auto_pick_gsc_property(conn, ws)
                db.commit()
        params = {"google": "connected", "connection_id": conn.id}
        if not conn.has_scope(gc.SCOPE_GA4):
            params["missing"] = "ga4"
        elif not conn.has_scope(gc.SCOPE_GSC):
            params["missing"] = "gsc"
        return _redirect(return_to, **params)
    finally:
        db.close()


# ── Kết nối của khách ──────────────────────────────────────────────────

@router.get("/connections")
def list_connections(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    from app.core.tenant import accessible_workspace_ids
    q = db.query(GoogleConnection).filter(GoogleConnection.status != "revoked")
    if not is_superadmin(current_user):
        acc = user_account_id(current_user)
        q = q.filter(GoogleConnection.account_id == acc)
    allowed = accessible_workspace_ids(current_user, db)
    return {"connections": [_conn_out(db, r, allowed) for r in q.order_by(GoogleConnection.id).all()]}


@router.delete("/connections/{conn_id}")
async def delete_connection(conn_id: int, db: Session = Depends(get_db),
                            current_user: User = Depends(get_current_active_user)):
    if current_user.role not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Chỉ Quản trị viên được ngắt kết nối Google")
    row = _own_connection(db, conn_id, current_user)
    try:
        await gc.revoke(db, row)
    except gc.GoogleTemporarilyUnavailable as exc:
        raise HTTPException(status_code=503, detail=gc.error_detail(exc))
    return {"success": True}


async def _token_for(db: Session, conn_id: int, user) -> str:
    if user.role == "viewer":  # liệt kê property / làm mới token là thao tác cấu hình
        raise HTTPException(status_code=403, detail="Tài khoản chỉ xem không được thao tác kết nối Google")
    _own_connection(db, conn_id, user)
    try:
        return (await asyncio.to_thread(gc.get_credentials, conn_id)).token
    except gc.GoogleReauthRequired as exc:
        raise HTTPException(status_code=409, detail={"code": "GOOGLE_REAUTH_REQUIRED", "message": str(exc)})
    except gc.GoogleNotConnected as exc:
        raise HTTPException(status_code=404, detail=gc.error_detail(exc))
    except gc.GoogleTemporarilyUnavailable as exc:
        raise HTTPException(status_code=503, detail=gc.error_detail(exc))


@router.get("/connections/{conn_id}/gsc-sites")
async def gsc_sites(conn_id: int, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_active_user)):
    token = await _token_for(db, conn_id, current_user)
    try:
        return {"sites": await gc.list_gsc_sites(token)}
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/connections/{conn_id}/ga4-properties")
async def ga4_properties(conn_id: int, db: Session = Depends(get_db),
                         current_user: User = Depends(get_current_active_user)):
    row = _own_connection(db, conn_id, current_user)
    if not row.has_scope(gc.SCOPE_GA4):
        raise HTTPException(status_code=409, detail={"code": "GA4_SCOPE_MISSING",
                                                     "message": "Kết nối này chưa được cấp quyền Google Analytics"})
    token = await _token_for(db, conn_id, current_user)
    try:
        return {"properties": await gc.list_ga4_properties(token)}
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.put("/workspaces/{workspace_id}")
async def bind_workspace(workspace_id: int, body: BindIn, db: Session = Depends(get_db),
                         current_user: User = Depends(get_current_active_user)):
    """Website dùng kết nối/property nào. Kết nối phải cùng khách với website, và property
    phải nằm trong danh sách mà tài khoản Google đó thật sự có quyền."""
    if current_user.role == "viewer":
        raise HTTPException(status_code=403, detail="Tài khoản chỉ xem không được đổi cấu hình")
    assert_workspace_access(workspace_id, current_user, db)
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if ws is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy website")
    if body.connection_id is None:
        ws.google_connection_id = None
        db.commit()
        return {"success": True, "google_connection_id": None}
    conn = _own_connection(db, body.connection_id, current_user)
    if conn.account_id != (ws.account_id or INTERNAL_ACCOUNT_ID):
        raise HTTPException(status_code=404, detail="Không tìm thấy kết nối Google")
    token = await _token_for(db, conn.id, current_user)
    if body.gsc_property:
        allowed = {s["site_url"] for s in await gc.list_gsc_sites(token)}
        if body.gsc_property not in allowed:
            raise HTTPException(status_code=400, detail="Tài khoản Google này không có quyền trên property Search Console đã chọn")
        ws.gsc_property = body.gsc_property
    if body.ga4_property_id:
        if not conn.has_scope(gc.SCOPE_GA4):
            raise HTTPException(status_code=409, detail="Kết nối này chưa được cấp quyền Google Analytics")
        allowed = {p["property_id"] for p in await gc.list_ga4_properties(token)}
        if body.ga4_property_id not in allowed:
            raise HTTPException(status_code=400, detail="Tài khoản Google này không có quyền trên property GA4 đã chọn")
        ws.ga4_property_id = body.ga4_property_id
    ws.google_connection_id = conn.id
    db.commit()
    return {"success": True, "google_connection_id": conn.id, "gsc_property": ws.gsc_property,
            "ga4_property_id": ws.ga4_property_id}
