"""SaaS Phase 5 — job nền theo khách: chỉ khách đang hoạt động, chạy bằng khoá của khách,
trần chi phí Mắt Bão không chặn khách, log mang account, hạn mức trang quét theo gói."""
import asyncio
import logging
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.account import DEFAULT_PLANS, Account, Plan
from app.models.database import Base


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import app.main  # noqa: F401  nạp đủ model
    import app.models.database as database
    import app.core.credentials as credentials
    engine = create_engine(f"sqlite:///{tmp_path}/j.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    for mod in ("app.services.publish_scheduler", "app.services.rank_scheduler",
                "app.services.audit_scheduler", "app.services.index_scheduler"):
        m = __import__(mod, fromlist=["SessionLocal"])
        monkeypatch.setattr(m, "SessionLocal", Session)
    credentials._cache.clear()

    from app.models.workspace import Workspace
    s = Session()
    now = datetime.utcnow()
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.add_all([
        Account(id=1, name="MB", slug="mb", status="active", plan_code="internal", allow_env_fallback=True),
        Account(id=2, name="Dùng thử", slug="trial", status="trial", plan_code="starter",
                trial_ends_at=now + timedelta(days=5)),
        Account(id=3, name="Hết hạn", slug="expired", status="trial", plan_code="starter",
                trial_ends_at=now - timedelta(days=1)),
        Account(id=4, name="Ngưng", slug="susp", status="suspended", plan_code="starter"),
    ])
    s.add_all([
        Workspace(id=10, account_id=1, name="mb", site_url="https://mb.example"),
        Workspace(id=11, account_id=None, name="cu", site_url="https://cu.example"),   # NULL = nội bộ
        Workspace(id=20, account_id=2, name="trial", site_url="https://trial.example"),
        Workspace(id=30, account_id=3, name="expired", site_url="https://expired.example"),
        Workspace(id=40, account_id=4, name="susp", site_url="https://susp.example"),
    ])
    s.commit()
    yield SimpleNamespace(db=s, Session=Session)
    s.close()
    credentials._cache.clear()


def test_active_workspaces_and_lazy_expiry(env):
    from app.services.tenant_jobs import active_workspace_ids, iter_active_workspaces
    assert active_workspace_ids(env.db) == {10, 11, 20}
    env.db.expire_all()
    assert env.db.get(Account, 3).status == "suspended"           # hết hạn → chuyển ngay ở lượt job
    assert active_workspace_ids(env.db, [20, 30, 40]) == {20}
    assert [w.id for w in iter_active_workspaces(env.db)] == [10, 11, 20]


def test_active_workspaces_fail_closed_on_db_error(env):
    from app.services.tenant_jobs import active_workspace_ids

    class Broken:
        def query(self, *a, **k):
            raise RuntimeError("db down")

        def rollback(self):
            pass
    assert active_workspace_ids(Broken()) == set()


def test_workspace_job_sets_owner_context_and_keys(env, monkeypatch):
    from app.config import get_settings
    from app.core.credentials import current_account_id
    from app.services.tenant_jobs import workspace_job
    monkeypatch.setattr(get_settings(), "SERPAPI_KEY", "khoa-mat-bao", raising=False)  # tự trả lại sau test
    with workspace_job(20, "t"):
        assert current_account_id() == 2
        assert get_settings().SERPAPI_KEY is None          # khách chưa nhập khoá → KHÔNG dùng khoá Mắt Bão
    with workspace_job(10, "t"):
        assert current_account_id() == 1
        assert get_settings().SERPAPI_KEY == "khoa-mat-bao"  # nội bộ được dùng khoá env
    with workspace_job(None, "t"):
        assert current_account_id() is None
    assert current_account_id() is None


def test_publish_scheduler_skips_inactive_and_scopes(env, monkeypatch):
    from app.models.article import Article
    from app.models.workspace import Workspace
    import app.api.routes.articles as articles
    from app.core.credentials import current_account_id
    from app.services import publish_scheduler
    for workspace_id in (10, 20, 40):
        env.db.get(Workspace, workspace_id).publishing_enabled = True
    past = datetime.utcnow() - timedelta(minutes=5)
    for aid, ws in (("a-mb", 10), ("a-trial", 20), ("a-susp", 40)):
        env.db.add(Article(id=aid, workspace_id=ws, title=aid, status="scheduled", scheduled_at=past))
    env.db.commit()
    calls = []

    async def fake_publish(article_id, workspace_id, **kw):
        calls.append((article_id, workspace_id, current_account_id()))
    monkeypatch.setattr(articles, "_direct_publish", fake_publish)
    asyncio.run(publish_scheduler._run_due_publishes())
    assert sorted(calls) == [("a-mb", 10, 1), ("a-trial", 20, 2)]
    env.db.expire_all()
    assert env.db.get(Article, "a-susp").status == "scheduled"     # giữ nguyên, mở lại gói thì đăng tiếp


