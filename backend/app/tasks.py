"""
GenSeo AI — Celery Tasks  ★  v7.0
====================================
Async task definitions for Celery workers.
Each task wraps a service call with retry + error handling.
"""

from __future__ import annotations

from app.services.publication_permission import PublicationHeld, HOLD_REASON, publication_check
import logging

logger = logging.getLogger(__name__)

try:
    from app.celery_app import celery_app
    if celery_app is None:
        raise ImportError("Celery not configured")
except ImportError:
    celery_app = None
    logger.warning("⚠️ Celery tasks module loaded without Celery")


# ── Helper to check Celery availability ──────────────────────────────

def _account_active_for(workspace_id) -> bool:
    """Khách sở hữu website đang hoạt động (trial/active, chưa hết hạn)? Lỗi tra → chạy như cũ."""
    try:
        from app.models.account import ACTIVE_STATUSES, Account
        from app.models.database import SessionLocal
        from app.models.workspace import Workspace
        from app.services.account_lifecycle import effective_status
        s = SessionLocal()
        try:
            acc_id = s.query(Workspace.account_id).filter(Workspace.id == workspace_id).scalar()
            acc = s.query(Account).filter(Account.id == (acc_id or 1)).first()
            return acc is None or effective_status(s, acc) in ACTIVE_STATUSES
        finally:
            s.close()
    except Exception as exc:
        # FAIL-CLOSED (SaaS Phase 5): không tra được trạng thái khách → bỏ qua lượt này
        logger.warning("không tra được trạng thái khách của ws=%s — bỏ qua task: %s", workspace_id, exc)
        return False


def _with_tenant_scope(func):
    """Task nhận workspace_id chạy trong ngữ cảnh khách của website đó (SaaS Phase 2):
    mọi settings.<KHOÁ> trong task = khoá của khách sở hữu website, không phải khoá
    Mắt Bão. Task không gắn website (chạy cho mọi website) để Phase 5 xử lý."""
    import functools
    import inspect
    sig = inspect.signature(func)
    keys = [k for k in ("workspace_id", "article_id", "workflow_id") if k in sig.parameters]
    if not keys:
        return func

    def _workspace_of(arguments: dict):
        if arguments.get("workspace_id"):
            return arguments["workspace_id"]
        from app.models.database import SessionLocal
        s = SessionLocal()
        try:
            if arguments.get("article_id"):
                from app.models.article import Article
                return s.query(Article.workspace_id).filter(Article.id == arguments["article_id"]).scalar()
            if arguments.get("workflow_id"):
                from app.models.automation import AutomationWorkflow
                return s.query(AutomationWorkflow.workspace_id).filter(
                    AutomationWorkflow.id == arguments["workflow_id"]).scalar()
        finally:
            s.close()
        return None

    @functools.wraps(func)
    def inner(*args, **kwargs):
        try:
            arguments = sig.bind_partial(*args, **kwargs).arguments
        except TypeError:
            arguments = {}
        if not any(arguments.get(k) for k in keys):
            return func(*args, **kwargs)  # task không gắn website/bài/workflow cụ thể → Phase 5
        from app.core.credentials import tenant_scope
        ws = _workspace_of(arguments)
        if ws and not _account_active_for(ws):
            # SaaS Phase 4: khách chưa xác minh / hết hạn / tạm ngưng → không chạy tác vụ tự động
            import logging
            logging.getLogger(__name__).info("bỏ qua task %s: khách của ws=%s không hoạt động", func.__name__, ws)
            return None
        # Có id nhưng không tìm ra website → ngữ cảnh "không khách nào" (không khoá Mắt Bão)
        with tenant_scope(workspace_id=ws if ws else -1):
            return func(*args, **kwargs)
    return inner


def _task_or_noop(func):
    """Register as Celery task if available, else return no-op."""
    func = _with_tenant_scope(func)
    if celery_app:
        return celery_app.task(bind=True, max_retries=3)(func)
    return func


def _run_async(coro):
    """
    Drive a coroutine from this synchronous task module.

    asyncio.get_event_loop() raises in a worker thread that has no loop of its
    own (Python 3.12+), so don't assume the ambient loop that only exists on the
    main thread. If a loop IS already running here, hand the work to a private
    loop on another thread rather than deadlocking on the current one.
    """
    import asyncio

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)

    import concurrent.futures
    import contextvars

    # ThreadPoolExecutor KHÔNG mang contextvars sang luồng mới: thiếu copy_context thì
    # ngữ cảnh khách (tenant_scope) mất và bài của khách được đăng bằng khoá Mắt Bão.
    ctx = contextvars.copy_context()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(ctx.run, asyncio.run, coro).result()


# ── Critical Queue Tasks ─────────────────────────────────────────────

