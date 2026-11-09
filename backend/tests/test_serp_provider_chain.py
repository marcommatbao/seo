"""
Chuỗi nguồn tra SERP phải đúng thứ tự, và không được im lặng khi hết nguồn.

Bối cảnh 22-09-2026: `search-api.manager.dev.matbao.ai` trả 503 trên mọi đường
dẫn. Trước bản vá, serpapi_search() chỉ có Matbao Search → SerpApi, nên khi
Matbao chết thì mọi lượt tra đổ hết vào SerpApi — gói Free chỉ **250 lượt mỗi
tháng**, một lượt Scan Gaps 40 từ khoá ăn 16% hạn mức cả tháng.

Nay chen DataForSEO vào giữa: trả tiền theo lượt ($0,0035/từ khoá, đo thật),
không có bức tường hạn mức.

Run:
    cd backend && python -m pytest tests/test_serp_provider_chain.py -v
"""

import asyncio
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture()
def ci(monkeypatch):
    import app.services.competitive_intel_service as CI
    import app.services.dataforseo_service as DFS
    from app.config import get_settings

    calls = []
    st = {"matbao_ok": True, "dfs_ok": True}

    async def fake_matbao(query, max_results=20):
        calls.append("matbao")
        if not st["matbao_ok"]:
            raise RuntimeError("503 no available server")
        return {"organic_results": [{"link": "https://tu-matbao.vn/"}]}

    class FakeDFS:
        async def get_serp_organic(self, keyword, depth=20, **kw):
            calls.append("dataforseo")
            if not st["dfs_ok"]:
                raise RuntimeError("DataForSEO 402 Payment Required")
            return {"organic_results": [{"link": "https://tu-dataforseo.vn/"}]}

    monkeypatch.setattr(CI, "matbao_search", fake_matbao)
    monkeypatch.setattr(DFS, "DataForSEOService", FakeDFS)

    s = get_settings()
    monkeypatch.setattr(s, "MATBAO_SEARCH_ENABLED", True, raising=False)
    monkeypatch.setattr(s, "DATAFORSEO_LOGIN", "x", raising=False)
    monkeypatch.setattr(s, "DATAFORSEO_PASSWORD", "y", raising=False)
    monkeypatch.setattr(s, "SERPAPI_KEY", None, raising=False)

    CI.LAST_SERP_PROVIDER.clear()
    return {"CI": CI, "calls": calls, "st": st, "settings": s, "monkeypatch": monkeypatch}


def _search(ci, q="hosting giá rẻ"):
    return asyncio.run(ci["CI"].serpapi_search(q, num=20))


class TestProviderOrder:
    def test_the_free_internal_source_is_tried_first(self, ci):
        out = _search(ci)
        assert ci["calls"] == ["matbao"]
        assert out["organic_results"][0]["link"].startswith("https://tu-matbao")

    def test_dataforseo_takes_over_when_the_internal_source_is_down(self, ci):
        # Chính tình huống đang xảy ra: Matbao Search trả 503.
        ci["st"]["matbao_ok"] = False
        out = _search(ci)
        assert ci["calls"] == ["matbao", "dataforseo"]
        assert out["organic_results"][0]["link"].startswith("https://tu-dataforseo")

    def test_dataforseo_is_used_before_serpapi_not_after(self, ci):
        # SerpApi gói Free chỉ 250 lượt/tháng — không được là nguồn thứ hai.
        ci["st"]["matbao_ok"] = False
        _search(ci)
        assert "dataforseo" in ci["calls"]
        assert ci["calls"].index("dataforseo") == 1

    def test_the_provider_that_answered_is_recorded(self, ci):
        ci["st"]["matbao_ok"] = False
        _search(ci)
        assert ci["CI"].LAST_SERP_PROVIDER.get("dataforseo") == 1
        assert "serpapi" not in ci["CI"].LAST_SERP_PROVIDER


class TestNoProviderLeftIsLoudNotSilent:
    def test_it_raises_with_a_message_naming_what_was_tried(self, ci):
        ci["st"]["matbao_ok"] = False
        ci["st"]["dfs_ok"] = False
        with pytest.raises(ValueError) as exc:
            _search(ci)
        msg = str(exc.value)
        assert "DATAFORSEO_LOGIN" in msg and "SERPAPI_KEY" in msg
        # Phải kể ra đã thử gì, nếu không người dùng không biết hỏng ở đâu.
        assert "matbao_search" in msg and "dataforseo" in msg

    def test_missing_dataforseo_credentials_skip_straight_past_it(self, ci):
        ci["st"]["matbao_ok"] = False
        ci["monkeypatch"].setattr(ci["settings"], "DATAFORSEO_LOGIN", None, raising=False)
        with pytest.raises(ValueError):
            _search(ci)
        assert "dataforseo" not in ci["calls"], "gọi DataForSEO khi chưa có thông tin đăng nhập"
