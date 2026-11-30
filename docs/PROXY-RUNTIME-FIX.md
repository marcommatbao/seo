# Runtime API/media proxy

The release at fead2a4 used Next.js build-time rewrites. Changing a running
standalone frontend's BACKEND_INTERNAL_URL could not change the baked rewrite
destination. API/media optional catch-all route handlers now read that variable
per request using the Node runtime. Static rewrites and their obsolete proxy
timeout setting have been removed. No backend URL is compiled into the proxy.

Set BACKEND_INTERNAL_URL in the **frontend runtime** to the trusted backend
origin, with http/https, optional port and optional final slash. Credentials,
path prefixes, query strings and fragments are rejected. Production has no
fallback; development alone defaults to http://localhost:8000. NEXT_PUBLIC_API_URL
is deliberately not a proxy configuration source. A new frontend build containing
these handlers is required once; subsequent runtime env changes require only the
platform's usual process restart. No Dockerfile change is necessary.

The proxy preserves paths, trailing slashes, query strings, standard HTTP
methods, authorization, cookies, response status and end-to-end headers,
including separate Set-Cookie values. It removes hop-by-hop headers and
client-controlled Host/Forwarded/X-Forwarded-* values. Upstream Host comes from
the configured origin. Fetch uses manual redirects: only redirects to the same
backend origin under /api or /media are returned, as relative URLs. External
redirects (including external OAuth redirects) fail with 502; integrations needing
those must use an explicitly reviewed redirect policy. Redirects are never followed
with credentials. A hop marker prevents recursive proxying, including aliases;
a direct same-origin target is also rejected. The target is never selected by a
request header, query parameter or path URL.

Uploads and downloads stream with backpressure, capped at 64 MiB and 256 MiB
respectively, with a 300-second total deadline including response streaming.
Known oversized request lengths return 413. Unknown-length uploads exceeding
the cap fail with 502 before response headers. Network/configuration/unsafe
redirect failures return a generic, non-cacheable 502 without upstream details.
Once response headers are sent, timeout, size-limit or upstream stream failures
terminate the stream; HTTP status cannot then be changed. Client abort and
response cancellation abort upstream work. GET/HEAD do not forward request bodies.
Native fetch decompresses responses, so encoding and length headers are removed.
This is an HTTP proxy, not a WebSocket upgrade tunnel. Streaming deployments must
also allow the frontend timeout at their ingress.

## Verification (offline)

Node 22, using the existing source workspace TypeScript toolchain without installing
packages. A temporary node_modules symlink in this clone is removed after checks.

```sh
node frontend/node_modules/typescript/bin/tsc frontend/src/lib/backend-proxy.ts \
  --outDir /tmp/genseo-proxy-test --target es2022 --module commonjs \
  --lib es2022,dom,dom.iterable --types node \
  --typeRoots frontend/node_modules/@types --skipLibCheck --strict
node frontend/tests/backend-proxy.test.cjs /tmp/genseo-proxy-test/backend-proxy.js
node frontend/node_modules/typescript/bin/tsc --project frontend/tsconfig.json \
  --noEmit --incremental false
```

The focused tests use an ephemeral private loopback HTTP server and mocked fetch
streams. They cover runtime env changes, missing/invalid production config,
401, auth/cookies, multiple Set-Cookie headers, methods, body, query/trailing slash,
media/range, hop headers, redirects, decompression, oversized declared and streamed
uploads, response byte cap, client abort/cancellation and connection failure.
No paid/external authenticated API or live frontend was called. No install,
deployment, commit or push was performed. Main must review/build/deploy, then
verify auth/me and catalog against the live frontend. Rollback: restore the prior
frontend image; runtime environment can stay configured, but the prior image
still has its baked rewrite limitation.

Results: all 3 focused test groups passed; full frontend TypeScript check emitted
no diagnostics; focused ESLint and git diff --check passed. The 300-second
deadline was tested with an accelerated timer, not a five-minute real wait.
CLAUDE.md was absent in this release clone; the source workspace copy was read
without modifying that workspace. A full Next standalone build and live ingress
behavior remain unverified.