@_task_or_noop
def publish_scheduled_article(self, article_id: str):
    """
    Auto-publish article at scheduled time.
    Called by Celery Beat or via apply_async(eta=...).
    """
    import asyncio
    import json
    from datetime import datetime, timezone

    from app.models.database import SessionLocal
    from app.models.article import Article
    from app.models.workspace import Workspace

    logger.info("📤 Task: publish_scheduled_article article_id=%s", article_id)

    db = SessionLocal()
    claimed_by_this_attempt = False
    try:
        scope = db.query(Article.workspace_id).filter(Article.id == article_id).first()
        if not scope:
            return
        check = publication_check(db, scope[0])
        check()
        # Atomic claim: only a message for an article that is STILL scheduled
        # and due may publish it, and only one consumer wins. A cancelled
        # (status → draft) or rescheduled (scheduled_at moved later) article
        # turns a stale queued message into a no-op, and the APScheduler loop
        # and this task can no longer both publish the same article.
        from datetime import timedelta
        claimed = db.query(Article).filter(
            Article.id == article_id,
            Article.status == "scheduled",
            Article.scheduled_at.isnot(None),
            Article.scheduled_at <= datetime.now(timezone.utc) + timedelta(seconds=60),
        ).update({Article.status: "publishing"}, synchronize_session=False)
        db.commit()
        if claimed != 1:
            logger.info("Article %s not due/scheduled or already claimed — skipping", article_id)
            return
        claimed_by_this_attempt = True
        article = db.query(Article).filter(Article.id == article_id).first()
        if not article:
            return

        workspace = db.query(Workspace).filter(
            Workspace.id == article.workspace_id,
        ).first()
        if not workspace:
            raise PublicationHeld()

        # Route by platform. This task drove the WordPress publisher
        # unconditionally, so every non-WordPress workspace failed here with
        # "chưa kết nối WordPress" — scheduled publishing had never worked for
        # matbao.net News at all, only the manual "Publish ngay" button did.
        _platform = getattr(workspace, "platform_type", "wordpress") or "wordpress"

        if _platform == "matbao_news":
            if not getattr(workspace, "news_api_key", None):
                article.status = "failed"
                article.error_message = (
                    "matbao.net News chưa được kết nối — thiếu API key trong Workspaces."
                )
                db.commit()
                return

            article.status = "publishing"
            db.commit()

            from app.services.news_publisher_service import publish_article_to_news

            news_res = _run_async(publish_article_to_news(article, workspace, publication_check=check))
            if news_res.get("success"):
                article.status = "published"
                article.news_post_id = news_res.get("post_id") or article.news_post_id
                article.news_post_url = news_res.get("post_url") or article.news_post_url
                article.published_at = datetime.now(timezone.utc)
                article.error_message = None
                logger.info(
                    "✅ Scheduled article published to News: id=%s post_id=%s",
                    article_id, news_res.get("post_id"),
                )
            else:
                article.status = "failed"
                article.error_message = (news_res.get("error") or "Publish News thất bại")[:500]
                logger.error(
                    "❌ Scheduled News publish failed: id=%s err=%s",
                    article_id, article.error_message,
                )
            db.commit()
            return

        if _platform == "cms_headless":
            article.status = "publishing"
            db.commit()

            from app.services.cms_headless_service import publish_article_to_cms

            cms_res = _run_async(publish_article_to_cms(article, workspace, publication_check=check))
            if cms_res.get("success"):
                article.status = "published"
                article.cms_post_id = cms_res.get("post_id") or article.cms_post_id
                article.cms_post_url = cms_res.get("post_url") or article.cms_post_url
                article.published_at = datetime.now(timezone.utc)
                article.error_message = None
                logger.info(
                    "✅ Scheduled article published to CMS: id=%s post_id=%s",
                    article_id, cms_res.get("post_id"),
                )
            else:
                article.status = "failed"
                article.error_message = (cms_res.get("error") or "Publish CMS thất bại")[:500]
                logger.error(
                    "❌ Scheduled CMS publish failed: id=%s err=%s",
                    article_id, article.error_message,
                )
            db.commit()
            return

        if _platform != "wordpress":
            article.status = "failed"
            article.error_message = (
                f"Đăng theo lịch chưa hỗ trợ nền tảng '{_platform}' — hiện chỉ chạy cho WordPress. "
                "Dùng nút Publish ngay ở Article Manager."
            )
            db.commit()
            return

        if not workspace.wp_username:
            article.status = "failed"
            article.error_message = "Workspace chưa kết nối WordPress"
            db.commit()
            return

        # Mark as publishing
        article.status = "publishing"
        db.commit()

        # Run async publish flow
        from app.services.wp_publisher import publish_to_wordpress

        images = json.loads(article.images_json or "[]")

        # Schema: content <script> (default) OR post meta for the WP helper.
        _content = article.content_html
        _schema_meta = None
        try:
            from app.services.schema_generator_service import (
                build_schema, build_schema_meta, inject_schema_script, strip_schema_block)
            _method = getattr(workspace, "schema_inject_method", "content") or "content"
            _mode = getattr(article, "schema_mode", None) or "auto_safe"
            _schema_str = ""
            if getattr(workspace, "schema_enabled", True):
                _has_plugin = (workspace.seo_plugin or "").lower() in ("rankmath", "yoast")
                if getattr(article, "schema_auto_generated", True):
                    _schema_str = build_schema(article, workspace, schema_mode=_mode, has_seo_plugin=_has_plugin)["schema_json"]
                else:
                    _schema_str = article.schema_json or ""
                if _schema_str and getattr(workspace, "schema_auto_validate", True):
                    from app.services.schema_validation_service import assess
                    if not assess(_schema_str, has_seo_plugin=_has_plugin)["valid"]:
                        _schema_str = ""
            if _method == "meta":
                _content = strip_schema_block(article.content_html)
                if _schema_str:
                    _hint = {"rankmath": "rank_math", "yoast": "yoast"}.get((workspace.seo_plugin or "").lower(), "none")
                    _schema_meta = build_schema_meta(_schema_str, _mode, _hint)
            else:
                _content = inject_schema_script(article.content_html, _schema_str)
        except Exception as _e:
            logger.warning("schema handling failed (non-blocking): %s", _e)

        result = _run_async(
            publish_to_wordpress(
                site_url=workspace.wp_base_url,
                wp_username=workspace.wp_username,
                wp_app_password=workspace.wp_app_password,
                title=article.title,
                html_content=_content,
                meta_description=article.meta_description,
                publish_now=True,
                seo_plugin=workspace.seo_plugin or "rankmath",
                focus_keyword=article.focus_keyword,
                schema_json="",
                images=images,
                schema_meta=_schema_meta,
                publication_check=check,
            )
        )

        if result.success:
            article.status = "published"
            article.wp_post_id = result.post_id
            article.wp_post_url = result.post_url
            article.wp_featured_media_id = 0
            article.published_at = datetime.now(timezone.utc)
            article.error_message = None
            article.schema_meta_sync = getattr(result, "schema_meta_sync", "") or ""
            db.commit()
            # Close the Publish→Track loop (non-blocking; after publish commit).
            try:
                from app.services.content_loop import link_published_article
                link_published_article(db, article)
            except Exception:
                pass
            logger.info(
                "✅ Article published: id=%s post_id=%d url=%s",
                article_id, result.post_id, result.post_url,
            )
        else:
            article.status = "failed"
            article.error_message = result.error
            db.commit()
            logger.error("❌ Publish failed for %s: %s", article_id, result.error)
            raise Exception(result.error)  # Trigger Celery retry

    except PublicationHeld:
        db.rollback()
        article = db.query(Article).filter(Article.id == article_id).first()
        if article and (article.status == "scheduled" or (claimed_by_this_attempt and article.status == "publishing")):
            article.status = "scheduled" if article.scheduled_at else "draft"
            article.error_message = HOLD_REASON
            db.commit()
        return {"held": True, "reason": HOLD_REASON}
    except Exception as e:
        try:
            article = db.query(Article).filter(Article.id == article_id).first()
            if article and article.status == "publishing":
                article.status = "failed"
                article.error_message = str(e)
                db.commit()
        except Exception:
            pass
        logger.error("Task publish_scheduled_article failed: %s", e, exc_info=True)
        raise  # Celery retry
    finally:
        db.close()


