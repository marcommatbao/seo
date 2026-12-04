# BL3 schedules: controlled rollout

No explicit live migration, broker, real fetch, worker or deployment was run.
An initial pytest command omitted --confcutdir and loaded the parent default-DB
create_all fixture; its target was not inspected. This run is excluded from
reported verification. All reported suites subsequently ran with isolation.
The four sites remain unchanged. Frontend edits belong to the other worker.

1. Main verifies the approved existing environment, backup, DB target, worker
   deployment and queue consumer. Reuse the canonical stack; do not create one.
2. Review `PYTHONPATH=backend python3 backend/migrations/009_backlink_evidence_jobs.py`
   offline. It prints only owned evidence tables/indexes and capture trigger DDL;
   the workspaces FK stub is excluded. 009 is currently untracked/unreleased.
   If 009 has been published elsewhere, reconcile its history before applying.
3. Main sets `APPLY_BACKLINK_EVIDENCE_MIGRATION=true` for controlled API startup
   via `backend/deploy_start.py`, using the approved injected DATABASE_URL.
   Both flags default false and accept only exact `true`/`false`. When both are
   enabled, startup runs 008 then 009, then execs uvicorn. Neither implicitly
   runs 005–007 or imports app.main/config/models to perform migration.
4. The 009-only transaction requires PostgreSQL, default public schema and an
   existing public.workspaces resolving as the FK target. It sets search_path
   public, lock timeout 5 seconds, statement timeout 30 seconds, then acquires
   purpose-specific advisory transaction lock 78128009009. Creation and readback
   occur in that transaction. Failure aborts API with static redacted error;
   engine disposal runs after success or failure.
5. Readback checks owned columns/types/nullability, PK, indexes, unique keys,
   FKs including workspace/capture ownership and RESTRICT behavior, plus the
   enabled public capture UPDATE/DELETE row trigger and expected exception
   function marker. This is scoped structural verification, not a complete SQL
   equivalence/hash proof. Existing incompatible tables are not repaired silently.
6. After approved DB verification, restore migration flag to false. Deploy/restart
   the actual existing low_priority consumer with this code. Verify task registry
   and broker delivery explicitly; old workers do not gain code automatically.
7. Keep `BL3_PERIODIC_TICK_ENABLED=false` until migration/worker verification.
   Main may enable it in both existing Beat and worker processes for rollout.
   It registers only the BL3 tick task and its 60-second Beat entry. Existing
   unrelated Beat entries remain. A worker started with flag false has no tick
   registration; coordinate Beat/worker config and restart through main.
8. Admin creates a disabled schedule, reviews source terms and recurring-fetch
   consent, then explicitly PATCHes enabled:true with expected_version and
   terms_reviewed:true. Minimum cadence is 24 hours to bound external traffic and
   shared worker budget. Cadence lives in DB, not an environment business rule.
   There is no global enable action for schedules/sites.
9. Verify one controlled job/capture on the approved environment, account/actor
   revocation and disabled schedules. Real PostgreSQL SKIP LOCKED, advisory
   locking, DB trigger behavior and broker delivery still need environment tests.

Disable: PATCH enabled:false (or terms_reviewed:false with enabled:false) using
current version to stop future work and invalidate old pending schedule revisions.
Disable lifecycle flag and restart existing Beat/worker to stop periodic admission;
already admitted manual jobs retain normal semantics. Capture data stays intact.
Do not drop tables/volumes. Startup failure rollback is transactional; repair
schema under approved operational procedure before retry. No automatic downgrade.

See [API contract](BL3-EVIDENCE-JOBS.md#schedule-api-frontend-contract) for fields,
limits, slot deduplication, skipped backlog, one-hour admission backoff and repair.

Offline verification: 57 jobs/schedules/startup009 tests, 64 safe-fetch, 65 parser,
41 analyzer API, 40 startup008/runner and 6 draft-contract tests passed (273 total),
using separate processes and --confcutdir. DDL dry-run and git diff --check passed.
Fake PostgreSQL tests prove transaction/control flow and scoped mismatch handling;
private SQLite verifies metadata idempotence. Neither proves real PostgreSQL locks
or actual broker/worker execution. Ten files changed for this backend task.
