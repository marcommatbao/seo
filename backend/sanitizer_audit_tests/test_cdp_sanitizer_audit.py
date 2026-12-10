"""M0c synthetic characterization only; no credentials, DB, network or policy change.

Keep known false positives explicit. Passing means current behavior reproduced,
not that the false positives have been fixed or a URL policy has been approved.
"""
import pytest
from app.cdp.service import safe_page_url, safe_text


@pytest.mark.parametrize('path', [
    '/standards/iso-270012022',
    '/guides/2026-12-10',
    '/standards/iso-%32%37%30%30%31%32%30%32%32',
])
def test_known_false_positive_public_standard_or_date(path):
    # Fabricated public document identifiers/dates, not customer identifiers.
    assert safe_page_url('https://matbao.net' + path, 2) == '[redacted]'


@pytest.mark.parametrize('url', [
    'https://matbao.net/contact/0912345678',
    'https://matbao.net/contact/0912-345-678',
    'https://matbao.net/contact/a%40example.test',
    'https://matbao.net/contact/%30%39%31%32%33%34%35%36%37%38',
    'https://matbao.net/session-id/example',
    'https://user:pass@matbao.net/help',
    'https://matbao.net:443/help',
    'https://matbao.net.evil.test/help',
    'https://matbao.in/help',
    '//matbao.net/help',
])
def test_intended_pii_and_origin_policy_rejection(url):
    assert safe_page_url(url, 2) == '[redacted]'


@pytest.mark.parametrize('url,expected', [
    ('https://matbao.net/help?email=a@example.test#0912345678', 'https://matbao.net/help'),
    ('https://matbao.net/help?q=%30%39%31%32%33%34%35%36%37%38#private', 'https://matbao.net/help'),
    ('https://www.matbao.net/help', 'https://www.matbao.net/help'),
    ('https://matbao.net/guides/2026', 'https://matbao.net/guides/2026'),
    ('https://matbao.in/help', 'https://matbao.in/help'),
])
def test_safe_paths_strip_query_and_fragment_with_site_scope(url, expected):
    workspace = 1 if expected.startswith('https://matbao.in/') else 2
    assert safe_page_url(url, workspace) == expected


def test_text_sanitizer_shares_numeric_false_positive():
    assert safe_text('Public standard ISO 270012022') == '[redacted]'
    assert safe_text('Hosting guide') == 'Hosting guide'