@_task_or_noop
def process_publish_queue(self):
    """Check calendar for articles due for publish."""
    logger.info("⏰ Task: process_publish_queue")
    from datetime import datetime, timezone
    from app.models.database import SessionLocal
    from app.models.article import Article

    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        # Find articles that are scheduled and due
        due_articles = db.query(Article).filter(
            Article.status == "scheduled",
            Article.scheduled_at <= now
        ).all()
        # SaaS Phase 5: bỏ qua bài của khách tạm ngưng ngay từ đầu (giữ "scheduled")
        from app.services.tenant_jobs import active_workspace_ids
        active = active_workspace_ids(db, {a.workspace_id for a in due_articles})
        due_articles = [a for a in due_articles if a.workspace_id in active]

        if not due_articles:
            logger.info("No articles due for publish at this time.")
            return

        logger.info("Found %d articles due for publish.", len(due_articles))
        
        for article in due_articles:
            try:
                # Directly call publish_scheduled_article (if Celery beat is calling this, ok. If fallback, ok too).
                # We can call the actual function via .__wrapped__ or directly if it's not bound.
                # Actually, publish_scheduled_article might be a Celery Task object.
                # Let's call it synchronously if we're in the fallback, or let Celery handle it.
                # To be safe, we invoke it directly via python call.
                if hasattr(publish_scheduled_article, '__wrapped__'):
                    publish_scheduled_article.__wrapped__(None, str(article.id))
                else:
                    publish_scheduled_article(None, str(article.id))
            except Exception as e:
                logger.error("Failed to process publish for article %s: %s", article.id, e)
                
    except Exception as exc:
        logger.error("process_publish_queue failed: %s", exc)
    finally:
        db.close()


@_task_or_noop
def pre_publish_warning_task(self):
    """Check for articles that are about to be published and send warnings."""
    logger.info("⏰ Task: pre_publish_warning_task")
    from app.services.calendar_notifications import send_pre_publish_warnings
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    db = SessionLocal()
    try:
        from app.services.tenant_jobs import active_workspace_ids
        ws_ids = sorted(active_workspace_ids(db, only_enabled=True))  # SaaS Phase 5
    except Exception as e:
        logger.error("Failed to get workspaces for pre-publish warnings: %s", e)
        ws_ids = []
    finally:
        db.close()

    from app.services.tenant_jobs import log_job_error, workspace_job
    for ws_id in ws_ids:
        try:
            with workspace_job(ws_id, "pre_publish_warning"):
                send_pre_publish_warnings(ws_id)
        except Exception as e:  # một website lỗi không chặn các website sau
            log_job_error(logger, "pre_publish_warning", ws_id, e)


