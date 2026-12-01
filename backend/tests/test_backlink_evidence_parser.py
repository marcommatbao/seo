"""Pure real parser; no app startup, database, provider or shared route fixtures."""
from dataclasses import asdict, replace
from datetime import datetime, timezone
import builtins
import io
import socket

import pytest

from app.backlink_catalog.evidence_contracts import CaptureEnvelope
from app.backlink_catalog.evidence_parser import analyze_evidence, MAX_MATCHES, MAX_TEXT


def capture(**changes):
    values = dict(source_url='https://source.test/start?secret=source#x',
        final_url='https://source.test/dir/page', target_url='https://target.test/Path?x=A&y=B',
        captured_at=datetime(2026, 11, 30, tzinfo=timezone.utc), method='GET', http_status=200,
        content_type='text/html; charset=utf-8', body_complete=True, truncated=False,
        browser_rendered=False, js_required=False, login_required=False, challenge=False)
    values.update(changes)
    return CaptureEnvelope(**values)


@pytest.fixture(autouse=True)
def block_io_during_call(monkeypatch):
    original = analyze_evidence
    def guarded(*args, **kwargs):
        def deny(*a, **kw):
            raise AssertionError('offline analyzer attempted I/O')
        with monkeypatch.context() as m:
            for obj, name in ((builtins, 'open'), (io, 'open'), (socket, 'socket'),
                              (socket, 'getaddrinfo'), (socket, 'create_connection')):
                m.setattr(obj, name, deny)
            return original(*args, **kwargs)
    monkeypatch.setitem(globals(), 'analyze_evidence', guarded)


def test_exact_rel_nested_unicode_and_capture_scope():
    r = analyze_evidence(capture(), '<a href="https://target.test/Path?x=A&amp;y=B#part" '
        'rel="UGC nofollow sponsored nofollow">  Việt <b>Nam</b> &amp; bạn </a>')
    assert r.state == 'present_in_supplied_document'
    a = r.matches[0]
    assert a.text == 'Việt Nam & bạn'
    assert a.rel == ('ugc', 'nofollow', 'sponsored')
    assert a.nofollow and a.sponsored and a.ugc
    assert a.href == 'https://target.test/Path'
    assert r.verification_scope == 'supplied_html_unverified_origin'
    assert not r.live_verified and r.index_status == r.freshness == 'unknown'
    assert r.captured_at == capture().captured_at
    assert r.claimed_link_policy is None


@pytest.mark.parametrize('href', [
    'https://target.test.evil/Path?x=A&y=B', 'https://evil.test/https://target.test/Path?x=A&y=B',
    'https://www.target.test/Path?x=A&y=B', 'https://target.test/path?x=A&y=B',
    'https://target.test/Path/?x=A&y=B', 'https://target.test/Path?x=a&y=B',
    'https://target.test/Path?y=B&x=A', 'http://target.test/Path?x=A&y=B',
    'javascript:https://target.test/Path?x=A&y=B', 'https://user:secret@target.test/Path?x=A&y=B',
    'https://target.test/Path%0a?x=A&y=B', 'https://target.test\\evil/Path?x=A&y=B'])
def test_no_false_positive_identity(href):
    r = analyze_evidence(capture(), '<a href="' + href + '">x</a>')
    assert r.state == 'absent_in_complete_static_document'


@pytest.mark.parametrize('target,href', [
    ('https://TARGET.test:443/Path', 'https://target.test/Path#fragment'),
    ('http://target.test:80/', 'http://TARGET.test'),
    ('https://bücher.test/X', 'https://xn--bcher-kva.test/X'),
    ('https://target.test:8443/X', 'https://target.test:8443/X'),
    ('https://target.test/A%2FB', 'https://target.test/A%2FB')])
def test_normalized_http_resource(target, href):
    assert analyze_evidence(capture(target_url=target), f'<a href="{href}"></a>').matches[0].empty_anchor


@pytest.mark.parametrize('target,href', [('https://target.test/A/B', '/A%2FB'),
    ('https://target.test/X', 'https://target.test/X?'), ('https://target.test/X/', 'https://target.test/X')])
def test_preserve_encoded_path_and_empty_query(target, href):
    assert not analyze_evidence(capture(target_url=target), f'<a href="{href}">x</a>').matches


def test_final_url_and_first_safe_base_even_after_anchor():
    r = analyze_evidence(capture(target_url='https://source.test/assets/X?x=1&y=2'),
        '<a href="X?x=1&amp;y=2">X</a><base href="javascript:bad">'
        '<base href="/assets/"><base href="https://evil.test/">')
    assert r.matches[0].ordinal == 1
    r = analyze_evidence(capture(target_url='https://source.test/dir/X'), '<a href="X">x</a>')
    assert r.matches


@pytest.mark.parametrize('base', ['https://user:secret@evil.test/', '//evil.test\\bad/', '/bad%0a/'])
def test_malicious_base_ignored(base):
    r = analyze_evidence(capture(target_url='https://source.test/dir/X'),
        f'<base href="{base}"><a href="X">x</a>')
    assert r.matches


