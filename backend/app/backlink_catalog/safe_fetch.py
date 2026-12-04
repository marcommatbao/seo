"""Bounded source-only static capture. No application startup or persistence."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from datetime import datetime, timezone
import http.client
import ipaddress
import re
import socket
import ssl
import threading
import time
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

from app.utils.url_validator import is_blocked_ip
from .evidence_contracts import CaptureEnvelope
from .evidence_parser import analyze_evidence, _identity

UA = 'GenSEO-SourceEvidence/1.0'


class FetchError(Exception):
    """Only static codes cross this boundary."""


@dataclass(frozen=True)
class FetchPolicy:
    terms_reviewed: bool = False
    total_seconds: float = 15
    io_seconds: float = 3
    max_ips: int = 16

    def __post_init__(self):
        if not (0 < self.total_seconds <= 30 and 0 < self.io_seconds <= 5
                and 1 <= self.max_ips <= 32):
            raise ValueError('invalid_policy')


def _url(value):
    # Parser lexical policy also rejects encoded controls, credentials and zones.
    normalized = _identity(value)
    u = urlsplit(normalized)
    host = u.hostname
    if (u.port not in (None, 443 if u.scheme == 'https' else 80)
            or '.' not in host or host.endswith(('.local', '.internal', '.localhost'))
            or re.fullmatch(r'[0-9.]+', host)
            or any(x.startswith('0x') for x in host.split('.'))):
        raise FetchError('url_policy')
    return normalized


class _Headers:
    def __init__(self, fp):
        self.fp, self.size = fp, 0

    def readline(self, limit=-1):
        line = self.fp.readline(min(limit if limit >= 0 else 32769, 32769))
        # Also bound chunk-size lines and trailers, not just initial headers.
        self.size += len(line)
        if self.size > 32768:
            raise FetchError('headers_limit')
        return line

    def __getattr__(self, name):
        return getattr(self.fp, name)


class _Response(http.client.HTTPResponse):
    def _read_status(self):
        result = super()._read_status()
        if 100 <= result[1] < 200:
            raise FetchError('status_unsupported')
        return result

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fp = _Headers(self.fp)


class _Session:
    def __init__(self, policy):
        self.policy = policy
        self.deadline = time.monotonic() + policy.total_seconds
        self.cancelled = threading.Event()
        self.active = None
        self.lock = threading.Lock()

    def budget(self):
        remaining = self.deadline - time.monotonic()
        if self.cancelled.is_set() or remaining <= 0:
            raise FetchError('deadline')
        return min(remaining, self.policy.io_seconds)

    def cancel(self):
        self.cancelled.set()
        with self.lock:
            if self.active is not None:
                try:
                    self.active.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                self.active.close()

    def request(self, url, cap):
        u = urlsplit(_url(url))
        port = 443 if u.scheme == 'https' else 80
        self.budget()
        # Exactly one resolution per request; validate ALL returned A/AAAA records.
        infos = socket.getaddrinfo(u.hostname, port, type=socket.SOCK_STREAM)
        self.budget()
        addresses = list(dict.fromkeys(x[4][0] for x in infos))
        if not addresses or len(addresses) > self.policy.max_ips:
            raise FetchError('dns_policy')
        if any(is_blocked_ip(ipaddress.ip_address(x)) for x in addresses):
            raise FetchError('dns_policy')
        ip = addresses[0]
        sock = socket.socket(socket.AF_INET6 if ':' in ip else socket.AF_INET, socket.SOCK_STREAM)
        response = None
        try:
            with self.lock:
                self.active = sock
            sock.settimeout(self.budget())
            sock.connect((ip, port))  # Numeric destination: no second DNS lookup.
            if ipaddress.ip_address(sock.getpeername()[0]) != ipaddress.ip_address(ip):
                raise FetchError('peer_policy')
            if u.scheme == 'https':
                sock.settimeout(self.budget())
                sock = ssl.create_default_context().wrap_socket(sock, server_hostname=u.hostname)
                with self.lock:
                    self.active = sock
            path = urlunsplit(('', '', u.path or '/', u.query, ''))
            headers = (f'GET {path} HTTP/1.1\r\nHost: {u.hostname}\r\n'
                       f'User-Agent: {UA}\r\nAccept: text/html, text/plain\r\n'
                       'Accept-Encoding: identity\r\nConnection: close\r\n\r\n')
            sock.settimeout(self.budget())
            sock.sendall(headers.encode('ascii'))
            response = _Response(sock)
            sock.settimeout(self.budget())
            response.begin()
            h = response.headers
            if h.defects:
                raise FetchError('headers_invalid')
            if any(len(h.get_all(k, [])) > 1 for k in
                   ('Content-Length', 'Transfer-Encoding', 'Content-Encoding', 'Content-Type', 'Location')):
                raise FetchError('headers_invalid')
            if h.get('Transfer-Encoding') and (h.get('Content-Length') or h['Transfer-Encoding'].lower() != 'chunked'):
                raise FetchError('headers_invalid')
            if h.get('Content-Encoding', 'identity').lower() != 'identity':
                raise FetchError('encoding')
            length = h.get('Content-Length')
            if length is not None and (not length.isdecimal() or int(length) > cap):
                raise FetchError('body_limit')
            body = bytearray()
            while True:
                sock.settimeout(self.budget())
                chunk = response.read1(min(16384, cap + 1 - len(body)))
                self.budget()
                if not chunk:
                    break
                body.extend(chunk)
                if len(body) > cap:
                    raise FetchError('body_limit')
            if length is not None and len(body) != int(length):
                raise FetchError('incomplete')
            return response.status, h, bytes(body)
        finally:
            if response is not None:
                response.close()
            sock.close()
            with self.lock:
                self.active = None

    def follow(self, url, cap, *, origin=None):
        for hop in range(4):
            url = _url(url)
            if origin is not None and _origin(url) != origin:
                raise FetchError('robots_origin')
            status, headers, body = self.request(url, cap)
            if status not in (301, 302, 303, 307, 308):
                return url, status, headers, body
            if hop == 3 or not headers.get('Location'):
                raise FetchError('redirect_limit')
            next_url = _url(urljoin(url, headers['Location']))
            if urlsplit(url).scheme == 'https' and urlsplit(next_url).scheme != 'https':
                raise FetchError('redirect_downgrade')
            url = next_url
        raise FetchError('redirect_limit')


def _origin(url):
    u = urlsplit(url)
    return u.scheme, u.netloc


def _robots(session, url):
    u = urlsplit(url)
    robots_url = urlunsplit((u.scheme, u.netloc, '/robots.txt', '', ''))
    _, status, headers, body = session.follow(robots_url, 65536, origin=_origin(url))
    if status == 404:
        return
    if status != 200:
        raise FetchError('robots_denied_or_unknown')
    if headers.get_content_type() != 'text/plain':
        raise FetchError('robots_unknown')
    text = body.decode('utf-8', errors='strict')
    seen_agent = False
    for line in text.splitlines():
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        if ':' not in line or any(ord(c) < 32 and c != '\t' for c in line):
            raise FetchError('robots_unknown')
        key, value = (x.strip() for x in line.split(':', 1))
        if key.lower() == 'user-agent':
            if not value:
                raise FetchError('robots_unknown')
            seen_agent = True
        elif key.lower() in ('allow', 'disallow'):
            # stdlib robotparser does not implement wildcard/$ rules: fail closed.
            if not seen_agent or '*' in value or '$' in value:
                raise FetchError('robots_unknown')
        elif key.lower() not in ('sitemap', 'crawl-delay', 'request-rate'):
            raise FetchError('robots_unknown')
    if text.strip() and not seen_agent:
        raise FetchError('robots_unknown')
    parser = RobotFileParser()
    parser.parse(text.splitlines())
    if not parser.can_fetch(UA, url):
        raise FetchError('robots_denied')


def _run(session, source, target):
    source = _url(source)
    _identity(target)  # Lexical only: never resolve/fetch target.
    # Check every source redirect destination's robots before fetching its page.
    current = source
    for hop in range(4):
        _robots(session, current)
        status, headers, body = session.request(current, 1048576)
        if status in (301, 302, 303, 307, 308):
            if hop == 3 or not headers.get('Location'):
                raise FetchError('redirect_limit')
            nxt = _url(urljoin(current, headers['Location']))
            if urlsplit(current).scheme == 'https' and urlsplit(nxt).scheme != 'https':
                raise FetchError('redirect_downgrade')
            current = nxt
            continue
        if status != 200 or headers.get_content_type() != 'text/html':
            raise FetchError('document_unavailable')
        html = body.decode('utf-8', errors='strict')
        envelope = CaptureEnvelope(source, current, target, datetime.now(timezone.utc),
            method='GET', http_status=200, content_type='text/html', body_complete=True,
            truncated=False, browser_rendered=False)
        return analyze_evidence(envelope, html)
    raise FetchError('redirect_limit')


async def fetch_and_analyze(source_url: str, target_url: str, policy: FetchPolicy = FetchPolicy()):
    """Return sanitized EvidenceResult only; raw capture remains private to adapter."""
    envelope = CaptureEnvelope(source_url, source_url, target_url)
    if policy.terms_reviewed is not True:
        return replace(analyze_evidence(envelope, None), reason='terms_not_reviewed')
    session = _Session(policy)
    try:
        return await asyncio.wait_for(asyncio.to_thread(_run, session, source_url, target_url),
                                      timeout=policy.total_seconds)
    except asyncio.CancelledError:
        session.cancel()
        raise
    except FetchError as error:
        return replace(analyze_evidence(envelope, None), reason=str(error))
    except Exception:
        # No exception text, URLs, DNS answers or provider body escapes on failure.
        return replace(analyze_evidence(envelope, None), reason='fetch_unavailable')
    finally:
        session.cancel()
