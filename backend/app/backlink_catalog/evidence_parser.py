"""Bounded static HTML analysis only: no fetching, rendering, persistence or clock.

Lexical URL safety is NOT SSRF protection. Envelope flags are adapter assertions;
no caller, even one claiming a complete capture, can establish live origin here.
HTMLParser is a conservative tokenizer, not an HTML5 browser tree builder. Badly
nested documents are marked unverifiable rather than trusted negative evidence.
"""
from datetime import datetime
from hashlib import sha256
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit, urlunsplit

from .evidence_contracts import AnchorEvidence, CaptureEnvelope, EvidenceResult

MAX_CHARS = 512_000
MAX_BYTES = 1_000_000
MAX_NODES = 20_000
MAX_DEPTH = 128
MAX_ANCHORS = 2_000
MAX_MATCHES = 20
MAX_TEXT = 256
VOID = frozenset('area base br col embed hr img input link meta param source track wbr'.split())
INERT = frozenset(('script', 'style', 'template'))


class _Limit(Exception):
    pass


def _lexical(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 2048:
        raise ValueError
    if ('\\' in value or any(c.isspace() or ord(c) < 33 or 127 <= ord(c) <= 159 for c in value)
            or re.search(r'%(?:0[0-9a-f]|1[0-9a-f]|7f|5c)', value, re.I)
            or re.search(r'%(?![0-9a-f]{2})', value, re.I)):
        raise ValueError


def _identity(value):
    _lexical(value)
    u = urlsplit(value)
    scheme = u.scheme.lower()
    if scheme not in ('http', 'https') or not u.netloc or '@' in u.netloc or '%' in u.netloc or u.netloc.endswith(':'):
        raise ValueError
    host = (u.hostname or '').encode('idna').decode('ascii').lower()
    # Same DNS-host scope as catalog normalization; IP literals are not fetched.
    if len(host) > 253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', x) for x in host.split('.')):
        raise ValueError
    port = u.port
    if port is not None and port != (443 if scheme == 'https' else 80):
        host += ':' + str(port)
    result = urlunsplit((scheme, host, u.path or '/', u.query, ''))
    if '?' in value.split('#', 1)[0] and not u.query:
        result += '?'
    return result


def _display(value):
    try:
        u = urlsplit(_identity(value))
        return urlunsplit((u.scheme, u.netloc, u.path, '', ''))
    except (ValueError, UnicodeError):
        return None


def _resolve(base, href):
    # Strip only HTML's surrounding ASCII whitespace, reject embedded controls.
    href = href.strip(' \t\r\n\f')
    if not href:
        return _identity(base)
    _lexical(href)
    resolved = urljoin(base, href)
    # urllib erases an explicit empty query and may inherit the base query.
    if '?' in href.split('#', 1)[0]:
        u = urlsplit(resolved)
        query = href.split('#', 1)[0].split('?', 1)[1]
        resolved = urlunsplit((u.scheme, u.netloc, u.path, query, ''))
        if not query:
            resolved += '?'
    return _identity(resolved)


class _Document(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.nodes = 0
        self.anchors = []
        self.bases = []
        self.current = None
        self.malformed = False
        self.suspicious = False

    def tick(self):
        self.nodes += 1
        if self.nodes > MAX_NODES:
            raise _Limit

    def finish_anchor(self):
        self.current = None

    def handle_starttag(self, tag, attrs):
        self.tick()
        inert = any(t in INERT for t in self.stack)
        a = {}
        for key, value in attrs:  # First attribute wins, as in HTML.
            if key not in a:
                a[key] = value or ''
        if not inert and tag not in INERT:
            if tag == 'base' and 'href' in a:
                self.bases.append(a['href'])
            if tag == 'input' and a.get('type', '').lower() == 'password':
                self.suspicious = True
            if tag == 'a' and 'href' in a:
                if self.current is not None:
                    self.malformed = True
                if len(self.anchors) >= MAX_ANCHORS:
                    raise _Limit
                rel = tuple(dict.fromkeys(re.split(r'[\t\n\f\r ]+', a.get('rel', '').lower().strip())))
                rel = tuple(x for x in rel if x)
                if len(rel) > 16 or any(len(x) > 32 for x in rel):
                    raise _Limit
                self.current = [len(self.anchors) + 1, a['href'], rel, '']
                self.anchors.append(self.current)
        if tag not in VOID:
            self.stack.append(tag)
            if len(self.stack) > MAX_DEPTH:
                raise _Limit

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        self.tick()
        if tag == 'a':
            self.finish_anchor()
        if tag in self.stack:
            if self.stack[-1] != tag:
                self.malformed = True
            del self.stack[len(self.stack) - 1 - self.stack[::-1].index(tag):]
        elif tag not in VOID:
            self.malformed = True

    def handle_data(self, data):
        self.tick()
        if self.current is not None and not any(t in INERT for t in self.stack):
            # Bounded storage even when a large anchor is split into many nodes.
            self.current[3] = (self.current[3] + re.sub(r'\s+', ' ', data))[:MAX_TEXT]

    def handle_comment(self, data):
        self.tick()


def analyze_evidence(envelope: CaptureEnvelope, html: str | None) -> EvidenceResult:
    """Return document-scoped observations. Never map these to persisted lost/live."""
    e = envelope
    display = [_display(x) for x in (e.source_url, e.final_url, e.target_url)]
    digest = None

    def result(state, reason=None, matches=(), more=False):
        return EvidenceResult(state, reason, *display, e.captured_at if isinstance(e.captured_at, datetime) else None,
                              e.method if e.method in ('GET', 'browser', 'unknown') else 'unknown',
                              e.http_status if type(e.http_status) is int and 100 <= e.http_status <= 599 else None, digest, matches, more,
                              content_type='text/html' if isinstance(e.content_type, str)
                              and e.content_type.split(';')[0].strip().lower() == 'text/html' else None,
                              **{name: getattr(e, name) if type(getattr(e, name)) is bool else None
                                 for name in ('body_complete', 'truncated', 'browser_rendered',
                                              'js_required', 'login_required', 'challenge')})

    try:
        for value in (e.source_url, e.final_url, e.target_url):
            _identity(value)
        target = _identity(e.target_url)
    except (ValueError, UnicodeError):
        return result('error', 'invalid_url')
    if e.captured_at is not None and (not isinstance(e.captured_at, datetime) or e.captured_at.utcoffset() is None):
        return result('error', 'invalid_capture_timestamp')
    if e.method not in ('GET', 'browser', 'unknown'):
        return result('error', 'invalid_method')
    if type(e.http_status) is not int or e.http_status != 200:
        return result('unverifiable', 'http_unavailable')
    if not isinstance(e.content_type, str) or e.content_type.split(';')[0].strip().lower() != 'text/html':
        return result('unverifiable', 'not_html')
    if any(flag is True for flag in (e.truncated, e.js_required, e.login_required, e.challenge)):
        return result('unverifiable', 'capture_unavailable')
    if html is None or html == '':
        return result('unverifiable', 'missing_body')
    if not isinstance(html, str):
        return result('error', 'invalid_body')
    if len(html) > MAX_CHARS:
        return result('unverifiable', 'body_limit')
    try:
        body = html.encode('utf-8')
    except UnicodeError:
        return result('error', 'invalid_body_encoding')
    if len(body) > MAX_BYTES:
        return result('unverifiable', 'body_limit')
    digest = sha256(body).hexdigest()
    parser = _Document()
    try:
        parser.feed(html)
        parser.close()
    except _Limit:
        return result('unverifiable', 'parser_limit')
    except Exception:
        return result('error', 'parse_error')
    base = e.final_url
    for href in parser.bases:
        try:
            base = _resolve(e.final_url, href)
            break
        except (ValueError, UnicodeError):
            continue
    matches = []
    more = False
    for ordinal, href, rel, text in parser.anchors:
        try:
            resolved = _resolve(base, href)
        except (ValueError, UnicodeError):
            continue
        if resolved != target:
            continue
        if len(matches) >= MAX_MATCHES:
            more = True
            continue
        text = ' '.join(text.split())[:MAX_TEXT]
        # URL-shaped anchor text may itself contain credentials/query secrets.
        text = re.sub(r'https?://\S+', lambda m: _display(m[0]) or '[redacted_url]', text)
        matches.append(AnchorEvidence(ordinal, _display(resolved), text, not bool(text), rel,
            'nofollow' in rel, 'sponsored' in rel, 'ugc' in rel,
            'nofollow_token_present' if 'nofollow' in rel else 'no_nofollow_token_not_seo_guarantee'))
    if matches:
        return result('present_in_supplied_document', matches=tuple(matches), more=more)
    if parser.suspicious:
        return result('unverifiable', 'login_document')
    if parser.malformed or parser.stack:
        return result('unverifiable', 'document_structure_uncertain')
    if not (e.body_complete is True and e.truncated is False and e.browser_rendered is False
            and e.js_required is False and e.login_required is False and e.challenge is False
            and e.method == 'GET' and e.captured_at is not None):
        return result('unknown', 'capture_not_complete_static')
    return result('absent_in_complete_static_document')
