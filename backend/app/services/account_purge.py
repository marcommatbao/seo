"""
GenSeo AI — Xoá sạch dữ liệu một khách (đóng tài khoản)  ★ SaaS Phase 6 (R15)
===========================================================================
Duyệt metadata (không liệt kê tay hơn 100 bảng, model mới tự được tính):
  * bảng có cột ``workspace_id``  → dòng thuộc website của khách
  * bảng có cột ``account_id``    → dòng của khách
  * bảng có cột ``user_id`` (Integer) → dòng của người dùng thuộc khách (trừ dòng gắn
    website của khách KHÁC — vd nhật ký do người hỗ trợ ghi trên website nội bộ)
  * bảng có khoá ngoại tới một dòng đã chọn → dòng con (đệ quy theo thứ tự phụ thuộc);
    bỏ qua khoá ngoại ``ON DELETE SET NULL`` (dòng con thuộc người khác, chỉ mất liên kết)
rồi xoá từ bảng con lên bảng cha trong MỘT giao dịch. Dòng ``accounts`` được GIỮ làm
bia mộ (status=closed, slug, thời điểm) để còn biết khách này đã bị xoá.

Trước khi xoá DB: thu hồi kết nối Google (bảng google_connections) và token GSC cũ trên
đĩa (/app/keys/gsc_token_ws{id}.json*) phía Google, xoá tệp token. Sau khi xoá: dọn khoá
Redis của khách (best effort).

Chạy (mặc định CHỈ ĐẾM, không xoá):
    python -m app.services.account_purge --account 7
    python -m app.services.account_purge --account 7 --execute --confirm-slug <slug khách>

Chặn: account nội bộ (id 1); khách đang trial/active (phải tạm ngưng/đóng trước);
DB có bảng nằm ngoài metadata mà lại có cột workspace_id/account_id/user_id.
"""
from __future__ import annotations

import argparse
import importlib
import logging
import pkgutil
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Integer, and_, delete, false, func, inspect, or_, select

from app.models.account import INTERNAL_ACCOUNT_ID

logger = logging.getLogger(__name__)

PURGEABLE_STATUSES = ("suspended", "closed", "pending")
_SCOPE_COLUMNS = ("workspace_id", "account_id", "user_id")


class PurgeRefused(ValueError):
    pass


def load_all_models() -> int:
    """Nạp MỌI module trong app.models — chạy CLI riêng lẻ thì metadata chỉ có vài bảng
    (bảng chưa nạp sẽ bị bỏ sót hoặc làm hỏng thứ tự xoá). Trả số bảng trong metadata."""
    import app.models as models_pkg
    from app.models.database import Base
    for mod in pkgutil.iter_modules(models_pkg.__path__):
        importlib.import_module(f"app.models.{mod.name}")
    return len(Base.metadata.tables)


def unknown_scoped_tables(db) -> list[str]:
    """Bảng có trong DB nhưng KHÔNG có trong metadata mà lại có cột phạm vi khách."""
    from app.models.database import Base
    insp = inspect(db.get_bind())
    out = []
    for name in insp.get_table_names():
        if name in Base.metadata.tables:
            continue
        cols = {c["name"] for c in insp.get_columns(name)}
        if cols & set(_SCOPE_COLUMNS):
            out.append(name)
    return sorted(out)


def _conditions(db, account_id: int) -> dict:
    """{Table: điều kiện chọn dòng của khách} theo thứ tự cha → con."""
    from app.models.auth import User
    from app.models.database import Base
    from app.models.workspace import Workspace

    load_all_models()
    ws_ids = [w for (w,) in db.query(Workspace.id).filter(Workspace.account_id == account_id).all()]
    user_ids = [u for (u,) in db.query(User.id).filter(User.account_id == account_id).all()]
    conds: dict = {}
    for t in Base.metadata.sorted_tables:  # cha trước con
        if t.name == "accounts":
            continue  # giữ làm bia mộ (xem tombstone trong purge)
        parts = []
        if t.name == "workspaces":
            parts.append(t.c.id.in_(ws_ids) if ws_ids else false())
        if t.name == "users":
            parts.append(t.c.id.in_(user_ids) if user_ids else false())
        if "workspace_id" in t.c and ws_ids:
            parts.append(t.c.workspace_id.in_(ws_ids))
        if "account_id" in t.c and isinstance(t.c.account_id.type, Integer):
            parts.append(t.c.account_id == account_id)
        if "user_id" in t.c and isinstance(t.c.user_id.type, Integer) and user_ids:
            by_user = t.c.user_id.in_(user_ids)
            if "workspace_id" in t.c:  # không đụng dòng gắn website của khách khác
                own_ws = t.c.workspace_id.in_(ws_ids) if ws_ids else false()
                by_user = and_(by_user, or_(t.c.workspace_id.is_(None), own_ws))
            parts.append(by_user)
        for fk in t.foreign_keys:
            parent = fk.column.table
            if parent is t or parent not in conds:
                continue
            if (fk.ondelete or "").upper() == "SET NULL":
                continue  # dòng con chỉ mất liên kết, không phải dữ liệu của khách
            parts.append(fk.parent.in_(select(fk.column).where(conds[parent])))
        if parts:
            conds[t] = or_(*parts)
    return conds


