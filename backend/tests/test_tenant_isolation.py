"""SaaS Phase 1 — cô lập dữ liệu giữa các khách (tenant).

Dựng 3 account thật trong SQLite: 1 = Mắt Bão nội bộ, 2 = khách A, 3 = khách B.
Mục tiêu: admin của khách B không đọc/ghi được bất cứ thứ gì của khách A — kể cả
qua các route "gộp tất cả", và không bao giờ nhận 200 trên website của A.
Xem docs/SAAS-ONBOARDING-PLAN.md mục 5.2 (T1, T2, T8, T9).
"""
import asyncio
import inspect
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.middleware.auth_middleware import (
    assert_workspace_access, get_current_active_user, get_current_user_or_api_key, get_db,
    require_workspace_access,
)
from app.models.account import Account, Plan, DEFAULT_PLANS
from app.models.auth import User
from app.models.database import Base
from app.models.workspace import Workspace

ACC_A, ACC_B = 2, 3
WS_A, WS_B, WS_INTERNAL = 10, 20, 30


def _u(id, role, account_id, workspace_ids=None, mfa=False):
    return SimpleNamespace(id=id, email=f"u{id}@example.com", display_name=f"u{id}", role=role,
                           account_id=account_id, workspace_ids=workspace_ids or [],
                           is_active=True, mfa_enabled=mfa, _session_amr=("pwd", "otp") if mfa else ())


ADMIN_A = _u(1, "admin", ACC_A)
EDITOR_A = _u(2, "editor", ACC_A)          # workspace_ids rỗng = mọi website của khách A
ADMIN_B = _u(3, "admin", ACC_B)
SUPER = _u(4, "superadmin", None, mfa=True)
INTERNAL_ADMIN = _u(5, "admin", 1, mfa=True)


@pytest.fixture()
def db(tmp_path, monkeypatch):
    import app.main  # noqa: F401  nạp ĐỦ model (khoá ngoại chéo bảng), như production
    import app.models.database as database
    engine = create_engine(f"sqlite:///{tmp_path}/tenant.db")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    # Như production: phiên tự mở (SessionLocal) và phiên của request cùng một DB.
    monkeypatch.setattr(database, "SessionLocal", Session)
    s = Session()
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.add_all([
        Account(id=1, name="Mắt Bão nội bộ", slug="mb", status="active", plan_code="internal",
                allow_env_fallback=True),
        Account(id=ACC_A, name="Khách A", slug="a", status="active", plan_code="starter"),
        Account(id=ACC_B, name="Khách B", slug="b", status="trial", plan_code="starter"),
    ])
    s.add_all([
        Workspace(id=WS_A, account_id=ACC_A, name="A", site_url="https://a.example", is_active=True),
        Workspace(id=WS_B, account_id=ACC_B, name="B", site_url="https://b.example", is_active=True),
        Workspace(id=WS_INTERNAL, account_id=1, name="MB", site_url="https://mb.example", is_active=True),
    ])
    for u in (ADMIN_A, EDITOR_A, ADMIN_B, INTERNAL_ADMIN):
        s.add(User(id=u.id, email=u.email, display_name=u.display_name, password_hash="x",
                   role=u.role, account_id=u.account_id, workspace_ids=u.workspace_ids, is_active=True))
    s.add(User(id=SUPER.id, email=SUPER.email, display_name="s", password_hash="x", role="superadmin",
               account_id=None, workspace_ids=[], is_active=True))
    s.commit()
    yield s
    s.close()


def _app(routers, user, db_session):
    app = FastAPI()
    for router, prefix in routers:
        app.include_router(router, prefix=prefix)
    app.dependency_overrides[get_current_active_user] = lambda: user
    app.dependency_overrides[get_current_user_or_api_key] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session
    # Nhiều module route tự định nghĩa get_db riêng (seo_audit, rank_tracker, …):
    # ghi đè cả chúng để mọi phiên của request cùng một DB — như production.
    import sys
    for name, mod in list(sys.modules.items()):
        if name.startswith("app.api.routes.") and callable(getattr(mod, "get_db", None)):
            app.dependency_overrides[mod.get_db] = lambda: db_session
    return app


