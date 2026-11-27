"""
GenSeo AI — GSC Command Center Routes  ★  Module 15
Includes OAuth2 flow + real GSC API data fetching.
"""

from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.middleware.auth_middleware import (
    assert_workspace_access, get_current_active_user, get_current_user_or_api_key,
    require_platform_admin, require_workspace_access,
)
from app.models.auth import User
from app.models.gsc_command_center import (
    GSCAccount, GSCSnapshot, ContentDecay, IndexSubmission, KeywordSnapshot,
)
from app.schemas.gsc_command_center import (
    ConnectGSCRequest, RefreshSnapshotRequest,
    DetectDecayRequest, ResolveDecayRequest,
    SubmitURLRequest, BulkSubmitRequest, SubmitSitemapRequest,
)
from app.services.gsc_command_center_service import (
    GSCDataService, ContentDecayService,
    GSCIndexingService, GSCUnifiedDashboardService,
)

logger = logging.getLogger(__name__)

# public_router: chỉ chứa /oauth/callback — Google redirect không mang JWT.
# "public" ở đây = KHÔNG auth (Google gọi vào), không phải "read-only public API".
public_router = APIRouter()

# router: OAuth connect flow + mọi route ghi + mọi route trả về thông tin
# nhạy cảm của tài khoản Google đã kết nối. Bearer-JWT ONLY — API key
# (X-API-Key) KHÔNG được chạm vào nhóm này:
#   - /oauth/authorize, /oauth/status, /sites, /accounts*: kết nối Google là
#     luồng OAuth tương tác của người thật; /accounts còn serialize thẳng ORM
#     GSCAccount (có cột refresh_token_encrypted) ra response.
#   - các route POST: ghi dữ liệu / gọi Indexing API / gọi Gemini.
router = APIRouter(dependencies=[Depends(get_current_active_user)])

# read_router: CHỈ các endpoint đọc thuần analytics/report của GSC — cho phép
# cả Bearer JWT lẫn X-API-Key (Connector API, xem connector_docs.py, nơi
# GET /api/v1/gsc-command/keywords được công bố là endpoint chính thức).
# get_current_user_or_api_key ghim caller dùng API key ở role="viewer", và
# middleware enforce_viewer_readonly() trong main.py chặn sạch mọi method ghi
# khi có header X-API-Key → nhóm này không thể bị dùng để mutate.
# Không đặt tên "public_*" vì nhóm này VẪN yêu cầu xác thực.
read_router = APIRouter(dependencies=[Depends(get_current_user_or_api_key)])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# OAuth: luồng ở app/api/routes/google_oauth.py (SaaS Phase 3) — state + PKCE + nonce,
# kết nối lưu trong google_connections. Hai route dưới chỉ giữ đường cũ cho frontend
# hiện có và cho redirect URI đã đăng ký trên Google Cloud.

# ═══════════ OAuth2 Flow ═══════════

@router.get("/oauth/authorize")
async def oauth_authorize(
    response: Response,
    workspace_id: int = Depends(require_workspace_access),
    current_user: User = Depends(get_current_active_user),
):
    """Bắt đầu "Kết nối Google" cho website này (SaaS Phase 3: một lần cho cả GSC + GA4,
    chỉ đọc; kết nối lưu trong google_connections). Giữ route cũ cho frontend hiện có."""
    from app.api.routes.google_oauth import start_flow
    db = SessionLocal()
    try:
        return start_flow(current_user, workspace_id=workspace_id, return_to="/gsc-command", db=db,
                          response=response)
    finally:
        db.close()


@public_router.get("/oauth/callback")
async def oauth_callback(request: Request, code: str | None = None, state: str | None = None,
                         error: str | None = None, handoff: str | None = None):
    """Google (hoặc cổng chung GenSeo Connect, kèm `handoff`) chuyển về sau màn đồng ý."""
    from app.api.routes.google_oauth import _BIND_COOKIE, handle_callback
    resp = await handle_callback(code, state, error, binding_cookie=request.cookies.get(_BIND_COOKIE),
                                 handoff=handoff)
    resp.delete_cookie(_BIND_COOKIE, path="/api/v1")
    return resp


