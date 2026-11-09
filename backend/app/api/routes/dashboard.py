from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.database import get_db
from app.models.schemas import Page, Issue
from app.models.auth import User
from app.middleware.auth_middleware import get_current_active_user, assert_workspace_access, require_admin
import uuid

router = APIRouter()


from app.core.tenant import accessible_workspace_ids

def _scope_to_account(query, ws_column, user, db):
    """Tổng hợp "tất cả workspace" = tất cả workspace CỦA KHÁCH người gọi (superadmin: mọi khách)."""
    allowed = accessible_workspace_ids(user, db)
    if allowed is None:
        return query
    return query.filter(ws_column.in_(allowed or [-1]))


def _guard_cross_workspace(workspace_id: int, user: User) -> None:
    """
    workspace_id <= 0 = aggregate across ALL workspaces (Master Dashboard).
    Chỉ admin/superadmin được xem dữ liệu tổng hợp đa tenant.
    """
    if workspace_id <= 0 and user.role not in ("admin", "superadmin"):
        raise HTTPException(
            status_code=403,
            detail="Chỉ admin được xem dữ liệu tổng hợp tất cả workspace. "
                   "Vui lòng chỉ định workspace_id cụ thể.",
        )

@router.get("/{project_id}/dashboard")
def get_dashboard_stats(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    Legacy project dashboard — ADMIN ONLY (stopgap gate).

    This reads the pre-multi-tenant `Project`/`Page`/`Issue` models
    (app/models/schemas.py), which have no `workspace_id` and no owner column,
    so there is no way to check that the caller owns `project_id` — every other
    endpoint in this app scopes by workspace via `assert_workspace_access`, and
    that is simply not expressible against this schema without a migration.

    Until then it is gated behind `require_admin` (same treatment as the other
    diagnostic/legacy endpoints in health.py) rather than being readable by any
    authenticated user or API-key holder: the router-level `dependencies=_auth`
    in main.py only proves *some* valid credential exists, not ownership.

    No live caller depends on this: `getDashboard()` in frontend/src/services/
    api.ts is the only wrapper and it has zero callers. Removing the route (and
    the orphaned models) is the cleaner long-term fix once someone confirms
    nothing internal reads them.
    """
    # 1. Lấy tổng số trang và Điểm SEO trung bình
    page_stats = db.query(
        func.count(Page.id).label("total_pages"),
        func.avg(Page.seo_score).label("avg_score")
    ).filter(Page.project_id == project_id).first()

    # 2. Thống kê lỗi theo mức độ (Nghiêm trọng, Cảnh báo, Thông tin)
    issues_summary = db.query(
        Issue.severity, 
        func.count(Issue.id).label("count")
    ).join(Page).filter(Page.project_id == project_id).group_by(Issue.severity).all()

    # Chuyển đổi list tuple thành dictionary dễ đọc
    severity_counts = {item.severity: item.count for item in issues_summary}

    # 3. Lấy Top 5 lỗi phổ biến nhất
    top_issues = db.query(
        Issue.issue_type,
        func.count(Issue.id).label("impact_count")
    ).join(Page).filter(Page.project_id == project_id).group_by(Issue.issue_type).order_by(func.count(Issue.id).desc()).limit(5).all()

    return {
        "status": "success",
        "data": {
            "overview": {
                "total_pages": page_stats.total_pages or 0,
                "average_score": round(page_stats.avg_score or 0),
                "total_issues": sum(severity_counts.values())
            },
            "issues_breakdown": {
                "critical": severity_counts.get("CRITICAL", 0),
                "warning": severity_counts.get("WARNING", 0),
                "info": severity_counts.get("INFO", 0)
            },
            "top_issues": [{"type": i.issue_type, "count": i.impact_count} for i in top_issues]
        }
    }


@router.get("/content-stats")
def get_content_stats(
    workspace_id: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Content Engine article statistics for Master Dashboard.
    workspace_id=0 → all workspaces (admin only).
    Returns total_articles by status, this_month stats, upcoming_7_days,
    publish_streak, avg_eeat_score.
    """
    from datetime import datetime, timezone, timedelta
    from collections import defaultdict

    from app.models.article import Article
    from app.models.workspace import Workspace

    _guard_cross_workspace(workspace_id, current_user)
    if workspace_id > 0:
        assert_workspace_access(workspace_id, current_user)

    try:
        # Base query
        q = db.query(Article).filter(Article.status != "deleted")
        if workspace_id > 0:
            q = q.filter(Article.workspace_id == workspace_id)
        else:
            q = _scope_to_account(q, Article.workspace_id, current_user, db)

        all_articles = q.all()

        # ── Total by status ──
        status_counts = defaultdict(int)
        for a in all_articles:
            status_counts[a.status] += 1

        total_articles = {
            "draft": status_counts.get("draft", 0),
            "scheduled": status_counts.get("scheduled", 0),
            "published": status_counts.get("published", 0),
            "failed": status_counts.get("failed", 0),
        }

        # ── This month ──
        now = datetime.now(timezone.utc)
        month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        this_month = {
            "published": 0,
            "scheduled": 0,
            "target": 20,
        }
        for a in all_articles:
            if a.status == "published" and a.published_at and a.published_at >= month_start:
                this_month["published"] += 1
            if a.status == "scheduled" and a.scheduled_at and a.scheduled_at >= month_start:
                this_month["scheduled"] += 1

        # ── Upcoming 7 days ──
        end_7d = now + timedelta(days=7)
        upcoming_articles = [
            a for a in all_articles
            if a.status in ("scheduled", "publishing")
            and a.scheduled_at and now <= a.scheduled_at <= end_7d
        ]
        upcoming_articles.sort(key=lambda a: a.scheduled_at)

        # Fetch workspace names
        ws_map = {}
        ws_ids = set(a.workspace_id for a in upcoming_articles)
        if ws_ids:
            wss = db.query(Workspace).filter(Workspace.id.in_(ws_ids)).all()
            ws_map = {w.id: w.name for w in wss}

        # Group by date
        upcoming_by_date: dict = defaultdict(list)
        for a in upcoming_articles:
            date_key = a.scheduled_at.strftime("%Y-%m-%d")
            upcoming_by_date[date_key].append({
                "id": a.id,
                "title": a.title,
                "site_name": ws_map.get(a.workspace_id, f"Site {a.workspace_id}"),
                "scheduled_at": a.scheduled_at.strftime("%H:%M"),
                "status": a.status,
                "eeat_score": a.eeat_score or 0,
                "word_count": a.word_count or 0,
                "primary_keyword": a.primary_keyword,
            })

        upcoming_7_days = [
            {"date": d, "articles": articles}
            for d, articles in sorted(upcoming_by_date.items())
        ]

        # ── Publish streak ──
        published_dates = sorted(set(
            a.published_at.date()
            for a in all_articles
            if a.status == "published" and a.published_at
        ), reverse=True)

        streak = 0
        check_date = now.date()
        for pd in published_dates:
            if pd == check_date or pd == check_date - timedelta(days=1):
                streak += 1
                check_date = pd - timedelta(days=1)
            else:
                break

        # ── Avg E-E-A-T ──
        eeat_scores = [a.eeat_score for a in all_articles if a.eeat_score and a.eeat_score > 0]
        avg_eeat = round(sum(eeat_scores) / len(eeat_scores), 1) if eeat_scores else 0

        return {
            "success": True,
            "content_stats": {
                "total_articles": total_articles,
                "this_month": this_month,
                "upcoming_7_days": upcoming_7_days,
                "publish_streak": streak,
                "avg_eeat_score": avg_eeat,
                "upcoming_count": len(upcoming_articles),
            },
        }

    except Exception as e:
        import logging
        logging.getLogger(__name__).error("Content stats error: %s", e, exc_info=True)
        return {
            "success": False,
            "content_stats": {
                "total_articles": {"draft": 0, "scheduled": 0, "published": 0, "failed": 0},
                "this_month": {"published": 0, "scheduled": 0, "target": 20},
                "upcoming_7_days": [],
                "publish_streak": 0,
                "avg_eeat_score": 0,
                "upcoming_count": 0,
            },
        }

@router.get("/performance")
async def get_performance(
    workspace_id: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Get real GSC and GA4 data for the dashboard.
    workspace_id=0 → aggregate all sites (admin only).
    """
    from app.services.gsc_command_center_service import GSCDataService, GSCUnifiedDashboardService
    from app.services.ga4_service import GA4Service

    _guard_cross_workspace(workspace_id, current_user)
    if workspace_id > 0:
        assert_workspace_access(workspace_id, current_user)

    gsc_data = {}
    ga4_data = {}

    if workspace_id > 0:
        # 1. Lấy GSC data
        gsc_result = await GSCDataService.get_performance_snapshot_live(workspace_id, db)
        if "error" not in gsc_result:
            gsc_data = gsc_result
            
        # 2. Lấy GA4 data
        ga4_service = GA4Service()
        ga4_result = await ga4_service.get_overview(workspace_id)
        if ga4_result.get("success"):
            ga4_data = ga4_result
    else:
        # Lấy aggregrate tất cả sites cho Master Dashboard
        snapshots = await GSCUnifiedDashboardService.get_all_sites_snapshot(
            db, accessible_workspace_ids(current_user, db))
        if snapshots:
            total_clicks = sum(s.total_clicks for s in snapshots)
            total_impressions = sum(s.total_impressions for s in snapshots)
            avg_ctr = sum((s.avg_ctr or 0) for s in snapshots) / len(snapshots)
            avg_pos = sum((s.avg_position or 0) for s in snapshots) / len(snapshots)
            
            gsc_data = {
                "total_clicks": total_clicks,
                "total_impressions": total_impressions,
                "avg_ctr": round(avg_ctr, 2),
                "avg_position": round(avg_pos, 1)
            }
            
    return {
        "success": True,
        "performance": {
            "gsc": gsc_data,
            "ga4": ga4_data,
        }
    }

@router.get("/article-performance/{article_id}")
async def get_article_performance_dashboard(
    article_id: str,
    days: int = 30,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Get GSC performance for a specific published article."""
    from app.models.article import Article
    from app.models.workspace import Workspace
    from app.integrations.gsc_client import get_article_performance

    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        return {"success": False, "error": "Article không tồn tại"}

    assert_workspace_access(article.workspace_id, current_user)

    if not article.wp_post_url:
        return {"success": False, "error": "Bài viết chưa được publish hoặc chưa có URL"}
        
    workspace = db.query(Workspace).filter(Workspace.id == article.workspace_id).first()
    site_url = workspace.site_url if workspace else None
    if not site_url:
        return {"success": False, "error": "Workspace không hợp lệ hoặc thiếu URL"}
        
    data = await get_article_performance(
        site_url=site_url, 
        article_url=article.wp_post_url, 
        days=days, 
        workspace_id=article.workspace_id
    )
    if "error" in data:
         return {"success": False, "error": data["error"]}
         
    return {"success": True, "data": data}
