"""
GenSeo AI — Khoá API của khách  ★ SaaS Phase 2
==============================================
Mỗi khách (account) tự nhập khoá cho từng nhà cung cấp. Giá trị mã hoá at-rest
(EncryptedString / KEY_ENCRYPTION_SECRET) và KHÔNG BAO GIỜ trả ra API — chỉ
fingerprint (4 ký tự cuối) và trạng thái kiểm tra.
"""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, func

from app.core.encrypted_types import EncryptedString
from app.models.database import Base
import app.models.account  # noqa: F401  — đăng ký bảng accounts cho khoá ngoại


class TenantCredential(Base):
    __tablename__ = "tenant_credentials"
    __table_args__ = (UniqueConstraint("account_id", "provider", name="ux_tenant_cred_account_provider"),)

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    provider = Column(String(32), nullable=False)
    # dataforseo / copyleaks: JSON {"login": ..., "password": ...}; còn lại: chuỗi khoá
    secret = Column(EncryptedString, nullable=False)
    fingerprint = Column(String(16), nullable=False)
    # unverified | valid | invalid | quota_exceeded
    status = Column(String(20), nullable=False, default="unverified", server_default="unverified")
    last_verified_at = Column(DateTime, nullable=True)
    last_error = Column(String(300), nullable=True)  # thông báo lỗi — không bao giờ chứa khoá
    created_by_user_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
