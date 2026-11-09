"""Audit group C (C08, C10, C13, C14, C15, C16, C39, C36/C40): bounds on paid
API fan-out, request rate, login cost/timing, parser cost and crawl budgets."""
import asyncio
import inspect
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, Request


# ── C10: default limits actually apply ────────────────────────────────

def test_default_rate_limit_applies_to_undecorated_routes(monkeypatch):
    import app.config as config
    import app.core.rate_limiter as rl
    from slowapi.middleware import SlowAPIMiddleware

    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(
        RATE_LIMIT_DEFAULT="2/minute", RATE_LIMIT_STORAGE_URI="", REDIS_URL=""))
    limiter = rl._build_limiter()
    app = FastAPI()
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)

    @app.get("/paid")
    async def paid(request: Request):
        return {"ok": True}

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return [(await c.get("/paid", headers={"x-forwarded-for": "1.2.3.4"})).status_code for _ in range(3)]
    assert asyncio.run(go()) == [200, 200, 429]


def test_main_installs_slowapi_middleware():
    src = open("app/main.py", encoding="utf-8").read()
    assert "app.add_middleware(SlowAPIMiddleware)" in src


def test_anonymous_key_uses_forwarded_client_ip_not_proxy():
    from app.core.rate_limiter import _key_by_user_or_ip
    req = SimpleNamespace(headers={"x-forwarded-for": "9.9.9.9, 5.5.5.5"}, client=SimpleNamespace(host="10.0.0.2"))
    assert _key_by_user_or_ip(req) == "ip:5.5.5.5"


# ── C08: image fan-out bounded ────────────────────────────────────────

def test_enhance_images_headings_are_capped():
    from app.api.routes.content_ai import EnhanceImagesRequest, MAX_IMAGES_PER_REQUEST
    req = EnhanceImagesRequest(headings=[f"h{i}" for i in range(500)], img_prompts_map={str(i): "p" for i in range(5000)})
    assert len(req.headings) == MAX_IMAGES_PER_REQUEST
    assert len(req.img_prompts_map) <= 200


# ── C13 / C36 / C40: login cost and timing ────────────────────────────

def test_password_check_costs_the_same_for_unknown_accounts():
    from app.services.auth_service import AuthService
    real = AuthService.get_password_hash("correct horse")
    t = time.perf_counter(); AuthService.verify_password_or_dummy("guess", real); known = time.perf_counter() - t
    t = time.perf_counter(); assert AuthService.verify_password_or_dummy("guess", None) is False; unknown = time.perf_counter() - t
    assert unknown > known * 0.3, (known, unknown)


def test_client_login_is_throttled(monkeypatch):
    from app.api.routes import client_portal
    from app.services import auth_service

    async def fake_auth(email, password, db):
        return {"error": "Invalid credentials"}
    monkeypatch.setattr(client_portal.ClientWorkspaceService, "authenticate_client", staticmethod(fake_auth))
    store = {}
    monkeypatch.setattr(auth_service, "check_login_rate_limit", lambda k: store.get(k, 0) >= 3)
    monkeypatch.setattr(auth_service, "record_failed_login", lambda k: store.__setitem__(k, store.get(k, 0) + 1))
    app = FastAPI()
    app.include_router(client_portal.public_router)
    app.dependency_overrides[client_portal.get_db] = lambda: None

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return [(await c.post("/clients/login", json={"email": "v@x.test", "password": "p"},
                                  headers={"x-forwarded-for": "7.7.7.7"})).status_code for _ in range(5)]
    assert asyncio.run(go()) == [401, 401, 401, 429, 429]


# ── C14: linear link parser + capped page read ────────────────────────

def test_link_finder_is_linear_on_unclosed_anchors():
    from app.services.link_spider import _find_link_in_html
    t = time.perf_counter()
    _find_link_in_html('<a href="x">' * 60000, "https://t.example")
    assert time.perf_counter() - t < 3


def test_link_finder_basics():
    from app.services.link_spider import _find_link_in_html
    r = _find_link_in_html('<a href="https://t.example/p" rel="nofollow">Hi <b>x</b></a>', "https://t.example/p")
    assert r["found"] and r["anchor"] == "Hi x" and r["rel"] == "nofollow"
    assert _find_link_in_html('<a href="/">INTERNAL</a>', "")["found"] is False


class _Big(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        chunk = b"<p>" + b"x" * 65536 + b"</p>"
        try:
            for _ in range(200):  # ~13 MB
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *a):
        pass


@pytest.fixture()
def big_page():
    srv = HTTPServer(("127.0.0.1", 0), _Big)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


def test_backlink_page_read_is_capped(big_page):
    from app.services.link_spider import MAX_SOURCE_PAGE_BYTES, _read_capped_text

    async def go():
        async with httpx.AsyncClient() as c:
            return await _read_capped_text(c, big_page)
    assert len(asyncio.run(go()).encode()) <= MAX_SOURCE_PAGE_BYTES


def test_audit_crawler_streams_with_cap_and_parses_off_loop():
    from app.services import seo_audit_crawler
    src = inspect.getsource(seo_audit_crawler.SEOAuditCrawler._audit_page) if hasattr(seo_audit_crawler, "SEOAuditCrawler") else open(seo_audit_crawler.__file__, encoding="utf-8").read()
    assert 'client.stream("GET", url' in src
    assert "MAX_PAGE_BYTES" in src and "asyncio.to_thread(_parse_and_check)" in src


# ── C15: tracked keyword budget ───────────────────────────────────────

def test_tracked_keyword_limit(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    import app.config as config
    from app.models.database import Base
    from app.models.workspace import Workspace
    from app.models.rank_tracker import TrackedKeyword, RankCheckSchedule
    from app.services.rank_tracker_service import add_keywords

    engine = create_engine(f"sqlite:///{tmp_path}/k.db")
    from app.models.account import Account, Plan
    # như DB thật: hạn mức từ khoá theo gói (SaaS Phase 4) đọc bảng accounts/plans
    Base.metadata.create_all(engine, tables=[Plan.__table__, Account.__table__, Workspace.__table__,
                                             TrackedKeyword.__table__, RankCheckSchedule.__table__])
    db = sessionmaker(bind=engine)()
    db.add(Workspace(id=1, name="A", site_url="https://a.example", is_active=True)); db.commit()
    real = config.get_settings()
    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(**{**real.__dict__, "MAX_TRACKED_KEYWORDS_PER_WORKSPACE": 3}))
    res = add_keywords(db, 1, [f"kw{i}" for i in range(5)])
    assert res["new"] == 3 and res["over_limit"] == 2
    assert db.query(TrackedKeyword).filter(TrackedKeyword.is_active == True).count() == 3  # noqa: E712


# ── C39: scheduled crawl budget ───────────────────────────────────────

def test_scheduled_crawl_limit_is_clamped(monkeypatch):
    import app.config as config
    from app.services.audit_scheduler import _bounded_crawl_limit
    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(MAX_SCHEDULED_CRAWL_PAGES=5000))
    assert _bounded_crawl_limit(25000) == 5000
    assert _bounded_crawl_limit(200) == 200


def test_scheduler_runs_one_schedule_per_workspace_per_tick():
    from app.services.audit_scheduler import AuditSchedulerService
    src = inspect.getsource(AuditSchedulerService._run_due_schedules)
    assert "seen_ws" in src and "for schedule in picked" in src
