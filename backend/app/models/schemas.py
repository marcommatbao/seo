import uuid
import enum
from datetime import datetime, timezone

from sqlalchemy import Column, String, Integer, Boolean, ForeignKey, DateTime, Enum as SQLEnum, JSON, Uuid
from sqlalchemy.orm import relationship

from .database import Base

# === Định nghĩa Enums ===
class SeverityEnum(str, enum.Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"

# === Khởi tạo Models ===

class Project(Base):
    __tablename__ = "projects"

    # Sử dụng UUID cho bảo mật và chống leak ID
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain_url = Column(String, index=True, nullable=False)
    project_name = Column(String, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationship One-to-Many với Page
    pages = relationship("Page", back_populates="project", cascade="all, delete-orphan")


class Page(Base):
    __tablename__ = "pages"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    
    url = Column(String, index=True, nullable=False)
    current_title = Column(String, nullable=True)
    seo_score = Column(Integer, default=0)
    status = Column(String, default="pending")  # pending, scanned, failed, etc.

    # Relationships
    project = relationship("Project", back_populates="pages")
    issues = relationship("Issue", back_populates="page", cascade="all, delete-orphan")
    ai_insight = relationship("AIInsight", back_populates="page", uselist=False, cascade="all, delete-orphan")


class Issue(Base):
    __tablename__ = "issues"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    page_id = Column(Uuid(as_uuid=True), ForeignKey("pages.id", ondelete="CASCADE"), nullable=False)
    
    severity = Column(SQLEnum(SeverityEnum), nullable=False)
    issue_type = Column(String, nullable=False)  # Ví dụ: "missing_h1", "title_too_long"
    description = Column(String, nullable=True)
    is_resolved = Column(Boolean, default=False)

    # Relationships
    page = relationship("Page", back_populates="issues")


class AIInsight(Base):
    __tablename__ = "ai_insights"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Khóa ngoại One-to-One (có unique=True)
    page_id = Column(Uuid(as_uuid=True), ForeignKey("pages.id", ondelete="CASCADE"), unique=True, nullable=False)
    
    # Kiểu dữ liệu JSON cực kỳ phù hợp cho cấu trúc linh hoạt gọi từ LLM
    analysis_data = Column(JSON, nullable=True)
    auto_fix_proposals = Column(JSON, nullable=True)

    # Relationships
    page = relationship("Page", back_populates="ai_insight")
