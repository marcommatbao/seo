# BL3 bounded source capture

Main independent validation: from backend, ran the two named commands below
with JUnit outputs `/tmp/bl3-fetch-main.xml` and `/tmp/bl3-parser-regression-main.xml`:
**64 fetch tests passed in 1.62s; 65 parser tests passed in 0.69s**. Scoped
py_compile and diff whitespace checks passed. No actual DNS/HTTP/TLS network
connection, live CMS write, commit/push or deployment was performed.

Library only: `backend/app/backlink_catalog/safe_fetch.py`. CMS draft remains
**BLOCKED**. Publishing followed by hiding/deleting is not an acceptable draft
implementation. This slice adds no route, UI, job, activation, persistence, paid
provider, rendering or full CMS fix.

Call `await fetch_and_analyze(source_url, target_url, FetchPolicy(terms_reviewed=True))`.
The immutable policy defaults to a closed gate: no DNS or HTTP without the explicit
caller assertion. The assertion is not verification of terms, ownership, or legal
permission. Only the source is fetched. Target validation and matching are lexical;
the target is never resolved or requested.

## Network boundary

The real default transport uses stdlib sockets and HTTPResponse, not the legacy
`safe_fetch` helper. Each request resolves A/AAAA once, validates every unique
address with the existing pure `is_blocked_ip`, then connects directly to one
numeric address. Mixed public/private answers, empty answers and more than 16
unique IPs are rejected. The peer IP must match. HTTPS uses the default certificate
verifier with the original hostname as TLS server name; Host preserves that
hostname. There is no second resolution, proxy discovery, netrc, ambient client,
cookie jar, authentication, arbitrary caller headers or automatic redirect.
No retry/fallback IP is attempted.

Only HTTP/HTTPS with their standard ports are accepted. Credentials, controls,
encoded controls/backslashes, zones, internal names and obscure numeric hosts are
rejected. The parser's existing lexical policy conservatively excludes **all IPv6
URL literals**, including public ones; public IPv6 DNS answers are supported and
validated, including mapped IPv4, 6to4 and NAT64 address classification. The utility
module has no package initializer or application-startup import. No parser policy
was changed.

Redirects are manual, at most three per page, with a fresh resolve/validate/pin at
each request. HTTPS downgrade is rejected. Before every destination page, its
robots.txt is checked. Robots redirects have their own three-hop limit and must
stay on exactly the same origin. Thus at most four page requests and sixteen
robots requests can occur; all share one total budget. No unrelated crawl occurs.

Robots: 404 allows; 401/403 and all other non-200 statuses block as unknown/denied.
200 requires UTF-8 text/plain and a supported robotparser document. Malformed or
unsupported directives and wildcard/end-anchor rules fail closed; this is a
conservative subset, not full RFC 9309 implementation. Empty documents allow.
The fixed meaningful agent is `GenSEO-SourceEvidence/1.0`, never Googlebot.
No login, CAPTCHA or authentication bypass is attempted.

## Bounds and output

Defaults: 15 seconds total, 3 seconds per blocking socket operation; policy cannot
exceed 30/5 seconds or 32 IPs. Async work runs in a worker thread. Timeout or task
cancellation closes/shuts down the active socket and cancellation propagates.
**System DNS cannot be forcibly cancelled**: the async caller can time out, but
its worker can remain blocked until the OS resolver returns. No connection starts
after that late return. Executor shutdown (including asyncio.run) can wait for
such a thread. This is a bounded connection policy, not a hard-stop DNS guarantee.
Deployments needing hard resolver resource bounds need a separately bounded
resolver service/process; this library is not activated by this change.

Bodies are streamed without decompression: document cap 1 MiB, robots cap 64 KiB.
Compressed responses are rejected even though identity encoding is requested.
Status/header/chunk framing/trailers share a 32 KiB line-byte cap; stdlib also
limits header count. Duplicate critical headers, malformed framing, interim
responses and incomplete declared lengths fail closed. Socket timeouts and the
outer total timeout cover slow streams. Responses and sockets close on all paths.
Only status 200 text/html, complete EOF, strict UTF-8 yields a capture; no replacement
decoding. The unchanged parser has its own smaller byte/character limits and may
therefore reject a complete transport capture. Hashes reflect the actual UTF-8
bytes, including BOM when present.

Raw capture and exact query-bearing identities stay inside the adapter and are
passed directly to the unchanged parser. The public helper returns EvidenceResult,
not HTML or a serializable capture object. Display URLs remove queries/fragments;
this is **not general DLP** (paths/anchor text may contain sensitive content).
Failure output uses controlled codes, never exception messages, DNS answers or
provider HTML. The library logs nothing. No failure implies a lost backlink.

Capture metadata says GET, browser_rendered=false and complete only after EOF.
JS/login/challenge assessments remain unknown. Positive static matches can be
reported; absence cannot establish absence on a live rendered page. Parser origin
labels remain `caller_supplied_html` / `supplied_html_unverified_origin` and
`live_verified=false`, even though this adapter validates transport origin. No
score, indexing claim, legacy Backlink activation or persistence follows.

## Offline validation

Run separately from backend/, excluding the DB parent conftest:

```sh
python3 -m pytest -q --confcutdir=tests/bl3_fetch tests/bl3_fetch
python3 -m pytest -q --confcutdir=tests/bl3_fetch tests/test_backlink_evidence_parser.py
python3 -m py_compile app/backlink_catalog/safe_fetch.py tests/bl3_fetch/conftest.py tests/bl3_fetch/test_safe_fetch.py
```

The suite mocks DNS, socket and TLS functions of the **actual default transport**,
checks the numeric connect destination, single DNS call, TLS hostname, Host header,
resource closure, hostile addresses, redirects, robots, framing and byte limits.
AF_INET/AF_INET6 sockets are denied by the fixture; asyncio's local AF_UNIX self-pipe
is allowed. No external request, provider, DB, application entry point, dependency
installation or configuration/secret read is used. TLS cryptography and OS resolver
behavior are not integration-tested here. No network-backed test was run.
