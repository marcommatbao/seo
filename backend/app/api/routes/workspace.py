"""
GenSeo AI — Workspace API Routes  ★  v5.0
============================================
CRUD for multi-site workspace management.
"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.workspace import Workspace
from app.models.auth import User
from app.config import get_settings
from app.core.audit import audit_action
from app.middleware.auth_middleware import (
    require_admin, require_mfa_if_admin, require_workspace_access, get_current_active_user,
    assert_workspace_access,
)
from app.core.tenant import account_workspace_filter, user_account_id
from app.models.account import INTERNAL_ACCOUNT_ID
from app.services.plan_limits import check_or_raise


class _AccountScope:
    """Đối tượng tối giản để dùng account_workspace_filter với một account_id cụ thể."""
    role = "admin"

    def __init__(self, account_id: int):
        self.account_id = account_id


from app.schemas.workspace import (
    PublishingPermissionRequest,
    WorkspaceCreate,
    WorkspaceDashboard,
    WorkspaceResponse,
    WorkspaceTestConnection,
    WorkspaceUpdate,
)

logger = logging.getLogger(__name__)

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════

URL_FIELDS = ("site_url", "wp_api_url", "nextjs_api_url", "news_api_url")


def _normalize_url_field(value: Optional[str]) -> Optional[str]:
    """Add the scheme a pasted host is missing.

    "cms-backend.matbao.in" reached httpx verbatim and came back as
    "Request URL is missing an 'http://' or 'https://' protocol" — a message
    that tells the user nothing about which field to fix.
    """
    if not value:
        return value
    v = value.strip()
    if not v:
        return v
    if "://" in v and not v.lower().startswith(("http://", "https://")):
        # file://, gopher://… would reach curl in wp_publisher verbatim.
        raise HTTPException(status_code=400, detail="URL chỉ được dùng http:// hoặc https://")
    if not v.lower().startswith(("http://", "https://")):
        v = "https://" + v.lstrip("/")
    return v.rstrip("/")


def _ws_to_response(ws: Workspace) -> WorkspaceResponse:
    """Convert SQLAlchemy model to Pydantic response (mask secrets)."""
    platform = getattr(ws, "platform_type", "wordpress") or "wordpress"
    return WorkspaceResponse(
        id=ws.id,
        name=ws.name,
        site_url=ws.site_url,
        platform_type=platform,
        # Headless-CMS reads are public, so a URL alone counts as configured
        # there; the Next.js publish path still needs both.
        nextjs_configured=bool(
            getattr(ws, "nextjs_api_url", None)
            and (platform == "cms_headless" or getattr(ws, "nextjs_api_key", None))
        ),
        nextjs_api_url=getattr(ws, "nextjs_api_url", None),
        public_url_pattern=getattr(ws, "public_url_pattern", None),
        wp_api_url=getattr(ws, "wp_api_url", None),
        news_api_url=getattr(ws, "news_api_url", None),
        news_configured=bool(getattr(ws, "news_api_key", None)),
        news_default_machuyenmuc=getattr(ws, "news_default_machuyenmuc", None),
        news_default_servicetype=getattr(ws, "news_default_servicetype", None),
        wp_username=ws.wp_username,
        wp_connected=bool(ws.wp_username and ws.wp_app_password),
        wp_app_password_set=bool(ws.wp_app_password),
        cms_username=getattr(ws, 'cms_username', None),
        cms_password_set=bool(getattr(ws, 'cms_password', None)),
        cms_default_category_id=getattr(ws, 'cms_default_category_id', None),
        seo_plugin=ws.seo_plugin or "rankmath",
        gsc_property=ws.gsc_property,
        niche=ws.niche,
        language=ws.language or "vi",
        timezone=ws.timezone or "Asia/Ho_Chi_Minh",
        brand_colors=ws.brand_colors,
        telegram_configured=bool(ws.telegram_bot_token and ws.telegram_chat_id),
        gemini_image_configured=bool(get_settings().GEMINI_API_KEY),
        ga4_property_id=ws.ga4_property_id,
        google_connection_id=getattr(ws, "google_connection_id", None),
        ga4_credentials_json="configured" if ws.ga4_credentials_json else None,
        revenue_config=ws.revenue_config,
        industry=ws.industry,
        monthly_target=ws.monthly_target or 0,
        published_count=ws.published_count or 0,
        pending_count=ws.pending_count or 0,
        avg_seo_score=ws.avg_seo_score or 0,
        is_active=ws.is_active,
        publishing_enabled=ws.publishing_enabled,
        geo_scan_enabled=getattr(ws, "geo_scan_enabled", False) or False,
        created_at=ws.created_at,
        updated_at=ws.updated_at,
    )


# ══════════════════════════════════════════════════════════════════════
#  CRUD Endpoints
# ══════════════════════════════════════════════════════════════════════

@router.get("/", response_model=WorkspaceDashboard)
def list_workspaces(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user), include_inactive: bool = False):
    """Dashboard tổng hợp tất cả workspaces."""
    # Aggregates cover the returned scope. Default remains active-only.
    if include_inactive and current_user.role not in ("admin", "superadmin"):
        raise HTTPException(status_code=403, detail="Chỉ quản trị viên được xem workspace vô hiệu hóa")
    query = db.query(Workspace)
    if not include_inactive:
        query = query.filter(Workspace.is_active == True)
    # SaaS Phase 1: chỉ website của khách mình (superadmin thấy tất cả).
    # editor/viewer được gán workspace_ids cụ thể thì chỉ thấy các website đó.
    query = account_workspace_filter(query, Workspace, current_user)
    if current_user.role not in ("admin", "superadmin") and current_user.workspace_ids:
        query = query.filter(Workspace.id.in_(current_user.workspace_ids))
    workspaces = query.order_by(Workspace.id).all()
    return WorkspaceDashboard(
        total_workspaces=len(workspaces),
        active_workspaces=sum(1 for w in workspaces if w.is_active),
        total_published_month=sum(w.published_count or 0 for w in workspaces),
        total_pending=sum(w.pending_count or 0 for w in workspaces),
        workspaces=[_ws_to_response(w) for w in workspaces],
    )


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
def get_workspace(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Lấy thông tin 1 workspace."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")
    return _ws_to_response(ws)


@router.post("/", response_model=WorkspaceResponse, status_code=201)
@audit_action("CREATE_WORKSPACE", "workspace",
              get_entity_id=lambda r, **kw: str(r.id) if hasattr(r, "id") else None,
              get_entity_name=lambda r, **kw: getattr(r, "name", None))
def create_workspace(
    data: WorkspaceCreate,
    account_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Tạo workspace mới trong tài khoản (khách) của người tạo.

    - admin của khách: luôn tạo trong khách của mình (2FA khuyến khích, không bắt buộc).
    - superadmin: chọn khách bằng ?account_id= (mặc định nội bộ). Quản trị Mắt Bão cần phiên 2FA.
    """
    require_mfa_if_admin(current_user)  # superadmin + admin nội bộ; admin của khách được miễn
    if current_user.role == "superadmin":
        target_account = account_id or INTERNAL_ACCOUNT_ID
    else:
        target_account = user_account_id(current_user)
    check_or_raise(db, target_account, "websites")

    site_url = _normalize_url_field(data.site_url) or ""
    # Trùng URL chỉ tính trong CÙNG khách — trước đây so toàn bảng, nên khách B
    # thêm URL khách A từng xoá sẽ "hồi sinh" và chiếm cả dữ liệu lẫn mật khẩu WP của A.
    existing = (
        account_workspace_filter(db.query(Workspace), Workspace, _AccountScope(target_account))
        .filter(Workspace.site_url == site_url)
        .with_for_update().populate_existing().first()
    )
    
    if existing:
        if existing.is_active:
            raise HTTPException(status_code=400, detail=f"Site URL đã tồn tại: {data.site_url}")
        else:
            # Re-activate soft-deleted workspace
            existing.name = data.name
            existing.public_url_pattern = data.public_url_pattern
            existing.wp_api_url = _normalize_url_field(data.wp_api_url)
            existing.wp_username = data.wp_username
            existing.wp_app_password = data.wp_app_password
            existing.seo_plugin = data.seo_plugin
            existing.gsc_property = data.gsc_property
            existing.niche = data.niche
            existing.language = data.language
            existing.timezone = data.timezone
            existing.brand_colors = data.brand_colors
            existing.telegram_bot_token = data.telegram_bot_token
            existing.telegram_chat_id = data.telegram_chat_id
            existing.nano_banana_api_key = data.nano_banana_api_key
            existing.nano_banana_project_id = data.nano_banana_project_id
            existing.monthly_target = data.monthly_target
            existing.publishing_enabled = False
            existing.is_active = True
            db.commit()
            db.refresh(existing)
            logger.info("Workspace reactivated and updated: %s (%s)", existing.name, existing.site_url)
            return _ws_to_response(existing)

    ws = Workspace(
        name=data.name,
        site_url=site_url,
        platform_type=data.platform_type or "wordpress",
        nextjs_api_url=_normalize_url_field(data.nextjs_api_url),
        nextjs_api_key=data.nextjs_api_key,
        public_url_pattern=data.public_url_pattern,
        wp_api_url=_normalize_url_field(data.wp_api_url),
        cms_username=data.cms_username,
        cms_password=data.cms_password,
        cms_default_category_id=data.cms_default_category_id,
        wp_username=data.wp_username,
        wp_app_password=data.wp_app_password,
        seo_plugin=data.seo_plugin,
        gsc_property=data.gsc_property,
        niche=data.niche,
        language=data.language,
        timezone=data.timezone,
        brand_colors=data.brand_colors,
        telegram_bot_token=data.telegram_bot_token,
        telegram_chat_id=data.telegram_chat_id,
        nano_banana_api_key=data.nano_banana_api_key,
        nano_banana_project_id=data.nano_banana_project_id,
        monthly_target=data.monthly_target,
        is_active=True,
        account_id=target_account,
    )
    db.add(ws)
    db.commit()
    db.refresh(ws)
    logger.info("Workspace created: %s (%s)", ws.name, ws.site_url)
    return _ws_to_response(ws)


