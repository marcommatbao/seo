"""Credential context for workspace-bound manual GEO scans only."""
from contextlib import contextmanager
from fastapi import HTTPException
from app.core.credentials import tenant_scope
from app.core.tenant import workspace_owner
from app.models.account import Account


def scan_account_id(workspace_id, db):
    owner = workspace_owner(workspace_id, db)
    if owner is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy website")
    try:
        # Preserve the established legacy NULL -> internal-account contract.
        account_id = owner[0]
        exists = db.query(Account.id).filter(Account.id == account_id).scalar()
    except Exception:
        raise HTTPException(status_code=503, detail="Không kiểm tra được tài khoản website")
    if exists is None:
        raise HTTPException(status_code=409, detail="Website chưa có tài khoản sở hữu hợp lệ")
    return account_id


@contextmanager
def geo_scan_scope(workspace_id, db):
    with tenant_scope(account_id=scan_account_id(workspace_id, db)):
        yield
