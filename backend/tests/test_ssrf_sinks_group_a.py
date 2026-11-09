"""Audit group A (C17, C29–C34, C46, C12, C24): every feature that fetches a
tenant-supplied URL must refuse loopback / private targets (directly or via
a redirect), curl must not accept non-http schemes, and PDF generators must
not parse caller text as reportlab markup."""
import asyncio
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

HITS = []


class _H(BaseHTTPRequestHandler):
    def _any(self):
        HITS.append(self.path)
        if self.path.startswith("/redir"):
            self.send_response(302)
            self.send_header("Location", "/internal")
            self.end_headers()
            return
        body = b"<html><title>INTERNAL</title><a href='/'>x</a> ops@corp.test 0901234567</html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_HEAD = do_POST = _any

    def log_message(self, *a):
        pass


@pytest.fixture()
def internal():
    HITS.clear()
    srv = HTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def run(coro):
    return asyncio.run(coro)


def test_contact_finder_blocks_internal(internal):
    from app.services.contact_finder import ContactFinderService
    res = run(ContactFinderService().find_contacts(internal + "/internal?"))
    assert not res.get("emails")
    assert HITS == []


def test_serp_scraper_blocks_internal(internal):
    from app.services.serp_scraper import scrape_competitors
    pages = run(scrape_competitors([internal + "/redir", internal + "/internal"]))
    assert all(p.error for p in pages)
    assert HITS == []


def test_link_spider_blocks_internal(internal):
    from app.services.link_spider import check_single_backlink
    res = run(check_single_backlink(source_url=internal + "/redir", target_url=""))
    assert res.get("anchor_text") in (None, "")
    assert HITS == []


def test_sitemap_crawler_blocks_internal(internal):
    from app.services.sitemap_crawler import detect_and_get_urls
    assert run(detect_and_get_urls(internal)) == []
    assert HITS == []


def test_index_check_blocks_internal(internal):
    from app.services.index_manager import IndexManager
    from app.schemas.index_mgr import URLType
    res = run(IndexManager()._check_single_url(internal + "/internal", URLType.FRIENDLY, set(), "t"))
    assert "Canonical" not in (res.reason or "")
    assert HITS == []


def test_workflow_http_get_blocks_internal_and_redirects(internal):
    from app.services.workflow_engine import _http_get
    status, _, body = run(_http_get(internal + "/redir"))
    assert status == 0 and "INTERNAL" not in body
    assert HITS == []


@pytest.mark.parametrize("url", ["file:///etc/passwd#", "gopher://127.0.0.1:6379/_x#", "http://127.0.0.1:1/"])
def test_wp_publisher_refuses_non_public_urls(url, monkeypatch):
    import subprocess
    from app.services import wp_publisher
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: calls.append(a) or None)
    assert run(wp_publisher.fetch_wp_categories(url, "u", "p")) == []
    res = run(wp_publisher.publish_to_wordpress(url, "u", "p", title="t", html_content="<p>x</p>"))
    assert res.success is False
    assert calls == []


def test_curl_commands_restrict_protocols():
    import inspect
    from app.services import wp_publisher
    src = inspect.getsource(wp_publisher)
    assert src.count('"curl", "-s", "-k", "--proto", "=http,https", "--proto-redir", "=http,https",') == 4
    assert src.count('"curl", "-s", "-k",\n') == 0


def test_workspace_url_rejects_non_http_scheme():
    from fastapi import HTTPException
    from app.api.routes.workspace import _normalize_url_field
    assert _normalize_url_field("matbao.in") == "https://matbao.in"
    for bad in ("file:///etc/passwd", "gopher://127.0.0.1:6379/_x"):
        with pytest.raises(HTTPException):
            _normalize_url_field(bad)


def test_report_pdf_does_not_parse_injected_img(internal):
    pytest.importorskip("reportlab")
    from app.services.report_generator import generate_seo_report
    pdf = generate_seo_report({
        "title": f'<img src="{internal}/ssrf" width="10" height="10"/>',
        "recommendations": [f'<img src="{internal}/rec"/>'],
        "top_keywords": [{"keyword": "<b>k</b>", "position": 1, "clicks": 1, "impressions": 1, "ctr": 1}],
    }, brand={"company_name": "<i>A</i>", "client_name": f'<img src="{internal}/c"/>'})
    assert pdf[:4] == b"%PDF"
    assert HITS == []


def test_citation_optimizer_and_audit_pdf_are_guarded():
    # Behavioural tests need a DB + Gemini (C29) or a full audit session (C12);
    # pin the guard in source so it cannot silently disappear.
    import inspect
    from app.services.ai_defense_service import CitationOptimizerService
    from app.services.audit_export import AuditExporter
    assert "block_private_targets" in inspect.getsource(CitationOptimizerService.analyze_url)
    pdf_src = inspect.getsource(AuditExporter.export_pdf)
    assert "Paragraph(site_url," not in pdf_src
    assert "self._safe(site_url)" in pdf_src
