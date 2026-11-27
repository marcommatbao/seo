"""
GenSeo AI — Report API Routes
================================
PDF report generation endpoints.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.middleware.auth_middleware import require_workspace_access

logger = logging.getLogger(__name__)

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


_DATE_RANGE_DAYS = {"last_7_days": 7, "last_30_days": 30, "last_90_days": 90}


def _build_keyword_report_data(db: Session, workspace_id: int, date_range: str) -> dict:
    """Assemble report_data for generate_seo_report from real workspace data
    (keyword snapshots, latest audit session/issues, latest CWV history) —
    the shape generate_seo_report actually reads from."""
    from datetime import timedelta
    from sqlalchemy import func, desc
    from app.models.workspace import Workspace
    from app.models.gsc_command_center import KeywordSnapshot
    from app.models.seo_audit import AuditSession, AuditIssue, CWVHistory

    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not workspace:
        raise ValueError(f"Workspace {workspace_id} not found")

    days = _DATE_RANGE_DAYS.get(date_range, 30)
    since = datetime.now() - timedelta(days=days)

    snapshots = (
        db.query(KeywordSnapshot)
        .filter(KeywordSnapshot.workspace_id == workspace_id, KeywordSnapshot.snapshot_date >= since)
        .order_by(KeywordSnapshot.clicks.desc())
        .limit(15)
        .all()
    )
    total_clicks = sum(s.clicks or 0 for s in snapshots) if snapshots else None
    total_impressions = sum(s.impressions or 0 for s in snapshots) if snapshots else None
    avg_position = round(sum(s.position or 0 for s in snapshots) / len(snapshots), 1) if snapshots else None
    top_keywords = [
        {"keyword": s.keyword, "position": s.position or 0, "clicks": s.clicks or 0,
         "impressions": s.impressions or 0, "ctr": (s.ctr or 0) * 100 if (s.ctr or 0) <= 1 else (s.ctr or 0)}
        for s in snapshots
    ]

    session = (
        db.query(AuditSession)
        .filter(AuditSession.workspace_id == workspace_id, AuditSession.status == "completed")
        .order_by(desc(AuditSession.completed_at))
        .first()
    )

    top_issues = []
    issues_found = 0
    if session:
        rows = (
            db.query(AuditIssue.title, AuditIssue.severity, AuditIssue.category, func.count(AuditIssue.id).label("cnt"))
            .filter(AuditIssue.session_id == session.id, AuditIssue.is_fixed == False)  # noqa: E712
            .group_by(AuditIssue.title, AuditIssue.severity, AuditIssue.category)
            .order_by(desc("cnt"))
            .limit(15)
            .all()
        )
        top_issues = [{"title": r.title, "severity": r.severity, "category": r.category, "count": r.cnt} for r in rows]
        issues_found = (session.critical_count or 0) + (session.high_count or 0) + (session.medium_count or 0) + (session.low_count or 0)

    cwv = None
    cwv_row = (
        db.query(CWVHistory)
        .filter(CWVHistory.url == workspace.site_url, CWVHistory.strategy == "mobile")
        .order_by(desc(CWVHistory.created_at))
        .first()
    )
    if cwv_row and cwv_row.metrics:
        m = cwv_row.metrics
        cwv = {
            "score": cwv_row.score,
            "LCP": (m.get("LCP") or {}).get("value"),
            "FCP": (m.get("FCP") or {}).get("value"),
            "CLS": (m.get("CLS") or {}).get("value"),
            "TBT": (m.get("TBT") or {}).get("value"),
        }

    return {
        "title": f"{workspace.name} — Keyword Performance Report",
        "site_url": workspace.site_url,
        "period": date_range.replace("_", " ").title(),
        "summary": {
            "overall_score": session.overall_score if session else None,
            "pages_crawled": session.pages_crawled if session else None,
            "issues_found": issues_found if session else None,
            "issues_fixed": None,  # chưa có nguồn đo số lỗi đã sửa
            "keywords_tracked": len(snapshots) if snapshots else None,
            "avg_position": avg_position,
            "total_clicks": total_clicks,
            "total_impressions": total_impressions,
        },
        "top_keywords": top_keywords,
        "top_issues": top_issues,
        "cwv": cwv,
        "recommendations": [],
        "data_sources": _sources(days, snapshots, session, cwv_row),
    }


def _sources(days: int, snapshots, session, cwv_row) -> list[str]:
    out = []
    out.append(f"Từ khoá: Google Search Console (dữ liệu đã lưu), {days} ngày gần nhất"
               if snapshots else "Từ khoá: chưa có dữ liệu Search Console trong khoảng thời gian này")
    if session:
        done = session.completed_at.strftime("%d/%m/%Y") if getattr(session, "completed_at", None) else "không rõ ngày"
        out.append(f"Lỗi kỹ thuật: lượt SEO Audit hoàn thành gần nhất ({done})")
    else:
        out.append("Lỗi kỹ thuật: chưa có lượt SEO Audit hoàn thành")
    if cwv_row:
        when = cwv_row.created_at.strftime("%d/%m/%Y") if getattr(cwv_row, "created_at", None) else "không rõ ngày"
        out.append(f"Core Web Vitals: PageSpeed Insights, mobile ({when})")
    else:
        out.append("Core Web Vitals: chưa có lượt đo")
    return out


@router.get("/keyword-pdf/{workspace_id}")
async def generate_keyword_pdf(
    workspace_id: int = Depends(require_workspace_access),
    type: str = "internal",
    date_range: str = "last_30_days",
    client_logo_url: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Generate keyword analysis PDF report.

    Query params:
      - type: "internal" (GenSeo branding) or "client" (client logo)
      - date_range: "last_7_days", "last_30_days", "last_90_days"
      - client_logo_url: URL of client logo (for client reports)

    Returns: PDF file download
    """
    try:
        from app.services.report_generator import generate_seo_report

        report_data = _build_keyword_report_data(db, workspace_id, date_range)
        brand = {"company_name": "GenSeo AI"} if type == "internal" else {"client_logo_url": client_logo_url}
        pdf_bytes = generate_seo_report(report_data, brand)

        filename = f"keyword-report-{datetime.now().strftime('%Y%m%d')}.pdf"

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(len(pdf_bytes)),
            },
        )

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("PDF report generation failed: %s", e, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Tạo báo cáo PDF thất bại: {str(e)}",
        )


