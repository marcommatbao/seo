"""Real FastAPI guards and SDK messages; no live Google or application DB reads."""
from datetime import date
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.analytics.data_v1beta.types import (
    Metadata, RunReportResponse, Row, DimensionValue, MetricValue,
    MetricHeader, ResponseMetaData,
)
from app.api.routes import ga4
from app.services import ga4_service as module
from app.middleware.auth_middleware import get_current_active_user


@pytest.fixture
def env(monkeypatch):
    client = Mock()
    client.get_metadata.return_value = Metadata(
        metrics=[{"api_name": "eventCount"}, {"api_name": "keyEvents"}],
        dimensions=[{"api_name": "eventName"}],
    )
    client.run_report.return_value = report([("purchase", "4", "0")])
    db = Mock()
    monkeypatch.setattr(module, "SessionLocal", lambda: db)
    monkeypatch.setattr(module.ga4_service, "_get_workspace", lambda db, wid: NS(id=wid))
    resolved = []
    def resolve(ws):
        resolved.append(ws.id)
        return client, {1: "405256251", 2: "316693199"}[ws.id]
    monkeypatch.setattr(module, "get_ga4_client", resolve)
    # Keep real assert_workspace_access/assert_same_account; replace only owner lookup.
    from app.core import tenant
    monkeypatch.setattr(tenant, "workspace_owner", lambda wid, db=None: (1 if wid == 1 else 2, "active"))
    app = FastAPI()
    app.include_router(ga4.router, prefix="/ga4")
    app.include_router(ga4.router, prefix="/internal/ga4")
    user = NS(role="admin", account_id=1, is_active=True)
    app.dependency_overrides[get_current_active_user] = lambda: user
    return NS(http=TestClient(app), client=client, user=user, resolved=resolved, db=db)


def report(rows):
    return RunReportResponse(
        metric_headers=[MetricHeader(name="eventCount"), MetricHeader(name="keyEvents")],
        rows=[Row(dimension_values=[DimensionValue(value=n)],
                  metric_values=[MetricValue(value=a), MetricValue(value=b)]) for n, a, b in rows],
        row_count=len(rows), metadata=ResponseMetaData(time_zone="Asia/Ho_Chi_Minh"),
    )


def get(env, workspace=1, prefix="/ga4", query=""):
    return env.http.get(f"{prefix}/measurement-diagnostics/{workspace}?start_date=2026-11-01&end_date=2026-11-30{query}")


@pytest.mark.parametrize("prefix", ["/ga4", "/internal/ga4"])
def test_guards(env, prefix):
    assert get(env, 2, prefix).status_code == 404
    env.user.role = "editor"
    assert get(env, 1, prefix).status_code == 403
    env.client.get_metadata.assert_not_called()


@pytest.mark.parametrize("workspace,prop", [(1, "405256251"), (2, "316693199")])
def test_observed_zero_and_property_resolution(env, workspace, prop):
    env.user.role = "superadmin"
    data = get(env, workspace).json()
    assert data["success"] and data["property_id"] == prop
    assert data["events"][0]["key_event_count"] == 0
    assert data["events"][0]["configured_as_key_event"] is None
    assert data["orders"] is None and data["customer_conversion_rate"] is None
    req = env.client.run_report.call_args.args[0]
    assert req.property == f"properties/{prop}"
    assert [d.name for d in req.dimensions] == ["eventName"]
    assert [m.name for m in req.metrics] == ["eventCount", "keyEvents"]
    assert [o.metric.metric_name for o in req.order_bys] == ["keyEvents", "eventCount"]
    assert req.limit == 30
    assert env.client.run_report.call_args.kwargs == {"timeout": 20, "retry": None}
    env.db.close.assert_called_once()


@pytest.mark.parametrize("query", ["&limit=0", "&limit=51", "&start_date=2026-01-01", "&start_date=2026-12-01", "&end_date=garbage"])
def test_bounds(env, query):
    assert get(env, query=query).status_code == 422
    env.client.get_metadata.assert_not_called()