@router.patch("/{workspace_id}", response_model=WorkspaceResponse, dependencies=[Depends(require_admin), Depends(require_mfa_if_admin)])
@audit_action("UPDATE_WORKSPACE", "workspace",
              get_entity_id=lambda r, **kw: str(kw.get("workspace_id", "")),
              get_entity_name=lambda r, **kw: getattr(r, "name", None))
def update_workspace(data: WorkspaceUpdate, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    # require_workspace_access: admin chỉ sửa được website CỦA KHÁCH MÌNH (trước đây sửa được mọi website)
    """Cập nhật workspace (partial update)."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).with_for_update().populate_existing().first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if key in URL_FIELDS and value:
            value = _normalize_url_field(value)
        update_data[key] = value
    from app.services.publication_permission import apply_workspace_changes
    apply_workspace_changes(ws, update_data)

    from sqlalchemy.exc import IntegrityError
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Website này đã có trong tài khoản")
    db.refresh(ws)
    logger.info("Workspace updated: %s", ws.name)
    return _ws_to_response(ws)


@router.post("/{workspace_id}/publishing-permission", response_model=WorkspaceResponse,
             dependencies=[Depends(require_admin), Depends(require_mfa_if_admin)])
@audit_action("SET_WORKSPACE_PUBLISHING_PERMISSION", "workspace",
              get_entity_id=lambda r, **kw: str(kw.get("workspace_id", "")))
def set_workspace_publishing_permission(data: PublishingPermissionRequest,
        workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user)):
    from app.services.publication_permission import assert_publication_admin_mfa, set_publication_permission
    assert_publication_admin_mfa(current_user)
    return _ws_to_response(set_publication_permission(db, workspace_id, data))


@router.delete("/{workspace_id}", dependencies=[Depends(require_admin), Depends(require_mfa_if_admin)])
@audit_action("DELETE_WORKSPACE", "workspace",
              get_entity_id=lambda r, **kw: str(kw.get("workspace_id", "")))
def delete_workspace(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    # require_workspace_access: admin chỉ xoá được website CỦA KHÁCH MÌNH (trước đây xoá được mọi website)
    """Soft delete workspace (set is_active=False)."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).with_for_update().populate_existing().first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")
    ws.publishing_enabled = False
    ws.is_active = False
    db.commit()
    return {"success": True, "message": f"Workspace '{ws.name}' đã bị vô hiệu hóa"}


