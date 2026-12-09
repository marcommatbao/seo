"""
GenSeo AI — Khoá API của khách  ★ SaaS Phase 2
==============================================
GET    /api/v1/account/credentials               danh sách nhà cung cấp + trạng thái
PUT    /api/v1/account/credentials/{provider}    nhập/thay khoá → kiểm tra thật → lưu mã hoá
POST   /api/v1/account/credentials/{provider}/verify   kiểm tra lại khoá đã lưu
DELETE /api/v1/account/credentials/{provider}    xoá khoá

Chỉ quản trị viên CỦA KHÁCH (admin) — khoá luôn thuộc khách của người gọi.
superadmin chọn khách bằng ?account_id=. KHÔNG BAO GIỜ trả khoá ra ngoài: chỉ
fingerprint (4 ký tự cuối) và trạng thái.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.credentials import CONFIGURABLE_PROVIDERS, fingerprint, invalidate_account, invalidate_context
from app.core.rate_limiter import limiter
from app.middleware.auth_middleware import get_db, require_admin, require_mfa_if_admin
from app.models.account import INTERNAL_ACCOUNT_ID, Account
from app.models.auth import User
from app.models.tenant_credential import TenantCredential

logger = logging.getLogger(__name__)
router = APIRouter()

_TIMEOUT = 20.0


class CredentialIn(BaseModel):
    # Khoá dạng chuỗi (đa số nhà cung cấp)…
    secret: Optional[str] = Field(None, max_length=500)
    # …hoặc cặp (DataForSEO: login/password, Copyleaks: email/key)
    login: Optional[str] = Field(None, max_length=255)
    password: Optional[str] = Field(None, max_length=255)
    email: Optional[str] = Field(None, max_length=255)
    key: Optional[str] = Field(None, max_length=500)


def _target_account(current_user: User, account_id: Optional[int], db: Optional[Session] = None) -> int:
    if current_user.role == "superadmin":
        acc = account_id or INTERNAL_ACCOUNT_ID
        if db is not None and db.query(Account.id).filter(Account.id == acc).first() is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản khách")
        return acc
    return current_user.account_id or INTERNAL_ACCOUNT_ID


def _provider_or_404(provider: str) -> dict:
    spec = CONFIGURABLE_PROVIDERS.get(provider)
    if not spec:
        raise HTTPException(status_code=404, detail="Nhà cung cấp không được hỗ trợ")
    return spec


def _secret_from(provider: str, body: CredentialIn) -> str:
    spec = CONFIGURABLE_PROVIDERS[provider]
    json_keys = [k for k in spec["fields"].values() if k]
    if json_keys:
        vals = {k: (getattr(body, k, None) or "").strip() for k in json_keys}
        missing = [k for k, v in vals.items() if not v]
        if missing:
            raise HTTPException(status_code=400, detail=f"Thiếu: {', '.join(missing)}")
        return json.dumps(vals)
    secret = (body.secret or "").strip()
    if len(secret) < 8:
        raise HTTPException(status_code=400, detail="Khoá quá ngắn")
    return secret


def _main_part(provider: str, secret: str) -> str:
    """Phần dùng cho fingerprint: khoá, hoặc password/key với nhà cung cấp dạng cặp."""
    if CONFIGURABLE_PROVIDERS[provider]["fields"] and any(CONFIGURABLE_PROVIDERS[provider]["fields"].values()):
        d = json.loads(secret)
        return d.get("password") or d.get("key") or ""
    return secret


async def _verify(provider: str, secret: str) -> tuple[str, Optional[str]]:
    """Gọi thử nhà cung cấp bằng khoá. → (status, lỗi). Không ghi khoá vào log/lỗi."""
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as c:
            if provider == "gemini":
                r = await c.get("https://generativelanguage.googleapis.com/v1beta/models",
                                headers={"x-goog-api-key": secret})
            elif provider == "dataforseo":
                d = json.loads(secret)
                r = await c.get("https://api.dataforseo.com/v3/appendix/user_data",
                                auth=(d["login"], d["password"]))
                if r.status_code == 200:
                    try:
                        body = r.json()
                    except ValueError:
                        return "unverified", "DataForSEO trả dữ liệu không đọc được — thử lại sau"
                    if body.get("status_code") != 20000:
                        return "invalid", (body.get("status_message") or "DataForSEO từ chối")[:300]
                    money = ((body.get("tasks") or [{}])[0].get("result") or [{}])[0].get("money") or {}
                    if (money.get("balance") or 0) <= 0:
                        return "quota_exceeded", "Tài khoản DataForSEO đã hết số dư"
                    return "valid", None
            elif provider == "serpapi":
                r = await c.get("https://serpapi.com/account.json", params={"api_key": secret})
            elif provider == "valueserp":
                r = await c.get("https://api.valueserp.com/account", params={"api_key": secret})
            elif provider == "psi":
                r = await c.get("https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
                                params={"url": "https://example.com", "category": "performance"},
                                headers={"x-goog-api-key": secret}, timeout=60.0)
            elif provider == "openai":
                r = await c.get("https://api.openai.com/v1/models", headers={"Authorization": f"Bearer {secret}"})
            elif provider == "deepseek":
                r = await c.get("https://api.deepseek.com/models", headers={"Authorization": f"Bearer {secret}"})
            elif provider == "grok":
                r = await c.get("https://api.x.ai/v1/models", headers={"Authorization": f"Bearer {secret}"})
            else:
                # Nhà cung cấp không có điểm kiểm tra miễn phí — lưu, kiểm khi dùng thật.
                return "unverified", None
    except (UnicodeEncodeError, ValueError):
        return "invalid", "Khoá chứa ký tự không hợp lệ"
    except httpx.HTTPError as exc:
        return "unverified", f"Không kết nối được tới nhà cung cấp ({type(exc).__name__}) — thử lại sau"
    if r.status_code == 200:
        return "valid", None
    if r.status_code == 429:
        return "quota_exceeded", "Nhà cung cấp báo hết hạn mức (429)"
    if r.status_code in (400, 401):
        return "invalid", f"Khoá bị từ chối (HTTP {r.status_code})"
    if r.status_code == 403:
        # 403 hay là API chưa bật / chặn IP / WAF — không kết luận khoá sai
        return "unverified", "Nhà cung cấp từ chối truy cập (HTTP 403) — kiểm tra API đã bật cho khoá này"
    return "unverified", f"Nhà cung cấp trả HTTP {r.status_code} — thử lại sau"


def _row_out(provider: str, row: Optional[TenantCredential], env_fallback: bool) -> dict:
    spec = CONFIGURABLE_PROVIDERS[provider]
    out = {
        "provider": provider, "label": spec["label"], "used_by": spec["used_by"],
        "fields": [k for k in spec["fields"].values() if k] or ["secret"],
        "configured": row is not None, "fingerprint": None, "status": None,
        "last_verified_at": None, "last_error": None,
        # account nội bộ chưa nhập khoá riêng vẫn chạy bằng khoá Mắt Bão
        "source": "tenant" if row is not None else ("platform" if env_fallback else None),
    }
    if row is not None:
        out.update(fingerprint=row.fingerprint, status=row.status, last_error=row.last_error,
                   last_verified_at=row.last_verified_at.isoformat() if row.last_verified_at else None)
    return out


@router.get("")
def list_credentials(account_id: Optional[int] = None, db: Session = Depends(get_db),
                     current_user: User = Depends(require_admin)):
    acc_id = _target_account(current_user, account_id, db)
    env_fallback = bool(db.query(Account.allow_env_fallback).filter(Account.id == acc_id).scalar())
    rows = {r.provider: r for r in db.query(TenantCredential).filter(TenantCredential.account_id == acc_id).all()}
    return {"account_id": acc_id,
            "providers": [_row_out(p, rows.get(p), env_fallback) for p in CONFIGURABLE_PROVIDERS]}


async def _save(db: Session, acc_id: int, provider: str, secret: str, user: User) -> TenantCredential:
    status, err = await _verify(provider, secret)
    if status == "invalid":
        # Không lưu khoá bị từ chối — khoá cũ (nếu có) giữ nguyên.
        raise HTTPException(status_code=400, detail={"code": "CREDENTIAL_INVALID", "provider": provider,
                                                     "message": err or "Khoá không hợp lệ"})
    row = db.query(TenantCredential).filter(TenantCredential.account_id == acc_id,
                                            TenantCredential.provider == provider).first()
    if row is None:
        row = TenantCredential(account_id=acc_id, provider=provider, created_by_user_id=user.id)
        db.add(row)
    row.secret = secret
    row.fingerprint = fingerprint(_main_part(provider, secret))
    row.status = status
    row.last_error = err
    row.last_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
    from sqlalchemy.exc import IntegrityError
    try:
        db.commit()
    except IntegrityError:  # hai lệnh lưu cùng lúc cho cùng nhà cung cấp
        db.rollback()
        raise HTTPException(status_code=409, detail="Khoá đang được cập nhật ở nơi khác — thử lại")
    db.refresh(row)
    invalidate_account(acc_id)
    invalidate_context()
    try:
        from app.services.audit_log_service import log_action
        log_action(db, action="CREDENTIAL_SET", user_id=user.id, user_email=user.email,
                   entity_type="credential", entity_id=f"account:{acc_id}", entity_name=provider,
                   status="success")
    except Exception:
        pass  # audit lỗi không được làm hỏng thao tác
    return row


@router.put("/{provider}", dependencies=[Depends(require_mfa_if_admin)])
@limiter.limit("10/minute")  # mỗi lần lưu = một lần gọi thử nhà cung cấp; chặn dò khoá hàng loạt
async def set_credential(request: Request, provider: str, body: CredentialIn, account_id: Optional[int] = None,
                         db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    _provider_or_404(provider)
    acc_id = _target_account(current_user, account_id, db)
    from app.core.key_manager import require_encryption_for
    require_encryption_for(acc_id)
    row = await _save(db, acc_id, provider, _secret_from(provider, body), current_user)
    env_fallback = bool(db.query(Account.allow_env_fallback).filter(Account.id == acc_id).scalar())
    return _row_out(provider, row, env_fallback)


@router.post("/{provider}/verify")
@limiter.limit("10/minute")
async def verify_credential(request: Request, provider: str, account_id: Optional[int] = None,
                            db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    _provider_or_404(provider)
    acc_id = _target_account(current_user, account_id, db)
    row = db.query(TenantCredential).filter(TenantCredential.account_id == acc_id,
                                            TenantCredential.provider == provider).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Chưa nhập khoá cho nhà cung cấp này")
    row.status, row.last_error = await _verify(provider, row.secret)
    row.last_verified_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    invalidate_account(acc_id)
    invalidate_context()
    env_fallback = bool(db.query(Account.allow_env_fallback).filter(Account.id == acc_id).scalar())
    return _row_out(provider, row, env_fallback)


@router.delete("/{provider}", dependencies=[Depends(require_mfa_if_admin)])
def delete_credential(provider: str, account_id: Optional[int] = None,
                      db: Session = Depends(get_db), current_user: User = Depends(require_admin)):
    _provider_or_404(provider)
    acc_id = _target_account(current_user, account_id, db)
    n = db.query(TenantCredential).filter(TenantCredential.account_id == acc_id,
                                          TenantCredential.provider == provider).delete()
    db.commit()
    invalidate_account(acc_id)
    invalidate_context()
    if n:
        try:
            from app.services.audit_log_service import log_action
            log_action(db, action="CREDENTIAL_REMOVED", user_id=current_user.id, user_email=current_user.email,
                       entity_type="credential", entity_id=f"account:{acc_id}", entity_name=provider,
                       status="success")
        except Exception:
            pass
    return {"success": True, "removed": bool(n)}