@router.get("/oauth/status")
async def oauth_status(workspace_id: int = Depends(require_workspace_access)):
    """Check if GSC OAuth is connected."""
    from app.integrations.gsc_client import load_credentials
    from app.integrations import google_connection as gc
    from google.auth.exceptions import RefreshError, TransportError
    try:
        creds = load_credentials(workspace_id)
    except (gc.GoogleNotConnected, gc.GoogleReauthRequired, gc.GoogleTemporarilyUnavailable) as exc:
        detail = gc.error_detail(exc)
        return {"connected": False, "status": detail["code"], "error": detail,
                "requires_admin": isinstance(exc, gc.GoogleConfigurationError),
                "requires_reconnect": isinstance(exc, gc.GoogleReauthRequired)}
    except RefreshError as exc:
        # Never echo Google exceptions: they can contain credential material.
        code = "oauth_client_invalid" if "invalid_client" in str(exc) else "reauth_required" if "invalid_grant" in str(exc) else "refresh_failed"
        return {"connected": False, "status": code,
                "requires_admin": code == "oauth_client_invalid",
                "requires_reconnect": code == "reauth_required"}
    except TransportError:
        return {"connected": False, "status": "temporarily_unavailable"}
    return {"connected": creds is not None and creds.valid,
            "status": "connected" if creds is not None and creds.valid else "not_connected"}


# ═══════════ Sites ═══════════

@router.get("/sites")
async def get_sites(workspace_id: int = Depends(require_workspace_access)):
    """List all verified sites from Google Search Console."""
    from app.integrations.gsc_client import list_sites
    sites = await list_sites(workspace_id)
    return {"sites": sites}


# ═══════════ Dashboard / Snapshot ═══════════

