"""SSRF guard regression (audit C05): validate_external_url and the httpx
request hook must reject every non-global address, including the forms the
old hand-written blocklist let through (0.0.0.0, IPv4-mapped IPv6, CGNAT,
IPv6 link-local)."""
import asyncio

import httpx
import pytest
from fastapi import HTTPException

from app.services.web_scraper import SSRFBlockedError, block_private_targets
from app.utils.url_validator import host_is_blocked, validate_external_url

BLOCKED_HOSTS = [
    "127.0.0.1",
    "0.0.0.0",
    "10.0.0.1",
    "172.16.5.5",
    "192.168.1.1",
    "169.254.169.254",
    "100.100.100.200",      # CGNAT / Alibaba metadata
    "[::1]",
    "[::]",
    "[::ffff:127.0.0.1]",
    "[::ffff:10.0.0.1]",
    "[::ffff:169.254.169.254]",
    "[fe80::1]",
    "[fc00::1]",
    "[2002:7f00:1::]",      # 6to4 wrapping 127.0.0.1
    "[64:ff9b::a00:1]",     # NAT64 wrapping 10.0.0.1
    "224.0.0.1",
]


@pytest.mark.parametrize("host", BLOCKED_HOSTS)
def test_validate_external_url_rejects_non_global(host):
    with pytest.raises(HTTPException) as exc:
        validate_external_url(f"http://{host}:8000/x")
    assert exc.value.status_code == 422


@pytest.mark.parametrize("host", ["8.8.8.8", "[2001:4860:4860::8888]"])
def test_validate_external_url_allows_public_ip(host):
    url = f"https://{host}/x"
    assert validate_external_url(url) == url


@pytest.mark.parametrize("url", ["file:///etc/passwd", "gopher://8.8.8.8/_x", "ftp://8.8.8.8/"])
def test_validate_external_url_rejects_non_http_scheme(url):
    with pytest.raises(HTTPException):
        validate_external_url(url)


def test_unresolvable_host_fails_closed():
    assert host_is_blocked("no-such-host.invalid") is True


@pytest.mark.parametrize("host", BLOCKED_HOSTS)
def test_request_hook_blocks_non_global(host):
    req = httpx.Request("GET", f"http://{host}/x")
    with pytest.raises(SSRFBlockedError):
        asyncio.run(block_private_targets(req))


def test_request_hook_allows_public_ip():
    asyncio.run(block_private_targets(httpx.Request("GET", "https://8.8.8.8/")))
