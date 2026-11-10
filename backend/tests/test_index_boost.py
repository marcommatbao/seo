"""Ép index trang trên website của chính khách — chỉ kênh chính thống, có nhóm đối chứng."""
import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.account import DEFAULT_PLANS, Account, Plan
from app.models.database import Base


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import app.main  # noqa: F401
    import app.core.credentials as credentials
    import app.models.database as database
    from app.models.workspace import Workspace
    engine = create_engine(f"sqlite:///{tmp_path}/b.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    credentials._cache.clear()
    s = Session()
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.commit()
    s.add(Account(id=2, name="K", slug="k", status="active", plan_code="starter"))
    s.add(Workspace(id=20, account_id=2, name="k", site_url="https://khach.example", platform_type="wordpress"))
    s.commit()
    yield SimpleNamespace(db=s, ws=s.get(Workspace, 20))
    s.close()
    credentials._cache.clear()


def _mock_http(monkeypatch, handler):
    from app.services import index_boost as svc
    monkeypatch.setattr(svc, "_http", lambda timeout=20: httpx.AsyncClient(transport=httpx.MockTransport(handler)))


def test_only_own_domain_urls(env):
    from app.services.index_boost import own_urls
    got = own_urls(env.ws, ["https://khach.example/a", "https://khach.example/a", "https://khac.example/b",
                            "https://blog.khach.example/c", "ftp://khach.example/d", ""])
    assert got == ["https://khach.example/a", "https://blog.khach.example/c"]


def test_verify_key_must_match_and_be_on_same_host(env, monkeypatch):
    from app.services import index_boost as svc
    cfg = svc.get_config(env.db, env.ws)
    _mock_http(monkeypatch, lambda req: httpx.Response(200, text=cfg.indexnow_key + "\n"))
    assert asyncio.run(svc.verify_key(env.db, env.ws, cfg)) is True and cfg.key_verified_at
    _mock_http(monkeypatch, lambda req: httpx.Response(200, text="khoa-khac"))
    assert asyncio.run(svc.verify_key(env.db, env.ws, cfg)) is False and cfg.key_verified_at is None
    cfg.key_location = "https://nguoi-khac.example/key.txt"          # khoá phải nằm trên chính website
    assert asyncio.run(svc.verify_key(env.db, env.ws, cfg)) is False
    assert "chính tên miền" in cfg.key_last_error


def test_indexnow_submit_sends_real_protocol(env, monkeypatch):
    from app.services import index_boost as svc
    cfg = svc.get_config(env.db, env.ws)
    seen = {}

    def handler(req):
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx.Response(202)
    _mock_http(monkeypatch, handler)
    ok, detail = asyncio.run(svc.indexnow_submit(env.ws, cfg, ["https://khach.example/a"]))
    assert ok and "202" in detail
    assert seen["url"] == svc.INDEXNOW_ENDPOINT
    assert seen["body"]["host"] == "khach.example" and seen["body"]["key"] == cfg.indexnow_key
    assert seen["body"]["urlList"] == ["https://khach.example/a"]
    _mock_http(monkeypatch, lambda req: httpx.Response(403))
    assert asyncio.run(svc.indexnow_submit(env.ws, cfg, ["https://khach.example/a"]))[0] is False


def test_run_records_only_real_actions_and_keeps_control_untouched(env, monkeypatch):
    from app.models.index_boost import IndexBoostItem
    from app.services import index_boost as svc
    calls = {"indexnow": [], "hub": []}

    async def fake_indexnow(ws, cfg, urls):
        calls["indexnow"].append(list(urls))
        return True, "IndexNow HTTP 202"

    async def fake_hub(db, ws, cfg, urls):
        calls["hub"].append(list(urls))
        return False, "website chưa nối WordPress (tài khoản ứng dụng)"
    monkeypatch.setattr(svc, "indexnow_submit", fake_indexnow)
    monkeypatch.setattr(svc, "publish_wp_hub", fake_hub)
    _mock_http(monkeypatch, lambda req: httpx.Response(200, text="<html><body>ok</body></html>", request=req))
    env.ws.wp_username, env.ws.wp_app_password = "u", "p"     # WordPress trên CHÍNH tên miền website
    env.db.commit()
    urls = [f"https://khach.example/bai-{i}" for i in range(40)] + ["https://khac.example/x"]

    r = asyncio.run(svc.start_run(env.db, env.ws, urls))          # khoá CHƯA xác minh
    assert r["accepted"] == 40 and r["control"] > 0 and r["boost"] + r["control"] == 40
    assert calls["indexnow"] == []                                # chưa xác minh khoá → không gửi
    items = env.db.query(IndexBoostItem).all()
    control = [i for i in items if i.cohort == "control"]
    assert all(all(a["action"] == "preflight" for a in i.actions) for i in control)  # nhóm đối chứng: không tác động
    boost = [i for i in items if i.cohort == "boost"]
    assert all(any(a["action"] != "preflight" and a["ok"] is False for a in i.actions) for i in boost)
    assert set(calls["hub"][0]) >= {i.url for i in boost} and not set(calls["hub"][0]) & {i.url for i in control}

    cfg = svc.get_config(env.db, env.ws)
    cfg.key_verified_at = svc._now()
    env.db.commit()
    r2 = asyncio.run(svc.start_run(env.db, env.ws, urls[:3]))      # < 5 URL: không chia đối chứng
    assert r2["control"] == 0 and calls["indexnow"][-1] == urls[:3]


def test_recheck_schedule_and_no_guessing(env, monkeypatch):
    from app.models.index_boost import IndexBoostItem
    from app.services import index_boost as svc

    async def noop(*a, **k):
        return False, "x"
    monkeypatch.setattr(svc, "indexnow_submit", noop)
    monkeypatch.setattr(svc, "publish_wp_hub", noop)
    _mock_http(monkeypatch, lambda req: httpx.Response(200, text="<html><body>ok</body></html>", request=req))
    asyncio.run(svc.start_run(env.db, env.ws, ["https://khach.example/a", "https://khach.example/b"]))
    answers = {"https://khach.example/a": ("indexed", "gsc_url_inspection", ""),
               "https://khach.example/b": ("unknown", "none", "chưa kết nối")}

    async def fake_check(ws, url):
        return answers[url]
    monkeypatch.setattr(svc, "_check_one", fake_check)
    assert asyncio.run(svc.recheck_due(env.db, env.ws)) == 0      # chưa tới ngày 2
    for it in env.db.query(IndexBoostItem).all():
        it.next_check_at = svc._now() - timedelta(minutes=1)
    env.db.commit()
    assert asyncio.run(svc.recheck_due(env.db, env.ws)) == 2
    a = env.db.query(IndexBoostItem).filter(IndexBoostItem.url == "https://khach.example/a").one()
    b = env.db.query(IndexBoostItem).filter(IndexBoostItem.url == "https://khach.example/b").one()
    assert a.status == "indexed" and a.next_check_at is None and a.first_indexed_at
    assert b.status == "waiting" and b.checks[-1]["status"] == "unknown"   # không đoán "đã index"
    assert b.next_check_at == b.created_at + timedelta(days=svc.CHECK_OFFSETS_DAYS[1])
    rep = svc.report(env.db, 20)
    assert rep["groups"]["boost"]["checked"] == 2 and rep["groups"]["boost"]["indexed"] == 1
    assert rep["groups"]["control"]["index_rate"] is None          # chưa kiểm → không có số


def test_index_boost_routes_are_workspace_guarded():
    import inspect
    from app.api.routes import index_boost
    from app.middleware.auth_middleware import require_workspace_access
    for name in ("get_config", "verify_key", "key_file", "hub_html", "run", "recheck", "report"):
        sig = inspect.signature(getattr(index_boost, name))
        assert sig.parameters["workspace_id"].default.dependency is require_workspace_access, name


def test_check_without_any_method_is_unknown_not_indexed(env, monkeypatch):
    """Không có Search Console lẫn DataForSEO → 'unknown' (không bao giờ tự cho là đã index)."""
    from app.services import index_boost as svc
    from app.services.dataforseo_service import dataforseo_service
    from app.services.index_manager import _manager
    monkeypatch.setattr(_manager, "can_inspect", lambda ws_id=None: False)
    monkeypatch.setattr(type(dataforseo_service), "_configured", property(lambda self: False), raising=False)
    assert asyncio.run(svc._check_one(env.ws, "https://khach.example/a"))[0] == "unknown"

    async def gsc(url, prop, ws_id):
        return {"success": True, "status": "not_indexed", "coverage_state": "Discovered - currently not indexed"}
    monkeypatch.setattr(_manager, "can_inspect", lambda ws_id=None: True)
    monkeypatch.setattr(_manager, "inspect_url_via_gsc", gsc)
    status, method, detail = asyncio.run(svc._check_one(env.ws, "https://khach.example/a"))
    assert (status, method) == ("not_indexed", "gsc_url_inspection") and "Discovered" in detail


def test_url_on_site_is_strict():
    from app.utils.domain_match import url_on_site
    ok = ["https://site.com/a", "http://www.site.com/b", "https://blog.site.com/c", "https://SITE.com/d"]
    bad = ["https://evil.com\\@site.com/x", "https://user@site.com/x", "https://site.com.evil.com/x",
           "https://notsite.com/x", "ftp://site.com/x", "https://site.com /x", "javascript:alert(1)//site.com"]
    assert all(url_on_site("site.com", u) for u in ok)
    assert not any(url_on_site("site.com", u) for u in bad)
    assert not url_on_site("blog.site.com", "https://site.com/x")       # tên miền cha
    assert not url_on_site("shop.co.uk", "https://co.uk/x")


# ── Mọi loại website (không chỉ WordPress) ──────────────────────────────

def test_detect_platform_from_homepage(env, monkeypatch):
    from app.services import index_boost_setup as setup
    cases = {"nextjs": '<script src="/_next/static/x.js"></script>', "shopify": '<link href="//cdn.shopify.com/s/x.css">',
             "wordpress": '<link href="/wp-content/themes/a.css">', "static": "<html><body>hi</body></html>"}
    for want, body in cases.items():
        _mock_http(monkeypatch, lambda req, body=body: httpx.Response(200, text=body))
        assert asyncio.run(setup.detect_platform(env.ws)) == want


def test_guide_fills_real_key_and_feeds(env):
    from app.services import index_boost as svc, index_boost_setup as setup
    cfg = svc.get_config(env.db, env.ws)
    setup.ensure_token(env.db, cfg)
    g = setup.setup_guide(env.ws, cfg, "nextjs")
    assert g["robots_line"] == f"Sitemap: {g['feeds']['sitemap']}" and cfg.public_token in g["feeds"]["sitemap"]
    assert any(cfg.indexnow_key in (s.get("code") or "") for s in g["steps"]["key"])
    assert any(g["feeds"]["hub_json"] in (s.get("code") or "") for s in g["steps"]["hub"])
    shop = setup.setup_guide(env.ws, cfg, "shopify")
    assert any("Cloudflare" in s["title"] for s in shop["steps"]["key"])


def test_check_setup_reads_robots_and_hub(env, monkeypatch):
    from app.services import index_boost as svc, index_boost_setup as setup
    cfg = svc.get_config(env.db, env.ws)
    sm = setup.feed_urls(setup.ensure_token(env.db, cfg))["sitemap"]

    def handler(req):
        p = req.url.path
        if p == f"/{cfg.indexnow_key}.txt":
            return httpx.Response(200, text=cfg.indexnow_key)
        if p == "/robots.txt":
            return httpx.Response(200, text=f"User-agent: *\nDisallow:\nSitemap: {sm}\n")
        if p == "/bai-viet-moi":
            return httpx.Response(200, text=f'<main><section {setup.HUB_MARKER}="1"></section></main>')
        return httpx.Response(404)
    _mock_http(monkeypatch, handler)
    r = asyncio.run(setup.check_setup(env.db, env.ws, cfg, "https://khach.example/bai-viet-moi"))
    assert r["key"]["ok"] and r["sitemap"]["ok"] and r["hub"]["ok"]
    assert cfg.sitemap_verified_at and cfg.hub_verified_at
    _mock_http(monkeypatch, lambda req: httpx.Response(200, text="User-agent: *\nSitemap: https://khac.example/s.xml"))
    r = asyncio.run(setup.check_setup(env.db, env.ws, cfg, "https://nguoi-khac.example/bai-viet-moi"))
    assert not r["sitemap"]["ok"] and cfg.sitemap_verified_at is None
    assert not r["hub"]["ok"] and "chính tên miền" in r["hub"]["detail"]


def test_public_feeds_only_boost_cohort_and_respect_account_status(env, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.routes import index_boost_public
    from app.middleware.auth_middleware import get_db
    from app.services import index_boost as svc, index_boost_setup as setup

    async def noop(*a, **k):
        return False, "x"
    monkeypatch.setattr(svc, "indexnow_submit", noop)
    _mock_http(monkeypatch, lambda req: httpx.Response(200, text="<html><body>ok</body></html>", request=req))
    urls = [f"https://khach.example/bai-{i}" for i in range(20)]
    asyncio.run(svc.start_run(env.db, env.ws, urls))
    cfg = svc.get_config(env.db, env.ws)
    tok = setup.ensure_token(env.db, cfg)
    app = FastAPI()
    app.include_router(index_boost_public.router, prefix="/p")
    app.dependency_overrides[get_db] = lambda: env.db
    c = TestClient(app)
    from app.models.index_boost import IndexBoostItem
    control = {i.url for i in env.db.query(IndexBoostItem).filter(IndexBoostItem.cohort == "control")}
    sm = c.get(f"/p/{tok}/sitemap.xml")
    assert sm.status_code == 200 and "<urlset" in sm.text
    assert control and not any(u in sm.text for u in control)          # nhóm đối chứng KHÔNG lộ ra
    hub = c.get(f"/p/{tok}/hub.json").json()["urls"]
    assert hub and set(hub).isdisjoint(control)
    assert c.get(f"/p/{tok}/key.txt").text == cfg.indexnow_key
    assert c.get("/p/khong-co-ma-nay-1234567890/sitemap.xml").status_code == 404
    acc = env.db.get(Account, 2)
    acc.status = "suspended"
    env.db.commit()
    assert c.get(f"/p/{tok}/sitemap.xml").status_code == 404           # khách ngưng → tắt nguồn


def test_headless_wordpress_uses_public_feeds_not_wp_hub(env, monkeypatch):
    """matbao.in: WordPress ở image-wp.matbao.in (khác tên miền) → không đăng trang lên WordPress."""
    from app.services import index_boost as svc
    env.ws.wp_username, env.ws.wp_app_password = "u", "p"
    env.ws.wp_api_url = "https://image-wp.khach.example"
    env.db.commit()
    assert svc.wp_on_site(env.ws) is False
    called = []

    async def hub(*a, **k):
        called.append(1)
        return True, "x"

    async def noop(*a, **k):
        return False, "x"
    monkeypatch.setattr(svc, "publish_wp_hub", hub)
    monkeypatch.setattr(svc, "indexnow_submit", noop)
    r = asyncio.run(svc.start_run(env.db, env.ws, ["https://khach.example/a"]))
    assert called == [] and any(a["action"] == "genseo_sitemap" and a["ok"] is False for a in r["actions"])
