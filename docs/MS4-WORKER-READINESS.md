# MS4 — Worker readiness diagnostics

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
