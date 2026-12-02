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
backend origin under /api or /media are returned, as relative URLs, plus the
narrow Google callback exception below. Other external redirects, including OAuth
provider authorization redirects, fail with 502; there is no general OAuth
provider or arbitrary OAuth destination allowance. Redirects are never followed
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

## Google callback redirect exception

Only an incoming GET with exact pathname
`/api/v1/gsc-command/oauth/callback` may return an upstream redirect to the
exact HTTP(S) incoming `request.url` origin and exact `/settings/google` path.
The public callback registration is in `backend/app/main.py` and
`gsc_command_center.py`; it calls `google_oauth.handle_callback`, whose
`_redirect` prefixes the configured FRONTEND_URL. No alternative Google callback
registration was found; `/api/v1/google/oauth/callback` is not allowed.

The returned Location contains only pathname, query and fragment, preserving
Google success/error/state parameters. Other methods, callback trailing slashes,
other settings routes, path lookalikes, encoded/dot-segment path variants,
credentials, controls, backslashes and different origins fail with 502.
A query containing the callback or destination path cannot grant this exception.
Relative upstream `/settings/google` resolves against the backend origin and
therefore does not qualify. Existing same-backend /api and /media redirects
remain allowed. Redirects are still manual; cookies, binding handling,
authorization and method forwarding are unchanged. No backend code is changed.

The origin authority is solely `request.url`, never Host, Forwarded or
X-Forwarded-* headers read by this helper. Next/ingress must supply the intended
public scheme/host/port in that URL. The checked middleware adds forwarded
headers but does not rewrite the request URL itself. This source review cannot
verify what URL Next constructs behind a live ingress, including framework or
platform host rewriting. If Next supplies an internal origin, a configured
public FRONTEND_URL redirect fails closed with 502. There is no hidden fallback
to an external origin or untrusted header; validate the request URL at deployment.
WHATWG URL parsing already normalizes incoming URLs before pathname comparison;
this helper cannot recover pre-normalization request bytes. Upstream Location
also receives a literal exact-path check to reject normalized destination aliases.

## Verification (offline)

Node 22, using the existing source workspace TypeScript toolchain without installing
packages. The existing frontend/node_modules symlink supplies dependencies; it is unchanged.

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

Results (callback fix): all 4 focused test groups passed (3 existing groups plus
the callback allow/deny matrix); full frontend TypeScript check emitted
no diagnostics; focused ESLint and git diff --check passed.
The helper passes default ESLint. The CommonJS executable test passes with
`--rule '@typescript-eslint/no-require-imports: off'`; default lint on that file
reports five pre-existing require-import violations. No lint config was changed. The 300-second
deadline was tested with an accelerated timer, not a five-minute real wait.
CLAUDE.md was absent in this release clone; the source workspace copy was read
without modifying that workspace. A full Next standalone build and live ingress
behavior remain unverified.
