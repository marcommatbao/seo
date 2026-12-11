# Bounded GEO AIO parser/provenance patch — 2026-12-11

Base: clean release HEAD `2c577c9`. Scope supplied by owner after triage run
`97e953c8858e485fb23dec7dabf83a8f`; that live run was not accessed in this work.

## Evidence and changes

- `backend/app/services/dataforseo_service.py`, `check_serp_ai_overview`:
  release source required `ref.domain` and deduplicated by domain in both
  `ai_overview.references` and `ai_overview.items[].references`. Valid URL-only
  references were dropped; separate pages on one host were collapsed.
  Both existing shapes now share URL validation, derive the domain from the
  validated URL, and deduplicate by sanitized URL. Malformed reference entries
  and non-list reference collections are ignored. No recursive or speculative
  provider structures were added.
- Review regression corrected: filtering unsafe references and deduplicating in
  the DFS adapter previously renumbered citations in `observe`. The adapter now
  assigns `_source_ordinal` from the original reference traversal (nested lists,
  then top-level lists), counting invalid and duplicate entries before extraction.
  It generates the field itself, ignoring provider numeric/rank fields, and keeps
  the first sanitized URL's ordinal. `observe` accepts only exact positive `int`
  values in 1–100 (excluding bool); invalid/out-of-bound ordinals leave citation
  position unknown while retaining valid URL evidence. Caches without this internal
  field retain the existing enumerate fallback. The internal field is not exposed
  in persisted `source_references`; provider provenance and unknown completeness
  remain unchanged.
- URL validation reuses `aio_integrity.safe_url`: HTTP(S), host required,
  no userinfo, controls, backslashes, invalid ports or unsupported ports.
  Existing privacy policy removes query/fragment; distinct paths on the same
  host survive. URLs differing only by removed query/fragment remain indistinguishable.
- `backend/app/services/web_scraper.py` tags successful SerpAPI cache payloads;
  the DFS adapter tags its returned observations, including failures.
- `backend/app/services/aio_integrity.py` maps only known provider tags to
  `serpapi_serp_cache/v1` / `dataforseo_serp_cache/v1` and
  `google_aio_serpapi` / `google_aio_dataforseo`. Missing/unrecognized provider
  tags remain unknown, including old untagged cache entries.
- `backend/app/services/ai_visibility_service.py` no longer overwrites the
  model with DataForSEO. Existing scan persistence and overview readback fields
  preserve model and observation provenance; no schema/migration was needed.
- Neither adapter asserts reference completeness. Missing/empty references
  with AIO present remain unknown citation evidence. Existing explicit
  `references_complete=True` contract remains supported; this patch does not
  generate that assertion. Observed absence of AIO retains existing behavior.

## Offline validation

All runs used system `/usr/bin/python3`, existing dependencies, an in-memory
SQLite default DB, fixture-only credentials, disabled Settings env-file loading,
and socket `connect` / `connect_ex` replaced with a raising offline guard.
Tests may create their own temporary fixture SQLite databases. No actual DB,
provider, auth-state, secrets, network, installs, scans, builds or deployment
were used. No frontend/API schema contracts were changed, so frontend tests
and TypeScript checks were not required.

From the repository root, the equivalent pytest selection (with the offline
bootstrap described above, saved as `/tmp/run-geo-aio-offline.py`) was:

