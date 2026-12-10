# Scheduling safety contract

Scope: repository fix based on e3ab2a3. No live schedule, CMS write, worker activation,
queue purge, deployment or runtime/resource change is part of this change.

## Preconditions and API

Both `POST /api/v1/articles/schedule` (`article_id`, `scheduled_at`) and
`POST /api/v1/articles/{id}/schedule?workspace_id=N` require an authenticated
editor/admin/superadmin, workspace access, active workspace and explicit
`publishing_enabled`. Existing publication permission consent/MFA is unchanged.
Scheduling does not grant consent, approve a review, or alter Planner records.

`scheduled_at` must include an ISO timezone and be more than two minutes in the
future. The UI interprets datetime-local as Asia/Ho_Chi_Minh and sends
`YYYY-MM-DDTHH:mm:00+07:00`; its minimum also uses that timezone, independent of
browser timezone. The two-minute margin reduces the enqueue-before-commit race
with the existing worker's 60-second early due check; it is not a transaction bound.
Article's existing naive SQL DateTime stores UTC; confirmation and full Article GET
return explicit `+00:00`. No schema migration is required.

`GET /api/v1/articles/scheduling-capability?workspace_id=N` is authorized and
read-only. It returns only `ready`, `code`, `task`, `queue`, never worker identities,
broker URLs or raw exceptions. A single worker must respond to ping, register
`app.tasks.publish_scheduled_article`, and consume `critical`. Control calls have
2-second reply timeouts (three calls, not an overall two-second request limit).
The existing Celery app/broker is used. Beat is not needed for ETA dispatch.

Missing or unreachable capability returns HTTP 503 `PUBLISH_WORKER_UNAVAILABLE`
before any dispatch or Article/Planner mutation. Capability is checked again for
each new scheduling request, never trusted from the frontend. The legacy bulk
schedule paths also use the shared helper; their existing per-item result envelope
reports failures rather than a top-level 503. Smart bulk's existing UTC input
convention is unchanged. No scheduling path falls back to Beat.

A successful response contains `article_id`, `status=scheduled`, canonical
`scheduled_at`, non-empty `celery_task_id`, and `dispatch_status=queued`.
This means broker submission acknowledged and DB record read back, not publication
or a durable guarantee that a worker will still be available at execution time.
The News UI only confirms success after full Article GET matches status, time and
exact task ID. Pending/unknown results block repeat submission in that UI session;
reload the article to reconcile before retrying. An identical existing schedule
returns its stored receipt without dispatching another task. A different schedule
requires explicit cancellation first. PostgreSQL row locks serialize concurrent
requests; SQLite acceptance tests check sequential idempotency only.

## Failure limits

Dispatch exceptions return 503 `SCHEDULE_DISPATCH_UNKNOWN` without saving a new
schedule. Commit/readback exceptions return 503 `SCHEDULE_CONFIRMATION_UNKNOWN`.
Both attempt non-terminating revoke of the allocated task ID. DB rollback and
broker revoke are compensation, **not atomic DB/broker transactions**: a broker
may accept before its acknowledgement is lost; a DB commit can succeed before a
connection error; a worker can disappear after inspection; revoke can fail.
Do not blindly retry unknown outcomes. Re-read Article, inspect the exact task ID
in broker/worker metadata and reconcile through the operator. No exception text
or connection secret is returned. Existing task execution still rechecks workspace
publication permission. No outbox/exactly-once claim is made.

`dispatch_status=queued` on a scheduled GET describes the persisted dispatch
receipt, not a live broker query. Pre-existing legacy scheduled rows with task IDs
are not retroactively verified by this patch; audit them before worker activation.

The existing `draft_review.revision` and `review_state` helpers expose revision-bound
`pilot_ready` and explicitly `grants_publish_permission=False`. There is no validated
scoped M3 pilot identifier in this route. A new global review gate is intentionally
not introduced. M3 publication remains pending separate scope identification,
review readiness and explicit publication authorization; this technical fix does
not authorize publication of an unreviewed pilot article.

## Sandbox verification

From backend:

```sh
pytest -q --confcutdir=scheduling_tests scheduling_tests
PYTHONPATH=. pytest -q -p scheduling_tests.fk_plugin --confcutdir=tests/publication_permission tests/publication_permission
```