# ── Default Queue Tasks ──────────────────────────────────────────────

@_task_or_noop
def generate_content(self, workspace_id: int, keyword: str, config: dict = None):
    """Generate article content via the real Content Engine pipeline and
    write the result into the Article row the caller already created
    (config['article_id']) — used by both fresh-article requests and the
    Content Decay auto-rewrite/auto-refresh flows (config['decay_id']).
    Previously a no-op stub: callers reported "queued" and the article sat
    at generation_status="queued" forever with zero content ever written."""
    import asyncio

    from app.models.database import SessionLocal
    from app.models.article import Article
    from app.schemas.content import ContentRequest
    from app.services.content_engine import generate_content as run_content_engine

    config = config or {}
    article_id = config.get("article_id")
    decay_id = config.get("decay_id")
    logger.info("✏️ Task: generate_content ws=%d kw='%s' article_id=%s", workspace_id, keyword, article_id)

    db = SessionLocal()
    try:
        result = asyncio.run(run_content_engine(ContentRequest(keyword=keyword)))

        article = db.query(Article).filter(Article.id == article_id).first() if article_id else None
        if article:
            if result.error:
                article.status = "failed"
                article.error_message = str(result.error)[:2000]
            else:
                article.title = result.title or article.title
                article.content_html = result.html_content
                article.meta_description = result.meta_description
                article.word_count = result.word_count
                article.eeat_score = result.eeat_score
                article.status = "draft"
            db.commit()

        if decay_id:
            from app.models.content_decay import ContentDecay
            decay = db.query(ContentDecay).filter(ContentDecay.id == decay_id).first()
            if decay:
                # Column values per model comment: needs_review|rewriting|refreshed|ignored
                decay.status = "refreshed" if not (article and article.status == "failed") else "needs_review"
                db.commit()

        logger.info(
            "✅ generate_content done ws=%d kw='%s' article_id=%s ok=%s",
            workspace_id, keyword, article_id, not bool(result.error),
        )
    except Exception as exc:
        logger.error("generate_content task failed ws=%d kw='%s': %s", workspace_id, keyword, exc, exc_info=True)
        try:
            if article_id:
                article = db.query(Article).filter(Article.id == article_id).first()
                if article:
                    article.status = "failed"
                    article.error_message = str(exc)[:2000]
                    db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()


@_task_or_noop
def generate_featured_image_task(self, keyword: str, niche: str = "SEO Blog", workspace_id: int = None):
    """Generate featured image via Gemini."""
    logger.info("🎨 Task: generate_featured_image keyword='%s'", keyword)


@_task_or_noop
def generate_monthly_reports(self):
    """Generate monthly SEO reports for all workspaces."""
    logger.info("📊 Task: generate_monthly_reports")


@_task_or_noop
def system_heartbeat(self):
    """Nhịp tim: beat lên lịch + worker chạy được → ghi mốc thời gian (Phase 7)."""
    from app.services.heartbeat import beat
    beat("worker")


@_task_or_noop
def process_dead_letter_queue(self):
    """Process DLQ — retry failed tasks."""
    logger.info("📥 Task: process_dead_letter_queue")
    import asyncio
    from app.infrastructure.dead_letter_queue import DeadLetterQueue
    dlq = DeadLetterQueue()
    result = _run_async(dlq.process_pending())
    logger.info("📥 DLQ processed: %s", result)


@_task_or_noop
def run_workflow_task(self, workflow_id: int):
    """
    Execute a SEO Automation workflow in a worker instead of the API process.

    run_workflow drives every step of the workflow (audit fetch → AI fix →
    apply to the customer's live site → verify) and may run for many minutes.
    As a FastAPI BackgroundTask that whole run happened inside the API
    container, so one scan tied up an API worker for its full duration — the
    worker pool in docker-compose exists for exactly this kind of work.

    Safe to dispatch more than once: run_workflow claims the row under a
    row-level lock and returns immediately if the workflow is no longer
    "pending" (see workflow_engine._lock_workflow).
    """
    from app.models.database import SessionLocal
    # AutomationWorkflow has FKs to workspaces / audit_issues / audit_sessions.
    # The API process resolves those for free (app.main imports every model
    # module), but a worker only has what the task itself pulls in, and
    # SQLAlchemy then fails the very first query with "Foreign key associated
    # with column 'automation_workflows.workspace_id' could not find table
    # 'workspaces'" — measured: the run aborted and the row stayed "pending".
    # Register the FK targets before touching the ORM. (workspace is also what
    # _notify_workflow_telegram queries.)
    from app.models import seo_audit as _seo_audit_model  # noqa: F401
    from app.models import workspace as _ws_model  # noqa: F401
    from app.services.workflow_engine import run_workflow

    logger.info("🤖 Task: run_workflow_task workflow_id=%s", workflow_id)
    _run_async(run_workflow(workflow_id, SessionLocal))
    logger.info("✅ run_workflow_task finished workflow_id=%s", workflow_id)


# ── Low Priority Queue Tasks ─────────────────────────────────────────

