# Workspace management and publication permission UI

## Scope and prerequisites

Frontend-only change. No live requests, activation, migration, server, install,
deployment, commit or push is performed. `docs/WORKSPACE-ACTIVATION.md` and backend
worker changes are preserved.

**Not deployable alone:** backend migration
`008_workspace_publishing_permission.py` and the corresponding model, schema,
workspace route, task and publisher guards must be deployed first. The existing
activation endpoint is unsafe without the new backend transition guard.
`supportsPublicationGuard=true` means only that a boolean `publishing_enabled`
is present in the response. This is a necessary compatibility check, **not proof
that all publication paths are guarded**. Backend review/testing must establish
that separately; local source availability does not establish live deployment.

Missing/null/malformed publication flag is explicitly unknown, never false or
allowed. Both activation and permission actions fail closed without a boolean.
Imported sites with `publishing_enabled:false` show “Xuất bản đang khóa” and can
still be activated for management/dashboard use.

## UI brief and existing design

Vietnamese operational SaaS UI for administrators/superadministrators. Tasks:
manage a single website, inspect publication permission, explicitly change it.
Data: existing workspace cards, all/active/inactive filter and settings form.
Reuse existing Next.js/React/Tailwind, Lucide, dark surfaces, spacing, rounded
borders and buttons. No new library, external asset, chart or statistic tile.
Existing layout/components and the supplied UI navigator skill are the references;
no network resource lookup is needed. Central wording is in
`frontend/src/lib/workspacePublishing.ts`. The user supplied the action semantics
and exact publishing confirmation strings.

## Contracts

Only admin/superadmin sees state-changing controls; backend authorization and MFA
remain authoritative. Normal users retain active-only visibility. Existing global
selector behavior is preserved: refresh its existing active workspace list, never
inject inactive workspaces or override selection manually.

Activation uses `PATCH /api/v1/workspaces/{id}` with exactly
`{"is_active":true}` or `{"is_active":false}`. A native modal displays the exact
name, ID, URL, old/new state and management scope. It requires typing the exact
Site URL. Backend must force publication false on actual activation transitions.
Saving connection credentials has no activation/publication fields and never
calls the permission endpoint.

Permission uses `POST /api/v1/workspaces/{id}/publishing-permission` with exactly:

```json
{
  "enabled": true,
  "expected_enabled": false,
  "confirmed_site_url": "https://example.test/",
  "confirmation": "ALLOW PUBLISH"
}
```

Disabling uses `enabled:false`, current `expected_enabled:true`, and
`confirmation:"HOLD PUBLISH"`. Both require an active workspace and known flag.
The UI warns that scheduled articles may run after permission is allowed. There
is no bulk action or automatic permission request after activation.

Responses are existing WorkspaceResponse plus boolean `publishing_enabled`.
The local backend worker route/schema were read and match this contract; no
backend file is edited by this work.

## Confirmation, unknown results and identity

One write per submit. Synchronous busy ref plus phase guards prevent duplicate
submits. On a valid mutation response, validate exact ID/URL/state then GET the
exact workspace without cache. Activation readback must match active target and
`publishing_enabled:false`; permission readback must match requested flag and
remain active. Only then reload workspaceStore followed by the page list.
Transport uses existing `apiFetch` and globally auth-patched fetch with same-origin
`/api/v1` paths. Raw backend errors are not reflected into new UI messages.

Any write/response/readback failure leaves the action indeterminate and locks
writes. The dialog cannot close or be cancelled until explicit GET reconciliation.
The recovery button only issues GET, never retries PATCH/POST. A valid GET displays
observed current state; it does not prove which actor caused it. If observation
matches the requested guarded state, store/page refresh follows. A differing
observation is shown for review without asserting success or refreshing the
selector. Closing after that observation releases the lock; a later action still
requires a fresh explicit confirmation and backend validation.

Identity/role/loading changes remount the management component, discarding pending
private dialog, confirmation, credential-form and page state. Unmount aborts the
action request and invalidates outstanding page-list responses. No new storage
persistence is introduced. An already accepted server write cannot be undone by
client cancellation. Existing workspaceStore refresh has its own lifecycle;
these frontend changes do not alter that shared store implementation.

## Validation

Offline synthetic helper tests execute the actual TypeScript helpers in memory:

```bash
cd frontend
node --test tests/workspace-publishing.test.cjs tests/workspace-inactive-visibility.test.cjs
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/app/workspaces/page.tsx src/lib/workspacePublishing.ts src/components/dashboard/OverviewStates.tsx
```

Tests cover exact payloads, roles, unknown flag, active/current state, exact URL
and confirmation, response ID/URL mismatch, activation readback lock, no automatic
retry, manual observed-state GET, cancellation, duplicate-submit phase guards,
refresh ordering, identity remount wiring, credential form regression and existing
all/active/inactive visibility. Full TypeScript passes. Scoped lint has the same
pre-existing page baseline: 5 errors (4 explicit-any, 1 set-state-in-effect) and
3 unused-icon warnings. New helper and OverviewStates are lint-clean. No blanket
lint suppression is added.

Native dialog supplies modal focus containment/Escape behavior and labelled
inputs; unknown/pending states prevent dismissal, status text announces results.
**Not browser-verified:** keyboard/focus restoration, screen reader behavior,
375/768/1280px layouts, visual contrast, identity switching during live requests,
real admin/MFA/API integration, server publication guards or scheduled publishing.
No claim of live availability or end-to-end safety is made from offline tests.
