"""
GenSeo AI — Account (tenant) + Plan models  ★ SaaS Phase 1
===========================================================
Một Account = một khách hàng (doanh nghiệp / agency). Users và Workspaces
thuộc đúng một Account; mọi kiểm tra quyền truy cập workspace so account_id
của workspace với account_id của user (xem auth_middleware.assert_workspace_access).

superadmin (Mắt Bão) có account_id = NULL và không thuộc tenant nào.
Account id=1 "Mắt Bão nội bộ" (plan 'internal') được backfill cho toàn bộ dữ
liệu có sẵn — người dùng nội bộ không thấy khác biệt.
"""
from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, false, func

from app.models.database import Base

INTERNAL_ACCOUNT_ID = 1
INTERNAL_PLAN_CODE = "internal"

# status: pending (chưa xác minh email) | trial | active | suspended | closed
ACTIVE_STATUSES = ("trial", "active")


class Plan(Base):
    """Gói dịch vụ. None ở một hạn mức = không giới hạn (chỉ trần cứng env)."""

    __tablename__ = "plans"

    code = Column(String(32), primary_key=True)
    name = Column(String(100), nullable=False)
    max_websites = Column(Integer, nullable=True)
    max_tracked_keywords = Column(Integer, nullable=True)
    max_crawl_pages_per_audit = Column(Integer, nullable=True)
    max_audit_schedules = Column(Integer, nullable=True)
    max_members = Column(Integer, nullable=True)
    max_google_connections = Column(Integer, nullable=True)
    features_json = Column(JSON, nullable=True)  # list module bật; None = tất cả
    created_at = Column(DateTime, server_default=func.now())


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    status = Column(String(20), default="trial", server_default="trial", nullable=False)
    plan_code = Column(String(32), ForeignKey("plans.code"), nullable=False, default="starter", server_default="starter")
    plan_overrides_json = Column(JSON, nullable=True)  # {"max_websites": 10, ...}
    owner_user_id = Column(Integer, nullable=True)
    billing_ref = Column(String(100), nullable=True)
    trial_ends_at = Column(DateTime, nullable=True)
    activated_at = Column(DateTime, nullable=True)
    suspended_at = Column(DateTime, nullable=True)
    paid_until = Column(DateTime, nullable=True)   # SaaS Phase 4: gói đã mua có hiệu lực tới
    # Chỉ account nội bộ được dùng khoá env của Mắt Bão (Phase 2 resolve_key).
    allow_env_fallback = Column(Boolean, default=False, server_default=false(), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<Account {self.id}: {self.slug} ({self.plan_code}/{self.status})>"


# Seed gói — idempotent (main.py chèn nếu chưa có). Số liệu Starter/Agency là
# MẶC ĐỊNH TẠM, chờ chủ sản phẩm chốt (docs/SAAS-ONBOARDING-PLAN.md mục 9).
DEFAULT_PLANS = [
    {"code": INTERNAL_PLAN_CODE, "name": "Mắt Bão nội bộ"},
    {"code": "starter", "name": "Starter", "max_websites": 3, "max_tracked_keywords": 500,
     "max_crawl_pages_per_audit": 500, "max_audit_schedules": 3, "max_members": 3,
     "max_google_connections": 1},
    {"code": "agency", "name": "Agency", "max_websites": 30, "max_tracked_keywords": 5000,
     "max_crawl_pages_per_audit": 2000, "max_audit_schedules": 30, "max_members": 20,
     "max_google_connections": 10},
]