@_task_or_noop
def check_index(self, workspace_id: int, urls: list = None):
    """Check indexing status for URLs."""
    logger.info("🔍 Task: check_index ws=%d", workspace_id)


@_task_or_noop
def backlink_scan(self, workspace_id: int):
    """Scan backlinks for a workspace."""
    logger.info("🔗 Task: backlink_scan ws=%d", workspace_id)


@_task_or_noop
def backlink_scan_all_sites(self):
    """Weekly backlink scan for all workspaces."""
    logger.info("🔗 Task: backlink_scan_all_sites")


@_task_or_noop
def weekly_competitor_scan_all(self):
    """Weekly competitor radar scan for all workspaces — runs every Monday 3 AM."""
    import asyncio
    logger.info("🕵️ Task: weekly_competitor_scan_all starting")
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace
    from app.services.competitive_intel_service import CompetitorRadarService

    db = SessionLocal()
    try:
        from app.services.tenant_jobs import iter_active_workspaces, log_job_error, workspace_job
        workspaces = iter_active_workspaces(db, only_enabled=False)  # SaaS Phase 5
        logger.info("🕵️ Scanning competitors for %d workspaces", len(workspaces))
        for ws in workspaces:
            try:
                with workspace_job(ws.id, "competitor_scan"):
                    result = asyncio.run(CompetitorRadarService.scan_competitors(ws.id, db))
                logger.info("✅ Competitor scan done ws=%d new=%s", ws.id, result.get("new_detections", 0))
            except Exception as e:
                log_job_error(logger, "competitor_scan", ws.id, e)
                db.rollback()
    finally:
        db.close()


@_task_or_noop
def rank_check(self, workspace_id: int, keyword_ids: list = None):
    """Check SERP ranks for tracked keywords."""
    logger.info("📊 Task: rank_check ws=%d", workspace_id)


@_task_or_noop
def rank_check_all_sites(self):
    """Daily rank check for all workspaces."""
    logger.info("📊 Task: rank_check_all_sites")


@_task_or_noop
def check_content_decay(self):
    """
    Weekly content-decay detection for every active workspace — the scheduled
    'Detect' step of the Publish→Track→Decay→Refresh loop. DETECT ONLY:
    it populates the content_decay table (GSC reads). It does NOT auto-rewrite
    or auto-publish — acting on decay stays user-triggered (cost/safety).
    """
    import asyncio
    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    logger.info("📉 Task: check_content_decay (weekly detect)")
    from app.services.tenant_jobs import active_workspace_ids, log_job_error, workspace_job
    with SessionLocal() as db:
        ws_ids = sorted(active_workspace_ids(db, only_enabled=True))  # SaaS Phase 5

    if not ws_ids:
        return {"workspaces": 0}

    from app.services.content_decay import run_decay_detection
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    detected = 0
    try:
        for wid in ws_ids:
            try:
                with workspace_job(wid, "content_decay"):
                    res = loop.run_until_complete(run_decay_detection(wid))
                if isinstance(res, dict) and res.get("success"):
                    detected += res.get("total_detected", 0) or 0
            except Exception as e:
                log_job_error(logger, "check_content_decay", wid, e)
    finally:
        loop.close()
    logger.info("📉 check_content_decay done: %d workspace(s), %d decaying page(s)", len(ws_ids), detected)
    return {"workspaces": len(ws_ids), "detected": detected}


