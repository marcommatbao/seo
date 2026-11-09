"""
URL validator — blocks SSRF by rejecting private/internal addresses.
Use validate_external_url() before making any outbound HTTP request
with a user-supplied URL.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException

_ALLOWED_SCHEMES = {"http", "https"}

_NAT64 = ipaddress.ip_network("64:ff9b::/96")


def is_blocked_ip(ip: "ipaddress.IPv4Address | ipaddress.IPv6Address") -> bool:
    """True unless `ip` is a globally routable unicast address.

    Single source of truth for every SSRF guard (validate_external_url,
    safe_fetch, web_scraper.block_private_targets). An allowlist on
    `is_global` instead of a hand-written blocklist, so 0.0.0.0, CGNAT
    100.64/10, fe80::/10 etc. are covered, and IPv6 forms that embed an
    IPv4 address (::ffff:a.b.c.d, 6to4, NAT64) are judged by that IPv4.
    """
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        elif ip.sixtofour is not None:
            ip = ip.sixtofour
        elif ip in _NAT64:
            ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    return (not ip.is_global) or ip.is_multicast or ip.is_unspecified


def host_is_blocked(host: str) -> bool:
    """True if `host` (IP literal or name) is, or resolves to, any blocked
    address. Fails closed: a name that does not resolve is blocked."""
    host = (host or "").strip("[]")
    if not host:
        return True
    try:
        return is_blocked_ip(ipaddress.ip_address(host.split("%")[0]))
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, OSError, UnicodeError):
        return True
    if not infos:
        return True
    for info in infos:
        try:
            if is_blocked_ip(ipaddress.ip_address(info[4][0].split("%")[0])):
                return True
        except ValueError:
            return True
    return False



def validate_external_url(url: str, field_name: str = "url") -> str:
    """
    Validate that a URL is:
    - Absolute (http/https)
    - Not pointing to a private/internal IP or localhost
    - Not a data: or javascript: URI

    Raises HTTP 422 if invalid; returns the URL unchanged if valid.
    """
    if not url or not isinstance(url, str):
        raise HTTPException(status_code=422, detail=f"{field_name}: URL is required")

    parsed = urlparse(url)

    if parsed.scheme not in _ALLOWED_SCHEMES:
        raise HTTPException(
            status_code=422,
            detail=f"{field_name}: Only http/https URLs are allowed (got '{parsed.scheme}')",
        )

    host = parsed.hostname or ""
    if not host:
        raise HTTPException(status_code=422, detail=f"{field_name}: Missing hostname")

    # Block localhost by name
    if re.match(r"^(localhost|.*\.local|.*\.internal|.*\.localhost)$", host, re.IGNORECASE):
        raise HTTPException(status_code=422, detail=f"{field_name}: Internal hostnames are not allowed")

    if host_is_blocked(host):
        raise HTTPException(status_code=422, detail=f"{field_name}: Private/internal IP addresses are not allowed")

    return url


async def safe_fetch(
    client: "httpx.AsyncClient",
    url: str,
    *,
    method: str = "GET",
    max_redirects: int = 5,
    field_name: str = "url",
    **kwargs,
) -> "httpx.Response":
    """
    SSRF-safe fetch: validates the URL AND every redirect hop before following it,
    so a public URL that 302s to a private/internal address is rejected mid-chain
    instead of silently followed.

    The client must NOT be constructed with follow_redirects=True — redirects are
    followed manually here so each hop can be re-validated.
    """
    validate_external_url(url, field_name=field_name)
    current = url
    for _ in range(max_redirects + 1):
        response = await client.request(method, current, follow_redirects=False, **kwargs)
        if response.is_redirect:
            location = response.headers.get("location")
            if not location:
                return response
            next_url = str(httpx.URL(current).join(location))
            validate_external_url(next_url, field_name=field_name)
            current = next_url
            continue
        return response
    raise HTTPException(status_code=422, detail=f"{field_name}: too many redirects")
