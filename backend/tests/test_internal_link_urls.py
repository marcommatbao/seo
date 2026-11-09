"""
Regression tests for Internal Link Automation URL handling.

Every case here comes from a real defect found on matbao.in (19-09-2026), where
the same article exists under three URLs:

    CMS permalink   https://image-wp.matbao.in/<slug>/
    public page     https://matbao.in/articles/<slug>
    legacy indexed  https://matbao.in/<slug>/          (still in GSC, now 404)

The feature compared those as plain strings, so every URL check silently did
nothing and it proposed 404 targets to inject into published articles.

Run:
    cd backend && python -m pytest tests/test_internal_link_urls.py -v

No network: HTTP liveness is stubbed, so these stay deterministic.
"""

import asyncio
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.services.internal_link_discovery as ild
from app.services.internal_link_discovery import link_discovery as D
from app.services.public_url import (
    build_public_url,
    extract_slug,
    is_definitely_missing,
    is_http_url,
    normalize_url,
    to_public_url,
)

PATTERN = "https://matbao.in/articles/{slug}"
SLUG = "bang-can-doi-so-phat-sinh"
CMS = f"https://image-wp.matbao.in/{SLUG}/"
PUBLIC = f"https://matbao.in/articles/{SLUG}"
LEGACY = f"https://matbao.in/{SLUG}/"
BOGUS = "https://matbao.in/articles/khong-ton-tai-abcxyz"

POSTS = [
    {
        "id": 1, "title": "Bảng cân đối số phát sinh", "slug": SLUG,
        "wp_link": CMS, "url": PUBLIC, "categories": [7, 11],
        "content_text": "", "content_html": "",
    },
    {
        "id": 2, "title": "Bài khác", "slug": "bai-khac",
        "wp_link": "https://image-wp.matbao.in/bai-khac/",
        "url": "https://matbao.in/articles/bai-khac", "categories": [10],
        "content_text": "", "content_html": "",
    },
]


def _stub_liveness(monkeypatch, table, default=(False, 404)):
    """Replace the HTTP check with a lookup table keyed by normalized URL."""
    lookup = {normalize_url(k): v for k, v in table.items()}

    async def fake(url, client=None, timeout=12.0):
        return lookup.get(normalize_url(url), default)

    monkeypatch.setattr(ild, "check_url_alive", fake)


def _no_soft_404(monkeypatch):
    async def fake(self, url, client):
        return False
    monkeypatch.setattr(ild.InternalLinkDiscovery, "_path_soft_404s", fake)


class TestPublicUrlHelpers:
    def test_keyword_is_not_a_url(self):
        # The Keyword Intel "Bơm Link" button used to send this as target_url.
        assert is_http_url("hóa đơn điện tử") is False
        assert is_http_url("/articles/abc") is False
        assert is_http_url("https://matbao.in/a") is True

    def test_slug_is_the_same_across_all_three_forms(self):
        assert extract_slug(CMS) == SLUG
        assert extract_slug(PUBLIC) == SLUG
        assert extract_slug(LEGACY) == SLUG

    def test_normalize_ignores_case_trailing_slash_and_query(self):
        assert normalize_url("https://Site.vn/a/") == normalize_url("https://site.vn/a?utm=x")
        assert normalize_url("https://site.vn/a") != normalize_url("https://site.vn/b")

    def test_pattern_maps_cms_url_to_public_url(self):
        assert build_public_url(PATTERN, SLUG) == PUBLIC
        assert to_public_url(PATTERN, CMS) == PUBLIC

    def test_plain_wordpress_site_is_left_alone(self):
        # No pattern configured = behave exactly as before.
        assert to_public_url(None, CMS) == CMS
        assert build_public_url(None, SLUG) is None
        assert build_public_url("https://x.vn/no-token", SLUG) is None

    def test_only_404_and_410_prove_absence(self):
        assert is_definitely_missing(404) is True
        assert is_definitely_missing(410) is True
        # These mean "could not look", not "gone".
        for code in (0, 403, 429, 500, 503):
            assert is_definitely_missing(code) is False


class TestMatchPost:
    def test_matches_every_url_form(self):
        for form in (CMS, PUBLIC, LEGACY):
            assert D._match_post(POSTS, form) is POSTS[0], form

    def test_no_false_match(self):
        assert D._match_post(POSTS, "https://matbao.in/articles/khac-han") is None
        assert D._match_post(POSTS, "") is None


class TestDuplicateLinkGuard:
    def test_detects_a_link_written_in_a_different_form(self):
        variants = D._target_variants(PUBLIC, LEGACY, CMS)
        for href in (CMS, PUBLIC, LEGACY):
            html = f'<p>xem <a href="{href}">ở đây</a></p>'
            assert D._has_existing_link(html, variants) is True, href

    def test_does_not_fire_on_a_different_page(self):
        variants = D._target_variants(PUBLIC, LEGACY, CMS)
        html = '<p><a href="https://matbao.in/articles/bai-khac">khác</a></p>'
        assert D._has_existing_link(html, variants) is False