@_task_or_noop
def daily_infrastructure_health_check(self):
    """
    Daily infra health check → Telegram ops alert ONLY if something is wrong
    (no spam). Checks PostgreSQL, Redis, Celery workers, disk, backup freshness.
    Sync task (asyncio.run for the Telegram send), per this codebase's pattern.
    """
    import time
    import shutil
    from app.models.database import SessionLocal

    issues = []

    # PostgreSQL
    try:
        from sqlalchemy import text as _text
        with SessionLocal() as _db:
            _db.execute(_text("SELECT 1"))
    except Exception:
        issues.append("🔴 PostgreSQL UNREACHABLE")

    # Redis
    try:
        from app.infrastructure import get_redis
        get_redis().ping()
    except Exception:
        issues.append("🔴 Redis UNREACHABLE")

    # Celery workers
    try:
        if celery_app is not None:
            workers = celery_app.control.inspect(timeout=3).active() or {}
            if not workers:
                issues.append("🔴 Không có Celery worker nào đang chạy!")
    except Exception:
        issues.append("🟡 Không kiểm tra được Celery workers")

    # Disk
    try:
        d = shutil.disk_usage("/")
        pct = d.used / d.total * 100
        if pct > 90:
            issues.append(f"🔴 Disk CRITICAL: {pct:.0f}%")
        elif pct > 80:
            issues.append(f"🟡 Disk cao: {pct:.0f}%")
    except Exception:
        pass

    # Backup freshness (best-effort; infra-managed)
    try:
        with open("/backups/last_backup_epoch") as f:
            epoch = int(f.read().strip())
        hours = (time.time() - epoch) / 3600
        if hours > 25:
            issues.append(f"🟡 Backup gần nhất: {hours:.0f}h trước (mong đợi <25h)")
    except Exception:
        pass  # no app-level backup record — backups handled at infra level

    if not issues:
        logger.info("✅ daily_infrastructure_health_check: all OK")
        return {"ok": True, "issues": 0}

    import asyncio
    from datetime import datetime, timezone
    msg = ("🚨 GenSeo AI — Infrastructure Alert\n\n" + "\n".join(issues)
           + f"\n\n{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    try:
        from app.services.telegram_service import send_ops_alert
        asyncio.run(send_ops_alert(msg))
    except Exception as e:
        logger.warning("ops alert send failed: %s", e)
    logger.warning("⚠️ daily_infrastructure_health_check: %d issue(s)", len(issues))
    return {"ok": False, "issues": len(issues)}


# ── Bulk Index Scan Tasks ────────────────────────────────────────────

@_task_or_noop
def bulk_index_scan(self, workspace_id: int, session_id: str, urls_json: str = "[]"):
    """
    Background bulk scan task using BulkIndexChecker.
    Updates Redis progress for SSE polling.
    Sends Telegram notification on complete.
    """
    import asyncio
    import json

    logger.info(
        "📡 Task: bulk_index_scan ws=%d session=%s", workspace_id, session_id
    )

    try:
        urls = json.loads(urls_json) if urls_json else []

        # Run async scan in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            from app.services.bulk_index_checker import run_scan_session
            stats = loop.run_until_complete(
                run_scan_session(session_id, workspace_id, urls)
            )
        finally:
            loop.close()

        # Telegram notification
        indexed = stats.get("indexed", 0)
        not_indexed = stats.get("not_indexed", 0)
        errors = stats.get("errors", 0)
        soft_404 = stats.get("soft_404", 0)
        pending = stats.get("pending", 0)
        total = indexed + not_indexed + errors + soft_404 + pending + stats.get("excluded", 0)
        pct = round(indexed / total * 100) if total else 0

        summary_msg = (
            f"📊 <b>Bulk Index Scan Complete</b>\n"
            f"🌐 Workspace: {workspace_id}\n"
            f"─────────────────\n"
            f"✅ Indexed:     {indexed} ({pct}%)\n"
            f"❌ Not Indexed:  {not_indexed}\n"
            f"⚠️ Errors:       {errors}\n"
            f"🔄 Pending:      {pending}\n"
            f"─────────────────\n"
            f"📅 Next scan: Tomorrow 8:00 AM"
        )

        try:
            from app.models.database import SessionLocal
            from app.models.workspace import Workspace

            db = SessionLocal()
            ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
            if ws and getattr(ws, 'telegram_bot_token', None) and getattr(ws, 'telegram_chat_id', None):
                loop2 = asyncio.new_event_loop()
                asyncio.set_event_loop(loop2)
                try:
                    from app.services.telegram_service import send_from_workspace
                    loop2.run_until_complete(send_from_workspace(ws, summary_msg))
                finally:
                    loop2.close()
            db.close()
        except Exception as tg_err:
            logger.warning("⚠️ Telegram notification failed: %s", tg_err)

        logger.info("✅ bulk_index_scan completed: ws=%d stats=%s", workspace_id, stats)
        return stats

    except Exception as exc:
        logger.error("❌ bulk_index_scan failed: %s", exc, exc_info=True)
        try:
            import json as _json
            from app.infrastructure import get_redis
            r = get_redis()
            r.set(
                f"bulk_scan:{session_id}:progress",
                _json.dumps({"status": "failed", "message": str(exc)[:200]}),
                ex=3600,
            )
        except Exception:
            pass
        raise


@_task_or_noop
def scheduled_bulk_scan(self):
    """
    Daily scheduled scan — rotates through all workspaces.
    Runs at 08:00 AM +07 daily.
    Day 1: Site 1 + 2 (500 each)
    Day 2: Site 3 + 4 (500 each)
    Day 3: back to Site 1 + 2 (next 500 offset)
    """
    import asyncio

    logger.info("📅 Task: scheduled_bulk_scan (daily rotation)")

    try:
        from app.models.database import SessionLocal
        from app.models.workspace import Workspace
        from app.models.index_status import ScanRotationState
        from datetime import datetime, timezone

        db = SessionLocal()
        from app.services.tenant_jobs import iter_active_workspaces, workspace_job
        # SaaS Phase 5: chỉ khách đang hoạt động VÀ có đường kiểm tra index (kết nối Google
        # của khách, hoặc SA nội bộ) — website chưa kết nối không chiếm 2 lượt/ngày của vòng quay.
        from app.services.index_manager import _manager as _idx
        workspaces = [w for w in iter_active_workspaces(db, only_enabled=False) if _idx.can_inspect(w.id)]

        if not workspaces:
            logger.info("No workspaces found, skipping scheduled scan")
            db.close()
            return

        # Ensure rotation states exist
        for ws in workspaces:
            state = db.query(ScanRotationState).filter(
                ScanRotationState.workspace_id == ws.id
            ).first()
            if not state:
                state = ScanRotationState(workspace_id=ws.id)
                db.add(state)
        db.commit()

        # Get all rotation states
        states = db.query(ScanRotationState).all()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        # Determine which workspaces to scan today (2 per day)
        all_ws_ids = [ws.id for ws in workspaces]
        ws_count = len(all_ws_ids)

        # Find global rotation day from first state
        first_state = states[0] if states else None
        rotation_day = first_state.rotation_day if first_state else 0

        # Pick 2 workspaces for today
        batch_size = 2  # 2 sites per day
        start_idx = (rotation_day * batch_size) % ws_count
        today_ws_ids = []
        for i in range(min(batch_size, ws_count)):
            idx = (start_idx + i) % ws_count
            today_ws_ids.append(all_ws_ids[idx])

        logger.info("📅 Today's scan: workspaces %s (rotation day %d)", today_ws_ids, rotation_day)

        # Dispatch scans.
        #
        # start_bulk_scan() only PREPARES a session (sitemap crawl + filtering)
        # and hands back urls_data — it does not run or dispatch anything. This
        # loop used to throw that payload away and log "scan started", so the
        # daily rotation produced empty sessions and never checked a single URL.
        #
        # Each workspace gets its own bulk_index_scan task rather than running
        # here: a 500-URL scan takes ~17 min at the GSC rate limit, so both of
        # today's workspaces inside THIS task would exceed the 35-min
        # task_time_limit; as separate tasks each gets its own budget (and the
        # low_priority pool can run them side by side).
        import json as _json

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            from app.services.bulk_index_checker import start_bulk_scan, run_scan_session
            for ws_id in today_ws_ids:
                try:
                    with workspace_job(ws_id, "bulk_scan_prepare"):
                        result = loop.run_until_complete(
                            start_bulk_scan(ws_id, limit=500)
                        )
                    session_id = result["session_id"]
                    urls = result.get("urls_data") or []

                    dispatched = False
                    if hasattr(bulk_index_scan, "apply_async"):
                        try:
                            task = bulk_index_scan.apply_async(
                                args=[ws_id, session_id, _json.dumps(urls)]
                            )
                            dispatched = True
                            logger.info(
                                "📡 Scheduled scan dispatched ws=%d session=%s task=%s (%d URLs)",
                                ws_id, session_id, task.id, len(urls),
                            )
                        except Exception as exc:
                            logger.warning(
                                "Celery dispatch failed for scheduled scan ws=%d (%s) — running here",
                                ws_id, exc,
                            )

                    if not dispatched:
                        with workspace_job(ws_id, "bulk_scan"):
                            loop.run_until_complete(
                                run_scan_session(session_id, ws_id, urls)
                            )
                        logger.info(
                            "📡 Scheduled scan ran in-process ws=%d session=%s (%d URLs)",
                            ws_id, session_id, len(urls),
                        )
                except Exception as e:
                    from app.services.tenant_jobs import log_job_error
                    log_job_error(logger, "scheduled_bulk_scan", ws_id, e)
        finally:
            loop.close()

        # Update rotation day
        new_day = rotation_day + 1
        for state in states:
            state.rotation_day = new_day
            state.last_scan_date = today
        db.commit()
        db.close()

        logger.info("✅ Scheduled bulk scan completed for day %d", rotation_day)

        # ── Deindex Monitor: run after bulk scan for today's workspaces ──
        try:
            from app.services.deindex_monitor_service import run_deindex_monitor
            deindex_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(deindex_loop)
            try:
                for ws_id in today_ws_ids:
                    try:
                        with workspace_job(ws_id, "deindex_monitor"):
                            result = deindex_loop.run_until_complete(
                                run_deindex_monitor(ws_id)
                            )
                        logger.info(
                            "🔍 Deindex monitor ws=%d: checked=%s deindexed=%s telegram=%s",
                            ws_id,
                            result.get("urls_checked", 0),
                            result.get("deindexed_count", 0),
                            result.get("telegram_sent", False),
                        )
                    except Exception as dm_err:
                        from app.services.tenant_jobs import log_job_error
                        log_job_error(logger, "deindex_monitor", ws_id, dm_err)
            finally:
                deindex_loop.close()
        except Exception as dm_import_err:
            logger.error("❌ Deindex monitor import/setup error: %s", dm_import_err)

    except Exception as exc:
        logger.error("❌ scheduled_bulk_scan failed: %s", exc, exc_info=True)


# ── Keyword Alert Check ──────────────────────────────────────────────

@_task_or_noop
def daily_traffic_anomaly_check(self):
    """
    Daily traffic anomaly detection — 7:00 AM.
    Compares GSC data Week-over-Week for all active workspaces.
    Sends Telegram alerts for critical/warning anomalies.
    """
    import asyncio

    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    logger.info("🚨 Task: daily_traffic_anomaly_check starting")

    db = SessionLocal()
    try:
        from app.services.tenant_jobs import active_workspace_ids, log_job_error, workspace_job
        ws_ids = sorted(active_workspace_ids(db, only_enabled=True))  # SaaS Phase 5
        db.close()

        if not ws_ids:
            logger.info("🚨 No active workspaces, skipping anomaly check")
            return

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            from app.services.traffic_anomaly import run_anomaly_detection
            total_anomalies = 0
            for ws_id in ws_ids:
                try:
                    with workspace_job(ws_id, "traffic_anomaly"):
                        result = loop.run_until_complete(run_anomaly_detection(ws_id))
                    count = result.get("total_detected", 0)
                    total_anomalies += count
                    logger.info("🚨 Workspace %d: %d anomalies detected", ws_id, count)
                except Exception as e:
                    log_job_error(logger, "traffic_anomaly", ws_id, e)
            logger.info(
                "✅ Traffic anomaly check completed: %d total anomalies across %d workspaces",
                total_anomalies, len(ws_ids),
            )
        finally:
            loop.close()

    except Exception as exc:
        logger.error("❌ daily_traffic_anomaly_check failed: %s", exc, exc_info=True)
    finally:
        try:
            db.close()
        except Exception:
            pass


@_task_or_noop
def weekly_traffic_anomaly_report(self):
    """
    Weekly Telegram digest — Sunday 8:00 AM.
    Sends per-workspace summary: totals, top critical, wins, recurring pages.
    """
    import asyncio

    from app.models.database import SessionLocal
    from app.models.workspace import Workspace

    logger.info("📊 Task: weekly_traffic_anomaly_report starting")

    db = SessionLocal()
    try:
        workspaces = (
            db.query(Workspace)
            .filter(
                Workspace.is_active == True,
                Workspace.anomaly_notify_telegram == True,
            )
            .all()
        )
        from app.services.tenant_jobs import active_workspace_ids, log_job_error, workspace_job
        active = active_workspace_ids(db, [ws.id for ws in workspaces])  # SaaS Phase 5
        ws_ids = [ws.id for ws in workspaces if ws.id in active]
        db.close()

        if not ws_ids:
            logger.info("📊 No workspaces with Telegram enabled — skipping weekly report")
            return

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            from app.services.traffic_anomaly import generate_weekly_report as _report
            for ws_id in ws_ids:
                try:
                    with workspace_job(ws_id, "anomaly_weekly_report"):
                        result = loop.run_until_complete(_report(ws_id))
                    logger.info(
                        "📊 Weekly report ws=%d: %s",
                        ws_id,
                        result.get("message") or f"{result.get('anomalies_total', 0)} anomalies",
                    )
                except Exception as e:
                    log_job_error(logger, "anomaly_weekly_report", ws_id, e)
        finally:
            loop.close()

    except Exception as exc:
        logger.error("❌ weekly_traffic_anomaly_report failed: %s", exc, exc_info=True)
    finally:
        try:
            db.close()
        except Exception:
            pass


@_task_or_noop
def daily_keyword_alert_check(self):
    """
    Daily keyword alert check — 6:30 AM (after rank check at 6:00 AM).
    Loops through all active workspaces with tracked keywords.
    """
    import asyncio

    from app.models.database import SessionLocal
    from app.models.workspace import Workspace
    from app.models.rank_tracker import TrackedKeyword

    logger.info("🔔 Task: daily_keyword_alert_check starting")

    db = SessionLocal()
    try:
        # Find workspaces that have tracked keywords
        ws_ids_with_keywords = (
            db.query(TrackedKeyword.workspace_id)
            .filter(TrackedKeyword.is_active == True)
            .distinct()
            .all()
        )
        from app.services.tenant_jobs import active_workspace_ids, log_job_error, workspace_job
        active = active_workspace_ids(db, [row[0] for row in ws_ids_with_keywords])  # SaaS Phase 5
        ws_ids = sorted(active)

        if not ws_ids:
            logger.info("🔔 No workspaces with tracked keywords, skipping")
            return

        db.close()

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        try:
            from app.services.keyword_monitor import run_keyword_alert_check
            total_alerts = 0
            for ws_id in ws_ids:
                try:
                    with workspace_job(ws_id, "keyword_alert"):
                        alerts = loop.run_until_complete(run_keyword_alert_check(ws_id))
                    total_alerts += len(alerts)
                    logger.info("🔔 Workspace %d: %d alerts generated", ws_id, len(alerts))
                except Exception as e:
                    log_job_error(logger, "keyword_alert", ws_id, e)
            logger.info("✅ Keyword alert check completed: %d total alerts across %d workspaces",
                         total_alerts, len(ws_ids))
        finally:
            loop.close()

    except Exception as exc:
        logger.error("❌ daily_keyword_alert_check failed: %s", exc, exc_info=True)
    finally:
        try:
            db.close()
        except Exception:
            pass


# ── SEO Intelligence OS — daily knowledge ingest ─────────────────────

@_task_or_noop
def knowledge_ingest_daily(self):
    """
    Daily ingest of Tier-1/2 SEO RSS feeds → deterministic classify + score.
    No AI (cost-controlled). Stats logged; critical items surface via the
    dashboard banner / weekly digest (read-side).
    """
    logger.info("📰 Task: knowledge_ingest_daily starting")
    try:
        from app.services.knowledge_intel_service import ingest_all
        stats = ingest_all()
        # Draft policy candidates from any new high-importance items (AI-gated,
        # capped). Human approval still required before anything enforces.
        try:
            from app.services.policy_engine_service import generate_candidates
            stats["policy"] = generate_candidates()
        except Exception as pe:
            logger.warning("policy candidate gen failed: %s", pe)
        logger.info("📰 knowledge_ingest_daily done: %s", stats)
        return stats
    except Exception as exc:
        logger.error("❌ knowledge_ingest_daily failed: %s", exc, exc_info=True)
        return {"error": str(exc)}


