import asyncio
import copy
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import Session
from pydantic import ValidationError

from app.models.database import Base
from app.models.account import Account, Plan
from app.models.workspace import Workspace
from app.workspace_transfer import service as s
from app.workspace_transfer.contracts import Metadata, TransferFile, ALLOWLIST, MAX_BYTES
from app.workspace_transfer.router import build_router

KEY = "test-only-injected-key"


def fixture_file(**row):
    return {"format":"genseo-workspace-metadata", "version":1, "source_label":"TEST ONLY",
            "exported_at":"2026-11-30T00:00:00Z", "workspaces":[{"name":"TEST ONLY", "site_url":"https://example.test/Path/?lang=vi", **row}]}


def data(**row):
    return TransferFile.model_validate_json(json.dumps(fixture_file(**row)))


@pytest.fixture
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'private.sqlite'}")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Plan(code="test", name="TEST ONLY", max_websites=10))
        db.flush()
        db.add_all([Account(id=i, name=f"TEST {i}", slug=f"test-{i}", plan_code="test", status="active") for i in (1,2,3)])
        db.commit()
        yield db
    engine.dispose()


@pytest.fixture
def actor():
    return SimpleNamespace(id=10, role="admin", account_id=2)


@pytest.mark.parametrize("field", ["wp_app_password", "cms_username", "cms_password", "revenue_config", "account_id", "id", "google_connection_id", "is_active", "geo_scan_enabled", "schedule", "auto_publish", "published_count", "nextjs_api_key"])
def test_no_extra_fields(field):
    with pytest.raises(ValidationError): data(**{field:"TEST SECRET"})


@pytest.mark.parametrize("url", ["https://u:p@example.test", "https://example.test/?token=x", "javascript:alert(1)", "https://example.test/#token", "https://example.test/?page=bad%26token", "https://example.test/?garbage"])
def test_unsafe_urls(url):
    with pytest.raises(ValidationError): data(site_url=url)


@pytest.mark.parametrize("field", ["wp_api_url", "nextjs_api_url", "news_api_url", "public_url_pattern", "gsc_property"])
def test_endpoint_query_rejected(field):
    with pytest.raises(ValidationError): data(**{field:"https://example.test/Path?lang=vi"})


def test_semantic_path_and_query():
    assert data(site_url="Example.Test/Case/?lang=vi&page=2").workspaces[0].site_url == "https://example.test/Case/?lang=vi&page=2"


@pytest.mark.parametrize("row", [{"timezone":"invalid/Test"}, {"monthly_target":True}, {"monthly_target":10001}, {"ga4_property_id":"secret"}, {"brand_colors":"secret"}, {"name":" "}])
def test_bounds(row):
    with pytest.raises(ValidationError): data(**row)


def test_scope(db, actor):
    assert s.scope(db, actor, None) == 2
    for role in ("viewer", "editor"):
        with pytest.raises(Exception) as e: s.scope(db, SimpleNamespace(role=role), 2)
        assert e.value.status_code == 403
    with pytest.raises(Exception): s.scope(db, actor, 3)
    actor.role = "superadmin"
    with pytest.raises(Exception): s.scope(db, actor, None)
    assert s.scope(db, actor, 3) == 3


def test_apply_replay_flags_and_secret_absence(db, actor):
    preview = s.preview(db, actor, 2, data(), KEY)
    result = s.apply(db, actor, 2, preview["preview_token"], KEY)
    ws = db.get(Workspace, result["created"][0]["id"])
    assert not ws.is_active and not ws.geo_scan_enabled and not ws.schema_enabled
    assert not ws.anomaly_notify_telegram and not ws.serp_alert_notify_telegram
    assert ws.wp_app_password is None and ws.google_connection_id is None
    exported = s.export_file(db, 2, [ws.id]).model_dump(mode="json")
    assert set(exported["workspaces"][0]) == set(ALLOWLIST)
    assert all(k not in json.dumps(exported) for k in ("password", "credentials", "token", "schedule", "account_id", "is_active"))
    with pytest.raises(Exception) as e: s.apply(db, actor, 2, preview["preview_token"], KEY)
    assert e.value.status_code == 409
    assert db.query(Workspace).count() == 1


