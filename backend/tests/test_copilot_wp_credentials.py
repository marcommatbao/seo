"""Audit C06: copilot /wp/* must never pair the server's WP_* credentials with
a caller-chosen URL, never write to the global WP_SITE_URL on a caller's
behalf, and never reach a private host."""
import asyncio
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

import app.services.wordpress_client as wpc
from app.api.routes import copilot


class _Handler(BaseHTTPRequestHandler):
    hits = []

    def _any(self):
        _Handler.hits.append((self.command, self.path, self.headers.get("Authorization")))
        self.send_response(401)
        self.end_headers()

    do_GET = do_POST = do_PATCH = _any

    def log_message(self, *a):
        pass


@pytest.fixture()
def listener():
    _Handler.hits = []
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture()
def global_wp(monkeypatch, listener):
    fake = SimpleNamespace(
        WP_SITE_URL=listener, WP_USERNAME="global-user", WP_APP_PASSWORD="GLOBAL-DUMMY-PW",
        WP_SEO_PLUGIN="yoast", WP_MAX_AUTOFIX_PER_MIN=10,
    )
    monkeypatch.setattr(wpc, "get_settings", lambda: fake)
    return listener


async def _post(path, json):
    app = FastAPI()
    app.include_router(copilot.router, prefix="/api/v1/copilot")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        return await c.post(path, json=json)


def test_test_connection_does_not_send_global_credentials(global_wp):
    r = asyncio.run(_post("/api/v1/copilot/wp/test-connection",
                          {"site_url": global_wp + "/attacker", "username": "", "app_password": ""}))
    assert r.json()["connected"] is False
    assert _Handler.hits == []


def test_apply_fix_without_credentials_does_not_touch_global_site(global_wp):
    r = asyncio.run(_post("/api/v1/copilot/wp/apply-fix",
                          {"url": "https://example.com/p", "fix_type": "content", "new_content": "<p>x</p>"}))
    assert r.status_code == 400
    assert _Handler.hits == []


def test_apply_fix_rejects_private_site_even_with_credentials(global_wp):
    r = asyncio.run(_post("/api/v1/copilot/wp/apply-fix", {
        "url": "https://example.com/p", "fix_type": "content", "new_content": "<p>x</p>",
        "wp_site_url": global_wp, "wp_username": "u", "wp_app_password": "p",
    }))
    assert r.status_code == 400
    assert _Handler.hits == []


def test_undo_without_credentials_is_rejected(global_wp):
    r = asyncio.run(_post("/api/v1/copilot/wp/undo", {"post_id": 7, "field": "content"}))
    assert r.status_code == 400
    assert _Handler.hits == []


def test_client_requires_all_three_fields():
    with pytest.raises(ValueError):
        wpc.WordPressClient(site_url="https://8.8.8.8", username="u", app_password="")
