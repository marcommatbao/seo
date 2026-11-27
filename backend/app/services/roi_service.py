"""
GenSeo AI — ROI Intelligence Service  ★  Module 9 v6.0
========================================================
Google Analytics 4 Data API integration.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.roi import TrafficSnapshot, ContentROI, ClusterROI
from app.models.conversion_config import ConversionConfig
from app.models.workspace import Workspace

logger = logging.getLogger(__name__)


def _get_ga4_client(workspace: Workspace):
    """Create GA4 Analytics Data API client.

    The implementation now lives in `ga4_service.get_ga4_client()` — the same
    function the dedicated GA4 tab uses — so the workspace-JSON → shared
    service-account fallback can't drift between the two modules again.
    Behaviour (resolution order, return shape, ValueError messages) unchanged.
    """
    from app.services.ga4_service import get_ga4_client

    return get_ga4_client(workspace)


async def fetch_traffic_overview(db: Session, workspace_id: int, period: str = None) -> dict:
    """Fetch organic traffic overview from GA4.
    period can be: '7d', '30d', '90d', 'YYYY-MM', or None (defaults to 30d).
    """
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws or not ws.ga4_property_id:
        return _mock_traffic(workspace_id, period)

    try:
        client, property_id = _get_ga4_client(ws)
        from google.analytics.data_v1beta.types import (
            RunReportRequest, DateRange, Metric, Dimension, FilterExpression,
            Filter,
        )

        # Only count real conversion events (matbao.net):
        REAL_CONVERSION_EVENTS = [
            "purchase",               # Mua hàng ← #1
            "thank_page",             # Sau thanh toán
            "add_payment_info",       # Nhập thẻ
            "click_nhan_qua_sale_ai", # Nhận khuyến mãi
            "add_to_cart",            # Thêm giỏ hàng
        ]

        # Parse period into GA4 start_date / end_date
        if period in ("7d", "7"):
            start_date, end_date = "7daysAgo", "today"
            cache_key = "7d"
        elif period in ("90d", "90"):
            start_date, end_date = "90daysAgo", "today"
            cache_key = "90d"
        elif period and "-" in period:
            # YYYY-MM format
            year, month = period.split("-")
            start_date = f"{year}-{month}-01"
            # Last day of month
            import calendar
            last_day = calendar.monthrange(int(year), int(month))[1]
            end_date = f"{year}-{month}-{last_day}"
            cache_key = period
        else:
            # Default: 30d
            start_date, end_date = "30daysAgo", "today"
            cache_key = "30d"

        request = RunReportRequest(
            property=f"properties/{property_id}",
            date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
            metrics=[
                Metric(name="sessions"), Metric(name="totalUsers"),
                Metric(name="screenPageViews"), Metric(name="averageSessionDuration"),
                Metric(name="bounceRate"), Metric(name="conversions"),
                Metric(name="totalRevenue"),
            ],
            dimension_filter=FilterExpression(
                filter=Filter(
                    field_name="sessionDefaultChannelGroup",
                    string_filter=Filter.StringFilter(value="Organic Search"),
                ),
            ),
        )

        response = client.run_report(request)
        row = response.rows[0] if response.rows else None

        # --- Second call: count ONLY real conversion events ---
        real_conv_count = 0
        try:
            real_conv_request = RunReportRequest(
                property=f"properties/{property_id}",
                date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
                dimensions=[Dimension(name="eventName")],
                metrics=[Metric(name="eventCount")],
                dimension_filter=FilterExpression(
                    filter=Filter(
                        field_name="eventName",
                        in_list_filter=Filter.InListFilter(values=REAL_CONVERSION_EVENTS),
                    )
                ),
            )
            real_conv_response = client.run_report(real_conv_request)
            for r in real_conv_response.rows:
                real_conv_count += int(float(r.metric_values[0].value))
        except Exception as ec:
            logger.warning(f"Real conversion count fallback: {ec}")

        if row:
            values = [v.value for v in row.metric_values]
            ga4_sessions = int(float(values[0]))
            ga4_conversions_raw = int(float(values[5]))  # GA4 marked conversions (may include page_view)

            # Use real_conv_count if we got it, otherwise fall back to GA4
            final_conversions = real_conv_count if real_conv_count > 0 else ga4_conversions_raw
            conv_rate = round((final_conversions / max(ga4_sessions, 1)) * 100, 2)

            snapshot = _save_snapshot(db, workspace_id, cache_key, {
                "sessions": ga4_sessions, "users": int(float(values[1])),
                "pageviews": int(float(values[2])),
                "avg_session_duration": float(values[3]),
                "bounce_rate": round(float(values[4]) * 100, 2),
                "conversions": final_conversions,
                "revenue": float(values[6]),
                "conv_rate": conv_rate,
            })
            return snapshot

    except Exception as e:
        logger.error(f"GA4 fetch error: {e}")

    return _mock_traffic(workspace_id, period)


async def fetch_traffic_daily_series(db: Session, workspace_id: int, days: int = 7) -> dict:
    """Real per-day breakdown of the same metrics as fetch_traffic_overview —
    used to render actual GA4 trend sparklines instead of Math.random(). Empty
    lists if GA4 isn't connected or the call fails; caller renders a flat/empty
    sparkline rather than fabricating one."""
    empty = {
        "dates": [], "sessions": [], "users": [], "pageviews": [],
        "avg_session_duration": [], "bounce_rate": [], "conversions": [], "revenue": [],
    }
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws or not ws.ga4_property_id:
        return empty

    try:
        client, property_id = _get_ga4_client(ws)
        from google.analytics.data_v1beta.types import (
            RunReportRequest, DateRange, Metric, Dimension, FilterExpression, Filter,
        )

        request = RunReportRequest(
            property=f"properties/{property_id}",
            date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
            dimensions=[Dimension(name="date")],
            metrics=[
                Metric(name="sessions"), Metric(name="totalUsers"),
                Metric(name="screenPageViews"), Metric(name="averageSessionDuration"),
                Metric(name="bounceRate"), Metric(name="conversions"),
                Metric(name="totalRevenue"),
            ],
            dimension_filter=FilterExpression(
                filter=Filter(
                    field_name="sessionDefaultChannelGroup",
                    string_filter=Filter.StringFilter(value="Organic Search"),
                ),
            ),
        )
        response = client.run_report(request)

        rows = []
        for r in response.rows:
            date_str = r.dimension_values[0].value  # YYYYMMDD, sortable as-is
            values = [float(mv.value) for mv in r.metric_values]
            rows.append((date_str, values))
        rows.sort(key=lambda x: x[0])

        return {
            "dates": [d for d, _ in rows],
            "sessions": [int(v[0]) for _, v in rows],
            "users": [int(v[1]) for _, v in rows],
            "pageviews": [int(v[2]) for _, v in rows],
            "avg_session_duration": [round(v[3], 1) for _, v in rows],
            "bounce_rate": [round(v[4] * 100, 2) for _, v in rows],
            "conversions": [int(v[5]) for _, v in rows],
            "revenue": [round(v[6], 2) for _, v in rows],
        }
    except Exception as e:
        logger.error(f"GA4 daily series fetch error: {e}")
        return empty


def _save_snapshot(db: Session, workspace_id: int, period: str, data: dict) -> dict:
    """Save traffic snapshot to DB."""
    existing = db.query(TrafficSnapshot).filter(
        TrafficSnapshot.workspace_id == workspace_id, TrafficSnapshot.period == period
    ).first()

    if not existing:
        existing = TrafficSnapshot(workspace_id=workspace_id, period=period)
        db.add(existing)

    existing.sessions = data.get("sessions", 0)
    existing.users = data.get("users", 0)
    existing.pageviews = data.get("pageviews", 0)
    existing.avg_session_duration = data.get("avg_session_duration", 0)
    existing.bounce_rate = data.get("bounce_rate", 0)
    existing.total_conversions = data.get("conversions", 0)
    existing.total_revenue = data.get("revenue", 0)
    existing.captured_at = datetime.now(timezone.utc)

    db.commit()

    sessions = existing.sessions or 0
    users = existing.users or 0
    conversions = existing.total_conversions or 0
    pageviews = existing.pageviews or 0
    # Use pre-computed conv_rate if provided (from real-events GA4 filter)
    if "conv_rate" in data and data["conv_rate"] is not None:
        conversion_rate = min(data["conv_rate"], 100)
        conv_source = "filtered_events"
    else:
        conversion_rate = min(round((conversions / max(sessions, 1)) * 100, 2), 100)
        conv_source = "ga4_marked"
    pages_per_session = round(pageviews / max(sessions, 1), 1)
    actual_revenue = existing.total_revenue or 0

    # Calculate estimated revenue from ConversionConfig if actual is 0
    estimated_revenue = actual_revenue if actual_revenue > 0 else None
    revenue_note = ""
    config_set = False
    if conversions > 0:
        config = db.query(ConversionConfig).filter(
            ConversionConfig.workspace_id == workspace_id
        ).first()
        if config:
            config_set = True
            if actual_revenue == 0:
                estimated_revenue = round(conversions * config.value_per_lead * config.close_rate)
                revenue_note = f"Ước tính từ {conversions} conv × {int(config.value_per_lead):,}đ/conv × {int(config.close_rate * 100)}%"

    return {
        "workspace_id": workspace_id, "period": period,
        "sessions": sessions, "users": users,
        "pageviews": pageviews,
        "avg_session_duration": existing.avg_session_duration,
        "bounce_rate": round(existing.bounce_rate or 0, 2),
        "total_conversions": conversions,
        "conversion_rate": conversion_rate,
        "conv_source": conv_source,
        "pages_per_session": pages_per_session,
        "total_revenue": estimated_revenue,
        "revenue_is_estimated": actual_revenue == 0 and estimated_revenue > 0,
        "revenue_note": revenue_note,
        "config_set": config_set,
    }


def _mock_traffic(workspace_id: int, period: str = None) -> dict:
    """No GA4 data is available: return unknown fields, never fake zero metrics."""
    unknown = None
    return {
        "workspace_id": workspace_id, "period": period,
        "sessions": unknown, "users": unknown, "pageviews": unknown,
        "avg_session_duration": unknown, "bounce_rate": unknown,
        "sessions_mom_pct": unknown, "users_mom_pct": unknown,
        "total_conversions": unknown, "conversion_rate": unknown,
        "pages_per_session": unknown, "total_revenue": unknown,
        "revenue_mom_pct": unknown, "config_set": False,
        "note": "Chưa có dữ liệu GA4 — hãy kết nối GA4 trong Workspace Settings",
    }

async def get_content_roi(db: Session, workspace_id: int) -> list[dict]:
    """Get per-article ROI data by mapping articles → GA4 landing pages."""
    from app.models.article import Article
    from urllib.parse import urlparse

    # 1. Get published articles
    articles = (
        db.query(Article)
        .filter(Article.workspace_id == workspace_id)
        .filter(Article.status.in_(["published", "publishing"]))
        .order_by(Article.published_at.desc())
        .all()
    )

    if not articles:
        return []

    # 2. Get GA4 landing page data (top 200 pages)
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    ga4_pages = {}
    if ws and ws.ga4_property_id and ws.ga4_credentials_json:
        try:
            from app.services.ga4_service import ga4_service
            result = await ga4_service.get_top_pages(workspace_id, "30daysAgo", "today", 200)
            if result.get("success"):
                for p in result.get("pages", []):
                    ga4_pages[p["page"]] = p
        except Exception as e:
            logger.warning(f"GA4 landing pages fallback: {e}")

    # 3. Map articles → GA4 data → ROI score
    now = datetime.now(timezone.utc)
    content_roi = []

    for article in articles:
        # Extract URL path from wp_post_url
        url_path = ""
        if article.wp_post_url:
            parsed = urlparse(article.wp_post_url)
            url_path = parsed.path.rstrip("/")

        # Match GA4 data (try exact match, then partial)
        ga = ga4_pages.get(url_path, {})
        if not ga and url_path:
            for gp, gd in ga4_pages.items():
                if url_path.endswith(gp.rstrip("/")) or gp.rstrip("/").endswith(url_path.split("/")[-1]):
                    ga = gd
                    break

        sessions = ga.get("sessions", 0)
        conversions = ga.get("conversions", 0)
        revenue = ga.get("revenue", 0)
        bounce_rate = ga.get("bounce_rate", 0)
        avg_duration = ga.get("avg_duration", 0)
        conv_rate = round(min((conversions / max(sessions, 1)) * 100, 100), 2)

        # Calculate days since published
        pub_date = article.published_at or article.created_at
        days_live = (now - pub_date).days if pub_date else 0

        # SEO score from article
        seo_score = 0
        if article.eeat_score or article.readability_score:
            seo_score = round(
                (article.eeat_score or 0) * 0.4 +
                (article.readability_score or 0) * 0.3 +
                (article.originality_score or 0) * 0.3
            )

        # ROI score calculation (0-100)
        # clicks_score (sessions contribute 30%)
        clicks_score = min(sessions / 10, 30)  # max 30 points at 300 sessions
        # conv_score (conversion rate contributes 40%)
        conv_score = min(conv_rate * 4, 40)  # max 40 points at 10% conv rate
        # quality_score (seo+bounce contribute 30%)
        quality_score = min((seo_score / 100 * 15) + ((100 - bounce_rate) / 100 * 15), 30)
        roi_score = round(min(clicks_score + conv_score + quality_score, 100))

        # ROI label
        if roi_score >= 90:
            roi_label = "top_performer"
        elif roi_score >= 70:
            roi_label = "good"
        elif roi_score >= 50:
            roi_label = "average"
        else:
            roi_label = "underperforming"

        content_roi.append({
            "article_id": article.id,
            "title": article.title,
            "url": article.wp_post_url or "",
            "url_path": url_path,
            "published_at": pub_date.isoformat() if pub_date else None,
            "days_live": days_live,
            "word_count": article.word_count or 0,
            "primary_keyword": article.primary_keyword or "",
            # GA4 metrics
            "sessions": sessions,
            "conversions": conversions,
            "revenue": revenue,
            "bounce_rate": bounce_rate,
            "avg_duration": avg_duration,
            "conv_rate": conv_rate,
            "revenue_per_session": round(revenue / max(sessions, 1), 2),
            # SEO metrics
            "seo_score": seo_score,
            "eeat_score": article.eeat_score or 0,
            "readability_score": article.readability_score or 0,
            # ROI
            "roi_score": roi_score,
            "roi_label": roi_label,
        })

    # Sort by ROI score descending
    content_roi.sort(key=lambda x: x["roi_score"], reverse=True)
    return content_roi


async def get_cluster_roi(db: Session, workspace_id: int, period: str = None) -> list[dict]:
    """Get per-cluster ROI aggregation."""
    entries = (
        db.query(ClusterROI)
        .filter(ClusterROI.workspace_id == workspace_id)
        .order_by(ClusterROI.total_revenue.desc())
        .all()
    )
    return [{
        "cluster_name": e.cluster_name, "total_sessions": e.total_sessions,
        "total_conversions": e.total_conversions, "conversion_rate": e.conversion_rate,
        "total_revenue": e.total_revenue, "article_count": e.article_count,
    } for e in entries]


async def get_conversion_funnel(db: Session, workspace_id: int, period: str = None) -> dict:
    """Build conversion funnel data."""
    snapshot = db.query(TrafficSnapshot).filter(
        TrafficSnapshot.workspace_id == workspace_id
    ).order_by(TrafficSnapshot.captured_at.desc()).first()

    if not snapshot:
        return {"workspace_id": workspace_id, "note": "Chưa có dữ liệu"}

    engaged = int(snapshot.sessions * (1 - snapshot.bounce_rate / 100))
    return {
        "workspace_id": workspace_id,
        "period": snapshot.period,
        "organic_sessions": snapshot.sessions,
        "engaged_sessions": engaged,
        "engaged_rate": round((engaged / max(snapshot.sessions, 1)) * 100, 1),
        "conversion_events": snapshot.total_conversions,
        "conversion_rate": snapshot.conversion_rate,
        "estimated_revenue": snapshot.total_revenue,
    }


async def generate_monthly_report(db: Session, workspace_id: int, period: str = None) -> dict:
    """AI-generate monthly SEO performance report."""
    from app.core.gemini import get_gemini_model
    model = get_gemini_model(json_mode=True)

    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    site_name = ws.name if ws else "Unknown"
    traffic_data = await fetch_traffic_overview(db, workspace_id, period)

    prompt = f"""Tạo báo cáo SEO tháng cho site "{site_name}".