def test_publish_scheduler_holds_active_workspace_without_opt_in(env, monkeypatch):
    from app.models.article import Article
    from app.models.workspace import Workspace
    import app.api.routes.articles as articles
    from app.services import publish_scheduler
    from app.services.publication_permission import HOLD_REASON
    from app.services.tenant_jobs import active_workspace_ids

    assert 20 in active_workspace_ids(env.db)
    assert env.db.get(Workspace, 20).publishing_enabled is False
    past = datetime.utcnow() - timedelta(minutes=5)
    env.db.add(Article(id="a-held", workspace_id=20, title="held",
                       status="scheduled", scheduled_at=past))
    env.db.commit()
    calls = []

    async def fake_publish(*args, **kwargs):
        calls.append((args, kwargs))

    monkeypatch.setattr(articles, "_direct_publish", fake_publish)
    asyncio.run(publish_scheduler._run_due_publishes())
    env.db.expire_all()
    held = env.db.get(Article, "a-held")
    assert held.status == "scheduled"
    assert held.scheduled_at == past
    assert held.error_message == HOLD_REASON
    assert calls == []


def test_rank_job_platform_cap_does_not_starve_tenants(env, monkeypatch):
    from app.config import get_settings
    from app.core.credentials import current_account_id
    from app.models.rank_tracker import RankCheckSchedule
    from app.services import rank_scheduler
    for ws, site in ((10, "mb.example"), (11, "cu.example"), (20, "trial.example"), (40, "susp.example")):
        env.db.add(RankCheckSchedule(workspace_id=ws, site=site, is_active=True))
    env.db.commit()
    monkeypatch.setattr(get_settings(), "RANK_DAILY_KEYWORD_CAP", 5, raising=False)
    calls = []

    async def fake_check(workspace_id, site, frequency, db, max_keywords=None):
        calls.append((workspace_id, current_account_id(), max_keywords))
        return {"checked": 5}
    monkeypatch.setattr(rank_scheduler, "run_rank_check_for_site", fake_check)
    asyncio.run(rank_scheduler._daily_check_job())
    by_ws = {c[0]: c for c in calls}
    assert 40 not in by_ws                                   # khách tạm ngưng: bỏ qua
    assert by_ws[20] == (20, 2, None)                        # khách: khoá của khách, không trần Mắt Bão
    internal = [w for w in (10, 11) if w in by_ws]
    assert len(internal) == 1                                # trần 5 từ khoá chỉ đủ cho 1 website nội bộ


def test_celery_keyword_alert_skips_inactive(env, monkeypatch):
    import app.tasks as tasks
    import app.services.keyword_monitor as km
    from app.core.credentials import current_account_id
    from app.models.rank_tracker import TrackedKeyword
    for ws in (10, 20, 30, 40):
        env.db.add(TrackedKeyword(workspace_id=ws, keyword=f"k{ws}", site=f"s{ws}", is_active=True))
    env.db.commit()
    seen = []

    async def fake_check(ws_id):
        seen.append((ws_id, current_account_id()))
        return []
    monkeypatch.setattr(km, "run_keyword_alert_check", fake_check)
    _call_task(tasks.daily_keyword_alert_check)
    assert sorted(seen) == [(10, 1), (20, 2)]


def _call_task(task):
    """Task Celery (bind=True) → .run() đã gắn self; bản không Celery → hàm thường nhận self."""
    return task.run() if hasattr(task, "run") else task(None)


def test_log_lines_carry_account(env):
    from app.core.credentials import tenant_scope
    from app.core.log_filter import install_global_masking
    install_global_masking()
    rec = logging.getLogRecordFactory()("x", logging.INFO, __file__, 1, "quét %s", ("a",), None)
    assert rec.account == "-" and rec.getMessage() == "quét a"
    with tenant_scope(account_id=2):
        rec = logging.getLogRecordFactory()("x", logging.INFO, __file__, 1, "quét %s", ("a",), None)
    assert rec.account == 2 and rec.getMessage() == "[account=2] quét a"


def test_missing_config_logged_as_info_not_error(env, caplog):
    from app.core.gemini import GeminiNotConfigured
    from app.services.tenant_jobs import is_missing_config, log_job_error
    log = logging.getLogger("t.jobs")
    assert is_missing_config(GeminiNotConfigured("x"))
    assert is_missing_config(ValueError("DataForSEO credentials chưa cấu hình"))
    assert not is_missing_config(RuntimeError("timeout"))
    missing = ValueError("DataForSEO credentials chưa cấu hình")
    with caplog.at_level(logging.INFO, logger="t.jobs"):
        log_job_error(log, "job", 20, missing)                 # khách chưa nhập khoá → INFO
        log_job_error(log, "job", 20, RuntimeError("timeout"))  # sự cố thật → ERROR
        log_job_error(log, "job", 10, missing)                 # website NỘI BỘ thiếu khoá → vẫn ERROR
    levels = [r.levelno for r in caplog.records if r.name == "t.jobs"]
    assert levels == [logging.INFO, logging.ERROR, logging.ERROR]


