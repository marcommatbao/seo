# DFS reference destination candidates — 2026-12-11

## Evidence and scope

The main agent captured ACTUAL live structural evidence from deployed HEAD
`b44bb17`: 27 raw references had exact host `google.com`, path `/goto`, a query,
and the key `url`. Prior sanitization collapsed these to one
`https://google.com/goto`. This evidence supports extracting a candidate from
that shape. It does not reveal actual query values or prove 27 distinct final
publishers. No live payload, query values, auth-state or secrets were read for
this implementation. Earlier historical references remain unknown; this change
neither reconstructs them nor establishes their original destinations.

## Implementation

`safe_reference_url` is a pure helper used only by the DFS adapter. Extraction
accepts exact HTTPS authority `google.com` or `www.google.com`, exact `/goto`,
at most 2048 raw characters and 16 strictly parsed fields, and exactly one
`url` key after standard `parse_qsl` decoding. There is no second unquote.
Duplicate keys (including encoded aliases), malformed percent/field syntax,
empty destinations, residual percent escapes and nested redirect destinations
fail closed. `/url` is not supported for extraction. Explicit authority ports
are outside the observed intermediary shape.

Destinations must pass the unchanged `safe_url` policy and additional DNS-name
syntax/IDNA round-trip checks. IP literals, numeric hosts, single-label names,
local/internal/reserved suffixes, userinfo, controls, backslashes, invalid or
nonstandard ports and overlong URLs are rejected. This is conservative syntax
validation, not a DNS lookup or guarantee of public DNS resolution. No network
requests, redirect following or publisher fetching occur.

Accepted candidates contain scheme, normalized hostname and path only; query
and fragment are removed before deduplication, cache consumption or output.
Deduplication uses that actual sanitized destination, never the declared domain.
The original raw ordinal is assigned before filtering and deduplication.
Repeated downstream `safe_url` calls preserve the normalized candidate.

The bounded `resolution_kind=google_goto_url_candidate` is retained in existing
JSON `source_references`, distinguishing a normalized provider link candidate
from a fetched publisher. Existing domain citation matching can match its
actual domain. Unresolved links remain sanitized intermediary evidence with
`resolution_kind=unresolved_intermediary`; they cannot establish a Google
citation or a complete negative result. DFS completeness remains null.
SerpAPI parsing and the original `safe_url` implementation are unchanged.
No schema migration is required.

Opt-in diagnostics retain original intermediary classification, hostname,
query presence and allowlisted key names, adding only sanitized `candidate_url`,
boolean `destination_candidate` and enum `resolution_kind`. Query values and
unrecognized field names are never returned, logged or persisted by this
helper. The route allowlists the new fields. The existing diagnostic one-task
limit, authorization, timeout and request scope remain unchanged.

## Offline verification

Tests use the existing `/tmp/run-geo-aio-offline.py` bootstrap: sockets denied,
settings env-file disabled, fixture-only in-memory SQLite. No external DB was
accessed. Existing dependencies only; no install, live call, commit, push or
deployment.

From the repository root, the final run used absolute test paths beneath
`/home/coder/workspace/projects/seo-geo-release-20261211/backend/tests/` and
absolute `PYTHONPATH=/home/coder/workspace/projects/seo-geo-release-20261211/backend`:

```text
/usr/bin/python3 /tmp/run-geo-aio-offline.py -q
  test_geo_reference_destination.py
  test_geo_aio_parser_patch.py
  test_dataforseo_diagnostic.py
  test_aio_integrity.py
  test_geo_evidence_readback.py
  test_geo_prompt_sets.py
  test_geo_scan_prompt_scope.py
  test_geo_scan_context.py
  test_geo_serpapi_followup.py
  test_geo_nullable_consumers.py
  test_geo_audit_evidence.py
```

Final result: **261 passed**, one existing Pydantic class-config deprecation
warning, 16.26 seconds. `git diff --check` passed.

Synthetic tests cover direct and once-encoded destinations, duplicate `url`,
field bounds, malformed and unsafe destinations, nested redirects, opaque
fallback, no serialized secret values, two-stage sanitization, all 27 distinct
synthetic paths with raw ordinals, endpoint candidate diagnostics and persisted
candidate provenance through independent SQLite readback.

## Limits and expansion

A normalized candidate is provider reference evidence, not a network-verified
final publisher. Unknown and historical destinations stay unresolved. Expanding
to `/url`, different hosts/paths/query keys, recursive decoding or fetched-final
publisher claims requires new structural evidence and explicit provider-contract
and product-wording review. No current wording should claim that candidates
were fetched, network verified or establish complete reference coverage.

## Main deployment and live outcome

Code `40e6a93` was pushed to existing GitHub main. First deployment
`cmxisvqt903co0i5fp9urvp5v` failed during source transfer after 240 seconds; no
build/code failure was established. Immediate retry was blocked by platform
cooldown, without bypass. Subsequent deployment `cmxit3k4i03gb0i5fl2u4mc2a`,
job `cmxit3k4v03gn0i5fmkd2lnhk`, succeeded. Backend health returned **200**.

Main then made exactly one authorized diagnostic query in workspace 1, using
existing scoped credentials. Response **200**, status `observed`, AIO present.
**14 raw structural references** all reported `unresolved_intermediary`; sanitized
references remained one `https://google.com/goto`, ordinal 1. No destination
candidate passed the supported strict contract, `references_complete=null`.
Safe result evidence: `/tmp/geo-destination-live-40e6a93.json`.

Thus actual deployment/provider dispatch and fail-closed unknown behavior are
verified, but **live final-source comparison is not complete**. The response does
not expose which private raw-value constraint failed; do not infer whether values
were opaque, nested or malformed. No raw URL values were printed, no redirect
fetch or repeated paid query was attempted, and validation was not relaxed to
manufacture success. Further resolution requires a provider-supported destination
contract or sanitized structural failure reason reviewed without secret leakage.
BA/Factory RBAC and Gate 2 gaps remain as recorded in the decision documents.