class TestResolveTarget:
    def test_legacy_404_is_repointed_to_the_public_url(self, monkeypatch):
        _stub_liveness(monkeypatch, {PUBLIC: (True, 200), LEGACY: (False, 404)})
        _no_soft_404(monkeypatch)
        url, _note = asyncio.run(D._resolve_target_url(LEGACY, POSTS, PATTERN))
        assert url == PUBLIC

    def test_a_keyword_is_refused(self):
        url, note = asyncio.run(D._resolve_target_url("hóa đơn điện tử", POSTS, PATTERN))
        assert url is None
        assert "không hợp lệ" in note

    def test_soft_404_without_wordpress_evidence_is_refused(self, monkeypatch):
        # Site answers 200 for a URL that cannot exist — a 200 proves nothing.
        _stub_liveness(monkeypatch, {BOGUS: (True, 200)}, default=(True, 200))

        async def lying(self, url, client):
            return True
        monkeypatch.setattr(ild.InternalLinkDiscovery, "_path_soft_404s", lying)

        url, note = asyncio.run(D._resolve_target_url(BOGUS, POSTS, PATTERN))
        assert url is None
        assert "soft 404" in note

    def test_live_landing_page_is_left_untouched(self, monkeypatch):
        landing = "https://matbao.in/hoa-don-dien-tu"
        _stub_liveness(monkeypatch, {landing: (True, 200)})
        _no_soft_404(monkeypatch)
        url, _ = asyncio.run(D._resolve_target_url(landing, POSTS, PATTERN))
        assert url == landing

    def test_site_we_cannot_inspect_is_not_refused(self, monkeypatch):
        # 403 / timeout must not be read as "dead" — that would break every
        # workspace behind a bot-protecting edge.
        for code in (403, 0, 500):
            _stub_liveness(monkeypatch, {}, default=(False, code))
            _no_soft_404(monkeypatch)
            url, _ = asyncio.run(
                D._resolve_target_url("https://blocked.example/bai", [], None)
            )
            assert url == "https://blocked.example/bai", code

    def test_a_real_404_is_refused(self, monkeypatch):
        _stub_liveness(monkeypatch, {}, default=(False, 404))
        _no_soft_404(monkeypatch)
        url, note = asyncio.run(
            D._resolve_target_url("https://x.example/da-xoa", [], None)
        )
        assert url is None
        assert "không còn tồn tại" in note


class TestApplyGate:
    """The last check before a link is written into a published article."""

    def test_keyword_never_reaches_wordpress(self):
        url, note = asyncio.run(D._verify_apply_target("chỉ là từ khóa", PATTERN))
        assert url is None
        assert "không phải URL hợp lệ" in note

    def test_dead_target_is_repointed_using_wordpress_evidence(self, monkeypatch):
        _stub_liveness(monkeypatch, {PUBLIC: (True, 200), LEGACY: (False, 404)})
        _no_soft_404(monkeypatch)

        async def found(site_url, post_url, auth):
            return 1
        monkeypatch.setattr(ild.InternalLinkDiscovery, "_find_wp_post_id", staticmethod(found))

        url, _ = asyncio.run(
            D._verify_apply_target(LEGACY, PATTERN, "https://image-wp.matbao.in", ("u", "p"))
        )
        assert url == PUBLIC

    def test_dead_target_with_no_wordpress_post_is_blocked(self, monkeypatch):
        _stub_liveness(monkeypatch, {}, default=(False, 404))
        _no_soft_404(monkeypatch)

        async def missing(site_url, post_url, auth):
            return None
        monkeypatch.setattr(ild.InternalLinkDiscovery, "_find_wp_post_id", staticmethod(missing))

        url, note = asyncio.run(
            D._verify_apply_target(LEGACY, PATTERN, "https://image-wp.matbao.in", ("u", "p"))
        )
        assert url is None
        assert "Chưa chèn" in note
        # The note must say what was asked and what came back — without that,
        # a stale apply_note is indistinguishable from a fresh failure.
        assert "WordPress KHÔNG có bài nào slug" in note

    def test_live_target_passes(self, monkeypatch):
        _stub_liveness(monkeypatch, {PUBLIC: (True, 200)})
        _no_soft_404(monkeypatch)
        url, _ = asyncio.run(D._verify_apply_target(PUBLIC, PATTERN))
        assert url == PUBLIC

    def test_real_article_on_a_soft_404_site_is_not_refused(self, monkeypatch):
        # Regression: matbao.in answers 200 for every /articles/<anything>, so
        # the soft-404 control fires on real articles too. Without an
        # exists_check the gate then refused EVERY target, valid ones included
        # — which is what users hit on the first real CMS apply.
        _stub_liveness(monkeypatch, {PUBLIC: (True, 200)})

        async def lying(self, url, client):
            return True
        monkeypatch.setattr(ild.InternalLinkDiscovery, "_path_soft_404s", lying)

        async def cms_has(slug):
            return slug == SLUG

        url, note = asyncio.run(
            D._verify_apply_target(PUBLIC, PATTERN, exists_check=cms_has)
        )
        assert url == PUBLIC, note

    def test_soft_404_site_still_refuses_an_article_that_does_not_exist(self, monkeypatch):
        _stub_liveness(monkeypatch, {}, default=(True, 200))

        async def lying(self, url, client):
            return True
        monkeypatch.setattr(ild.InternalLinkDiscovery, "_path_soft_404s", lying)

        async def cms_has(slug):
            return False

        url, note = asyncio.run(
            D._verify_apply_target(BOGUS, PATTERN, exists_check=cms_has, source_label="CMS")
        )
        assert url is None
        assert "Chưa chèn" in note
        assert "CMS KHÔNG có bài nào slug" in note

    def test_dead_legacy_url_is_repointed_using_cms_evidence(self, monkeypatch):
        _stub_liveness(monkeypatch, {PUBLIC: (True, 200), LEGACY: (False, 404)})
        _no_soft_404(monkeypatch)

        async def cms_has(slug):
            return slug == SLUG

        url, _ = asyncio.run(
            D._verify_apply_target(LEGACY, PATTERN, exists_check=cms_has)
        )
        assert url == PUBLIC


