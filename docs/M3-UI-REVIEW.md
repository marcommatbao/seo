# M3 draft review UI — 2026-12-10

Scope: UI only on HEAD `0860fe4`, integrating the existing uncommitted M3 backend contract. Backend code, migrations, tests and backend review docs are preserved. No commit, push, deployment, live secrets, provider queries, CMS calls, publication, paid API calls or real human-review submission were performed. The deployed unscheduled section is unchanged.

## Contract inspected

Sources: final routes in `backend/app/api/routes/content_planner.py`, `backend/app/schemas/draft_review.py`, `backend/app/services/draft_review.py`.

- GET `/api/v1/content-planner/items/{item_id}/review-state?workspace_id={workspace}`.
- POST `/api/v1/content-planner/items/{item_id}/review?workspace_id={workspace}`.
- Both endpoints require internal admin/superadmin and verified active internal ownership of pilot workspace 2. Editors cannot read these routes. Server authorization is authoritative; UI reports 401/403 without presenting a form.
- GET returns `none`, `valid` or `stale`, current SHA-256 revision, Article ID, source version, latest review and history. GET 409 indicates draft/link/content/source preconditions need attention; UI explains this instead of rendering an empty error state. POST 409 blocks resubmission until reload and reinspection.
- POST body: `expected_hash`, `decision` (`needs_changes`/`approved`), `human_confirmed: true`, `reason`, seven explicit checklist booleans, and 1–12 `public_sources` with `url` and `last_checked`. No actor/user identity is supplied. Approval requires every checklist check; backend also verifies selected public source coverage and own-site URL/date rules.
- Review never grants publish permission; `pilot_ready` is not used to enable publication.

## UI behavior

Small `DraftReviewPanel` in a new modal tab. Reuses EvidencePanel API conventions, shared evidence CSS and Vietnamese wording. Modal CRLF is preserved; tabs scroll horizontally on narrow screens. No changes to legacy scheduling/status actions.

Shows current revision hash, source version, linked existing `/content-engine?id={article_id}&workspace_id={workspace}` editor, and history with current/stale revision labels, decision, reviewer ID, timestamp, reason and checked source dates. The default decision is needs changes; checklist and personal confirmation start unchecked. Edits clear confirmation. Loading/reloading never submits a review. Reload clears the previous form and requires a fresh human confirmation.

Scope is keyed by workspace and item. Cleanup aborts in-flight requests; aborted responses cannot update the next scope or begin readback. After an explicit POST, GET readback must match the returned state, expected revision and submitted review fields. Conflict or unconfirmed persistence blocks further review until reload.

## Verification

Run from `frontend/`:

- `node --test tests/draft-review.test.mjs tests/content-evidence-api.test.mjs tests/content-evidence-panel.test.mjs`: 17/17 passed. Covers none/pending, valid/stale history, unlinked 409, POST conflict, denied/invalid, no automatic POST, expected hash and human confirmation body, wrong scope, late response/readback abort, readback mismatch, explicit save handler, editor link and modal CRLF.
- `npx tsc --noEmit --incremental false`: passed.
- `npx eslint src/components/draft-review`: passed, no new suppressions.
- Targeted lint including `ContentItemModal.tsx` reports the existing six `no-explicit-any` errors and one `no-location-assign-relative-destination` warning. Confirmed against a temporary copy from HEAD, then removed the temporary copy. Baseline issues were not suppressed or refactored.

Tests use mocked fetch and render/handler checks, not a deployed browser/backend integration. Backend is not deployed; live integration remains for main after independent review and coordinated deployment of both parts. No draft was approved by the agent; existing pending review state is untouched.
