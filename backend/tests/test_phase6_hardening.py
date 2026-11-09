"""SaaS Phase 6 — cache theo khách (R5/T6), job CWV kiểm chủ (R6), hạn mức theo khách (R12),
xoá sạch dữ liệu khách (R15)."""
import asyncio
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

import app.infrastructure as infra
from app.models.account import DEFAULT_PLANS, Account, Plan
from app.models.database import Base

APP = Path(__file__).resolve().parents[1] / "app"


class _FakeRedis(dict):
    def get(self, k):
        return dict.get(self, k)

    def setex(self, k, ttl, v):
        self[k] = v

    def incr(self, k):
        self[k] = int(dict.get(self, k, 0)) + 1
        return self[k]

    def expire(self, k, ttl):
        return True


# ── T6: mọi khoá cache:… mang phạm vi khách hoặc website ────────────────

# Tệp được miễn — ghi rõ lý do.
T6_ALLOWED: dict[str, str] = {
    "services/account_purge.py": "mẫu SCAN để XOÁ khoá của chính khách bị xoá, không ghi cache",
}


def test_T6_cache_keys_are_tenant_scoped():
    bad = []
    for p in APP.rglob("*.py"):
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if not re.search(r"""f["']cache:""", line):
                continue
            if "cache_scope()" in line:  # workspace_id KHÔNG đủ: nhiều request để trống nó
                continue
            key = f"{p.relative_to(APP)}:{i}"
            if str(p.relative_to(APP)) not in T6_ALLOWED:
                bad.append(f"{key}: {line.strip()}")
    assert not bad, "khoá cache thiếu phạm vi khách:\n" + "\n".join(bad)


def test_cache_scope_follows_tenant():
    from app.core.credentials import cache_scope, tenant_scope
    assert cache_scope() == "ap"
    with tenant_scope(account_id=7):
        assert cache_scope() == "a7"


def test_keyword_cluster_cache_not_shared_between_tenants(monkeypatch):
    """Cùng danh sách từ khoá, không chọn website: khách B KHÔNG đọc được kết quả của khách A."""
    from app.core.credentials import tenant_scope
    from app.services import keyword_intelligence as ki
    r = _FakeRedis()
    monkeypatch.setattr(infra, "get_redis", lambda: r)
    keys = []
    real_get = r.get

    def spy_get(k):
        keys.append(k)
        return real_get(k)
    r.get = spy_get
    req = SimpleNamespace(keywords=["seo", "backlink"], workspace_id=None, domain=None)
    for acc in (2, 3):
        with tenant_scope(account_id=acc):
            try:
                asyncio.run(ki.cluster_keywords(req))
            except Exception:
                pass  # chỉ cần thấy khoá cache được tra
    cache_keys = [k for k in keys if k.startswith("cache:kw_cluster:")]
    assert len(cache_keys) == 2 and cache_keys[0] != cache_keys[1]
    assert ":a2:" in cache_keys[0] and ":a3:" in cache_keys[1]


# ── R6: kết quả job CWV chỉ cho khách tạo job ───────────────────────────

def test_cwv_job_result_only_for_owner(monkeypatch):
    from app.api.routes import seo_audit
    from app.core.credentials import tenant_scope
    import app.services.cwv_service as cwv
    r = _FakeRedis()
    monkeypatch.setattr(infra, "get_redis", lambda: r)

    async def fake_fetch(url, strategy):
        return {"score": 90}
    monkeypatch.setattr(cwv, "fetch_cwv", fake_fetch)

    async def go():
        with tenant_scope(account_id=2):
            job = await seo_audit.start_cwv_job(url="https://a.example", strategy="mobile")
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            own = await seo_audit.get_cwv_job_result(job["job_id"])
        with tenant_scope(account_id=3):
            with pytest.raises(HTTPException) as e:
                await seo_audit.get_cwv_job_result(job["job_id"])
        return own, e.value.status_code
    own, other = asyncio.run(go())
    assert own["status"] in ("running", "done") and "owner" not in own
    assert other == 404


# ── R12: hạn mức việc nặng theo KHÁCH (cộng mọi thành viên) ─────────────