@router.post("/{workspace_id}/test-connection", response_model=WorkspaceTestConnection)
async def test_workspace_connection(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Test kết nối platform (WordPress hoặc Next.js) + Telegram cho workspace."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    platform = getattr(ws, "platform_type", "wordpress") or "wordpress"
    result = WorkspaceTestConnection(workspace_id=workspace_id, platform_type=platform)

    if platform == "nextjs":
        # Test Next.js connection
        nextjs_url = getattr(ws, "nextjs_api_url", None)
        nextjs_key = getattr(ws, "nextjs_api_key", None)
        if nextjs_url and nextjs_key:
            try:
                from app.services.nextjs_publisher_service import test_nextjs_connection
                nj_result = await test_nextjs_connection(nextjs_url, nextjs_key)
                result.nextjs_connected = nj_result.get("success", False)
                result.nextjs_error = nj_result.get("error") if not nj_result.get("success") else None
            except Exception as e:
                result.nextjs_connected = False
                result.nextjs_error = str(e)
        else:
            result.nextjs_error = "Next.js API URL và API Key chưa được cấu hình"
    elif platform == "cms_headless":
        # Read-only CMS: config lives in the nextjs_* columns, so the result is
        # reported through the same fields the UI already renders for Next.js.
        base_url = getattr(ws, "nextjs_api_url", None)
        if base_url:
            try:
                from app.services.cms_headless_service import test_cms_connection
                cv = await test_cms_connection(base_url, getattr(ws, "nextjs_api_key", None))
                result.nextjs_connected = cv.get("success", False)
                result.nextjs_error = cv.get("error") if not cv.get("success") else None
            except Exception as e:
                result.nextjs_connected = False
                result.nextjs_error = str(e)
        else:
            result.nextjs_error = "Chưa cấu hình URL API của CMS"
    elif platform == "matbao_news":
        # Test matbao.net News (Tin tức) connection
        news_key = getattr(ws, "news_api_key", None)
        try:
            from app.services.news_publisher_service import test_news_connection, DEFAULT_NEWS_API_URL
            news_url = getattr(ws, "news_api_url", None) or DEFAULT_NEWS_API_URL
            nv = await test_news_connection(news_url, news_key or "")
            result.news_connected = nv.get("success", False)
            result.news_error = nv.get("error") if not nv.get("success") else None
        except Exception as e:
            result.news_connected = False
            result.news_error = str(e)

    # ── WordPress, on every platform ──────────────────────────────────
    # Internal Links and SEO auto-fix talk to WordPress regardless of
    # platform_type, so this test must not be locked behind it: a
    # cms_headless workspace used to have no way to check its WordPress
    # credentials, which is exactly what a 403 on write needs verifying.
    if ws.wp_username and ws.wp_app_password and ws.wp_base_url:
        try:
            from app.services.wordpress_client import WordPressClient
            client = WordPressClient(
                site_url=ws.wp_base_url,
                username=ws.wp_username,
                app_password=ws.wp_app_password,
                seo_plugin=ws.seo_plugin or "rankmath",
            )
            wp_result = await client.test_connection()
            result.wp_connected = wp_result.get("connected", False)
            result.wp_user = wp_result.get("user")
            result.wp_error = wp_result.get("error")
        except Exception as e:
            result.wp_connected = False
            result.wp_error = str(e)

    # Test Telegram (chung cho cả 2 platform)
    if ws.telegram_bot_token and ws.telegram_chat_id:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"https://api.telegram.org/bot{ws.telegram_bot_token}/getMe"
                )
                if resp.status_code == 200:
                    result.telegram_connected = True
                else:
                    result.telegram_error = f"HTTP {resp.status_code}"
        except Exception as e:
            result.telegram_error = str(e)

    return result


