# GEO provenance and SerpAPI follow-up — 2026-12-11

Scope: the two confirmed remaining bugs from source triage
`af79da593de44d63a3d1a4f3131dffa5`, implemented on HEAD `1d79654`.
Tenant tests and GEO-CLOSEOUT documents belong to another worker and were not edited.

## Changes and evidence

- `frontend/src/lib/aio-observation.ts`: explicit label for
  `serpapi_serp_cache/v1`; absent/unrecognized provenance gets a neutral unknown-source
  label. Missing provider identity no longer implies old data, including fresh
  Gemini observations. Existing timestamp formatting, measurement status, nullable
  signals and denominator eligibility remain intact. Genuine legacy rows still
  lack verified measurement status; their age is not inferred from missing provenance.
- Read `/home/coder/.claude/skills/ui-ux-resource-navigator/SKILL.md` before editing.
  This is a correction of a false source/age statement in an existing shared helper,
  with no new UI workflow, layout, asset or dependency. New centralized strings are
  **[ĐỀ XUẤT — chờ duyệt BA]**; no BA approval is claimed.
- `backend/app/services/web_scraper.py`: retain initial and fetched AIO payloads,
  extract supported text from each in initial/fetched order, and suppress exact
  repeated extracted text. Merge both `sources` and `references` arrays in that
  same response order (`sources` then `references` within each payload).
  Reuse `aio_integrity.safe_url` for validation, query/fragment removal and URL
  deduplication. Keep first occurrence and adapter-owned raw entry ordinal before
  filtering/deduplication; provider-supplied rank/ordinal fields are not trusted.
- The existing follow-up condition is unchanged: a `serpapi_link` must exist and
  initial `text_blocks` must be absent/empty. There are at most two HTTP requests,
  each using the existing `httpx.AsyncClient(timeout=30)`. This is the existing
  per-client timeout setting, not a new total wall-clock deadline. No new endpoint,
  paid fallback, polling, retry or token-only request path was added.
- Follow-up exceptions/timeouts retain initial text and references. Presence of
  references never sets completeness: downstream `references_complete` remains
  unknown. No new provider/token contract or live compatibility claim is made.

## Offline validation

From repository root, with existing dependencies and the pre-existing offline
bootstrap (network connections denied; fixture-only SQLite settings):

```sh
PYTHONPATH=backend /usr/bin/python3 /tmp/run-geo-aio-offline.py -q \
  backend/tests/test_geo_serpapi_followup.py \
  backend/tests/test_geo_aio_parser_patch.py \
  backend/tests/test_aio_integrity.py \
  backend/tests/test_geo_evidence_readback.py \
  backend/tests/test_geo_audit_evidence.py \
  backend/tests/test_geo_prompt_sets.py \
  backend/tests/test_geo_scan_prompt_scope.py \
  backend/tests/test_geo_scan_context.py \
  backend/tests/test_geo_item3_isolation.py \
  backend/tests/test_geo_nullable_consumers.py \
  backend/tests/test_aio_pilot.py \
  backend/tests/test_aio_pilot_budget.py \
  backend/tests/test_geo_evaluations.py
```

Result: **250 passed**, one existing Pydantic class-config deprecation warning,
44.49 seconds. Raw output: `/tmp/geo-provenance-followup-tests.log`.
The new follow-up file contributes **12 cases**: initial answer/input_text plus
fetched blocks/list text and references, reference-only follow-up, failure/timeout,
URL duplicates/unsafe URLs and original ordinals, unchanged request gating, and
empty/repeated follow-up payloads. Mock clients assert request count and timeout.

Frontend commands use existing `frontend/node_modules` from `frontend/`:

```sh
node --test tests/aio-observation.test.mjs
./node_modules/.bin/eslint src/lib/aio-observation.ts tests/aio-observation.test.mjs
./node_modules/.bin/tsc --noEmit --incremental false
node --test tests/geo-audit-readiness.test.mjs
```

Helper tests: **8 passed** (including fresh Gemini/SerpAPI and genuine legacy).
Scoped ESLint: **passed**, no diagnostics. Full frontend TypeScript check:
**passed**, no diagnostics. GEO audit readiness rendering tests: **3 passed**.
Total frontend tests in this run: **11 passed**. No build was run.

## Limits

No real provider/network, real database, authentication state, secrets, install,
commit, push or deployment was used. Existing tests may create isolated SQLite
fixtures. No browser/mobile/accessibility or live provider verification was run.
No build is needed for this pure helper/string and scraper change if TypeScript
checks pass; no build has been run. Main retains all live actions.