def test_account_quota_counts_whole_account(monkeypatch):
    from app.core.credentials import tenant_scope
    from app.core.rate_limiter import enforce_account_quota
    r = _FakeRedis()
    monkeypatch.setattr(infra, "get_redis", lambda: r)
    with tenant_scope(account_id=2):
        enforce_account_quota("audit_start", limit=2, window_seconds=3600)
        enforce_account_quota("audit_start", limit=2, window_seconds=3600)
        with pytest.raises(HTTPException) as e:
            enforce_account_quota("audit_start", limit=2, window_seconds=3600)
    assert e.value.status_code == 429 and e.value.detail["code"] == "ACCOUNT_RATE_LIMITED"
    with tenant_scope(account_id=3):  # khách khác không bị ảnh hưởng
        enforce_account_quota("audit_start", limit=2, window_seconds=3600)
    with tenant_scope(account_id=1):  # nội bộ Mắt Bão không tính
        for _ in range(5):
            enforce_account_quota("audit_start", limit=2, window_seconds=3600)


# ── R15: xoá sạch dữ liệu khách ─────────────────────────────────────────

@pytest.fixture()
def pdb(tmp_path, monkeypatch):
    import app.main  # noqa: F401
    import app.models.database as database
    engine = create_engine(f"sqlite:///{tmp_path}/p.db")

    @event.listens_for(engine, "connect")
    def _fk_on(conn, _):  # SQLite mặc định không kiểm khoá ngoại — bật để bắt sai thứ tự xoá
        conn.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(database, "SessionLocal", Session)
    s = Session()
    from app.models.auth import User
    from app.models.seo_audit import AuditIssue, AuditPageResult, AuditSession
    from app.models.tenant_credential import TenantCredential
    from app.models.workspace import Workspace
    s.add_all([Plan(**p) for p in DEFAULT_PLANS])
    s.commit()
    s.add_all([
        Account(id=1, name="MB", slug="mb", status="active", plan_code="internal", allow_env_fallback=True),
        Account(id=7, name="Khách", slug="khach-7", status="suspended", plan_code="starter"),
        Account(id=8, name="Khác", slug="khac-8", status="trial", plan_code="starter"),
    ])
    s.flush()
    for wid, acc in ((10, 1), (70, 7), (71, 7), (80, 8)):
        s.add(Workspace(id=wid, account_id=acc, name=f"w{wid}", site_url=f"https://w{wid}.example"))
    for uid, acc in ((100, 1), (700, 7), (800, 8)):
        s.add(User(id=uid, email=f"u{uid}@x.vn", display_name="u", password_hash="x", role="admin",
                   account_id=acc, workspace_ids=[], is_active=True))
    s.flush()
    for sid, wid in ((1, 10), (2, 70), (3, 80)):
        s.add(AuditSession(id=sid, workspace_id=wid, site_url=f"https://w{wid}.example", status="done"))
        s.flush()
        s.add(AuditPageResult(id=sid, session_id=sid, workspace_id=wid, url=f"https://w{wid}.example/"))
        s.flush()
        s.add(AuditIssue(session_id=sid, page_id=sid, workspace_id=wid, issue_type="x", severity="low",
                         category="x", title="t"))
    s.add(TenantCredential(account_id=7, provider="gemini", secret="k", fingerprint="f"))
    # Bảng con CHỈ nối qua khoá ngoại (không có workspace_id/account_id/user_id)
    from app.models.article import Article, SerpScoreHistory
    for aid, wid in (("art-mb", 10), ("art-k", 70)):
        s.add(Article(id=aid, workspace_id=wid, title=aid, status="draft"))
    s.flush()
    s.add_all([SerpScoreHistory(article_id="art-mb", score=1), SerpScoreHistory(article_id="art-k", score=2)])
    s.commit()
    yield s
    s.close()


def _count(s):
    from app.models.auth import User
    from app.models.seo_audit import AuditIssue, AuditPageResult, AuditSession
    from app.models.workspace import Workspace
    return {m.__name__: s.query(m).count() for m in (Workspace, User, AuditSession, AuditPageResult, AuditIssue)}


def test_purge_dry_run_counts_only_target_account(pdb):
    from app.services.account_purge import plan_purge
    before = _count(pdb)
    plan = plan_purge(pdb, 7)
    assert plan["workspaces"] == 2 and plan["users"] == 1 and "accounts" not in plan  # giữ bia mộ
    assert plan["audit_sessions"] == 1 and plan["audit_page_results"] == 1 and plan["audit_issues"] == 1
    assert plan["tenant_credentials"] == 1
    assert plan["articles"] == 1 and plan["serp_score_history"] == 1    # theo chuỗi khoá ngoại
    assert _count(pdb) == before                                   # chạy thử không xoá gì


