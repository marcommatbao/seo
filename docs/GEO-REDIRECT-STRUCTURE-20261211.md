# DFS reference URL structure diagnostics — 2026-12-11

Baseline HEAD: `9cedec3`; prior triage: `19ca1739676f4c2fba066c0045c4a14d`.
This patch supplies observations for a newly authorized diagnostic query. It does
not establish the historic root cause or make a final source/destination claim.
No live provider query was executed to validate this patch.

`reference_url_structure` is pure and accepts at most 2048 characters. It returns
only `classification`, `hostname`, `query_present` and `query_keys`. Invalid input
returns `invalid`, null, false and an empty list. Hostnames are lowercase IDNA DNS
names (round-trip checked), at most 253 ASCII characters, with labels of 1–63
characters, at least two labels and an alphabetic or IDNA TLD. IP literals,
ambiguous numeric hosts, empty labels, underscores, userinfo, nonstandard ports,
controls, backslashes and unsupported URL schemes fail closed. Declared provider
hostnames are omitted entirely.

Only exact `google.com` and `www.google.com` with exact paths `/goto` or `/url`
classify as `google_intermediary`; their other paths classify as `other_google`.
Other valid hosts classify as `direct_candidate`. These names describe syntax,
not a provider redirect contract, resolved destination or citation evidence.

Query parsing permits at most 16 fields, requires key=value syntax and nonempty
keys, and fails closed on malformed fields, percent encoding, plus encoding or
semicolon syntax. Only literal key names `q` and `url` may be returned, sorted
and unique; all other names and all values are discarded. Fragments and paths
are absent from the structural result. No destination is decoded or fetched.

The service keyword-only flag `reference_diagnostics=False` preserves ordinary
scan behavior. Only `/aio-diagnostic` opts in. A separate ephemeral result key
collects the first 100 raw references, including invalid entries and duplicates,
with original one-based `source_ordinal` before existing URL deduplication.
The route explicitly filters fields, enum, exact types and bounds; unknown fields
are dropped. Existing sanitized references, citation matching, `safe_url`, and
`references_complete=null` semantics remain unchanged. No new cache/database
writes or logging were introduced. Existing byte, rate, task and timeout guards
remain unchanged. No credentials, auth state, historical data or provider choice
were changed.

Offline verification from the repository root (existing dependencies only):

```sh
PYTHONPATH=backend /usr/bin/python3 /tmp/run-geo-aio-offline.py -q \
  backend/tests/test_dataforseo_diagnostic.py \
  backend/tests/test_geo_aio_parser_patch.py \
  backend/tests/test_geo_serpapi_followup.py \
  backend/tests/test_aio_integrity.py \
  backend/tests/test_geo_audit_evidence.py \
  backend/tests/test_geo_evidence_readback.py \
  backend/tests/test_geo_scan_context.py
```

The runner blocks socket connections and uses in-memory SQLite fixtures. Tests
cover secret query/fragment omission in serialized structures and route output,
malformed/encoded/over-limit queries, exact host/path classification and spoofed
hosts, strict DNS/IDNA, 2048-character and 16-field boundaries, 100 raw ordinals,
deduplicated sanitized references and default scan exclusion, plus existing
parser, followup, integrity, evidence and context regressions.

Final result: **168 passed**, one existing Pydantic class-config deprecation
warning, 13.37 seconds. `git diff --check` passed. No network/provider calls,
external DB operations, installation, commit or deployment were performed.