def test_missing_metric_is_null_no_deprecated_fallback(env):
    env.client.get_metadata.return_value = Metadata(metrics=[{"api_name": "eventCount"}], dimensions=[{"api_name": "eventName"}])
    env.client.run_report.return_value = RunReportResponse(
        metric_headers=[MetricHeader(name="eventCount")],
        rows=[Row(dimension_values=[DimensionValue(value="page_view")], metric_values=[MetricValue(value="5")])], row_count=1)
    data = get(env).json()
    assert data["events"][0]["key_event_count"] is None
    assert not data["metric_support"]["keyEvents"]
    assert [m.name for m in env.client.run_report.call_args.args[0].metrics] == ["eventCount"]


def test_empty_success_distinct_from_failure(env):
    env.client.run_report.return_value = report([])
    assert get(env).json()["events"] == []
    env.client.run_report.side_effect = RuntimeError("SECRET_TOKEN")
    result = get(env)
    assert result.json()["events"] is None and not result.json()["success"]
    assert "SECRET_TOKEN" not in result.text


def test_nonfinite_and_unsafe_names(env):
    env.client.run_report.return_value = report([("purchase", "NaN", "Infinity"), ("https://private/user?email=x", "4", "2")])
    data = get(env).json()
    assert data["events"][0]["event_count"] is None
    assert data["events"][0]["key_event_count"] is None
    assert len(data["events"]) == 1 and data["excluded_unsafe_names"] == 1


def test_bad_schema_and_response(env):
    env.client.get_metadata.return_value = Metadata()
    assert get(env).json()["status"] == "unsupported_schema"
    env.client.run_report.assert_not_called()


def test_permission_error(env):
    from google.api_core.exceptions import PermissionDenied
    env.client.get_metadata.side_effect = PermissionDenied("insufficient scope SECRET")
    data = get(env).json()
    assert data["status"] == "permission_denied" and data["events"] is None


def test_real_auth_required():
    app = FastAPI()
    app.include_router(ga4.router)
    result = TestClient(app).get("/measurement-diagnostics/1?start_date=2026-11-01&end_date=2026-11-01")
    assert result.status_code in (401, 403)


def test_explicit_missing_scope(env):
    from google.api_core.exceptions import PermissionDenied
    env.client.get_metadata.side_effect = PermissionDenied("redacted", errors=[{"reason": "ACCESS_TOKEN_SCOPE_INSUFFICIENT"}])
    data = get(env).json()
    assert data["status"] == "needs_scope"
    assert data["required_scope"].endswith("analytics.readonly")


def test_invalid_response_no_zero_fallback(env):
    env.client.run_report.return_value = RunReportResponse()
    data = get(env).json()
    assert data["status"] == "invalid_response" and data["events"] is None


def test_date_boundaries_and_max_rows(env):
    base = "/ga4/measurement-diagnostics/1?start_date=2026-01-01&end_date="
    assert env.http.get(base + "2026-03-31&limit=50").status_code == 200
    assert env.client.run_report.call_args.args[0].limit == 50
    assert env.http.get(base + "2026-04-01").status_code == 422
    assert env.http.get(base + "1700000000").status_code == 422


def test_legacy_ratio_contract(env, monkeypatch):
    import asyncio
    monkeypatch.setattr(module.ga4_service, "_get_workspace", lambda db, wid: NS(ga4_property_id="405256251"))
    monkeypatch.setattr(module.ga4_service, "_get_ga4_client", lambda ws: env.client)
    env.client.run_report.return_value = RunReportResponse(rows=[Row(metric_values=[
        MetricValue(value=v) for v in ("10", "20", "0", "4")])])
    data = asyncio.run(module.ga4_service.get_organic_conversions(1))
    assert data["conversion_rate"] == 200  # legacy percent retained, not session conversion rate
    assert data["event_per_session_ratio"] == 2
    assert data["session_key_event_rate"] is None
    assert data["measurement_status"] == "configuration_unverified"


@pytest.mark.parametrize("prefix", ["/ga4", "/internal/ga4"])
def test_customer_admin_guard(env, prefix):
    env.user.account_id = 2
    assert get(env, 1, prefix).status_code == 404
    result = get(env, 2, prefix)
    assert result.status_code == 200 and result.json()["property_id"] == "316693199"
