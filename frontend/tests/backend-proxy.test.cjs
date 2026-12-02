const { test } = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const { proxyBackend } = require(process.argv[2]);

test('runtime proxy against private loopback upstream', async () => {
  const seen = [];
  const server = http.createServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    seen.push({ url: req.url, method: req.method, headers: req.headers, body: Buffer.concat(chunks).toString() });
    if (req.url === '/api/redirect') { res.writeHead(307, { location: '/api/slash/' }); res.end(); return; }
    if (req.url === '/api/external') { res.writeHead(307, { location: 'http://example.invalid/private' }); res.end(); return; }
    if (req.url === '/api/compressed') {
      res.writeHead(200, { 'content-encoding': 'gzip' });
      res.end(require('node:zlib').gzipSync('decoded')); return;
    }
    if (req.url === '/api/slow') { req.on('close', () => res.destroy()); return; }
    res.writeHead(req.url.startsWith('/media') ? 206 : 401, {
      'content-type': 'text/plain', 'set-cookie': ['a=1; HttpOnly; Path=/', 'b=2; SameSite=Lax; Path=/'],
      'x-upstream': 'yes', 'connection': 'close, x-private', 'x-private': 'remove',
    });
    res.end('upstream body');
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const saved = { backend: process.env.BACKEND_INTERNAL_URL, mode: process.env.NODE_ENV };
  const call = (path, init) => proxyBackend(new Request('http://frontend.invalid' + path, init));
  try {
    process.env.NODE_ENV = 'production';
    delete process.env.BACKEND_INTERNAL_URL;
    assert.equal((await call('/api/auth/me')).status, 502);
    for (const invalid of [origin + '/prefix', origin + '?q=1', origin + '#x', 'ftp://localhost', 'http://u:p@localhost', 'http://frontend.invalid']) {
      process.env.BACKEND_INTERNAL_URL = invalid;
      assert.equal((await call('/api/auth/me')).status, 502);
    }
    process.env.BACKEND_INTERNAL_URL = origin;
    const result = await call('/api/auth/me/?x=1', {
      method: 'POST', body: 'hello', headers: { authorization: 'Bearer fixture', cookie: 'session=fixture',
        'x-forwarded-host': 'attacker.invalid', forwarded: 'host=attacker.invalid', 'content-type': 'text/plain' },
    });
    assert.equal(result.status, 401);
    assert.equal(await result.text(), 'upstream body');
    assert.deepEqual(result.headers.getSetCookie(), ['a=1; HttpOnly; Path=/', 'b=2; SameSite=Lax; Path=/']);
    assert.equal(result.headers.get('x-private'), null);
    assert.equal(seen.at(-1).url, '/api/auth/me/?x=1');
    assert.equal(seen.at(-1).body, 'hello');
    assert.equal(seen.at(-1).headers.authorization, 'Bearer fixture');
    assert.equal(seen.at(-1).headers.cookie, 'session=fixture');
    assert.equal(seen.at(-1).headers.host, new URL(origin).host);
    assert.equal(seen.at(-1).headers['x-forwarded-host'], undefined);
    assert.equal(seen.at(-1).headers.forwarded, undefined);
    for (const method of ['GET', 'HEAD', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']) {
      const response = await call('/api/catalog', { method });
      assert.equal(response.status, 401);
      assert.equal(await response.text(), method === 'HEAD' ? '' : 'upstream body');
      assert.equal(seen.at(-1).method, method);
    }
    const media = await call('/media/file', { headers: { range: 'bytes=0-12' } });
    assert.equal(media.status, 206); await media.text();
    assert.equal(seen.at(-1).headers.range, 'bytes=0-12');
    const redirect = await call('/api/redirect');
    assert.equal(redirect.status, 307); assert.equal(redirect.headers.get('location'), '/api/slash/'); await redirect.text();
    assert.equal((await call('/api/external')).status, 502);
    assert.equal((await call('/api/anything', { headers: { 'x-genseo-proxy-hop': '1' } })).status, 502);
    assert.equal((await call('/other')).status, 502);
    assert.equal((await call('/api/upload', { method: 'POST', body: 'x', headers: { 'content-length': String(65 * 1024 * 1024) } })).status, 413);
    const compressed = await call('/api/compressed');
    assert.equal(compressed.headers.get('content-encoding'), null); assert.equal(await compressed.text(), 'decoded');
    const controller = new AbortController();
    const pending = call('/api/slow', { signal: controller.signal });
    setTimeout(() => controller.abort(), 30);
    assert.equal((await pending).status, 502);
    process.env.BACKEND_INTERNAL_URL = 'http://127.0.0.1:1';
    assert.equal((await call('/api/auth/me')).status, 502);
  } finally {
    if (saved.backend === undefined) delete process.env.BACKEND_INTERNAL_URL; else process.env.BACKEND_INTERNAL_URL = saved.backend;
    if (saved.mode === undefined) delete process.env.NODE_ENV; else process.env.NODE_ENV = saved.mode;
    server.closeAllConnections();
    await new Promise(resolve => server.close(resolve));
  }
});

test('stream byte limits and downstream cancellation abort fetch', async () => {
  const savedFetch = global.fetch;
  const savedBackend = process.env.BACKEND_INTERNAL_URL;
  process.env.BACKEND_INTERNAL_URL = 'http://backend.invalid';
  let signal;
  try {
    global.fetch = async (_url, init) => {
      signal = init.signal;
      const reader = init.body.getReader();
      while (!(await reader.read()).done) {}
      return new Response('unexpected');
    };
    let sent = 0;
    const upload = new ReadableStream({ pull(c) {
      if (sent++ < 65) c.enqueue(new Uint8Array(1024 * 1024)); else c.close();
    } });
    const oversized = await proxyBackend(new Request('http://frontend.invalid/api/upload', {
      method: 'POST', body: upload, duplex: 'half',
    }));
    assert.equal(oversized.status, 502); assert.equal(signal.aborted, true);
    global.fetch = async (_url, init) => {
      signal = init.signal;
      let sent = 0;
      return new Response(new ReadableStream({ pull(c) {
        if (sent++ < 257) c.enqueue(new Uint8Array(1024 * 1024)); else c.close();
      } }));
    };
    const response = await proxyBackend(new Request('http://frontend.invalid/media/large'));
    const reader = response.body.getReader();
    await assert.rejects(async () => { while (!(await reader.read()).done) {} });
    assert.equal(signal.aborted, true);
    const cancelled = await proxyBackend(new Request('http://frontend.invalid/media/cancel'));
    await cancelled.body.cancel();
    assert.equal(signal.aborted, true);
  } finally {
    global.fetch = savedFetch;
    if (savedBackend === undefined) delete process.env.BACKEND_INTERNAL_URL; else process.env.BACKEND_INTERNAL_URL = savedBackend;
  }
});

test('total deadline aborts upstream without exposing errors', async () => {
  const savedFetch = global.fetch;
  const savedTimeout = global.setTimeout;
  const savedBackend = process.env.BACKEND_INTERNAL_URL;
  let budget;
  process.env.BACKEND_INTERNAL_URL = 'http://backend.invalid';
  try {
    global.setTimeout = (callback, ms) => { budget = ms; return savedTimeout(callback, 5); };
    global.fetch = async (_url, init) => new Promise((_resolve, reject) => {
      init.signal.addEventListener('abort', () => reject(new Error('private upstream detail')), { once: true });
    });
    const response = await proxyBackend(new Request('http://frontend.invalid/api/slow'));
    assert.equal(budget, 300000);
    assert.equal(response.status, 502);
    assert.equal(await response.text(), 'Bad gateway');
  } finally {
    global.fetch = savedFetch;
    global.setTimeout = savedTimeout;
    if (savedBackend === undefined) delete process.env.BACKEND_INTERNAL_URL; else process.env.BACKEND_INTERNAL_URL = savedBackend;
  }
});

test('only exact GET OAuth callback may redirect to incoming-origin Google settings', async () => {
  const savedFetch = global.fetch;
  const savedBackend = process.env.BACKEND_INTERNAL_URL;
  process.env.BACKEND_INTERNAL_URL = 'http://backend.invalid';
  const origin = 'https://frontend.invalid:8443';
  const callback = '/api/v1/gsc-command/oauth/callback';
  let location = origin + '/settings/google?google=error&reason=invalid_state&state=a%2Bb#result';
  let calls = 0;
  global.fetch = async (url, init) => {
    calls++;
    assert.equal(new URL(url).origin, 'http://backend.invalid');
    assert.equal(init.redirect, 'manual');
    assert.equal(init.headers.get('x-forwarded-host'), null);
    return new Response(null, { status: 307, headers: { location, 'set-cookie': 'binding=; Max-Age=0; HttpOnly; Path=/' } });
  };
  const call = (path = callback, method = 'GET', requestOrigin = origin) => proxyBackend(new Request(requestOrigin + path, {
    method, headers: { 'x-forwarded-host': 'attacker.invalid', 'x-forwarded-proto': 'https' },
  }));
  try {
    const allowed = await call(callback + '?state=fixture&error=access_denied');
    assert.equal(allowed.status, 307);
    assert.equal(allowed.headers.get('location'), '/settings/google?google=error&reason=invalid_state&state=a%2Bb#result');
    assert.deepEqual(allowed.headers.getSetCookie(), ['binding=; Max-Age=0; HttpOnly; Path=/']);
    assert.equal(calls, 1); // No redirect follow or OAuth-provider request.
    for (const path of ['/api/other', '/media/file', callback + '/', callback + '/extra',
      '/api/v1/google/oauth/callback', '/api/v1/gsc-command/oauth/%63allback', '/api/other?next=' + callback]) {
      assert.equal((await call(path)).status, 502, path);
    }
    for (const method of ['HEAD', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']) {
      assert.equal((await call(callback, method)).status, 502, method);
    }
    for (location of [
      origin + '/settings/google/', origin + '/settings/google-more', origin + '/settings',
      origin + '/settings/other', origin + '/other?next=/settings/google',
      'https://attacker.invalid/settings/google', 'https://frontend.invalid/settings/google',
      'http://frontend.invalid:8443/settings/google', 'https://frontend.invalid.attacker.invalid:8443/settings/google',
      'https://user:pass@frontend.invalid:8443/settings/google', '//attacker.invalid/settings/google',
      'javascript:/settings/google', 'data:text/plain,/settings/google', 'ftp://frontend.invalid:8443/settings/google',
      origin + '/settings/%67oogle', origin + '/settings%2fgoogle', origin + '/settings/google%2f',
      origin + '/other/../settings/google', origin + '/other/%2e%2e/settings/google',
      origin + '/settings\\google', origin + '/settings/google?state=%0d%0aLocation:evil',
      origin + '/settings/go\togle', origin + '/settings/google?state=\u007f',
      'https://accounts.google.com/o/oauth2/auth?redirect_uri=' + origin + '/settings/google',
      '/settings/google',
    ]) {
      assert.equal((await call()).status, 502, JSON.stringify(location));
    }
    location = origin + '/settings/google';
    assert.equal((await call(callback, 'GET', 'http://internal-next:3000')).status, 502);
    location = 'https://attacker.invalid/settings/google';
    assert.equal((await call()).status, 502); // Forwarded host cannot grant an origin.
    for (location of ['http://backend.invalid/api/slash/?x=1#part', '/media/file?x=1#part']) {
      const response = await call('/api/other');
      assert.equal(response.status, 307);
      assert.equal(response.headers.get('location'), location.replace('http://backend.invalid', ''));
    }
  } finally {
    global.fetch = savedFetch;
    if (savedBackend === undefined) delete process.env.BACKEND_INTERNAL_URL; else process.env.BACKEND_INTERNAL_URL = savedBackend;
  }
});

test('explicit public origin supports internal ingress without trusting forwarded hosts', async () => {
  const savedFetch = global.fetch;
  const backend = process.env.BACKEND_INTERNAL_URL;
  const origin = process.env.FRONTEND_PUBLIC_ORIGIN;
  try {
    process.env.BACKEND_INTERNAL_URL = 'https://backend.invalid';
    process.env.FRONTEND_PUBLIC_ORIGIN = 'https://public.invalid';
    global.fetch = async () => new Response(null, {status:307, headers:{location:'https://public.invalid/settings/google?google=error'}});
    const request = () => new Request('http://internal-next:3000/api/v1/gsc-command/oauth/callback');
    let response = await proxyBackend(request());
    assert.equal(response.status,307);
    assert.equal(response.headers.get('location'),'/settings/google?google=error');
    process.env.FRONTEND_PUBLIC_ORIGIN = 'https://public.invalid/unsafe';
    assert.equal((await proxyBackend(request())).status,502);
    process.env.FRONTEND_PUBLIC_ORIGIN = 'https://other.invalid';
    assert.equal((await proxyBackend(request())).status,502);
  } finally {
    global.fetch = savedFetch;
    if (backend === undefined) delete process.env.BACKEND_INTERNAL_URL; else process.env.BACKEND_INTERNAL_URL = backend;
    if (origin === undefined) delete process.env.FRONTEND_PUBLIC_ORIGIN; else process.env.FRONTEND_PUBLIC_ORIGIN = origin;
  }
});
