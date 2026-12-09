# MS4 — Worker readiness diagnostics

## Controlled jobs and rolling restart — 2026-12-09

Revision `6e8ddee` deployed successfully in job `cmxfvbvq001670i5fhl60ugo5`.
Previous redeploy `cmxfuq2ak00x20i5fx8gbs1ll` failed the overly strict broker
consumer preflight; Vibe Host retained the old healthy runtime. Removed the
CLIENT LIST gate, retained bounded dedicated backlog/unacked checks and CAS.
Independent combined worker/GEO regression verification: **148 passed**.

Live evidence:
- Job `e83b64c5-5fbb-43f3-8187-171988678594`: consumed once; terminal
  `unverifiable`, capture `19303b56-d815-4d9e-ba7d-2cd03e6f72a1`, reason
  `robots_origin`. Same idempotency-key POST returned the same job/capture and
  attempts=1; no duplicate execution was observed.
- Canonical-origin job `34196f25-a15b-4338-a058-ef0a6ee80447`: consumed once;
  capture `02c6dc42-1e5f-4a95-8c02-f73262dcc009`, reason `body_limit`.
- Replacement worker `bl3@f4dbd2e83a22` responds ready/run_job=true; original
  worker was `bl3@1a3c9966cb0a`. Prior job/capture readback survives replacement.
- Post-restart job `49052e88-ca38-489a-8a57-b9ba18dbc262`: consumed once,
  capture `56006489-7b66-462b-a4ee-5a34fc20a671`, reason `robots_unknown`.

These establish real broker delivery, terminal handling, persisted readback,
idempotency, replacement startup and processing after restart. They do NOT
establish a successfully verified backlink, live in-flight interrupted-job lease
recovery, live cancellation, or peak memory under successful fetch load. Those
remain acceptance gaps; **full MS4 is not closed**. Do not relax robots/body
limits to manufacture a successful fetch. Periodic schedules/Beat stay off.


## Worker activation — 2026-12-09

Implemented/pushed revision `35282a5`; redeployed the existing Vibe Host backend
`cmx2sunyq00281b9a47swsdct` (job `cmxfsmbg5004g0i5fj9hyz83e`: succeeded).
No duplicate stack/service was created. Existing 0.5 CPU / 1024 MiB limits retained.

Read-back `/api/v1/health/detailed`: Redis `ok`, Celery `ok`, `reason_code=ready`,
`worker_count=1`, `run_job=true`. Runtime worker `bl3@1a3c9966cb0a` consumes
`bl3_evidence` with its dedicated app. `periodic_enabled=false`; Beat remains
unverified and was not started. Runtime logs include three failed preflight
attempts before the successful worker banner; do not call startup clean on the
basis of the final readiness alone. The readback proves the final running state,
not the cause of the preceding transient gate failures.

Independent isolated validation: **111 passed in 17.85s** (startup/preflight,
readiness and BL3 job regression tests). Local import smoke ~73 MiB peak RSS is
not a representative live-job peak measurement.

Remaining MS4 acceptance: authorized bounded real-job terminal/capture readback,
duplicate dispatch/cancel checks and coordinated restart recovery. No live job
was dispatched for this checkpoint; general queues are intentionally not consumed.

Operations on the same Vibe Host project:
- Enable: `set_env START_BL3_WORKER=true`, retain `BL3_QUEUE=bl3_evidence` and
  `BL3_PERIODIC_TICK_ENABLED=false`, then `redeploy_project` and wait for the job.
- Disable/rollback: `set_env START_BL3_WORKER=false`, then redeploy the same project;
  do not purge queues or switch back to the legacy queue.
- Logs: `get_runtime_logs(projectId="cmx2sunyq00281b9a47swsdct", filter="bl3")`.
- The worker shares the backend lifecycle; no separate always-on beta or TTL
  exemption was introduced. Platform restart/stop allowance remains unverified.

## Live checkpoint — 2026-12-09

Read-only authenticated check through the existing frontend proxy:
`GET https://seo.vibe.tinhgon.xyz/api/v1/health/detailed`.