class TestRefusalIsSelfExplaining:
    """A refusal has to say which system was asked and what it answered."""

    def test_says_when_there_was_nothing_to_ask(self, monkeypatch):
        _stub_liveness(monkeypatch, {}, default=(False, 404))
        _no_soft_404(monkeypatch)
        url, note = asyncio.run(D._verify_apply_target(LEGACY, PATTERN))
        assert url is None
        assert "không có nguồn xác minh nào được cấu hình" in note


class TestScanProgressLifecycle:
    """A scan must always end in a terminal state the UI can act on.

    discover_all used to run inside the HTTP request; when the proxy closed
    the connection the task was cancelled half-way and Redis kept "running"
    forever, so the spinner never stopped.
    """

    def test_running_progress_goes_stale_instead_of_spinning_forever(self, monkeypatch):
        import time
        old_stamp = time.time() - (D.SCAN_STALE_AFTER + 60)
        assert D._is_stale({"updated_at": old_stamp}) is True
        assert D._is_stale({"updated_at": time.time()}) is False
        # A payload from before stamping existed must not be called stale.
        assert D._is_stale({}) is False

    def test_stale_running_scan_is_reported_as_finished_with_a_reason(self, monkeypatch):
        import json as _json, time

        class FakeRedis:
            def get(self, key):
                return _json.dumps({
                    "status": "running", "pct": 40,
                    "updated_at": time.time() - (D.SCAN_STALE_AFTER + 60),
                })

        monkeypatch.setattr("app.infrastructure.get_redis", lambda: FakeRedis())
        progress = D.get_scan_progress(1)
        assert progress["status"] == "completed"
        assert "gián đoạn" in progress["scan_error"]


class TestUrlFieldNormalization:
    """A base URL pasted without a scheme must not reach the HTTP client.

    It did, and came back as "Request URL is missing an 'http://' or
    'https://' protocol" — which names neither the field nor the value.
    """

    def test_missing_scheme_is_added(self):
        from app.api.routes.workspace import _normalize_url_field
        assert _normalize_url_field("cms-backend.matbao.in") == "https://cms-backend.matbao.in"
        assert _normalize_url_field("  matbao.in  ") == "https://matbao.in"

    def test_existing_scheme_and_trailing_slash_are_respected(self):
        from app.api.routes.workspace import _normalize_url_field
        assert _normalize_url_field("http://a.vn") == "http://a.vn"
        assert _normalize_url_field("https://a.vn/") == "https://a.vn"

    def test_empty_stays_empty(self):
        from app.api.routes.workspace import _normalize_url_field
        assert _normalize_url_field("") == ""
        assert _normalize_url_field(None) is None

    def test_cms_call_names_the_field_instead_of_failing_in_httpx(self):
        from app.services.cms_headless_service import _base_url_problem
        assert _base_url_problem("https://cms-backend.matbao.in") is None
        assert "Chưa cấu hình" in _base_url_problem("")
        problem = _base_url_problem("cms-backend.matbao.in")
        assert "thiếu http" in problem
        assert "CMS API base URL" in problem


