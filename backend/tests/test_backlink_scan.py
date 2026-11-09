"""
Backlink Monitor — lượt quét phải nạp được DANH SÁCH link, không chỉ số tổng.

Người dùng thấy 127.679 backlink ở ô tổng nhưng ba tab New/Lost/Toxic đều 0 và
Anchor Text 0/25, bấm "Scan Backlinks" không thay đổi gì. Hai nguyên nhân:

  1. Lượt quét chỉ gọi backlinks/summary (số tổng) rồi lưu BacklinkProfile.
     Phần nạp BacklinkEntry chỉ chạy ở nhánh "API chưa đăng ký" (40204), nên
     tài khoản CÓ đăng ký thì danh sách rỗng vĩnh viễn.
  2. ToxicLink được tạo mà KHÔNG truyền target_url, trong khi cột đó NOT NULL.
     IntegrityError làm hỏng session, db.commit() của hàm gọi chết theo — chỉ
     cần MỘT link bị coi là độc là TOÀN BỘ danh sách không được lưu.

Run:
    cd backend && python -m pytest tests/test_backlink_scan.py -v
"""

import asyncio
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture()
def env(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.models.database import Base
    from app.models.workspace import Workspace
    from app.models.backlink import BacklinkProfile, BacklinkEntry, ToxicLink
    from app.models.link_building import Backlink, LinkStatus
    import app.services.backlink_service as BS

    engine = create_engine(f"sqlite:///{tmp_path}/b.db")
    Base.metadata.create_all(bind=engine, tables=[
        Workspace.__table__, BacklinkProfile.__table__, BacklinkEntry.__table__,
        Backlink.__table__, ToxicLink.__table__,
    ])
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(Workspace(id=1, name="MB", site_url="https://www.matbao.net"))
    db.commit()

    # Ảnh chụp thật từ backlinks/backlinks/live (22-09-2026) — các test dưới
    # ghi đè list_items để dựng từng tình huống.
    state = {"list_items": [], "total_count": 0, "list_status": 20000, "calls": []}

    async def fake_serp(path, payload, timeout=60.0):
        state["calls"].append((path, payload[0] if payload else {}))
        if path == "backlinks/backlinks/live":
            if state["list_status"] != 20000:
                return {"tasks": [{"status_code": state["list_status"],
                                   "status_message": "Access denied."}]}
            return {"tasks": [{"status_code": 20000, "result": [{
                "total_count": state["total_count"],
                "items_count": len(state["list_items"]),
                "items": state["list_items"],
            }]}]}
        return {"tasks": [{"status_code": 20000, "result": [{
            "backlinks": 127679, "referring_domains": 6594, "rank": 434,
            "backlinks_nofollow": 20000,
            "new_referring_domains": 0, "lost_referring_domains": 0,
        }]}]}

    monkeypatch.setattr(BS, "_dataforseo_request", fake_serp)
    from app.config import get_settings
    s = get_settings()
    monkeypatch.setattr(s, "DATAFORSEO_LOGIN", "x", raising=False)
    monkeypatch.setattr(s, "DATAFORSEO_PASSWORD", "y", raising=False)
    return {"Session": Session, "BS": BS, "Backlink": Backlink, "LinkStatus": LinkStatus,
            "BacklinkEntry": BacklinkEntry, "ToxicLink": ToxicLink,
            "BacklinkProfile": BacklinkProfile, "state": state}


def _seed(env, rows):
    db = env["Session"]()
    for dom, dr, anchor, status in rows:
        db.add(env["Backlink"](
            workspace_id=1, target_domain="matbao.net", source_domain=dom,
            source_url=f"https://{dom}/a", target_url="https://www.matbao.net/",
            anchor_text=anchor, domain_rating=dr, status=status, link_type="dofollow",
        ))
    db.commit()


CLEAN = [("vnexpress.net", 78, "mắt bão", None), ("dantri.com.vn", 74, "hosting", None),
         ("tuoitre.vn", 70, "tên miền", None)]


class TestSuccessfulScanSyncsTheLists:
    def test_entries_are_synced_even_though_the_api_is_subscribed(self, env):
        _seed(env, [(d, r, a, env["LinkStatus"].active) for d, r, a, _ in CLEAN])
        res = asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        assert res["success"] is True
        assert res["entries_synced"] == 3
        assert env["Session"]().query(env["BacklinkEntry"]).count() == 3

    def test_the_real_summary_numbers_are_not_overwritten_by_csv_data(self, env):
        # _sync_from_module12 GHI ĐÈ profile bằng số suy ra từ CSV — gọi nó sau
        # một lượt quét thành công sẽ xoá mất 127.679 và thay bằng 3.
        _seed(env, [(d, r, a, env["LinkStatus"].active) for d, r, a, _ in CLEAN])
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        p = env["Session"]().query(env["BacklinkProfile"]).first()
        assert p.total_backlinks == 127679
        assert p.referring_domains == 6594

    def test_anchor_score_is_right_on_the_very_first_scan(self, env):
        # Nạp danh sách phải xảy ra TRƯỚC khi tính điểm anchor, nếu không điểm
        # chỉ đúng từ lượt quét thứ hai.
        _seed(env, [(d, r, a, env["LinkStatus"].active) for d, r, a, _ in CLEAN])
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        p = env["Session"]().query(env["BacklinkProfile"]).first()
        assert p.anchor_score > 0


class TestOneToxicLinkMustNotWipeEverything:
    def test_a_toxic_link_is_stored_with_its_target_url(self, env):
        _seed(env, [("spam.xyz", 2, "vps giá rẻ", env["LinkStatus"].active)])
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        rows = env["Session"]().query(env["ToxicLink"]).all()
        assert len(rows) == 1
        # Cột NOT NULL — thiếu là IntegrityError kéo sập cả giao dịch.
        assert rows[0].target_url is not None

    def test_the_clean_links_survive_alongside_a_toxic_one(self, env):
        rows = [(d, r, a, env["LinkStatus"].active) for d, r, a, _ in CLEAN]
        rows.append(("spam.xyz", 2, "vps giá rẻ", env["LinkStatus"].active))
        _seed(env, rows)
        res = asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        # Trước bản vá: 0 — một link độc làm rollback toàn bộ.
        assert res["entries_synced"] == 4
        assert env["Session"]().query(env["BacklinkEntry"]).count() == 4
        assert env["Session"]().query(env["ToxicLink"]).count() == 1


class TestNothingImported:
    def test_scan_still_succeeds_and_says_there_is_no_detail(self, env):
        res = asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        assert res["success"] is True
        assert res["entries_synced"] == 0
        # Giao diện dựa vào đây để nói đúng vì sao danh sách trống.
        assert res["detail_source"] is None
        assert res["total_backlinks"] == 127679


# ── Tải DANH SÁCH link thật từ DataForSEO ────────────────────────────────────
# Trước bản vá, lượt quét chỉ gọi backlinks/summary (số tổng), nên muốn thấy
# từng link người dùng buộc phải tự Import CSV từ Ahrefs/Semrush/Moz.
# Hình dạng item dưới đây copy từ response thật của backlinks/backlinks/live.

def _dfs_item(**kw):
    base = {
        "url_from": "https://vnexpress.net/bai-viet",
        "domain_from": "vnexpress.net",
        "url_to": "https://www.matbao.net/hosting",
        "anchor": "mắt bão",
        "domain_from_rank": 780,          # thang 0-1000
        "backlink_spam_score": 0,         # thang 0-100
        "dofollow": True,
        "is_new": False,
        "is_lost": False,
        "first_seen": "2022-07-13 23:02:41 +00:00",
        "last_seen": "2026-05-20 08:09:41 +00:00",
    }
    base.update(kw)
    return base


class TestBacklinkListComesFromTheApi:
    def test_the_scan_asks_for_lost_links_too(self, env):
        # Thiếu backlinks_status_type="all" thì API CHỈ trả link còn sống và
        # tab "Lost" rỗng vĩnh viễn — đo thật 22-09: 0/100 so với 9/100.
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        listed = [p for path, p in env["state"]["calls"] if path == "backlinks/backlinks/live"]
        assert listed, "lượt quét không hề gọi endpoint danh sách backlink"
        assert listed[0].get("backlinks_status_type") == "all"

    def test_the_scan_asks_for_one_link_per_referring_domain(self, env):
        # Chế độ as_is đo thật 22-09 dồn 1.000 link vào 75 domain — theo dõi
        # hồ sơ backlink kiểu đó gần như vô dụng.
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        listed = [p for path, p in env["state"]["calls"] if path == "backlinks/backlinks/live"]
        assert listed[0].get("mode") == "one_per_domain"

    def test_entries_are_written_without_any_csv_import(self, env):
        env["state"]["list_items"] = [
            _dfs_item(domain_from="vnexpress.net", is_new=True),
            _dfs_item(domain_from="dantri.com.vn", url_from="https://dantri.com.vn/x"),
            _dfs_item(domain_from="old.vn", url_from="https://old.vn/y", is_lost=True),
        ]
        env["state"]["total_count"] = 134867
        res = asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        assert res["success"] is True
        assert res["detail_source"] == "dataforseo"
        assert res["entries_synced"] == 3
        assert (res["new_links"], res["lost_links"]) == (1, 1)
        # Số link nhà cung cấp CÓ, khác số tải về — giao diện cần để nói thật.
        assert res["detail_available"] == 134867
        assert env["Session"]().query(env["BacklinkEntry"]).count() == 3

    def test_domain_rank_is_converted_from_the_0_1000_scale(self, env):
        # Gán thẳng domain_from_rank vào domain_rating làm mọi link thành hạng A
        # (ngưỡng A/B/C của module này đọc theo thang 0-100).
        env["state"]["list_items"] = [_dfs_item(domain_from_rank=780)]
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        row = env["Session"]().query(env["BacklinkEntry"]).first()
        assert row.domain_rating == 78

    def test_high_spam_links_land_in_the_toxic_tab(self, env):
        env["state"]["list_items"] = [
            _dfs_item(domain_from="clean.vn"),
            _dfs_item(domain_from="spam.xyz", url_from="https://spam.xyz/z",
                      backlink_spam_score=88, domain_from_rank=30),
        ]
        res = asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        assert res["toxic_links"] == 1
        tox = env["Session"]().query(env["ToxicLink"]).all()
        assert len(tox) == 1
        # Cột NOT NULL — thiếu là IntegrityError kéo sập cả lượt lưu.
        assert tox[0].target_url
        assert tox[0].disavow_recommended is True

    def test_a_link_without_url_to_still_saves(self, env):
        # url_to rỗng từng làm cả giao dịch chết vì target_url NOT NULL.
        env["state"]["list_items"] = [_dfs_item(url_to="")]
        res = asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        assert res["entries_synced"] == 1
        assert env["Session"]().query(env["BacklinkEntry"]).first().target_url

    def test_summary_totals_survive_the_list_sync(self, env):
        # Danh sách tải về (1.000) KHÔNG được ghi đè số tổng thật (127.679).
        env["state"]["list_items"] = [_dfs_item()]
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        p = env["Session"]().query(env["BacklinkProfile"]).first()
        assert p.total_backlinks == 127679

    def test_csv_import_is_used_only_when_the_api_returns_nothing(self, env):
        env["state"]["list_status"] = 40204          # Backlinks API chưa đăng ký
        _seed(env, [(d, r, a, env["LinkStatus"].active) for d, r, a, _ in CLEAN])
        res = asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        assert res["detail_source"] == "link_building_import"
        assert res["entries_synced"] == 3

    def test_the_api_list_wins_over_stale_csv_data(self, env):
        # Có cả CSV cũ lẫn API chạy được → phải lấy API, không trộn hai nguồn.
        _seed(env, [(d, r, a, env["LinkStatus"].active) for d, r, a, _ in CLEAN])
        env["state"]["list_items"] = [_dfs_item(domain_from="moi.vn")]
        res = asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        assert res["detail_source"] == "dataforseo"
        doms = {r.source_domain for r in env["Session"]().query(env["BacklinkEntry"]).all()}
        assert doms == {"moi.vn"}


class TestEveryDownloadedLinkIsVisibleSomewhere:
    def test_links_that_are_neither_new_nor_lost_still_show_up(self, env):
        # Ba tab cũ lọc theo entry_type, nên link "existing" (phần lớn dữ liệu
        # tải về) không xuất hiện ở BẤT KỲ tab nào.
        env["state"]["list_items"] = [
            _dfs_item(domain_from=f"d{i}.vn", url_from=f"https://d{i}.vn/a",
                      domain_from_rank=900 - i * 10)
            for i in range(5)
        ]
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        db = env["Session"]()
        assert asyncio.run(env["BS"].get_new_links(db, 1)) == []
        assert asyncio.run(env["BS"].get_lost_links(db, 1)) == []
        allr = asyncio.run(env["BS"].get_all_links(db, 1))
        assert allr["total"] == 5 and allr["shown"] == 5
        # Xếp theo Domain Rating giảm dần để link mạnh nhất lên đầu.
        assert [i["domain_rating"] for i in allr["items"]] == [90, 89, 88, 87, 86]

    def test_the_all_list_is_capped_and_reports_the_true_total(self, env):
        env["state"]["list_items"] = [
            _dfs_item(domain_from=f"d{i}.vn", url_from=f"https://d{i}.vn/a")
            for i in range(12)
        ]
        asyncio.run(env["BS"].scan_backlink_profile(env["Session"](), 1))
        allr = asyncio.run(env["BS"].get_all_links(env["Session"](), 1, limit=5))
        assert allr["shown"] == 5
        assert allr["total"] == 12          # không được báo 5 là tất cả