```sh
PYTHONPATH=backend /usr/bin/python3 /tmp/run-geo-aio-offline.py -q \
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

Original validation: **219 passed, 1 warning in 29.81s**. Warning: existing Pydantic
class-based config deprecation in `app/schemas/auth.py:52`.
Raw output: `/tmp/geo-aio-parser-patch-tests-root.log`.

Ordinal correction rerun using the exact explicit selection above from repo root:
**238 passed, 1 warning in 26.81s**. Raw output:
`/tmp/geo-aio-ordinal-tests.log`. This adds 19 cases: top/nested invalid-first
(position 2) and duplicate-before-target (position 3), strict internal ordinal
bounds/types, legacy enumerate fallback ignoring provider numeric fields,
out-of-bound adapter ordinals, and both ordering cases through scan persistence
and independent SQLite readback. The warning is the same existing Pydantic
config deprecation. No real providers, DB, auth-state or secrets were accessed.
New fixtures cover URL-only references, same-host distinct paths, duplicate
URLs, unsafe/malformed URLs, top/nested/combined known structures, unsupported
deeper shapes, missing/empty/null lists, SerpAPI adapter identity, unknown and
failed provider provenance, and both providers through real scan persistence
and independent SQLite overview readback.

An initial interpreter attempt failed before collection because the existing
`/tmp/geo-release-audit-venv` lacked Pydantic; no install was attempted. An
initial run from `backend/` produced 185 passes, 4 failures and 28 setup errors
because existing tests use repository-root-relative paths. The corrected root
run above passed without changing those tests.

`git diff --check` passed. No commits or publication were performed.

## Limits and remaining owner-only actions

The historic live root cause remains unknown. Source defects and offline
regressions establish possible loss/misattribution paths, not which path
caused any historical row. No historical rows were backfilled or relabeled.
No new diagnostic feature or completeness inference was introduced.

Main/owner must review and publish the patch, perform any authorized live
verification using newly captured provider evidence, and confirm provider,
model and citation readback for fresh observations. Historical correction
requires original trustworthy evidence and separate owner action; do not
infer it from the provider currently configured. Full product acceptance,
BA acceptance and production verification remain outstanding. User management,
role policy, HeadingTreeView and existing UI warnings were untouched.

## Additional tenant regression result

```sh
PYTHONPATH=backend /usr/bin/python3 /tmp/run-geo-aio-offline.py -q \
  backend/tests/test_tenant_credentials.py backend/tests/test_tenant_isolation.py
```

Result: **57 passed, 1 failed, 74 warnings in 113.85s**.
Failure: `test_tenant_isolation.py::test_T2_routes_taking_workspace_id_are_guarded`.
Review result: **T2 is a pre-existing source baseline finding**, outside this
parser correction. Its static route/dependency audit reports routes across backlink catalog,
content planner and GEO CDP/evaluations as missing its recognized guard.
This is not an observed cross-tenant request exploit. No tenant suite was
rerun for the ordinal correction; the source baseline review does not establish
that the entire tenant suite is green. No
route declarations, dependencies, user management or role policy were changed.
Owner must separately assess it; this broader suite is **not green**.
Raw output: `/tmp/geo-aio-parser-patch-tenant-tests.log`.

## Exact changed files (7)

1. `backend/app/services/dataforseo_service.py`
2. `backend/app/services/web_scraper.py`
3. `backend/app/services/aio_integrity.py`
4. `backend/app/services/ai_visibility_service.py`
5. `backend/tests/test_geo_aio_parser_patch.py` (new; 38 parametrized cases)
6. `backend/tests/test_geo_evidence_readback.py` (2 provider cases + 2 ordinal persistence cases)
7. `docs/GEO-AIO-PARSER-PATCH-20261211.md` (this report)

Total added regression cases: **42** (23 original + 19 ordinal correction cases). Existing tests were not weakened.

## Publication and live verification — 2026-12-11

Code commit `6d4188b` pushed to existing GitHub main; backend-only deployment
`cmxinzmrd00xp0i5f0dc82nwx`, job `cmxinzmrq00y10i5f5kztp5ps` succeeded.
Backend `/health` returned 200. No migration, configuration, role, historical row
backfill or frontend source change was performed.

One user-authorized quick scan, workspace 1 / matbao.in, one explicit prompt,
returned **200** with **one unique prompt / two engine rows**. AIO response and
subsequent authenticated overview both report **`google_aio_serpapi`** and
**`serpapi_serp_cache/v1`**, verifying actual provider provenance and persisted
readback rather than a fixed DataForSEO label. The AIO observation was `observed`
but had zero source references, citation/position/completeness remained **null**.
Coverage matched on scan and readback: **valid 1 / missing 1 / errors 0**,
`measurement_complete=false`. No monetary cost was returned, so paid amount is
unknown. Temporary safe-field-only result: `/tmp/geo-parser-live-6d4188b.json`.

This verifies live SerpAPI provenance/readback and truthful missing evidence. It
DOES NOT validate a real DataForSEO response with references, explain historical
missing references, or establish complete engine coverage. DataForSEO extraction,
unsafe URL filtering and ordinal persistence have offline fixture evidence only.
Fresh Gemini rows have no AIO-specific measurement status in scan response;
overview uses `legacy_unknown` for that absent status. That marker is not proof
that this newly measured Gemini result is historical; future generic-engine
status work must not infer age from the AIO-only helper fallback.

The source review found GEO CDP/evaluation guards behind helper calls unrecognized
by T2, without a new bypass demonstrated. Flags for unrelated modules remain
unresolved; restricted non-admin live verification, BA decisions and full product
acceptance are not claimed complete. Browsers closed after verification.