class TestWordPressBaseUrl:
    """site_url is the public website; wp_base_url is where /wp-json lives.

    Conflating them is what made every WordPress feature unreachable for the
    matbao.in workspace: site_url is https://matbao.in, which serves a Next.js
    app and answers 404 on /wp-json.
    """

    def _ws(self, **kw):
        from app.models.workspace import Workspace
        return Workspace(name="t", **kw)

    def test_falls_back_to_site_url_when_unset(self):
        # An ordinary WordPress install must behave exactly as before.
        ws = self._ws(site_url="https://example-wp.vn/")
        assert ws.wp_base_url == "https://example-wp.vn"

    def test_headless_uses_the_wordpress_host(self):
        ws = self._ws(site_url="https://matbao.in", wp_api_url="https://image-wp.matbao.in")
        assert ws.wp_base_url == "https://image-wp.matbao.in"
        # site_url must stay untouched: SEO Audit, GSC and domain extraction
        # all need the public address.
        assert ws.site_url == "https://matbao.in"

    def test_trailing_slash_is_stripped(self):
        ws = self._ws(site_url="https://a.vn", wp_api_url="https://wp.a.vn/")
        assert ws.wp_base_url == "https://wp.a.vn"

    def test_empty_workspace_gives_empty_string_not_none(self):
        ws = self._ws(site_url=None)
        assert ws.wp_base_url == ""


class TestCmsSource:
    """matbao.in is served by a headless CMS, not the WordPress box.

    Writing a link into WordPress changes nothing a reader sees, so Internal
    Links has to read and write the CMS for such a workspace.
    """

    def _ws(self, **kw):
        from app.models.workspace import Workspace
        return Workspace(name="t", **kw)

    def test_cms_base_only_for_headless_workspaces(self):
        cms = self._ws(site_url="https://matbao.in", platform_type="cms_headless",
                       nextjs_api_url="https://cms-backend.matbao.in")
        assert D._cms_base(cms) == "https://cms-backend.matbao.in"
        # An ordinary WordPress workspace must keep the WordPress path.
        wp = self._ws(site_url="https://a.vn", platform_type="wordpress",
                      nextjs_api_url="https://cms-backend.matbao.in")
        assert D._cms_base(wp) == ""
        # Headless but unconfigured: no base, so discovery can say so.
        blank = self._ws(site_url="https://matbao.in", platform_type="cms_headless")
        assert D._cms_base(blank) == ""

    def test_article_is_shaped_like_a_wordpress_post(self):
        from app.services.cms_link_source import to_post
        item = {
            "_id": "6a45da371f9780dd5a68ae96",
            "slug": SLUG,
            "title": "Bảng cân đối",
            "content": '<p>xem <a href="https://matbao.in/articles/khac">đây</a></p>',
            "categories": ["6a45da361f9780dd5a68ac9d"],
        }
        post = to_post(item, PATTERN, "https://matbao.in")
        assert post["url"] == PUBLIC
        assert post["cms_id"] == "6a45da371f9780dd5a68ae96"
        assert post["id"] is None          # no WordPress id exists
        assert post["hrefs"] == ["https://matbao.in/articles/khac"]
        assert "xem đây" in post["content_text"]

    def test_falls_back_to_site_url_without_a_pattern(self):
        from app.services.cms_link_source import to_post
        post = to_post({"_id": "x", "slug": "abc", "content": ""}, None, "https://matbao.in/")
        assert post["url"] == "https://matbao.in/abc"

    def test_text_extraction_drops_script_and_style_bodies(self):
        from app.services.cms_link_source import html_to_text
        html = "<h2>A</h2><script>var x = 'khong phai noi dung';</script><p>b</p>"
        text = html_to_text(html)
        assert text == "A b"

    def test_hrefs_ignore_base64_images(self):
        from app.services.cms_link_source import extract_hrefs
        html = '<a href="https://a.vn/x">a</a><img src="data:image/png;base64,QQ=="/>'
        assert extract_hrefs(html) == ["https://a.vn/x"]

    def test_duplicate_guard_accepts_a_prefetched_href_list(self):
        # The CMS corpus keeps hrefs instead of HTML — 660 articles of body
        # would be hundreds of MB in memory.
        variants = D._target_variants(PUBLIC, LEGACY, CMS)
        assert D._has_existing_link([CMS], variants) is True
        assert D._has_existing_link(["https://matbao.in/articles/khac"], variants) is False
        assert D._has_existing_link([], variants) is False


class TestWordPressPermissionHint:
    def test_403_says_the_login_worked_but_the_role_did_not(self):
        hint = D._wp_permission_hint(403)
        assert "KHÔNG có quyền sửa bài" in hint

    def test_401_says_the_credentials_are_wrong(self):
        assert "Application Password" in D._wp_permission_hint(401)

    def test_other_codes_add_nothing(self):
        assert D._wp_permission_hint(500) == ""