def test_purge_refuses_internal_active_and_wrong_slug(pdb):
    from app.services.account_purge import PurgeRefused, purge
    with pytest.raises(PurgeRefused):
        purge(pdb, 1, confirm_slug="mb")
    with pytest.raises(PurgeRefused):
        purge(pdb, 8, confirm_slug="khac-8")                       # đang dùng thử
    with pytest.raises(PurgeRefused):
        purge(pdb, 7, confirm_slug="sai")


def test_purge_removes_tenant_and_keeps_others(pdb):
    from app.services.account_purge import plan_purge, purge
    done = purge(pdb, 7, confirm_slug="khach-7")
    assert sum(v for k, v in done.items() if k != "redis_keys") >= 8
    pdb.expire_all()
    tomb = pdb.get(Account, 7)
    assert tomb is not None and tomb.status == "closed" and tomb.slug == "khach-7"   # bia mộ
    assert plan_purge(pdb, 7) == {}                                # không sót dòng nào
    left = _count(pdb)
    assert left == {"Workspace": 2, "User": 2, "AuditSession": 2, "AuditPageResult": 2, "AuditIssue": 2}
    assert pdb.get(Account, 1) is not None and pdb.get(Account, 8) is not None
    from app.models.article import SerpScoreHistory
    assert [h.article_id for h in pdb.query(SerpScoreHistory).all()] == ["art-mb"]


def test_purge_cli_dry_run_by_default(pdb, capsys):
    from app.services.account_purge import main
    assert main(["--account", "7"]) == 0
    assert "chạy thử" in capsys.readouterr().out
    assert pdb.get(Account, 7) is not None


# ── Không lưu bí mật của khách khi chưa bật mã hoá ──────────────────────

def test_tenant_secret_refused_without_encryption(monkeypatch):
    from app.core import key_manager as km
    monkeypatch.setattr(km.key_manager, "_cipher", None)
    with pytest.raises(HTTPException) as e:
        km.require_encryption_for(7)
    assert e.value.status_code == 503 and e.value.detail["code"] == "ENCRYPTION_NOT_CONFIGURED"
    km.require_encryption_for(1)        # nội bộ: giữ hành vi cũ
    km.require_encryption_for(None)


def test_google_upsert_refused_without_encryption(pdb, monkeypatch):
    from app.core import key_manager as km
    from app.integrations import google_connection as gc
    from app.models.google_connection import GoogleConnection
    monkeypatch.setattr(km.key_manager, "_cipher", None)
    with pytest.raises(HTTPException) as e:
        gc.upsert_connection(pdb, account_id=8, user_id=800, claims={"sub": "g1", "email": "a@b.vn"},
                             tokens={"access_token": "at", "refresh_token": "rt", "scope": ""})
    assert e.value.status_code == 503
    assert pdb.query(GoogleConnection).count() == 0



