"""
GenSeo AI — Keyword Research Run history  ★  v1.0
====================================================
Keyword Intelligence chạy xong là mất. Cluster và Content Gap chỉ cache Redis
24 giờ rồi thôi — không có bảng nào giữ lại, nên người dùng không xem lại được
việc mình đã làm, và mỗi lần muốn xem lại là phải trả tiền API chạy lại.

Một bảng chung cho MỌI nút trên trang đó, thay vì mỗi nút một bảng: các nút
khác nhau về tham số và hình dạng kết quả, nhưng giống nhau ở chỗ "một lượt
chạy, có đầu vào, có kết quả, có thời điểm".
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text, Index

from app.models.database import Base


class KeywordResearchRun(Base):
    """Một lượt chạy trên trang Keyword Intelligence."""

    __tablename__ = "keyword_research_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, index=True)

    # Nút nào: cluster | content_gap | competitor_organic | competitor_ads |
    # keyword_ads_lookup | serp_overview | autocomplete | paa | trends
    action = Column(String(40), nullable=False, index=True)

    # Câu tóm tắt để hiện trong danh sách mà không phải mở cả kết quả ra.
    label = Column(String(500), nullable=True)

    params_json = Column(Text, nullable=True, comment="Đầu vào của lượt chạy")
    result_json = Column(Text, nullable=True, comment="Kết quả; rỗng nếu quá lớn")
    result_count = Column(Integer, default=0, comment="Số mục trong kết quả")
    # Kết quả quá lớn thì không lưu payload, nhưng vẫn giữ dòng lịch sử —
    # biết mình đã chạy gì vẫn hơn là không có gì.
    truncated = Column(Integer, default=0, comment="1 = kết quả bị bỏ vì quá lớn")

    created_by = Column(String(254), nullable=True, comment="Email người chạy")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)

    __table_args__ = (
        Index("ix_krr_ws_action_created", "workspace_id", "action", "created_at"),
    )

    def to_summary(self) -> dict:
        return {
            "id": self.id,
            "action": self.action,
            "label": self.label,
            "result_count": self.result_count or 0,
            "truncated": bool(self.truncated),
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