def _req(app, method, path, **kw):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.request(method, path, **kw)
    return asyncio.run(go())


# ── assert_workspace_access ─────────────────────────────────────────────

def _status(ws, user, db):
    try:
        assert_workspace_access(ws, user, db)
        return 200
    except HTTPException as e:
        return e.status_code


def test_admin_only_reaches_own_account(db):
    assert _status(WS_A, ADMIN_A, db) == 200
    assert _status(WS_B, ADMIN_A, db) == 404       # khác khách: không lộ tồn tại
    assert _status(WS_INTERNAL, ADMIN_A, db) == 404
    assert _status(WS_A, ADMIN_B, db) == 404


def test_editor_empty_scope_means_own_account_only(db):
    assert _status(WS_A, EDITOR_A, db) == 200
    assert _status(WS_B, EDITOR_A, db) == 404


def test_superadmin_reaches_everything(db):
    for ws in (WS_A, WS_B, WS_INTERNAL):
        assert _status(ws, SUPER, db) == 200


def test_legacy_user_without_account_is_internal(db):
    legacy = SimpleNamespace(id=9, role="admin", workspace_ids=[], is_active=True)  # không có account_id
    assert _status(WS_INTERNAL, legacy, db) == 200
    assert _status(WS_A, legacy, db) == 404


def test_suspended_account_is_locked(db):
    db.query(Account).filter(Account.id == ACC_A).update({"status": "suspended"})
    db.commit()
    assert _status(WS_A, ADMIN_A, db) == 423
    assert _status(WS_A, SUPER, db) == 200


# ── T1: mọi route GET có {workspace_id} của app thật ────────────────────

def _main_app():
    import app.main as main
    return main.app


def _api_routes(routes, prefix=""):
    """(đường dẫn đầy đủ, APIRoute) — FastAPI ≥0.14x gói router con thành
    _IncludedRouter thay vì dàn phẳng vào app.routes."""
    from fastapi.routing import APIRoute
    for r in routes:
        if isinstance(r, APIRoute):
            yield prefix + r.path, r
        elif hasattr(r, "original_router"):
            yield from _api_routes(r.original_router.routes, prefix + (r.include_context.prefix or ""))


def test_T1_every_workspace_route_denies_other_tenant(db):
    """Admin khách B gọi MỌI route GET có {workspace_id} với website của khách A:
    không bao giờ được 200 (dữ liệu của A)."""
    from fastapi.routing import APIRoute
    real = _main_app()
    real.dependency_overrides[get_current_active_user] = lambda: ADMIN_B
    real.dependency_overrides[get_current_user_or_api_key] = lambda: ADMIN_B
    real.dependency_overrides[get_db] = lambda: db
    import sys
    for name, mod in list(sys.modules.items()):  # get_db riêng của từng module route
        if name.startswith("app.api.routes.") and callable(getattr(mod, "get_db", None)):
            real.dependency_overrides[mod.get_db] = lambda: db
    try:
        leaked, checked = [], 0
        import re
        for full, r in _api_routes(real.routes):
            if "GET" not in r.methods or "{workspace_id}" not in full:
                continue
            # Chỉ điền workspace_id; route còn tham số path khác thì điền "1"
            path = re.sub(r"\{[^}]+\}", "1", full.replace("{workspace_id}", str(WS_A)))
            resp = _req(real, "GET", path)
            checked += 1
            if resp.status_code == 200:
                leaked.append(full)
        assert checked > 30, f"chỉ kiểm được {checked} route — ma trận rỗng là xanh giả"
        assert leaked == [], f"Route trả 200 cho khách khác: {leaked}"
    finally:
        real.dependency_overrides.clear()


