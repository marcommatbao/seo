"""
GenSeo AI — Audit Decorator & Context Manager
===============================================
Hai cách ghi audit log từ business logic:

  1. Decorator @audit_action — dùng trên FastAPI route functions
  2. Context manager audit_context — dùng trong service layer

KHÔNG raise exception khi log thất bại — audit log luôn là side-effect an toàn.
"""

from __future__ import annotations

import asyncio
import functools
import logging
from contextlib import asynccontextmanager
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────
# Internal helpers
# ──────────────────────────────────────────────────────────────────────

def _extract_request_info(kwargs: dict) -> tuple[Optional[str], Optional[str]]:
    """Extract ip_address and user_agent from kwargs if a Request is present."""
    req = kwargs.get("request")
    if req is None:
        return None, None
    try:
        # Last hop = appended by our own reverse proxy, not client-spoofable.
        ip = (req.headers.get("x-forwarded-for") or "").split(",")[-1].strip()
        if not ip and req.client:
            ip = req.client.host
        ua = req.headers.get("user-agent", "")[:500]
        return ip or None, ua or None
    except Exception:
        return None, None


def _extract_user_info(kwargs: dict) -> tuple[Optional[int], Optional[str], Optional[int]]:
    """Extract user_id, user_email, workspace_id from kwargs (current_user + workspace_id param)."""
    user = kwargs.get("current_user")
    if user is None:
        return None, None, None
    try:
        uid   = getattr(user, "id", None)
        email = getattr(user, "email", None)
        ws_id = kwargs.get("workspace_id")
        return uid, email, int(ws_id) if ws_id else None
    except Exception:
        return None, None, None


def _call_cb(cb: Optional[Callable], result: Any, kwargs: dict) -> Optional[str]:
    """Safely call an entity_id/entity_name callback."""
    if cb is None:
        return None
    try:
        val = cb(result, **kwargs)
        return str(val) if val is not None else None
    except Exception:
        return None


def _do_log(
    kwargs:          dict,
    action:          str,
    entity_type:     Optional[str],
    get_entity_id:   Optional[Callable],
    get_entity_name: Optional[Callable],
    result:          Any,
    status:          str,
    error:           Optional[str] = None,
) -> None:
    """Fire-and-forget audit log write. Never raises."""
    try:
        from app.models.database import SessionLocal
        from app.services.audit_log_service import log_action

        ip, ua               = _extract_request_info(kwargs)
        user_id, email, ws_id = _extract_user_info(kwargs)

        # workspace_id from kwargs takes priority over one derived from current_user
        ws_id = kwargs.get("workspace_id") or ws_id

        entity_id   = _call_cb(get_entity_id,   result, kwargs)
        entity_name = _call_cb(get_entity_name, result, kwargs)

        with SessionLocal() as _db:
            log_action(
                _db,
                action,
                workspace_id  = int(ws_id) if ws_id else None,
                user_id       = user_id,
                user_email    = email,
                entity_type   = entity_type,
                entity_id     = entity_id,
                entity_name   = entity_name,
                ip_address    = ip,
                user_agent    = ua,
                status        = status,
                error_message = error,
            )
    except Exception as exc:
        logger.warning("audit decorator: log failed for action=%s: %s", action, exc)


# ──────────────────────────────────────────────────────────────────────
# 1. Decorator @audit_action
# ──────────────────────────────────────────────────────────────────────

def audit_action(
    action:          str,
    entity_type:     Optional[str]   = None,
    *,
    get_entity_id:   Optional[Callable] = None,
    get_entity_name: Optional[Callable] = None,
    log_on_failure:  bool            = True,
):
    """
    Decorator cho FastAPI route functions.

    Ghi audit log SAU khi function thực thi xong (thành công hoặc thất bại).
    Dùng functools.wraps để FastAPI dependency injection không bị ảnh hưởng.

    Args:
        action:          Tên action (vd "DELETE_ARTICLE", "PUBLISH_ARTICLE")
        entity_type:     Loại entity (vd "article", "workspace", "user")
        get_entity_id:   Callable(result, **kwargs) → str — lấy entity_id từ kết quả/params
        get_entity_name: Callable(result, **kwargs) → str — lấy entity_name từ kết quả/params
        log_on_failure:  Có log khi route raise HTTPException không (default True)

    Ví dụ:
        @router.delete("/{article_id}")
        @audit_action("DELETE_ARTICLE", "article",
                      get_entity_id=lambda r, **kw: kw["article_id"])
        async def delete_article(article_id: str, ...):
            ...
    """
    def decorator(func: Callable) -> Callable:
        is_async = asyncio.iscoroutinefunction(func)

        if is_async:
            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                try:
                    result = await func(*args, **kwargs)
                except Exception as exc:
                    if log_on_failure:
                        _do_log(kwargs, action, entity_type, get_entity_id, get_entity_name,
                                result=None, status="failed", error=str(exc)[:500])
                    raise
                _do_log(kwargs, action, entity_type, get_entity_id, get_entity_name,
                        result=result, status="success")
                return result
            return async_wrapper
        else:
            @functools.wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                try:
                    result = func(*args, **kwargs)
                except Exception as exc:
                    if log_on_failure:
                        _do_log(kwargs, action, entity_type, get_entity_id, get_entity_name,
                                result=None, status="failed", error=str(exc)[:500])
                    raise
                _do_log(kwargs, action, entity_type, get_entity_id, get_entity_name,
                        result=result, status="success")
                return result
            return sync_wrapper

    return decorator


# ──────────────────────────────────────────────────────────────────────
# 2. Context manager audit_context
# ──────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def audit_context(
    db,
    action:       str,
    *,
    user_id:      Optional[int]  = None,
    user_email:   Optional[str]  = None,
    workspace_id: Optional[int]  = None,
    entity_type:  Optional[str]  = None,
    entity_id:    Optional[str]  = None,
    entity_name:  Optional[str]  = None,
    ip_address:   Optional[str]  = None,
    user_agent:   Optional[str]  = None,
):
    """
    Async context manager cho service layer.

    Tự động ghi audit log sau khi block hoàn thành.
    Nếu block raise exception → log status="failed".

    Ví dụ:
        async with audit_context(db, "PUBLISH_ARTICLE",
                                 user_id=user.id, workspace_id=ws_id,
                                 entity_type="article", entity_id=str(article_id),
                                 entity_name=article.slug):
            await _do_publish(article)
    """
    from app.services.audit_log_service import log_action

    caught: Optional[Exception] = None
    try:
        yield
    except Exception as exc:
        caught = exc
        raise
    finally:
        status    = "failed" if caught else "success"
        error_msg = str(caught)[:1000] if caught else None
        try:
            log_action(
                db,
                action,
                workspace_id  = workspace_id,
                user_id       = user_id,
                user_email    = user_email,
                entity_type   = entity_type,
                entity_id     = str(entity_id) if entity_id is not None else None,
                entity_name   = entity_name,
                ip_address    = ip_address,
                user_agent    = user_agent,
                status        = status,
                error_message = error_msg,
            )
        except Exception as log_exc:
            logger.warning("audit_context: log failed action=%s: %s", action, log_exc)
