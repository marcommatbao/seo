"""
GenSeo AI — Content ROI Service
=================================
Per-article performance data from GSC + GA4 → ROI Score.
Answers the question: "Which articles are actually driving business value?"
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# ── Real conversion events (matbao.net GA4) ─────────────────────────
REAL_CONVERSION_EVENTS = [
    "purchase",               # Mua hàng ← #1
    "thank_page",             # Sau thanh toán
    "add_payment_info",       # Nhập thẻ
    "click_nhan_qua_sale_ai", # Nhận khuyến mãi
    "add_to_cart",            # Thêm giỏ hàng
]

# Not counted as conversions:
EXCLUDED_FROM_CONVERSION = [
    "click_bo_qua_sale_ai",   # Bỏ qua sale
    "page_view", "session_start", "first_visit", "scroll", "user_engagement",
]


# ── ROI Score Calculation ────────────────────────────────────────────

def calculate_roi_score(
    clicks: int = 0,
    conv_rate: float = 0,
    avg_time_sec: float = 0,
    avg_position: float = 30,
    revenue: float = 0,
    eeat_score: float = 0,
) -> int:
    """
    ROI Score (0-100) — weighted combination:
      Revenue    35%  (primary business value driver)
      Clicks     25%  (actual traffic pull)
      Conv Rate  20%  (traffic quality)
      Avg Time   10%  (engagement depth)
      Position   10%  (SEO health)
    """
    rev_score  = min(revenue / 5_000_000 * 100, 100)       # 5M đ → 100
    clk_score  = min(clicks / 500 * 100, 100)               # 500 clicks → 100
    conv_score = min(conv_rate / 10 * 100, 100)             # 10% conv → 100
    time_score = min(avg_time_sec / 180 * 100, 100)         # 3 min → 100
    pos_score  = max(0, (30 - avg_position) / 30 * 100)    # pos 1 → 100, pos 30 → 0
    # eeat bonus (up to 5 bonus points)
    eeat_bonus = min(eeat_score / 100 * 5, 5)

    total = (
        rev_score  * 0.35
      + clk_score  * 0.25
      + conv_score * 0.20
      + time_score * 0.10
      + pos_score  * 0.10
    ) + eeat_bonus

    return min(round(total), 100)


def get_roi_label(score: int) -> str:
    if score >= 70: return "🔥 Top Performer"
    if score >= 40: return "✅ Tốt"
    if score >= 20: return "⚠️ Cần cải thiện"
    return "❌ Rewrite ngay"


def get_roi_action(score: int, conv_rate: float, position: float, title: str = "") -> str:
    if score >= 70:
        return "🔗 Thêm internal link để boost thêm"
    if score >= 40:
        if conv_rate < 2:
            return "🎯 Tối ưu CTA — conv rate thấp"
        if position > 10:
            return "📈 Tối ưu on-page — chưa trang 1"
        return "✅ Đang tốt — giữ nguyên"
    if score >= 20:
        return "✍️ Cập nhật nội dung + thêm FAQ"
    return "🔄 Rewrite hoàn toàn — ROI quá thấp"


def get_action_mode(action: str) -> str:
    """Maps action string to navigation mode."""
    if "internal link" in action: return "interlink"
    if "CTA" in action: return "onpage"
    if "on-page" in action: return "onpage"
    if "Cập nhật" in action: return "rewrite"
    if "Rewrite" in action: return "rewrite"
    return "onpage"


def _extract_path(url: str) -> str:
    """Extract path from full URL e.g. https://site.com/abc → /abc"""
    if not url:
        return ""
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        return parsed.path or "/"
    except Exception:
        return url


# ── GSC Per-Page Data Fetching ───────────────────────────────────────