def test_crawl_pages_capped_by_plan(env):
    from app.services.plan_limits import check_crawl_pages, crawl_page_cap
    assert crawl_page_cap(env.db, 10) is None                      # nội bộ: không giới hạn
    assert crawl_page_cap(env.db, 20) == 500                       # starter
    check_crawl_pages(env.db, 20, 500)
    with pytest.raises(HTTPException) as e:
        check_crawl_pages(env.db, 20, 501)
    assert e.value.status_code == 402 and e.value.detail["code"] == "PLAN_LIMIT_REACHED"


def test_index_auto_submit_only_platform_websites(env, monkeypatch):
    from app.models.index_status import UrlIndexStatus
    from app.services import index_scheduler
    from app.services.index_manager import _manager
    for ws in (10, 20):
        env.db.add(UrlIndexStatus(workspace_id=ws, url=f"https://x{ws}.example/a", status="not_indexed"))
    env.db.commit()
    submitted = []

    async def fake_submit(url):
        submitted.append(url)
        return True

    async def no_sleep(*a, **k):
        return None
    monkeypatch.setattr(_manager, "has_service_account", lambda: True)
    monkeypatch.setattr(_manager, "_submit_google_indexing_api", fake_submit)
    monkeypatch.setattr(index_scheduler.asyncio, "sleep", no_sleep)
    asyncio.run(index_scheduler.job_daily_auto_submit())
    assert submitted == ["https://x10.example/a"]                  # SA Mắt Bão không nộp URL của khách


def test_workspace_without_account_row_runs_as_before(env):
    """Dữ liệu trước bootstrap (account chưa có dòng) chạy như cũ; khách SaaS luôn có dòng account."""
    from app.models.workspace import Workspace
    from app.services.tenant_jobs import active_workspace_ids
    env.db.add(Workspace(id=99, account_id=999, name="legacy", site_url="https://legacy.example"))
    env.db.commit()
    assert 99 in active_workspace_ids(env.db)



def test_run_async_keeps_tenant_context_inside_running_loop(env):
    """Đường đăng bài dự phòng chạy trong event loop của API → _run_async đẩy sang luồng khác;
    ngữ cảnh khách phải đi theo, không thì bài của khách đăng bằng khoá Mắt Bão."""
    import app.tasks as tasks
    from app.core.credentials import current_account_id, tenant_scope

    async def probe():
        return current_account_id()

    async def outer():
        with tenant_scope(account_id=2):
            return tasks._run_async(probe())
    assert asyncio.run(outer()) == 2


def test_index_rescan_one_website_error_does_not_stop_others(env, monkeypatch):
    from app.models.index_status import UrlIndexStatus
    from app.services import index_scheduler
    from app.services.index_manager import _manager
    old = datetime.utcnow() - timedelta(days=10)
    for ws in (10, 20):
        env.db.add(UrlIndexStatus(workspace_id=ws, url=f"https://x{ws}.example/a", status="pending", checked_at=old))
    env.db.commit()
    seen = []

    async def fake_check(url, site_url, workspace_id=None):
        seen.append(workspace_id)
        return {"status": "indexed", "check_method": "gsc_api"}

    async def no_sleep(*a, **k):
        return None
    import app.core.credentials as credentials
    real_scope = credentials.tenant_scope
    from contextlib import contextmanager

    @contextmanager
    def flaky_scope(account_id=None, workspace_id=None):
        if workspace_id == 10:
            raise HTTPException(503, "db blip")        # website đầu lỗi tra chủ sở hữu
        with real_scope(account_id=account_id, workspace_id=workspace_id):
            yield
    monkeypatch.setattr(credentials, "tenant_scope", flaky_scope)
    monkeypatch.setattr(_manager, "check_single_url_hybrid", fake_check)
    monkeypatch.setattr(index_scheduler.asyncio, "sleep", no_sleep)
    asyncio.run(index_scheduler.job_weekly_rescan())
    assert seen == [20]                                  # website sau vẫn chạy, đúng workspace_id


def test_publish_queue_task_skips_suspended_before_dispatch(env, monkeypatch):
    import app.tasks as tasks
    from app.models.article import Article
    past = datetime.utcnow() - timedelta(minutes=5)
    for aid, ws in (("q-mb", 10), ("q-susp", 40)):
        env.db.add(Article(id=aid, workspace_id=ws, title=aid, status="scheduled", scheduled_at=past))
    env.db.commit()
    dispatched = []
    target = getattr(tasks.publish_scheduled_article, "__wrapped__", None)
    if target is not None:
        monkeypatch.setattr(tasks.publish_scheduled_article, "__wrapped__",
                            lambda self, aid: dispatched.append(aid))
    else:
        monkeypatch.setattr(tasks, "publish_scheduled_article", lambda self, aid: dispatched.append(aid))
    _call_task(tasks.process_publish_queue)
    assert dispatched == ["q-mb"]
