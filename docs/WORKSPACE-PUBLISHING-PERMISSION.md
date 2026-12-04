# Workspace activity and publication permission

Date: 2026-12-02. Source implementation validated locally; no live activation, permission change, migration or deployment performed.

## Independent states

- `is_active`: workspace available for Dashboard and management.
- `publishing_enabled`: separate explicit permission to publish. New/legacy rows default false after migration.
- Activation/deactivation resets publication permission to false. Changing site_url, wp_api_url, nextjs_api_url, news_api_url or platform_type also revokes consent. Credential-only edits and unchanged destinations preserve current permission.
- Ordinary PATCH cannot set publishing_enabled. Dedicated POST `/api/v1/workspaces/{workspace_id}/publishing-permission` requires existing tenant authorization, admin/superadmin, MFA-enabled identity and OTP-authenticated session, exact confirmed site URL, expected permission state and `ALLOW PUBLISH` or `HOLD PUBLISH`.

## Execution and queued work

Central publication check reads current active/permission flags before provider dispatch. Discovered manual, task, scheduler and publisher paths invoke the guard. Held scheduled work remains pending instead of being marked published or failed merely due to hold. Revocation before the final check blocks dispatch; requests already authorized/dispatched cannot be cancelled. This is not an atomic distributed cancellation guarantee.

Frontend separately confirms activation and publication, validates server readback before refreshing active workspace selectors, and locks unknown write outcomes until explicit GET reconciliation. Missing publication field is unknown: old backends cannot use the activation controls. Dashboard empty text says no active websites rather than claiming no stored sites. See WORKSPACE-PUBLISHING-UI.md for UI behavior and limitations.

## Mandatory rollout order

1. Protect backend keys/media and verify target database/backup and rollback access.
2. Explicitly apply `backend/migrations/008_workspace_publishing_permission.py` via its `run_migration(connection)` in a caller-owned transaction BEFORE deploying ORM consumers. CLI invocation ONLY prints DDL. Migration is additive/idempotent, no true backfill and no destructive downgrade.
3. Existing `deploy_migrations.py` covers 005–007 only; it does NOT apply 008. Do not assume startup create_all adds columns to an existing table.
4. Update API and all workers/publishers together; obsolete workers must not continue with old authorization behavior.
5. Verify flags, authenticated tenant/MFA paths and queued hold behavior on staging, then deploy UI.
6. Activate requested workspaces explicitly with publication still false. Do not grant publication without separate consent. On rollback retain the column/data and history.

## Verification performed by main

Both implementation workers ended unsuccessfully after saving files (backend timeout, frontend codex_turn_failed). Main independently reviewed saved helper and route/scheduler diffs.

Initial ordinary pytest invocation: 46 setup errors from parent tests/conftest.py importing an engine absent from the isolated fixture stub; this run did not pass. Correct isolated invocation:

`cd backend && python3 -m pytest --confcutdir=tests/publication_permission tests/publication_permission/ -q --junitxml=/tmp/publication-permission-fixed-main.xml`

Final result: **52 tests, 0 failures, 0 errors, 0 skipped**. Added regressions for all destination changes and unchanged destination after independent review found consent not revoked on endpoint/platform edits. Frontend `node --test tests/workspace-publishing.test.cjs tests/workspace-inactive-visibility.test.cjs`: **10 passed**. Full frontend TypeScript noEmit/incremental false exited 0. Diff whitespace checks passed. DDL script printed only ALTER TABLE statement, no real connection or migration.

Independent native review run 2f26cf7da30648ec947d5b7c11916e74 found one High destination-consent defect, fixed locally with six new regressions. No claim of a complete codebase security audit. Private SQLite/mocked transport tests do not prove PostgreSQL concurrency, live JWT/MFA, browser behavior or every external integration. Existing page lint baseline remains 5 errors/3 warnings per implementation report; no blanket disables or repo-clean claim.

## Status

Not activated, not deployed, and not ready for blind redeploy on the current unverified schema/storage. Existing backend host/backup access remains unresolved. Code changes must be shipped only with the migration and all runtime publishers coordinated.