async def _fetch_gsc_pages(workspace, days: int = 30) -> dict[str, dict]:
    """
    Returns a dict mapping page_path → {clicks, impressions, ctr, avg_position}.
    Handles both page-dimension-only query for per-URL aggregation.

    Best-effort, NEVER raises — returns {} on any failure (GSC not connected,
    property resolution failure, API/network error), exactly like its sibling
    _fetch_ga4_pages(). get_content_roi() awaits both inside a bare
    asyncio.gather() with no try/except, so anything escaping this function
    takes down the ENTIRE Content ROI response (HTTP 500 on
    /roi/content-roi/{ws} and /roi/dashboard/{ws}), not just GSC enrichment.
    """
    from app.integrations.gsc_client import get_gsc_service, resolve_gsc_property

    if not workspace:
        return {}

    # `workspace.gsc_site_url` never existed on the Workspace model (the column
    # is `gsc_property`) — reading it raised AttributeError here, OUTSIDE the
    # try/except below, so per-page GSC enrichment never ran even once. Same
    # `gsc_property or site_url` fallback every other GSC caller uses
    # (content_decay.py, traffic_anomaly.py, weekly summary, …) because
    # gsc_property is nullable while site_url is not.
    site_url = getattr(workspace, "gsc_property", None) or getattr(workspace, "site_url", None)
    if not site_url:
        return {}

    service = get_gsc_service(getattr(workspace, "id", None))
    if not service:
        return {}

    # Mọi call GSC phải đi qua resolve_gsc_property() (as-is / trailing-slash /
    # sc-domain:) — the stored value doesn't always match the property string
    # this account actually has verified access to, and a mismatch is a silent
    # 403 → empty result with no indication why.
    try:
        site_url = resolve_gsc_property(service, site_url)
    except Exception as e:
        logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
        return {}

    from datetime import datetime, timedelta
    end_date = datetime.now() - timedelta(days=3)
    start_date = end_date - timedelta(days=days)

    try:
        response = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "dimensions": ["page"],
                "rowLimit": 500,
                "type": "web",
            },
        ).execute()

        result = {}
        for row in response.get("rows", []):
            page_url = row["keys"][0]
            path = _extract_path(page_url)
            result[path] = {
                "full_url": page_url,
                "clicks": row.get("clicks", 0),
                "impressions": row.get("impressions", 0),
                "ctr": round(row.get("ctr", 0) * 100, 2),
                "avg_position": round(row.get("position", 0), 1),
            }
        return result
    except Exception as e:
        logger.error(f"GSC per-page fetch error: {e}")
        return {}


# ── GA4 Per-Page Data Fetching ───────────────────────────────────────

async def _fetch_ga4_pages(workspace, days: int = 30) -> dict[str, dict]:
    """
    Returns a dict mapping page_path → {sessions, conversions, avg_time, bounce_rate}.
    """
    try:
        from google.analytics.data_v1beta.types import (
            RunReportRequest, DateRange, Metric, Dimension, FilterExpression, Filter,
        )

        if not workspace or not workspace.ga4_property_id:
            return {}

        # Credential resolution is delegated to the SHARED
        # ga4_service.get_ga4_client() (workspace JSON → shared
        # GOOGLE_SERVICE_ACCOUNT_PATH service account), exactly like
        # roi_service._get_ga4_client does. This module used to inline its own
        # drifted copy that only ever looked at workspace.ga4_credentials_json
        # and bailed with {} when it was empty — so a property perfectly
        # readable via the shared service account still showed 0 sessions /
        # conversions / revenue on Content ROI, with no error surfaced.
        from app.services.ga4_service import get_ga4_client

        client, property_id = get_ga4_client(workspace)

        request = RunReportRequest(
            property=f"properties/{property_id}",
            date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
            dimensions=[Dimension(name="pagePath")],
            metrics=[
                Metric(name="sessions"),
                Metric(name="screenPageViews"),
                Metric(name="averageSessionDuration"),
                Metric(name="bounceRate"),
            ],
        )
        response = client.run_report(request)

        # Real conversions per page
        conv_request = RunReportRequest(
            property=f"properties/{property_id}",
            date_ranges=[DateRange(start_date=f"{days}daysAgo", end_date="today")],
            dimensions=[Dimension(name="pagePath"), Dimension(name="eventName")],
            metrics=[Metric(name="eventCount")],
            dimension_filter=FilterExpression(
                filter=Filter(
                    field_name="eventName",
                    in_list_filter=Filter.InListFilter(values=REAL_CONVERSION_EVENTS),
                )
            ),
        )
        conv_response = client.run_report(conv_request)

        # Build conversion map per page
        conv_map: dict[str, int] = {}
        for row in conv_response.rows:
            path = row.dimension_values[0].value
            # GA4 count metrics come back as strings that can include a
            # decimal (e.g. "3.0") — bare int() raises ValueError on those.
            count = int(float(row.metric_values[0].value))
            conv_map[path] = conv_map.get(path, 0) + count

        result = {}
        for row in response.rows:
            path = row.dimension_values[0].value
            vals = [v.value for v in row.metric_values]
            sessions = int(float(vals[0]))
            result[path] = {
                "sessions": sessions,
                "pageviews": int(float(vals[1])),
                "avg_time_sec": round(float(vals[2]), 0),
                "bounce_rate": round(float(vals[3]) * 100, 1),
                "conversions": conv_map.get(path, 0),
            }
        return result

    except Exception as e:
        logger.error(f"GA4 per-page fetch error: {e}")
        return {}


# ── Main service function ────────────────────────────────────────────

