"""
GenSeo AI — Ép index trang trên website của chính khách (15/10/2026)
====================================================================
IndexBoostConfig: mỗi website một khoá IndexNow + nơi đặt khoá + trang "Bài viết mới".
IndexBoostItem: từng URL đưa vào một lượt ép index — nhóm "boost" (được tác động) hoặc
"control" (nhóm đối chứng, KHÔNG tác động) — kèm việc đã làm thật và các lần kiểm index.
"""
from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from app.models.database import Base


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class IndexBoostConfig(Base):
    __tablename__ = "index_boost_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, unique=True, index=True)
    indexnow_key = Column(String(64), nullable=False)
    key_location = Column(String(500), nullable=True)      # URL tệp khoá trên chính website (nếu không ở gốc)
    key_verified_at = Column(DateTime, nullable=True)
    key_last_error = Column(String(300), nullable=True)
    hub_page_id = Column(String(64), nullable=True)        # id trang "Bài viết mới" trên WordPress
    hub_url = Column(String(500), nullable=True)
    # Website KHÔNG phải WordPress: nguồn công khai (sitemap / trang Bài viết mới) theo mã khó đoán
    public_token = Column(String(48), nullable=True, unique=True, index=True)
    platform = Column(String(30), nullable=True)           # nhận diện / khách chọn: nextjs, shopify, static…
    sitemap_verified_at = Column(DateTime, nullable=True)  # robots.txt đã khai sitemap GenSeo
    hub_verified_at = Column(DateTime, nullable=True)      # trang Bài viết mới (khách tự gắn) đã có nội dung GenSeo
    created_at = Column(DateTime, default=_now, nullable=False)
    updated_at = Column(DateTime, default=_now, onupdate=_now, nullable=False)


class IndexBoostItem(Base):
    __tablename__ = "index_boost_items"
    __table_args__ = (UniqueConstraint("workspace_id", "url", "run_id", name="ux_index_boost_item"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    run_id = Column(String(36), nullable=False, index=True)
    url = Column(Text, nullable=False)
    cohort = Column(String(10), nullable=False, default="boost")      # boost | control (đối chứng)
    status = Column(String(20), nullable=False, default="queued")     # queued|waiting|indexed|not_indexed|unknown
    actions = Column(JSON, nullable=True)        # [{action, ok, detail, at}] — CHỈ việc đã chạy thật
    checks = Column(JSON, nullable=True)         # [{at, status, method, detail}]
    check_round = Column(Integer, nullable=False, default=0)
    next_check_at = Column(DateTime, nullable=True, index=True)
    first_indexed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=_now, nullable=False)
