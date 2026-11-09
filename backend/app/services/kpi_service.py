"""
GenSeo AI — KPI Service
========================
Tính KPI nhân viên SEO dựa trên data sẵn có trong hệ thống.
Không cần Semrush — dùng Rank Tracker + AI Visibility.

Công thức:
  Visibility Score = (A × 3) + (B × 1) + (C × 5) + (D × 5)
  A = Số keywords position 1-3
  B = Số keywords position 4-10
  C = Số Featured Snippets (domain owns)
  D = Số AI Overview citations
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.auth import User
from app.models.workspace import Workspace
from app.models.rank_tracker import TrackedKeyword, RankCheckSchedule
from app.models.ai_visibility import AIVisibilitySnapshot

logger = logging.getLogger(__name__)


def _calc_score(a: int, b: int, c: int, d: int) -> float:
    return (a * 3) + (b * 1) + (c * 5) + (d * 5)


def get_workspace_kpi(db: Session, workspace_id: int) -> dict:
    """Tính KPI cho một workspace (domain) cụ thể."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        return {"error": "Workspace not found"}

    keywords = (
        db.query(TrackedKeyword)
        .filter(
            TrackedKeyword.workspace_id == workspace_id,
            TrackedKeyword.is_active == True,
        )
        .all()
    )

    ranked = [k for k in keywords if k.current_position and k.current_position > 0]
    a = len([k for k in ranked if k.current_position <= 3])
    b = len([k for k in ranked if 4 <= k.current_position <= 10])
    c = len([k for k in ranked if k.domain_featured and k.has_featured_snippet])

    # D: AI Overview — lấy snapshot mới nhất
    latest_aio = (
        db.query(AIVisibilitySnapshot)
        .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
        .order_by(AIVisibilitySnapshot.scan_date.desc())
        .first()
    )
    d = latest_aio.ai_overview_citations if latest_aio else 0

    score = _calc_score(a, b, c, d)

    # Freshness: lấy last_run từ RankCheckSchedule
    schedule = (
        db.query(RankCheckSchedule)
        .filter(
            RankCheckSchedule.workspace_id == workspace_id,
            RankCheckSchedule.site == ws.site_url,
        )
        .first()
    )

    last_run = schedule.last_run if schedule else None
    schedule_active = schedule.is_active if schedule else False
    schedule_frequency = schedule.frequency.value if schedule else None

    # Tính data age (giờ)
    now = datetime.now(timezone.utc)
    data_age_hours: Optional[float] = None
    is_stale = True
    if last_run:
        lr = last_run.replace(tzinfo=timezone.utc) if last_run.tzinfo is None else last_run
        data_age_hours = round((now - lr).total_seconds() / 3600, 1)
        is_stale = data_age_hours > 72  # stale nếu > 3 ngày

    return {
        "workspace_id": workspace_id,
        "workspace_name": ws.name,
        "site_url": ws.site_url,
        "a_top3": a,
        "b_top4_10": b,
        "c_featured_snippets": c,
        "d_ai_overview": d,
        "visibility_score": score,
        "total_tracked": len(keywords),
        "total_ranked": len(ranked),
        "schedule_active": schedule_active,
        "schedule_frequency": schedule_frequency,
        "last_rank_checked": last_run.isoformat() if last_run else None,
        "data_age_hours": data_age_hours,
        "is_stale": is_stale,
        "calculated_at": now.isoformat(),
    }


def get_user_kpi(db: Session, user_id: int) -> dict:
    """Tính KPI cho một nhân viên — tổng hợp từ các workspace họ quản lý."""
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user:
        return {"error": "User not found"}

    workspace_ids: list[int] = user.workspace_ids or []

    # Convention truy cập workspace toàn hệ thống — khớp CHÍNH XÁC với
    # assert_workspace_access() trong app/middleware/auth_middleware.py:
    #   - superadmin / admin        → mọi workspace
    #   - workspace_ids RỖNG        → tất cả workspace (default an toàn)
    #   - workspace_ids cụ thể      → chỉ các workspace được gán
    # Trước đây chỉ backfill khi user là admin/superadmin, nên một editor/viewer
    # có workspace_ids rỗng — theo convention là XEM ĐƯỢC TẤT CẢ — lại nhận
    # workspace_count=0 và KPI toàn số 0, tức báo cáo thiếu hoạt động thật của họ.
    # SaaS Phase 1: "tất cả" = tất cả website trong khách của user (superadmin: mọi khách),
    # cùng một nguồn với assert_workspace_access (app.core.tenant).
    from app.core.tenant import accessible_workspace_ids
    allowed = accessible_workspace_ids(user, db)
    if allowed is None:
        workspace_ids = [r[0] for r in db.query(Workspace.id).all()]
    else:
        workspace_ids = allowed

    workspaces_kpi = []
    total_a = total_b = total_c = total_d = 0

    for ws_id in workspace_ids:
        kpi = get_workspace_kpi(db, ws_id)
        if "error" in kpi:
            continue
        workspaces_kpi.append(kpi)
        total_a += kpi["a_top3"]
        total_b += kpi["b_top4_10"]
        total_c += kpi["c_featured_snippets"]
        total_d += kpi["d_ai_overview"]

    total_score = _calc_score(total_a, total_b, total_c, total_d)

    return {
        "user_id": user.id,
        "user_name": user.display_name,
        "user_email": user.email,
        "role": user.role,
        "workspace_count": len(workspaces_kpi),
        "a_top3": total_a,
        "b_top4_10": total_b,
        "c_featured_snippets": total_c,
        "d_ai_overview": total_d,
        "visibility_score": total_score,
        "workspaces": workspaces_kpi,
        "calculated_at": datetime.now(timezone.utc).isoformat(),
    }


def get_all_users_kpi(db: Session, current_user_id: Optional[int] = None, viewer=None) -> dict:
    """Tính KPI toàn bộ nhân viên SEO (admin only) — chỉ nhân viên CÙNG KHÁCH với người xem."""
    q = db.query(User).filter(User.is_active == True)
    if viewer is not None and getattr(viewer, "role", None) != "superadmin":
        from app.core.tenant import user_account_id
        from app.models.account import INTERNAL_ACCOUNT_ID
        acc = user_account_id(viewer)
        q = q.filter(User.role != "superadmin")
        q = q.filter((User.account_id == acc) | (User.account_id.is_(None))) if acc == INTERNAL_ACCOUNT_ID \
            else q.filter(User.account_id == acc)
    users = q.all()
    results = []

    for user in users:
        kpi = get_user_kpi(db, user.id)
        if "error" not in kpi:
            results.append(kpi)

    results.sort(key=lambda x: x["visibility_score"], reverse=True)

    total_keywords = (
        db.query(func.count(TrackedKeyword.id))
        .filter(TrackedKeyword.is_active == True)
        .scalar()
    ) or 0

    return {
        "users": results,
        "total_users": len(results),
        "total_tracked_keywords": total_keywords,
        "formula": "Visibility Score = (A×3) + (B×1) + (C×5) + (D×5)",
        "data_sources": [
            "Rank Tracker (DataForSEO/GSC) → A, B, C",
            "AI Visibility Monitor → D",
        ],
        "calculated_at": datetime.now(timezone.utc).isoformat(),
    }
