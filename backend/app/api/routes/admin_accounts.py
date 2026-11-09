"""
GenSeo AI — Console Mắt Bão: tài khoản khách  ★ SaaS Phase 4
============================================================
Chỉ superadmin (+ phiên 2FA). KHÔNG có đường nào đọc khoá API hay token Google của khách.

GET   /api/v1/admin/accounts                 danh sách + mức dùng + trạng thái xác minh
POST  /api/v1/admin/accounts                 tạo khách (chủ tài khoản nhận lời mời)
PATCH /api/v1/admin/accounts/{id}            đổi gói / trạng thái / hạn / hạn mức riêng
POST  /api/v1/admin/accounts/{id}/owner-link link xác minh / lời mời cho chủ tài khoản (gửi tay khi chưa có SMTP)

POST  /api/v1/billing/webhook  (billing_router, công khai, ký HMAC) — cổng bán hàng kích hoạt/ngưng gói
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.middleware.auth_middleware import get_db, require_mfa_if_admin, require_superadmin
from app.models.account import Account, Plan
from app.models.auth import User

router = APIRouter(dependencies=[Depends(require_superadmin), Depends(require_mfa_if_admin)])
billing_router = APIRouter()


class AccountCreateIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    owner_email: EmailStr = Field(..., max_length=254)
    plan_code: str = Field("starter", max_length=32)
    status: Literal["trial", "active"] = "trial"
    billing_ref: Optional[str] = Field(None, max_length=100)


class AccountPatchIn(BaseModel):
    plan_code: Optional[str] = Field(None, max_length=32)
    status: Optional[Literal["trial", "active", "suspended", "closed"]] = None
    trial_ends_at: Optional[datetime] = None
    paid_until: Optional[datetime] = None
    billing_ref: Optional[str] = Field(None, max_length=100)
    plan_overrides_json: Optional[dict] = None


def _front(path: str) -> str:
    from app.config import get_settings
    return f"{get_settings().FRONTEND_URL.rstrip('/')}{path}"


def _account_out(db: Session, acc: Account) -> dict:
    from app.services.account_lifecycle import effective_status
    from app.services.plan_limits import usage
    owner = db.query(User).filter(User.id == acc.owner_user_id).first() if acc.owner_user_id else None
    return {
        "id": acc.id, "name": acc.name, "slug": acc.slug, "status": effective_status(db, acc),
        "plan_code": acc.plan_code, "billing_ref": acc.billing_ref,
        "owner_email": owner.email if owner else None,
        "owner_verified": bool(owner and owner.email_verified_at),
        "trial_ends_at": acc.trial_ends_at.isoformat() if acc.trial_ends_at else None,
        "paid_until": acc.paid_until.isoformat() if acc.paid_until else None,
        "created_at": acc.created_at.isoformat() if acc.created_at else None,
        "usage": {m: usage(db, acc.id, m) for m in ("websites", "members", "google_connections")},
        "plan_overrides_json": acc.plan_overrides_json,
    }


@router.get("")
def list_accounts(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Account).order_by(Account.id.desc())
    rows = [_account_out(db, a) for a in q.limit(500).all()]
    return {"accounts": [r for r in rows if not status or r["status"] == status]}


@router.post("")
async def create_account(body: AccountCreateIn, db: Session = Depends(get_db)):
    from datetime import timedelta
    from app.config import get_settings
    from app.services import account_lifecycle as lc
    from app.services.auth_service import AuthService
    from app.services.email_service import send_invite_email
    email = body.owner_email.strip().lower()
    if db.query(User.id).filter(func.lower(User.email) == email).first() is not None:
        raise HTTPException(status_code=400, detail="Email chủ tài khoản đã có tài khoản GenSeo AI")
    if db.query(Plan.code).filter(Plan.code == body.plan_code).first() is None:
        raise HTTPException(status_code=400, detail=f"Gói không tồn tại: {body.plan_code}")
    acc = Account(name=body.name.strip(), slug=lc.unique_slug(db, lc.slugify(body.name)), status=body.status,
                  plan_code=body.plan_code, billing_ref=body.billing_ref, allow_env_fallback=False)
    if body.status == "trial":
        acc.trial_ends_at = lc._now() + timedelta(days=get_settings().TRIAL_DAYS)
    else:
        acc.activated_at = lc._now()
    db.add(acc)
    db.flush()
    owner = User(email=email, display_name=email.split("@")[0],
                 password_hash=AuthService.get_password_hash(secrets.token_urlsafe(24)),
                 role="admin", account_id=acc.id, workspace_ids=[], is_active=True, invited_by=0)
    db.add(owner)
    db.flush()
    acc.owner_user_id = owner.id
    db.commit()
    link = _front(f"/accept-invite#token={lc.make_token('invite', owner.id)}")
    sent = await send_invite_email(email, "Mắt Bão", acc.name, link)
    out = _account_out(db, acc)
    out["email_sent"] = sent
    if not sent:
        out["owner_link"] = link
    return out


@router.patch("/{account_id}")
def patch_account(account_id: int, body: AccountPatchIn, db: Session = Depends(get_db)):
    from app.services import account_lifecycle as lc
    acc = db.query(Account).filter(Account.id == account_id).first()
    if acc is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    if account_id == 1 and body.status in ("suspended", "closed"):
        raise HTTPException(status_code=400, detail="Không tạm ngưng tài khoản nội bộ Mắt Bão")
    data = body.model_dump(exclude_unset=True)
    if "plan_code" in data and db.query(Plan.code).filter(Plan.code == data["plan_code"]).first() is None:
        raise HTTPException(status_code=400, detail=f"Gói không tồn tại: {data['plan_code']}")
    now = lc._now()
    if data.get("paid_until") and data["paid_until"].replace(tzinfo=None) < now:
        raise HTTPException(status_code=400, detail="Hạn gói (paid_until) đang ở quá khứ")
    for k, v in data.items():
        setattr(acc, k, v)
    # Mở lại tài khoản mà hạn cũ đã qua → không để bị tạm ngưng lại ngay lần kiểm sau
    if data.get("status") == "trial" and (acc.trial_ends_at is None or acc.trial_ends_at < now):
        from datetime import timedelta
        from app.config import get_settings
        acc.trial_ends_at = now + timedelta(days=get_settings().TRIAL_DAYS)
    if data.get("status") == "active" and "paid_until" not in data and acc.paid_until and acc.paid_until < now:
        raise HTTPException(status_code=400, detail="Kích hoạt lại cần hạn gói mới (paid_until)")
    if data.get("status") == "suspended":
        acc.suspended_at = lc._now()
    elif data.get("status") in ("trial", "active"):
        acc.suspended_at = None
    db.commit()
    return _account_out(db, acc)


@router.post("/{account_id}/owner-link")
def owner_link(account_id: int, db: Session = Depends(get_db)):
    """Đường dẫn cho chủ tài khoản: xác minh email (tự đăng ký) hoặc nhận lời mời (do Mắt Bão tạo)."""
    from app.services import account_lifecycle as lc
    acc = db.query(Account).filter(Account.id == account_id).first()
    owner = db.query(User).filter(User.id == acc.owner_user_id).first() if acc and acc.owner_user_id else None
    if owner is None:
        raise HTTPException(status_code=404, detail="Tài khoản không có chủ")
    if owner.email_verified_at is not None:
        raise HTTPException(status_code=400, detail="Chủ tài khoản đã xác minh — không cần đường dẫn")
    if acc.status == "pending":
        return {"kind": "verify_email", "link": _front(f"/verify-email#token={lc.make_token('verify_email', owner.id)}")}
    return {"kind": "invite", "link": _front(f"/accept-invite#token={lc.make_token('invite', owner.id)}")}


# ── Webhook thanh toán ─────────────────────────────────────────────────

class BillingEvent(BaseModel):
    event_id: str = Field(..., min_length=8, max_length=100)   # duy nhất mỗi sự kiện — chống phát lại
    event: Literal["activate", "suspend"]
    account_id: Optional[int] = None
    email: Optional[EmailStr] = None           # email chủ tài khoản (khi cổng bán hàng không biết account_id)
    plan_code: Optional[str] = Field(None, max_length=32)
    paid_until: Optional[datetime] = None
    billing_ref: Optional[str] = Field(None, max_length=100)


@billing_router.post("/webhook")
async def billing_webhook(request: Request, db: Session = Depends(get_db)):
    """Ký: X-GenSeo-Timestamp (giây) + X-GenSeo-Signature = hex(HMAC-SHA256(secret, "{ts}.{body}")).
    Lệch giờ > 5 phút → từ chối (chống phát lại)."""
    from app.config import get_settings
    from app.services import account_lifecycle as lc
    secret = get_settings().BILLING_WEBHOOK_SECRET
    if not secret or len(secret) < 32:
        raise HTTPException(status_code=503, detail="Webhook thanh toán chưa được cấu hình (bí mật ≥ 32 ký tự)")
    raw = await request.body()
    ts = request.headers.get("x-genseo-timestamp", "")
    sig = request.headers.get("x-genseo-signature", "")
    if not ts.isdigit() or abs(time.time() - int(ts)) > 300:
        raise HTTPException(status_code=401, detail="Chữ ký không hợp lệ")
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + raw, hashlib.sha256).hexdigest().encode()
    given = sig.removeprefix("sha256=").encode("ascii", "replace")  # bytes: ký tự lạ không làm 500
    if not hmac.compare_digest(expected, given):
        raise HTTPException(status_code=401, detail="Chữ ký không hợp lệ")
    try:
        ev = BillingEvent(**json.loads(raw or b"{}"))
    except Exception:
        raise HTTPException(status_code=400, detail="Dữ liệu không hợp lệ")
    # Phát lại: mỗi event_id chỉ xử lý một lần (giữ 7 ngày)
    try:
        from app.infrastructure import get_redis
        if not get_redis().set(f"billing:evt:{ev.event_id}", "1", nx=True, ex=7 * 86400):
            return {"success": True, "duplicate": True}
    except Exception:
        raise HTTPException(status_code=503, detail="Tạm thời không xử lý được — thử lại sau")
    acc = None
    if ev.account_id:
        acc = db.query(Account).filter(Account.id == ev.account_id).first()
    elif ev.email:
        # chỉ CHỦ tài khoản (không phải thành viên bất kỳ trùng email)
        owner = db.query(User).filter(func.lower(User.email) == ev.email.strip().lower()).first()
        acc = db.query(Account).filter(Account.id == owner.account_id,
                                       Account.owner_user_id == owner.id).first() if owner else None
    if acc is None or acc.id == 1:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản khách")
    if ev.event == "activate":
        if acc.status in ("pending", "closed"):
            raise HTTPException(status_code=409, detail=f"Không kích hoạt tài khoản đang ở trạng thái {acc.status}")
        if ev.paid_until is None:
            raise HTTPException(status_code=400, detail="Thiếu paid_until (hạn gói)")
        lc.activate(db, acc, plan_code=ev.plan_code, paid_until=ev.paid_until.replace(tzinfo=None),
                    billing_ref=ev.billing_ref)
    else:
        acc.status = "suspended"
        acc.suspended_at = lc._now()
        db.commit()
    return {"success": True, "account_id": acc.id, "status": acc.status}
