# CMS → GSC persistence readback UI

Frontend consumes `INDEX-CMS-PERSISTENCE.md`; backend changes already present in
this working tree were preserved. This change touches only five files:

- `frontend/src/app/index-manager/components/CmsUrlSource.tsx`
- `frontend/src/lib/cmsInspection.ts`
- `frontend/src/app/index-manager/page.tsx`
- `frontend/tests/cms-inspection-readback.test.cjs`
- this document

## Behavior and limits

CMS fetch starts only on a user click. Previous/next controls cover pages 1–100,
with limit 20, one request per click. Next requires actual `has_next === true`;
null explains missing CMS metadata and false disables next. `total` remains
unknown when null. Neither page length nor an inspection result establishes a
full CMS corpus size. Page/reload resets selection and batch results; workspace
identity remounts the component and aborts/invalidates outstanding requests.
There is no auto-selection, page iteration, provider retry or background polling.

Inspection requires explicit selection of 1–10 URLs and sends strict
`require_gsc: true`. Requests use the existing same-origin fetch/auth path;
this component does not read tokens. Backend remains authoritative for platform
admin + workspace access (customer admin is not platform admin); preview 403
has a controlled permission message. No extra authorization API was introduced.

POST alone never establishes durable saving. A valid known batch ID triggers
`GET /api/v1/index/scan-history/{workspace}?batch_id={uuid}&limit=20`, with
`cache: no-store`. The typed parser validates workspace, UUID, requested URL set,
schema 1/source, status, timestamps, per-observation provenance, actual property
string/null, counts and rate. Duplicate/foreign observations and malformed or
inconsistent 200 responses are rejected. Only this batch's GET observations
are displayed. A running batch stays locked pending manual history readback.
A confirmed terminal batch invokes the stable parent refresh callback once;
that callback refreshes existing dashboard/history reads, never inspection.

Accepted = reliable GSC observation; error = attempted without reliable
observation; unattempted = not tried. Actual `site_url_used: null` stays unknown;
`observed_at` is the recorded observation time, never export/render time.
Five PASS observations show 5/5 and 100%, independent of 500 legacy rows.
History retains old object/JSON summary compatibility and shows missing counts
as unknown, not zero. CMS history adds source/property/time with a batch scope
label. Existing historical errors remain; this does not measure the entire
website's index total or repair sitemap.

Missing/empty/404/malformed/503 readback clears displayed results and leaves the
known batch available for a manual GET. Unknown POST outcomes retain selection
and lock new mutations: Google may already have been called. Without a batch ID,
the user must consult workspace history and explicitly unlock before a new
inspection request. Nothing automatically reissues inspection. Leaving the
workspace/tab unmounts local state; operators should reconcile history before
issuing another request after returning. No server-side replay/exactly-once
claim is made.

## Local verification

From `frontend`, using dependencies already installed (no install):

```sh
node --test tests/cms-inspection-readback.test.cjs tests/index-data-quality.test.cjs
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/lib/cmsInspection.ts src/app/index-manager/components/CmsUrlSource.tsx src/app/index-manager/page.tsx tests/cms-inspection-readback.test.cjs
```

The test command passes 25 tests (13 CMS readback tests + 12 existing data quality
tests). Production helpers are compiled to a temporary directory and executed
against mocked fetch, including pagination metadata unknown/false, POST/GET
identity mismatch, empty/404 history, DB503 uncertainty, no mutation auto-retry,
abort/generation invalidation, partial/failed counts and legacy summaries.
Component source assertions supplement these executable helper/request tests;
these are not rendered browser/E2E tests.

Scoped lint reports only the two pre-existing
`react-hooks/set-state-in-effect` errors in Index page dashboard/URL-loading
effects (current lines 344 and 375; HEAD lines 342 and 373). The original HEAD
page was linted through stdin with the same filename/config to verify this
baseline. No rule was disabled. Full TypeScript verification passed (exit 0, no diagnostics).

Browser rendering, responsiveness, real OAuth/session permissions, CMS/GSC and
DB persistence were not verified live. No backend test was run for this frontend
scope. No network, live API, GSC, AI, DB, secret inspection, installation, server,
git write, commit, push or deployment was performed. Changes remain for main
review.