# ── T2: kiểm tĩnh — route nhận workspace_id phải qua guard ──────────────

# Route nhận workspace_id nhưng KHÔNG cần guard, kèm lý do. Danh sách phải ngắn.
T2_ALLOWED = {
    # superadmin-only (require_superadmin): xuất nhật ký toàn hệ thống
    "GET /api/v1/audit-logs/export",
    # require_platform_admin: theo dõi pipeline hạ tầng, chỉ quản trị Mắt Bão
    "GET /api/v1/health/pipelines",
}


def _guard_tree(call):
    """AST of the function body only (comments/decorators are not evidence)."""
    import ast
    import textwrap
    try:
        return ast.parse(textwrap.dedent(inspect.getsource(call))).body[0]
    except (OSError, TypeError, SyntaxError):
        return None


def _statement_call(node, name, args):
    import ast
    value = node.value if isinstance(node, (ast.Expr, ast.Assign, ast.Return)) else None
    return (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
            and value.func.id == name
            and [ast.unparse(a) for a in value.args] == args and not value.keywords)


def _explicit_helper_guard(call):
    """Only audited edges, exact callable identities and AST argument forwarding.

    No generic recursive source search: each supported edge below is bounded and
    paired with HTTP regression/negative controls in test_tenant_guard_chains.py.
    """
    from app.cdp import routes as cdp
    from app.geo_evaluations import service as evaluations
    from app.api.routes import content_planner as planner
    import ast
    catalog_access = (getattr(call, '__module__', None) == 'app.backlink_catalog.router'
                      and getattr(call, '__qualname__', None) == 'create_router.<locals>.access')
    if call not in (cdp.scope, evaluations.access, planner._evidence_item,
                    planner._draft_review_item, planner._measurement_item) and not catalog_access:
        return False
    tree = _guard_tree(call)
    if tree is None:
        return False
    if call is cdp.scope:
        return (call.__globals__.get('assert_workspace_access') is assert_workspace_access
                and any(_statement_call(n, 'assert_workspace_access', ['workspace_id', 'user', 'db'])
                        for n in tree.body))
    if call is evaluations.access:
        return (call.__globals__.get('assert_workspace_access') is assert_workspace_access
                and any(isinstance(n, ast.For) and ast.unparse(n.target) == 'wid'
                        and ast.unparse(n.iter) == 'workspaces'
                        and any(_statement_call(b, 'assert_workspace_access', ['wid', 'user', 'db'])
                                for b in n.body) for n in tree.body))
    if call is planner._evidence_item:
        imports_scope = any(isinstance(n, ast.ImportFrom) and n.module == 'app.cdp.routes'
                            and any(a.name == 'scope' and a.asname is None for a in n.names)
                            for n in tree.body)
        return (imports_scope and _explicit_helper_guard(cdp.scope)
                and any(_statement_call(n, 'scope', ['db', 'user', 'workspace_id']) for n in tree.body))
    if call in (planner._draft_review_item, planner._measurement_item):
        return (call.__globals__.get('_evidence_item') is planner._evidence_item
                and _explicit_helper_guard(planner._evidence_item)
                and any(_statement_call(n, '_evidence_item', ['db', 'user', 'workspace_id', 'item_id'])
                        for n in tree.body))
    if (call.__module__ == 'app.backlink_catalog.router'
            and call.__qualname__ == 'create_router.<locals>.access'):
        closure = inspect.getclosurevars(call).nonlocals
        return (closure.get('workspace_guard') is assert_workspace_access
                and any(_statement_call(n, 'workspace_guard', ['workspace_id', 'user']) for n in tree.body))
    return False


