# BL3 — Schedule UI

Frontend schedule slice for the finalized ScheduleRequest / SchedulePatch /
ScheduleView in `backend/app/backlink_catalog/fetch_contracts.py`, router/service
and the Schedule API section of `BL3-EVIDENCE-JOBS.md`. No backend, safe_fetch,
startup patch, schema or existing dirty backend files were edited. No git writes,
network, DB, secrets/env, installation, server, deploy or agents were used.
There is no CLAUDE.md in this checkout (including hidden source directories).
Read UI guidance: mb-frontend and the existing UI resource navigator skill.

## Scope and UI decisions

Brief: Vietnamese internal admin/superadmin tool, Next/React; create disabled
recurring schedules, review/enable/disable a selected website's schedules, read
bounded pages manually. Uses existing formGrid/toolbar and catalog.module.css
controls/tokens, labels, fieldsets, status/alert regions. No new UI library,
assets, fonts, icons, animation or external resources. References are the existing
FetchJobsPanel and EvidenceWorkspacePanel patterns; no external fetch required.
New wording is centralized alongside existing Vietnamese job wording and remains
proposed wording for business review.

Eight changed/new files:

- `frontend/src/components/backlink-catalog/schedule-contracts.ts`
- `frontend/src/components/backlink-catalog/schedule-api.ts`
- `frontend/src/components/backlink-catalog/schedule-helpers.ts`
- `frontend/src/components/backlink-catalog/SchedulePanel.tsx`
- `frontend/src/components/backlink-catalog/fetchjob-wording.ts`
- `frontend/src/components/backlink-catalog/FetchJobsPanel.tsx`
- `frontend/tests/backlink-schedules.test.cjs`
- This document.

FetchJobsPanel now contains a keyboard-operable navigation button to the schedule
section and mounts SchedulePanel. It inherits the parent's existing
workspace:user:role key. Changing workspace/identity/role unmounts the panel,
aborts outstanding reads/writes and discards URL inputs, consent, result and
intent. Aborting transport cannot roll back a server write already received.
No browser storage or global workspace activation. An inactive selected website
stays inactive; this UI never enables all four websites.

## Actual contract and safety

Same-origin prefix `/api/v1/backlink-catalog/{workspace}/evidence`:

| UI action | Request | Validation / outcome |
| --- | --- | --- |
| Mount, manual refresh, pagination | GET `/schedules?limit=20&offset=N` | 20 max, offset 0–10000, unique IDs, no polling |
| Create | POST `/schedules` | Exact source_url, target_url, literal terms_reviewed:true, enabled:false, interval_seconds; no idempotency key |
| Enable | PATCH `/schedules/{id}` | expected_version from displayed row, enabled:true, fresh terms_reviewed:true and explicit confirmation |
| Disable/revoke | PATCH `/schedules/{id}` | expected_version from displayed row, enabled:false, terms_reviewed:false and explicit confirmation |

Creation requires explicit recurring-fetch affirmation, never prechecked.
Editable intervalDays defaults 1, minimum 24 hours, maximum 365 days. Decimal
conversion uses exact integer arithmetic; only whole seconds 86400–31536000 pass.
URL strings reuse job fetchURL exactly, without normalization; target query order,
duplicates and case remain intact. Same privacy warning, sensitive query guard
and displayUrl presentation as jobs. Returned display URLs must have no query or
fragment; full-target SHA-256 must be exactly 64 lowercase hex characters.
Creation response digest is compared against the full original target URL.

POST is nonidempotent. ScheduleIntent attempts it once, with a concurrent-call
guard. Any sent request, including a lost/malformed/HTTP failure response, locks
creation for the lifetime of this mounted panel, including field edits. Manual GET
can show candidates, but matching URLs/digests never prove ownership. Leaving and
returning resets local state; the UI explicitly warns to inspect prior schedules
before creating another. There is no automatic POST/PATCH replay or route fallback.

PATCH checks exact ID/workspace, returned enabled/consent and version +1. URLs and
cadence are immutable: the form creates a disabled replacement, it does not edit
an existing schedule. Confirmation shows source, target, digest, cadence, next due
and version. After any PATCH attempt the old list is cleared; explicit refresh is
required before another row mutation. A 409 is a controlled conflict; no silent
retry with a newer version. No GET schedule detail endpoint is invented.

View parsing rejects unknown/missing fields, all unexpected nulls, invalid types,
unsafe IDs, wrong workspace and noninteger/out-of-range UTC seconds. There are
no nullable ScheduleView fields in this contract; unknown data is not coerced to
zero/false. Errors remain loading/error rather than empty successful data.
404/405 use controlled unavailable-route/missing-schedule wording; raw HTML,
exception and API detail bodies are never rendered. Admin gates are client
admission only; the existing server guard remains authoritative.

Enabled means stored DB state only. Worker/Beat and the strict runtime flag must
be configured by operators; API controls neither the flag nor worker lifecycle.
UI does not claim periodic work is running. Requests may be logged by the source;
robots, limits and job provenance still apply. In-flight HTTP requests cannot be
recalled; disabling does not guarantee their cancellation. Completed captures
remain; no claim of live verification, freshness or index status.

## Offline verification

Run from repository root, using installed tools only:

```sh
node frontend/node_modules/typescript/bin/tsc frontend/src/components/backlink-catalog/{schedule-contracts,schedule-api,schedule-helpers,fetchjob-contracts,fetchjob-api,fetchjob-helpers}.ts --outDir /tmp/bl3-schedule-tests --module commonjs --target es2022 --strict --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/bl3-schedule-tests node --test frontend/tests/backlink-schedules.test.cjs frontend/tests/backlink-fetch-jobs.test.cjs
cd frontend
./node_modules/.bin/tsc --noEmit --incremental false
npm run lint
```

Executable helper/API tests: **39 passed (14 schedule + 25 existing job)**.
Coverage includes strict fields/types/UTC seconds, URL privacy, exact decimal days,
role gates, bounded lists, one-attempt creation, concurrent/unknown outcome locks,
digest matching, PATCH version/consent, conflicts/unavailable routes, abort
boundaries and static parent/panel wiring. Transport is mocked entirely offline.
Static wiring checks are not browser interaction tests.

Full `npm run lint` was executed and failed with **1,435 findings
(1,117 errors, 318 warnings)** across the existing repository, including unrelated
admin pages, fix scripts and existing tests. No broad lint cleanup was attempted.
Scoped ESLint for all six changed/new frontend source files plus the new test
passed with exit 0 (no findings), including after the final change. The final
TypeScript run initially caught ES2020 BigInt literal syntax against the repo
target. Replaced literals with BigInt constructors; exact decimal conversion
is preserved and all 39 tests passed again. Full `tsc --noEmit --incremental
false` then passed with exit 0 on the final source.

Browser runtime, real API integration, worker/Beat execution, visual contrast,
375/768/1280 responsive layout, keyboard focus/scroll behavior, screen reader and
performance remain **unverified**. No server was started. Main must independently
validate before release; this document does not claim full BL3 or production
readiness. Existing BL3-FETCH-JOBS-UI.md is historical; its former statement that
schedule API/UI is absent is superseded by this slice and finalized backend docs.
