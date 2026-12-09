# Opt-in BL3 worker in the existing backend container

This implementation changes no live settings and adds no stack/service. Existing
Dockerfile CMD and entrypoint already exec `python deploy_start.py`. Default
`START_BL3_WORKER=false` preserves API-only exec and all migration flags/order.
Invalid flags fail before migrations or processes start.

## Main-only activation preconditions

1. Confirm this is the canonical GenSEO Vibe Host backend, using this image and
   launcher. Keep its existing 0.5 CPU / 1024 MiB container limits. Do not start a
   second stack or alter the resource limits automatically.
2. Confirm catalog/evidence schemas and existing migration preconditions, database
   and Redis connectivity. Existing migration flags retain their meaning; enabling
   the worker does not enable any migration. Confirm no competing deployments or
   legacy Beat producers will route new BL3 jobs to the old queue.
3. Reserve Redis queue `bl3_evidence` exclusively for BL3 `run_job` messages.
   Verify it is empty before first activation, including Redis priority-list
   variants and unacknowledged/reserved messages from any previous consumer.
   If provenance is unknown, stop activation and investigate; do not purge,
   replay or migrate backlog automatically. Broker writers remain trusted: queue
   separation is not an ACL against arbitrary broker publishers.
4. Set these on the **same backend container**, consistently for all BL3 API
   producers, then main redeploys the existing service:

   ```dotenv
   START_BL3_WORKER=true
   BL3_QUEUE=bl3_evidence
   BL3_PERIODIC_TICK_ENABLED=false
   ```

   Only literal lowercase booleans are accepted. Worker opt-in rejects missing or
   legacy BL3_QUEUE and any periodic tick value except `false`. BL3_QUEUE allows
   only `low_priority` (legacy default) or `bl3_evidence`. Never enable Beat.
5. Check API health and BL3 readiness: a responding worker must both register
   `app.backlink_catalog.fetch_worker.run_job` and consume the selected queue.
   Test readiness does not prove a task completed or verify Beat. The restricted
   worker intentionally does not write the general worker heartbeat; general
   scheduled-task health can remain degraded when Beat/general workers are absent.
6. Measure same-container idle and representative bounded BL3-task peak RSS/CPU,
   API latency and supervisor behavior before enabling customer traffic. This
   patch's tests do not establish production memory fit. If normal worker startup
   exceeds its budget, or API + worker + overhead cannot remain below 1024 MiB,
   activation is blocked pending main's explicit capacity decision; do not relax
   limits or deploy a duplicate stack to work around it.

## Isolation and resource contract

Only the BL3 task registry is loaded by the new worker; `app.tasks`, publish,
workflow, provider jobs and general worker-heartbeat hooks are not imported.
It consumes **only** `bl3_evidence`, never `critical`, `default`, `celery` or
`low_priority`. BL3 API dispatch, optional legacy periodic dispatch and readiness
all use the selected queue. General task routes remain unchanged. Old messages
in `low_priority` stay there: do not drain that queue as a migration technique.
Repair/re-dispatch of old BL3 jobs is a separate main-reviewed action because
old messages can still exist. General Celery/Beat configuration is unchanged;
this launcher never starts Beat and its dedicated app has no Beat schedule.

