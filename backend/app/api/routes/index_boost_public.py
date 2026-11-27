"""Nguồn CÔNG KHAI của tính năng Ép index cho website không phải WordPress (không cần đăng nhập).

Truy cập theo `public_token` khó đoán của từng website. Chỉ trả URL thuộc chính website đó và
khoá IndexNow (vốn công khai theo chuẩn IndexNow). Không lộ dữ liệu nào khác.
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from sqlalchemy.orm import Session

from app.middleware.auth_middleware import get_db
from app.models.index_boost import IndexBoostConfig
from app.services import index_boost_setup as setup

router = APIRouter()
_CACHE = {"Cache-Control": "public, max-age=300", "X-Robots-Tag": "noindex"}


def _cfg(db: Session, token: str) -> IndexBoostConfig:
    if not token or len(token) < 20 or len(token) > 48:
        raise HTTPException(404, "Không tìm thấy")
    cfg = db.query(IndexBoostConfig).filter(IndexBoostConfig.public_token == token).first()
    if cfg is None:
        raise HTTPException(404, "Không tìm thấy")
    from app.core.tenant import workspace_owner
    owner = workspace_owner(cfg.workspace_id, db)
    if owner is None or owner[1] not in (None, "trial", "active"):   # khách ngưng dịch vụ → tắt nguồn
        raise HTTPException(404, "Không tìm thấy")
    return cfg


@router.get("/{token}/sitemap.xml")
def sitemap(token: str, db: Session = Depends(get_db)):
    cfg = _cfg(db, token)
    return Response(setup.sitemap_xml(setup.recent_items(db, cfg.workspace_id)),
                    media_type="application/xml", headers={"Cache-Control": "public, max-age=300"})


@router.get("/{token}/hub.json")
def hub_json(token: str, db: Session = Depends(get_db)):
    cfg = _cfg(db, token)
    urls = [u for u, _ in setup.recent_items(db, cfg.workspace_id, 100)]
    return JSONResponse({"urls": urls}, headers={**_CACHE, "Access-Control-Allow-Origin": "*"})


@router.get("/{token}/hub.html", response_class=PlainTextResponse)
def hub_html(token: str, db: Session = Depends(get_db)):
    cfg = _cfg(db, token)
    urls = [u for u, _ in setup.recent_items(db, cfg.workspace_id, 100)]
    return Response(setup.hub_fragment(urls), media_type="text/html; charset=utf-8", headers=_CACHE)


@router.get("/{token}/key.txt", response_class=PlainTextResponse)
def key_txt(token: str, db: Session = Depends(get_db)):
    """Dùng khi website chuyển tiếp (proxy) /<khoá>.txt về GenSeo — vd nginx proxy_pass."""
    cfg = _cfg(db, token)
    return PlainTextResponse(cfg.indexnow_key, headers=_CACHE)