def _has_guard(route) -> bool:
    def walk(dep):
        call = getattr(dep, "call", None)
        if call is require_workspace_access or _explicit_helper_guard(call):
            return True
        return any(walk(d) for d in dep.dependencies)
    if walk(route.dependant):
        return True
    tree = _guard_tree(route.endpoint)
    if tree is None:
        return False
    # New helper families require a direct, unconditional body statement with
    # exact argument forwarding; helper identity is resolved from real globals.
    patterns = {'scope': ['db', 'user', 'workspace_id'],
                'access': ['[workspace_id]', 'user', 'db'],
                '_evidence_item': ['db', 'user', 'workspace_id', 'item_id'],
                '_draft_review_item': ['db', 'user', 'workspace_id', 'item_id'],
                '_measurement_item': ['db', 'user', 'workspace_id', 'item_id']}
    import ast
    for name, args in patterns.items():
        helper = route.endpoint.__globals__.get(name)
        if not _explicit_helper_guard(helper):
            continue
        for node in tree.body:
            if _statement_call(node, name, args):
                return True
            # Measurement GET wraps the guarded item as state's second argument.
            if name == '_measurement_item' and isinstance(node, ast.Return):
                value = node.value
                if (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
                        and value.func.id in ('state', 'create') and len(value.args) >= 2
                        and _statement_call(ast.Expr(value=value.args[1]), name, args)):
                    return True
    # Existing legacy patterns unchanged; do not extend this substring list.
    src = inspect.getsource(route.endpoint)
    return ("assert_workspace_access" in src or "_verify_session_workspace" in src
            or "_verify_issue_workspace" in src or "_guard_cross_workspace" in src
            or "require_workspace_access" in src)


def test_T2_routes_taking_workspace_id_are_guarded():
    from fastapi.routing import APIRoute
    real = _main_app()
    missing = []
    for full, r in _api_routes(real.routes):
        params = {p.name for p in r.dependant.path_params + r.dependant.query_params}
        if "workspace_id" not in params:
            continue
        key = f"{sorted(r.methods)[0]} {full}"
        if key in T2_ALLOWED:
            continue
        if not _has_guard(r):
            missing.append(key)
    assert missing == [], "Route nhận workspace_id mà không kiểm quyền:\n" + "\n".join(sorted(missing))


# ── T8: tạo / hồi sinh website ─────────────────────────────────────────

def _ws_app(user, db):
    from app.api.routes import workspace
    return _app([(workspace.router, "/w")], user, db)


def test_T8_other_tenant_cannot_revive_deleted_workspace(db):
    db.query(Workspace).filter(Workspace.id == WS_A).update({"is_active": False})
    db.commit()
    r = _req(_ws_app(ADMIN_B, db), "POST", "/w/", json={"name": "Của B", "site_url": "https://a.example"})
    assert r.status_code == 201, r.text
    new = r.json()
    assert new["id"] != WS_A
    old = db.query(Workspace).filter(Workspace.id == WS_A).first()
    db.refresh(old)
    assert old.account_id == ACC_A and old.is_active is False and old.name == "A"


def test_same_tenant_still_revives(db):
    db.query(Workspace).filter(Workspace.id == WS_A).update({"is_active": False})
    db.commit()
    r = _req(_ws_app(ADMIN_A, db), "POST", "/w/", json={"name": "A mới", "site_url": "https://a.example"})
    assert r.status_code == 201, r.text
    assert r.json()["id"] == WS_A


def test_created_workspace_belongs_to_creator_account(db):
    r = _req(_ws_app(ADMIN_B, db), "POST", "/w/", json={"name": "B2", "site_url": "https://b2.example"})
    assert r.status_code == 201, r.text
    ws = db.query(Workspace).filter(Workspace.id == r.json()["id"]).first()
    assert ws.account_id == ACC_B


def test_tenant_admin_needs_no_mfa_but_internal_admin_does(db):
    r = _req(_ws_app(ADMIN_B, db), "POST", "/w/", json={"name": "B3", "site_url": "https://b3.example"})
    assert r.status_code == 201
    no_otp = _u(6, "admin", 1, mfa=False)
    r = _req(_ws_app(no_otp, db), "POST", "/w/", json={"name": "MB2", "site_url": "https://mb2.example"})
    assert r.status_code == 403


