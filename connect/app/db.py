from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint,
                        create_engine)
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import get_settings

Base = declarative_base()


def now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Instance(Base):
    """Một bản cài GenSeo (của một khách) được phép dùng cổng."""
    __tablename__ = "instances"
    id = Column(Integer, primary_key=True)
    cid = Column(String(40), unique=True, nullable=False, index=True)     # công khai
    secret_enc = Column(Text, nullable=False)                             # bí mật HMAC, mã hoá Fernet
    name = Column(String(200), nullable=False)
    base_url = Column(String(300), nullable=False)                        # https://tên-miền-bản-cài
    status = Column(String(20), nullable=False, default="active")         # active | revoked
    created_at = Column(DateTime, default=now, nullable=False)
    revoked_at = Column(DateTime, nullable=True)


class Connection(Base):
    """Một tài khoản Google đã cấp quyền cho một bản cài. Refresh token KHÔNG rời cổng."""
    __tablename__ = "connections"
    __table_args__ = (UniqueConstraint("instance_id", "google_sub", name="ux_conn_instance_sub"),)
    id = Column(Integer, primary_key=True)
    handle = Column(String(48), unique=True, nullable=False, index=True)  # bản cài chỉ biết handle này
    instance_id = Column(Integer, ForeignKey("instances.id"), nullable=False, index=True)
    google_sub = Column(String(64), nullable=False)
    email = Column(String(255), nullable=True)
    name = Column(String(255), nullable=True)
    scopes = Column(JSON, nullable=True)
    refresh_token_enc = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="active")         # active | needs_reauth | revoked
    created_at = Column(DateTime, default=now, nullable=False)
    updated_at = Column(DateTime, default=now, onupdate=now, nullable=False)


class Flow(Base):
    """Luồng đăng nhập Google đang chờ (state ở cổng ↔ state của bản cài)."""
    __tablename__ = "flows"
    id = Column(String(64), primary_key=True)                              # state gửi Google
    instance_id = Column(Integer, ForeignKey("instances.id"), nullable=False)
    return_url = Column(String(500), nullable=False)
    instance_state = Column(String(200), nullable=False)
    code_verifier = Column(String(128), nullable=False)
    nonce = Column(String(64), nullable=False)
    binding_hash = Column(String(64), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, nullable=False, default=False)


class Handoff(Base):
    """Mã trao tay dùng 1 lần: trình duyệt mang về bản cài, bản cài đổi lấy handle + access token."""
    __tablename__ = "handoffs"
    code_hash = Column(String(64), primary_key=True)
    connection_id = Column(Integer, ForeignKey("connections.id"), nullable=False)
    instance_id = Column(Integer, ForeignKey("instances.id"), nullable=False)
    access_token_enc = Column(Text, nullable=True)
    expires_in = Column(Integer, nullable=True)
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, nullable=False, default=False)


class Audit(Base):
    __tablename__ = "audit"
    id = Column(Integer, primary_key=True)
    at = Column(DateTime, default=now, nullable=False, index=True)
    instance_id = Column(Integer, nullable=True, index=True)
    connection_id = Column(Integer, nullable=True)
    action = Column(String(40), nullable=False)
    ok = Column(Boolean, nullable=False, default=True)
    detail = Column(String(300), nullable=True)
    ip = Column(String(64), nullable=True)


_engine = None
_Session = None


def init(url: str | None = None):
    global _engine, _Session
    url = url or get_settings().database_url
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    _engine = create_engine(url, pool_pre_ping=True,
                            connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    Base.metadata.create_all(_engine)
    _Session = sessionmaker(bind=_engine, autoflush=False)
    return _engine


def session():
    if _Session is None:
        init()
    return _Session()
