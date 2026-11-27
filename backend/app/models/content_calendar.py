"""
GenSeo AI — Content Calendar Models  ★  v8.0
==============================================
Full content pipeline: idea → outline → writing → review → scheduled → published.
Team assignment, deadline tracking, auto-populate from Cluster Plan.

SQLite-compatible: Integer PKs, JSON instead of ARRAY.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, Date, Float,
    ForeignKey, Index, Integer, String, Text, JSON,
)
from sqlalchemy.orm import relationship

from app.models.database import Base


# ══════════════════════════════════════════════════════════════════════
#  CONTENT ITEM — Mỗi bài viết trên Calendar
# ══════════════════════════════════════════════════════════════════════

class ContentItem(Base):
    """
    Mỗi bài viết trên Content Calendar.
    Nguồn: Article Manager / Cluster Plan / nhập tay.
    """

    __tablename__ = "content_items"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    # ── Thông tin cơ bản ──────────────────────────────────────────────
    title = Column(String(500), nullable=False)
    slug = Column(String(500), nullable=True)
    description = Column(Text, nullable=True, comment="Brief / outline ngắn")

    # ── Nguồn gốc ────────────────────────────────────────────────────
    source = Column(String(50), default="manual",
                    comment="manual | article_manager | cluster_plan | keyword_intel")
    article_id = Column(String(36), ForeignKey("articles.id"), nullable=True,
                        comment="Link về Article Manager nếu có")
    cluster_id = Column(Integer, nullable=True,
                        comment="Link về Cluster nếu từ Cluster Plan")
    target_keyword = Column(String(300), nullable=True,
                            comment="Keyword chính cần rank")

    # ── Phân loại ─────────────────────────────────────────────────────
    page_type = Column(String(50), default="blog",
                       comment="blog / service / product / landing / case_study / news")
    content_type = Column(String(50), default="article",
                          comment="article / video / infographic / podcast / social")

    # ── Status Pipeline ───────────────────────────────────────────────
    # idea → outline → writing → review → scheduled → published → cancelled
    status = Column(String(50), default="idea", index=True)
    priority = Column(String(20), default="medium",
                      comment="low / medium / high / urgent")

    # ── Thời gian ─────────────────────────────────────────────────────
    scheduled_date = Column(Date, nullable=True,
                            comment="Ngày dự kiến publish")
    scheduled_time = Column(String(10), nullable=True,
                            comment="HH:MM giờ đăng bài, e.g. 09:00")
    published_at = Column(DateTime, nullable=True,
                          comment="Thực tế đã publish lúc nào")
    deadline_date = Column(Date, nullable=True,
                           comment="Deadline hoàn thành (trước publish)")
    is_overdue = Column(Boolean, default=False,
                        comment="True nếu deadline qua mà chưa xong")

    # ── Team ──────────────────────────────────────────────────────────
    created_by = Column(Integer, nullable=True,
                        comment="User ID người tạo")
    assigned_to = Column(Integer, nullable=True,
                         comment="Writer được assign viết bài")
    assigned_to_name = Column(String(255), nullable=True,
                              comment="Tên writer (cached for display)")
    reviewer_id = Column(Integer, nullable=True,
                         comment="Người review bài")
    reviewer_name = Column(String(255), nullable=True,
                           comment="Tên reviewer (cached)")

    # ── SEO Metadata ──────────────────────────────────────────────────
    target_url = Column(String(500), nullable=True,
                        comment="URL đích: /blog/ten-bai")
    estimated_traffic = Column(Integer, default=0,
                               comment="Ước tính traffic/tháng sau publish")
    difficulty = Column(Integer, default=0,
                        comment="0-100 keyword difficulty")
    search_volume = Column(Integer, default=0,
                           comment="Monthly search volume")

    # ── Notes & Tags ──────────────────────────────────────────────────
    notes = Column(Text, nullable=True)
    tags = Column(JSON, default=[], comment='JSON array: ["hosting","ssl"]')
    labels = Column(JSON, default=[], comment='JSON array: ["Q2-2026","Campaign-A"]')

    # ── Tracking ──────────────────────────────────────────────────────
    word_count_target = Column(Integer, default=1000)
    word_count_actual = Column(Integer, default=0)
    published_url = Column(String(500), nullable=True,
                           comment="URL thực tế sau publish")

    # Performance sau publish (synced from GSC)
    actual_clicks = Column(Integer, default=0)
    actual_impr = Column(Integer, default=0)
    actual_position = Column(Float, default=0.0)

    # ── Timestamps ────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime,
                        default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # ── Relationships ─────────────────────────────────────────────────
    status_history = relationship(
        "ContentStatusHistory",
        back_populates="item",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    comments = relationship(
        "ContentComment",
        back_populates="item",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    # ── Indexes ───────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_content_items_ws_date", "workspace_id", "scheduled_date"),
        Index("idx_content_items_ws_status", "workspace_id", "status"),
        Index("idx_content_items_ws_assigned", "workspace_id", "assigned_to", "scheduled_date"),
        Index("idx_content_items_ws_overdue", "workspace_id", "is_overdue"),
    )

    def __repr__(self) -> str:
        return f"<ContentItem {self.id}: {self.title} ({self.status})>"

    def to_dict(self) -> dict:
        """Serialize for API response."""
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "title": self.title,
            "slug": self.slug,
            "description": self.description,
            "source": self.source,
            "article_id": self.article_id,
            "cluster_id": self.cluster_id,
            "target_keyword": self.target_keyword,
            "page_type": self.page_type,
            "content_type": self.content_type,
            "status": self.status,
            "priority": self.priority,
            "scheduled_date": self.scheduled_date.isoformat() if self.scheduled_date else None,
            "scheduled_time": self.scheduled_time,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "deadline_date": self.deadline_date.isoformat() if self.deadline_date else None,
            "is_overdue": self.is_overdue,
            "created_by": self.created_by,
            "assigned_to": self.assigned_to,
            "assigned_to_name": self.assigned_to_name,
            "reviewer_id": self.reviewer_id,
            "reviewer_name": self.reviewer_name,
            "target_url": self.target_url,
            "estimated_traffic": self.estimated_traffic,
            "difficulty": self.difficulty,
            "search_volume": self.search_volume,
            "notes": self.notes,
            "tags": self.tags or [],
            "labels": self.labels or [],
            "word_count_target": self.word_count_target,
            "word_count_actual": self.word_count_actual,
            "published_url": self.published_url,
            "actual_clicks": self.actual_clicks,
            "actual_impr": self.actual_impr,
            "actual_position": self.actual_position,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  STATUS HISTORY — Track thời gian ở mỗi stage
# ══════════════════════════════════════════════════════════════════════

class ContentStatusHistory(Base):
    """
    Lịch sử thay đổi status của từng bài.
    Dùng để track thời gian ở mỗi stage và audit trail.
    """

    __tablename__ = "content_status_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    item_id = Column(Integer, ForeignKey("content_items.id", ondelete="CASCADE"), nullable=False)
    workspace_id = Column(Integer, nullable=False)

    from_status = Column(String(50), nullable=True, comment="Status cũ (null nếu tạo mới)")
    to_status = Column(String(50), nullable=False, comment="Status mới")
    changed_by = Column(Integer, nullable=True, comment="User ID người thay đổi")
    changed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    note = Column(String(500), nullable=True, comment="Lý do thay đổi status")

    # Relationship
    item = relationship("ContentItem", back_populates="status_history")

    # Indexes
    __table_args__ = (
        Index("idx_status_history_item_time", "item_id", "changed_at"),
    )

    def __repr__(self) -> str:
        return f"<StatusHistory {self.id}: {self.from_status} → {self.to_status}>"


# ══════════════════════════════════════════════════════════════════════
#  CONTENT COMMENT — Team review & feedback
# ══════════════════════════════════════════════════════════════════════

class ContentComment(Base):
    """
    Comments/feedback trên từng bài.
    Team review, sửa, ghi chú.
    """

    __tablename__ = "content_comments"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    item_id = Column(Integer, ForeignKey("content_items.id", ondelete="CASCADE"), nullable=False)
    workspace_id = Column(Integer, nullable=False)

    author_id = Column(Integer, nullable=True, comment="User ID người comment")
    author_name = Column(String(255), nullable=True, comment="Tên hiển thị")
    content = Column(Text, nullable=False)
    is_resolved = Column(Boolean, default=False,
                         comment="True khi comment đã giải quyết")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationship
    item = relationship("ContentItem", back_populates="comments")

    def __repr__(self) -> str:
        return f"<Comment {self.id}: item={self.item_id}>"


# ══════════════════════════════════════════════════════════════════════
#  CALENDAR SETTINGS — Config per workspace
# ══════════════════════════════════════════════════════════════════════

class ContentCalendarSettings(Base):
    """
    Settings cho Content Calendar của từng workspace:
    working days, publish schedule, colors, etc.
    """

    __tablename__ = "content_calendar_settings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), unique=True, nullable=False)

    # Ngày làm việc trong tuần (JSON array)
    working_days = Column(JSON, default=[1, 2, 3, 4, 5],
                          comment="[1,2,3,4,5] = Mon-Fri")

    # Tần suất publish mục tiêu
    target_per_week = Column(Integer, default=3,
                             comment="Mục tiêu X bài/tuần")

    # Giờ đăng mặc định
    default_publish_time = Column(String(10), default="09:00")

    # Màu theo page type (customizable per workspace)
    color_blog = Column(String(7), default="#4ade80")
    color_service = Column(String(7), default="#60a5fa")
    color_product = Column(String(7), default="#f97316")
    color_landing = Column(String(7), default="#a78bfa")
    color_case_study = Column(String(7), default="#f472b6")
    color_news = Column(String(7), default="#fbbf24")

    # Deadline mặc định: số ngày trước scheduled_date
    default_deadline_days = Column(Integer, default=2)

    # Auto-populate từ Cluster Plan
    auto_populate = Column(Boolean, default=True)

    # Timestamps
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime,
                        default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self) -> str:
        return f"<CalendarSettings ws={self.workspace_id}>"
