import asyncio
import http.client
import io
from email.message import Message
from dataclasses import asdict
import socket
import pytest
from app.backlink_catalog import safe_fetch as f

SOURCE = 'https://public.example/page?private=query'
TARGET = 'https://target.example/path'

def headers(kind='text/html', **extra):
    h = Message()
    h['Content-Type'] = kind
    for k, v in extra.items():
        h[k.replace('_', '-')] = str(v)
    return h


def run(monkeypatch, page=(200, None, b'<a href="https://target.example/path">yes</a>'), robots=(404, None, b'')):
    calls = []
    def request(self, url, cap):
        calls.append((url, cap))
        s, h, b = robots if '/robots.txt' in url else page
        return s, h or headers(), b
    monkeypatch.setattr(f._Session, 'request', request)
    result = asyncio.run(f.fetch_and_analyze(SOURCE, TARGET, f.FetchPolicy(True)))
    return result, calls


def test_gate(monkeypatch):
    r = asyncio.run(f.fetch_and_analyze(SOURCE, TARGET))
    assert r.state == 'unverifiable'


def test_capture(monkeypatch):
    r, calls = run(monkeypatch)
    assert r.state == 'present_in_supplied_document'
    assert not r.live_verified and r.js_required is None and r.login_required is None
    assert r.browser_rendered is False and r.body_complete
    assert 'private=query' not in str(asdict(r))
    assert len(calls) == 2 and all('target.example' not in x[0] for x in calls)


@pytest.mark.parametrize('status', [401,403,429,500,503])
def test_unknown_robots(monkeypatch, status):
    r, calls = run(monkeypatch, robots=(status,None,b''))
    assert r.state == 'unverifiable' and len(calls) == 1


@pytest.mark.parametrize('body', [b'User-agent: *\nDisallow: /', b'bad', b'Disallow: /',
    b'User-agent: *\nDisallow: /*private', b'User-agent: *\nAllow: /$'])
def test_robots_deny(monkeypatch, body):
    r, calls = run(monkeypatch, robots=(200,headers('text/plain'),body))
    assert r.state == 'unverifiable' and len(calls) == 1


def test_robots_allow(monkeypatch):
    r, _ = run(monkeypatch, robots=(200,headers('text/plain'),b'User-agent: *\nAllow: /'))
    assert r.matches


@pytest.mark.parametrize('status,kind,body', [(403,'text/html',b'passwordSECRET'),
    (200,'text/plain',b'passwordSECRET'), (200,'text/html',b'\xff')])
def test_unavailable(monkeypatch,status,kind,body):
    r, _ = run(monkeypatch,page=(status,headers(kind),body))
    assert r.state == 'unverifiable' and 'SECRET' not in str(r)


@pytest.mark.parametrize('url', ['http://localhost/', 'http://127.0.0.1/',
    'http://2130706433/', 'http://0x7f000001/', 'http://a.internal/',
    'https://user:secret@a.example/', 'https://a.example:444/',
    'https://a.example/%0a', 'https://a.example\\x/', 'http://[::1]/',
    'http://[fe80::1%25eth0]/'])
def test_url_rejected(url):
    with pytest.raises((ValueError, f.FetchError)):
        f._url(url)


@pytest.mark.parametrize('ip', ['127.0.0.1','10.0.0.1','192.168.0.1','169.254.1.1',
    '100.64.0.1','0.0.0.0','224.0.0.1','::1','fc00::1','fe80::1',
    '::ffff:127.0.0.1','2002:7f00:1::','64:ff9b::7f00:1'])
def test_mixed_dns_rejected(monkeypatch,ip):
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**kw: [
        (0,0,0,'',('8.8.8.8',443)),(0,0,0,'',(ip,443))])
    with pytest.raises(f.FetchError, match='dns_policy'):
        f._Session(f.FetchPolicy(True)).request(SOURCE,100)


class FakeSocket:
    def __init__(self, wire):
        self.wire = wire
        self.closed = False
        self.sent = b''
    def settimeout(self,t):
        assert 0 < t <= 3
    def connect(self, address):
        self.address = address
    def getpeername(self):
        return self.address
    def sendall(self,b):
        self.sent += b
    def makefile(self,*a):
        return io.BytesIO(self.wire)
    def close(self):
        self.closed = True
    def shutdown(self,*a):
        pass


def transport(monkeypatch, wire):
    sock = FakeSocket(wire)
    dns, tls = [], []
    def resolve(*args, **kw):
        dns.append(args)
        return [(socket.AF_INET,socket.SOCK_STREAM,0,'',('8.8.8.8',443))]
    class Context:
        def wrap_socket(self,s,server_hostname):
            tls.append(server_hostname)
            return s
    monkeypatch.setattr(socket,'getaddrinfo',resolve)
    monkeypatch.setattr(socket,'socket',lambda *a: sock)
    monkeypatch.setattr(f.ssl,'create_default_context',lambda: Context())
    return sock,dns,tls


