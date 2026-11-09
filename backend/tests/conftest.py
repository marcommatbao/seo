"""Cấu hình pytest dùng chung.

Kiểm quyền workspace (SaaS Phase 1, app/core/tenant.py) tra bảng workspaces/accounts
và FAIL-CLOSED (503) khi không tra được. Production luôn có các bảng này (main.py
create_all lúc boot); DB mặc định của test (DATABASE_URL sqlite) thì không — nên
tạo đúng các bảng đó một lần, giống production.
"""
import pytest


@pytest.fixture(autouse=True, scope="session")
def _tenant_tables_on_default_db():
    from app.models.database import Base, engine
    from app.models.account import Account, Plan
    from app.models.auth import User
    from app.models.workspace import Workspace

    Base.metadata.create_all(engine, tables=[Plan.__table__, Account.__table__,
                                             Workspace.__table__, User.__table__])
    yield


@pytest.fixture(autouse=True)
def _encryption_enabled_like_production(monkeypatch):
    """Production đặt KEY_ENCRYPTION_SECRET; bí mật của khách bị từ chối lưu khi thiếu
    (SaaS Phase 6). Test dùng một khoá Fernet tạm sinh mỗi test — test nào cần kiểm
    trường hợp thiếu mã hoá tự đặt lại ``key_manager._cipher = None``."""
    from cryptography.fernet import Fernet

    from app.core.key_manager import key_manager
    monkeypatch.setattr(key_manager, "_cipher", Fernet(Fernet.generate_key()))
    yield
