"""
Lịch sử chạy Keyword Intelligence.

Trước đây Cluster và Content Gap chỉ nằm trong cache Redis 24 giờ rồi mất —
không có bảng nào giữ lại, nên người dùng không xem lại được việc đã làm và
phải trả tiền API chạy lại chỉ để nhìn kết quả cũ.

Run:
    cd backend && python -m pytest tests/test_keyword_history.py -v
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture()
def store(tmp_path, monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.models.database import Base
    from app.models.keyword_research_run import KeywordResearchRun
    import app.services.keyword_history as KH

    engine = create_engine(f"sqlite:///{tmp_path}/h.db")
    Base.metadata.create_all(bind=engine, tables=[KeywordResearchRun.__table__])
    monkeypatch.setattr(KH, "SessionLocal", sessionmaker(bind=engine))
    return KH


class TestWorkspaceIsolation:
    """Lịch sử của workspace này không được lộ sang workspace khác."""

    def test_listing_only_returns_own_workspace(self, store):
        store.save_run(1, "cluster", params={"keywords": ["a"]}, result={"clusters": [1]})
        store.save_run(2, "cluster", params={"keywords": ["b"]}, result={"clusters": [1, 2]})
        assert store.list_runs(1)["total"] == 1
        assert store.list_runs(2)["total"] == 1

    def test_opening_another_workspaces_run_is_refused(self, store):
        rid = store.save_run(1, "cluster", params={"keywords": ["a"]}, result={"clusters": [1]})
        assert store.get_run(1, rid)["success"] is True
        # Đoán id của người khác không được trả về dữ liệu của họ.
        assert store.get_run(2, rid)["success"] is False

    def test_deleting_another_workspaces_run_is_refused(self, store):
        rid = store.save_run(1, "cluster", params={"keywords": ["a"]}, result={"clusters": [1]})
        assert store.delete_run(2, rid)["success"] is False
        assert store.get_run(1, rid)["success"] is True

    def test_a_run_without_a_workspace_is_not_stored(self, store):
        # Không có workspace thì không biết xếp vào đâu — lưu sẽ rò sang chỗ khác.
        assert store.save_run(None, "cluster", params={"keywords": ["a"]}, result={}) is None


class TestCounting:
    def test_content_gap_counts_both_lists(self, store):
        # Content Gap trả về HAI danh sách; đếm một cái là báo thiếu cho người dùng.
        rid = store.save_run(1, "content_gap", params={"domain": "x.vn"}, result={
            "content_gaps": [1, 2, 3], "optimization_gaps": [4, 5], "total_gaps": 5,
        })
        assert store.list_runs(1)["items"][0]["result_count"] == 5
        assert store.get_run(1, rid)["run"]["result"]["total_gaps"] == 5

    def test_plain_list_result_is_counted(self, store):
        store.save_run(1, "autocomplete", params={"keyword": "seo"}, result={"keywords": [1] * 7})
        assert store.list_runs(1)["items"][0]["result_count"] == 7


class TestOversizedResult:
    def test_the_run_survives_even_when_the_payload_is_dropped(self, store, monkeypatch):
        monkeypatch.setattr(store, "MAX_RESULT_CHARS", 100)
        rid = store.save_run(1, "cluster", params={"keywords": ["a"]},
                             result={"clusters": [{"x": "y" * 500}]})
        run = store.get_run(1, rid)["run"]
        assert run["truncated"] is True
        assert run["result"] is None
        # Biết mình đã chạy gì vẫn hơn là không có dòng nào.
        assert run["label"] and "message" in run


class TestSavingNeverBreaksTheRun:
    def test_a_database_failure_is_swallowed(self, store, monkeypatch):
        def boom():
            raise RuntimeError("DB sập")
        monkeypatch.setattr(store, "SessionLocal", boom)
        # Lượt chạy đã thành công — ghi nhật ký hỏng không được ném lỗi ra ngoài.
        assert store.save_run(1, "cluster", params={"keywords": ["a"]}, result={}) is None


class TestLabels:
    def test_keyword_label_shows_the_first_few_and_a_count(self, store):
        store.save_run(1, "cluster", params={"keywords": ["a", "b", "c", "d", "e"]}, result={})
        assert store.list_runs(1)["items"][0]["label"] == "a, b, c +2"

    def test_a_pasted_ad_url_is_shortened_to_its_host(self, store):
        # Người dùng dán nguyên URL quảng cáo kèm UTM vào ô đối thủ. Giữ nguyên
        # thì nhãn dài 200+ ký tự, hàng danh sách tràn ra và đẩy nút "Mở lại"
        # ra khỏi màn hình.
        long_url = ("https://www.bkns.vn/hosting/hosting-gia-re.html?utm_source=googleads"
                    "&utm_campaign=hosting&gclid=CjwKCAjwq8PVBhAKEiwA2i3SHcFWS3R4IZn")
        store.save_run(1, "cluster",
                       params={"keywords": ["hosting nvme"], "competitor_domains": [long_url]},
                       result={})
        label = store.list_runs(1)["items"][0]["label"]
        assert "bkns.vn" in label
        assert "utm_source" not in label and "gclid" not in label
        assert len(label) <= store.MAX_LABEL_CHARS

    def test_every_label_fits_on_one_row(self, store):
        store.save_run(1, "cluster", params={
            "keywords": ["x" * 200],
            "competitor_domains": ["https://a.vn/" + "y" * 300],
        }, result={})
        assert len(store.list_runs(1)["items"][0]["label"]) <= store.MAX_LABEL_CHARS

    def test_competitor_only_label_does_not_repeat_the_action_name(self, store):
        store.save_run(1, "competitor_organic",
                       params={"competitor_domains": ["misa.vn"]}, result={})
        label = store.list_runs(1)["items"][0]["label"]
        assert label == "Đối thủ: misa.vn"
        assert "competitor_organic" not in label