async def get_content_roi(
    db: Session,
    workspace_id: int,
    period: str = "30d",
) -> dict:
    """
    Build per-article ROI data by cross-referencing:
    - Article DB records (published articles)
    - GSC data (clicks, impressions, position)
    - GA4 data (sessions, conversions, time-on-page)
    - ConversionConfig (revenue estimation)
    """
    from app.models.article import Article
    from app.models.workspace import Workspace
    from app.models.conversion_config import ConversionConfig

    # Parse period to days
    days = 30
    if period == "7d":   days = 7
    elif period == "90d": days = 90

    # Load workspace
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not workspace:
        return {"articles": [], "total": 0, "summary": {}}

    # Load conversion config
    conv_config = db.query(ConversionConfig).filter(
        ConversionConfig.workspace_id == workspace_id
    ).first()
    value_per_lead = conv_config.value_per_lead if conv_config else 500_000
    close_rate = conv_config.close_rate if conv_config else 0.3

    # Load all published articles for this workspace
    articles = db.query(Article).filter(
        Article.workspace_id == workspace_id,
        Article.status == "published",
    ).order_by(Article.published_at.desc()).all()

    # Fetch GSC and GA4 data in parallel (best-effort)
    import asyncio
    gsc_task = _fetch_gsc_pages(workspace, days)
    ga4_task = _fetch_ga4_pages(workspace, days)
    gsc_data, ga4_data = await asyncio.gather(gsc_task, ga4_task)

    results = []
    for article in articles:
        # Derive URL path from wp_post_url
        url_path = _extract_path(article.wp_post_url) if article.wp_post_url else ""

        # GSC data lookup — try exact path match
        gsc_page = gsc_data.get(url_path) or gsc_data.get(url_path.rstrip("/")) or {}
        clicks      = gsc_page.get("clicks", 0)
        impressions = gsc_page.get("impressions", 0)
        ctr         = gsc_page.get("ctr", 0)
        avg_position = gsc_page.get("avg_position", 30)

        # GA4 data lookup
        ga4_page = ga4_data.get(url_path) or ga4_data.get(url_path.rstrip("/")) or {}
        sessions      = ga4_page.get("sessions", 0)
        conversions   = ga4_page.get("conversions", 0)
        avg_time_sec  = ga4_page.get("avg_time_sec", 0)
        bounce_rate   = ga4_page.get("bounce_rate", 0)

        # Revenue estimation
        revenue_est = conversions * value_per_lead * close_rate

        # Conversion rate for this page
        conv_rate_page = round((conversions / max(sessions, 1)) * 100, 2) if sessions > 0 else 0

        # SEO score composite
        seo_score = round(
            (article.eeat_score or 0) * 0.4
          + (article.readability_score or 0) * 0.3
          + (article.originality_score or 0) * 0.3
        )

        # ROI score
        roi_score = calculate_roi_score(
            clicks=clicks,
            conv_rate=conv_rate_page,
            avg_time_sec=avg_time_sec,
            avg_position=avg_position,
            revenue=revenue_est,
            eeat_score=article.eeat_score or 0,
        )

        action = get_roi_action(roi_score, conv_rate_page, avg_position)
        action_mode = get_action_mode(action)

        # Days live — chuẩn hóa về UTC aware TRƯỚC rồi mới trừ. Viết gộp trong
        # một biểu thức ternary thì if/else ôm trọn phép trừ, nhánh "đã có
        # tzinfo" trả về chính datetime (không phải timedelta) → .days nổ
        # AttributeError và sập cả response ROI.
        days_live = 0
        published_at = article.published_at
        if published_at:
            if published_at.tzinfo is None:
                published_at = published_at.replace(tzinfo=timezone.utc)
            days_live = (datetime.now(timezone.utc) - published_at).days

        results.append({
            "article_id":    article.id,
            "title":         article.title or "Untitled",
            "url":           article.wp_post_url or "",
            "url_path":      url_path,
            "primary_keyword": article.primary_keyword or "",
            "published_at":  article.published_at.isoformat() if article.published_at else None,
            "days_live":     days_live,
            "word_count":    article.word_count or 0,

            # GSC Traffic
            "clicks":        clicks,
            "impressions":   impressions,
            "ctr":           ctr,
            "avg_position":  avg_position,

            # GA4 Engagement
            "sessions":      sessions,
            "avg_duration":  avg_time_sec,
            "bounce_rate":   bounce_rate,

            # Conversion
            "conversions":   conversions,
            "conv_rate":     conv_rate_page,
            "revenue":       round(revenue_est),

            # SEO Quality
            "eeat_score":        article.eeat_score or 0,
            "readability_score": article.readability_score or 0,
            "seo_score":         seo_score,

            # ROI
            "roi_score":     roi_score,
            "roi_label":     get_roi_label(roi_score),
            "action":        action,
            "action_mode":   action_mode,
        })

    # Sort by ROI score by default
    results.sort(key=lambda x: x["roi_score"], reverse=True)

    # Summary stats
    total_revenue = sum(a["revenue"] for a in results)
    needs_rewrite = sum(1 for a in results if a["roi_score"] < 20)
    top_performers = sum(1 for a in results if a["roi_score"] >= 70)

    return {
        "articles": results,
        "total": len(results),
        "summary": {
            "total_revenue": round(total_revenue),
            "needs_rewrite": needs_rewrite,
            "top_performers": top_performers,
            "top_article": results[0]["title"] if results else None,
            "has_gsc": bool(gsc_data),
            "has_ga4": bool(ga4_data),
        }
    }
