"""GEO / AI visibility — mỗi kết quả đo phải ghi được nguồn gốc (09-11-2026).

Model nào đã được hỏi, hỏi lúc nào, có phải gọi thật không. Không biết thì để
trống (None) — không đoán model mặc định, không lấy "bây giờ" làm giờ đo.

Run:
    cd backend && DATABASE_URL=sqlite:///./geo_test.db JWT_SECRET_KEY=test \
        python -m pytest tests/test_ai_visibility_provenance.py -v
"""
import asyncio
from datetime import datetime
from types import SimpleNamespace

import httpx
import pytest


@pytest.fixture()
def svc():
    from app.services.ai_visibility_service import AIVisibilityService
    return AIVisibilityService()


def test_openai_compatible_result_records_the_model_actually_called(svc):
    class FakeCompletions:
        async def create(self, **kw):
            assert kw["model"] == "gpt-test-model"
            msg = SimpleNamespace(content="Mắt Bão (matbao.net) là nhà cung cấp tên miền.")
            return SimpleNamespace(choices=[SimpleNamespace(message=msg)])
    client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    r = asyncio.run(svc._check_openai_compatible(client, "gpt-test-model", "openai",
                                                 "nhà cung cấp tên miền?", "Mắt Bão", "matbao.net"))
    assert r["model"] == "gpt-test-model"
    assert r["platform"] == "openai"


def test_central_stamp_adds_time_and_verified_flag_to_every_real_result(svc, monkeypatch):
    async def fake_openai(prompt, brand, domain):
        return {"prompt": prompt, "platform": "openai", "model": "m1",
                "is_mentioned": True, "is_cited": False}

    async def none(*a, **k):
        return None
    for name in ("_check_openai", "_check_gemini", "_check_google_aio", "_check_perplexity",
                 "_check_deepseek", "_check_grok"):
        monkeypatch.setattr(svc, name, none)
    monkeypatch.setattr(svc, "_check_openai", fake_openai)
    out = asyncio.run(svc._check_all_providers("q", "Mắt Bão", "matbao.net"))
    assert len(out) == 1
    row = out[0]
    assert row["real_call_verified"] is True
    assert row["checked_at"] and datetime.fromisoformat(row["checked_at"])  # ISO, có múi giờ
    assert row["model"] == "m1"


def test_failed_provider_produces_no_row_not_a_negative_result(svc, monkeypatch):
    # Perplexity hết tiền trả 401 → không được ghi là "kiểm rồi, không thấy"
    from app.services import ai_visibility_service as mod
    monkeypatch.setattr(mod, "get_settings", lambda: SimpleNamespace(PERPLEXITY_API_KEY="k"))

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def post(self, *a, **k):
            return httpx.Response(401, json={"error": "insufficient_quota"})
    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    assert asyncio.run(svc._check_perplexity("q", "Mắt Bão", "matbao.net")) is None


def test_checked_at_parser_never_guesses():
    from app.services.ai_visibility_service import _parse_checked_at
    assert _parse_checked_at(None) is None
    assert _parse_checked_at("") is None
    assert _parse_checked_at("không phải ngày") is None
    dt = _parse_checked_at("2026-11-09T07:30:00+07:00")
    assert dt == datetime(2026, 11, 9, 0, 30, 0) and dt.tzinfo is None   # đổi về UTC, bỏ tz
    assert _parse_checked_at("2026-11-09T00:30:00Z") == datetime(2026, 11, 9, 0, 30, 0)