def test_export_never_selects_secret_columns(db):
    db.add(Workspace(name="TEST SOURCE",site_url="https://source.test",account_id=2))
    db.commit()
    db.execute(text("UPDATE workspaces SET wp_app_password='TEST ONLY SECRET', cms_password='TEST ONLY SECRET', revenue_config='TEST ONLY SECRET'")); db.commit()
    statements=[]
    def capture(conn, cursor, statement, *args): statements.append(statement)
    event.listen(db.get_bind(), "before_cursor_execute", capture)
    result = s.export_file(db,2,[1]).model_dump_json()
    event.remove(db.get_bind(), "before_cursor_execute", capture)
    assert "TEST ONLY SECRET" not in result
    assert not any("wp_app_password" in q or "cms_password" in q or "revenue_config" in q for q in statements)
    with pytest.raises(Exception): s.export_file(db,3,[1])


@pytest.mark.parametrize("change", ["row", "quota", "metadata"])
def test_snapshot_stale(db,actor,change):
    db.add(Workspace(name="Existing",site_url="https://existing.test",account_id=2)); db.commit()
    p=s.preview(db,actor,2,data(),KEY)
    if change == "row": db.add(Workspace(name="Other",site_url="https://other.test",account_id=2))
    elif change == "quota": db.get(Plan,"test").max_websites=9
    else: db.execute(text("UPDATE workspaces SET niche='changed' WHERE id=1"))
    db.commit()
    with pytest.raises(Exception) as e: s.apply(db,actor,2,p["preview_token"],KEY)
    assert e.value.status_code == 409


def test_tamper_expiry_identity(db,actor):
    p=s.preview(db,actor,2,data(),KEY)
    with pytest.raises(Exception): s.verify(p["preview_token"]+"x",KEY)
    with pytest.raises(Exception): s.verify(p["preview_token"],KEY,now=p["expires_at"]+1)
    for user, account in [(SimpleNamespace(id=11),2),(actor,3)]:
        with pytest.raises(Exception) as e: s.apply(db,user,account,p["preview_token"],KEY)
        assert e.value.status_code == 403


def test_duplicates_and_quota(db,actor):
    db.add(Workspace(name="TEST ONLY",site_url="https://other.test",account_id=2,is_active=False)); db.commit()
    with pytest.raises(Exception) as e: s.preview(db,actor,2,data(),KEY)
    assert e.value.status_code == 409
    db.get(Plan,"test").max_websites=1; db.commit()
    with pytest.raises(Exception) as e: s.preview(db,actor,2,data(name="Another"),KEY)
    assert e.value.status_code == 402


def test_atomic_failure(db,actor):
    raw=fixture_file();raw["workspaces"].append({"name":"Second","site_url":"https://second.test"})
    p=s.preview(db,actor,2,TransferFile.model_validate_json(json.dumps(raw)),KEY)
    calls=[]
    def fail_second(session, context, instances):
        calls.append(1)
        if len(calls)==2: raise RuntimeError("TEST ONLY flush failure")
    event.listen(db,"before_flush",fail_second)
    with pytest.raises(RuntimeError): s.apply(db,actor,2,p["preview_token"],KEY)
    event.remove(db,"before_flush",fail_second)
    assert db.query(Workspace).count()==0


def test_http_roles_scope_caps_and_roundtrip(db,actor):
    app=FastAPI()
    def admin(): return actor
    def mfa(user):
        if getattr(user,"deny_mfa",False): s.fail(403)
    app.include_router(build_router(lambda:db,admin,mfa,lambda:KEY),prefix="/transfer")
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as c:
            actor.role="viewer"
            assert (await c.post("/transfer/preview",json=fixture_file())).status_code==403
            actor.role="admin";actor.deny_mfa=True
            assert (await c.post("/transfer/preview",json=fixture_file())).status_code==403
            actor.deny_mfa=False
            assert (await c.post("/transfer/preview?account_id=3",json=fixture_file())).status_code==403
            assert (await c.post("/transfer/preview",content=b"x"*(MAX_BYTES+1))).status_code==413
            assert (await c.post("/transfer/preview",content=b'{"version":1,"version":2}')).status_code==422
            response=await c.post("/transfer/preview",json=fixture_file()); assert response.status_code==200,response.text
            token=response.json()["preview_token"]
            response=await c.post("/transfer/apply",json={"preview_token":token}); assert response.status_code==200,response.text
            assert len(response.json()["created"])==1
            assert (await c.post("/transfer/apply",json={"preview_token":token})).status_code==409
    asyncio.run(run())


