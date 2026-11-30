# Runtime brand / BL2 frontend — 2026-11-30

Implemented in the existing Link Building CatalogTab, not a mockup delivery.
Scope only catalog frontend and this log. Existing backend, Index, presentation,
page-level integration and shared documents preserved. No network/API/DB/env/
secret reads, install, server, deploy or git writes performed.

## Completed

- Actual workspace/auth gated CatalogSession mounts RuntimeWorkflow; identity key
  includes workspace, user and server role. Unmount aborts requests and clears all
  workflow state. No role switch or new auth transport.
- Brand GET current, PUT create/update with expected_version, retained/current
  readback via existing brand API; explicit snapshot version reader. All brand
  fields and optional public NAP, null for empty unknown fields. Regions bounded
  to 20; plain text/URL/language limits validated with existing server mirrors.
- Manual BL2 list (100-row pages), create/edit bound to real catalog ID/version
  and current brand version; no invented inventory, content or claims. Current
  readback after write. Revision reader and paginated event history.
- Admin/superadmin approve/reject exact displayed version and sequence with
  explicit source and confirmation dialog. Token generated once per confirmation
  request, remains stable while pending; no automatic write retries. Viewers and
  editors read only; backend remains authoritative for every request.
- Stale dependencies, draft/rejected/approved and historical states visible.
  Any failed/ambiguous mutation conservatively locks writes until successful GET
  refresh; refresh discards local edits and does not assert who wrote a matching
  record. Unknown create must be located in refreshed list, never auto-recreated.
- Same-origin apiFetch, credentials/cache/signal preserved; strict content/write/
  decision/view parsing and allowlisted history fields. Raw API errors never shown.
- Existing token surface and catalog CSS, responsive two/one-column forms, labels,
  aria-live, native modal focus containment/Escape and focus restoration.

## Partial / deliberately omitted from this bounded slice

- No copy/open/manual-submitted/published-claim action buttons or writes yet.
  No external submission/publish side effects. Approval alone does not claim send.
- BL3 observation input not implemented. Existing observation history is accepted
  only as operator_claimed/unverified; automated checker explicitly unavailable.
- No browser interaction, responsive screenshots, app build, full-app auth,
  staging migration/integration/E2E or deployment tested. Main handles rollout
  and blocked host access. No live or roadmap-stability claim.
- Text body follows current server plain-text contract (no control/newline/HTML);
  multiline UI explains this restriction, sources/claims/regions use line lists.
- No automatic initial fetch: explicit read/refresh starts real runtime forms.
- List capped by backend offset 10000; overflow fails visibly rather than silently
  claiming complete inventory. History uses same backend pagination bounds.

## Verification

See final recorded results below. Tests are offline fixtures only, no live inventory.

- Focused strict CommonJS helper compile: exit 0 (TypeScript ES2022, DOM).
- Node offline catalog + existing brand + new runtime helpers: **24 passed,
  0 failed** (new runtime: 4 tests). Latest run 207 ms.
- ESLint changed TS/TSX components/contracts/API: exit 0, no blanket disables.
- Full frontend `tsc --noEmit --incremental false`: initial and second runs exit 0;
  final post-parser run recorded by handover after completion.
- `git diff --check`: exit 0. New files compiled/linted explicitly as untracked
  files are not covered by git diff. No backend tests run.
- Final full frontend `tsc --noEmit --incremental false` after history parser
  allowlist change: **exit 0**, no diagnostics.

## Main independent verification

Main reran full TypeScript `--noEmit --incremental false`, ESLint for all
`src/components/backlink-catalog` and `git diff --check`: exit 0. An initial
file-listing command used an unmatched lowercase runtime glob and exited 2 before
validation; validation was then executed separately. Strict compile of catalog,
brand and content helpers to `/tmp/backlink-runtime-main-tests` exited 0.
`BACKLINK_TEST_BUILD=/tmp/backlink-runtime-main-tests node --test tests/backlink-catalog.test.cjs tests/backlink-brand-profile.test.cjs tests/backlink-runtime.test.cjs`:
**24 passed, 0 failed**, no skipped tests. These helper tests do not execute React
forms in a browser and do not prove authenticated live integration.

Live public check earlier in this session: login page renders after hydration,
unauthenticated `/api/v1/auth/me` returns 401, new catalog brand route returns 404.
No login credentials/OTP/session were collected. User has confirmed they do not
have host SSH/terminal and asked to proceed with other checks. Migration 005–007,
rollout, authenticated E2E and BL3 automation remain unperformed; runtime source
being mounted is not evidence that the deployed app has been updated.
