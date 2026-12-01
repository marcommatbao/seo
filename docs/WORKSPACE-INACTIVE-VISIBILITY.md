# Workspace inactive visibility

Local patch only: **not deployed, committed or pushed**. No network/provider calls,
connection tests, scans, publishing, installs or shared database operations were run.

## Behavior

- `GET /api/v1/workspaces/` remains active-only by default; global selectors are unchanged.
- `GET /api/v1/workspaces/?include_inactive=true` includes inactive rows for admin/superadmin
  only; editor/viewer receive 403. Existing authentication, tenant/assignment guards and
  read MFA policy are unchanged. Admins retain account scope; superadmins retain their
  existing cross-account visibility. Single-workspace edit/access/MFA guards are unchanged.
- Only the management page requests inclusion for admins. Default filter is All, with
  Active/Inactive options. Editors/viewers retain active-only behavior. The server remains
  authoritative if the client's stored role is stale. Error/retry and empty states are shown.
- Inactive cards show a badge and enabled Settings. Opening or saving settings does not
  activate the workspace: the form omits `is_active`, and PATCH preserves stored false.
  This form had no activation toggle; none was added. Creation behavior is unchanged.
- Inactive includes imported disabled rows AND archived/soft-deleted rows, because delete
  also sets `is_active=false`; no distinct state exists. The UI explicitly explains this.
- Connection tests remain manual. Rendering/listing does not activate, test, scan or publish.
  Metadata-transfer disabled readback checks remain unchanged.
- `total_workspaces` counts returned rows; `active_workspaces` counts active returned rows.
  Published/pending aggregate the stored counters of ALL returned rows (including inactive
  when requested). These are existing counters, not newly computed monthly analytics.
  Client status filtering changes cards only, not summary counts. Stat layout/colors/charts
  are unchanged; scope is explained beside the filter.

## Verification

From repository root:

```sh
pytest -q backend/offline_tests/test_workspace_inactive_visibility.py
python3 -m py_compile backend/app/api/routes/workspace.py backend/offline_tests/test_workspace_inactive_visibility.py
git diff --check
```

From frontend:

```sh
node --test tests/workspace-inactive-visibility.test.cjs
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/app/workspaces/page.tsx
```

- Backend: **6 passed**, one existing Pydantic config deprecation warning. Route function
  ASTs execute with real ORM/schema/tenant filter on private temporary SQLite without
  `app.main` or configured database initialization. Covers default false, inclusive admin/
  superadmin, editor/viewer 403, tenant/assignment scope, totals/aggregates, disabled metadata
  readback, secret masking and settings PATCH retaining `is_active=false`.
- Frontend: **2 passed**. TypeScript AST/source checks cover role gate, exact trailing-slash
  query and form/PATCH omitting activation; transpiled filter runs for all statuses.
- TypeScript noEmit, Python compilation and whitespace diff check: pass.
- Scoped lint: **5 errors, 3 warnings**, matching the original HEAD page checked separately:
  four `no-explicit-any`, one `set-state-in-effect`, three unused imports. No suppression.

Limits: AST route tests do not exercise the full HTTP auth/MFA dependency chain (unchanged).
No browser/E2E or live environment verification was run.