def test_plan_limit_on_websites(db):
    for i in range(2):  # khách B đã có 1, Starter cho tối đa 3
        r = _req(_ws_app(ADMIN_B, db), "POST", "/w/", json={"name": f"x{i}", "site_url": f"https://x{i}.example"})
        assert r.status_code == 201, r.text
    r = _req(_ws_app(ADMIN_B, db), "POST", "/w/", json={"name": "y", "site_url": "https://y.example"})
    assert r.status_code == 402
    assert r.json()["detail"]["code"] == "PLAN_LIMIT_REACHED"


def test_workspace_list_only_own_account(db):
    r = _req(_ws_app(ADMIN_B, db), "GET", "/w/")
    assert r.status_code == 200
    assert [w["id"] for w in r.json()["workspaces"]] == [WS_B]
    r = _req(_ws_app(SUPER, db), "GET", "/w/")
    assert {w["id"] for w in r.json()["workspaces"]} == {WS_A, WS_B, WS_INTERNAL}


# ── T9: quản lý user ────────────────────────────────────────────────────

def _auth_app(user, db):
    from app.api.routes import auth
    return _app([(auth.router, "/a")], user, db)


def test_T9_user_list_scoped_to_account(db):
    r = _req(_auth_app(ADMIN_B, db), "GET", "/a/users")
    assert r.status_code == 200
    assert {u["id"] for u in r.json()} == {ADMIN_B.id}


def test_T9_cannot_edit_or_delete_other_tenant_user(db):
    r = _req(_auth_app(ADMIN_B, db), "PATCH", f"/a/users/{ADMIN_A.id}", json={"display_name": "hacked"})
    assert r.status_code == 404
    r = _req(_auth_app(ADMIN_B, db), "DELETE", f"/a/users/{EDITOR_A.id}")
    assert r.status_code == 404
    assert db.query(User).filter(User.id == EDITOR_A.id).first() is not None


def test_cannot_assign_other_tenant_workspace_to_user(db):
    r = _req(_auth_app(ADMIN_B, db), "POST", "/a/register", json={
        "email": "new@example.com", "display_name": "n", "password": "abcdefgh1",
        "role": "editor", "workspace_ids": [WS_A]})
    assert r.status_code == 400


def test_new_user_lands_in_creator_account(db):
    r = _req(_auth_app(ADMIN_B, db), "POST", "/a/register", json={
        "email": "new2@example.com", "display_name": "n", "password": "abcdefgh1",
        "role": "editor", "workspace_ids": [WS_B]})
    assert r.status_code == 200, r.text
    assert db.query(User).filter(User.email == "new2@example.com").first().account_id == ACC_B


# ── Route hạ tầng ───────────────────────────────────────────────────────

def test_platform_routes_reject_tenant_admin(db):
    from app.api.routes import settings as settings_routes, health
    for user, ok in ((ADMIN_B, False), (INTERNAL_ADMIN, True), (SUPER, True)):
        app = _app([(settings_routes.router, "/s"), (health.router, "/h")], user, db)
        r = _req(app, "GET", "/s/status")
        assert (r.status_code == 403) is (not ok), (user.role, user.account_id, r.status_code)
        r = _req(app, "GET", "/h/circuits")
        assert (r.status_code == 403) is (not ok)


# ── Nhật ký audit ───────────────────────────────────────────────────────

def test_audit_logs_scoped_to_account(db):
    from app.api.routes import audit_logs
    from app.models.audit_log import AuditLog
    db.add_all([AuditLog(action="X", workspace_id=WS_A, user_id=ADMIN_A.id, status="success"),
                AuditLog(action="Y", workspace_id=WS_B, user_id=ADMIN_B.id, status="success")])
    db.commit()
    r = _req(_app([(audit_logs.router, "/l")], ADMIN_B, db), "GET", "/l")
    assert r.status_code == 200, r.text
    actions = {i["action"] for i in r.json()["items"]}
    assert actions == {"Y"}