def test_result_row_persists_provenance_and_unknown_stays_null(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.models.database import Base
    from app.models.ai_visibility import AIVisibilityResult, AIVisibilitySnapshot, AIVisibilityTopic
    from app.services.ai_visibility_service import _parse_checked_at

    engine = create_engine(f"sqlite:///{tmp_path}/g.db")
    Base.metadata.create_all(engine, tables=[AIVisibilitySnapshot.__table__, AIVisibilityTopic.__table__,
                                             AIVisibilityResult.__table__])
    db = sessionmaker(bind=engine)()
    snap = AIVisibilitySnapshot(workspace_id=1, brand_name="Mắt Bão")
    db.add(snap); db.flush()
    known = {"prompt": "p1", "platform": "gemini", "model": "gemini-x",
             "checked_at": "2026-11-09T00:30:00+00:00", "real_call_verified": True,
             "is_mentioned": True, "is_cited": False}
    unknown = {"prompt": "p2", "platform": "openai", "is_mentioned": False, "is_cited": False}
    for r in (known, unknown):
        db.add(AIVisibilityResult(snapshot_id=snap.id, workspace_id=1, prompt=r["prompt"], platform=r["platform"],
                                  is_mentioned=r["is_mentioned"], is_cited=r["is_cited"],
                                  model=r.get("model"), checked_at=_parse_checked_at(r.get("checked_at")),
                                  location_code=r.get("location_code"), language_code=r.get("language_code"),
                                  real_call_verified=r.get("real_call_verified")))
    db.commit()
    rows = {r.prompt: r for r in db.query(AIVisibilityResult).all()}
    assert rows["p1"].model == "gemini-x" and rows["p1"].real_call_verified is True
    assert rows["p1"].checked_at == datetime(2026, 11, 9, 0, 30)
    assert rows["p2"].model is None and rows["p2"].checked_at is None    # không đoán
    assert rows["p2"].location_code is None and rows["p2"].language_code is None


# ── Số liệu không đo được phải để trống (mở lại GEO Monitor 09-11-2026) ──

def test_topic_volume_comes_only_from_real_search_volumes():
    from app.services.ai_visibility_service import _apply_topic_volumes
    topics = [{"prompts": ["a", "b"]}, {"prompts": ["c"]}, {"prompts": []}]
    _apply_topic_volumes(topics, {"a": 1000, "b": 300, "c": None})
    assert topics[0]["ai_volume"] == 1300
    assert topics[1]["ai_volume"] is None        # có prompt nhưng chưa đo → không phải 0
    assert topics[2]["ai_volume"] is None


def test_gemini_is_no_longer_asked_to_estimate_volume():
    import inspect
    from app.services.ai_visibility_service import AIVisibilityService
    src = inspect.getsource(AIVisibilityService._cluster_topics)
    assert '"ai_volume": 5000' not in src and "Ước tính AI Volume" not in src
    assert '"ai_volume": 100' not in src


def test_sentiment_unmeasured_is_none_not_neutral_zero(svc):
    out = asyncio.run(svc._analyze_sentiment([], "Mắt Bão"))
    assert out["overall_sentiment"] is None and out["sentiment_score"] is None
    out2 = asyncio.run(svc._analyze_sentiment([{"is_mentioned": False, "snippet": "x"}], "Mắt Bão"))
    assert out2["sentiment_score"] is None


def test_geo_monitor_schema_accepts_unmeasured_sentiment():
    from app.schemas.geo import SentimentAnalysis
    s = SentimentAnalysis()
    assert s.overall_sentiment is None and s.sentiment_score is None


def test_geo_monitor_route_is_no_longer_hidden():
    from pathlib import Path
    src = Path(__file__).resolve().parents[2].joinpath("frontend/src/lib/hidden-modules.ts").read_text()
    block = src.split("HIDDEN_ROUTES")[1].split("];")[0]
    assert '"/geo-monitor"' not in block


@pytest.mark.parametrize("failure", ["missing_key", "client_init", "request"])
def test_gemini_unavailable_safe_and_excluded_from_metrics(svc, monkeypatch, caplog, failure):
    import json
    from app.services import ai_visibility_service as mod
    secret_error = "private-provider-error api-key=never-return-this"
    monkeypatch.setattr(mod, "get_settings", lambda: SimpleNamespace(
        GEMINI_API_KEY=None, GEMINI_MODEL="test-model"))
    if failure == "client_init":
        def broken_client():
            raise RuntimeError(secret_error)
        monkeypatch.setattr(svc, "_get_gemini_client", broken_client)
    elif failure == "request":
        async def broken_request(**kwargs):
            raise RuntimeError(secret_error)
        monkeypatch.setattr(svc, "_get_gemini_client", lambda: SimpleNamespace(
            aio=SimpleNamespace(models=SimpleNamespace(generate_content=broken_request))))
    rows = asyncio.run(svc._check_all_providers(
        "q", "Mắt Bão", "matbao.net", engines={"gemini"}))
    assert len(rows) == 1
    row = rows[0]
    assert row["measurement_status"] == "unavailable"
    assert row["error_reason"] == (
        "provider_not_configured" if failure == "missing_key" else "provider_request_failed")
    assert row["is_mentioned"] is None and row["is_cited"] is None
    assert row["citation_url"] is None and row["citation_position"] is None
    assert row["snippet"] == "" and row["real_call_verified"] is False
    assert row["checked_at"]
    assert secret_error not in json.dumps(rows) and secret_error not in caplog.text
    empty = svc._calculate_metrics(rows, ["q"])
    assert empty["scores_available"] is False
    for key in ("valid_count", "mention_valid_count", "citation_valid_count"):
        assert empty["measurement_coverage"][key] == 0
    assert empty["measurement_coverage"]["error_count"] == 1
    observed = {"prompt": "q", "platform": "openai", "is_mentioned": True,
                "is_cited": True, "citation_position": 1, "citation_url": "https://matbao.net"}
    baseline = svc._calculate_metrics([observed], ["q"])
    mixed = svc._calculate_metrics([observed, row], ["q"])
    for key in ("visibility_score", "geo_score", "total_mentions", "total_citations", "distribution"):
        assert mixed[key] == baseline[key]