def test_real_default_transport_pins(monkeypatch):
    sock,dns,tls = transport(monkeypatch,b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 2\r\n\r\nOK')
    assert f._Session(f.FetchPolicy(True)).request(SOURCE,10)[2] == b'OK'
    assert len(dns) == 1 and sock.address == ('8.8.8.8',443)
    assert tls == ['public.example'] and b'Host: public.example\r\n' in sock.sent
    assert b'Authorization:' not in sock.sent and b'Cookie:' not in sock.sent
    assert b'Accept-Encoding: identity' in sock.sent and sock.closed


@pytest.mark.parametrize('wire,cap', [
    (b'HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\n\r\nX',10),
    (b'HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nX',10),
    (b'HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nX',10),
    (b'HTTP/1.1 200 OK\r\n\r\n01234567890',10),
    (b'HTTP/1.1 200 OK\r\nContent-Length: 1\r\nContent-Length: 1\r\n\r\nX',10),
    (b'HTTP/1.1 200 OK\r\nX: '+b'a'*33000+b'\r\n\r\n',10)])
def test_transport_limits_closed(monkeypatch,wire,cap):
    sock,_,_ = transport(monkeypatch,wire)
    with pytest.raises((f.FetchError, OSError)):
        f._Session(f.FetchPolicy(True)).request(SOURCE,cap)
    assert sock.closed


@pytest.mark.parametrize('location', ['http://public.example/','https://127.0.0.1/'])
def test_redirect_block(monkeypatch,location):
    r,calls = run(monkeypatch,page=(302,headers(Location=location),b''))
    assert r.state == 'unverifiable' and len(calls) == 2


def test_relative_redirect_and_budget(monkeypatch):
    r,calls = run(monkeypatch,page=(302,headers(Location='/next'),b''))
    assert r.state == 'unverifiable' and len(calls) == 8
    assert calls[3][0] == 'https://public.example/next'


def test_robots_cross_origin(monkeypatch):
    r,calls = run(monkeypatch,robots=(302,headers(Location='https://other.example/robots.txt'),b''))
    assert r.state == 'unverifiable' and len(calls) == 1


def test_deadline_after_dns(monkeypatch):
    session = f._Session(f.FetchPolicy(True))
    def resolve(*a,**kw):
        session.deadline = 0
        return [(0,0,0,'',('8.8.8.8',443))]
    monkeypatch.setattr(socket,'getaddrinfo',resolve)
    with pytest.raises(f.FetchError,match='deadline'):
        session.request(SOURCE,10)


def test_cancel_closes():
    session = f._Session(f.FetchPolicy(True))
    sock = FakeSocket(b'')
    session.active = sock
    session.cancel()
    assert sock.closed
    with pytest.raises(f.FetchError):
        session.budget()


@pytest.mark.parametrize('wire', [
    b'HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 200 OK\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nbad header\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Length: 1\r\n\r\n',
    b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nx'])
def test_malformed_transport(monkeypatch, wire):
    sock,_,_ = transport(monkeypatch,wire)
    with pytest.raises((f.FetchError, http.client.HTTPException)):
        f._Session(f.FetchPolicy(True)).request(SOURCE,100)
    assert sock.closed


@pytest.mark.parametrize('kind', ['timeout','limit','malformed','utf8'])
def test_robots_errors_closed(monkeypatch,kind):
    if kind in ('timeout','limit'):
        def request(*a,**kw):
            raise TimeoutError('providerSECRET') if kind == 'timeout' else f.FetchError('body_limit')
        monkeypatch.setattr(f._Session,'request',request)
        r = asyncio.run(f.fetch_and_analyze(SOURCE,TARGET,f.FetchPolicy(True)))
    else:
        body = b'\xff' if kind == 'utf8' else b'User-agent: *\nunknown: yes'
        r,_ = run(monkeypatch,robots=(200,headers('text/plain'),body))
    assert r.state == 'unverifiable' and 'SECRET' not in str(r)


def test_total_timeout_and_cancel_propagation(monkeypatch):
    events = []
    original = f._Session.cancel
    def cancel(self):
        events.append(True)
        original(self)
    monkeypatch.setattr(f._Session,'cancel',cancel)
    async def stalled(*args):
        await asyncio.Event().wait()
    monkeypatch.setattr(f.asyncio,'to_thread',stalled)
    async def scenario():
        result = await f.fetch_and_analyze(SOURCE,TARGET,f.FetchPolicy(True,total_seconds=.01))
        assert result.state == 'unverifiable'
        task = asyncio.create_task(f.fetch_and_analyze(SOURCE,TARGET,f.FetchPolicy(True)))
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(scenario())
    assert len(events) >= 2


def test_dns_cardinality_and_peer(monkeypatch):
    sock,_,_ = transport(monkeypatch,b'')
    monkeypatch.setattr(socket,'getaddrinfo',lambda *a,**kw: [
        (0,0,0,'',('8.8.8.8',443)),(0,0,0,'',('1.1.1.1',443))])
    with pytest.raises(f.FetchError,match='dns_policy'):
        f._Session(f.FetchPolicy(True,max_ips=1)).request(SOURCE,10)
    sock.getpeername = lambda: ('1.1.1.1',443)
    with pytest.raises(f.FetchError,match='peer_policy'):
        f._Session(f.FetchPolicy(True)).request(SOURCE,10)
    assert sock.closed


def test_raw_hash(monkeypatch):
    from hashlib import sha256
    body = '<a href="https://target.example/path">Việt</a>'.encode()
    r,_ = run(monkeypatch,page=(200,headers(),body))
    assert r.content_sha256 == sha256(body).hexdigest()
