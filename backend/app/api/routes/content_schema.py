"""
Content Schema (JSON-LD) API
============================
Deterministic schema generation + validation + persistence for articles.
Generation does NOT auto-persist — the editor previews, then PATCHes to save.
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.models.database import get_db
from app.models.article import Article
from app.models.auth import User
from app.models.workspace import Workspace
from app.middleware.auth_middleware import require_workspace_access, assert_workspace_access, get_current_active_user
from app.services import schema_generator_service as schema_svc
from app.services import schema_validation_service as schema_val

router = APIRouter(tags=["Content Schema"])


def _load(db: Session, article_id: str) -> Article:
    art = db.query(Article).filter(Article.id == article_id).first()
    if not art:
        raise HTTPException(status_code=404, detail="Article not found")
    return art


@router.post("/api/v1/content-engine/schema/generate")
def generate_schema(
    article_id: str = Query(...),
    schema_mode: str = Query(None, description="disabled|auto_safe|custom_append_only|custom_override"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Build JSON-LD from the saved article (preview — not persisted)."""
    art = _load(db, article_id)
    assert_workspace_access(art.workspace_id, current_user)
    ws = db.query(Workspace).filter(Workspace.id == art.workspace_id).first()
    mode = schema_mode or getattr(art, "schema_mode", None) or "auto_safe"
    # WordPress site with RankMath/Yoast already emits Article → has_seo_plugin.
    # Next.js (platform_type=='nextjs') has no SEO plugin.
    is_nextjs = bool(ws and getattr(ws, "platform_type", "") == "nextjs")
    has_plugin = (not is_nextjs) and ((getattr(ws, "seo_plugin", "") or "").lower() in ("rankmath", "yoast"))
    result = schema_svc.build_schema(art, ws, schema_mode=mode, has_seo_plugin=has_plugin)
    det = result.get("detected", {})
    result["validation"] = schema_val.assess(
        result["schema_json"], has_seo_plugin=has_plugin,
        faq_count=det.get("faq_count", 0), step_count=det.get("step_count", 0),
    )
    # surface the richer risk (assess may upgrade it)
    result["duplicate_risk"] = result["validation"].get("duplicate_risk", result.get("duplicate_risk", "low"))
    result["seo_plugin"] = (getattr(ws, "seo_plugin", "") or "rankmath") if has_plugin else "none"
    result["platform"] = "nextjs" if is_nextjs else "wordpress"
    return result


@router.post("/api/v1/content-engine/schema/validate")
def validate_schema(
    schema_json: str = Body(..., embed=True),
    has_seo_plugin: bool = Body(False, embed=True),
):
    """Validate a JSON-LD string + duplicate-risk assessment."""
    return schema_val.assess(schema_json, has_seo_plugin=has_seo_plugin)


_WS_SCHEMA_FIELDS = ("schema_enabled", "schema_mode_default", "schema_auto_validate")


@router.get("/api/v1/workspaces/{workspace_id}/schema-settings")
def get_ws_schema_settings(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return {
        "workspace_id": ws.id,
        "schema_enabled": bool(getattr(ws, "schema_enabled", True)),
        "schema_mode_default": getattr(ws, "schema_mode_default", None) or "auto_safe",
        "schema_auto_validate": bool(getattr(ws, "schema_auto_validate", True)),
        "schema_inject_method": getattr(ws, "schema_inject_method", None) or "content",
        "seo_plugin": getattr(ws, "seo_plugin", None) or "rankmath",
    }


@router.patch("/api/v1/workspaces/{workspace_id}/schema-settings")
def patch_ws_schema_settings(workspace_id: int = Depends(require_workspace_access), body: dict = Body(...), db: Session = Depends(get_db)):
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if "schema_enabled" in body:
        ws.schema_enabled = bool(body["schema_enabled"])
    if "schema_mode_default" in body:
        m = body.get("schema_mode_default") or "auto_safe"
        ws.schema_mode_default = m if m in schema_svc.SCHEMA_MODES else "auto_safe"
    if "schema_auto_validate" in body:
        ws.schema_auto_validate = bool(body["schema_auto_validate"])
    if "schema_inject_method" in body:
        im = body.get("schema_inject_method") or "content"
        ws.schema_inject_method = im if im in ("content", "meta") else "content"
    db.commit()
    return {"saved": True, "workspace_id": ws.id,
            "schema_enabled": bool(ws.schema_enabled),
            "schema_mode_default": ws.schema_mode_default,
            "schema_auto_validate": bool(ws.schema_auto_validate),
            "schema_inject_method": ws.schema_inject_method or "content"}


@router.get("/api/v1/articles/{article_id}/schema")
def get_article_schema(article_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    art = _load(db, article_id)
    assert_workspace_access(art.workspace_id, current_user)
    return {
        "article_id": art.id,
        "schema_type": art.schema_type or "",
        "schema_json": art.schema_json or "",
        "schema_auto_generated": bool(art.schema_auto_generated),
        "schema_mode": getattr(art, "schema_mode", None) or "auto_safe",
    }


@router.patch("/api/v1/articles/{article_id}/schema")
def update_article_schema(
    article_id: str,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Persist a (possibly hand-edited) schema. Validates before saving."""
    art = _load(db, article_id)
    assert_workspace_access(art.workspace_id, current_user)
    if "schema_json" in body:
        sj = body.get("schema_json") or ""
        if sj:
            v = schema_svc.validate_jsonld(sj)
            if not v["valid"]:
                raise HTTPException(status_code=400, detail={"message": "JSON-LD không hợp lệ", "errors": v["errors"]})
        art.schema_json = sj
        # hand-edited → mark as not auto-generated unless caller says otherwise
        art.schema_auto_generated = bool(body.get("schema_auto_generated", False))
    if "schema_type" in body:
        art.schema_type = (body.get("schema_type") or "")[:80]
    if "schema_auto_generated" in body and "schema_json" not in body:
        art.schema_auto_generated = bool(body["schema_auto_generated"])
    if "schema_mode" in body:
        m = (body.get("schema_mode") or "auto_safe")
        art.schema_mode = m if m in schema_svc.SCHEMA_MODES else "auto_safe"
    db.commit()
    return {
        "article_id": art.id,
        "schema_type": art.schema_type or "",
        "schema_auto_generated": bool(art.schema_auto_generated),
        "schema_mode": getattr(art, "schema_mode", None) or "auto_safe",
        "saved": True,
    }
