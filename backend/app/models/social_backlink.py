from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from app.models.database import Base

class SocialPlatform(Base):
    """Bảng danh mục các Social Platforms được hỗ trợ (Seeded data)"""
    __tablename__ = "social_platforms"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)           # VD: YouTube, LinkedIn
    domain = Column(String(100), nullable=False)        # VD: youtube.com
    default_da = Column(Integer, default=50)            # DA gốc của nền tảng
    link_type = Column(String(20), default="nofollow")  # dofollow / nofollow / mix
    category = Column(String(20), default="tier2")      # tier1 / tier2 / tier3
    icon_name = Column(String(50), nullable=True)       # Tên icon (frontend)
    is_active = Column(Boolean, default=True)           # Cờ kích hoạt
    market = Column(String(50), default="global")       # global / vietnam

    # Quan hệ
    backlinks = relationship("SocialBacklink", back_populates="platform", cascade="all, delete-orphan")


class SocialBacklink(Base):
    """Bảng lưu trữ thông tin Social Backlink của user"""
    __tablename__ = "social_backlinks"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, index=True, nullable=False)
    platform_id = Column(Integer, ForeignKey("social_platforms.id"), nullable=False)
    
    # Dữ liệu backlink
    profile_url = Column(String(500), nullable=False)     # URL trang social chứa link
    target_url = Column(String(500), nullable=False)      # URL đích trỏ về
    anchor_text = Column(String(200), nullable=True)      # Văn bản neo (nếu có)
    
    # Metadata
    da_score = Column(Integer, default=0)                 # DA cụ thể của page (thường lấy default_da)
    link_type = Column(String(20), default="nofollow")    # Inherit từ platform hoặc custom
    status = Column(String(20), default="active")         # active / broken / pending
    
    # Trạng thái indexing
    is_indexed = Column(Boolean, default=False)
    index_checked_at = Column(DateTime, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Quan hệ
    platform = relationship("SocialPlatform", back_populates="backlinks")


class SocialCrawlSession(Base):
    """Bảng lịch sử crawl (check index trạng thái)"""
    __tablename__ = "social_crawl_sessions"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, index=True, nullable=False)
    
    total_checked = Column(Integer, default=0)
    indexed_count = Column(Integer, default=0)
    
    status = Column(String(20), default="processing") # processing / completed / failed
    
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)