# ── Phát hiện của review độc lập (codex, 13/10) ─────────────────────────

def test_lookup_failure_fails_closed(db, monkeypatch):
    """Phiên tự mở lỗi (vd cạn pool) → 503, KHÔNG bỏ qua kiểm khách."""
    import app.models.database as database

    def boom():
        raise RuntimeError("QueuePool limit reached")
    monkeypatch.setattr(database, "SessionLocal", boom)
    with pytest.raises(HTTPException) as e:
        assert_workspace_access(WS_A, ADMIN_B)  # không truyền db → phiên tự mở
    assert e.value.status_code == 503


def test_tenant_admin_cannot_change_global_knowledge(db):
    from app.api.routes import knowledge
    for user, ok in ((ADMIN_B, False), (INTERNAL_ADMIN, True)):
        app = _app([(knowledge.router, "/k")], user, db)
        r = _req(app, "POST", "/k/guardrails/toggle", json={"enabled": False})
        assert (r.status_code == 403) is (not ok), (user.role, r.status_code)


def test_tenant_admin_cannot_write_global_template(db):
    from app.api.routes.seo_audit import _assert_template_write
    with pytest.raises(HTTPException) as e:
        _assert_template_write(None, ADMIN_B)
    assert e.value.status_code == 403
    _assert_template_write(None, INTERNAL_ADMIN)  # quản trị Mắt Bão: được


def test_rollout_rejects_other_tenant_target_site(db):
    from app.api.routes import seo_audit
    app = _app([(seo_audit.router, "/a")], ADMIN_B, db)
    r = _req(app, "POST", "/a/tpl/rollout/create", json={
        "workspace_id": WS_B, "preset_key": "x", "dry_run": True,
        "target_sites": [{"site_url": "https://a.example", "workspace_id": WS_A}]})
    assert r.status_code == 404, r.text


def test_rollout_plan_does_not_read_other_tenant_audits(db):
    from datetime import datetime
    from app.models.seo_audit import AuditSession
    from app.services.rollout_engine import compute_plan
    s = AuditSession(workspace_id=WS_A, site_url="https://a.example", status="completed",
                     completed_at=datetime(2026, 10, 1))
    db.add(s); db.flush()
    db.commit()
    plan = compute_plan(policy={"x": 1}, target_sites=[{"site_url": "https://a.example"}],
                        mode="dry_run", db=db, allowed_workspace_ids=[WS_B])
    assert plan["sites"][0]["has_audit"] is False  # khách B không chạm audit của A
    # Đối chứng: phạm vi có WS_A thì tìm thấy audit. (compute_plan khi đó lỗi vì
    # AuditIssue không có cột status/key — lỗi CÓ SẴN của tính năng rollout, ghi
    # nhận riêng; ở đây chỉ cần chứng minh bộ lọc không rỗng.)
    with pytest.raises(AttributeError):
        compute_plan(policy={"x": 1}, target_sites=[{"site_url": "https://a.example"}],
                     mode="dry_run", db=db, allowed_workspace_ids=[WS_A])


def test_suspended_account_blocked_on_every_route(db):
    from app.core.tenant import assert_account_active
    db.query(Account).filter(Account.id == ACC_B).update({"status": "suspended"})
    db.commit()
    with pytest.raises(HTTPException) as e:
        assert_account_active(ADMIN_B, db)
    assert e.value.status_code == 423
    assert_account_active(ADMIN_A, db)  # khách khác không ảnh hưởng
    assert_account_active(SUPER, db)


def test_dataforseo_balance_is_platform_only(db):
    from app.api.routes import dataforseo
    r = _req(_app([(dataforseo.router, "/d")], ADMIN_B, db), "GET", "/d/balance")
    assert r.status_code == 403
