"""
Thêm đối thủ bằng URL đầy đủ phải vẫn chạy được.

Ô nhập ghi "Domain đối thủ" nhưng người dùng dán cả URL là chuyện rất tự nhiên.
Mã cũ ghép thẳng:

    rss_url     = f"https://{domain}/feed"
    sitemap_url = f"https://{domain}/sitemap.xml"

nên "https://www.pavietnam.vn/" thành "https://https://www.pavietnam.vn//feed".
Dòng vẫn LƯU THÀNH CÔNG và giao diện báo "✅ Đã thêm", nhưng lượt quét không bao
giờ tải được gì. Tệ hơn: /radar/detections lọc content_title IS NOT NULL nên
đối thủ vừa thêm không hiện ở đâu cả — người dùng kết luận "không lưu được".

Run:
    cd backend && python -m pytest tests/test_competitor_domain_normalize.py -v
"""

import asyncio
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture()
def env(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.models.database import Base
    from app.models.workspace import Workspace
    from app.models.competitive_intel import CompetitorWatch
    import app.services.competitive_intel_service as CI

    engine = create_engine(f"sqlite:///{tmp_path}/r.db")
    Base.metadata.create_all(bind=engine, tables=[Workspace.__table__, CompetitorWatch.__table__])
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(Workspace(id=1, name="MB", site_url="https://www.matbao.net"))
    db.commit()
    return {"Session": Session, "CI": CI, "CompetitorWatch": CompetitorWatch}


def _add(env, domain):
    return asyncio.run(env["CI"].CompetitorRadarService.add_competitor(
        1, domain, "", "", "", env["Session"]()))


class TestDomainNormalisation:
    @pytest.mark.parametrize("raw,expected", [
        # Đúng hai chuỗi người dùng đã nhập ngày 22-09-2026.
        ("https://www.pavietnam.vn/", "pavietnam.vn"),
        ("https://nhanhoa.com/", "nhanhoa.com"),
        # Các biến thể khác cũng phải về cùng một dạng.
        ("nhanhoa.com", "nhanhoa.com"),
        ("WWW.Nhanhoa.COM", "nhanhoa.com"),
        ("http://nhanhoa.com/tin-tuc/abc.html?x=1#y", "nhanhoa.com"),
        ("  https://nhanhoa.com:8443/  ", "nhanhoa.com"),
        ("nhanhoa.com.", "nhanhoa.com"),
    ])
    def test_it_extracts_the_bare_domain(self, env, raw, expected):
        assert env["CI"].normalize_competitor_domain(raw) == expected

    @pytest.mark.parametrize("junk", ["", "   ", "khong-co-cham", "https://", "/", "???"])
    def test_junk_is_rejected_not_guessed(self, env, junk):
        assert env["CI"].normalize_competitor_domain(junk) == ""

    def test_the_display_name_is_not_built_from_the_scheme(self, env):
        # Mã cũ: "https://www.pavietnam.vn/".split(".")[0] → "Https://www"
        assert env["CI"].competitor_display_name("pavietnam.vn") == "Pavietnam"


class TestAddCompetitorStoresSomethingUsable:
    def test_a_full_url_is_stored_as_a_bare_domain(self, env):
        res = _add(env, "https://www.pavietnam.vn/")
        assert res.get("domain") == "pavietnam.vn"
        row = env["Session"]().query(env["CompetitorWatch"]).first()
        assert row.competitor_domain == "pavietnam.vn"

    def test_the_feed_urls_are_not_double_prefixed(self, env):
        _add(env, "https://nhanhoa.com/")
        row = env["Session"]().query(env["CompetitorWatch"]).first()
        assert row.rss_url == "https://nhanhoa.com/feed"
        assert row.sitemap_url == "https://nhanhoa.com/sitemap.xml"
        assert "https://https://" not in row.rss_url
        assert "https://https://" not in row.sitemap_url

    def test_the_name_is_readable(self, env):
        _add(env, "https://www.pavietnam.vn/")
        assert env["Session"]().query(env["CompetitorWatch"]).first().competitor_name == "Pavietnam"

    def test_unparseable_input_is_refused_instead_of_saved_broken(self, env):
        res = _add(env, "khong phai ten mien")
        assert "error" in res
        assert env["Session"]().query(env["CompetitorWatch"]).count() == 0

    def test_the_same_site_in_two_shapes_is_not_added_twice(self, env):
        _add(env, "nhanhoa.com")
        res = _add(env, "https://www.nhanhoa.com/")
        assert res.get("status") == "already_monitoring"
        assert env["Session"]().query(env["CompetitorWatch"]).count() == 1

    def test_it_says_when_it_rewrote_what_you_typed(self, env):
        # Người dùng cần biết cái đã lưu khác cái họ gõ.
        assert _add(env, "https://www.pavietnam.vn/")["normalized_from"] == "https://www.pavietnam.vn/"
        assert _add(env, "nhanhoa.com")["normalized_from"] is None


class TestOldBrokenRowsHealOnNextScan:
    def test_a_row_saved_before_the_fix_is_repaired(self, env):
        db = env["Session"]()
        db.add(env["CompetitorWatch"](
            workspace_id=1,
            competitor_domain="https://www.pavietnam.vn/",
            competitor_name="Https://www",
            rss_url="https://https://www.pavietnam.vn//feed",
            sitemap_url="https://https://www.pavietnam.vn//sitemap.xml",
        ))
        db.commit()

        import app.services.competitive_intel_service as CI

        async def no_rss(url):
            return []

        async def no_sitemap(url):
            return []

        CI.CompetitorRadarService._fetch_rss = staticmethod(no_rss)
        CI.CompetitorRadarService._fetch_sitemap_urls = staticmethod(no_sitemap)

        res = asyncio.run(CI.CompetitorRadarService.scan_competitors(1, env["Session"]()))
        row = env["Session"]().query(env["CompetitorWatch"]).first()
        assert row.competitor_domain == "pavietnam.vn"
        assert row.rss_url == "https://pavietnam.vn/feed"
        # Và lượt quét không im lặng: phải nói là không lấy được bài nào.
        assert res["detected"] == 0
        assert "error" in res
        assert "pavietnam.vn" in res["error"]