def _workspace_brand(db: Session, workspace_id: int, prepared_by: Optional[str], client_name: Optional[str]) -> dict:
    """Branding from the workspace's own WhiteLabelConfig. logo_url is NOT fetched
    (would let a stored URL make the server request arbitrary hosts)."""
    from app.models.client_portal import WhiteLabelConfig
    cfg = db.query(WhiteLabelConfig).filter(WhiteLabelConfig.workspace_id == workspace_id).first()
    brand = {"company_name": "GenSeo AI", "prepared_by": "SEO Team"}
    if cfg:
        brand["company_name"] = (cfg.brand_name or "GenSeo AI")[:200]
        if cfg.primary_color:
            brand["primary_color"] = cfg.primary_color  # validated in hex_to_color
    if prepared_by:
        brand["prepared_by"] = prepared_by[:200]
    if client_name:
        brand["client_name"] = client_name[:200]
    return brand


@router.post("/white-label/{workspace_id}")
async def generate_workspace_white_label_report(
    workspace_id: int = Depends(require_workspace_access),
    date_range: str = "last_30_days",
    prepared_by: Optional[str] = None,
    client_name: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """White-label PDF built SERVER-SIDE from the workspace's stored data.

    Số liệu lấy từ dữ liệu đã đo của chính workspace (Search Console đã lưu, lượt
    SEO Audit gần nhất, PageSpeed); người gọi chỉ chọn khoảng thời gian và tên
    hiển thị — không gửi số liệu. Mục chưa có dữ liệu ghi "Chưa có dữ liệu".
    """
    if date_range not in _DATE_RANGE_DAYS:
        raise HTTPException(status_code=422, detail="date_range không hợp lệ")
    try:
        from app.services.report_generator import generate_seo_report
        report_data = _build_keyword_report_data(db, workspace_id, date_range)
        report_data["title"] = report_data["title"].replace("Keyword Performance Report", "Báo cáo SEO")
        pdf_bytes = generate_seo_report(report_data, _workspace_brand(db, workspace_id, prepared_by, client_name))
    except ValueError:
        raise HTTPException(status_code=404, detail="Không tìm thấy workspace")
    except Exception as e:
        logger.error("Workspace white-label report failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Tạo báo cáo PDF thất bại")
    filename = f"bao-cao-seo-ws{workspace_id}-{datetime.now().strftime('%Y%m%d')}.pdf"
    return Response(
        content=pdf_bytes, media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"',
                 "Content-Length": str(len(pdf_bytes))},
    )


@router.post("/white-label")
async def generate_white_label_report(body: dict):
    """
    DEPRECATED — dùng POST /white-label/{workspace_id}. Endpoint này nhận số liệu
    từ người gọi nên PDF luôn ghi rõ "Số liệu do người dùng nhập — chưa đối chiếu nguồn".

    Generate white-label SEO PDF report.
    
    Body:
    {
        "report_data": {
            "title": "...",
            "site_url": "...",
            "period": "...",
            "summary": {...},
            "top_keywords": [...],
            "top_issues": [...],
            "cwv": {...},
            "recommendations": [...]
        },
        "brand": {
            "company_name": "...",
            "primary_color": "#7c3aed",
            "prepared_by": "...",
            "client_name": "..."
        }
    }
    """
    try:
        from app.services.report_generator import generate_seo_report

        report_data = dict(body.get("report_data", {}) or {})
        brand = body.get("brand", {})
        report_data["disclaimer"] = "Số liệu do người dùng nhập — chưa đối chiếu nguồn."

        pdf_bytes = generate_seo_report(report_data, brand)

        site_clean = (report_data.get("site_url", "site")
                      .replace("https://", "").replace("http://", "")
                      .replace("/", "_")[:30])
        filename = f"seo-report-{site_clean}-{datetime.now().strftime('%Y%m%d')}.pdf"

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(len(pdf_bytes)),
            },
        )

    except Exception as e:
        logger.error("White-label report failed: %s", e, exc_info=True)
        raise HTTPException(500, "PDF generation failed")
