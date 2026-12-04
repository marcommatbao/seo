# Startup publication migration 008

`APPLY_WORKSPACE_PUBLICATION_MIGRATION` accepts exactly `true` or `false`.
Absent means `false`; whitespace, other casing and other values abort startup.
Only explicit `true` enables migration. The launcher validates PORT as before.
Docker's existing entrypoint forwards to `python deploy_start.py`; no Docker or
entrypoint change is required.

The enabled path requires secret-injected `DATABASE_URL` and PostgreSQL. It does
not load dotenv, Settings, ORM, or `app.main`, and does not run migrations 005–007.
Before uvicorn imports the application, it opens one `engine.begin()` transaction,
sets local `lock_timeout = '5s'` and `statement_timeout = '30s'`, then acquires
transaction advisory lock ID `78128008008`. PostgreSQL lock_timeout bounds waits
for advisory locks as well as DDL locks. Contention or any error aborts startup;
there is no application retry loop. Platform retry policy controls the next attempt.
These timeouts bound statements/lock waits, not network connection establishment.

The default schema must be `public`, `public.workspaces` must be an actual table,
and unqualified `workspaces` must resolve to that table. The migration inspects
columns before ALTER and adds only a missing `publishing_enabled` column, using
qualified `public.workspaces`. It then independently reads back Boolean, NOT NULL,
and default false. Existing wrong definitions fail without repair. It never drops,
resets, activates sites, starts providers/workers, or backfills true. The engine is
disposed on success and transaction failures. Failure output is static; it omits
exception details, credentials, SQL parameters and row data. Successful commit logs
exactly `publication008 schema verified`, including when already present.

## Operator steps for the existing deployment

1. Main operator verifies the intended backend/database, backup and rollback plan.
   Use the existing deployment and injected secret; do not print or copy its URL.
2. Before releasing ORM consumers, set
   `APPLY_WORKSPACE_PUBLICATION_MIGRATION=true` on the backend startup environment
   alongside its existing injected `DATABASE_URL`. The user reports this flag is
   already set on Vibebackend; this offline change does not verify live config.
3. Drain publication requests and pause scheduled publishing on old replicas/workers.
   Wait for in-flight publishers to finish before rolling out guarded consumers.
   Old code already running cannot be cancelled by this column or new guards.
4. Main deploys the reviewed image using the existing launcher. Confirm static
   success output before API readiness. Multiple new replicas serialize using the
   transaction lock; a replica that times out fails startup and may be retried by
   the platform. Diagnose schema/permissions/lock contention through the approved
   operational channel without exposing secrets; do not loosen guards or auto-repair.
5. Verify existing workspaces remain publishing-disabled and publication is rejected
   until a workspace is explicitly enabled by an authorized operator. Confirm all
   publisher replicas/workers run guarded code before resuming scheduled publishing.
6. Keep `true` for idempotent checks at future startup, or set `false` only after
   schema verification. With the default disabled and a missing column, the new ORM
   will fail at runtime: default-off does not make a schema-free rollout safe.

Application rollback leaves the additive column intact. Do not drop/reset it or
turn publication on as a rollback. Returning to old unguarded publisher code
requires operational publication suspension; the new column cannot constrain it.
This change does not deploy, contact production, or alter live configuration.
