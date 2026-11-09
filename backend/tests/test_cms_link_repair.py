"""
Regression tests for the broken-internal-link repair.

It rewrites hrefs inside 300+ live articles, so the rules it must never break
are pinned here: only the href value changes, only when the CMS really has the
target article, and running it twice must be a no-op.

Run:
    cd backend && python -m pytest tests/test_cms_link_repair.py -v
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.cms_link_repair import _replace_href, _same_site

OLD = "https://matbao.in/bang-can-doi-ke-toan/"
NEW = "https://matbao.in/articles/bang-can-doi-ke-toan"


class TestHrefReplacement:
    def test_replaces_the_href_value(self):
        html = f'<p>xem <a href="{OLD}" rel="noopener">bảng cân đối</a></p>'
        out, n = _replace_href(html, OLD, NEW)
        assert n == 1
        assert f'href="{NEW}"' in out
        assert OLD not in out
        # everything outside the href is untouched
        assert out.replace(NEW, OLD) == html

    def test_handles_single_quotes(self):
        html = f"<a href='{OLD}'>x</a>"
        out, n = _replace_href(html, OLD, NEW)
        assert n == 1 and f"href='{NEW}'" in out

    def test_replaces_every_copy_in_the_article(self):
        html = f'<a href="{OLD}">a</a> giữa <a href="{OLD}">b</a>'
        out, n = _replace_href(html, OLD, NEW)
        assert n == 2 and OLD not in out

    def test_does_not_touch_the_same_url_in_plain_text(self):
        # The URL printed as visible text is content, not a link.
        html = f'<p>Địa chỉ cũ là {OLD} nhé</p>'
        out, n = _replace_href(html, OLD, NEW)
        assert n == 0 and out == html

    def test_does_not_touch_a_different_link(self):
        other = "https://matbao.in/khac/"
        html = f'<a href="{other}">x</a>'
        out, n = _replace_href(html, OLD, NEW)
        assert n == 0 and out == html

    def test_length_delta_matches_the_edits(self):
        # This is the guard apply_repairs uses before it writes anything.
        html = f'<a href="{OLD}">a</a><a href="{OLD}">b</a>'
        out, n = _replace_href(html, OLD, NEW)
        assert len(out) - len(html) == n * (len(NEW) - len(OLD))

    def test_running_twice_changes_nothing_the_second_time(self):
        html = f'<a href="{OLD}">a</a>'
        once, n1 = _replace_href(html, OLD, NEW)
        twice, n2 = _replace_href(once, OLD, NEW)
        assert n1 == 1 and n2 == 0 and twice == once


class TestRewriteWholeDocument:
    """_rewrite_hrefs is the pure core of the repair — no I/O, easy to pin."""

    def _rewrite(self, html, canon=None):
        from app.services.cms_link_repair import _rewrite_hrefs
        return _rewrite_hrefs(html, "matbao.in", canon if canon is not None else {
            "bang-can-doi-ke-toan": NEW,
        })

    def test_rewrites_and_reports_the_exact_delta(self):
        html = f'<a href="{OLD}">a</a><p>giữa</p><a href="{OLD}">b</a>'
        out, n, delta, details = self._rewrite(html)
        assert n == 2
        assert delta == len(out) - len(html)      # the guard apply_repairs uses
        assert len(details) == 1 and "×2" in details[0]

    def test_leaves_a_link_whose_article_does_not_exist(self):
        # No article for this slug means we have no idea where it should go.
        html = '<a href="https://matbao.in/khong-co-bai-nay/">x</a>'
        out, n, delta, _ = self._rewrite(html)
        assert (n, delta, out) == (0, 0, html)

    def test_leaves_links_to_other_hosts(self):
        html = f'<a href="https://image-wp.matbao.in/bang-can-doi-ke-toan/">x</a>'
        out, n, _, _ = self._rewrite(html)
        assert n == 0 and out == html

    def test_leaves_a_link_that_is_already_correct(self):
        html = f'<a href="{NEW}">x</a>'
        out, n, _, _ = self._rewrite(html)
        assert n == 0 and out == html

    def test_second_run_is_a_no_op(self):
        html = f'<a href="{OLD}">x</a>'
        once, n1, _, _ = self._rewrite(html)
        twice, n2, _, _ = self._rewrite(once)
        assert n1 == 1 and n2 == 0 and twice == once


class TestCorpusMustBeComplete:
    """A half-read corpus silently corrupts every conclusion drawn from it.

    The CMS answers 429 when pages are pulled back-to-back; the fetcher used
    to break out of the loop and return whatever it had, which makes good
    links look unfixable and hides fixable ones.
    """

    def test_partial_fetch_raises_instead_of_returning_a_short_list(self, monkeypatch):
        import asyncio
        import app.services.cms_link_source as S

        async def flaky(base, key=None, *, page=1, per_page=25, **kw):
            if page == 1:
                return {"success": True, "items": [
                    {"_id": "1", "slug": "a", "content": "", "status": "PUBLISHED"},
                ], "total": 600, "total_pages": 24}
            return {"success": False, "error": "API CMS trả về HTTP 429."}

        monkeypatch.setattr(S, "list_cms_articles", flaky)
        monkeypatch.setattr(S, "CMS_PAGE_DELAY", 0)
        monkeypatch.setattr(S, "CMS_MAX_RETRIES", 2)

        try:
            asyncio.run(S.fetch_cms_posts("https://cms.test", None, None, "https://site.test"))
        except S.CmsCorpusError as exc:
            assert "Không đọc hết được" in str(exc)
        else:
            raise AssertionError("phải báo lỗi, không được trả danh sách thiếu")

    def test_a_large_shortfall_is_refused_even_without_an_http_error(self, monkeypatch):
        import asyncio
        import app.services.cms_link_source as S

        async def short(base, key=None, *, page=1, per_page=25, **kw):
            if page == 1:
                return {"success": True, "items": [
                    {"_id": "1", "slug": "a", "content": "", "status": "PUBLISHED"},
                ], "total": 600, "total_pages": 1}
            return {"success": True, "items": [], "total": 600, "total_pages": 1}

        monkeypatch.setattr(S, "list_cms_articles", short)
        monkeypatch.setattr(S, "CMS_PAGE_DELAY", 0)
        try:
            asyncio.run(S.fetch_cms_posts("https://cms.test", None, None, "https://site.test"))
        except S.CmsCorpusError as exc:
            assert "chỉ đọc được" in str(exc)
        else:
            raise AssertionError("thiếu quá nhiều bài mà vẫn trả về")


class TestManualLinkMap:
    """Human decisions for URLs whose article is gone for good.

    Default state is "nothing approved" — the file must be inert until a
    person has actually read it.
    """

    def test_nothing_takes_effect_until_a_row_is_approved(self, tmp_path, monkeypatch):
        import json
        import app.services.cms_link_repair as M

        payload = {"links": [
            {"dead_url": "https://matbao.in/bang-gia/",
             "suggested_target": "https://matbao.in/articles/bang-gia", "approved": False},
        ]}
        f = tmp_path / "manual-link-map.json"
        f.write_text(json.dumps(payload), encoding="utf-8")
        monkeypatch.setattr(M.os.path, "normpath", lambda _p: str(f))
        assert M.load_manual_map() == {}

        payload["links"][0]["approved"] = True
        f.write_text(json.dumps(payload), encoding="utf-8")
        assert M.load_manual_map() == {
            "https://matbao.in/bang-gia": "https://matbao.in/articles/bang-gia"
        }

    def test_a_missing_file_is_not_an_error(self, tmp_path, monkeypatch):
        import app.services.cms_link_repair as M
        monkeypatch.setattr(M.os.path, "normpath", lambda _p: str(tmp_path / "nope.json"))
        assert M.load_manual_map() == {}

    def test_an_approved_row_rewrites_a_link_the_corpus_cannot_explain(self):
        from app.services.cms_link_repair import _rewrite_hrefs
        dead = "https://matbao.in/bang-gia/"
        target = "https://matbao.in/articles/bang-gia-chu-ky-so"
        html = f'<a href="{dead}">bảng giá</a>'
        # Empty corpus map: only the manual decision can explain this one.
        out, n, delta, _ = _rewrite_hrefs(html, "matbao.in", {},
                                          {"https://matbao.in/bang-gia": target})
        assert n == 1 and target in out
        assert delta == len(out) - len(html)

    def test_manual_rows_never_touch_another_host(self):
        from app.services.cms_link_repair import _rewrite_hrefs
        html = '<a href="https://example.com/bang-gia/">x</a>'
        out, n, _, _ = _rewrite_hrefs(html, "matbao.in", {},
                                      {"https://example.com/bang-gia": "https://matbao.in/x"})
        assert n == 0 and out == html


class TestSameSite:
    def test_own_host_and_www_variant(self):
        assert _same_site("https://matbao.in/a", "matbao.in") is True
        assert _same_site("https://www.matbao.in/a", "matbao.in") is True

    def test_other_hosts_are_never_rewritten(self):
        # The CMS host holds the same slugs; rewriting outbound links to it
        # (or to anywhere else) is not this feature's business.
        assert _same_site("https://image-wp.matbao.in/a", "matbao.in") is False
        assert _same_site("https://example.com/a", "matbao.in") is False
        assert _same_site("not-a-url", "matbao.in") is False
