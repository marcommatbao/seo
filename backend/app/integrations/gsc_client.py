"""
GenSeo AI — Google Search Console Client  ★  Module 15
========================================================
OAuth2 integration with Google Search Console API.
Supports multi-site, keyword rankings, and performance data.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httplib2
from google.oauth2.credentials import Credentials
from google_auth_httplib2 import AuthorizedHttp
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Every GSC API call (searchanalytics query, sitemaps, etc.) across the whole
# app goes through get_gsc_service() below. httplib2's default has NO request
# timeout — a hung Google API call blocks the asyncio event loop indefinitely
# since these are sync calls made from async route handlers. 30s is generous
# for a searchanalytics query but still bounded.
GSC_REQUEST_TIMEOUT_SECONDS = 30

logger = logging.getLogger(__name__)

# Scopes needed for GSC
GSC_SCOPES = [
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/webmasters",
]

# Token storage path
TOKEN_DIR = Path(__file__).resolve().parent.parent.parent / "keys"


def _get_client_secret_path() -> str:
    """Find client_secret.json path."""
    from app.config import get_settings
    settings = get_settings()
    path = settings.GSC_CLIENT_SECRET_PATH or "./keys/client_secret.json"
    return path


def get_oauth_flow(redirect_uri: str | None = None) -> Flow:
    """Create OAuth2 flow for Google Search Console."""
    from app.config import get_settings
    settings = get_settings()

    if redirect_uri is None:
        redirect_uri = f"{settings.BACKEND_API_URL}/api/v1/gsc-command/oauth/callback"
    
    # 1. Try environment variables first
    from app.services.google_oauth_settings import effective_google_oauth
    oauth = effective_google_oauth()
    if oauth.auth_mode == "broker":
        raise ValueError("Dùng luồng kết nối Google qua cổng chung")
    client_id = oauth.client_id
    client_secret = oauth.client_secret

    if client_id and client_secret and client_id != "your_client_id_here":
        client_config = {
            "web": {
                "client_id": client_id,
                "project_id": "genseo-ai",
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                "client_secret": client_secret,
                "redirect_uris": [redirect_uri]
            }
        }
        return Flow.from_client_config(
            client_config,
            scopes=GSC_SCOPES,
            redirect_uri=redirect_uri,
        )

    # 2. Fallback to file
    client_secret_path = _get_client_secret_path()
    if not os.path.exists(client_secret_path):
        raise FileNotFoundError(
            f"client_secret.json not found at {client_secret_path}, "
            "and GSC_CLIENT_ID / GSC_CLIENT_SECRET were not provided in .env. "
            "Please provide them to connect."
        )

    flow = Flow.from_client_secrets_file(
        client_secret_path,
        scopes=GSC_SCOPES,
        redirect_uri=redirect_uri,
    )
    return flow


def save_token(token_data: dict, workspace_id: int = 1) -> str:
    """Encrypt and save OAuth token via KeyManager."""
    from app.core.key_manager import key_manager
    path = key_manager.save_token(workspace_id, token_data)
    return str(path)


def _connection_id_for(workspace_id: int) -> Optional[int]:
    """Kết nối Google (SaaS Phase 3) mà website dùng — chỉ khi kết nối CÙNG KHÁCH với website."""
    from app.models.database import SessionLocal
    from app.models.google_connection import GoogleConnection
    from app.models.workspace import Workspace
    s = SessionLocal()
    try:
        row = (s.query(Workspace.google_connection_id, Workspace.account_id, GoogleConnection.account_id)
               .outerjoin(GoogleConnection, GoogleConnection.id == Workspace.google_connection_id)
               .filter(Workspace.id == workspace_id).first())
    finally:
        s.close()
    if not row or not row[0]:
        return None
    from app.models.account import INTERNAL_ACCOUNT_ID
    if (row[1] or INTERNAL_ACCOUNT_ID) != (row[2] or INTERNAL_ACCOUNT_ID):
        logger.error("GSC: ws%s trỏ tới kết nối Google của khách khác — bỏ qua", workspace_id)
        from app.integrations.google_connection import GoogleNotConnected
        raise GoogleNotConnected("Kết nối Google không thuộc website này")
    return row[0]


def load_credentials(workspace_id: int = 1) -> Optional[Credentials]:
    """
    Credentials Google cho website (SaaS Phase 3):
      1. kết nối Google của khách mà website trỏ tới (bảng google_connections);
      2. token file cũ CỦA CHÍNH WEBSITE NÀY (chờ di trú) — không còn mượn token ws1.
    Lỗi cấu hình/cấp lại quyền/transport được giữ để route báo đúng hành động.
    """
    from app.integrations.google_connection import GoogleNotConnected
    try:
        conn_id = _connection_id_for(workspace_id)
    except GoogleNotConnected:
        return None  # Fail closed: never fall back to file credentials for a foreign binding.
    if conn_id:
        from app.integrations.google_connection import get_credentials
        return get_credentials(conn_id)

    from app.core.key_manager import key_manager
    token_data = key_manager.load_token(workspace_id)
    if not token_data:
        return None

    from app.services.google_oauth_settings import effective_google_oauth
    oauth = effective_google_oauth()
    from app.integrations.google_connection import GoogleReauthRequired, GoogleConfigurationError, refresh_credentials
    if not oauth.client_id or not oauth.client_secret:
        raise GoogleConfigurationError("Cần quản trị viên cấu hình Google OAuth")
    if token_data.get("client_id") != oauth.client_id:
        raise GoogleReauthRequired("OAuth client đã thay đổi — cần kết nối lại")
    expiry = None
    if token_data.get("expiry"):
        try:
            expiry = datetime.fromisoformat(token_data["expiry"].replace("Z", "+00:00"))
            expiry = expiry.replace(tzinfo=timezone.utc) if expiry.tzinfo is None else expiry
            expiry = expiry.astimezone(timezone.utc).replace(tzinfo=None)
        except (ValueError, TypeError, AttributeError):
            pass  # Unknown expiry must refresh, never treat token as indefinitely valid.
    creds = Credentials(
        token=token_data.get("token"), refresh_token=token_data.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=oauth.client_id, client_secret=oauth.client_secret,
        scopes=GSC_SCOPES, expiry=expiry,
    )
    if not creds.valid or creds.expiry is None:
        if not creds.refresh_token:
            raise GoogleReauthRequired("Thiếu refresh token — cần kết nối lại")
        refresh_credentials(creds)
        token_data["token"] = creds.token
        token_data["expiry"] = (creds.expiry.replace(tzinfo=timezone.utc) if creds.expiry.tzinfo is None
                                else creds.expiry.astimezone(timezone.utc)).isoformat() if creds.expiry else None
        save_token(token_data, workspace_id)

    return creds


def get_gsc_service(workspace_id: int = 1):
    """Build Google Search Console service client.

    Requests are bounded to GSC_REQUEST_TIMEOUT_SECONDS — without this,
    httplib2 has no default timeout and a hung Google API call blocks
    forever (these are sync calls made from async route handlers).
    """
    creds = load_credentials(workspace_id)
    if not creds:
        return None
    http = AuthorizedHttp(creds, http=httplib2.Http(timeout=GSC_REQUEST_TIMEOUT_SECONDS))
    return build("searchconsole", "v1", http=http)


def _property_candidates(site_url: str) -> list[str]:
    """Build the ordered list of GSC property-string variants to try for a
    given stored site_url/gsc_property value: as-is, with a trailing slash,
    then the domain-property form."""
    if site_url.startswith("sc-domain:"):
        return [site_url]
    candidates = [site_url]
    if not site_url.endswith("/"):
        candidates.append(f"{site_url}/")
    try:
        from urllib.parse import urlparse
        parsed = urlparse(site_url)
        if parsed.hostname:
            candidates.append(f"sc-domain:{parsed.hostname}")
    except Exception:
        pass
    return candidates


def resolve_gsc_property(service, site_url: str) -> str:
    """Find which property-string variant of `site_url` this GSC account
    actually has verified access to (bare / trailing-slash / sc-domain:),
    with a single cheap probe query per candidate. Raises the underlying
    HttpError (or a generic Exception if `site_url` was empty) if none work.

    Centralizes retry logic that used to be duplicated ad hoc in
    traffic_anomaly.py / seo_audit_crawler.py and was MISSING entirely from
    every other caller of this module (Content Decay, Keyword Rankings,
    Index Status, Coverage, Daily Report, GSC Command Center) — those all
    passed the workspace's stored site_url straight through, so a workspace
    whose verified property format didn't exactly match (e.g. stored
    `sc-domain:x.com` but the account only owns the URL-prefix property
    `https://x.com/`) got silent empty results with no indication why.
    """
    if not site_url:
        raise ValueError("resolve_gsc_property: site_url is empty")

    probe_date = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")
    last_exc: Optional[Exception] = None
    for candidate in _property_candidates(site_url):
        try:
            service.searchanalytics().query(
                siteUrl=candidate,
                body={"startDate": probe_date, "endDate": probe_date, "rowLimit": 1},
            ).execute()
            return candidate
        except HttpError as e:
            if e.resp.status == 403:
                last_exc = e
                continue
            raise
    raise last_exc or Exception(f"No accessible GSC property found for '{site_url}'")


# ═══════════════════════════════════════════════════════════════
#  GSC API Functions
# ═══════════════════════════════════════════════════════════════

async def list_sites(workspace_id: int = 1) -> list[dict]:
    """List all verified sites in Search Console."""
    service = get_gsc_service(workspace_id)
    if not service:
        return []

    try:
        site_list = service.sites().list().execute()
        sites = site_list.get("siteEntry", [])
        return [
            {
                "site_url": s["siteUrl"],
                "permission_level": s.get("permissionLevel", "unknown"),
            }
            for s in sites
        ]
    except Exception as e:
        logger.error("Failed to list GSC sites: %s", e)
        return []


async def get_search_analytics(
    site_url: str,
    days: int = 28,
    row_limit: int = 100,
    workspace_id: int = 1,
) -> dict:
    """
    Fetch search analytics data from GSC.
    Returns keywords with clicks, impressions, CTR, position.
    """
    service = get_gsc_service(workspace_id)
    if not service:
        return {"error": "GSC not connected", "keywords": []}

    try:
        site_url = resolve_gsc_property(service, site_url)
    except Exception as e:
        logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
        return {"error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}", "keywords": []}

    end_date = datetime.now() - timedelta(days=3)  # GSC data has 3-day delay
    start_date = end_date - timedelta(days=days - 1)

    # Also get previous period for delta calculation
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days - 1)

    try:
        # Current period
        current = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "dimensions": ["query", "page"],
                "rowLimit": row_limit,
                "type": "web",
            },
        ).execute()

        # Previous period
        previous = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": prev_start.strftime("%Y-%m-%d"),
                "endDate": prev_end.strftime("%Y-%m-%d"),
                "dimensions": ["query", "page"],
                "rowLimit": row_limit,
                "type": "web",
            },
        ).execute()

        # Build lookup for previous period
        prev_lookup = {}
        for row in previous.get("rows", []):
            key = (row["keys"][0], row["keys"][1])  # (query, page)
            prev_lookup[key] = row

        # Process current period with deltas
        keywords = []
        for row in current.get("rows", []):
            query = row["keys"][0]
            page = row["keys"][1]
            clicks = row.get("clicks", 0)
            impressions = row.get("impressions", 0)
            ctr = round(row.get("ctr", 0) * 100, 2)  # Convert to percentage
            position = round(row.get("position", 0), 1)

            # Calculate deltas
            prev = prev_lookup.get((query, page))
            if prev:
                prev_clicks = prev.get("clicks", 0)
                prev_position = round(prev.get("position", 0), 1)
                clicks_delta_pct = round(
                    ((clicks - prev_clicks) / prev_clicks * 100) if prev_clicks > 0 else 0, 1
                )
                position_delta = round(prev_position - position, 1)  # Positive = improved
            else:
                clicks_delta_pct = 0
                position_delta = 0

            keywords.append({
                "keyword": query,
                "url": page,
                "clicks": clicks,
                "impressions": impressions,
                "ctr": ctr,
                "position": position,
                "position_delta": position_delta,
                "clicks_delta_pct": clicks_delta_pct,
            })

        # Sort by clicks descending
        keywords.sort(key=lambda x: x["clicks"], reverse=True)

        # Get exact site-wide totals without dimensions
        total_current_req = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "type": "web",
            },
        ).execute()

        total_prev_req = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": prev_start.strftime("%Y-%m-%d"),
                "endDate": prev_end.strftime("%Y-%m-%d"),
                "type": "web",
            },
        ).execute()

        # Extract precise total metrics
        cur_totals = total_current_req.get("rows", [{}])[0] if total_current_req.get("rows") else {}
        prev_totals = total_prev_req.get("rows", [{}])[0] if total_prev_req.get("rows") else {}

        total_clicks = cur_totals.get("clicks", 0)
        total_impressions = cur_totals.get("impressions", 0)
        avg_ctr = round(cur_totals.get("ctr", 0) * 100, 2)
        avg_position = round(cur_totals.get("position", 0), 1)

        prev_total_clicks = prev_totals.get("clicks", 0)
        prev_total_impressions = prev_totals.get("impressions", 0)
        prev_avg_ctr = round(prev_totals.get("ctr", 0) * 100, 2)
        prev_avg_position = round(prev_totals.get("position", 0), 1)

        # Calculate deltas 
        clicks_delta_pct = round(((total_clicks - prev_total_clicks) / prev_total_clicks * 100) if prev_total_clicks > 0 else 0, 1)
        impressions_delta_pct = round(((total_impressions - prev_total_impressions) / prev_total_impressions * 100) if prev_total_impressions > 0 else 0, 1)
        ctr_delta = round(avg_ctr - prev_avg_ctr, 2)
        position_delta = round(prev_avg_position - avg_position, 1)  # Positive = improved

        return {
            "total": len(keywords),
            "total_clicks": total_clicks,
            "total_impressions": total_impressions,
            "avg_ctr": avg_ctr,
            "avg_position": avg_position,
            "clicks_delta_pct": clicks_delta_pct,
            "impressions_delta_pct": impressions_delta_pct,
            "ctr_delta": ctr_delta,
            "position_delta": position_delta,
            "keywords": keywords,
            "period": {
                "start": start_date.strftime("%Y-%m-%d"),
                "end": end_date.strftime("%Y-%m-%d"),
            },
        }
    except Exception as e:
        logger.error("GSC search analytics error: %s", e)
        return {"error": str(e), "keywords": []}


async def get_performance_summary(
    site_url: str,
    days: int = 28,
    workspace_id: int = 1,
) -> dict:
    """Get aggregated performance summary for dashboard."""
    data = await get_search_analytics(site_url, days=days, workspace_id=workspace_id)
    if "error" in data:
        return data

    keywords = data.get("keywords", [])

    # Top pages aggregation
    page_stats: dict[str, dict] = {}
    for kw in keywords:
        url = kw["url"]
        if url not in page_stats:
            page_stats[url] = {"url": url, "clicks": 0, "impressions": 0}
        page_stats[url]["clicks"] += kw["clicks"]
        page_stats[url]["impressions"] += kw["impressions"]

    top_pages = sorted(page_stats.values(), key=lambda x: x["clicks"], reverse=True)[:10]

    return {
        "total_clicks": data["total_clicks"],
        "total_impressions": data["total_impressions"],
        "avg_ctr": data["avg_ctr"],
        "avg_position": data["avg_position"],
        "top_keywords": keywords[:10],
        "top_pages": top_pages,
        "period": data["period"],
    }


async def get_performance_chart(
    site_url: str,
    days: int = 28,
    workspace_id: int = 1,
) -> dict:
    """Fetch daily clicks and impressions for chart."""
    service = get_gsc_service(workspace_id)
    if not service:
        return {"error": "GSC not connected"}

    try:
        site_url = resolve_gsc_property(service, site_url)
    except Exception as e:
        logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
        return {"error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}", "chart": []}

    end_date = datetime.now() - timedelta(days=3)
    start_date = end_date - timedelta(days=days - 1)  # -1 to get exactly 'days' days

    try:
        resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "dimensions": ["date"],
                "rowLimit": days,
                "type": "web",
            },
        ).execute()

        chart_data = []
        for row in resp.get("rows", []):
            clicks = row.get("clicks", 0)
            impressions = row.get("impressions", 0)
            ctr = round((clicks / impressions * 100) if impressions > 0 else 0, 2)
            position = round(row.get("position", 0), 1)
            chart_data.append({
                "date": row["keys"][0],
                "clicks": clicks,
                "impressions": impressions,
                "ctr": ctr,
                "position": position,
            })
        
        # Sort by date
        chart_data.sort(key=lambda x: x["date"])
        return {"chart": chart_data}
    except Exception as e:
        logger.error("GSC chart error: %s", e)
        return {"error": str(e), "chart": []}

async def get_article_performance(
    site_url: str,
    article_url: str,
    days: int = 30,
    workspace_id: int = 1,
) -> dict:
    """Fetch analytics for a specific article."""
    service = get_gsc_service(workspace_id)
    if not service:
        return {"error": "GSC not connected"}

    try:
        site_url = resolve_gsc_property(service, site_url)
    except Exception as e:
        logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
        return {"error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}"}

    end_date = datetime.now() - timedelta(days=3)
    start_date = end_date - timedelta(days=days - 1)

    # 1. Fetch trend (by date)
    try:
        trend_resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "dimensions": ["date"],
                "dimensionFilterGroups": [{
                    "filters": [{"dimension": "page", "operator": "equals", "expression": article_url}]
                }],
                "type": "web",
            },
        ).execute()
        
        trend = []
        for row in trend_resp.get("rows", []):
            trend.append({
                "date": row["keys"][0],
                "clicks": row.get("clicks", 0),
                "impressions": row.get("impressions", 0),
                "ctr": round(row.get("ctr", 0) * 100, 2),
                "position": round(row.get("position", 0), 1),
            })
        trend.sort(key=lambda x: x["date"])
    except Exception as e:
        logger.error("GSC article trend error: %s", e)
        trend = []

    # 2. Fetch top keywords for the article
    try:
        kw_resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "dimensions": ["query"],
                "dimensionFilterGroups": [{
                    "filters": [{"dimension": "page", "operator": "equals", "expression": article_url}]
                }],
                "rowLimit": 10,
                "type": "web",
            },
        ).execute()
        
        keywords = []
        for row in kw_resp.get("rows", []):
            keywords.append({
                "keyword": row["keys"][0],
                "clicks": row.get("clicks", 0),
                "impressions": row.get("impressions", 0),
                "ctr": round(row.get("ctr", 0) * 100, 2),
                "position": round(row.get("position", 0), 1),
            })
    except Exception as e:
        logger.error("GSC article keywords error: %s", e)
        keywords = []
        
    # Aggregate sums
    total_clicks = sum(t["clicks"] for t in trend)
    total_impressions = sum(t["impressions"] for t in trend)
    avg_ctr = sum(t["ctr"] for t in trend) / len(trend) if len(trend) > 0 else 0
    avg_position = sum(t["position"] for t in trend) / len(trend) if len(trend) > 0 else 0

    return {
        "url": article_url,
        "total_clicks": total_clicks,
        "total_impressions": total_impressions,
        "avg_ctr": round(avg_ctr, 2),
        "avg_position": round(avg_position, 1),
        "trend": trend,
        "keywords": keywords
    }



async def get_all_pages(
    site_url: str,
    workspace_id: int = 1,
) -> dict:
    """
    Fetch ALL pages from GSC Search Analytics (dimension=page, limit=25000).
    Returns every URL Google knows about with clicks/impressions data.
    """
    service = get_gsc_service(workspace_id)
    if not service:
        return {"error": "GSC not connected", "pages": []}

    try:
        site_url = resolve_gsc_property(service, site_url)
    except Exception as e:
        logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
        return {"error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}", "pages": []}

    end_date = datetime.now() - timedelta(days=3)
    start_date = end_date - timedelta(days=90)  # 90 days for broader coverage

    try:
        resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "dimensions": ["page"],
                "rowLimit": 25000,  # GSC maximum
                "type": "web",
            },
        ).execute()

        pages = []
        for row in resp.get("rows", []):
            pages.append({
                "page": row["keys"][0],
                "clicks": row.get("clicks", 0),
                "impressions": row.get("impressions", 0),
                "ctr": round(row.get("ctr", 0) * 100, 2),
                "position": round(row.get("position", 0), 1),
            })

        pages.sort(key=lambda x: x["clicks"], reverse=True)
        logger.info("📊 Fetched %d pages from GSC for %s", len(pages), site_url)
        return {"pages": pages, "total": len(pages)}
    except Exception as e:
        logger.error("GSC get_all_pages error: %s", e)
        return {"error": str(e), "pages": []}


async def get_sitemaps(
    site_url: str,
    workspace_id: int = 1,
) -> dict:
    """Fetch all sitemaps submitted to GSC for a site."""
    service = get_gsc_service(workspace_id)
    if not service:
        return {"error": "GSC not connected", "sitemaps": []}

    try:
        site_url = resolve_gsc_property(service, site_url)
    except Exception as e:
        logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
        return {"error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}", "sitemaps": []}

    try:
        resp = service.sitemaps().list(siteUrl=site_url).execute()
        sitemaps = []
        for sm in resp.get("sitemap", []):
            sitemaps.append({
                "path": sm.get("path", ""),
                "lastSubmitted": sm.get("lastSubmitted", ""),
                "isPending": sm.get("isPending", False),
                "isSitemapsIndex": sm.get("isSitemapsIndex", False),
                "type": sm.get("type", ""),
                "lastDownloaded": sm.get("lastDownloaded", ""),
                "warnings": int(sm.get("warnings", "0")),
                "errors": int(sm.get("errors", "0")),
                "contents": [
                    {
                        "type": c.get("type", "web"),
                        "submitted": int(c.get("submitted", "0")),
                        "indexed": int(c.get("indexed", "0")),
                    }
                    for c in sm.get("contents", [])
                ],
            })
        logger.info("📋 Fetched %d sitemaps from GSC for %s", len(sitemaps), site_url)
        return {"sitemaps": sitemaps, "total": len(sitemaps)}
    except Exception as e:
        logger.error("GSC sitemaps error: %s", e)
        return {"error": str(e), "sitemaps": []}


async def get_coverage_real(site_url: str, workspace_id: int = 1) -> dict:
    """Return source-scoped observations, never an inferred index census.

    Search Analytics rows describe historical search visibility. Sitemap URL
    counts can overlap and do not establish current URL Inspection verdicts.
    """
    sm_data = await get_sitemaps(site_url, workspace_id)
    pages_data = await get_all_pages(site_url, workspace_id)
    sitemaps = sm_data.get("sitemaps", [])
    pages = pages_data.get("pages", [])
    source_errors = []
    for source, result in (("sitemaps", sm_data), ("search_analytics", pages_data)):
        if result.get("error"):
            # Do not forward provider exceptions or credential-related details.
            source_errors.append({"source": source, "code": "source_unavailable"})
    analytics_available = not pages_data.get("error")
    sitemap_available = not sm_data.get("error")
    return {
        "index_status_known": False,
        "data_status": "error" if len(source_errors) == 2 else "partial" if source_errors else "unverified",
        "source": "gsc_sitemaps_and_search_analytics",
        "observed_at": datetime.now().isoformat(),
        "scope": "historical_search_analytics_rows_and_sitemap_entries",
        "message": "Chưa có tổng trạng thái index được xác minh. Sitemap và lượt hiển thị/tìm kiếm không thay thế URL Inspection.",
        "health_score": None, "indexed_count": None, "not_indexed": None,
        "excluded_count": None, "excluded_urls": [], "url_segments": [],
        "total_submitted": None,
        "sitemap_submitted_entries": sum(c.get("submitted", 0) for sm in sitemaps for c in sm.get("contents", [])) if sitemap_available else None,
        "sitemap_entries_may_overlap": True,
        "analytics_pages": len(pages) if analytics_available else None,
        "pages_with_clicks": sum(1 for p in pages if p.get("clicks", 0) > 0) if analytics_available else None,
        "pages_zero_clicks": sum(1 for p in pages if p.get("clicks", 0) == 0) if analytics_available else None,
        "source_errors": source_errors, "sitemaps": sitemaps,
        "issues": [], "error_count": None, "warning_count": None,
        "sitemap_errors": sum(sm.get("errors", 0) for sm in sitemaps) if sitemap_available else None,
        "sitemap_warnings": sum(sm.get("warnings", 0) for sm in sitemaps) if sitemap_available else None,
    }


async def get_organic_overview(
    site_url: str,
    workspace_id: int = 1,
    days: int = 28,
    max_rows: int = 50000,
) -> dict:
    """
    Kéo toàn bộ keywords từ GSC với pagination (max_rows).
    Trả về distribution stats + danh sách keywords.
    GSC API free, tối đa 25K/request → tự paginate.
    """
    service = get_gsc_service(workspace_id)
    if not service:
        return {"error": "GSC chưa kết nối", "keywords": [], "distribution": {}}

    try:
        site_url = resolve_gsc_property(service, site_url)
    except Exception as e:
        logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
        return {"error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}", "keywords": [], "distribution": {}}

    end_date = datetime.now() - timedelta(days=3)
    start_date = end_date - timedelta(days=days - 1)

    all_rows: list[dict] = []
    start_row = 0
    PAGE_SIZE = 25000

    while len(all_rows) < max_rows:
        try:
            resp = service.searchanalytics().query(
                siteUrl=site_url,
                body={
                    "startDate": start_date.strftime("%Y-%m-%d"),
                    "endDate": end_date.strftime("%Y-%m-%d"),
                    "dimensions": ["query"],
                    "rowLimit": PAGE_SIZE,
                    "startRow": start_row,
                    "type": "web",
                    "dataState": "final",
                },
            ).execute()
        except Exception as e:
            logger.error("GSC organic_overview error page start=%d: %s", start_row, e)
            break

        page_rows = resp.get("rows", [])
        if not page_rows:
            break

        for r in page_rows:
            all_rows.append({
                "keyword": r["keys"][0],
                "position": round(r.get("position", 0), 1),
                "clicks": int(r.get("clicks", 0)),
                "impressions": int(r.get("impressions", 0)),
                "ctr": round(r.get("ctr", 0) * 100, 2),
            })

        if len(page_rows) < PAGE_SIZE:
            break  # last page
        start_row += PAGE_SIZE

    if not all_rows:
        return {
            "site_url": site_url,
            "period_days": days,
            "total_keywords": 0,
            "distribution": {"top3": 0, "top4_10": 0, "top11_20": 0, "top21_50": 0, "top51_100": 0},
            "totals": {"clicks": 0, "impressions": 0},
            "keywords": [],
            "fetched_at": datetime.now().isoformat(),
        }

    # Build distribution
    dist = {"top3": 0, "top4_10": 0, "top11_20": 0, "top21_50": 0, "top51_100": 0, "over100": 0}
    for r in all_rows:
        p = r["position"]
        if p <= 3:       dist["top3"] += 1
        elif p <= 10:    dist["top4_10"] += 1
        elif p <= 20:    dist["top11_20"] += 1
        elif p <= 50:    dist["top21_50"] += 1
        elif p <= 100:   dist["top51_100"] += 1
        else:            dist["over100"] += 1

    # Sort by impressions desc (best for overview)
    all_rows.sort(key=lambda x: x["impressions"], reverse=True)

    return {
        "site_url": site_url,
        "period_days": days,
        "total_keywords": len(all_rows),
        "distribution": dist,
        "totals": {
            "clicks": sum(r["clicks"] for r in all_rows),
            "impressions": sum(r["impressions"] for r in all_rows),
        },
        "keywords": all_rows[:500],   # trả top 500 cho UI, đủ để hiển thị
        "fetched_at": datetime.now().isoformat(),
    }
