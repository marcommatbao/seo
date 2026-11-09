"""
Content Gap phải dùng LƯỢT TÌM THẬT, và để trống khi không lấy được.

Trước bản vá, find_gaps() tính:

    estimated_volume = 1000                       # hằng số ghi cứng
    traffic_potential = int(1000 * (1/comp_rank) * 0.3)

nên hai từ khoá có cùng hạng đối thủ LUÔN ra cùng một con số — chỉ số đó không
mang thông tin gì, dù giao diện hiển thị nó như một phép ước tính thật. KD thì
do Gemini "ước tính" rồi ghi thẳng vào cột, hiện ra y hệt số đo.

Nay volume + KD lấy từ DataForSEO. Không lấy được thì để NULL, tuyệt đối không
quay lại gán hằng số: một ô trống thành thật hơn một con số bịa.

Run:
    cd backend && python -m pytest tests/test_content_gap_real_volume.py -v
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
    from app.models.competitive_intel import ContentGap
    import app.services.competitive_intel_service as CI

    engine = create_engine(f"sqlite:///{tmp_path}/ci.db")
    Base.metadata.create_all(bind=engine, tables=[
        Workspace.__table__, ContentGap.__table__,
    ])
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add(Workspace(id=1, name="MB", site_url="https://www.matbao.net"))
    db.commit()

    state = {
        "keywords": ["hosting giá rẻ", "tên miền"],
        # Cùng hạng đối thủ (3) nhưng lượt tìm chênh nhau 10 lần — chính là
        # tình huống mà hằng số 1000 cũ làm cho hai dòng ra SỐ GIỐNG HỆT NHAU.
        "volumes": {"hosting giá rẻ": 1600, "tên miền": 16000},
        "kds": {"hosting giá rẻ": 35, "tên miền": 74},
        "volume_raises": False,
        "kd_raises": False,
        "gemini_calls": [],
    }

    monkeypatch.setattr(CI, "_get_workspace_site_url", lambda ws, db: "https://www.matbao.net")
    monkeypatch.setattr(CI, "_get_workspace_keywords", lambda ws, db, limit=6: state["keywords"])

    state.update({"serp_fails": set(), "serp_all_fail": False,
                  "inflight": 0, "peak_inflight": 0, "searched": []})

    async def fake_serp(kw, num=20):
        state["inflight"] += 1
        state["peak_inflight"] = max(state["peak_inflight"], state["inflight"])
        state["searched"].append(kw)
        try:
            await asyncio.sleep(0)  # nhường vòng lặp để đo được số chạy song song
            if state["serp_all_fail"] or kw in state["serp_fails"]:
                raise RuntimeError("no available server")
            # Đối thủ đứng hạng 3, mình không có mặt → là gap.
            return {"organic_results": [
                {"link": "https://other1.vn/a"},
                {"link": "https://other2.vn/b"},
                {"link": f"https://doithu.vn/{kw.replace(' ', '-')}"},
            ]}
        finally:
            state["inflight"] -= 1
    monkeypatch.setattr(CI, "serpapi_search", fake_serp)

    async def fake_gemini(prompt):
        state["gemini_calls"].append(prompt)
        return []
    monkeypatch.setattr(CI, "call_gemini_json", fake_gemini, raising=False)

    class FakeDFS:
        async def get_keyword_data(self, kws, **kw):
            if state["volume_raises"]:
                raise RuntimeError("DataForSEO 402 Payment Required")
            return [{"keyword": k, "search_volume": state["volumes"].get(k)}
                    for k in kws if k in state["volumes"]]

        async def get_keyword_difficulty(self, kws, **kw):
            if state["kd_raises"]:
                raise RuntimeError("DataForSEO 403 Forbidden")
            return [{"keyword": k, "difficulty": state["kds"].get(k)}
                    for k in kws if k in state["kds"]]

    import app.services.dataforseo_service as DFS
    monkeypatch.setattr(DFS, "DataForSEOService", FakeDFS)

    return {"Session": Session, "CI": CI, "ContentGap": ContentGap, "state": state}


def _run(env):
    return asyncio.run(env["CI"].ContentGapService.find_gaps(1, "doithu.vn", env["Session"]()))


class TestTrafficPotentialUsesRealVolume:
    def test_two_keywords_at_the_same_rank_no_longer_get_the_same_number(self, env):
        # Đây chính là triệu chứng của hằng số cũ: cùng comp_rank → cùng số.
        _run(env)
        rows = {g.keyword: g for g in env["Session"]().query(env["ContentGap"]).all()}
        assert len(rows) == 2
        a, b = rows["hosting giá rẻ"], rows["tên miền"]
        assert a.competitor_rank == b.competitor_rank == 3
        assert a.traffic_potential != b.traffic_potential

    def test_the_number_is_computed_from_the_real_volume(self, env):
        _run(env)
        rows = {g.keyword: g for g in env["Session"]().query(env["ContentGap"]).all()}
        # 1600 × (1/3) × 0,3 = 160 ; 16000 × (1/3) × 0,3 = 1600
        assert rows["hosting giá rẻ"].traffic_potential == int(1600 * (1 / 3) * 0.3)
        assert rows["tên miền"].traffic_potential == int(16000 * (1 / 3) * 0.3)

    def test_the_real_volume_is_stored_not_the_old_constant(self, env):
        _run(env)
        vols = {g.keyword: g.search_volume for g in env["Session"]().query(env["ContentGap"]).all()}
        assert vols == {"hosting giá rẻ": 1600, "tên miền": 16000}
        assert 1000 not in vols.values(), "vẫn còn hằng số 1000 cũ"

    def test_difficulty_comes_from_dataforseo(self, env):
        _run(env)
        kds = {g.keyword: g.keyword_difficulty for g in env["Session"]().query(env["ContentGap"]).all()}
        assert kds == {"hosting giá rẻ": 35, "tên miền": 74}

    def test_gemini_is_never_asked_to_guess_difficulty(self, env):
        # Con số Gemini đoán hiện ra y hệt số đo — người dùng không phân biệt được.
        _run(env)
        assert not any("Difficulty" in p for p in env["state"]["gemini_calls"]), \
            "vẫn còn nhờ AI đoán KD"

    def test_one_bulk_call_covers_every_keyword(self, env):
        # Endpoint volume tính phí theo LƯỢT GỌI ($0,09 dù 1 hay 1.000 từ khoá),
        # nên gọi từng từ khoá một là nhân chi phí lên.
        calls = []
        import app.services.dataforseo_service as DFS

        class CountingDFS:
            async def get_keyword_data(self, kws, **kw):
                calls.append(list(kws))
                return [{"keyword": k, "search_volume": 100} for k in kws]

            async def get_keyword_difficulty(self, kws, **kw):
                return [{"keyword": k, "difficulty": 10} for k in kws]

        DFS.DataForSEOService = CountingDFS
        _run(env)
        assert len(calls) == 1, f"gọi {len(calls)} lượt thay vì gộp một"
        assert set(calls[0]) == set(env["state"]["keywords"])


class TestNoDataMeansEmptyNotFabricated:
    def test_volume_failure_leaves_the_cell_empty(self, env):
        env["state"]["volume_raises"] = True
        _run(env)
        for g in env["Session"]().query(env["ContentGap"]).all():
            assert g.search_volume is None, "vẫn điền số khi API hỏng"
            assert g.traffic_potential is None, "ước tính traffic từ hư không"

    def test_the_row_still_gets_saved_so_the_gap_is_not_lost(self, env):
        env["state"]["volume_raises"] = True
        res = _run(env)
        assert res["gaps_found"] == 2
        assert env["Session"]().query(env["ContentGap"]).count() == 2

    def test_difficulty_failure_leaves_kd_empty_not_zero(self, env):
        # KD = 0 nghĩa là "cực dễ" — hoàn toàn khác với "chưa đo được".
        env["state"]["kd_raises"] = True
        _run(env)
        for g in env["Session"]().query(env["ContentGap"]).all():
            assert g.keyword_difficulty is None

    def test_the_source_is_recorded_so_the_ui_can_say_why(self, env):
        _run(env)
        assert {g.data_source for g in env["Session"]().query(env["ContentGap"]).all()} == {"dataforseo"}

    def test_the_source_says_unavailable_when_both_calls_fail(self, env):
        env["state"]["volume_raises"] = True
        env["state"]["kd_raises"] = True
        _run(env)
        assert {g.data_source for g in env["Session"]().query(env["ContentGap"]).all()} == {"unavailable"}

    def test_a_keyword_missing_from_the_response_is_left_empty(self, env):
        # API trả về nhưng thiếu một từ khoá — không được lấy số của từ khoá kia.
        del env["state"]["volumes"]["tên miền"]
        _run(env)
        rows = {g.keyword: g for g in env["Session"]().query(env["ContentGap"]).all()}
        assert rows["tên miền"].search_volume is None
        assert rows["tên miền"].traffic_potential is None
        assert rows["hosting giá rẻ"].search_volume == 1600


# ── Nâng số từ khoá mỗi lượt quét ────────────────────────────────────────────
# Trước đây ghim cứng 6 từ khoá, quá ít cho một website có hàng trăm từ khoá.
# Nhưng mỗi từ khoá tốn MỘT lượt tra SERP, nên nâng limit phải đi kèm trần số
# lượt chạy đồng thời — bắn 40 lệnh cùng lúc là tự dội vào dịch vụ tìm kiếm.

class TestScanCoversMoreKeywords:
    def test_the_limit_is_no_longer_stuck_at_six(self, env):
        assert env["CI"].GAP_KEYWORD_LIMIT > 6

    def test_the_configured_limit_is_what_gets_requested(self, env, monkeypatch):
        seen = {}

        def spy(ws, db, limit=20):
            seen["limit"] = limit
            return ["a"]

        # monkeypatch để không rò sang test khác — gán thẳng vào module thì
        # hàm giả còn nguyên ở các test sau.
        monkeypatch.setattr(env["CI"], "_get_workspace_keywords", spy)
        _run(env)
        assert seen["limit"] == env["CI"].GAP_KEYWORD_LIMIT

    def test_searches_are_capped_so_we_do_not_flood_the_search_service(self, env):
        env["state"]["keywords"] = [f"tu khoa {i}" for i in range(30)]
        env["state"]["volumes"] = {k: 500 for k in env["state"]["keywords"]}
        env["state"]["kds"] = {k: 20 for k in env["state"]["keywords"]}
        _run(env)
        assert len(env["state"]["searched"]) == 30, "bỏ sót từ khoá"
        assert env["state"]["peak_inflight"] <= env["CI"].GAP_SEARCH_CONCURRENCY, (
            f"chạy {env['state']['peak_inflight']} lượt cùng lúc, trần là "
            f"{env['CI'].GAP_SEARCH_CONCURRENCY}"
        )


class TestSearchFailureIsNotReportedAsZeroOpportunities:
    def test_total_failure_says_so_instead_of_pretending_zero_gaps(self, env):
        # Dịch vụ tìm kiếm chết (đúng lỗi 503 "no available server" đang xảy ra)
        # từng ra kết quả y hệt "quét xong, không có cơ hội nào".
        env["state"]["serp_all_fail"] = True
        res = _run(env)
        assert res["gaps_found"] == 0
        assert res["keywords_failed"] == len(env["state"]["keywords"])
        assert res["keywords_searched"] == 0
        assert "error" in res, "im lặng báo 0 gaps như thể đã quét xong"
        assert "KHÔNG phải kết quả" in res["error"]

    def test_partial_failure_is_counted_not_hidden(self, env):
        env["state"]["serp_fails"] = {"tên miền"}
        res = _run(env)
        assert res["keywords_total"] == 2
        assert res["keywords_searched"] == 1
        assert res["keywords_failed"] == 1
        # Quét được một phần thì vẫn là kết quả dùng được — không dựng cờ error.
        assert "error" not in res
        assert res["gaps_found"] == 1

    def test_a_clean_scan_reports_no_failures(self, env):
        res = _run(env)
        assert res["keywords_failed"] == 0
        assert res["keywords_searched"] == res["keywords_total"] == 2
        assert "error" not in res
        assert res["volume_source"] == "dataforseo"
