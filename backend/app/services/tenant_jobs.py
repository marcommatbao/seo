"""
GenSeo AI — Job nền theo khách (tenant)  ★ SaaS Phase 5
=======================================================
Mọi job định kỳ (APScheduler + Celery beat) chạy theo website phải đi qua đây:

  * ``active_workspace_ids(db)`` — tập id website mà khách sở hữu còn HOẠT ĐỘNG
    (trial/active, chưa hết hạn). Gọi ``effective_status`` nên khách hết hạn được
    chuyển sang suspended ngay ở lượt job đầu tiên, không đợi khách đăng nhập.
  * ``workspace_job(ws_id, job)`` — ngữ cảnh khách cho một website: khoá API,
    service account... được tra theo KHÁCH SỞ HỮU website (không rơi về khoá Mắt Bão),
    và dòng log mang ``[account=N]``.
  * ``log_job_error(...)`` — khách chưa nhập khoá / chưa kết nối Google là trạng thái
    "chưa cấu hình", không phải sự cố: ghi INFO một dòng thay vì ERROR mỗi lượt.

Fail-closed: không tra được trạng thái khách → coi như KHÔNG hoạt động (bỏ qua
lượt này, lượt sau thử lại) — chạy nhầm bằng khoá Mắt Bão cho khách tệ hơn trễ một lượt.
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterable, Optional

from app.models.account import ACTIVE_STATUSES, INTERNAL_ACCOUNT_ID

logger = logging.getLogger(__name__)


def active_account_ids(db) -> set[int]:
    """Id các khách đang hoạt động (đồng thời chuyển khách hết hạn sang suspended)."""
    from app.models.account import Account
    from app.services.account_lifecycle import effective_status

    out: set[int] = set()
    for acc in db.query(Account).filter(Account.status.in_(ACTIVE_STATUSES)).all():
        try:
            if effective_status(db, acc) in ACTIVE_STATUSES:
                out.add(acc.id)
        except Exception as exc:  # một khách lỗi không làm hỏng cả lượt của khách khác
            logger.warning("không xác định được trạng thái account=%s: %s", acc.id, exc)
            db.rollback()
    return out


def active_workspace_ids(db, ws_ids: Optional[Iterable[int]] = None, *,
                         only_enabled: bool = False) -> set[int]:
    """Website thuộc khách đang hoạt động. ``ws_ids`` giới hạn trong tập cho trước;
    ``only_enabled`` thêm điều kiện ``Workspace.is_active``. Lỗi DB → tập rỗng."""
    from app.models.account import Account
    from app.models.workspace import Workspace

    try:
        accounts = active_account_ids(db)
        # Website trỏ tới account chưa có dòng (dữ liệu trước khi bootstrap) → chạy như cũ,
        # giống _account_active_for ở tasks.py. Khách SaaS luôn có dòng account (FK).
        known = {a for (a,) in db.query(Account.id).all()}
        q = db.query(Workspace.id, Workspace.account_id)
        if only_enabled:
            q = q.filter(Workspace.is_active == True)  # noqa: E712
        if ws_ids is not None:
            wanted = {int(w) for w in ws_ids if w is not None}
            if not wanted:
                return set()
            q = q.filter(Workspace.id.in_(wanted))
        out = set()
        for wid, acc in q.all():
            acc = acc or INTERNAL_ACCOUNT_ID
            if acc in accounts or acc not in known:
                out.add(wid)
        return out
    except Exception as exc:
        logger.error("không tra được website đang hoạt động — bỏ qua lượt job này: %s", exc)
        try:
            db.rollback()
        except Exception:
            pass
        return set()


def iter_active_workspaces(db, *, only_enabled: bool = True):
    """Danh sách Workspace (ORM) thuộc khách đang hoạt động, sắp theo id."""
    from app.models.workspace import Workspace

    ids = active_workspace_ids(db, only_enabled=only_enabled)
    if not ids:
        return []
    return db.query(Workspace).filter(Workspace.id.in_(ids)).order_by(Workspace.id).all()


def account_of_workspace(db, ws_id: int) -> int:
    from app.models.workspace import Workspace
    return db.query(Workspace.account_id).filter(Workspace.id == ws_id).scalar() or INTERNAL_ACCOUNT_ID


@contextmanager
def workspace_job(workspace_id: Optional[int], job: str = ""):
    """Chạy phần việc của MỘT website trong ngữ cảnh khách sở hữu nó.
    workspace_id None (dữ liệu hệ thống không gắn website) → chạy như job hệ thống."""
    if workspace_id is None:
        yield
        return
    from app.core.credentials import tenant_scope
    with tenant_scope(workspace_id=workspace_id):
        yield


_MISSING_MARKERS = (
    "chưa cấu hình", "chua cau hinh", "not configured", "chưa kết nối", "no api key",
    "missing api key", "api key not set", "credentials not configured",
)


def is_missing_config(exc: BaseException) -> bool:
    """Lỗi do khách chưa nhập khoá / chưa kết nối (không phải sự cố)?"""
    try:
        from app.core.gemini import GeminiNotConfigured
        if isinstance(exc, GeminiNotConfigured):
            return True
    except Exception:
        pass
    text = str(exc).lower()
    return any(m in text for m in _MISSING_MARKERS)


def _is_tenant_website(workspace_id) -> bool:
    """Website của khách (không phải nội bộ Mắt Bão)? Không tra được → coi là nội bộ (ERROR)."""
    if not workspace_id:
        return False
    try:
        from app.models.database import SessionLocal
        s = SessionLocal()
        try:
            return account_of_workspace(s, workspace_id) != INTERNAL_ACCOUNT_ID
        finally:
            s.close()
    except Exception:
        return False


def log_job_error(log: logging.Logger, job: str, workspace_id, exc: BaseException) -> None:
    """Khách chưa nhập khoá/kết nối → INFO. Website nội bộ thiếu khoá vẫn là ERROR
    (khoá Mắt Bão mất là sự cố thật)."""
    if is_missing_config(exc) and _is_tenant_website(workspace_id):
        log.info("%s: bỏ qua ws=%s — chưa cấu hình (%s)", job, workspace_id, exc)
    else:
        log.error("%s: lỗi ws=%s: %s", job, workspace_id, exc)