def test_inert_links_not_matches_but_css_hidden_is_static_presence():
    href = 'https://target.test/X'
    html = ''.join(f'<{tag}><a href="{href}">x</a></{tag}>' for tag in ('script', 'style', 'template'))
    html += '<a onclick="location.href=\'https://target.test/X\'">click</a>'
    assert not analyze_evidence(capture(target_url=href), html).matches
    r = analyze_evidence(capture(target_url=href), html + f'<a hidden style="display:none" href="{href}">hidden</a>')
    assert r.matches[0].text == 'hidden'  # No rendering or visibility inference.


def test_rel_exact_tokens_not_substrings_and_duplicate_attribute_first_wins():
    r = analyze_evidence(capture(target_url='https://target.test/X'),
        '<a href="https://target.test/X" href="https://evil.test/" rel="notnofollow UGC\tugc">x</a>')
    a = r.matches[0]
    assert not a.nofollow and a.ugc
    assert a.rel == ('notnofollow', 'ugc')
    assert a.follow_interpretation == 'no_nofollow_token_not_seo_guarantee'


@pytest.mark.parametrize('status', [None, 204, 301, 302, 401, 403, 429, 500])
def test_unavailable_http_is_not_absence_even_if_html_matches(status):
    r = analyze_evidence(capture(http_status=status), '<a href="https://target.test/Path?x=A&y=B">x</a>')
    assert r.state == 'unverifiable' and not r.matches


@pytest.mark.parametrize('changes', [dict(body_complete=None), dict(body_complete=False),
    dict(truncated=None), dict(browser_rendered=True), dict(js_required=None),
    dict(login_required=None), dict(challenge=None), dict(captured_at=None), dict(method='browser')])
def test_negative_requires_explicit_complete_static_capture(changes):
    assert analyze_evidence(capture(**changes), '<html><body>nothing</body></html>').state == 'unknown'


@pytest.mark.parametrize('flag', ['truncated', 'js_required', 'login_required', 'challenge'])
def test_unavailable_capture_flags(flag):
    assert analyze_evidence(capture(**{flag: True}), '<p>x</p>').state == 'unverifiable'


@pytest.mark.parametrize('html', [None, '', '<input type="password">', '<div>',
    '<b><i>x</b></i>', '<div>' * 129, '<i></i>' * 11000,
    '<a href="/">x</a>' * 2001, 'x' * 512001, '界' * 400000])
def test_missing_malformed_and_budgets_never_absent(html):
    assert analyze_evidence(capture(), html).state == 'unverifiable'


def test_non_html_and_fragment_do_not_certify_completeness():
    assert analyze_evidence(capture(content_type='application/json'), '{}').state == 'unverifiable'
    assert analyze_evidence(capture(body_complete=False), '</html>').state != 'absent_in_complete_static_document'
    assert analyze_evidence(capture(body_complete=True), '<p>complete fragment</p>').state == 'absent_in_complete_static_document'


def test_multiple_bounds_privacy_hash_and_no_clock():
    e = capture(target_url='https://target.test/X?token=DO_NOT_ECHO#secret')
    html = '<!--DO_NOT_ECHO_RAW-->' + ('<a href="https://target.test/X?token=DO_NOT_ECHO#secret">'
        + 'word ' * 100 + '</a>') * 30
    r = analyze_evidence(e, html)
    assert len(r.matches) == MAX_MATCHES and r.matches_truncated
    assert all(len(a.text) <= MAX_TEXT for a in r.matches)
    assert 'DO_NOT_ECHO' not in str(asdict(r))
    assert '?secret' not in str(asdict(r)) and '?token' not in str(asdict(r))
    assert r == analyze_evidence(e, html)
    assert r.content_sha256 != analyze_evidence(e, html + ' ').content_sha256


def test_sensitive_url_text_redacted_and_no_exception_echo():
    r = analyze_evidence(capture(target_url='https://target.test/'),
        '<a href="https://target.test/">https://user:SECRET@host.test/?SECRET</a>')
    assert 'SECRET' not in str(asdict(r))
    r = analyze_evidence(capture(target_url='https://user:SECRET@host.test/'), '<p>SECRET</p>')
    assert r.state == 'error' and r.reason == 'invalid_url'
    assert 'SECRET' not in str(asdict(r))


def test_timestamp_and_invalid_unicode_static_errors():
    assert analyze_evidence(capture(captured_at=datetime(2026, 1, 1)), '<p>x</p>').reason == 'invalid_capture_timestamp'
    assert analyze_evidence(capture(), '\ud800').reason == 'invalid_body_encoding'


def test_incomplete_positive_keeps_capture_assertions_not_live_verification():
    r = analyze_evidence(capture(body_complete=False, truncated=None),
        '<a href="https://target.test/Path?x=A&amp;y=B">found</a>')
    assert r.state == 'present_in_supplied_document'
    assert r.body_complete is False and r.truncated is None
    assert r.content_type == 'text/html'
    assert 'caller_capture_assertions_not_authenticated' in r.limitations


def test_unknown_flags_not_coerced_and_invalid_method_not_echoed():
    r = analyze_evidence(capture(method='SECRET_METHOD'), '<p>x</p>')
    assert r.reason == 'invalid_method' and 'SECRET_METHOD' not in str(asdict(r))
    assert analyze_evidence(capture(body_complete=1), '<p>x</p>').state == 'unknown'


def test_base_inside_template_ignored_and_relative_empty_query():
    r = analyze_evidence(capture(target_url='https://source.test/dir/page?'),
        '<template><base href="https://evil.test/"></template><a href="?">x</a>')
    assert r.matches