@router.post("/snapshot/refresh")
async def refresh_snapshot(data: RefreshSnapshotRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Refresh performance snapshot — uses real GSC API if connected."""
    assert_workspace_access(data.workspace_id, current_user)
    from app.integrations.gsc_client import load_credentials
    creds = load_credentials(data.workspace_id)
    if creds:
        return await GSCDataService.get_performance_snapshot_live(data.workspace_id, db)
    return await GSCDataService.get_performance_snapshot(data.workspace_id, db)


@read_router.get("/snapshot")
def get_snapshot(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    snap = db.query(GSCSnapshot).filter(
        GSCSnapshot.workspace_id == workspace_id
    ).order_by(GSCSnapshot.created_at.desc()).first()
    if not snap:
        return {"message": "No snapshot available. Run refresh first."}
    return snap


@read_router.get("/health")
async def get_health(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return await GSCUnifiedDashboardService.get_health_summary(workspace_id, db)


# ═══════════ Keywords ═══════════

@router.post("/keywords/fetch")
async def fetch_keywords(data: RefreshSnapshotRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Fetch keyword rankings — uses real GSC API if connected."""
    assert_workspace_access(data.workspace_id, current_user)
    from app.integrations.gsc_client import load_credentials
    creds = load_credentials(data.workspace_id)
    if creds:
        return await GSCDataService.get_keyword_rankings_live(data.workspace_id, db)
    return await GSCDataService.get_keyword_rankings(data.workspace_id, db)


@read_router.get("/keywords")
def list_keywords(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(KeywordSnapshot).filter(
        KeywordSnapshot.workspace_id == workspace_id
    ).order_by(KeywordSnapshot.clicks.desc()).limit(100).all()

@read_router.get("/opportunities")
def get_opportunities(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    from app.services.gsc_opportunities import build_opportunities
    return build_opportunities(db, workspace_id)


# ═══════════ Live Search Analytics (direct API) ═══════════

@read_router.get("/analytics")
async def get_analytics(
    site_url: str,
    days: int = 28,
    limit: int = 50,
    workspace_id: int = Depends(require_workspace_access),
):
    """Direct GSC search analytics query — real-time data."""
    from app.integrations.gsc_client import get_search_analytics
    return await get_search_analytics(site_url, days=days, row_limit=limit, workspace_id=workspace_id)


@read_router.get("/performance-chart")
async def get_performance_chart_data(
    site_url: str,
    days: int = 28,
    workspace_id: int = Depends(require_workspace_access),
):
    from app.integrations.gsc_client import get_performance_chart, load_credentials
    creds = load_credentials(workspace_id)
    if not creds:
        return {"error": "GSC not connected"}
    return await get_performance_chart(site_url, days=days, workspace_id=workspace_id)


@read_router.get("/top-pages")
async def get_top_pages(
    site_url: str,
    days: int = 28,
    limit: int = 20,
    workspace_id: int = Depends(require_workspace_access),
):
    from app.integrations.gsc_client import get_search_analytics, load_credentials
    creds = load_credentials(workspace_id)
    if not creds:
        return {"error": "GSC not connected"}
    data = await get_search_analytics(site_url, days=days, workspace_id=workspace_id, row_limit=1000)
    if "error" in data:
        return data
    keywords = data.get("keywords", [])
    page_stats = {}
    for kw in keywords:
        url = kw["url"]
        if url not in page_stats:
            page_stats[url] = {"url": url, "clicks": 0, "impressions": 0, "sum_position": 0, "kw_count": 0, "clicks_delta_pct": 0, "prev_clicks": 0}
        page_stats[url]["clicks"] += kw["clicks"]
        page_stats[url]["impressions"] += kw["impressions"]
        page_stats[url]["sum_position"] += (kw["position"] * kw["impressions"])
        page_stats[url]["kw_count"] += 1
        
        current_clicks = kw["clicks"]
        if kw["clicks_delta_pct"] != 0 and current_clicks > 0:
            prev_click_for_kw = current_clicks / (1 + kw["clicks_delta_pct"]/100)
        elif kw["clicks_delta_pct"] == 0 and current_clicks > 0:
            prev_click_for_kw = current_clicks
        else:
            prev_click_for_kw = 0
            
        page_stats[url]["prev_clicks"] += prev_click_for_kw

    pages = []
    for stat in page_stats.values():
        ctr = round((stat["clicks"] / stat["impressions"] * 100), 2) if stat["impressions"] > 0 else 0
        avg_pos = round((stat["sum_position"] / stat["impressions"]), 1) if stat["impressions"] > 0 else 0
        prev = stat["prev_clicks"]
        delta_pct = round(((stat["clicks"] - prev) / prev * 100), 1) if prev > 0 else 0
        pages.append({
            "url": stat["url"],
            "clicks": stat["clicks"],
            "impressions": stat["impressions"],
            "ctr": ctr,
            "position": avg_pos,
            "clicks_delta_pct": delta_pct
        })
    pages.sort(key=lambda x: x["clicks"], reverse=True)
    return {"pages": pages[:limit]}


@read_router.get("/top-keywords")
async def get_top_keywords_route(
    site_url: str,
    days: int = 28,
    limit: int = 10,
    workspace_id: int = Depends(require_workspace_access),
):
    from app.integrations.gsc_client import get_search_analytics, load_credentials
    creds = load_credentials(workspace_id)
    if not creds:
        return {"error": "GSC not connected"}
    data = await get_search_analytics(site_url, days=days, workspace_id=workspace_id, row_limit=100)
    if "error" in data:
        return data
    kws = data.get("keywords", [])
    return {"keywords": kws[:limit]}


@read_router.get("/decay-summary")
def get_decay_summary(
    site_url: str,
    limit: int = 3,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db)
):
    from app.models.gsc_command_center import ContentDecay
    from app.integrations.gsc_client import load_credentials
    creds = load_credentials(workspace_id)
    
    if not creds:
        return {"error": "GSC not connected"}
        
    decays = db.query(ContentDecay).filter(
        ContentDecay.workspace_id == workspace_id,
        ContentDecay.is_resolved == False
    ).order_by(ContentDecay.decay_score.desc()).limit(limit).all()
    
    count = db.query(ContentDecay).filter(ContentDecay.workspace_id == workspace_id, ContentDecay.is_resolved == False).count()
    return {
        "decay_count": count,
        "articles": [
            {
                "url": d.url,
                "keyword": d.keyword,
                "clicks_drop_pct": d.clicks_drop_pct,
                "decay_score": d.decay_score
            } for d in decays
        ]
    }


# ═══════════ Content Decay ═══════════

@router.post("/decay/detect")
async def detect_decay(data: DetectDecayRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    return await ContentDecayService.detect_decay(data.workspace_id, data.site_url, db)


@read_router.get("/decay/list")
def list_decay(workspace_id: int = Depends(require_workspace_access), severity: str = "", db: Session = Depends(get_db)):
    q = db.query(ContentDecay).filter(
        ContentDecay.workspace_id == workspace_id,
        ContentDecay.is_resolved == False,
    )
    if severity:
        q = q.filter(ContentDecay.severity == severity)
    return q.order_by(ContentDecay.decay_score.desc()).all()


@router.post("/decay/resolve")
async def resolve_decay(data: ResolveDecayRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    from datetime import datetime, timezone
    decay = db.query(ContentDecay).filter(ContentDecay.id == data.decay_id).first()
    if not decay:
        return {"error": "Decay record not found"}
    assert_workspace_access(decay.workspace_id, current_user)
    decay.is_resolved = True
    decay.resolved_action = data.action
    decay.resolved_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": decay.id, "status": "resolved", "action": data.action}


# ═══════════ Indexing ═══════════

@router.post("/indexing/submit")
async def submit_url(data: SubmitURLRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    return await GSCIndexingService.submit_url(data.workspace_id, data.url, db)


@router.post("/indexing/bulk-submit")
async def bulk_submit(data: BulkSubmitRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    return await GSCIndexingService.bulk_submit(data.workspace_id, data.urls, db)


@router.post("/indexing/sitemap")
async def submit_sitemap(data: SubmitSitemapRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    return await GSCIndexingService.submit_sitemap(data.workspace_id, data.sitemap_url, db)


@read_router.get("/indexing/history")
async def submission_history(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return await GSCIndexingService.get_submission_history(workspace_id, db)


@read_router.get("/indexing/index-status")
async def index_status(
    site_url: str,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    return await GSCIndexingService.get_index_status(workspace_id, site_url, db)


@read_router.get("/coverage/status")
async def coverage_status(
    site_url: str,
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    return await GSCIndexingService.get_coverage_status(workspace_id, site_url, db)


@read_router.get("/coverage-real")
async def coverage_real(
    site_url: str,
    workspace_id: int = Depends(require_workspace_access),
):
    """Real coverage data from Sitemaps + Search Analytics APIs."""
    from app.integrations.gsc_client import get_coverage_real
    return await get_coverage_real(site_url, workspace_id)


@router.post("/coverage-ai-analysis")
async def coverage_ai_analysis(data: dict, current_user: User = Depends(get_current_active_user)):
    # Coverage AI analysis is a paid/LLM action: require authenticated user and
    # a workspace owner before accepting any site/issues payload.
    workspace_id = data.get("workspace_id")
    if workspace_id is None:
        raise HTTPException(status_code=422, detail="workspace_id bắt buộc")
    assert_workspace_access(workspace_id, current_user)
    """Use Gemini AI to analyze coverage issues and generate fix suggestions."""
    import json
    try:
        from app.core.gemini import get_gemini_model
        model = get_gemini_model(temperature=0.4, json_mode=True)

        issues = data.get("issues", [])
        site_url = data.get("site_url", "")
        health_score = data.get("health_score", 0)
        indexed_count = data.get("indexed_count", 0)
        not_indexed = data.get("not_indexed", 0)
        excluded_urls = data.get("excluded_urls", [])[:10]

        prompt = f"""You are an expert SEO consultant. Analyze this Google Search Console coverage data and provide actionable recommendations.

Site: {site_url}
Health Score: {health_score}%
Indexed: {indexed_count}
Not Indexed: {not_indexed}
Sample excluded URLs: {json.dumps(excluded_urls[:5])}

Issues found:
{json.dumps(issues, indent=2)}

Respond in JSON format:
{{
  "overall_assessment": "1-2 sentence summary of the site's indexing health",
  "priority_actions": [
    {{
      "action": "specific action to take",
      "impact": "HIGH/MEDIUM/LOW",
      "effort": "LOW/MEDIUM/HIGH",
      "details": "step-by-step instructions",
      "estimated_urls_fixed": number
    }}
  ],
  "technical_fixes": [
    {{
      "issue": "technical issue name",
      "solution": "detailed fix instructions",
      "code_example": "optional code snippet"
    }}
  ],
  "content_recommendations": "paragraph of content strategy advice based on coverage gaps"
}}"""

        response = model.generate_content(prompt)
        result = json.loads(response.text)
        return {"success": True, "analysis": result}
    except Exception as e:
        logger.error("Coverage AI analysis error: %s", e)
        return {"success": False, "error": str(e)}


@read_router.get("/keywords/serp-features")
async def detect_serp_features(
    site_url: str,
    workspace_id: int = Depends(require_workspace_access),
):
    """Detect SERP features for top keywords using Search Analytics dimensions."""
    from app.integrations.gsc_client import get_gsc_service, resolve_gsc_property
    from datetime import datetime, timedelta
    service = get_gsc_service(workspace_id)
    if not service:
        return {"error": "GSC not connected", "keywords": []}

    # Mọi call GSC phải đi qua resolve_gsc_property() (bare / trailing-slash /
    # sc-domain:) — site_url lưu trong DB có thể không khớp đúng format property
    # đã verify, và .execute() của googleapiclient raise 403 thẳng. Cùng pattern
    # với /daily-report bên dưới.
    try:
        site_url = resolve_gsc_property(service, site_url)
    except Exception as e:
        logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
        return {
            "error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}",
            "keywords": [],
        }

    end_date = datetime.now() - timedelta(days=3)
    start_date = end_date - timedelta(days=28)

    try:
        # Fetch keywords with searchAppearance dimension
        resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "dimensions": ["query", "searchAppearance"],
                "rowLimit": 5000,
                "type": "web",
            },
        ).execute()

        # Aggregate by keyword
        kw_features: dict = {}
        for row in resp.get("rows", []):
            query = row["keys"][0]
            appearance = row["keys"][1]
            if query not in kw_features:
                kw_features[query] = {
                    "keyword": query,
                    "features": [],
                    "clicks": 0,
                    "impressions": 0,
                }
            kw_features[query]["features"].append(appearance)
            kw_features[query]["clicks"] += row.get("clicks", 0)
            kw_features[query]["impressions"] += row.get("impressions", 0)

        # Sort by impressions
        results = sorted(kw_features.values(), key=lambda x: x["impressions"], reverse=True)
        return {"keywords": results[:200], "total": len(results)}
    except Exception as e:
        logger.error("SERP features error: %s", e)
        return {"error": str(e), "keywords": []}


@router.post("/wordpress/auto-submit")
async def wordpress_auto_submit(data: dict, db: Session = Depends(get_db), current_user: User = Depends(require_platform_admin)):
    # Indexing API cần scope `indexing` (quyền ghi) — không có trong kết nối Google chỉ đọc
    # của khách và đã bỏ khỏi gói SaaS (quyết định 13/10): chỉ quản trị Mắt Bão.
    """Webhook for WordPress — auto-submit new/updated posts to Indexing API."""
    try:
        url = data.get("url", "")
        action = data.get("action", "URL_UPDATED")  # URL_UPDATED or URL_DELETED
        site_url = data.get("site_url", "")
        workspace_id = data.get("workspace_id", 1)
        assert_workspace_access(workspace_id, current_user)

        if not url:
            return {"error": "URL is required"}

        from app.integrations.gsc_client import get_gsc_service
        service = get_gsc_service(workspace_id)
        if not service:
            return {"error": "GSC not connected"}

        # Submit to Indexing API — use KeyManager instead of direct file read
        from googleapiclient.discovery import build
        from google.oauth2.credentials import Credentials
        from app.core.key_manager import key_manager
        from app.integrations.gsc_client import GSC_SCOPES

        token_data = key_manager.load_token(workspace_id)
        if not token_data:
            return {"error": "GSC credentials not found for workspace"}
        creds = Credentials(
            token=token_data.get("token"),
            refresh_token=token_data.get("refresh_token"),
            token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=token_data.get("client_id"),
            client_secret=token_data.get("client_secret"),
            scopes=GSC_SCOPES,
        )
        indexing_service = build("indexing", "v3", credentials=creds)
        indexing_service.urlNotifications().publish(
            body={"url": url, "type": action}
        ).execute()
        submission = IndexSubmission(
            workspace_id=workspace_id,
            url=url,
            status="submitted",
            response_code=200,
        )
        db.add(submission)
        db.commit()
        logger.info("WordPress auto-submit: %s (%s)", url, action)
        return {"success": True, "url": url, "action": action}
    except Exception as e:
        logger.error("WordPress auto-submit error: %s", e)
        return {"error": str(e)}


@read_router.get("/daily-report")
async def daily_report(
    site_url: str,
    workspace_id: int = Depends(require_workspace_access),
):
    """Generate a daily GSC performance report with AI summary."""
    import json
    from datetime import datetime, timedelta
    try:
        from app.integrations.gsc_client import (
            get_gsc_service, get_all_pages, get_coverage_real, resolve_gsc_property,
        )

        service = get_gsc_service(workspace_id)
        if not service:
            return {"error": "GSC not connected"}

        try:
            site_url = resolve_gsc_property(service, site_url)
        except Exception as e:
            logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
            return {"error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}"}

        end_date = datetime.now() - timedelta(days=3)
        start_date = end_date - timedelta(days=6)  # 7 days inclusive: end_date - 6
        prev_end = start_date - timedelta(days=1)
        prev_start = prev_end - timedelta(days=6)  # Previous 7 days

        # Current period Top Keywords
        resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "dimensions": ["query"],
                "rowLimit": 50,
                "type": "web",
            },
        ).execute()

        # Exact Site Totals - Current
        total_current_req = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d"),
                "type": "web",
            },
        ).execute()

        # Exact Site Totals - Previous
        total_prev_req = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": prev_start.strftime("%Y-%m-%d"),
                "endDate": prev_end.strftime("%Y-%m-%d"),
                "type": "web",
            },
        ).execute()

        # Aggregate exact metrics
        cur_totals = total_current_req.get("rows", [{}])[0] if total_current_req.get("rows") else {}
        prev_totals = total_prev_req.get("rows", [{}])[0] if total_prev_req.get("rows") else {}

        current_clicks = cur_totals.get("clicks", 0)
        current_impr = cur_totals.get("impressions", 0)
        prev_clicks = prev_totals.get("clicks", 0)
        prev_impr = prev_totals.get("impressions", 0)

        top_kw = [{"keyword": r["keys"][0], "clicks": r["clicks"], "impressions": r["impressions"]} for r in resp.get("rows", [])[:10]]

        # Coverage
        coverage = await get_coverage_real(site_url, workspace_id)

        report = {
            "generated_at": datetime.now().isoformat(),
            "period": f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}",
            "site_url": site_url,
            "metrics": {
                "clicks": current_clicks,
                "impressions": current_impr,
                "clicks_change": round(((current_clicks - prev_clicks) / max(prev_clicks, 1)) * 100, 1),
                "impressions_change": round(((current_impr - prev_impr) / max(prev_impr, 1)) * 100, 1),
            },
            "top_keywords": top_kw,
            "coverage_health": coverage.get("health_score", 0),
            "indexed_count": coverage.get("indexed_count", 0),
            "issues_count": len(coverage.get("issues", [])),
        }

        # AI summary
        try:
            from app.core.gemini import get_gemini_model
            model = get_gemini_model(temperature=0.5, json_mode=True)
            prompt = f"""Generate a concise daily SEO report summary for {site_url}.

Metrics this week vs last week:
- Clicks: {current_clicks} ({report['metrics']['clicks_change']:+.1f}%)
- Impressions: {current_impr} ({report['metrics']['impressions_change']:+.1f}%)
- Coverage Health: {coverage.get('health_score', 0)}%
- Indexed: {coverage.get('indexed_count', 0)}
- Issues: {len(coverage.get('issues', []))}

Top keywords: {json.dumps(top_kw[:5])}

Respond JSON:
{{"summary": "2-3 sentence executive summary", "action_items": ["action 1", "action 2", "action 3"], "trend": "UP/DOWN/STABLE"}}"""

            ai_resp = model.generate_content(prompt)
            report["ai_summary"] = json.loads(ai_resp.text)
        except Exception as e:
            report["ai_summary"] = {"summary": f"AI unavailable: {e}", "action_items": [], "trend": "STABLE"}

        return report
    except Exception as e:
        logger.error("Daily report error: %s", e)
        return {"error": str(e)}

# ═══════════ GSC Accounts ═══════════

@router.post("/accounts/connect")
async def connect_gsc(data: ConnectGSCRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    account = GSCAccount(
        workspace_id=data.workspace_id,
        alias=data.alias, site_url=data.site_url,
        is_active=True,
    )
    db.add(account)
    db.commit()
    db.refresh(account)
    return {"id": account.id, "alias": data.alias, "status": "connected"}


@router.get("/accounts")
def list_accounts(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(GSCAccount).filter(
        GSCAccount.workspace_id == workspace_id
    ).all()

