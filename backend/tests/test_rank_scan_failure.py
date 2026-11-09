"""
Regression tests: a SERP provider failure must never be recorded as a rank.

Real incident (matbao.net, 2026-08/09): the ValueSERP key became invalid.
check_keywords_batch swallowed the per-keyword exception and returned
{"position": None, "error": ...}, which is indistinguishable from "not in the
top 100" unless the error field is read. The scheduler did not read it, so it
wrote "unranked" for all 79 keywords, overwrote their real positions, and the
dashboard showed 0/0/0 for a month with nothing to click on. The swallow also
meant check_keywords_batch never raised, so the DataForSEO fallback — which
only triggered inside `except` — never fired.

Run:
    cd backend && python -m pytest tests/test_rank_scan_failure.py -v
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestBatchReportsFailuresDistinctly:
    """A failed lookup and a genuine "not ranked" must not look the same."""

    def test_failure_carries_an_error_field(self, monkeypatch):
        import app.services.serp_service as S

        async def boom(kw, domain, **kw2):
            raise Exception("ValueSERP: Supplied api_key is not valid")

        monkeypatch.setattr(S, "check_single_keyword", boom)
        out = asyncio.run(S.check_keywords_batch(["a", "b"], "matbao.net"))
        assert len(out) == 2
        for row in out:
            assert row["position"] is None
            # The distinguishing mark the scheduler must read.
            assert "not valid" in row["error"]

    def test_a_genuine_miss_has_no_error_field(self, monkeypatch):
        import app.services.serp_service as S

        async def miss(kw, domain, **kw2):
            return {"keyword": kw, "position": None, "url": None, "features": [],
                    "is_cannibalization": False, "cannibalized_urls": None,
                    "domain_featured": False, "top_100": []}

        monkeypatch.setattr(S, "check_single_keyword", miss)
        out = asyncio.run(S.check_keywords_batch(["a"], "matbao.net"))
        assert out[0]["position"] is None
        assert not out[0].get("error")


class TestScanOutcomeIsRecorded:
    """The dashboard can only explain an empty chart if the scan says why."""

    def _fake_redis(self, monkeypatch):
        store = {}

        class FakeRedis:
            def get(self, k):
                return store.get(k)

            def set(self, k, v, ex=None):
                store[k] = v

        import app.infrastructure as infra
        monkeypatch.setattr(infra, "get_redis", lambda: FakeRedis())
        return store

    def test_failure_is_recorded_with_its_reason(self, monkeypatch):
        self._fake_redis(monkeypatch)
        from app.services.rank_scheduler import record_scan_outcome, get_scan_outcome

        record_scan_outcome(7, ok=False, provider="valueserp", checked=0,
                            failed=79, reason="ValueSERP: Supplied api_key is not valid")
        got = get_scan_outcome(7)
        assert got["ok"] is False
        assert got["failed"] == 79
        assert "api_key is not valid" in got["reason"]
        assert got["at"]

    def test_success_is_recorded_too(self, monkeypatch):
        self._fake_redis(monkeypatch)
        from app.services.rank_scheduler import record_scan_outcome, get_scan_outcome

        record_scan_outcome(7, ok=True, provider="valueserp", checked=79, failed=0)
        got = get_scan_outcome(7)
        assert got["ok"] is True and got["checked"] == 79 and got["reason"] is None

    def test_nothing_recorded_yet_is_not_an_error(self, monkeypatch):
        self._fake_redis(monkeypatch)
        from app.services.rank_scheduler import get_scan_outcome
        assert get_scan_outcome(999) == {}


class TestFallbackTriggerClassification:
    """An invalid key must reach the DataForSEO fallback, not just credits."""

    def _wants(self, msg):
        # Mirrors the predicate used in run_rank_check_for_site.
        low = (msg or "").lower()
        return any(x in low for x in (
            "credits", "top up", "subscribe", "quota",
            "not valid", "invalid", "unauthor", "forbidden", "circuit",
        ))

    def test_the_real_world_messages_all_trigger_a_fallback(self):
        for msg in (
            "ValueSERP: Supplied api_key is not valid",
            "ValueSERP: You have run out of credits",
            "Please top up your account",
            "valueserp circuit is OPEN — no fallback configured",
            "401 Unauthorized",
        ):
            assert self._wants(msg), msg

    def test_an_unrelated_error_does_not(self):
        assert not self._wants("Connection reset by peer")


class TestDataForSeoSendsOneTaskPerRequest:
    """The account rejects multi-task requests: 40000 "You can set only one
    task at a time", and processes only the FIRST task. Sending 10 per request
    meant 9 of every 10 keywords were never checked — silently, with no error
    surfaced anywhere. Measured against the live account on 2026-09-21.
    """

    def test_every_request_carries_exactly_one_task(self, tmp_path, monkeypatch):
        import asyncio
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/t.db")

        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from app.models.database import Base
        from app.models.workspace import Workspace
        from app.models.rank_tracker import TrackedKeyword, RankHistory
        import app.services.rank_tracker_service as RTS

        engine = create_engine(f"sqlite:///{tmp_path}/t.db")
        Base.metadata.create_all(bind=engine, tables=[
            Workspace.__table__, TrackedKeyword.__table__, RankHistory.__table__,
        ])
        Session = sessionmaker(bind=engine)
        db = Session()
        db.add(Workspace(id=1, name="MB", site_url="https://matbao.net"))
        db.commit()
        for i in range(12):
            db.add(TrackedKeyword(workspace_id=1, site="matbao.net",
                                  keyword=f"kw{i}", is_active=True,
                                  search_location="Vietnam", device="desktop"))
        db.commit()

        sent: list[int] = []

        async def fake_serp(payload):
            sent.append(len(payload))
            return {"tasks": [{
                "status_code": 20000,
                "data": {"tag": payload[0]["tag"], "keyword": payload[0]["keyword"]},
                "result": [{"items": []}],
            }]}

        monkeypatch.setattr(RTS, "_dataforseo_serp", fake_serp)
        # Volume/KD backfill talks to the network — not what this pins.
        monkeypatch.setattr(RTS, "fetch_keyword_metrics", None, raising=False)

        asyncio.run(RTS.check_ranks(Session(), 1))

        assert sent, "không gửi request nào"
        assert set(sent) == {1}, f"có request gửi nhiều hơn 1 task: {sorted(set(sent))}"
        assert len(sent) == 12, f"gửi {len(sent)} request cho 12 từ khoá — có từ khoá bị bỏ qua"


class TestManualScanTrigger:
    """Nút "Quét ngay" — chạy nền, không chồng lượt, luôn để lại trạng thái."""

    def _fake_redis(self, monkeypatch):
        import json as _json
        store = {}

        class FakeRedis:
            def get(self, k): return store.get(k)
            def set(self, k, v, ex=None): store[k] = v

        import app.infrastructure as infra
        monkeypatch.setattr(infra, "get_redis", lambda: FakeRedis())
        return store

    def test_second_click_while_running_does_not_start_a_second_scan(self, monkeypatch):
        import asyncio
        self._fake_redis(monkeypatch)
        import app.services.rank_scheduler as RS

        started = []

        async def fake_run(workspace_id):
            started.append(workspace_id)
            await asyncio.sleep(0.05)

        monkeypatch.setattr(RS, "_run_manual_scan", fake_run)

        async def main():
            first = RS.start_manual_scan(3)
            second = RS.start_manual_scan(3)
            await asyncio.sleep(0.2)
            return first, second

        first, second = asyncio.run(main())
        assert first.get("started") is True
        assert second.get("already_running") is True
        assert started == [3], "lượt thứ hai đã chạy chồng lên"

    def test_running_state_is_visible_immediately(self, monkeypatch):
        self._fake_redis(monkeypatch)
        import app.services.rank_scheduler as RS

        RS.set_scan_running(4)
        st = RS.get_scan_outcome(4)
        assert st["running"] is True
        assert st["at"], "thiếu dấu thời gian — không phát hiện được lượt quét treo"
