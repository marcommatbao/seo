"""
GenSeo AI — Bulk Index Status Models  ★  v2.0
=================================================
3 tables for production-grade bulk index scanning.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Index,
)
from app.models.database import Base


# ══════════════════════════════════════════════════════════════════════
#  TABLE 1: url_index_status — Per-URL scan results
# ══════════════════════════════════════════════════════════════════════


class UrlIndexStatus(Base):
    """Trạng thái index của từng URL — bulk scan results."""

    __tablename__ = "url_index_status"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, comment="FK → workspaces.id")
    session_id = Column(String(100), nullable=True, comment="FK → bulk_scan_sessions.id")
    url = Column(String(2048), nullable=False, comment="URL đã kiểm tra")

    # Index status: indexed | not_indexed | soft_404 | pending | excluded | error
    status = Column(String(50), default="pending", comment="Trạng thái index")
    verdict = Column(String(50), nullable=True, comment="GSC verdict: PASS | FAIL | NEUTRAL")
    coverage_state = Column(String(200), nullable=True, comment="Coverage state from GSC")
    robots_txt_state = Column(String(100), nullable=True, comment="Robots.txt state: ALLOWED | DISALLOWED")
    indexing_state = Column(String(100), nullable=True, comment="Indexing state from GSC")
    page_fetch_state = Column(String(100), nullable=True, comment="Page fetch state from GSC")

    # Provenance of this row: gsc_api (Google answered) | crawler (heuristic
    # guess, ~60% accuracy) | NULL (scanned before this column existed).
    # Without it a heuristic guess is indistinguishable from a real GSC verdict.
    check_method = Column(String(30), nullable=True, comment="Nguồn kiểm tra: gsc_api | crawler")

    # Timestamps from GSC
    last_crawl_time = Column(String(100), nullable=True, comment="Lần crawl gần nhất")

    # Dates
    published_date = Column(String(50), nullable=True, comment="Ngày publish (từ sitemap lastmod)")
    checked_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        comment="Thời điểm kiểm tra",
    )

    # Deindex tracking — detect indexed → not_indexed transitions
    previous_status = Column(String(50), nullable=True, comment="Trạng thái lần check trước")
    is_deindex_alert = Column(Integer, default=0, comment="1 = URL vừa mất index (was indexed)")
    deindex_detected_at = Column(DateTime, nullable=True, comment="Thời điểm phát hiện mất index")

    # Submission tracking
    submitted_at = Column(DateTime, nullable=True, comment="Thời điểm submit lên Google")
    submission_status = Column(
        String(50), nullable=True,
        comment="Trạng thái submit: submitted | success | failed"
    )

    # Constraints & Indexes
    __table_args__ = (
        UniqueConstraint("workspace_id", "url", name="uq_ws_url"),
        Index("ix_ws_status", "workspace_id", "status"),
        Index("ix_ws_published", "workspace_id", "published_date"),
        Index("ix_ws_checked", "workspace_id", "checked_at"),
    )

    def __repr__(self) -> str:
        return f"<UrlIndexStatus {self.id}: {self.url[:60]} [{self.status}]>"

    def to_dict(self) -> dict:
        """Chuyển model sang dict cho API response."""
        # Tính days_since_checked
        days_since = 0
        if self.checked_at:
            now = datetime.now(timezone.utc)
            checked = self.checked_at
            # Handle naive datetime from DB
            if checked.tzinfo is None:
                checked = checked.replace(tzinfo=timezone.utc)
            delta = now - checked
            days_since = delta.days

        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "session_id": self.session_id,
            "url": self.url,
            "status": self.status,
            "verdict": self.verdict,
            "coverage_state": self.coverage_state,
            "robots_txt_state": self.robots_txt_state,
            "indexing_state": self.indexing_state,
            "page_fetch_state": self.page_fetch_state,
            "check_method": self.check_method,
            "last_crawl_time": self.last_crawl_time,
            "published_date": self.published_date,
            "checked_at": self.checked_at.isoformat() if self.checked_at else None,
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "submission_status": self.submission_status,
            "days_since_checked": days_since,
        }


# ══════════════════════════════════════════════════════════════════════
#  TABLE 2: bulk_scan_sessions — Scan session tracking
# ══════════════════════════════════════════════════════════════════════


class BulkScanSession(Base):
    """Tracks each bulk scan session."""

    __tablename__ = "bulk_scan_sessions"

    id = Column(String(100), primary_key=True, comment="UUID session ID")
    workspace_id = Column(Integer, nullable=False, index=True, comment="FK → workspaces.id")

    # Status: queued | running | paused | completed | failed
    status = Column(String(50), default="queued", comment="Session status")

    # Timing
    started_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        comment="Thời điểm bắt đầu",
    )
    completed_at = Column(DateTime, nullable=True, comment="Thời điểm hoàn thành")

    # Progress
    total_urls = Column(Integer, default=0, comment="Tổng URLs cần quét")
    checked_urls = Column(Integer, default=0, comment="URLs đã kiểm tra")
    checkpoint_url = Column(String(2048), nullable=True, comment="URL cuối trước khi pause/fail")

    # Results summary (JSON blob)
    results_summary_json = Column(
        Text, nullable=True,
        comment="JSON: {indexed, not_indexed, errors, pending, soft_404, excluded}"
    )

    def __repr__(self) -> str:
        return f"<BulkScanSession {self.id}: ws={self.workspace_id} [{self.status}]>"

    def to_dict(self) -> dict:
        import json
        summary = {}
        if self.results_summary_json:
            try:
                summary = json.loads(self.results_summary_json)
            except (json.JSONDecodeError, TypeError):
                pass
        return {
            "id": self.id,
            "workspace_id": self.workspace_id,
            "status": self.status,
            # Legacy naive DB timestamps were written as UTC. Restore the
            # timezone explicitly so strict readback can validate persisted data.
            "started_at": (self.started_at.replace(tzinfo=timezone.utc) if self.started_at.tzinfo is None else self.started_at.astimezone(timezone.utc)).isoformat() if self.started_at else None,
            "completed_at": (self.completed_at.replace(tzinfo=timezone.utc) if self.completed_at.tzinfo is None else self.completed_at.astimezone(timezone.utc)).isoformat() if self.completed_at else None,
            "total_urls": self.total_urls,
            "checked_urls": self.checked_urls,
            "checkpoint_url": self.checkpoint_url,
            "results_summary": summary,
        }


# ══════════════════════════════════════════════════════════════════════
#  TABLE 3: scan_rotation_state — Daily rotation tracking
# ══════════════════════════════════════════════════════════════════════


class ScanRotationState(Base):
    """Tracks daily scan rotation across multiple workspaces."""

    __tablename__ = "scan_rotation_state"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, unique=True, comment="FK → workspaces.id")

    # Rotation offset — which batch of 500 URLs to scan next
    last_scanned_offset = Column(Integer, default=0, comment="Offset since last full scan")
    total_urls_count = Column(Integer, default=0, comment="Total URLs in sitemap")

    # Timing
    last_scan_date = Column(String(20), nullable=True, comment="YYYY-MM-DD of last scan")
    rotation_day = Column(Integer, default=0, comment="Current rotation day (0-based)")

    def __repr__(self) -> str:
        return (
            f"<ScanRotation ws={self.workspace_id} "
            f"offset={self.last_scanned_offset}/{self.total_urls_count}>"
        )

    def to_dict(self) -> dict:
        return {
            "workspace_id": self.workspace_id,
            "last_scanned_offset": self.last_scanned_offset,
            "total_urls_count": self.total_urls_count,
            "last_scan_date": self.last_scan_date,
            "rotation_day": self.rotation_day,
        }