def test_purge_cli_loads_every_model_in_a_fresh_process(tmp_path):
    """Chạy CLI riêng lẻ (không import app.main) phải thấy ĐỦ bảng như app — bản đầu chỉ
    thấy ~9 bảng nên dry-run báo thiếu và --execute bỏ sót dữ liệu khách."""
    import os
    import subprocess
    import sys
    import app.main  # noqa: F401
    from app.models.database import Base
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{tmp_path}/c.db"}
    out = subprocess.run([sys.executable, "-c",
                          "from app.services.account_purge import load_all_models; print(load_all_models())"],
                         cwd=str(APP.parent), env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    assert int(out.stdout.strip().splitlines()[-1]) == len(Base.metadata.tables)


def test_purge_keeps_rows_on_other_tenant_websites(pdb):
    """Nhật ký do user của khách ghi trên website NỘI BỘ (vd khi được hỗ trợ) không bị xoá;
    khoá ngoại ON DELETE SET NULL không kéo theo dòng của người khác."""
    from app.models.audit_log import AuditLog
    from app.models.template import RolloutJob, WorkspaceTemplate
    from app.services.account_purge import purge
    pdb.add(AuditLog(user_id=700, workspace_id=10, action="X"))
    pdb.add(AuditLog(user_id=700, workspace_id=70, action="Y"))
    tpl = WorkspaceTemplate(workspace_id=70, name="t")
    pdb.add(tpl)
    pdb.flush()
    pdb.add(RolloutJob(workspace_id=10, template_id=tpl.id, name="rollout"))
    pdb.commit()
    purge(pdb, 7, confirm_slug="khach-7")
    pdb.expire_all()
    assert [a.action for a in pdb.query(AuditLog).all()] == ["X"]
    assert pdb.query(RolloutJob).count() == 1


def test_purge_revokes_and_deletes_legacy_token_files(pdb, monkeypatch):
    from app.core import key_manager as km
    from app.services import account_purge
    revoked, deleted = [], []
    monkeypatch.setattr(km.key_manager, "_try_load", lambda ws: {"refresh_token": f"rt{ws}"} if ws == 70 else None)
    monkeypatch.setattr(km.key_manager, "delete_token", lambda ws: deleted.append(ws) or True)

    async def fake_revoke(token):
        revoked.append(token)
    monkeypatch.setattr(account_purge, "_revoke_token", fake_revoke)
    done = asyncio.run(account_purge.revoke_google(pdb, 7))
    assert revoked == ["rt70"] and sorted(deleted) == [70, 71] and done == ["token_file:ws70"]


def test_purge_cleans_tenant_redis_keys(pdb, monkeypatch):
    from app.services.account_purge import purge

    class R(dict):
        def scan_iter(self, match, count=None):
            import fnmatch
            return [k for k in list(self) if fnmatch.fnmatch(k, match)]

        def delete(self, k):
            return 1 if self.pop(k, None) is not None else 0
    r = R({"rank_scan:70:last": 1, "cache:kw_cluster:a7:0:x": 1, "rank_scan:10:last": 1,
           "cache:kw_cluster:a8:0:x": 1, "quota:audit_start:a7:1": 1})
    monkeypatch.setattr(infra, "get_redis", lambda: r)
    done = purge(pdb, 7, confirm_slug="khach-7")
    assert done["redis_keys"] == 3
    assert sorted(r) == ["cache:kw_cluster:a8:0:x", "rank_scan:10:last"]


def test_purge_cli_refuses_internal_even_in_dry_run(pdb, capsys):
    from app.services.account_purge import main
    assert main(["--account", "1"]) == 2
    assert "TỪ CHỐI" in capsys.readouterr().out


def test_encrypted_columns_refuse_plaintext_for_tenant(pdb, monkeypatch):
    """Mọi cột EncryptedString (mật khẩu WP, token Telegram...) — không chỉ kho khoá API."""
    from app.core import key_manager as km
    from app.core.credentials import tenant_scope
    from app.models.workspace import Workspace
    monkeypatch.setattr(km.key_manager, "_cipher", None)
    ws = pdb.get(Workspace, 80)
    with tenant_scope(account_id=8):
        ws.telegram_bot_token = "123:abc"
        with pytest.raises(Exception) as e:          # SQLAlchemy bọc HTTPException trong StatementError
            pdb.commit()
    assert "ENCRYPTION_NOT_CONFIGURED" in str(e.value)
    pdb.rollback()
    ws = pdb.get(Workspace, 10)              # nội bộ: giữ hành vi cũ
    ws.telegram_bot_token = "123:abc"
    pdb.commit()


def test_gemini_prompt_cache_is_per_key(monkeypatch):
    from app.config import get_settings
    from app.core.credentials import tenant_scope
    from app.services import content_engine as ce
    monkeypatch.setattr(ce, "_system_cache", {})
    created = []

    class Caches:
        async def create(self, model, config):
            created.append(get_settings().GEMINI_API_KEY)
            return SimpleNamespace(name=f"cachedContents/{len(created)}")
    client = SimpleNamespace(aio=SimpleNamespace(caches=Caches()))
    import app.core.credentials as cred
    keys = {2: "AIzaKhachHai-0000000000000000000000", 3: "AIzaKhachBa-00000000000000000000000"}
    real = cred.resolve_field
    monkeypatch.setattr(cred, "resolve_field",
                        lambda name, env: keys.get(cred.current_account_id(), env) if name == "GEMINI_API_KEY" else real(name, env))
    names = []
    for acc in (2, 3, 2):
        with tenant_scope(account_id=acc):
            names.append(asyncio.run(ce._get_or_create_system_cache(client, "m", "sys", "2026-10-14")))
    assert names == ["cachedContents/1", "cachedContents/2", "cachedContents/1"]


def test_statement_error_with_http_cause_returns_original_status():
    from sqlalchemy.exc import StatementError
    import app.main as main
    exc = StatementError("x", "UPDATE", {}, HTTPException(503, {"code": "ENCRYPTION_NOT_CONFIGURED"}))
    resp = asyncio.run(main._statement_error_handler(None, exc))
    assert resp.status_code == 503 and b"ENCRYPTION_NOT_CONFIGURED" in resp.body
    resp = asyncio.run(main._statement_error_handler(None, StatementError("x", "UPDATE", {}, ValueError("boom"))))
    assert resp.status_code == 500 and b"boom" not in resp.body
