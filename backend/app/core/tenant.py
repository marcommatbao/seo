"""
GenSeo AI — Tenant (account) helpers  ★ SaaS Phase 1
====================================================
Một nơi duy nhất trả lời hai câu hỏi:
  1. Workspace X thuộc khách nào, khách đó còn hoạt động không?
  2. User U được thấy những workspace nào? (cho các route liệt kê "tất cả")

account_id NULL (dữ liệu trước backfill, user tạo tay trong test) được coi là
account nội bộ INTERNAL_ACCOUNT_ID — đúng với cách main.py backfill.
superadmin (Mắt Bão) không thuộc account nào và thấy mọi thứ.
"""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException, status

from app.models.account import ACTIVE_STATUSES, INTERNAL_ACCOUNT_ID, INTERNAL_PLAN_CODE


def is_superadmin(user) -> bool:
    return getattr(user, "role", None) == "superadmin"


def user_account_id(user) -> int:
    return getattr(user, "account_id", None) or INTERNAL_ACCOUNT_ID


def _session(db):
    """Dùng session của request khi có (test override được); không thì mở session ngắn."""
    if db is not None:
        return db, False
    from app.models.database import SessionLocal
    return SessionLocal(), True


def workspace_owner(ws_id: int, db=None) -> Optional[tuple[int, Optional[str]]]:
    """(account_id, account_status) của workspace, hoặc None nếu workspace không tồn tại."""
    from app.models.account import Account
    from app.models.workspace import Workspace

    s, owned = None, False
    try:
        s, owned = _session(db)  # mở phiên cũng nằm trong try: cạn pool → 503, không lọt lỗi thô
        row = (
            s.query(Workspace.account_id, Account.status)
            .outerjoin(Account, Account.id == Workspace.account_id)
            .filter(Workspace.id == ws_id)
            .first()
        )
    except Exception as exc:
        # FAIL-CLOSED: không tra được chủ sở hữu thì KHÔNG cho qua. (Bản trước bỏ qua
        # kiểm khách khi phiên tự mở lỗi — cạn pool kết nối lúc tải cao là đủ để
        # admin khách B đọc website khách A theo id. Codex review 13/10.)
        import logging
        logging.getLogger(__name__).error("tenant lookup failed for ws=%s: %s", ws_id, exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="Tạm thời không kiểm tra được quyền truy cập, vui lòng thử lại")
    finally:
        if owned and s is not None:
            s.close()
    if row is None:
        return None
    return (row[0] or INTERNAL_ACCOUNT_ID, row[1])


def assert_same_account(ws_id: int, user, db=None) -> None:
    """404 nếu workspace thuộc khách khác (không lộ là nó tồn tại); 423 nếu khách bị tạm ngưng.
    Workspace không tồn tại → bỏ qua để route tự trả 404 như trước."""
    if is_superadmin(user):
        return
    owner = workspace_owner(ws_id, db)
    if owner is None:
        return
    acc_id, acc_status = owner
    if acc_id != user_account_id(user):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy website")
    raise_if_inactive(acc_status)


def assert_account_active(user, db) -> None:
    """423 nếu khách của user đang tạm ngưng/đóng. superadmin không thuộc khách nào."""
    if is_superadmin(user):
        return
    from app.models.account import Account
    acc = db.query(Account).filter(Account.id == user_account_id(user)).first()
    if acc is None:
        return
    from app.services.account_lifecycle import effective_status
    raise_if_inactive(effective_status(db, acc))  # hết hạn dùng thử / gói → tự chuyển tạm ngưng


def raise_if_inactive(acc_status) -> None:
    """423 kèm mã để giao diện hiện đúng màn: chưa xác minh email / tạm ngưng."""
    if acc_status is None or acc_status in ACTIVE_STATUSES:
        return
    if acc_status == "pending":
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail={
            "code": "EMAIL_NOT_VERIFIED", "message": "Vui lòng xác minh email để bắt đầu dùng thử"})
    raise HTTPException(status_code=status.HTTP_423_LOCKED, detail={
        "code": "ACCOUNT_SUSPENDED", "message": "Tài khoản đang tạm ngưng"})


def account_workspace_filter(query, model, user):
    """Lọc một query theo account của user (model có cột account_id). superadmin: không lọc."""
    if is_superadmin(user):
        return query
    acc = user_account_id(user)
    if acc == INTERNAL_ACCOUNT_ID:
        return query.filter((model.account_id == acc) | (model.account_id.is_(None)))
    return query.filter(model.account_id == acc)


def accessible_workspace_ids(user, db) -> Optional[list[int]]:
    """Danh sách workspace user được thấy; None = không giới hạn (superadmin).
    admin của khách: mọi workspace của khách đó. editor/viewer: thêm giới hạn
    workspace_ids nếu được gán (rỗng = mọi workspace của khách)."""
    from app.models.workspace import Workspace

    if is_superadmin(user):
        return None
    ids = [r[0] for r in account_workspace_filter(db.query(Workspace.id), Workspace, user).all()]
    assigned = getattr(user, "workspace_ids", None) or []
    if getattr(user, "role", None) != "admin" and assigned:
        ids = [i for i in ids if i in assigned]
    return ids


def is_platform_admin(user, db=None) -> bool:
    """Quản trị hạ tầng Mắt Bão: superadmin, hoặc admin của account gói 'internal'.
    Admin của khách (tenant) KHÔNG được xem cấu hình / số dư / khoá dùng chung của hệ thống."""
    if is_superadmin(user):
        return True
    if getattr(user, "role", None) != "admin":
        return False
    acc = user_account_id(user)
    if acc == INTERNAL_ACCOUNT_ID:
        return True
    from app.models.account import Account

    s, owned = _session(db)
    try:
        plan = s.query(Account.plan_code).filter(Account.id == acc).scalar()
    finally:
        if owned:
            s.close()
    return plan == INTERNAL_PLAN_CODE
