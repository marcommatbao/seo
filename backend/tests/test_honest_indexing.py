"""15/10/2026 — các tính năng "index" chỉ báo thành công khi việc thật sự đã xảy ra."""
import asyncio
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.account import DEFAULT_PLANS, Account, Plan
from app.models.database import Base

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import app.main  # noqa: F401
    import app.core.credentials as credentials
    import app.models.database as database
    from app.models.workspace import Workspace
    engine = create_engine(f"sqlite:///{tmp_path}/h.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    credentials._cache.clear()
    s = Session()
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.commit()
    s.add_all([Account(id=1, name="MB", slug="mb", status="active", plan_code="internal", allow_env_fallback=True),
               Account(id=2, name="K", slug="k", status="active", plan_code="starter")])
    s.add_all([Workspace(id=10, account_id=1, name="mb", site_url="https://mb.example"),
               Workspace(id=20, account_id=2, name="k", site_url="https://khach.example")])
    s.commit()
    yield SimpleNamespace(db=s)
    s.close()
    credentials._cache.clear()


def _submissions(db):
    from app.models.gsc_command_center import IndexSubmission
    return db.query(IndexSubmission).all()


def test_gsc_submit_refuses_when_no_direct_channel(env):
    """Khách (không được dùng service account Mắt Bão) → 409, KHÔNG ghi 'submitted'."""
    from app.services.gsc_command_center_service import GSCIndexingService
    for call in (lambda: GSCIndexingService.submit_url(20, "https://khach.example/a", env.db),
                 lambda: GSCIndexingService.bulk_submit(20, ["https://khach.example/a"], env.db)):
        with pytest.raises(HTTPException) as e:
            asyncio.run(call())
        assert e.value.status_code == 409 and e.value.detail["code"] == "INDEXING_NOT_AVAILABLE"
    assert _submissions(env.db) == []


def test_gsc_submit_calls_google_and_reports_truth(env, monkeypatch):
    from app.services.gsc_command_center_service import GSCIndexingService
    from app.services.index_manager import _manager
    sent = []

    async def fake_publish(url):
        sent.append(url)
        return url.endswith("/ok")

    async def no_sleep(*a, **k):
        return None
    monkeypatch.setattr(_manager, "has_service_account", lambda: True)
    monkeypatch.setattr(_manager, "_submit_google_indexing_api", fake_publish)
    monkeypatch.setattr(asyncio, "sleep", no_sleep)
    assert asyncio.run(GSCIndexingService.submit_url(10, "https://mb.example/ok", env.db))["status"] == "submitted"
    assert asyncio.run(GSCIndexingService.submit_url(10, "https://mb.example/bad", env.db))["status"] == "failed"
    with pytest.raises(HTTPException) as e:          # URL của người khác: không gửi lên Google
        asyncio.run(GSCIndexingService.submit_url(10, "https://nguoi-khac.example/x", env.db))
    assert e.value.status_code == 400
    r = asyncio.run(GSCIndexingService.bulk_submit(
        10, ["https://mb.example/ok", "https://mb.example/bad", "https://nguoi-khac.example/y"], env.db))
    assert r["success"] == ["https://mb.example/ok"] and r["failed"] == ["https://mb.example/bad"]
    assert r["skipped_other_domain"] == 1
    assert "https://nguoi-khac.example/x" not in sent and "https://nguoi-khac.example/y" not in sent
    statuses = sorted(x.status for x in _submissions(env.db))
    assert statuses == ["failed", "failed", "submitted", "submitted"]


def test_gsc_sitemap_submit_is_honest(env):
    from app.services.gsc_command_center_service import GSCIndexingService
    with pytest.raises(HTTPException) as e:
        asyncio.run(GSCIndexingService.submit_sitemap(10, "https://mb.example/sitemap.xml", env.db))
    assert e.value.status_code == 409
    assert _submissions(env.db) == []


def test_accelerate_reports_only_real_actions(env, monkeypatch):
    from app.schemas.index_mgr import IndexAccelerateRequest
    from app.services.index_manager import _manager
    monkeypatch.setattr(_manager, "has_service_account", lambda: False)
    req = IndexAccelerateRequest(urls=["https://mb.example/a"], use_google_api=True)
    resp = asyncio.run(_manager.accelerate_index(req))
    r = resp.results[0]
    assert r.success_probability is None and r.estimated_days_to_index is None
    assert resp.avg_success_probability is None
    text = " ".join(r.actions_taken + resp.action_plan + resp.summary)
    for fake in ("IndexNow", "Pinterest", "Reddit", "Web 2.0", "AUTO-RETRY", "Tier-2"):
        assert fake not in text, fake
    assert not any(a.startswith("✅") for a in r.actions_taken)   # không có gì thật sự chạy


def test_link_building_check_index_real_or_honest(env, monkeypatch):
    from app.api.routes import link_building
    from app.models.link_building import Backlink
    from app.services import social_backlink_service as sbs
    from app.services.dataforseo_service import dataforseo_service
    env.db.add_all([Backlink(workspace_id=20, target_domain="khach.example", target_url="https://khach.example/",
                             source_url=f"https://ben-ngoai.example/{i}", source_domain="ben-ngoai.example")
                    for i in range(3)])
    env.db.commit()
    monkeypatch.setattr(type(dataforseo_service), "_configured", property(lambda self: False), raising=False)
    r = asyncio.run(link_building.check_backlinks_indexing_status(workspace_id=20, db=env.db))
    assert r["success"] is False and r["checked"] == 0
    assert all(b.is_indexed in (None, False) and b.index_checked_at is None for b in env.db.query(Backlink).all())

    monkeypatch.setattr(type(dataforseo_service), "_configured", property(lambda self: True), raising=False)

    async def fake_serp(urls):
        return {"https://ben-ngoai.example/0": True, "https://ben-ngoai.example/1": False}   # /2: tra lỗi
    monkeypatch.setattr(sbs.SocialBacklinkService, "serp_index_check", staticmethod(fake_serp))
    r = asyncio.run(link_building.check_backlinks_indexing_status(workspace_id=20, db=env.db))
    assert r["success"] is True and r["checked"] == 2 and r["indexed"] == 1 and r["failed_checks"] == 1
    env.db.expire_all()
    by_url = {b.source_url: b for b in env.db.query(Backlink).all()}
    assert by_url["https://ben-ngoai.example/0"].is_indexed is True
    assert by_url["https://ben-ngoai.example/2"].index_checked_at is None     # tra lỗi → giữ nguyên


def test_frontend_has_no_fake_success_for_indexing():
    doctor = (ROOT / "frontend/src/components/social-backlinks/IndexDoctorTab.tsx").read_text(encoding="utf-8")
    assert "Đã gửi yêu cầu Ping URL tới Google" not in doctor
    gsc = (ROOT / "frontend/src/app/gsc-command/page.tsx").read_text(encoding="utf-8")
    assert "successfully" not in gsc.split("const handleSubmitUrl")[1].split("const getStatusBadge")[0]
    guide = (ROOT / "frontend/src/app/guide/page.tsx").read_text(encoding="utf-8")
    assert not re.search(r"ping Google, submit sitemap, gửi Indexing API", guide)
    assert "Auto-submit lên 20+" not in guide
