"""
GenSeo AI — Index Manager API Routes  ★  Module 1 v3.0
========================================================
Endpoints for Index Check, Acceleration, Service Account,
and Production-grade Bulk Index Scanner.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse

from app.schemas.index_mgr import (
    IndexCheckRequest,
    IndexCheckResponse,
    IndexAccelerateRequest,
    IndexAccelerateResponse,
    ServiceAccountUploadResponse,
    BulkScanStartRequest,
    BulkScanStartResponse,
    BulkScanProgressResponse,
    BulkScanConfirmRequest,
    BulkScanSubmitResponse,
)
from app.services.index_manager import (
    check_bulk_index,
    accelerate_urls,
    save_service_account,
    export_csv,
)
from app.models.database import get_db
from app.models.auth import User
from app.middleware.auth_middleware import (
    require_workspace_access,
    assert_workspace_access,
    get_current_active_user,
    get_current_user_or_api_key,
    require_admin,
    require_mfa_if_admin,
    require_platform_admin,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Last /check results, per user — a single shared slot handed every
# caller's results (URLs, canonicals, errors) to whoever exported next.
_last_check_results: dict[int, list] = {}


# ══════════════════════════════════════════════════════════════════════
#  GSC URL INSPECTION — Accurate Index Check
# ══════════════════════════════════════════════════════════════════════


from pydantic import BaseModel, Field

class InspectUrlRequest(BaseModel):
    url: str
    site_url: str
    workspace_id: Optional[int] = None

class InspectBulkRequest(BaseModel):
    urls: list[str]
    site_url: str = ""
    workspace_id: Optional[int] = None
    require_gsc: bool = Field(False, strict=True)


class CmsUrlPreviewRequest(BaseModel):
    workspace_id: int = Field(..., gt=0, strict=True)
    page: int = Field(1, ge=1, le=100, strict=True)
    limit: int = Field(20, ge=1, le=20, strict=True)


def _cms_source_workspace(workspace_id, user, db):
    if not isinstance(workspace_id, int) or isinstance(workspace_id, bool) or workspace_id < 1:
        raise HTTPException(422, detail="workspace_id phải là số nguyên dương")
    assert_workspace_access(workspace_id, user, db)
    from app.models.workspace import Workspace
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if ws is None:
        raise HTTPException(404, detail="Workspace không tồn tại")
    if not ws.is_active:
        raise HTTPException(409, detail="Workspace đã ngừng hoạt động")
    return ws


@router.post("/cms-url-preview")
async def cms_url_preview(req: CmsUrlPreviewRequest, user: User = Depends(require_platform_admin), db=Depends(get_db)):
    from app.services.index_cms_source import public_url, read_page, preview_rows
    from app.core.rate_limiter import enforce_account_quota
    ws = _cms_source_workspace(req.workspace_id, user, db)
    if ws.platform_type != "cms_headless":
        raise HTTPException(422, detail={"code": "cms_platform_unsupported", "message": "Nguồn này hiện chỉ hỗ trợ CMS headless; chưa hỗ trợ WordPress, Next.js generic hoặc matbao_news."})
    try:
        public_url(ws.site_url)
    except ValueError:
        raise HTTPException(422, detail={"code": "invalid_public_origin"}) from None
    enforce_account_quota("cms_url_preview", limit=20, window_seconds=3600)
    page = await read_page(ws, req.page, req.limit)
    return {**preview_rows(ws, page.rows), "page": req.page, "limit": req.limit,
        "has_next": page.has_next, "total": page.total, "requests_used": 1}


async def _inspect_gsc_only(req, user, db):
    from app.services.index_cms_source import public_url
    from app.services.index_manager import _manager
    from app.core.rate_limiter import enforce_account_quota
    ws = _cms_source_workspace(req.workspace_id, user, db)
    if not 1 <= len(req.urls) <= 10:
        raise HTTPException(422, detail="Chọn từ 1 đến 10 URL")
    try:
        urls = [public_url(url, ws.site_url, allow_query=True) for url in req.urls]
    except ValueError:
        raise HTTPException(422, detail={"code": "invalid_workspace_url"}) from None
    if len(set(urls)) != len(urls):
        raise HTTPException(422, detail="Danh sách URL bị trùng")
    if not ws.gsc_property:
        raise HTTPException(409, detail={"code": "gsc_property_missing", "message": "Chọn property GSC cho workspace trước khi kiểm tra."})
    enforce_account_quota("cms_gsc_inspect", limit=20, window_seconds=3600)
    from app.services.index_inspection_store import start_batch, save_attempt, finish_batch, utcnow
    workspace_id, property_url = ws.id, ws.gsc_property
    batch_id = start_batch(db, workspace_id, urls, property_url)
    results = []
    for i, url in enumerate(urls):
        try:
            if i:
                await asyncio.sleep(1)
            result = await _manager.inspect_url_via_gsc(url, property_url, workspace_id)
        except asyncio.CancelledError:
            finish_batch(db, workspace_id, batch_id)
            raise
        except Exception:
            result = {"success": False}
        observed_at = utcnow()
        reliable = (result.get("success") is True and result.get("check_method") == "gsc_api"
                    and result.get("verdict") in ("PASS", "FAIL", "NEUTRAL"))
        try:
            save_attempt(db, workspace_id, batch_id, url, result, observed_at)
        except Exception:
            db.rollback()
            try:
                save_attempt(db, workspace_id, batch_id, url,
                    {"reason_code": "persistence_failed"}, observed_at)
                finish_batch(db, workspace_id, batch_id)
            except Exception:
                db.rollback()
            raise HTTPException(503, detail={"code": "inspection_persistence_failed", "batch_id": batch_id}) from None
        if not reliable:
            results.append({"url": url, "status": "error", "check_method": "gsc_api",
                "measurement_status": "unavailable", "reason": "GSC chưa trả được kết quả; kiểm tra kết nối OAuth, quyền property hoặc hạn mức.",
                "reason_code": result.get("reason_code", "gsc_unavailable")})
            break
        results.append({**result, "url": url,
            "status": {"PASS": "indexed", "FAIL": "not_indexed", "NEUTRAL": "excluded"}[result["verdict"]],
            "source": "cms_inspection",
            "observed_at": observed_at.isoformat(), "measurement_status": "measured"})
    batch = finish_batch(db, workspace_id, batch_id)
    return {"batch_id": batch_id, "batch": batch, "results": results, "total": len(results), "requested": len(urls),
        "unattempted": len(urls) - len(results), "require_gsc": True,
        "warnings": ["sitemap_not_repaired"], "crawler_fallback": 0}


@router.post("/inspect-url")
async def inspect_single_url(req: InspectUrlRequest, _: User = Depends(require_platform_admin), db=Depends(get_db)):
    # SaaS Phase 1: dùng service account CHUNG của Mắt Bão → chỉ quản trị nội bộ.
    # Phase 3 chuyển sang OAuth Google của khách theo workspace.
    """
    Check a single URL via GSC URL Inspection API (100% accuracy).
    Falls back to crawler if Service Account not available.
    """
    from app.services.index_manager import _manager
    if req.workspace_id is not None:
        assert_workspace_access(req.workspace_id, _, db)
        from app.models.workspace import Workspace
        workspace = db.query(Workspace).filter(Workspace.id == req.workspace_id).first()
        if workspace is None:
            raise HTTPException(404, detail="Workspace not found")
        req.site_url = workspace.gsc_property or workspace.site_url
    try:
        result = await _manager.check_single_url_hybrid(req.url, req.site_url, req.workspace_id)
        return {
            "success": True,
            **result,
            "has_service_account": _manager.has_service_account(),
        }
    except Exception as exc:
        logger.warning("URL inspection failed")
        raise HTTPException(500, detail="Inspection unavailable")


@router.post("/inspect-bulk")
async def inspect_bulk_urls(req: InspectBulkRequest, _: User = Depends(require_platform_admin), db=Depends(get_db)):
    """
    Check multiple URLs via GSC API (hybrid).
    Rate limited to avoid quota exhaustion.
    """
    if req.require_gsc:
        return await _inspect_gsc_only(req, _, db)
    import asyncio
    from app.services.index_manager import _manager

    if req.workspace_id is not None:
        assert_workspace_access(req.workspace_id, _, db)
        from app.models.workspace import Workspace
        workspace = db.query(Workspace).filter(Workspace.id == req.workspace_id).first()
        if workspace is None:
            raise HTTPException(404, detail="Workspace not found")
        req.site_url = workspace.gsc_property or workspace.site_url
    results = []
    for url in req.urls[:50]:  # Max 50 per request
        try:
            result = await _manager.check_single_url_hybrid(url.strip(), req.site_url, req.workspace_id)
            results.append(result)
        except Exception as exc:
            results.append({
                "url": url, "status": "error", "check_method": "error",
                "confidence": 0, "reason": "Inspection unavailable",
                "verdict": "", "measurement_status": "unavailable",
                "layers_tried": ["error"],
            })
        await asyncio.sleep(1)  # Rate limit: 1 req/sec

    # Summary
    status_counts = {}
    for r in results:
        s = r.get("status", "error")
        status_counts[s] = status_counts.get(s, 0) + 1

    from app.services.sitemap_crawler import google_measurement
    measurement = google_measurement([(r.get("check_method"), r.get("verdict"), r.get("status"), 1) for r in results])
    gsc_count = sum(1 for r in results if r.get("check_method") == "gsc_api")
    indexed = status_counts.get("indexed", 0)
    total = len(results)

    return {
        "success": True,
        "total": total,
        **measurement,
        "search_signal_urls": sum(r.get("measurement_status") == "search_signal" for r in results),
        "gsc_api_used": gsc_count,
        "crawler_fallback": sum(r.get("check_method") == "crawler" for r in results),
        "unknown_checks": sum(r.get("check_method") not in ("crawler", "gsc_api") for r in results),
        "results": results,
        "summary": status_counts,
        "index_rate": round((indexed / total * 100), 1) if total > 0 else 0,
        "has_service_account": _manager.has_service_account(),
    }


# ══════════════════════════════════════════════════════════════════════
#  Original Index Manager Endpoints
# ══════════════════════════════════════════════════════════════════════

@router.post("/check", response_model=IndexCheckResponse)
async def index_check(
    request: IndexCheckRequest,
    current_user: User = Depends(get_current_active_user),
):
    """Kiểm tra trạng thái index hàng loạt (tối đa 500 URLs)."""
    try:
        result = await check_bulk_index(request)
        _last_check_results[current_user.id] = result.results
        return result
    except Exception as exc:
        logger.error("Index check failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Index check thất bại")


@router.post("/accelerate", response_model=IndexAccelerateResponse)
async def index_accelerate(request: IndexAccelerateRequest, _: User = Depends(require_platform_admin)):
    # Indexing API bằng service account Mắt Bão — bỏ khỏi gói SaaS đợt đầu (quyết định 13/10).
    """Ép index cho danh sách URLs (tối đa 200)."""
    try:
        result = await accelerate_urls(request)
        return result
    except Exception as exc:
        logger.error("Index acceleration failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Acceleration thất bại: {str(exc)}")


@router.post("/upload-service-account", response_model=ServiceAccountUploadResponse)
async def upload_service_account(
    file: UploadFile = File(...),
    current_user: User = Depends(require_platform_admin),
    _mfa: User = Depends(require_mfa_if_admin),
):
    """Upload Google Service Account JSON.

    The service account is global — every workspace's indexing/inspection
    uses it — so only an admin (with MFA) may replace it.
    """
    try:
        content = await file.read()
        result = save_service_account(content)
        return result
    except Exception as exc:
        logger.error("SA upload failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload thất bại: {str(exc)}")


@router.get("/export-csv")
async def export_results_csv(current_user: User = Depends(get_current_active_user)):
    """Download kết quả kiểm tra index gần nhất (của chính user này) dưới dạng CSV."""
    results = _last_check_results.get(current_user.id)
    if not results:
        raise HTTPException(status_code=404, detail="Chưa có kết quả. Hãy chạy /check trước.")
    csv_content = export_csv(results)
    buffer = io.BytesIO(csv_content.encode("utf-8-sig"))
    return StreamingResponse(
        buffer,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=index_check_results.csv"},
    )


# ══════════════════════════════════════════════════════════════════════
#  BULK INDEX SCANNER — Production-grade (v3.0)
# ══════════════════════════════════════════════════════════════════════


from pydantic import BaseModel

class DetectSitemapRequest(BaseModel):
    workspace_id: int

class SourceQualityExample(BaseModel):
    reason: str
    url: str


class SourceQualityReport(BaseModel):
    source_origin: str
    found: int
    accepted: int
    rejected: int
    sitemaps_found: int
    sitemaps_accepted: int
    sitemaps_rejected: int
    reason_counts: dict[str, int]
    examples: list[SourceQualityExample]


class WorkspaceSourceReport(BaseModel):
    workspace_id: int
    code: str | None = None
    report: SourceQualityReport | None = None


class DetectSitemapResponse(BaseModel):
    sitemap_url: str
    total_urls: int
    source_quality: SourceQualityReport | None = None

@router.post("/bulk-scan/detect-sitemap", response_model=DetectSitemapResponse)
async def bulk_scan_detect_sitemap(request: DetectSitemapRequest, current_user: User = Depends(get_current_active_user)):
    """
    Test endpoint for auto-detecting sitemap and counting URLs.
    """
    assert_workspace_access(request.workspace_id, current_user)
    from app.services.sitemap_crawler import detect_and_get_urls, SourceInvalid
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == request.workspace_id).first()
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace not found")

        urls = await detect_and_get_urls(ws.site_url)
        return DetectSitemapResponse(
            sitemap_url=f"{ws.site_url.rstrip('/')}/sitemap.xml", # Approx
            total_urls=len(urls),
            source_quality=getattr(urls, "source_quality", None),
        )
    except SourceInvalid as exc:
        raise HTTPException(422, detail={"code": "source_invalid", "message": "Cần sửa sitemap nguồn", "report": exc.report})
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Không thể đọc sitemap nguồn")
    finally:
        db.close()


class QualityScanStartResponse(BulkScanStartResponse):
    source_reports: list[WorkspaceSourceReport] = []


@router.post("/bulk-scan/start", response_model=QualityScanStartResponse)
async def bulk_scan_start(request: BulkScanStartRequest, current_user: User = Depends(get_current_active_user)):
    """
    Start bulk scan — per workspace or all sites.
    Dispatches the bulk_index_scan Celery task per workspace and returns
    task_ids + session_ids immediately. Falls back to an in-process run only
    when no worker can take the job (see _queue_bulk_scan).
    """
    from app.core.rate_limiter import enforce_account_quota
    enforce_account_quota("bulk_scan_start", limit=10, window_seconds=3600)
    if request.scan_all_sites:
        if current_user.role not in ("admin", "superadmin"):
            raise HTTPException(status_code=403, detail="Chỉ admin mới được quét toàn bộ workspace")
        from app.core.tenant import accessible_workspace_ids
    else:
        assert_workspace_access(request.workspace_id, current_user)

    from app.services.bulk_index_checker import start_bulk_scan
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    from app.services.sitemap_crawler import SourceInvalid
    task_ids = []
    session_ids = []
    source_reports = []

    try:
        if request.scan_all_sites:
            # Scan all workspaces
            db = SessionLocal()
            try:
                # "Toàn bộ" = toàn bộ website CỦA KHÁCH người gọi (superadmin: mọi khách)
                allowed = accessible_workspace_ids(current_user, db)
                q = db.query(Workspace)
                if allowed is not None:
                    q = q.filter(Workspace.id.in_(allowed or [-1]))
                workspaces = q.all()
            finally:
                db.close()

            for ws in workspaces:
                try:
                    result = await start_bulk_scan(
                        ws.id, limit=request.limit
                    )
                    source_reports.append({"workspace_id": ws.id, "report": result.get("source_quality")})
                    session_ids.append(result["session_id"])
                    task_ids.append(
                        await _dispatch_or_run_inline(
                            result["session_id"], ws.id, result.get("urls_data") or []
                        )
                    )
                except SourceInvalid as e:
                    source_reports.append({"workspace_id": ws.id, "code": "source_invalid", "report": e.report})
                except Exception as e:
                    logger.error("Start scan failed for ws=%d: %s", ws.id, e)

        else:
            result = await start_bulk_scan(
                request.workspace_id, limit=request.limit
            )
            source_reports.append({"workspace_id": request.workspace_id, "report": result.get("source_quality")})
            session_ids.append(result["session_id"])
            task_ids.append(
                await _dispatch_or_run_inline(
                    result["session_id"], request.workspace_id, result.get("urls_data") or []
                )
            )

        return QualityScanStartResponse(
            source_reports=source_reports,
            task_ids=task_ids,
            session_ids=session_ids,
            message=f"✅ Bulk scan started for {len(session_ids)} workspace(s)",
        )
    except SourceInvalid as exc:
        raise HTTPException(422, detail={"code": "source_invalid", "message": "Cần sửa sitemap nguồn", "report": exc.report})
    except Exception as exc:
        logger.error("Bulk scan start failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


async def _dispatch_or_run_inline(session_id: str, workspace_id: int, urls: list[dict]) -> str:
    """
    Send a prepared scan session to a Celery worker, or run it here if none can
    take it. Returns the id the client should poll progress under.

    _queue_bulk_scan blocks (worker probe + broker publish), so it runs in a
    thread — the point of this whole change is to stop bulk scans from sitting
    on the API event loop. _spawn_inline must stay on the loop: it needs the
    running loop of THIS thread to create its task.
    """
    task_id = await asyncio.to_thread(_queue_bulk_scan, session_id, workspace_id, urls)
    if task_id:
        return task_id
    _spawn_inline(session_id, workspace_id, urls)
    return session_id


# How long a worker probe result is reused. A "scan all sites" request asks once
# per workspace, and workers don't appear/vanish between two loop iterations.
_WORKER_PROBE_TTL_SECONDS = 30.0
_worker_probe_cache: tuple[float, bool] = (0.0, False)


def _low_priority_worker_available() -> bool:
    """
    True only when some Celery worker is currently consuming `low_priority`
    (the queue bulk_index_scan is routed to in celery_app.task_routes).

    apply_async() only pushes to the Redis broker — it succeeds whether or not
    anything is listening. Without this probe a deploy whose worker_low is down
    would accept the scan and leave the UI at "Đang khởi tạo... 0%" forever,
    which is exactly what used to happen here. On any doubt (probe error, no
    reply) we return False and keep today's in-process behaviour.
    """
    global _worker_probe_cache
    import time

    cached_at, cached = _worker_probe_cache
    now = time.monotonic()
    if now - cached_at < _WORKER_PROBE_TTL_SECONDS:
        return cached

    available = False
    try:
        from app.celery_app import celery_app

        if celery_app is not None:
            replies = celery_app.control.inspect(timeout=1.5).active_queues() or {}
            available = any(
                q.get("name") == "low_priority"
                for queues in replies.values()
                for q in (queues or [])
            )
    except Exception as exc:
        logger.debug("Celery worker probe failed: %s", exc)
        available = False

    _worker_probe_cache = (now, available)
    return available


def _queue_bulk_scan(session_id: str, workspace_id: int, urls: list[dict]) -> Optional[str]:
    """
    Dispatch a prepared scan session to the bulk_index_scan Celery task.
    Returns the Celery task id, or None when the caller must run it in-process.

    run_scan_session() walks every URL of a sitemap with a rate limit (2.1s per
    URL once a GSC service account is configured), so a 500-URL scan runs for
    ~17 minutes. Started from this endpoint it ran as an asyncio task inside the
    API process: it competed with request handling for the event loop and died
    on every deploy/restart, leaving a half-finished session. worker_low in
    docker-compose.yml exists for exactly this, and bulk_index_scan was already
    registered and routed to low_priority — nothing ever dispatched to it.

    Availability check follows seo_automation._queue_workflow_run: _task_or_noop
    leaves the function undecorated when Celery isn't configured (dev mode), so
    the plain function has no apply_async and we run in-process exactly as
    before. A dispatch that raises (broker unreachable) falls back too, rather
    than silently dropping a user-triggered scan.
    """
    from app.tasks import bulk_index_scan

    if not hasattr(bulk_index_scan, "apply_async"):
        return None

    # Progress is reported by writing bulk_scan:<session>:progress to Redis and
    # read back by /bulk-scan/progress*. That only works across processes on a
    # REAL Redis: get_redis() falls back to a per-process InMemoryRedis when
    # Redis is unreachable, and a worker's progress would then be invisible
    # here. Keep such a scan in this process so the UI still sees it.
    from app.infrastructure import get_redis, InMemoryRedis

    if isinstance(get_redis(), InMemoryRedis):
        logger.warning(
            "Redis unavailable (in-memory fallback) — running scan %s in-process", session_id
        )
        return None

    if not _low_priority_worker_available():
        logger.warning(
            "No Celery worker consuming 'low_priority' — running scan %s in-process", session_id
        )
        return None

    try:
        task = bulk_index_scan.apply_async(
            args=[workspace_id, session_id, json.dumps(urls)]
        )
        logger.info(
            "Celery task dispatched: task_id=%s session=%s ws=%s urls=%d",
            task.id, session_id, workspace_id, len(urls),
        )
        return task.id
    except Exception as exc:
        logger.warning(
            "Celery dispatch failed for scan %s (%s) — running in-process", session_id, exc
        )
        return None


# Hold strong refs to fire-and-forget scan tasks — asyncio only keeps a WEAK
# reference, so without this the task can be garbage-collected mid-run and the
# scan silently dies (another way the bar froze at 0%).
_INLINE_TASKS: set = set()


def _spawn_inline(session_id: str, workspace_id: int, urls: list[dict]):
    t = asyncio.create_task(_run_scan_inline(session_id, workspace_id, urls))
    _INLINE_TASKS.add(t)
    t.add_done_callback(_INLINE_TASKS.discard)


async def _run_scan_inline(session_id: str, workspace_id: int, urls: list[dict]):
    """Fallback scan runner — used only when no Celery worker can take the job."""
    try:
        from app.services.bulk_index_checker import run_scan_session
        await run_scan_session(session_id, workspace_id, urls)
    except Exception as e:
        logger.error("Inline scan failed: %s", e, exc_info=True)
        # Surface the failure to the UI instead of an endless "Đang khởi tạo".
        try:
            from app.infrastructure import get_redis
            get_redis().set(
                f"bulk_scan:{session_id}:progress",
                json.dumps({"status": "failed", "progress_pct": 0,
                            "current_url": f"Lỗi quét: {str(e)[:140]}"}),
                ex=7200,
            )
        except Exception:
            pass


def _assert_scan_session_access(session_id: str, current_user: User) -> None:
    """
    Guard quyền đọc tiến độ của một bulk-scan session.

    Mỗi session được ghi kèm workspace_id trong bảng bulk_scan_sessions
    (xem bulk_index_checker.start_bulk_scan), nên tiến độ của nó là tài nguyên
    THUỘC workspace và phải qua assert_workspace_access() như mọi tài nguyên
    workspace khác trong file này (cùng pattern với dismiss_deindex_alert:
    tra record → 404 nếu không có → assert theo record.workspace_id).

    Thiếu guard này, bất kỳ caller đã xác thực nào biết/đoán được session_id
    cũng đọc được tiến độ (URL đang quét, thống kê live) của workspace khác.
    """
    from app.models.database import SessionLocal
    from app.models.index_status import BulkScanSession

    db = SessionLocal()
    try:
        session = (
            db.query(BulkScanSession)
            .filter(BulkScanSession.id == session_id)
            .first()
        )
        if not session:
            raise HTTPException(status_code=404, detail="Phiên quét không tìm thấy")
        workspace_id = session.workspace_id
    finally:
        db.close()

    assert_workspace_access(workspace_id, current_user)


@router.get("/bulk-scan/progress/{session_id}")
async def bulk_scan_progress(
    session_id: str,
    current_user: User = Depends(get_current_user_or_api_key),
):
    """
    Server-Sent Events (SSE) stream for real-time progress.
    Frontend uses EventSource to consume this.
    """
    # Kiểm quyền TRƯỚC khi mở stream — StreamingResponse đã trả về rồi thì
    # không raise HTTPException được nữa.
    _assert_scan_session_access(session_id, current_user)

    from app.infrastructure import get_redis

    async def _event_stream():
        redis_client = get_redis()
        while True:
            try:
                raw = redis_client.get(f"bulk_scan:{session_id}:progress")
                if raw:
                    data = json.loads(raw if isinstance(raw, str) else raw.decode())
                    yield f"data: {json.dumps(data)}\n\n"

                    # Stop streaming when completed or failed
                    if data.get("status") in ("completed", "failed"):
                        yield f"data: {json.dumps({'status': 'done'})}\n\n"
                        break
                else:
                    yield f"data: {json.dumps({'status': 'waiting', 'progress_pct': 0})}\n\n"

            except Exception as exc:
                logger.debug("SSE progress error: %s", exc)
                yield f"data: {json.dumps({'status': 'error', 'message': str(exc)[:100]})}\n\n"
                break

            await asyncio.sleep(3)  # Poll every 3 seconds

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/bulk-scan/progress-poll/{session_id}", response_model=BulkScanProgressResponse)
async def bulk_scan_progress_poll(
    session_id: str,
    current_user: User = Depends(get_current_user_or_api_key),
):
    """
    Simple polling endpoint (for when SSE is not available).
    Frontend polls every 3s.
    """
    # NGOÀI try/except bên dưới: except Exception ở đó sẽ nuốt luôn
    # HTTPException 403/404 và trả về progress placeholder.
    _assert_scan_session_access(session_id, current_user)

    from app.infrastructure import get_redis

    try:
        redis_client = get_redis()
        raw = redis_client.get(f"bulk_scan:{session_id}:progress")
        if raw:
            data = json.loads(raw if isinstance(raw, str) else raw.decode())
            return BulkScanProgressResponse(**data)
    except Exception as exc:
        logger.warning("Progress poll error: %s", exc)

    return BulkScanProgressResponse(
        status="running", progress_pct=0, current_url="Đang khởi tạo..."
    )


@router.get("/bulk-scan/results/{workspace_id}")
async def bulk_scan_results(
    workspace_id: int = Depends(require_workspace_access),
    status: str = Query("all", description="Filter: all|not_indexed|error|indexed"),
    sort_by: str = Query("published_date_desc", description="Sort field"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=10, le=200),
):
    """
    Paginated scan results from DB.
    Returns summary stats + URL list + pagination info.
    """
    from app.services.bulk_index_checker import get_scan_results

    try:
        result = await get_scan_results(
            workspace_id,
            filter_status=status,
            sort_by=sort_by,
            page=page,
            per_page=per_page,
        )
        return result
    except Exception as exc:
        logger.error("Get results failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/bulk-scan/preview-submit/{workspace_id}")
async def bulk_scan_preview_submit(workspace_id: int = Depends(require_workspace_access)):
    """
    Preview not-indexed URLs before submitting.
    Returns list + daily quota warning.
    """
    from app.services.bulk_index_checker import prepare_submit_batch

    try:
        result = await prepare_submit_batch(workspace_id)
        return result
    except Exception as exc:
        logger.error("Preview submit failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


def _filter_urls_to_workspace_domain(workspace_id: int, urls: list[str],
                                     current_user: User) -> list[str]:
    """
    Defense-in-depth cho nhánh `request.urls` (URL thô do caller gửi thẳng).

    Nhánh `url_ids` đã lọc theo UrlIndexStatus.workspace_id, nhưng URL thô thì
    trước đây dùng nguyên xi — caller có thể nhờ credential GSC của workspace
    mình submit URL của domain người khác lên Google Indexing API. Google vẫn
    từ chối URL không thuộc property đã xác thực (nên mức độ thấp), nhưng
    endpoint không nên phó mặc hoàn toàn cho Google.

    Chốt chặn tối thiểu: URL phải cùng domain (hoặc subdomain) với site_url /
    gsc_property của chính workspace đó — đúng nguồn URL mà bulk scan dùng
    (`detect_and_get_urls(ws.site_url)`) và đúng property mà GSC inspect dùng
    (`gsc_property or site_url`). Lọc bỏ + log, cùng kiểu với nhánh url_ids,
    không chặn cả request.
    """
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace
    from app.utils.domain_match import normalize_domain, url_on_site

    if not urls:
        return []

    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        raw_domains = [ws.site_url, ws.gsc_property] if ws else []
    finally:
        db.close()

    owned: list[str] = []
    for raw in raw_domains:
        # gsc_property có thể ở dạng "sc-domain:example.com" — bỏ tiền tố trước
        # khi normalize, nếu không urlparse sẽ đọc "sc-domain" thành host.
        host = normalize_domain((raw or "").replace("sc-domain:", ""))
        if host and host not in owned:
            owned.append(host)

    if not owned:
        # Workspace chưa cấu hình site_url/gsc_property → không có gì để đối
        # chiếu; giữ nguyên hành vi cũ (Google vẫn là lớp chặn cuối).
        logger.warning(
            "confirm-submit: workspace %s chưa có site_url/gsc_property — bỏ qua kiểm tra domain",
            workspace_id,
        )
        return list(urls)

    allowed = [u for u in urls if any(url_on_site(d, u) for d in owned)]
    dropped = len(urls) - len(allowed)
    if dropped > 0:
        logger.warning(
            "confirm-submit: bỏ qua %d/%d URL không thuộc domain %s của workspace %s (user_id=%s)",
            dropped, len(urls), owned, workspace_id, getattr(current_user, "id", None),
        )
    return allowed


@router.post("/bulk-scan/confirm-submit", response_model=BulkScanSubmitResponse)
async def bulk_scan_confirm_submit(request: BulkScanConfirmRequest, current_user: User = Depends(get_current_active_user)):
    """
    Submit confirmed URLs to Google Indexing API.
    Only submits URLs that user explicitly confirmed.
    """
    assert_workspace_access(request.workspace_id, current_user)
    from app.services.bulk_index_checker import execute_submit_batch
    from app.models.database import SessionLocal
    from app.models.index_status import UrlIndexStatus

    try:
        # URL thô do caller gửi thẳng: chỉ giữ URL thuộc domain của workspace.
        urls = _filter_urls_to_workspace_domain(
            request.workspace_id, list(request.urls), current_user
        )
        # Điều kiện dùng `request.urls` (đầu vào gốc) chứ không phải `urls` đã lọc:
        # caller gửi URL thô mà bị lọc sạch thì phải báo lỗi, không im lặng rơi
        # sang url_ids.
        if request.url_ids and not request.urls:
            db = SessionLocal()
            records = (
                db.query(UrlIndexStatus)
                .filter(
                    UrlIndexStatus.id.in_(request.url_ids),
                    # Ownership guard: chỉ resolve URL thuộc đúng workspace đã được
                    # assert_workspace_access() xác thực ở trên. Thiếu điều kiện này,
                    # caller có thể truyền url_ids của workspace KHÁC và submit URL
                    # của người ta lên Google Indexing API dưới tên workspace mình.
                    UrlIndexStatus.workspace_id == request.workspace_id,
                )
                .all()
            )
            urls = [r.url for r in records]
            db.close()
            dropped = len(set(request.url_ids)) - len(records)
            if dropped > 0:
                logger.warning(
                    "confirm-submit: bỏ qua %d/%d url_ids không thuộc workspace %s (user_id=%s)",
                    dropped, len(set(request.url_ids)), request.workspace_id,
                    getattr(current_user, "id", None),
                )

        if not urls:
            if request.urls:
                raise HTTPException(
                    status_code=400,
                    detail="Không có URL hợp lệ: URL phải thuộc website của workspace này",
                )
            raise HTTPException(status_code=400, detail="No URLs specified")

        result = await execute_submit_batch(request.workspace_id, urls)
        return BulkScanSubmitResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Confirm submit failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/bulk-scan/export/{workspace_id}")
async def bulk_scan_export(
    workspace_id: int = Depends(require_workspace_access),
    status: str = Query("all"),
    format: str = Query("csv"),
):
    """Stream CSV export of scan results."""
    from app.services.bulk_index_checker import get_scan_results

    try:
        # Get all results (no pagination for export)
        result = await get_scan_results(
            workspace_id, filter_status=status, page=1, per_page=10000
        )
        urls = result.get("urls", [])

        if not urls:
            raise HTTPException(status_code=404, detail="No results to export")

        # Build CSV
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "URL", "Status", "Check Method", "Verdict", "Coverage State",
            "Robots.txt", "Published Date", "Last Crawled",
            "Checked At", "Days Since Checked"
        ])
        # Honest provenance per row — a crawler guess must not read like a GSC
        # verdict once it is out of the app and in someone's spreadsheet.
        method_labels = {
            "gsc_api": "GSC API (Google xác nhận)",
            "crawler": "Crawler heuristic (~60% — suy đoán)",
        }
        for u in urls:
            writer.writerow([
                u.get("url", ""),
                u.get("status", ""),
                method_labels.get(u.get("check_method"), "Không rõ"),
                u.get("verdict", ""),
                u.get("coverage_state", ""),
                u.get("robots_txt_state", ""),
                u.get("published_date", ""),
                u.get("last_crawl_time", ""),
                u.get("checked_at", ""),
                u.get("days_since_checked", ""),
            ])

        buffer = io.BytesIO(output.getvalue().encode("utf-8-sig"))
        filename = f"bulk_scan_{workspace_id}_{status}.csv"

        return StreamingResponse(
            buffer,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Export failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


# ══════════════════════════════════════════════════════════════════════
#  WORKSPACE DASHBOARD — Index Overview
# ══════════════════════════════════════════════════════════════════════


@router.get("/workspace-status/{workspace_id}")
async def workspace_index_status(workspace_id: int = Depends(require_workspace_access)):
    """
    Dashboard overview: index status summary cho workspace.
    Trả về: total URLs, indexed count, not_indexed, index rate, last scan info.
    """
    from app.models.database import SessionLocal
    from app.models.index_status import UrlIndexStatus, BulkScanSession
    from app.models.workspace import Workspace
    from sqlalchemy import func

    db = SessionLocal()
    try:
        # Workspace info
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            raise HTTPException(404, "Workspace không tồn tại")

        # Status counts
        status_counts = dict(
            db.query(UrlIndexStatus.status, func.count(UrlIndexStatus.id))
            .filter(UrlIndexStatus.workspace_id == workspace_id)
            .group_by(UrlIndexStatus.status)
            .all()
        )

        total = sum(status_counts.values())
        indexed = status_counts.get("indexed", 0)
        not_indexed = status_counts.get("not_indexed", 0)
        soft_404 = status_counts.get("soft_404", 0)
        excluded = status_counts.get("excluded", 0)
        pending = status_counts.get("pending", 0)
        errors = status_counts.get("error", 0)
        index_rate = round((indexed / total * 100), 1) if total > 0 else 0

        from app.services.sitemap_crawler import google_measurement
        provenance_groups = (
            db.query(UrlIndexStatus.check_method, UrlIndexStatus.verdict,
                     UrlIndexStatus.status, func.count(UrlIndexStatus.id))
            .filter(UrlIndexStatus.workspace_id == workspace_id)
            .group_by(UrlIndexStatus.check_method, UrlIndexStatus.verdict, UrlIndexStatus.status).all()
        )

        measurement = google_measurement(provenance_groups)
        crawler_count = sum(count for method, verdict, status, count in provenance_groups
                            if method == "crawler" and status in ("indexed", "not_indexed", "excluded", "soft_404"))

        # Last scan session
        last_scan = (
            db.query(BulkScanSession)
            .filter(BulkScanSession.workspace_id == workspace_id)
            .order_by(BulkScanSession.started_at.desc())
            .first()
        )

        # Has Service Account?
        from app.services.index_manager import _manager
        has_sa = _manager.has_service_account()

        return {
            "workspace_id": workspace_id,
            "site_name": ws.name,
            "site_url": ws.site_url,
            "total_urls": total,
            "indexed": indexed,
            "not_indexed": not_indexed,
            "soft_404": soft_404,
            "excluded": excluded,
            "pending": pending,
            "errors": errors,
            "index_rate": index_rate,
            "index_rate_label": "Tổng hợp trạng thái lưu trữ (gồm suy đoán crawler)",
            **measurement,
            "has_service_account": has_sa,
            "last_scan": last_scan.to_dict() if last_scan else None,
            "status_breakdown": status_counts,
            "method_breakdown": {
                "gsc_api": measurement["google_checked_urls"],
                "crawler": crawler_count,
                "errors": measurement["check_failed_urls"],
                "unknown": total - measurement["google_checked_urls"] - crawler_count - measurement["check_failed_urls"],
            },
        }
    finally:
        db.close()


@router.get("/scan-history/{workspace_id}")
async def scan_history(
    workspace_id: int = Depends(require_workspace_access),
    limit: int = Query(20, ge=1, le=100),
    batch_id: Optional[str] = Query(None, max_length=100),
):
    """
    Lịch sử scan sessions cho workspace.
    Trả về list scan sessions (newest first).
    """
    from app.models.database import SessionLocal
    from app.models.index_status import BulkScanSession

    db = SessionLocal()
    try:
        query = db.query(BulkScanSession).filter(BulkScanSession.workspace_id == workspace_id)
        if batch_id is not None:
            query = query.filter(BulkScanSession.id == batch_id)
        sessions = (
            query
            .order_by(BulkScanSession.started_at.desc())
            .limit(limit)
            .all()
        )
        return {
            "workspace_id": workspace_id,
            "total_sessions": len(sessions),
            "sessions": [s.to_dict() for s in sessions],
        }
    finally:
        db.close()


@router.get("/workspace-urls/{workspace_id}")
async def workspace_urls(
    workspace_id: int = Depends(require_workspace_access),
    status: str = Query("all", description="Filter: all|indexed|not_indexed|soft_404|excluded|pending|error"),
    search: str = Query("", description="Search URL text"),
    sort_by: str = Query("checked_at_desc", description="Sort: checked_at_desc|status|url"),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=10, le=200),
):
    """
    Paginated URL list cho workspace dashboard.
    Hỗ trợ filter by status, search, sort.
    """
    from app.models.database import SessionLocal
    from app.models.index_status import UrlIndexStatus
    from sqlalchemy import func

    db = SessionLocal()
    try:
        query = db.query(UrlIndexStatus).filter(
            UrlIndexStatus.workspace_id == workspace_id
        )

        # Filter
        if status != "all":
            query = query.filter(UrlIndexStatus.status == status)

        # Search
        if search:
            query = query.filter(UrlIndexStatus.url.contains(search))

        # Count before pagination
        total = query.count()

        # Sort
        if sort_by == "status":
            query = query.order_by(UrlIndexStatus.status)
        elif sort_by == "url":
            query = query.order_by(UrlIndexStatus.url)
        else:
            query = query.order_by(UrlIndexStatus.checked_at.desc())

        # Paginate
        offset = (page - 1) * per_page
        records = query.offset(offset).limit(per_page).all()

        from app.services.index_inspection_store import observation_metadata
        return {
            "urls": [{**r.to_dict(), **observation_metadata(db, r)} for r in records],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "total_pages": (total + per_page - 1) // per_page,
            },
        }
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
#  DEINDEX ALERTS — Module 3 Extension
# ══════════════════════════════════════════════════════════════════════

@router.get("/deindex-alerts")
async def get_deindex_alerts(
    workspace_id: int = Depends(require_workspace_access),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=10, le=200),
    days: int = Query(30, description="Lọc alerts trong N ngày gần nhất"),
):
    """
    Danh sách URLs bị mất index (indexed → not_indexed transition).
    Dùng cho dashboard widget + Index Manager tab Deindex Alerts.
    """
    from app.models.database import SessionLocal
    from app.models.index_status import UrlIndexStatus
    from datetime import datetime, timezone, timedelta

    db = SessionLocal()
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        query = db.query(UrlIndexStatus).filter(
            UrlIndexStatus.workspace_id == workspace_id,
            UrlIndexStatus.is_deindex_alert == 1,
            UrlIndexStatus.deindex_detected_at >= cutoff,
        ).order_by(UrlIndexStatus.deindex_detected_at.desc())

        total = query.count()
        offset = (page - 1) * per_page
        records = query.offset(offset).limit(per_page).all()

        return {
            "total": total,
            "alerts": [
                {
                    "id": r.id,
                    "url": r.url,
                    "previous_status": r.previous_status,
                    "current_status": r.status,
                    "coverage_state": r.coverage_state,
                    "deindex_detected_at": (
                        r.deindex_detected_at.isoformat()
                        if r.deindex_detected_at else None
                    ),
                    "last_crawl_time": r.last_crawl_time,
                }
                for r in records
            ],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "total_pages": (total + per_page - 1) // per_page,
            },
        }
    finally:
        db.close()


@router.get("/deindex-alerts/summary")
async def get_deindex_summary(workspace_id: int = Depends(require_workspace_access)):
    """
    Summary cho dashboard widget:
    - total_alerts (7 ngày)
    - last_detected_at
    - sample URLs (3 URLs mới nhất)
    """
    from app.models.database import SessionLocal
    from app.models.index_status import UrlIndexStatus
    from datetime import datetime, timezone, timedelta

    db = SessionLocal()
    try:
        cutoff_7d = datetime.now(timezone.utc) - timedelta(days=7)
        cutoff_30d = datetime.now(timezone.utc) - timedelta(days=30)

        count_7d = db.query(UrlIndexStatus).filter(
            UrlIndexStatus.workspace_id == workspace_id,
            UrlIndexStatus.is_deindex_alert == 1,
            UrlIndexStatus.deindex_detected_at >= cutoff_7d,
        ).count()

        count_30d = db.query(UrlIndexStatus).filter(
            UrlIndexStatus.workspace_id == workspace_id,
            UrlIndexStatus.is_deindex_alert == 1,
            UrlIndexStatus.deindex_detected_at >= cutoff_30d,
        ).count()

        recent = db.query(UrlIndexStatus).filter(
            UrlIndexStatus.workspace_id == workspace_id,
            UrlIndexStatus.is_deindex_alert == 1,
        ).order_by(UrlIndexStatus.deindex_detected_at.desc()).limit(3).all()

        last_detected = recent[0].deindex_detected_at if recent else None

        return {
            "workspace_id": workspace_id,
            "alerts_7d": count_7d,
            "alerts_30d": count_30d,
            "last_detected_at": last_detected.isoformat() if last_detected else None,
            "sample_urls": [r.url for r in recent],
        }
    finally:
        db.close()


@router.post("/deindex-alerts/dismiss/{url_id}")
async def dismiss_deindex_alert(url_id: int, current_user: User = Depends(get_current_active_user)):
    """Xác nhận đã xử lý một deindex alert (clear is_deindex_alert flag)."""
    from app.models.database import SessionLocal
    from app.models.index_status import UrlIndexStatus

    db = SessionLocal()
    try:
        record = db.query(UrlIndexStatus).filter(UrlIndexStatus.id == url_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="URL không tìm thấy")
        assert_workspace_access(record.workspace_id, current_user)
        record.is_deindex_alert = 0
        db.commit()
        return {"dismissed": True, "url": record.url}
    finally:
        db.close()


@router.get("/deindex-alerts/export")
async def export_deindex_alerts(
    workspace_id: int = Depends(require_workspace_access),
    days: int = Query(30),
):
    """Export toàn bộ deindex alerts ra Excel."""
    from app.models.database import SessionLocal
    from app.models.index_status import UrlIndexStatus
    from datetime import datetime, timezone, timedelta

    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        raise HTTPException(status_code=500, detail="openpyxl chưa được cài đặt")

    db = SessionLocal()
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        records = db.query(UrlIndexStatus).filter(
            UrlIndexStatus.workspace_id == workspace_id,
            UrlIndexStatus.is_deindex_alert == 1,
            UrlIndexStatus.deindex_detected_at >= cutoff,
        ).order_by(UrlIndexStatus.deindex_detected_at.desc()).all()

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Deindex Alerts"

        header_fill = PatternFill(start_color="C0392B", end_color="C0392B", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        headers = [
            "URL", "Trạng thái trước", "Trạng thái hiện tại",
            "Coverage State", "Phát hiện lúc", "Lần crawl cuối",
        ]
        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=h)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(wrap_text=True)

        for row, r in enumerate(records, 2):
            ws.cell(row=row, column=1, value=r.url)
            ws.cell(row=row, column=2, value=r.previous_status or "")
            ws.cell(row=row, column=3, value=r.status)
            ws.cell(row=row, column=4, value=r.coverage_state or "")
            ws.cell(row=row, column=5, value=(
                r.deindex_detected_at.strftime("%d/%m/%Y %H:%M")
                if r.deindex_detected_at else ""
            ))
            ws.cell(row=row, column=6, value=r.last_crawl_time or "")

        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 40

        import io as _io
        buf = _io.BytesIO()
        wb.save(buf)
        buf.seek(0)

        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename=deindex_alerts_ws{workspace_id}.xlsx"
            },
        )
    finally:
        db.close()

