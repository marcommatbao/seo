// Server-only: imported exclusively by Node route handlers.
const TIMEOUT_MS = 300_000;
const REQUEST_LIMIT = 64 * 1024 * 1024;
const RESPONSE_LIMIT = 256 * 1024 * 1024;
const MARKER = 'x-genseo-proxy-hop';
const HOP = ['connection', 'proxy-connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
  'te', 'trailer', 'transfer-encoding', 'upgrade'];

function cleanHeaders(input: Headers): Headers {
  const headers = new Headers(input);
  const nominated = (headers.get('connection') || '').split(',').map(v => v.trim()).filter(Boolean);
  for (const name of [...HOP, ...nominated]) headers.delete(name);
  for (const name of [...headers.keys()]) {
    if (name === 'host' || name === 'forwarded' || name.startsWith('x-forwarded-') ||
        name === MARKER || name === 'content-length') headers.delete(name);
  }
  return headers;
}

export async function proxyBackend(request: Request): Promise<Response> {
  const fail = () => new Response('Bad gateway', { status: 502, headers: { 'cache-control': 'no-store' } });
  const controller = new AbortController();
  const abort = () => controller.abort();
  const timer = setTimeout(abort, TIMEOUT_MS);
  const cleanup = () => { clearTimeout(timer); request.signal.removeEventListener('abort', abort); };
  request.signal.addEventListener('abort', abort, { once: true });
  if (request.signal.aborted) abort();
  // Count bytes as they flow; never accumulate an upload or response in memory.
  const bounded = (stream: ReadableStream<Uint8Array>, limit: number) => {
    let bytes = 0;
    return stream.pipeThrough(new TransformStream<Uint8Array, Uint8Array>({
      transform(chunk, output) {
        bytes += chunk.byteLength;
        if (bytes > limit) { controller.abort(); throw new Error('Proxy size limit'); }
        output.enqueue(chunk);
      },
    }), { signal: controller.signal });
  };
  try {
    if (request.headers.has(MARKER)) throw new Error('Proxy loop');
    const raw = process.env.BACKEND_INTERNAL_URL ||
      (process.env.NODE_ENV === 'development' ? 'http://localhost:8000' : '');
    const backend = new URL(raw);
    if (!['http:', 'https:'].includes(backend.protocol) || backend.username || backend.password ||
        backend.search || backend.hash || backend.pathname !== '/') throw new Error('Invalid backend');
    const incoming = new URL(request.url);
    if (backend.origin === incoming.origin) throw new Error('Proxy loop');
    if (!/^\/(api|media)(\/|$)/.test(incoming.pathname)) throw new Error('Invalid path');
    // Concatenate onto the validated origin: a // or encoded URL in the path cannot select a host.
    const target = new URL(backend.origin + incoming.pathname + incoming.search);
    const headers = cleanHeaders(request.headers);
    headers.set(MARKER, '1');
    // Fetch transparently decompresses; request identity and strip encoding below regardless.
    headers.set('accept-encoding', 'identity');
    const length = request.headers.get('content-length');
    if (length && (!/^\d+$/.test(length) || Number(length) > REQUEST_LIMIT)) {
      cleanup();
      return new Response('Payload too large', { status: 413 });
    }
    const init: RequestInit & { duplex?: 'half' } = {
      method: request.method, headers, redirect: 'manual', cache: 'no-store', signal: controller.signal,
    };
    if (request.method !== 'GET' && request.method !== 'HEAD' && request.body) {
      init.body = bounded(request.body, REQUEST_LIMIT);
      init.duplex = 'half';
    }
    const upstream = await fetch(target, init);
    const responseHeaders = cleanHeaders(upstream.headers);
    responseHeaders.delete('content-encoding');
    // Do not expose a backend host via Location or follow redirects with user credentials.
    const location = upstream.headers.get('location');
    if (location) {
      // URL parsing normalizes controls, backslashes and dot segments. Check the
      // literal settings path too, so normalization cannot widen this exception.
      if (/[\u0000-\u0020\u007f\\]/.test(location) || /%(?:0[0-9a-f]|1[0-9a-f]|7f)/i.test(location)) {
        throw new Error('Unsafe redirect');
      }
      const redirect = new URL(location, target);
      const backendRedirect = redirect.origin === backend.origin &&
        /^\/(api|media)(\/|$)/.test(redirect.pathname);
      // Ingress may give Next an internal request.url. Only explicit server config
      // may name the public origin; never trust client forwarded headers.
      const publicUrl = new URL(process.env.FRONTEND_PUBLIC_ORIGIN || incoming.origin);
      if (!['http:', 'https:'].includes(publicUrl.protocol) || publicUrl.username || publicUrl.password ||
          publicUrl.pathname !== '/' || publicUrl.search || publicUrl.hash) throw new Error('Invalid public origin');
      const settingsRedirect = request.method === 'GET' &&
        incoming.pathname === '/api/v1/gsc-command/oauth/callback' &&
        ['http:', 'https:'].includes(incoming.protocol) &&
        !incoming.username && !incoming.password &&
        redirect.origin === publicUrl.origin && redirect.pathname === '/settings/google' &&
        /^(?:https?:\/\/[^/?#]+)?\/settings\/google(?:[?#]|$)/.test(location);
      if (redirect.username || redirect.password || !(backendRedirect || settingsRedirect)) {
        throw new Error('Unsafe redirect');
      }
      responseHeaders.set('location', redirect.pathname + redirect.search + redirect.hash);
    }
    responseHeaders.delete('set-cookie');
    for (const cookie of upstream.headers.getSetCookie()) responseHeaders.append('set-cookie', cookie);
    const noBody = request.method === 'HEAD' || [204, 205, 304].includes(upstream.status);
    if (!upstream.body || noBody) {
      await upstream.body?.cancel();
      cleanup();
      return new Response(null, { status: upstream.status, headers: responseHeaders });
    }
    const reader = bounded(upstream.body, RESPONSE_LIMIT).getReader();
    const body = new ReadableStream<Uint8Array>({
      async pull(output) {
        try {
          const chunk = await reader.read();
          if (chunk.done) { cleanup(); output.close(); }
          else output.enqueue(chunk.value);
        } catch { cleanup(); controller.abort(); output.error(new Error('Upstream stream interrupted')); }
      },
      async cancel() { controller.abort(); cleanup(); await reader.cancel().catch(() => {}); },
    });
    return new Response(body, { status: upstream.status, headers: responseHeaders });
  } catch {
    controller.abort();
    cleanup();
    return fail();
  }
}
