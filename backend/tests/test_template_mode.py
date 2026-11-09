"""Phase 7 — bản template Vibe Host: khách tự cài vào tài khoản Vibe Host của họ."""
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.infrastructure as infra
from app.models.database import Base

BACKEND = Path(__file__).resolve().parents[1]


def _template(monkeypatch, on=True):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "DEPLOY_MODE", "template" if on else "saas", raising=False)


def _run_py(code: str, tmp_path, **env) -> str:
    e = {**os.environ, "DATABASE_URL": f"sqlite:///{tmp_path}/t.db", "JWT_SECRET_KEY": "x", **env}
    out = subprocess.run([sys.executable, "-c", code], cwd=str(BACKEND), env=e,
                         capture_output=True, text=True, timeout=180)
    assert out.returncode == 0, out.stderr[-3000:]
    return out.stdout.strip().splitlines()[-1]


def test_template_mode_does_not_mount_signup_console_or_billing(tmp_path):
    # FastAPI 0.143 lồng router (_IncludedRouter) → đọc danh sách đường từ OpenAPI
    code = "import json, app.main as m; print(json.dumps(sorted(m.app.openapi()['paths'])))"
    tpl = set(json.loads(_run_py(code, tmp_path, DEPLOY_MODE="template")))
    saas = set(json.loads(_run_py(code, tmp_path, DEPLOY_MODE="saas")))
    for p in ("/api/v1/signup", "/api/v1/admin/accounts", "/api/v1/billing/webhook"):
        assert any(r.startswith(p) for r in saas), p
        assert not any(r.startswith(p) for r in tpl), p
    assert any(r.startswith("/api/v1/account") for r in tpl)       # trang tài khoản vẫn có
    assert "/api/v1/health/self" in tpl


def test_platform_postgres_url_is_normalized(tmp_path):
    code = "import app.models.database as d; print(d.DATABASE_URL)"
    e = {**os.environ, "DATABASE_URL": "postgres://u:p@h:5432/db", "JWT_SECRET_KEY": "x"}
    out = subprocess.run([sys.executable, "-c", code], cwd=str(BACKEND), env=e,
                         capture_output=True, text=True, timeout=120)
    assert out.stdout.strip().splitlines()[-1] == "postgresql://u:p@h:5432/db"


def test_template_admin_password_not_reset_on_every_boot(tmp_path, monkeypatch):
    """Khách đổi mật khẩu trên giao diện; ADMIN_INITIAL_PASSWORD vẫn còn trong biến (không
    gỡ được bằng công cụ AI) → bản template KHÔNG được trả về mật khẩu cũ khi khởi động lại."""
    import app.main  # noqa: F401
    from app.config import get_settings
    from app.models.auth import User
    from app.services.auth_service import AuthService
    engine = create_engine(f"sqlite:///{tmp_path}/a.db")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    monkeypatch.setattr(get_settings(), "ADMIN_INITIAL_PASSWORD", "matkhau-ban-dau", raising=False)
    monkeypatch.setattr(get_settings(), "ADMIN_EMAIL", "chu@congty.vn", raising=False)
    _template(monkeypatch)
    AuthService.auto_create_admin(db)
    admin = db.query(User).filter(User.role == "superadmin").one()
    admin.password_hash = AuthService.get_password_hash("matkhau-moi-cua-khach")
    db.commit()
    AuthService.auto_create_admin(db)                   # khởi động lại
    db.refresh(admin)
    assert AuthService.verify_password("matkhau-moi-cua-khach", admin.password_hash)
    _template(monkeypatch, on=False)                   # bản SaaS giữ hành vi cũ (đồng bộ theo biến)
    AuthService.auto_create_admin(db)
    db.refresh(admin)
    assert AuthService.verify_password("matkhau-ban-dau", admin.password_hash)
    db.close()


def test_template_admin_mfa_encouraged_not_forced(monkeypatch):
    from app.middleware.auth_middleware import require_mfa_if_admin
    su = SimpleNamespace(role="superadmin", mfa_enabled=False, account_id=None, _session_amr=())
    _template(monkeypatch)
    assert require_mfa_if_admin(su) is su
    _template(monkeypatch, on=False)
    with pytest.raises(HTTPException):
        require_mfa_if_admin(su)


def test_template_never_stores_secrets_unencrypted(monkeypatch):
    """Ở bản template account 1 là CHÍNH KHÁCH — không được miễn như 'nội bộ Mắt Bão'."""
    from app.core import key_manager as km
    monkeypatch.setattr(km.key_manager, "_cipher", None)
    _template(monkeypatch)
    for acc in (1, None):
        with pytest.raises(HTTPException):
            km.require_encryption_for(acc)
    _template(monkeypatch, on=False)
    km.require_encryption_for(1)


def test_self_report_only_booleans_and_heartbeats(monkeypatch):
    from app.config import get_settings
    from app.services import heartbeat

    class R(dict):
        def set(self, k, v, ex=None):
            self[k] = v

        def get(self, k):
            return dict.get(self, k)

        def ping(self):
            return True
    r = R()
    monkeypatch.setattr(infra, "get_redis", lambda: r)
    monkeypatch.setattr(get_settings(), "SMTP_HOST", "smtp.bi-mat.example", raising=False)
    monkeypatch.setattr(get_settings(), "SMTP_FROM", "a@b.vn", raising=False)
    monkeypatch.setattr(get_settings(), "GSC_CLIENT_SECRET", "GOCSPX-bi-mat-khong-duoc-lo", raising=False)
    rep = heartbeat.self_report()
    assert rep["background"]["worker"]["alive"] is False          # chưa có nhịp tim
    heartbeat.beat("worker")
    heartbeat.beat("scheduler")
    rep = heartbeat.self_report()
    assert rep["background"]["worker"]["alive"] is True and rep["checks"]["smtp"] is True
    body = json.dumps(rep)
    assert "bi-mat" not in body and "smtp." not in body               # không lộ giá trị cấu hình
    assert all(isinstance(v, bool) for v in rep["checks"].values())


def test_template_dockerfile_and_env_example_agree():
    """Biến bắt buộc khai trong template.json == dòng TÊN= trống trong env.example."""
    tdir = BACKEND.parent / "deploy" / "vibehost-template"
    manifest = json.loads((tdir / "template.json").read_text(encoding="utf-8"))
    required = [ln.split("=")[0] for ln in (tdir / "env.example").read_text(encoding="utf-8").splitlines()
                if ln and not ln.startswith("#") and ln.endswith("=")]
    assert sorted(required) == sorted(manifest["env_required"])
    df = (tdir / "Dockerfile").read_text(encoding="utf-8")
    assert "NEXT_PUBLIC_DEPLOY_MODE=template" in df and "DEPLOY_MODE=template" in df
    assert f"EXPOSE {manifest['source']['port']}" in df


def test_frontend_has_no_hardcoded_localhost_api():
    """Bản template không biết trước tên miền → mọi lời gọi API phải là đường tương đối."""
    src = BACKEND.parent / "frontend" / "src"
    bad = [str(p.relative_to(src)) for p in src.rglob("*.ts*")
           if 'NEXT_PUBLIC_API_URL || "http://localhost:8000"' in p.read_text(encoding="utf-8")
           or '|| "http://localhost:8000"' in p.read_text(encoding="utf-8")]
    assert not bad, bad
