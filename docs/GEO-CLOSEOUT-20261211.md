# GEO / AI Defense guard closeout — 2026-12-11

Baseline reviewed: `1d79654`. Scope: the exact 47 T2 failures recorded in
`/tmp/geo-aio-parser-patch-tenant-tests.log`. No route implementation, role policy,
tenant semantics, user management, live DB/provider/auth-state or deployment changes.

## Verified guard matrix

| Flagged family | Routes | Actual guard chain |
| --- | ---: | --- |
| Backlink catalog (including brand, draft, evidence and fetch dependencies) | 30 | FastAPI dependency tree → factory `access` → closure-bound `workspace_guard`, verified identical to `assert_workspace_access`; writer additionally restricts admin/superadmin |
| CDP (including factory-created evidence endpoints) | 8 | endpoint → `scope(db, user, workspace_id)` → `assert_workspace_access`; existing admin/internal/site restrictions retained |
| GEO evaluations | 3 | endpoint → `access([workspace_id], user, db)` → loop over supplied workspaces → `assert_workspace_access(wid, user, db)` |
| Planner evidence/review/baseline | 6 | endpoint → exact evidence/draft/measurement helper → `_evidence_item` → imported CDP `scope` → `assert_workspace_access`; existing pilot/role restrictions retained |

All 47 HTTP requests used the actual production router/dependency graph with only
identity and fixture database dependencies replaced. Tenant B requesting internal
workspace 2 returned **403 or 404 for every route**, including writes with valid
planner bodies; 401/422/503 are not accepted as isolation evidence. Fixture data
is local temporary SQLite. No new concrete tenant bypass was demonstrated.

The checker adds only bounded explicit helper edges with callable/closure identity,
AST calls and argument forwarding. It does not add allowlist entries or generic
transitive helper/source-substring recognition. Existing legacy substring patterns
remain unchanged and are a limit of the older checker outside this task.

## Negative controls and results

`backend/tests/test_tenant_guard_chains.py`: **8 passed**, 73 existing warnings,
58.72s (`/tmp/geo-guard-chains-final.log`). Includes the 47-route HTTP matrix,
five helper-family controls, a catalog closure control and AST controls.

Helper controls use an allowed internal identity so independent pilot restrictions
cannot mask the guard seam: a temporary denying leaf raises 403 through the actual
helper chain; replacing that leaf with a no-op permits the call and causes checker
recognition to fail. Catalog uses the real guard with a foreign tenant (404), then
an isolated no-op factory guard (200 and checker rejection). AST controls reject
comment-only guards, an `if False` guard and forwarding a constant workspace.
These are isolated test mutations; no production callable is modified persistently.

T2 rerun: **1 passed, 25 deselected**, 72 existing warnings, 9.05s
(`/tmp/geo-t2-final.log`). `git diff --check` passed.

Initial new-test run failed because a test fixture attached the production router
to a different app, losing identity overrides; negative fixtures also incorrectly
assumed admin workspace lists restrict admins. Those fixture assumptions were
corrected to preserve existing authorization semantics, without changing policy.

All commands ran from repository root through the existing network-denying offline
bootstrap, with explicit filenames only:

```sh
PYTHONPATH=backend python3 /tmp/run-geo-aio-offline.py -q \
  backend/tests/test_tenant_guard_chains.py
PYTHONPATH=backend python3 /tmp/run-geo-aio-offline.py -q \
  backend/tests/test_tenant_isolation.py -k T2
PYTHONPATH=backend python3 /tmp/run-geo-aio-offline.py -q \
  backend/tests/test_tenant_isolation.py \
  backend/tests/test_tenant_credentials.py \
  backend/tests/test_tenant_jobs.py \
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
  backend/tests/test_geo_evaluations.py \
  backend/tests/test_cdp_bigquery.py \
  backend/tests/test_cdp_evidence.py \
  backend/tests/test_content_evidence_review.py \
  backend/tests/test_content_draft_review.py \
  backend/tests/test_measurement_baseline.py
```

## Remaining main / owner checks

- Main reviews/integrates these test changes and owns any commit, push, deployment
  and authenticated deployed verification; none were performed in this task.
- Verify restricted non-admin access on the confirmed deployed target using an
  existing authorized identity. No user-management changes or new test account.
- Fresh real DataForSEO evidence with source references and persisted ordinal /
  provider / model readback remains unverified live. The prior SerpAPI quick scan
  demonstrated provenance but **valid 1 / missing 1**, not complete coverage.
- Historical missing-reference root cause and any correction require original
  trustworthy evidence and separate authorized main action. No inferred backfill.
- BA decisions/full product acceptance remain external outstanding checks; this
  guard work requests no BA approval and does not claim product acceptance.

