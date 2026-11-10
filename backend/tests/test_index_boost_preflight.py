import asyncio

import httpx

from test_index_boost import _mock_http, env  # noqa: F401  (pytest fixture)


def _response(req, *, status=200, body="<html><body>ok</body></html>", headers=None):
    return httpx.Response(status, text=body, headers=headers or {}, request=req)


def test_preflight_200_ok(env, monkeypatch):
    from app.services import index_boost as svc
    _mock_http(monkeypatch, lambda req: _response(req))
    result = asyncio.run(svc.preflight("https://khach.example/a"))
    assert result["ok"] and result["blockers"] == [] and result["http_status"] == 200


def test_preflight_blocks_http_noindex_and_canonical(env, monkeypatch):
    from app.services import index_boost as svc
    cases = [
        (lambda req: _response(req, status=404), "http_error"),
        (lambda req: _response(req, body='<meta name="robots" content="noindex">'), "noindex"),
        (lambda req: _response(req, headers={"X-Robots-Tag": "googlebot: noindex"}), "noindex"),
        (lambda req: _response(req, body='<link rel="canonical" href="https://khach.example/other">'), "canonical_mismatch"),
    ]
    for handler, blocker in cases:
        _mock_http(monkeypatch, handler)
        result = asyncio.run(svc.preflight("https://khach.example/a"))
        assert not result["ok"] and blocker in result["blockers"]


def test_preflight_canonical_equivalence_and_network_error(env, monkeypatch):
    from app.services import index_boost as svc
    for canonical in ("https://khach.example/a/", "HTTPS://KHACH.EXAMPLE/a"):
        _mock_http(monkeypatch, lambda req, canonical=canonical: _response(
            req, body=f'<link rel="canonical" href="{canonical}">'))
        assert asyncio.run(svc.preflight("http://khach.example/a"))["ok"]

    def fail(req):
        raise httpx.ConnectError("secret network detail", request=req)
    _mock_http(monkeypatch, fail)
    result = asyncio.run(svc.preflight("https://khach.example/a"))
    assert result["blockers"] == ["unreachable"] and "secret" not in result["detail"]


def test_start_run_blocks_and_assigns_cohorts_only_to_passed(env, monkeypatch):
    from app.models.index_boost import IndexBoostItem
    from app.services import index_boost as svc
    async def noop(*args, **kwargs):
        return False, "x"
    monkeypatch.setattr(svc, "indexnow_submit", noop)
    monkeypatch.setattr(svc, "publish_wp_hub", noop)
    def handler(req):
        if req.url.path == "/blocked":
            return _response(req, status=404)
        return _response(req)
    _mock_http(monkeypatch, handler)
    urls = ["https://khach.example/blocked"] + [f"https://khach.example/a{i}" for i in range(5)]
    result = asyncio.run(svc.start_run(env.db, env.ws, urls))
    items = env.db.query(IndexBoostItem).all()
    blocked = next(i for i in items if i.url.endswith("/blocked"))
    assert blocked.status == "blocked" and blocked.cohort == "boost" and blocked.next_check_at is None
    assert blocked.actions[0]["action"] == "preflight"
    assert result["blocked"] == 1 and result["boost"] + result["control"] == 5


def test_report_has_blocked_group_and_excludes_it_from_rate(env, monkeypatch):
    from app.models.index_boost import IndexBoostItem
    from app.services import index_boost as svc
    _mock_http(monkeypatch, lambda req: _response(req, status=404))
    asyncio.run(svc.start_run(env.db, env.ws, ["https://khach.example/blocked"]))
    report = svc.report(env.db, env.ws.id)
    assert report["groups"]["blocked"]["total"] == 1
    assert report["groups"]["blocked"]["index_rate"] is None



def test_blocked_items_are_not_counted_in_the_boost_group(env, monkeypatch):
    from app.services import index_boost as svc

    async def noop(*args, **kwargs):
        return False, "x"
    monkeypatch.setattr(svc, "indexnow_submit", noop)
    monkeypatch.setattr(svc, "publish_wp_hub", noop)

    def handler(req):
        return _response(req, status=404) if req.url.path == "/blocked" else _response(req)
    _mock_http(monkeypatch, handler)
    asyncio.run(svc.start_run(env.db, env.ws, ["https://khach.example/blocked", "https://khach.example/ok"]))
    groups = svc.report(env.db, env.ws.id)["groups"]
    assert groups["blocked"]["total"] == 1
    assert groups["boost"]["total"] == 1 and groups["control"]["total"] == 0