def test_http_rate_limit(db,actor):
    app=FastAPI();app.include_router(build_router(lambda:db,lambda:actor,lambda u:u,lambda:KEY))
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as c:
            for _ in range(10): assert (await c.post("/preview",json={})).status_code==422
            assert (await c.post("/preview",json={})).status_code==429
    asyncio.run(run())


def test_concurrent_apply_single_winner(db,actor):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    p=s.preview(db,actor,2,data(),KEY)
    barrier=Barrier(2)
    engine=db.get_bind()
    def run():
        with Session(engine) as session:
            barrier.wait(timeout=5)
            try:
                return s.apply(session,actor,2,p["preview_token"],KEY)
            except Exception as e:
                return e.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(run) for _ in range(2)]
        results=[future.result(timeout=10) for future in futures]
    assert sum(isinstance(r,dict) for r in results)==1
    assert 409 in results
    db.expire_all()
    assert db.query(Workspace).count()==1


@pytest.mark.parametrize('field', sorted(set(Workspace.__table__.columns.keys()) - set(ALLOWLIST)))
def test_entire_orm_complement_is_forbidden(field):
    with pytest.raises(ValidationError): data(**{field:'TEST ONLY forbidden'})


def test_file_top_level_and_nested_policy():
    for extra in ('account_id','credentials','token','schedules'):
        raw=fixture_file();raw[extra]={'secret':'TEST ONLY'}
        with pytest.raises(ValidationError): TransferFile.model_validate_json(json.dumps(raw))
    for bad in (True,'1',2):
        raw=fixture_file();raw['version']=bad
        with pytest.raises(ValidationError): TransferFile.model_validate_json(json.dumps(raw))
    for value in ({'secret':'TEST ONLY'},['TEST ONLY']):
        with pytest.raises(ValidationError): data(niche=value)


def test_readback_metadata_scoped_and_inactive(db, actor):
    result = s.apply(db, actor, 2, s.preview(db, actor, 2, data(), KEY)["preview_token"], KEY)
    db.add(Workspace(name="OTHER", site_url="https://other.test", account_id=3))
    db.commit()
    records = s.rows(db, 2)
    assert [r.id for r in records] == [result["created"][0]["id"]]
    assert records[0].is_active is False
    projected = s.readback_rows(db, 2)
    assert len(projected) == 1
    assert set(projected[0]["metadata"]) == set(ALLOWLIST)


def test_stream_limit_distinct_apply_message():
    from app.workspace_transfer.router import bounded
    from app.workspace_transfer.contracts import ApplyRequest
    class Request:
        async def stream(self):
            yield b" " * 220001
            raise AssertionError("must stop before next chunk")
    for model, label in [(ApplyRequest, "220000"), (TransferFile, "128 KiB")]:
        with pytest.raises(Exception) as error:
            asyncio.run(bounded(Request(), model))
        assert error.value.status_code == 413
        assert label in error.value.detail


def test_http_readback_auth_scope_inactive_and_safe_projection(db, actor):
    from fastapi import HTTPException
    def admin():
        if actor.role not in ("admin", "superadmin"):
            raise HTTPException(403)
        return actor
    def mfa(user):
        if getattr(user, "deny_mfa", False):
            raise HTTPException(403)
    result = s.apply(db, actor, 2, s.preview(db, actor, 2, data(), KEY)["preview_token"], KEY)
    db.add(Workspace(name="OTHER", site_url="https://other.test", account_id=3))
    db.commit()
    app = FastAPI()
    app.include_router(build_router(lambda: db, admin, mfa, lambda: KEY))
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/workspaces")
            assert response.status_code == 200
            assert response.headers["cache-control"] == "private, no-store"
            body = response.json()
            assert body["account_id"] == 2
            assert len(body["workspaces"]) == 1
            row = body["workspaces"][0]
            assert row["id"] == result["created"][0]["id"]
            assert row["is_active"] is False
            assert set(row["metadata"]) == set(ALLOWLIST)
            assert (await client.get("/workspaces?account_id=3")).status_code == 403
            actor.deny_mfa = True
            assert (await client.get("/workspaces")).status_code == 403
            actor.deny_mfa = False
            actor.role = "viewer"
            assert (await client.get("/workspaces")).status_code == 403
            actor.role = "superadmin"
            assert (await client.get("/workspaces")).status_code == 400
            assert (await client.get("/workspaces?account_id=3")).json()["account_id"] == 3
    asyncio.run(run())