The scheduling suite mounts the real FastAPI router with temporary SQLite tables,
real scope/permission checks, a test authenticated identity and a fake Celery app.
It never imports app.main or loads live settings. It exercises invalid/naive/past
times, unavailable/split worker evidence, queue failure, permission/access blocks,
UTC receipts/readback, sequential idempotency and commit compensation. No CMS calls.
The existing publication-permission suite's unmodified command currently fails
setup because review model FKs reference an unregistered `users` table (12 pass,
40 setup errors). The small `scheduling_tests.fk_plugin` only registers the real
User model after collection; with it, all 52 permission regression cases pass.
It does not replace application behavior or alter production code.

Frontend verification:

```sh
node --test frontend/scheduling-tests/contract.test.cjs
cd frontend && ./node_modules/.bin/tsc --noEmit --incremental false
```

The seven Node cases execute the actual scheduling branch with fake HTTP and
notifications, including mismatched readback, unknown outcomes and Vietnam date
minimum across midnight. These are UI contract tests, not a rendered browser E2E.

## Operator runbook — needs_main_action, do not activate yet

Reported current stack has only a BL3 evidence worker. That worker cannot satisfy
this contract. Do not add `critical` to it or start a publish worker: doing so may
drain historical publish messages immediately, including unrelated workspaces.
No second beta stack is needed or authorized.

Before any separately authorized activation:

1. Confirm the single canonical beta, owner and actual broker/DB identity from
   deployment documentation and application inventory. Keep publication held.
2. Read-only audit `critical` queue depth, registered tasks, active queues,
   reserved/scheduled/active tasks, and bounded Article rows with status scheduled,
   scheduled_at/task ID/workspace only. Avoid payload/credential dumps. Include
   existing Beat/direct scheduler paths and legacy backlog in the audit.
3. Identify every queued task's workspace and authorization; define disposition
   with the owner. Do not purge, drain, migrate queues or alter data as an audit.
4. Plan dedicated worker scope/routing isolation if the shared `critical` queue
   contains mixed or unapproved backlog. The current task is routed to `critical`;
   a dedicated queue needs a separate reviewed routing/capability change.
5. Main/operator must approve and execute the exact activation/resource/TTL plan
   on the existing beta after backlog disposition, with stop/rollback commands.
   No worker start command is safe to execute from this document alone.

Read-only control commands (existing environment and credentials only):

```sh
celery -A app.celery_app:celery_app inspect ping --timeout=2
celery -A app.celery_app:celery_app inspect registered --timeout=2
celery -A app.celery_app:celery_app inspect active_queues --timeout=2
```

After separately approved deployment, main can verify the capability GET and an
unauthenticated scheduling POST returning 401/403. Do not issue an authorized
schedule POST against live data as part of this fix. Full acceptance uses the
sandbox suite above. Rollback is reverting only this patch and redeploying the
previous application version; it does not undo already acknowledged tasks or
change the publication hold. Keep scheduling UI unavailable until reconciled.

The generic Article status PATCH rejects `status=scheduled` with
`USE_SCHEDULE_ENDPOINT`; it cannot forge a schedule without dispatch validation.

## Recorded validation (2026-12-10)

- Scheduling FastAPI/SQLite acceptance: **22 passed**; external networking blocked.
- Publication permission regressions with FK-registration plugin: **52 passed**.
- Frontend submission/timezone contract: **7 passed**.
- Frontend TypeScript (`tsc --noEmit --incremental false`): exit 0.
- `git diff --check`: exit 0.
- No rendered browser E2E, deployment, live capability probe, authorized live POST,
  CMS/provider call or worker activation was performed. The reported BL3-only
  runtime blocker remains; this patch does not make a publish worker available.


## Main deployed verification — 2026-12-10

Main live capability check workspace2 returned409 workspace_publication_held; no schedule POST issued, publication hold not changed. Three Article bodySHA256 preserved,statusdraft,scheduled_at null. API APScheduler publish_scheduler exists as an alternative legacy path; this new admission gate verifies Celery critical worker capability only and does not certify or disable that API scheduler. Full end-to-end scheduled publication remains blocked/unverified, not completed.
