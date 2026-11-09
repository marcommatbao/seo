"""Audit C04: robots-fix / redirect-trace / agent-readiness fetches must not
reach loopback or private hosts, directly or via a redirect."""
import asyncio
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest
from fastapi import FastAPI

from app.middleware.auth_middleware import get_current_active_user, require_workspace_access
from app.api.routes import seo_audit

SECRET = "INTERNAL-ONLY-MARKER"


class _Handler(BaseHTTPRequestHandler):
    hits = []

    def do_GET(self):
        _Handler.hits.append(self.path)
        if self.path.startswith("/robots.txt"):
            self.send_response(302)
            self.send_header("Location", "/internal/admin")
            self.end_headers()
            return
        body = SECRET.encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture()
def internal_server():
    _Handler.hits = []
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


class _User:
    id = 1
    role = "editor"
    workspace_ids = [1]
    is_active = True


def _app():
    app = FastAPI()
    app.include_router(seo_audit.router, prefix="/api/v1/seo-audit")
    app.dependency_overrides[require_workspace_access] = lambda: 1
    app.dependency_overrides[get_current_active_user] = lambda: _User()
    return app


async def _post(path, json):
    transport = httpx.ASGITransport(app=_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        return await c.post(path, json=json)


def test_robots_fix_does_not_read_internal_host(internal_server):
    r = asyncio.run(_post("/api/v1/seo-audit/robots-fix?workspace_id=1", {"site_url": internal_server}))
    assert r.status_code == 200
    body = r.json()
    assert body["fetch_ok"] is False
    assert SECRET not in r.text
    assert _Handler.hits == []


def test_robots_fix_rejects_non_http_scheme():
    r = asyncio.run(_post("/api/v1/seo-audit/robots-fix?workspace_id=1", {"site_url": "file:///etc/passwd"}))
    assert r.status_code == 400


def test_redirect_trace_does_not_reach_internal_host(internal_server):
    r = asyncio.run(_post("/api/v1/seo-audit/redirect-trace", {"url": internal_server + "/x"}))
    assert SECRET not in r.text
    assert _Handler.hits == []