def plan_purge(db, account_id: int) -> dict[str, int]:
    """Số dòng sẽ xoá theo bảng (chỉ bảng có dòng)."""
    out = {}
    for t, cond in _conditions(db, account_id).items():
        n = db.execute(select(func.count()).select_from(t).where(cond)).scalar() or 0
        if n:
            out[t.name] = int(n)
    return out


def check_allowed(db, account_id: int, confirm_slug: Optional[str] = None, *, for_execute: bool = True):
    from app.models.account import Account
    if account_id == INTERNAL_ACCOUNT_ID:
        raise PurgeRefused("Không bao giờ xoá account nội bộ Mắt Bão")
    acc = db.get(Account, account_id)
    if acc is None:
        raise PurgeRefused(f"Không có account {account_id}")
    if acc.status not in PURGEABLE_STATUSES:
        raise PurgeRefused(f"Account đang '{acc.status}' — tạm ngưng/đóng trước rồi mới xoá")
    unknown = unknown_scoped_tables(db)
    if unknown:
        raise PurgeRefused("DB có bảng ngoài model mang dữ liệu theo khách, chưa xử lý được: "
                           + ", ".join(unknown))
    if for_execute and confirm_slug != acc.slug:
        raise PurgeRefused("Sai --confirm-slug (phải gõ đúng slug của khách để xác nhận)")
    return acc


async def _revoke_token(token: str) -> None:
    import httpx

    from app.integrations.google_connection import REVOKE_URI, GoogleTemporarilyUnavailable
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            resp = await c.post(REVOKE_URI, data={"token": token})
    except httpx.HTTPError as exc:
        raise GoogleTemporarilyUnavailable("Không liên lạc được Google để thu hồi quyền") from exc
    if resp.status_code != 200 and not (resp.status_code == 400 and "invalid_token" in resp.text):
        raise GoogleTemporarilyUnavailable(f"Google chưa thu hồi được quyền (HTTP {resp.status_code})")


async def revoke_google(db, account_id: int) -> list[str]:
    """Thu hồi phía Google mọi kết nối của khách + token GSC cũ trên đĩa, rồi xoá tệp token.
    Lỗi Google → ném lên, KHÔNG xoá tiếp (chạy lại được: dòng/tệp đã thu hồi được bỏ qua)."""
    from app.core.key_manager import key_manager
    from app.integrations.google_connection import revoke
    from app.models.google_connection import GoogleConnection
    from app.models.workspace import Workspace
    done = []
    rows = db.query(GoogleConnection).filter(GoogleConnection.account_id == account_id).all()
    for row in rows:
        if row.refresh_token or row.access_token:
            await revoke(db, row)
            done.append(f"connection:{row.id}")
    ws_ids = [w for (w,) in db.query(Workspace.id).filter(Workspace.account_id == account_id).all()]
    for ws_id in ws_ids:
        data = key_manager._try_load(ws_id)  # KHÔNG qua load_token: tránh rơi về token dùng chung
        if data:
            token = data.get("refresh_token") or data.get("token") or data.get("access_token")
            if token:
                await _revoke_token(token)
            done.append(f"token_file:ws{ws_id}")
        key_manager.delete_token(ws_id)
    return done