Concurrent unrelated scraper/frontend followup edits visible in the shared
workspace were preserved and are outside this guard change. The explicit broad
run does not include the concurrently added `test_geo_serpapi_followup.py`.

## Broad regression outcome and exact gap

The explicit 20-file tenant/GEO/CDP/planner selection above completed:
**556 passed, 1 failed, 91 warnings in 308.67s**.
Raw output: `/tmp/geo-closeout-regressions.log`.
The prior 238-case GEO selection is included in this run; its tests passed.
All tenant isolation tests (including T2) passed. The additional 8 new guard-chain
tests were run separately as recorded above.

The only broad failure is
`backend/tests/test_tenant_jobs.py::test_publish_scheduler_skips_inactive_and_scopes`,
line 109: expected publisher calls `[("a-mb", 10, 1), ("a-trial", 20, 2)]`,
received `[]`. This is the scheduled-publishing path, outside the 47 flagged
route/helper chains. Neither its test nor scheduler implementation was changed;
its root cause was not investigated within this bounded guard task. Main owns
triage/reproduction of this exact remaining regression. No skip, weakened
assertion or unrelated publishing rewrite was used to claim a green broad suite.


## Scheduler fixture maintenance — final offline verification

Follow-up to read-only run `f69e0463e2cf4f0184bc7c20711655c4`:
the sole historical broad-run failure above was a stale test fixture. Commit
`797cb12` introduced `Workspace.publishing_enabled=False` by default. The actual
scheduler correctly held those workspaces before reaching the mock publisher.
This resolves the fixture gap; the historical 20-file result above remains the
result of that earlier run, not a claim of a fresh 20-file rerun.

Only `backend/tests/test_tenant_jobs.py` was changed for this maintenance:
inside `test_publish_scheduler_skips_inactive_and_scopes`, fixture workspaces
10, 20 and 40 explicitly opt in. The original exact two publisher calls and
account-scope assertion remain intact; enabled workspace 40 is still excluded
because its account is suspended, and its article stays scheduled. A separate
active-workspace case retains the default publication hold and asserts unchanged
scheduled status/time, exact `HOLD_REASON`, and zero mock publisher calls.
The real publication guard is used unchanged, with temporary fixture SQLite and
a mocked publisher. No scheduler/model/runtime/permission/policy changes, skips,
allowlist entries or broader checker recognition were added. Prior worker changes
were preserved.

From repository root, the four requested tenant files ran sequentially in one
pytest invocation, with explicit filenames and the existing network-denying
bootstrap:

```sh
PYTHONPATH=backend python3 /tmp/run-geo-aio-offline.py -q \
  backend/tests/test_tenant_jobs.py \
  backend/tests/test_tenant_isolation.py \
  backend/tests/test_tenant_credentials.py \
  backend/tests/test_tenant_guard_chains.py
```

Result: **81 passed, 93 warnings in 189.11s**, zero failures.
Raw output: `/tmp/geo-fixture-tenant-combined.log`.

The existing 250-case GEO selection was also rerun:

```sh
PYTHONPATH=backend python3 /tmp/run-geo-aio-offline.py -q \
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

Result: **250 passed, 1 warning in 35.12s**, zero failures.
Raw output: `/tmp/geo-fixture-250.log`.
Combined fresh results: **331 passed, zero failures**. `git diff --check` passed.
No live publishing, real database/provider access, authentication-state access,
secret access, installs, deployment, commit or push was performed. Main retains
final review and commit ownership.

## Main publication and deployed checks

Main reviewed the consent-fixture diff: original exact publisher/scope assertions
are retained and no scheduler/runtime source changed. Guard checker/tests and this
closeout are published separately from runtime changes; no deployment is required
for this test/documentation commit.

Runtime follow-up commit `878c3b7` was independently deployed successfully:
backend deployment `cmxiojq9i015h0i5fpva45xyh`, frontend deployment
`cmxiok32w015x0i5fm2ew7j3m`. Post-deploy backend health returned **200**.
Authenticated GEO showed the explicit SerpAPI source label and neutral unknown
provenance label, did not show the misleading “old unverified data” label for the
currently displayed observations, and recorded no page JavaScript exceptions.
This read-only page check launched no new paid scan. Safe result metadata:
`/tmp/geo-live-878c3b7.json`.

Technical patch closeout is bounded to the repaired and tested behavior. Live
non-admin denial, a real DataForSEO response containing references, original raw
historical evidence, BA decisions on retained unreachable UI and full-product
Gate 2 remain external/unverified; do not infer approval or completeness from the
331 passing fixture tests or deployment success. No new account, role change,
publication opt-in, historical backfill or duplicate beta was created.