Worker concurrency is 1, prefork pool, prefetch 1, recycled after 20 tasks or
128 MiB child RSS (Celery's check is after task completion). Its parent and child
inherit hard 512 MiB **per-process virtual address space** limits, 256 open file
descriptors and disabled core dumps. A 100 ms supervisor check limits the worker
process group's aggregate RSS to 384 MiB by failing the whole lifecycle. This
sampled RSS guard can overshoot between checks; the existing container cgroup is
the hard aggregate limit shared with the API. CPU remains the existing shared
0.5 CPU cgroup limit; this is not a throughput guarantee. No CPU/address-space
limit is added to the API. BL3 task soft/hard limits remain 40/50 seconds.

The supervisor starts API and worker only after the existing migration checks.
Any direct child's exit (including exit 0), RSS-budget failure or launch error
stops both process groups and fails startup/runtime without a restart loop.
SIGTERM/SIGINT triggers TERM to both groups, up to 60 seconds for graceful exit,
then KILL and reaping of direct children. Configure the platform container stop
allowance to at least 65 seconds if available; a shorter forced container kill
cannot guarantee task cleanup. Celery's normal single pool-child recycling is
retained, not a supervisor restart of failed API/worker processes. Existing BL3
lease/CAS repair remains necessary after hard termination.

## Rollback

Main sets `START_BL3_WORKER=false` and redeploys the same service. Retain
`BL3_QUEUE=bl3_evidence` while investigating so new evidence work does not spill
into the legacy queue. Readiness should report no matching worker. Do not purge
queues or change migration flags on rollback. Returning BL3_QUEUE to its legacy
value requires a separate backlog/consumer assessment.

## Follow-up: enforced broker activation gate

With `START_BL3_WORKER=true`, `deploy_start.py` now runs read-only broker
preflight **before any migration, API or worker process**. Failures are sanitized.
The gate uses installed Kombu Redis Channel defaults and `_q_for_pri` (including
its actual separator/priority steps and prefix), without opening a mutating
Kombu channel. Non-Redis/unsupported transport configuration fails closed.
It checks dedicated priority lists, bounded unacked delivery metadata and
reservation-index consistency. Matching deliveries, malformed/ambiguous routing,
or orphan reservations fail. Unrelated legacy queue backlog is left untouched;
unrelated direct-routing unacked deliveries can pass. No purge or restoration.

**Shared Redis scope:** trusted existing same-stack BL3 workers may overlap
rolling replacements, including while blocked awaiting work. `CLIENT LIST`
cannot prove consumer identity or queue arguments and is not an admission gate.
Ordinary API/cache/Connect clients and trusted producers are allowed. Dedicated
priority-queue backlog, matching/unknown unacked deliveries and inconsistent
reservation indexes still fail closed. Do not purge or bypass these checks.
The restart check requires an empty dedicated queue and no running/reserved task.
Job claim/cancel CAS and lease idempotency remain unchanged and necessary during
worker overlap and restart recovery; preflight does not replace those guarantees.
Failures reach the launcher with an enumerated `reason` only, without URLs,
credentials or raw errors. The subprocess retains its hard 8-second timeout.

Queue provenance is **point-in-time only**. Ordinary producers remain trusted;
this gate is not a broker ACL and gives no absolute race guarantee. Clients can
change commands and producers can publish after or during inspection. Exclusive
BL3 routing is an operational contract, not enforced against arbitrary publishers.
No broadcast inspection (which writes broker messages) is used.

Installed Kombu 5.6.2 was checked offline: `Channel.__new__(Channel)` exposes
`global_keyprefix=''`, `unacked_key='unacked'`,
`unacked_index_key='unacked_index'` and `priority_steps=[0, 3, 6, 9]` without
opening a channel. Regression coverage checks these actual defaults.

Bounds: 1 s connect/socket timeouts, 5 s inspection deadline, 1000 delivery/client
entries, 1 MiB processed delivery data, 8 s subprocess timeout, 512 MiB address
space and no core dump. SCAN count is a hint; oversized server responses may hit
the subprocess memory ceiling and fail closed. Neither payloads nor URLs appear
in launcher output. No migration flags are enabled by this gate.

Offline validation (2026-12-09): fake Redis coverage includes empty queues,
priority backlog, matching/unrelated unacked, unrelated backlog, unavailable
broker, unknown blocking list consumer/delivery, ordinary shared clients, orphan
reservation, installed Kombu defaults, prefix, deadline and startup ordering.
Review correction validation: `PYTHONPATH=backend
JWT_SECRET_KEY=offline-test-only-key-0123456789abcdef
DATABASE_URL=sqlite:///:memory: python3 -m pytest backend/tests/worker_startup -q`
passed **43 tests**; offline resource smoke also passed all three cases. Resource smoke is reproducible with
`python3 backend/tests/worker_startup/resource_smoke.py`: isolated subprocesses,
test-only JWT, in-memory SQLite, dotenv disabled, external network denied,
localhost port 1 for unavailable broker, and stubbed process launch for empty
fake broker. No actual service or broker is started.

Measured peak RSS / VmPeak (KiB): restricted worker import 74812 / 89700;
no-broker launcher 33152 / 45728; fake-empty launcher 43640 / 58152. All exited 0
under RLIMIT_AS=536870912. This supports import/preflight feasibility within
512 MiB per process, **not** a claim about live prefork execution, API memory,
fetch jobs or combined container RSS. Prior deployment and activation evidence
requirements remain in force.