@router.get("/{workspace_id}/wp-posts")
async def list_wp_posts(
    workspace_id: int = Depends(require_workspace_access),
    page: int = 1,
    per_page: int = 20,
    search: str = "",
    category_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """Lấy danh sách bài viết từ WordPress site (published, server-side pagination)."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    if not ws.wp_username or not ws.wp_app_password:
        raise HTTPException(status_code=400, detail="WordPress username/app password chưa được cấu hình")

    try:
        from app.services.wordpress_client import WordPressClient
        client = WordPressClient(
            site_url=ws.wp_base_url,
            username=ws.wp_username,
            app_password=ws.wp_app_password,
            seo_plugin=ws.seo_plugin or "rankmath",
        )
        result = await client.list_posts(
            page=page,
            per_page=per_page,
            search=search,
            category_id=category_id,
        )
        return {"success": True, "workspace_id": workspace_id, **result}
    except Exception as e:
        logger.error("list_wp_posts error workspace %s: %s", workspace_id, e)
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/{workspace_id}/wp-categories")
async def list_wp_categories(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Lấy tất cả categories từ WordPress site."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    if not ws.wp_username or not ws.wp_app_password:
        raise HTTPException(status_code=400, detail="WordPress chưa được cấu hình")

    try:
        from app.services.wordpress_client import WordPressClient
        client = WordPressClient(
            site_url=ws.wp_base_url,
            username=ws.wp_username,
            app_password=ws.wp_app_password,
            seo_plugin=ws.seo_plugin or "rankmath",
        )
        categories = await client.list_categories()
        return {"success": True, "categories": categories}
    except Exception as e:
        logger.error("list_wp_categories error workspace %s: %s", workspace_id, e)
        raise HTTPException(status_code=502, detail=str(e))


# ── matbao.net News: mirror published rows into Article Manager ────────

_NEWS_CAT = {1: "Tin công ty", 2: "Tin công nghệ", 3: "Thông báo"}


@router.get("/{workspace_id}/news-posts")
async def list_news_posts(
    workspace_id: int = Depends(require_workspace_access),
    page: int = 1,
    per_page: int = 20,
    search: str = "",
    category_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """Kéo bài đã đăng từ matbao.net News API → cùng shape với /wp-posts."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")
    if not getattr(ws, "news_api_key", None):
        raise HTTPException(status_code=400, detail="News API key chưa được cấu hình")

    from app.services.news_publisher_service import list_news, DEFAULT_NEWS_API_URL
    res = await list_news(
        ws.news_api_url or DEFAULT_NEWS_API_URL, ws.news_api_key,
        page=page, pagesize=per_page, search=search or None, machuyenmuc=category_id,
    )
    if not res.get("success"):
        raise HTTPException(status_code=502, detail=res.get("error", "Lỗi gọi News API"))

    total = res["total"]
    posts = []
    for it in res["items"]:
        cat = it.get("machuyenmuc")
        views = it.get("luotxem") or 0
        posts.append({
            "id": it.get("id"),
            "title": it.get("tieude") or "",
            "slug": "",
            "link": it.get("link") or "",
            "date": it.get("ngaytao") or "",
            "modified": it.get("ngaysua") or it.get("ngaytao") or "",
            "categories": [_NEWS_CAT[cat]] if cat in _NEWS_CAT else [],
            "category_ids": [cat] if cat else [],
            "tags": [],
            "featured_image": it.get("hinhanh"),
            "word_count": 0,
            "excerpt": f"{views:,} lượt xem" if views else "",
            "seo_score": None,
            "focus_keyword": "",
            "meta_title": it.get("tieude") or "",
            "meta_description": "",
        })
    total_pages = max(1, (total + per_page - 1) // per_page) if per_page else 1
    return {"success": True, "workspace_id": workspace_id, "posts": posts, "total": total, "total_pages": total_pages}


@router.get("/{workspace_id}/news-categories")
async def list_news_categories(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """3 chuyên mục News (1/2/3) + số bài mỗi mục (totalRecord theo machuyenmuc)."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")
    if not getattr(ws, "news_api_key", None):
        return {"success": True, "categories": []}

    from app.services.news_publisher_service import list_news, DEFAULT_NEWS_API_URL
    url = ws.news_api_url or DEFAULT_NEWS_API_URL
    cats = []
    for cid, name in _NEWS_CAT.items():
        r = await list_news(url, ws.news_api_key, page=1, pagesize=1, machuyenmuc=cid)
        cats.append({"id": cid, "name": name, "count": r.get("total", 0) if r.get("success") else 0})
    return {"success": True, "categories": cats}


def _cms_base_url(ws) -> str:
    """
    Headless-CMS workspaces store the data API base in nextjs_api_url — these
    sites ARE Next.js front ends, the column just predates the split between
    "site that receives publishes" and "API we read from".
    """
    return getattr(ws, "nextjs_api_url", None) or ""


@router.get("/{workspace_id}/cms-posts")
async def list_cms_posts(
    workspace_id: int = Depends(require_workspace_access),
    page: int = 1,
    per_page: int = 20,
    search: str = "",
    category_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Kéo bài từ headless CMS (VD matbao.in) → cùng shape với /wp-posts."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    base_url = _cms_base_url(ws)
    if not base_url:
        raise HTTPException(
            status_code=400,
            detail="Chưa cấu hình URL API của CMS cho workspace này.",
        )

    from app.services.cms_headless_service import (
        list_cms_articles, list_cms_categories, to_post_shape,
    )

    api_key = getattr(ws, "nextjs_api_key", None)
    res = await list_cms_articles(
        base_url, api_key,
        page=page, per_page=per_page,
        search=search or None, category_id=category_id,
    )
    if not res.get("success"):
        raise HTTPException(status_code=502, detail=res.get("error", "Lỗi gọi API CMS"))

    # Articles carry category ids only; resolve names once per page so the
    # table shows "Tin tức" rather than a raw ObjectId.
    cats = await list_cms_categories(base_url, api_key)
    names = {
        c.get("_id"): c.get("name") or ""
        for c in (cats.get("items") or [])
        if c.get("_id")
    }

    posts = [to_post_shape(it, names) for it in res["items"]]
    return {
        "success": True,
        "workspace_id": workspace_id,
        "posts": posts,
        "total": res["total"],
        "total_pages": res["total_pages"],
    }


@router.get("/{workspace_id}/cms-categories")
async def list_cms_post_categories(
    workspace_id: int = Depends(require_workspace_access),
    db: Session = Depends(get_db),
):
    """Chuyên mục của headless CMS + số bài mỗi mục."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    base_url = _cms_base_url(ws)
    if not base_url:
        return {"success": True, "categories": []}

    from app.services.cms_headless_service import list_cms_categories, count_cms_articles

    api_key = getattr(ws, "nextjs_api_key", None)
    res = await list_cms_categories(base_url, api_key)
    if not res.get("success"):
        return {"success": True, "categories": []}

    cats = []
    for c in res["items"]:
        cid = c.get("_id")
        if not cid:
            continue
        cats.append({
            "id": cid,
            "name": c.get("name") or "",
            "count": await count_cms_articles(base_url, api_key, cid),
        })
    return {"success": True, "categories": cats}


@router.post("/{workspace_id}/pull-articles")
async def pull_articles(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """
    Kéo danh sách bài viết từ Next.js site về GenSeo AI.
    Chỉ hoạt động với workspace có platform_type = 'nextjs'.
    """
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    platform = getattr(ws, "platform_type", "wordpress") or "wordpress"
    if platform != "nextjs":
        raise HTTPException(
            status_code=400,
            detail="Pull articles chỉ hỗ trợ workspace có platform_type = 'nextjs'"
        )

    nextjs_url = getattr(ws, "nextjs_api_url", None)
    nextjs_key = getattr(ws, "nextjs_api_key", None)
    if not nextjs_url or not nextjs_key:
        raise HTTPException(status_code=400, detail="Next.js API URL và API Key chưa được cấu hình")

    try:
        from app.services.nextjs_publisher_service import pull_posts_from_nextjs
        result = await pull_posts_from_nextjs(nextjs_url, nextjs_key, page=1, limit=100)
        if not result.get("success"):
            raise HTTPException(status_code=502, detail=result.get("error", "Pull failed"))
        return {
            "success": True,
            "workspace_id": workspace_id,
            "site_url": ws.site_url,
            "total": result.get("total", 0),
            "posts": result.get("posts", []),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Pull articles failed for workspace %s: %s", workspace_id, e)
        raise HTTPException(status_code=500, detail=str(e))


# ══════════════════════════════════════════════════════════════════════
#  Revenue Config
# ══════════════════════════════════════════════════════════════════════

from pydantic import BaseModel as PydanticBaseModel


class RevenueConfigRequest(PydanticBaseModel):
    workspace_id: int
    industry: str = ""
    revenue_config: dict  # {"form_lien_he": 500000, "dang_ky_tu_van": 1000000, ...}


@router.post("/revenue-config")
def save_revenue_config(
    data: RevenueConfigRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Lưu cấu hình giá trị chuyển đổi cho workspace."""
    import json
    assert_workspace_access(data.workspace_id, current_user)
    ws = db.query(Workspace).filter(Workspace.id == data.workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    ws.revenue_config = json.dumps(data.revenue_config)
    ws.industry = data.industry
    db.commit()
    return {
        "success": True,
        "message": f"Đã lưu cấu hình revenue cho {ws.name}",
        "workspace_id": ws.id,
    }


@router.post("/{workspace_id}/detect-seo-plugin")
async def detect_seo_plugin(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """
    Probe the WordPress REST API to detect which SEO plugin is active
    (Rank Math vs Yoast SEO), then persist the result on the workspace.

    Detection logic:
      1. GET {site_url}/wp-json/rankmath/v1/getHead?url={site_url}  → 200 = RankMath
      2. GET {site_url}/wp-json/yoast/v1/get_head?url={site_url}    → 200 = Yoast
      3. Neither responds with 200 → plugin unknown, leave existing setting.
    """
    import httpx
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace không tồn tại")

    # Two different addresses on a headless site: the REST API lives on the
    # WordPress host, while `url=` must be a real page on the public site —
    # that is what RankMath/Yoast are being asked to render a head for.
    site = ws.wp_base_url
    probe_url = (ws.site_url or "").rstrip("/") or site
    if not site:
        raise HTTPException(status_code=400, detail="Workspace chưa có site_url")

    detected: str | None = None
    try:
        async with httpx.AsyncClient(timeout=10, verify=False, follow_redirects=True) as hc:
            # Primary: discover via wp-json namespace list (works regardless of specific
            # endpoint availability — namespace presence = plugin is active).
            ns_resp = await hc.get(f"{site}/wp-json/")
            if ns_resp.status_code == 200:
                try:
                    namespaces: list = ns_resp.json().get("namespaces", [])
                    if any(n.startswith("rankmath") for n in namespaces):
                        detected = "rankmath"
                    elif any(n.startswith("yoast") for n in namespaces):
                        detected = "yoast"
                except Exception:
                    pass

            # Fallback: probe specific endpoints (older WP or CDN-cached index)
            if not detected:
                rm = await hc.get(f"{site}/wp-json/rankmath/v1/getHead", params={"url": probe_url})
                if rm.status_code == 200:
                    detected = "rankmath"
                else:
                    ys = await hc.get(f"{site}/wp-json/yoast/v1/get_head", params={"url": probe_url})
                    if ys.status_code == 200:
                        detected = "yoast"
    except Exception as exc:
        logger.warning("detect-seo-plugin probe failed for ws=%d: %s", workspace_id, exc)

    if detected:
        ws.seo_plugin = detected
        db.commit()

    return {
        "success": True,
        "detected": detected,
        "seo_plugin": ws.seo_plugin or "rankmath",
        "message": (
            f"Phát hiện {'Rank Math' if detected == 'rankmath' else 'Yoast SEO'} — đã cập nhật workspace."
            if detected else
            "Không phát hiện Rank Math hoặc Yoast SEO trên site (giữ nguyên cấu hình hiện tại)."
        ),
    }


@router.post("/revenue-config/batch")
def save_revenue_config_batch(
    items: list[RevenueConfigRequest],
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Lưu cấu hình revenue cho nhiều workspaces cùng lúc."""
    import json
    for data in items:
        assert_workspace_access(data.workspace_id, current_user)
    results = []
    for data in items:
        ws = db.query(Workspace).filter(Workspace.id == data.workspace_id).first()
        if not ws:
            results.append({"workspace_id": data.workspace_id, "success": False, "error": "Not found"})
            continue
        ws.revenue_config = json.dumps(data.revenue_config)
        ws.industry = data.industry
        results.append({"workspace_id": data.workspace_id, "success": True, "name": ws.name})
    db.commit()
    return {"success": True, "results": results}
