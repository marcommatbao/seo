"""
GenSeo AI — Content Planner Models  ★  Module 16 v1.0
=======================================================
Full content planning pipeline:
  content_plans → content_items → content_briefs
  + comments & activity tracking.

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
from app.models.workspace import Workspace
from app.models.auth import User  # noqa: F401 — FK registration before create_all
from app.geo_evaluations.models import GEOEvaluation  # noqa: F401 — baseline report FK


# ══════════════════════════════════════════════════════════════════════
#  1. CONTENT PLAN — Kế hoạch content theo tháng
# ══════════════════════════════════════════════════════════════════════

class ContentPlan(Base):
    """
    Kế hoạch content hàng tháng cho workspace.
    Mỗi plan chứa nhiều content items.
    """

    __tablename__ = "content_plans"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    # ── Plan info ──────────────────────────────────────────────────────
    name = Column(String(300), nullable=False,
                  comment="vd: Content Plan Tháng 4/2026")
    description = Column(Text, nullable=True,
                         comment="Mô tả mục tiêu, chiến lược content tháng này")
    month = Column(String(7), nullable=False,
                   comment="YYYY-MM, vd: 2026-04")
    target_posts = Column(Integer, default=10,
                          comment="Mục tiêu số bài trong tháng")

    # ── Status ─────────────────────────────────────────────────────────
    status = Column(String(30), default="draft",
                    comment="draft | active | completed")

    # ── Timestamps ─────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime,
                        default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # ── Relationships ──────────────────────────────────────────────────
    items = relationship(
        "CPItem",
        back_populates="plan",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    # ── Indexes ────────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_content_plans_ws_month", "workspace_id", "month"),
        Index("idx_content_plans_ws_status", "workspace_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<ContentPlan {self.id}: {self.name} [{self.status}]>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "name": self.name,
            "description": self.description,
            "month": self.month,
            "target_posts": self.target_posts,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  2. CONTENT ITEM — Từng bài viết / page trong plan
# ══════════════════════════════════════════════════════════════════════

class CPItem(Base):
    """
    Từng bài viết / page trong content plan.
    Full pipeline: idea → researching → briefing → writing →
                   reviewing → approved → published → archived.
    """

    __tablename__ = "cp_items"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    plan_id = Column(Integer, ForeignKey("content_plans.id", ondelete="CASCADE"),
                     nullable=True, comment="NULL nếu item standalone")

    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    # ── Link to Article (bi-directional sync) ──────────────────────────
    article_id = Column(String(36), nullable=True,
                        comment="FK → articles.id (bài viết đã tạo từ item này)")

    # ── Content info ───────────────────────────────────────────────────
    title = Column(String(500), nullable=False,
                   comment="Tiêu đề bài viết")
    slug = Column(String(500), nullable=True,
                  comment="URL slug, auto-generate từ title")
    content_type = Column(String(50), default="blog_post",
                          comment="blog_post | landing_page | product_page | "
                                  "category_page | comparison_page | faq_page | "
                                  "pillar_page | cluster_page")

    # ── Status pipeline ────────────────────────────────────────────────
    status = Column(String(30), default="idea",
                    comment="idea | researching | briefing | writing | "
                            "reviewing | approved | published | archived")
    priority = Column(String(20), default="medium",
                      comment="low | medium | high | urgent")

    # ── Assignment ─────────────────────────────────────────────────────
    assigned_to = Column(Integer, nullable=True,
                         comment="FK → users.id (người viết)")

    # ── SEO targeting ──────────────────────────────────────────────────
    target_url = Column(Text, nullable=True,
                        comment="URL đích khi publish")
    primary_keyword = Column(String(200), nullable=True,
                             comment="Từ khóa chính target")
    target_keywords = Column(JSON, default=[],
                             comment='JSON array: ["kw1", "kw2", ...]')

    # ── Word count ─────────────────────────────────────────────────────
    word_count_target = Column(Integer, default=1500,
                               comment="Mục tiêu số từ")
    word_count_actual = Column(Integer, default=0,
                               comment="Số từ thực tế đã viết")

    # ── Timeline ───────────────────────────────────────────────────────
    publish_date = Column(Date, nullable=True,
                          comment="Ngày dự kiến publish")
    deadline = Column(Date, nullable=True,
                      comment="Deadline nộp bài")

    # ── Content strategy ───────────────────────────────────────────────
    funnel_stage = Column(String(20), nullable=True,
                          comment="tofu | mofu | bofu")
    search_intent = Column(String(30), nullable=True,
                           comment="informational | navigational | "
                                   "transactional | commercial")

    # ── Notes & Tags ───────────────────────────────────────────────────
    notes = Column(Text, nullable=True)
    tags = Column(JSON, default=[],
                  comment='JSON array: ["tag1", "tag2"]')

    # ── Timestamps ─────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime,
                        default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # ── Relationships ──────────────────────────────────────────────────
    plan = relationship("ContentPlan", back_populates="items")
    brief = relationship(
        "ContentBrief",
        back_populates="item",
        uselist=False,
        cascade="all, delete-orphan",
    )
    comments = relationship(
        "CPComment",
        back_populates="item",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    activities = relationship(
        "CPActivity",
        back_populates="item",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    # ── Indexes ────────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_cpitems_ws_status", "workspace_id", "status"),
        Index("idx_cpitems_ws_plan", "workspace_id", "plan_id"),
        Index("idx_cpitems_ws_publish", "workspace_id", "publish_date"),
        Index("idx_cpitems_ws_deadline", "workspace_id", "deadline"),
        Index("idx_cpitems_ws_priority", "workspace_id", "priority", "status"),
        Index("idx_cpitems_ws_assigned", "workspace_id", "assigned_to", "status"),
        Index("idx_cpitems_ws_type", "workspace_id", "content_type"),
        Index("idx_cpitems_ws_funnel", "workspace_id", "funnel_stage"),
    )

    def __repr__(self) -> str:
        return f"<CPItem {self.id}: {self.title[:50]} [{self.status}]>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "plan_id": self.plan_id,
            "workspace_id": self.workspace_id,
            "article_id": self.article_id,
            "title": self.title,
            "slug": self.slug,
            "content_type": self.content_type,
            "status": self.status,
            "priority": self.priority,
            "assigned_to": self.assigned_to,
            "target_url": self.target_url,
            "primary_keyword": self.primary_keyword,
            "target_keywords": self.target_keywords or [],
            "word_count_target": self.word_count_target,
            "word_count_actual": self.word_count_actual,
            "publish_date": self.publish_date.isoformat() if self.publish_date else None,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "funnel_stage": self.funnel_stage,
            "search_intent": self.search_intent,
            "notes": self.notes,
            "tags": self.tags or [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  3. CONTENT BRIEF — Brief chi tiết cho từng bài
# ══════════════════════════════════════════════════════════════════════

class ContentBrief(Base):
    """
    Content brief chi tiết, có thể tạo bằng tay hoặc AI (Gemini).
    Chứa outline, FAQs, keyword phụ, tone of voice, v.v.
    """

    __tablename__ = "content_briefs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    item_id = Column(Integer, ForeignKey("cp_items.id", ondelete="CASCADE"),
                     nullable=False, unique=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)

    # ── SEO meta ───────────────────────────────────────────────────────
    title = Column(Text, nullable=True,
                   comment="SEO title (60-70 chars)")
    meta_description = Column(Text, nullable=True,
                              comment="SEO meta description (150-160 chars)")

    # ── Keywords ───────────────────────────────────────────────────────
    target_keyword = Column(String(200), nullable=True,
                            comment="Từ khóa chính")
    secondary_keywords = Column(JSON, default=[],
                                comment='JSON array: ["kw1","kw2",...]')

    # ── Content structure ──────────────────────────────────────────────
    outline = Column(JSON, default=[],
                     comment='JSON: [{level:"h2",text:"...",children:[{level:"h3",text:"..."}]}]')

    # ── Competitor analysis ────────────────────────────────────────────
    competitor_urls = Column(JSON, default=[],
                             comment='JSON array: ["https://...","https://..."]')

    # ── Content specs ──────────────────────────────────────────────────
    word_count_target = Column(Integer, default=1500)
    tone_of_voice = Column(String(100), nullable=True,
                           comment="vd: professional, friendly, authoritative")
    target_audience = Column(Text, nullable=True,
                             comment="Mô tả đối tượng đọc giả")

    # ── Key content ────────────────────────────────────────────────────
    key_points = Column(JSON, default=[],
                        comment='JSON array: ["point1","point2",...]')
    internal_links = Column(JSON, default=[],
                            comment='JSON array: ["https://mysite.com/page1",...]')
    faq_items = Column(JSON, default=[],
                       comment='JSON: [{question:"...",answer:"..."}]')

    # ── Generation metadata ────────────────────────────────────────────
    generated_by = Column(String(20), default="manual",
                          comment="manual | ai")
    ai_model = Column(String(50), nullable=True,
                      comment='vd: "gemini-3.5-flash"')

    # ── Timestamps ─────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime,
                        default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # ── Relationships ──────────────────────────────────────────────────
    item = relationship("CPItem", back_populates="brief")

    # ── Indexes ────────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_cbriefs_item", "item_id"),
        Index("idx_cbriefs_ws", "workspace_id"),
    )

    def __repr__(self) -> str:
        return f"<ContentBrief {self.id}: item={self.item_id} by={self.generated_by}>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "item_id": self.item_id,
            "workspace_id": self.workspace_id,
            "title": self.title,
            "meta_description": self.meta_description,
            "target_keyword": self.target_keyword,
            "secondary_keywords": self.secondary_keywords or [],
            "outline": self.outline or [],
            "competitor_urls": self.competitor_urls or [],
            "word_count_target": self.word_count_target,
            "tone_of_voice": self.tone_of_voice,
            "target_audience": self.target_audience,
            "key_points": self.key_points or [],
            "internal_links": self.internal_links or [],
            "faq_items": self.faq_items or [],
            "generated_by": self.generated_by,
            "ai_model": self.ai_model,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  4. CONTENT COMMENT — Bình luận trên content item
# ══════════════════════════════════════════════════════════════════════

class CPComment(Base):
    """
    Bình luận / thảo luận trên mỗi content item.
    Dùng cho team collaboration.
    """

    __tablename__ = "cp_comments"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    item_id = Column(Integer, ForeignKey("cp_items.id", ondelete="CASCADE"),
                     nullable=False)
    user_id = Column(Integer, nullable=True,
                     comment="FK → users.id (người comment)")

    # ── Content ────────────────────────────────────────────────────────
    comment = Column(Text, nullable=False)

    # ── Timestamps ─────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # ── Relationships ──────────────────────────────────────────────────
    item = relationship("CPItem", back_populates="comments")

    # ── Indexes ────────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_cpcomments_item", "item_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<ContentComment {self.id}: item={self.item_id}>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "item_id": self.item_id,
            "user_id": self.user_id,
            "comment": self.comment,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ══════════════════════════════════════════════════════════════════════
#  5. CONTENT ACTIVITY — Lịch sử thay đổi trên content item
# ══════════════════════════════════════════════════════════════════════

class CPActivity(Base):
    """
    Activity log / audit trail cho mỗi content item.
    Track mọi thay đổi: status change, assign, deadline update, v.v.
    """

    __tablename__ = "cp_activities"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    item_id = Column(Integer, ForeignKey("cp_items.id", ondelete="CASCADE"),
                     nullable=False)
    user_id = Column(Integer, nullable=True,
                     comment="FK → users.id (người thực hiện)")

    # ── Activity ───────────────────────────────────────────────────────
    action = Column(String(100), nullable=False,
                    comment="vd: status_changed, assigned, deadline_set, "
                            "brief_generated, comment_added, word_count_updated")
    old_value = Column(Text, nullable=True,
                       comment="Giá trị cũ (nếu thay đổi)")
    new_value = Column(Text, nullable=True,
                       comment="Giá trị mới")

    # ── Timestamps ─────────────────────────────────────────────────────
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # ── Relationships ──────────────────────────────────────────────────
    item = relationship("CPItem", back_populates="activities")

    # ── Indexes ────────────────────────────────────────────────────────
    __table_args__ = (
        Index("idx_cpactivities_item", "item_id", "created_at"),
        Index("idx_cpactivities_action", "action"),
    )

    def __repr__(self) -> str:
        return f"<ContentActivity {self.id}: item={self.item_id} action={self.action}>"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "item_id": self.item_id,
            "user_id": self.user_id,
            "action": self.action,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CPEvidenceReview(Base):
    """Internal only. Deliberately absent from item/brief serializers and relationships."""
    __tablename__ = "cp_evidence_reviews"

    item_id = Column(Integer, ForeignKey("cp_items.id", ondelete="CASCADE"), primary_key=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    payload = Column(JSON, nullable=False)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    updated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class CPDraftReview(Base):
    """Append-only human decisions. Never projected into Article/provider context."""
    __tablename__ = 'cp_draft_reviews'
    id = Column(Integer, primary_key=True, autoincrement=True)
    item_id = Column(Integer, ForeignKey('cp_items.id'), nullable=False, index=True)
    workspace_id = Column(Integer, ForeignKey('workspaces.id'), nullable=False)
    article_id = Column(String(36), ForeignKey('articles.id'), nullable=False)
    content_hash = Column(String(64), nullable=False)
    source_version = Column(Integer, nullable=False)
    actor_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    decision = Column(String(20), nullable=False)
    payload = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


# Audit records cannot be edited/deleted through the ORM; API exposes append only.
from sqlalchemy import event


@event.listens_for(CPDraftReview, 'before_update')
@event.listens_for(CPDraftReview, 'before_delete')
def _immutable_draft_review(*args):
    raise ValueError('Draft review audit records are immutable')


class CPMeasurementBaseline(Base):
    """First M4 slice: one immutable baseline per item, never a comparison."""
    __tablename__ = 'cp_measurement_baselines'
    item_id = Column(Integer, ForeignKey('cp_items.id'), primary_key=True)
    workspace_id = Column(Integer, ForeignKey('workspaces.id'), nullable=False)
    article_id = Column(String(36), ForeignKey('articles.id'), nullable=False)
    report_id = Column(String(36), ForeignKey('geo_evaluations.id'), nullable=False)
    actor_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    fingerprint = Column(String(64), nullable=False)
    payload = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


@event.listens_for(CPMeasurementBaseline, 'before_update')
@event.listens_for(CPMeasurementBaseline, 'before_delete')
def _immutable_measurement_baseline(*args):
    raise ValueError('Measurement baseline is immutable')
