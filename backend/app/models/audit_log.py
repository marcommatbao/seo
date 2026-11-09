"""
GenSeo AI — Audit Log Model  ★  v2.0
======================================
Full audit trail: action-based logging với entity context, change data,
và HTTP context từ middleware.

v1 → v2 migration: thêm columns mới qua ADD COLUMN IF NOT EXISTS trong
_run_column_migrations() ở main.py.
"""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, JSON, String, Index
from app.models.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    # ── User context ──────────────────────────────────────────────────
    # Không dùng ForeignKey để audit log tồn tại kể cả khi user/workspace bị xóa
    workspace_id = Column(Integer, nullable=True, index=True)
    user_id      = Column(Integer, nullable=True, index=True)
    user_email   = Column(String(255), nullable=True)   # denormalized
    user_role    = Column(String(50),  nullable=True)

    # ── Action context ────────────────────────────────────────────────
    # action: CREATE / UPDATE / DELETE / PUBLISH / LOGIN / LOGOUT / API_CALL / ...
    action      = Column(String(100), nullable=False, index=True)
    # entity_type: article / workspace / user / keyword / api_key / ...
    entity_type = Column(String(100), nullable=True, index=True)
    entity_id   = Column(String(100), nullable=True)   # PK của object bị tác động
    entity_name = Column(String(500), nullable=True)   # tên hiển thị (slug, keyword...)

    # ── Change data ───────────────────────────────────────────────────
    payload_before = Column(JSON, nullable=True)   # state trước khi thay đổi
    payload_after  = Column(JSON, nullable=True)   # state sau khi thay đổi

    # ── HTTP context (populated by audit_log_middleware) ─────────────
    http_method = Column(String(10),  nullable=True)   # GET / POST / PUT / ...
    http_path   = Column(String(500), nullable=True)   # /api/v1/articles/123
    status_code = Column(Integer,     nullable=True)   # HTTP response code

    # ── Network context ───────────────────────────────────────────────
    ip_address = Column(String(45),   nullable=True)   # IPv4 or IPv6
    user_agent = Column(String(500),  nullable=True)

    # ── Outcome ───────────────────────────────────────────────────────
    status        = Column(String(20), default="success", nullable=False)
    error_message = Column(String(1000), nullable=True)

    # ── Composite indexes for common query patterns ───────────────────
    __table_args__ = (
        Index("ix_audit_ws_created",   "workspace_id", "created_at"),
        Index("ix_audit_user_created",  "user_id",      "created_at"),
        Index("ix_audit_entity",        "entity_type",  "entity_id"),
        Index("ix_audit_action_entity", "action",       "entity_type"),
    )
