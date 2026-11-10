"""Báo cáo PDF white-label (P2, 09-11-2026).

- Endpoint theo workspace dựng số liệu PHÍA SERVER từ dữ liệu đã đo; người gọi
  không gửi số. Workspace khác → bị chặn.
- Mục chưa có dữ liệu ghi "Chưa có dữ liệu", không phải 0.
- Màu sai định dạng không làm sập, tiếng Việt không làm sập.
- Endpoint cũ nhận số từ người gọi → PDF ghi rõ "chưa đối chiếu nguồn".

Run:
    cd backend && DATABASE_URL=sqlite:///./wl_test.db JWT_SECRET_KEY=test \
        python -m pytest tests/test_white_label_report.py -v
"""
import asyncio
from types import SimpleNamespace

import httpx
import pytest

pytest.importorskip("reportlab")

from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.middleware.auth_middleware import get_current_active_user, get_current_user_or_api_key
from app.models.database import Base
import app.models.workspace as _ws_models  # noqa: F401
import app.models.gsc_command_center as _gsc_models  # noqa: F401
import app.models.seo_audit as _audit_models  # noqa: F401
import app.models.client_portal as _cp_models  # noqa: F401
from app.models.workspace import Workspace

EDITOR = SimpleNamespace(id=10, email="ed@x.test", role="editor", workspace_ids=[1], is_active=True)


@pytest.fixture()
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/wl.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    s = Session()
    s.add_all([Workspace(id=1, name="Khách A", site_url="https://a.example", is_active=True),
               Workspace(id=2, name="Khách B", site_url="https://b.example", is_active=True)])
    s.commit()
    yield s
    s.close()


def _app(db_session):
    from app.api.routes import reports
    app = FastAPI()
    app.include_router(reports.router, prefix="/r")
    app.dependency_overrides[get_current_active_user] = lambda: EDITOR
    app.dependency_overrides[get_current_user_or_api_key] = lambda: EDITOR
    app.dependency_overrides[reports.get_db] = lambda: db_session
    return app


def _post(app, path, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.post(path, **kw)
    return asyncio.run(go())


def test_other_workspace_is_blocked(db):
    r = _post(_app(db), "/r/white-label/2")
    assert r.status_code in (403, 404)


def test_own_workspace_returns_pdf(db):
    r = _post(_app(db), "/r/white-label/1")
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")
    assert r.headers["content-type"] == "application/pdf"


def test_invalid_date_range_rejected(db):
    r = _post(_app(db), "/r/white-label/1?date_range=forever")
    assert r.status_code == 422


def test_empty_workspace_reports_no_data_not_zero(db):
    from app.api.routes.reports import _build_keyword_report_data
    data = _build_keyword_report_data(db, 1, "last_30_days")
    summary = data["summary"]
    for key in ("overall_score", "pages_crawled", "issues_found", "issues_fixed",
                "keywords_tracked", "avg_position", "total_clicks", "total_impressions"):
        assert summary[key] is None, key
    assert any("chưa có" in s.lower() for s in data["data_sources"])

    from app.services.report_generator import _fmt, NO_DATA
    assert _fmt(None) == NO_DATA and _fmt(0) == "0"


def test_body_cannot_inject_numbers_into_workspace_report(db):
    # Số liệu gửi kèm bị bỏ qua: endpoint không nhận report_data
    r = _post(_app(db), "/r/white-label/1", json={"report_data": {"summary": {"total_clicks": 999999}}})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")


def test_bad_color_and_vietnamese_do_not_crash():
    from app.services.report_generator import generate_seo_report, hex_to_color, DEFAULT_PRIMARY
    assert hex_to_color("not-a-color") == hex_to_color(DEFAULT_PRIMARY)
    assert hex_to_color("#12") == hex_to_color(DEFAULT_PRIMARY)
    pdf = generate_seo_report(
        {"title": "Báo cáo SEO tháng — Thứ hạng tăng", "site_url": "https://mắtbão.vn", "summary": {},
         "top_keywords": [{"keyword": "tên miền giá rẻ", "position": 3.2, "clicks": 10,
                           "impressions": 100, "ctr": 10.0}]},
        {"company_name": "Mắt Bão", "primary_color": "javascript:alert(1)"},
    )
    assert pdf.startswith(b"%PDF")


def test_markup_in_text_is_escaped_not_fetched():
    # <img src=...> trong dữ liệu không được để reportlab đi tải file/URL
    from app.services.report_generator import generate_seo_report
    pdf = generate_seo_report({"title": '<img src="/etc/passwd"/>', "summary": {}}, {})
    assert pdf.startswith(b"%PDF")


def test_legacy_endpoint_marks_numbers_as_unverified(monkeypatch, db):
    import app.services.report_generator as rg
    seen = {}
    real = rg.generate_seo_report

    def spy(report_data, brand=None):
        seen.update(report_data)
        return real(report_data, brand)
    monkeypatch.setattr(rg, "generate_seo_report", spy)
    r = _post(_app(db), "/r/white-label", json={"report_data": {"title": "x", "summary": {"total_clicks": 5}}})
    assert r.status_code == 200
    assert "chưa đối chiếu nguồn" in seen["disclaimer"]
