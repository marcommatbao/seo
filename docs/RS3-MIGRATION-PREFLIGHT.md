# RS3 — bounded migration tooling and operator preflight

Main verification: native run `111ca03e319f4b75b49a34029cd0a585` ended
`codex_turn_failed` after saving files; no successful worker completion is claimed.
Main read the runner and independently ran from backend:
`python3 -m pytest config_tests/test_publication_migration_runner.py -q`: **16 passed in 0.63s**;
`python3 -m pytest tests/test_vibehost_deploy_contract.py -q`: **18 passed in 0.72s**.
`python3 deploy_migrations.py --include-publication-008` printed DDL only into
`/tmp/rs3-005-008-review.sql`; diff whitespace check passed. No live connection,
actual migration, commit/push or deployment was performed in this verification.

Status: offline tooling prepared, **no actual database migration or remote schema check performed**. Main has no supported remote DB SQL capability; an authorized operator must execute the database steps through a supported control. This deliverable does not close RS3 or authorize publication/deployment.

Only the runner, isolated tests and this document change. Pending publication guards, migration 008, models, schemas and UI remain untouched and uncommitted. Default runner behavior remains 005–007; neither startup nor the default DDL/apply includes 008.

## Commands and ordering

Run from the repository root. DDL commands below are offline and require no environment configuration:

```bash
python3 backend/deploy_migrations.py
python3 backend/deploy_migrations.py --include-publication-008
```

The second command prints 005–007 DDL followed by 008's additive ALTER TABLE. It is a review artifact, not an idempotent SQL script to execute blindly. The programmatic runner checks for existing objects; printed DDL does not.

Before database commands, the operator must establish the exact app/repo, PostgreSQL database/schema, source artifact and existing beta identity. Record redacted target IDs, backup ID/time/scope and operator run IDs. Preserve the distinction between **user-reported backup available** and **verified restore rehearsal**: a backup report does not prove successful restoration, encrypted-key continuity, counts/checksums or persistence. Those remain separate release prerequisites. Coordinate dispatch/worker/scheduler pause and recovery with the release owner before schema work; no new stack is required.

Inject DATABASE_URL through the approved secret mechanism in the operator's process; do not put credentials in command history, evidence, tickets or this document. The runner does not load dotenv, application settings or ORM models. No URL fallback or arbitrary SQL argument is provided.

1. Capture the pre-apply schema result (read only):

   ```bash
   python3 backend/deploy_migrations.py --check-publication-008
   ```

   Nonzero is expected if the column is absent, but the static failure message also covers connection/inspection failures and mismatches. An operator must distinguish these via approved diagnostics before proceeding; failure is not permission to apply blindly. Check inspects actual `workspaces.publishing_enabled`: SQLAlchemy Boolean, NOT NULL and default false. It does not change or repair schema.

2. After backup/restore and target prerequisites are verified, an authorized operator may explicitly apply:

   ```bash
   python3 backend/deploy_migrations.py --apply --include-publication-008
   ```

   This applies 005–008 on a PostgreSQL engine in one caller-owned `engine.begin()` transaction, then validates the 008 schema before commit. Existing wrong columns are not repaired; validation failure rolls back this transaction. The library API `run_migrations(connection, include_publication_008=True)` uses the caller's existing transaction and never commits or creates an engine. SQLite is supported only for private offline library tests; explicit live CLI 008 apply rejects non-PostgreSQL engines. The legacy `--apply` path remains 005–007.

3. Read back after successful commit:

   ```bash
   python3 backend/deploy_migrations.py --check-publication-008
   ```

   Record exit status and static output alongside the source/target/run IDs. A pass proves the inspected column contract only. It does not prove all 005–007 schema details, existing data values, guard coverage, runtime artifact identity, PostgreSQL rollback behavior under real failure, or end-to-end publication safety. Application/worker consumers must not be rolled out until schema and the remaining RS gates have evidence.

`--check-publication-008` must be used alone (cannot combine with `--apply` or `--include-publication-008`). Missing injected DATABASE_URL fails before engine creation. Connection/inspection failures return nonzero with static text, without exception/SQL/URL details.

## Recovery and evidence still required

On failure, stop the rollout and preserve backups, schema/data and redacted run evidence. Do not drop the column, backfill true, reset data, rerun arbitrary SQL or restore blindly. Coordinate application rollback with the release owner; the runner provides no destructive downgrade. Verify restoration and runtime compatibility through the supported operator control.

The user screenshot now reports an active Google connection, both scopes and four bound sites. This supports that reported UI state only; it does not establish the correct GA4 property, Analytics Data API enablement/access, successful analytics retrieval, migration state or publication-guard coverage.

Offline verification commands:

```bash
python3 -m pytest --confcutdir=backend/config_tests backend/config_tests/test_publication_migration_runner.py -q
python3 -m pytest --noconftest backend/tests/test_vibehost_deploy_contract.py -q
```

These run in separate processes, without parent application conftest. RS3 tests use private in-memory SQLite for library behavior and fake engines for CLI paths. No external DB, real environment configuration, network, installation, server, deployment or git write is used. PostgreSQL fresh/existing/idempotence, real transactional rollback and post-commit checks remain operator/integration evidence to obtain later.
