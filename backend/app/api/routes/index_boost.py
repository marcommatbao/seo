import asyncio
"""Ép index trang trên website của chính khách — xem app/services/index_boost.py."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.middleware.auth_middleware import get_db, require_workspace_access
from app.models.workspace import Workspace
from app.services import index_boost as svc

router = APIRouter()


def _ws(db: Session, workspace_id: int) -> Workspace:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if ws is None:
        raise HTTPException(404, "Không tìm thấy website")
    return ws


def _config_out(ws, cfg, db=None) -> dict:
    from app.services import index_boost_setup as setup
    if db is not None:
        setup.ensure_token(db, cfg)
    platform = cfg.platform or ("wordpress" if svc.wp_on_site(ws) else "other")
    return {
        "platform": platform,
        "platforms": setup.PLATFORMS,
        "wp_auto": svc.wp_on_site(ws),
        "sitemap_verified": cfg.sitemap_verified_at is not None,
        "hub_verified": cfg.hub_verified_at is not None,
        "guide": setup.setup_guide(ws, cfg, platform) if cfg.public_token else None,
        "indexnow_key": cfg.indexnow_key,
        "key_location": svc.key_location(ws, cfg),
        "key_verified": cfg.key_verified_at is not None,
        "key_verified_at": svc._iso(cfg.key_verified_at),
        "key_last_error": cfg.key_last_error,
        "hub_url": cfg.hub_url,
        "hub_auto": svc.wp_on_site(ws),
        "wordpress_connected": bool(ws.wp_username and ws.wp_app_password),
    }


@router.get("/config")
async def get_config(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    ws = _ws(db, workspace_id)
    cfg = svc.get_config(db, ws)
    if not cfg.platform:  # lần đầu: tự nhận diện nền tảng từ trang chủ
        from app.services import index_boost_setup as setup
        cfg.platform = await setup.detect_platform(ws)
        db.commit()
    return _config_out(ws, cfg, db)


class KeyLocationIn(BaseModel):
    key_location: Optional[str] = Field(None, max_length=500)


@router.post("/config/verify-key")
async def verify_key(body: KeyLocationIn, workspace_id: int = Depends(require_workspace_access),
                     db: Session = Depends(get_db)):
    ws = _ws(db, workspace_id)
    cfg = svc.get_config(db, ws)
    cfg.key_location = (body.key_location or "").strip() or None
    db.commit()
    pushed = None
    if cfg.key_location is None and ws.wp_username and ws.wp_app_password:
        ok, detail = await svc.push_wp_key(ws, cfg)   # WordPress + plugin: GenSeo tự đặt khoá
        pushed = {"ok": ok, "detail": detail}
    await svc.verify_key(db, ws, cfg)
    return {**_config_out(ws, cfg, db), "wordpress_push": pushed}


class PlatformIn(BaseModel):
    platform: str = Field(..., max_length=30)


@router.put("/config/platform")
def set_platform(body: PlatformIn, workspace_id: int = Depends(require_workspace_access),
                 db: Session = Depends(get_db)):
    """Khách chọn lại nền tảng nếu nhận diện sai → hướng dẫn đổi theo."""
    from app.services import index_boost_setup as setup
    if body.platform not in setup.PLATFORMS:
        raise HTTPException(400, "Nền tảng không hợp lệ")
    ws = _ws(db, workspace_id)
    cfg = svc.get_config(db, ws)
    cfg.platform = body.platform
    db.commit()
    return _config_out(ws, cfg, db)


class CheckIn(BaseModel):
    hub_url: Optional[str] = Field(None, max_length=500)


@router.post("/config/check-setup")
async def check_setup(body: CheckIn, workspace_id: int = Depends(require_workspace_access),
                      db: Session = Depends(get_db)):
    """Kiểm thật trên website: tệp khoá IndexNow, dòng Sitemap trong robots.txt, trang Bài viết mới."""
    from app.core.rate_limiter import enforce_account_quota
    from app.services import index_boost_setup as setup
    enforce_account_quota("index_boost_check", limit=30, window_seconds=3600)
    ws = _ws(db, workspace_id)
    cfg = svc.get_config(db, ws)
    if cfg.key_location is None and svc.wp_on_site(ws):
        await svc.push_wp_key(ws, cfg)
    checks = await setup.check_setup(db, ws, cfg, body.hub_url)
    return {**_config_out(ws, cfg, db), "checks": checks}


@router.get("/config/key-file", response_class=PlainTextResponse)
def key_file(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Tệp khoá để khách tải về và đặt ở gốc website (website AI / tĩnh)."""
    ws = _ws(db, workspace_id)
    cfg = svc.get_config(db, ws)
    return PlainTextResponse(cfg.indexnow_key, headers={
        "Content-Disposition": f'attachment; filename="{cfg.indexnow_key}.txt"'})


@router.get("/hub-html", response_class=PlainTextResponse)
def hub_html(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Đoạn HTML trang "Bài viết mới" cho website không tự đăng được (Next.js / website AI)."""
    ws = _ws(db, workspace_id)
    return PlainTextResponse(svc.hub_html(svc._recent_boost_urls(db, ws.id)[: svc.HUB_MAX_LINKS]))


class PreflightIn(BaseModel):
    urls: list[str] = Field(..., min_length=1, max_length=50)


@router.post("/preflight")
async def preflight(body: PreflightIn, workspace_id: int = Depends(require_workspace_access),
                    db: Session = Depends(get_db)):
    ws = _ws(db, workspace_id)
    urls = svc.own_urls(ws, body.urls)[:50]
    semaphore = asyncio.Semaphore(5)
    async def check(url):
        async with semaphore:
            return await svc.preflight(url)
    return {"results": await asyncio.gather(*(check(u) for u in urls))}


class RunIn(BaseModel):
    urls: list[str] = Field(..., min_length=1, max_length=svc.MAX_URLS_PER_RUN)


@router.post("/run")
async def run(body: RunIn, workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    from app.core.rate_limiter import enforce_account_quota
    enforce_account_quota("index_boost_run", limit=20, window_seconds=3600)
    ws = _ws(db, workspace_id)
    return await svc.start_run(db, ws, body.urls)


@router.post("/recheck")
async def recheck(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    """Kiểm ngay các URL đã tới hạn kiểm (bình thường lịch nền tự làm mỗi ngày)."""
    ws = _ws(db, workspace_id)
    return {"checked": await svc.recheck_due(db, ws, limit=50)}


@router.get("/report")
def report(run_id: Optional[str] = None, workspace_id: int = Depends(require_workspace_access),
           db: Session = Depends(get_db)):
    return svc.report(db, workspace_id, run_id)
