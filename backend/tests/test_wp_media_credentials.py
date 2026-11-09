"""Audit C19/C18: WordPress media upload must never fill missing credentials
from the server's WP_* env, never reach a private host and never echo the
upstream response body back to the caller."""
import asyncio
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import app.services.wp_media as wp_media


class _Handler(BaseHTTPRequestHandler):
    hits = []

    def do_POST(self):
        _Handler.hits.append((self.path, self.headers.get("Authorization")))
        body = b'{"secret":"INTERNAL-CANARY"}'
        self.send_response(401)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture()
def listener(monkeypatch):
    _Handler.hits = []
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    monkeypatch.setenv("WP_URL", url)
    monkeypatch.setenv("WP_USER", "global-user")
    monkeypatch.setenv("WP_APP_PASSWORD", "GLOBAL-DUMMY-PW")
    yield url
    srv.shutdown()


def _upload(**kw):
    return asyncio.run(wp_media.upload_to_wp_media(
        image_bytes=b"\x89PNG", filename="a.png", alt_text="a", index=0, **kw))


def test_missing_credentials_are_not_filled_from_env(listener):
    res = _upload(wp_url=listener)
    assert res.wp_id is None and res.error
    assert _Handler.hits == []


def test_empty_call_does_not_use_env_site(listener):
    res = _upload()
    assert res.wp_id is None
    assert _Handler.hits == []


def test_private_host_rejected_even_with_credentials(listener):
    res = _upload(wp_url=listener, wp_user="u", wp_password="p")
    assert res.wp_id is None and "không hợp lệ" in res.error
    assert _Handler.hits == []


@pytest.mark.parametrize("url", ["http://[::ffff:127.0.0.1]/", "http://0.0.0.0/", "file:///etc/passwd"])
def test_internal_and_non_http_urls_rejected(url):
    res = _upload(wp_url=url, wp_user="u", wp_password="p")
    assert res.wp_id is None and "không hợp lệ" in res.error