- Redis: `status=ok`.
- Celery: `status=error`, `reason_code=no_workers`, `worker_count=0`.
- `capabilities.run_job=false`, `capabilities.periodic_tick=false`.
- `periodic_enabled=false`; Beat remains `not_verified`.
- A bounded backend runtime-log lookup filtered by `worker` returned no lines;
  this does not prove there is no worker process.

**Acceptance blocked:** no worker answered the control probe. This cannot
separate stopped/missing workers from disabled or unreachable remote control.
Redis availability is not evidence of task delivery. Do not dispatch a test job
and call the result verified, enable schedules, or claim MS4 complete.

Next operations checklist for the existing shared Vibe Host stack only:

1. Inspect actual worker process/service command, broker target identity (without
   revealing credentials), revision and queue bindings. Confirm whether a worker
   is absent or its control interface is unavailable.
2. Identify the supported process/service configuration mechanism and current
   runtime limits before changing startup. Reuse the existing stack; do not
   create another beta or assume an API container is a worker.
3. Restore the scoped worker consumer if needed, leaving periodic schedules off;
   read readiness again and verify the exact BL3 task plus `low_priority` queue.
4. Use an authorized test target for one manual job; verify terminal state and
   persisted capture, duplicate-dispatch idempotency, cancellation and bounded
   recovery after a coordinated restart.

No worker start/restart, job dispatch, migration, provider call, schedule change
or runtime configuration write was performed at this checkpoint.


Main independently reran isolated tests: **24 readiness tests passed in 0.21s**
and **57 BL3 regressions passed in 10.24s**. Scoped Python compilation and
`git diff --check` passed. These results do not establish live broker delivery
or restart recovery. No commit/push/deploy performed in this verification.

The existing superadmin-only `GET /health/detailed` Celery check uses the configured
Celery app's broker and remote-control broadcasts only: ping, registered tasks,
and active queues. It never dispatches jobs or starts workers/beat.

Existing `status`, `worker_count`, and `workers` fields remain. `reason_code` is:

| Code | Status | Meaning |
| --- | --- | --- |
| not_configured | unknown | Celery library/app unavailable |
| unreachable | error | Broker/control failure or request deadline exceeded |
| no_workers | error | No worker pong; stopped workers and disabled remote control cannot be distinguished |
| ready_partial | warning | Workers replied, but required BL3 task/queue capability was not proven |
| ready | ok | Required worker capabilities were observed |

A capability requires a pinging worker that both registers the exact task and
consumes `low_priority`. Run-job task is
`app.backlink_catalog.fetch_worker.run_job`. If `BL3_PERIODIC_TICK_ENABLED` is
true, readiness additionally requires a consumer registered for
`app.backlink_catalog.fetch_worker.periodic_tick`. Different workers may provide
the two capabilities; task and queue evidence for each must come from the same
worker. Missing replies are not evidence of readiness. Idle workers qualify.

`capabilities.beat` is always `not_verified`: task registration does not prove a
running beat or a recent heartbeat. `ready` covers worker capabilities only, not
end-to-end job execution, schedule delivery, DB health, or overall MS4 completion.
Redis green is independent: the infrastructure Redis check can use a different
endpoint/database from the Celery broker, and does not prove worker readiness.
No URLs, credentials, or raw Celery exceptions are returned or logged here.

Control reply timeout is 2 seconds per command, with connection/socket bounds of
2 seconds and no connection retries. Blocking work runs in Starlette's threadpool;
the route stops awaiting it after 10 seconds. Cancellation cannot kill a running
thread, so this is a response deadline, not a universal transport kill guarantee.
No retry loop or background service is introduced. Health reads still broadcast
control messages when explicitly requested by an authenticated superadmin.

This slice changes no schema, scheduling, startup, or recovery policy. Worker/beat
operations, restart recovery and fresh live checks remain separate future work.
Validation uses isolated fake control replies and the existing private BL3 job
suite; it does not contact a live broker, DB, provider, or import `app.main`.
