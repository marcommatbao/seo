"""
GenSeo AI — Auth User Model
"""
from sqlalchemy import Column, ForeignKey, Integer, String, Boolean, DateTime, JSON, func
from app.models.database import Base
import app.models.account  # noqa: F401  — đăng ký bảng accounts/plans cho khoá ngoại account_id

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    display_name = Column(String(255), nullable=False)
    password_hash = Column(String(500), nullable=False)
    avatar_url = Column(String(500), nullable=True)
    
    # "superadmin", "admin", "editor", "viewer"
    # superadmin = Mắt Bão (toàn hệ thống); admin = quản trị viên CỦA MỘT khách.
    role = Column(String(50), default="viewer", nullable=False)

    # Khách (tenant) mà user thuộc về. NULL chỉ cho superadmin.
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=True, index=True)
    # SaaS Phase 4: NULL = chưa xác minh email (tự đăng ký) / chưa nhận lời mời
    email_verified_at = Column(DateTime, nullable=True)
    invited_by = Column(Integer, nullable=True)
    
    # List of workspace IDs they have access to. 
    # If superadmin, this might be ignored (access to all).
    workspace_ids = Column(JSON, default=[])
    
    is_active = Column(Boolean, default=True)
    last_login = Column(DateTime, nullable=True)
    login_count = Column(Integer, default=0)

    # OAuth providers (microsoft, google, etc.)
    oauth_provider = Column(String(50), nullable=True)
    oauth_id = Column(String(255), nullable=True, index=True)

    # MFA / 2FA (TOTP) — secret stored encrypted at rest (KeyManager/Fernet)
    mfa_secret = Column(String(500), nullable=True)        # encrypted TOTP secret
    mfa_enabled = Column(Boolean, default=False, nullable=False)
    mfa_backup_codes = Column(JSON, nullable=True)         # list of 8 one-time codes

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<User {self.id}: {self.email} ({self.role})>"