def _redis_cleanup(account_id: int, ws_ids: list[int]) -> int:
    """Xoá khoá Redis của khách (best effort — phần lớn đã có TTL)."""
    patterns = [f"cache:*:a{account_id}:*", f"quota:*:a{account_id}:*"]
    for w in ws_ids:
        patterns += [f"rank_scan:{w}:*", f"ilink_scan:{w}:*", f"ilink_repair:{w}:*",
                     f"gsc_inspect_quota:{w}:*", f"geo_check_now_cooldown:{w}", f"cms_slugmap:{w}"]
    n = 0
    try:
        from app.infrastructure import get_redis
        r = get_redis()
        for p in patterns:
            for k in r.scan_iter(match=p, count=500):
                n += int(r.delete(k) or 0)
    except Exception as exc:
        logger.warning("PURGE account=%s: dọn Redis không hết (%s) — các khoá còn lại tự hết hạn", account_id, exc)
    return n


def purge(db, account_id: int, *, confirm_slug: Optional[str]) -> dict[str, int]:
    """Xoá thật (một giao dịch). Gọi revoke_google trước."""
    from app.models.account import Account
    from app.models.workspace import Workspace
    check_allowed(db, account_id, confirm_slug)
    ws_ids = [w for (w,) in db.query(Workspace.id).filter(Workspace.account_id == account_id).all()]
    conds = _conditions(db, account_id)
    counts: dict[str, int] = {}
    try:
        # Bia mộ: giữ dòng accounts (đã đóng), gỡ tham chiếu tới user sắp xoá
        db.query(Account).filter(Account.id == account_id).update(
            {"status": "closed", "owner_user_id": None,
             "suspended_at": datetime.now(timezone.utc).replace(tzinfo=None)},
            synchronize_session=False)
        for t in reversed(list(conds)):  # con trước cha
            res = db.execute(delete(t).where(conds[t]).execution_options(synchronize_session=False))
            if res.rowcount:
                counts[t.name] = int(res.rowcount)
        db.commit()
    except Exception:
        db.rollback()
        raise
    try:  # kho khoá trong bộ nhớ của process này (process khác hết hạn sau ≤ 30s)
        from app.core.credentials import invalidate_account
        invalidate_account(account_id)
    except Exception:
        pass
    counts["redis_keys"] = _redis_cleanup(account_id, ws_ids)
    logger.warning("PURGE account=%s xong: %s", account_id, counts)
    return counts


def main(argv=None) -> int:
    import asyncio

    from app.integrations.google_connection import GoogleTemporarilyUnavailable
    from app.models.database import SessionLocal

    ap = argparse.ArgumentParser(description="Xoá sạch dữ liệu một khách (mặc định chỉ đếm)")
    ap.add_argument("--account", type=int, required=True)
    ap.add_argument("--execute", action="store_true", help="xoá thật (không có cờ này = chỉ đếm)")
    ap.add_argument("--confirm-slug", default=None)
    a = ap.parse_args(argv)
    n_tables = load_all_models()
    db = SessionLocal()
    try:
        try:
            check_allowed(db, a.account, for_execute=False)
        except PurgeRefused as exc:
            print(f"TỪ CHỐI: {exc}")
            return 2
        counts = plan_purge(db, a.account)
        print(f"Account {a.account} ({n_tables} bảng trong model): sẽ xoá {sum(counts.values())} dòng")
        for name, n in sorted(counts.items()):
            print(f"  {name}: {n}")
        if not a.execute:
            print("(chạy thử — thêm --execute --confirm-slug <slug> để xoá thật; nên backup DB trước)")
            return 0
        check_allowed(db, a.account, a.confirm_slug)
        revoked = asyncio.run(revoke_google(db, a.account))
        print(f"Đã thu hồi {len(revoked)} kết nối/token Google")
        done = purge(db, a.account, confirm_slug=a.confirm_slug)
        left = plan_purge(db, a.account)
        print(f"ĐÃ XOÁ {sum(v for k, v in done.items() if k != 'redis_keys')} dòng, "
              f"{done.get('redis_keys', 0)} khoá Redis; còn sót: {sum(left.values())} dòng")
        if left:
            print("CẢNH BÁO: có dòng mới được ghi trong lúc xoá (job/request đang chạy) — chạy lại lệnh")
            return 3
        return 0
    except PurgeRefused as exc:
        print(f"TỪ CHỐI: {exc}")
        return 2
    except GoogleTemporarilyUnavailable as exc:
        print(f"DỪNG (chưa xoá dữ liệu): {exc}. Chạy lại lệnh sau — phần đã thu hồi sẽ được bỏ qua.")
        return 4
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
