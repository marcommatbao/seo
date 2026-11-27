"""
GenSeo AI — Kết nối Google của khách  ★ SaaS Phase 3
====================================================
Một dòng = một tài khoản Google mà khách đã cấp quyền CHỈ ĐỌC (Search Console +
Analytics). Thuộc về một khách (account); website trỏ tới kết nối nó dùng
(workspaces.google_connection_id). Token mã hoá at-rest; client_id/secret của OAuth
app KHÔNG lưu ở đây (đọc từ cấu hình lúc refresh).
"""
from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, func

from app.core.encrypted_types import EncryptedString
from app.models.database import Base
import app.models.account  # noqa: F401  — khoá ngoại accounts

# active | needs_reauth (Google thu hồi / refresh hỏng) | revoked (khách ngắt)
STATUS_ACTIVE, STATUS_REAUTH, STATUS_REVOKED = "active", "needs_reauth", "revoked"


class GoogleConnection(Base):
    __tablename__ = "google_connections"
    __table_args__ = (UniqueConstraint("account_id", "google_sub", name="ux_google_conn_account_sub"),)

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False, index=True)
    user_id = Column(Integer, nullable=True)          # người bấm kết nối (NULL = di trú từ token file cũ)
    google_sub = Column(String(64), nullable=True)    # id ổn định của tài khoản Google (từ id_token)
    google_email = Column(String(255), nullable=True)
    google_name = Column(String(255), nullable=True)
    refresh_token = Column(EncryptedString, nullable=True)
    # Chế độ cổng chung: handle kết nối ở GenSeo Connect (refresh token nằm ở cổng, không ở đây)
    broker_connection_id = Column(String(64), nullable=True)
    access_token = Column(EncryptedString, nullable=True)
    access_token_expires_at = Column(DateTime, nullable=True)
    granted_scopes = Column(JSON, nullable=True)      # list scope Google THỰC SỰ cấp
    status = Column(String(20), nullable=False, default=STATUS_ACTIVE, server_default=STATUS_ACTIVE)
    last_refresh_at = Column(DateTime, nullable=True)
    last_error = Column(String(300), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    revoked_at = Column(DateTime, nullable=True)

    def has_scope(self, scope: str) -> bool:
        return scope in (self.granted_scopes or [])