Data: {json.dumps(traffic_data, ensure_ascii=False)}

Output JSON:
{{"executive_summary": "...", "top_wins": ["win1","win2","win3"],
  "improvements_needed": ["item1","item2","item3"],
  "next_month_plan": ["plan1","plan2","plan3"]}}"""

    response = model.generate_content(prompt)
    text = response.text.strip()
    if text.startswith("```"):
        text = text.split("```")[1].replace("json", "", 1).strip()

    try:
        report = json.loads(text)
    except Exception:
        report = {"executive_summary": text, "top_wins": [], "improvements_needed": [],
                  "next_month_plan": []}

    report["workspace_id"] = workspace_id
    report["period"] = period or "current"
    return report


# ── Revenue Calculation ──────────────────────────────────────────────

def format_vnd(n: float) -> str:
    """Format number as Vietnamese currency string."""
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}B \u0111"
    elif n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M \u0111"
    elif n >= 1_000:
        return f"{n / 1_000:.0f}K \u0111"
    return f"{int(n)} \u0111"


async def calculate_estimated_revenue(
    db: Session, workspace_id: int, period: str = "30d"
) -> dict:
    """Calculate estimated revenue from ConversionConfig + traffic data."""
    # Get or create default config
    config = db.query(ConversionConfig).filter(
        ConversionConfig.workspace_id == workspace_id
    ).first()

    value_per_lead = config.value_per_lead if config else 500_000
    value_per_sale = config.value_per_sale if config else 2_000_000
    value_per_signup = config.value_per_signup if config else 200_000
    close_rate = config.close_rate if config else 0.3

    # Get traffic data for conversions count
    snapshot = db.query(TrafficSnapshot).filter(
        TrafficSnapshot.workspace_id == workspace_id
    ).order_by(TrafficSnapshot.captured_at.desc()).first()

    total_conversions = snapshot.total_conversions if snapshot else 0
    actual_revenue = snapshot.total_revenue if snapshot else 0

    # If actual revenue from GA4, use it
    if actual_revenue > 0:
        return {
            "estimated_revenue": actual_revenue,
            "formatted": format_vnd(actual_revenue),
            "source": "ga4",
            "breakdown": {
                "conversions": total_conversions,
                "actual_revenue": actual_revenue,
            },
            "config_set": config is not None,
        }

    # Estimate: all conversions treated as leads by default
    estimated = total_conversions * value_per_lead * close_rate

    return {
        "estimated_revenue": round(estimated),
        "formatted": format_vnd(estimated),
        "source": "estimated",
        "breakdown": {
            "conversions": total_conversions,
            "value_per_lead": value_per_lead,
            "close_rate": close_rate,
            "formula": f"{total_conversions} conv \u00d7 {format_vnd(value_per_lead)} \u00d7 {int(close_rate * 100)}%",
        },
        "config_set": config is not None,
    }
