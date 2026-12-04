# BL3 evidence jobs — backend contract

Backend jobs and periodic DB schedules are implemented against HEAD `797cb12`.
No broker, provider, real worker or deployment was used for validation.
An initial pytest invocation omitted --confcutdir and loaded the parent fixture
that calls create_all on the default DB engine. Its target was not inspected;
that run is excluded from verification claims. All reported runs use isolated
fixtures and --confcutdir.
No sites are enabled or scanned automatically. Frontend is maintained separately.
No `CLAUDE.md` exists in this checkout.

## Migration 009

009 is untracked/unreleased in this checkout. Its private metadata now includes
`bl_fetch_schedules` alongside admission/jobs/outbox/captures. The workspaces stub
is only an FK reference and is never created. Capture ORM/DB immutability remains.

Review DDL offline:

```sh
PYTHONPATH=backend python3 backend/migrations/009_backlink_evidence_jobs.py
```

Controlled startup is opt-in with `APPLY_BACKLINK_EVIDENCE_MIGRATION=true`.
Default is false. See [rollout](BL3-SCHEDULES-ROLLOUT.md) for preconditions,
scoped verification, ordering, disable procedure and remaining main actions.
Existing tables are not altered or dropped; incompatible existing metadata aborts
startup. The DDL printout is not an idempotent SQL apply script.

## API

Prefix: `/api/v1/backlink-catalog/{workspace_id}/evidence`.
Existing authentication and tenant workspace guard apply. Inactive principals
are rejected; viewer/editor/admin/superadmin may read; only admin/superadmin may
write. The actor ID comes from the principal, never the request. An inactive
workspace can be fetched explicitly without changing its activation status.
Worker execution separately requires its owning account to be active/trial and
unexpired, and the original actor still enabled, admin/superadmin and authorized
for that tenant. Account lifecycle is checked without updating account state.

| Method | Suffix | Response |
| --- | --- | --- |
| POST | `/jobs` | `JobView` (200, including idempotent replay) |
| GET | `/jobs` | array of `JobView` |
| GET | `/jobs/{job_id}` | `JobView` |
| POST | `/jobs/{job_id}/cancel` | `JobView` |
| POST | `/jobs/{job_id}/revoke-terms` | `JobView`; consent false, active job cancelled |
| POST | `/jobs/dispatch-pending` | `{"examined": 1, "dispatched": 0}` |
| GET | `/captures` | array of `CaptureView` |
| GET | `/captures/{capture_id}` | `CaptureView` |

Lists accept `limit` (default 20, range 1–100) and `offset` (default 0,
range 0–10000), with deterministic timestamp/ID ordering. No unbounded list.
The existing supplied-HTML `/analyze` endpoint remains separate and unchanged.

Synthetic POST body, `Content-Type: application/json`:

```json
{
  "source_url": "https://source.example/page",
  "target_url": "https://target.example/path?edition=A&edition=B",
  "terms_reviewed": true,
  "idempotency_key": "bl3-synthetic-001"
}
```

All four fields are required. Strict types, unknown fields, duplicate JSON keys,
deep nesting and oversized bodies are rejected through the existing 2 MiB body
decoder. URLs have a 2048-character cap; key has a 100-character cap and accepts
only ASCII letters/digits/`_.:-`. Only literal boolean `true` affirms terms.
Robots and transport policy are server-fixed, with no client override.

Source URLs cannot have queries, fragments or credentials and must pass the
existing safe-fetch URL guard. Target URLs are never fetched/resolved; exact
query spelling, ordering, duplicates and case are retained for the parser's
matching semantics. Credentials/fragments and known sensitive query keys
(token, secret, password, auth, credential, signature, API key, session, cookie,
code, JWT patterns, including decoded keys) are rejected before persistence.
This is a conservative key filter, not a secret classifier: callers must never
put secrets in path/query values or arbitrary business keys.

**Private business metadata:** exact source/target request URLs remain in job
storage for execution, plus a payload digest. This storage is not encrypted by
this feature; use only non-secret URLs. Request URLs/query strings are not
returned by job reads: display URLs omit query/fragment; `target_digest` is
SHA-256 of the exact requested target string so query variants are distinguishable.
No raw HTML, raw headers, cookies, DNS answers, exception text or provider
responses are persisted. Captures contain only the real analyzer's validated
JSON result, capped at 20 matches and 64 KiB serialized JSON. Analyzer text
snippets remain page-derived business evidence, not guaranteed secret-free.

`JobView` example (IDs and timestamps illustrative):

```json
{
  "id": "00000000-0000-0000-0000-000000000001",
  "workspace_id": 1,
  "actor_id": 7,
  "source_url": "https://source.example/page",
  "target_url": "https://target.example/path",
  "target_digest": "<64 lowercase hex characters>",
  "state": "queued",
  "created_at": 1796342400,
  "updated_at": 1796342400,
  "attempts": 0,
  "lease_until": null,
  "reason": null,
  "terms_reviewed": true,
  "capture_id": null
}
```

All job/storage/lease timestamps are UTC Unix seconds. `result.captured_at` is
the actual adapter capture time as an ISO timestamp, or null on unavailable
capture; `stored_at` is persistence time and does not replace capture time.
States: `queued`, `running`, `succeeded`, `unverifiable`, `failed`, `cancelled`.
`succeeded` means static evidence was interpretable (presence **or absence**),
not that a backlink exists. Read `result.state` and `result.matches` to distinguish.
`reason` describes job failure/cancellation; unavailable-fetch reasons are in
the capture's `result.reason`. Terminal jobs do not restart on replay.

`CaptureView` fields:

```text
id: string
job_id: string
workspace_id: integer
actor_id: integer
stored_at: integer UTC epoch
transport_method: "dns_pinned_http/v1"
result: StoredEvidenceResponse (AnalyzeResponse with matches capped at 20)
```

`result` includes `state`, `reason`, sanitized `source_url`/`final_url`/
`target_url`, `captured_at`, `method`, HTTP/body completeness flags,
`content_sha256`, `matches` (ordinal, href, text, rel and attribute
interpretations), truncation flag, parser/match policy and limitations.
Transport provenance belongs to the new outer `transport_method`; the inner
analyzer's existing `source="caller_supplied_html"` and
`verification_scope="supplied_html_unverified_origin"` describe its input
boundary, not the acquisition adapter. `live_verified` always remains false;
index/freshness remain unknown. This is no browser rendering, crawler visibility,
search indexing proof or SEO guarantee. No new authenticated-origin assertion.

Static errors: 401 inactive principal; 403 unauthorized role; workspace guard
403/404/423/503 as applicable; 404 `evidence_not_found`; 422
`invalid_catalog_request`; 409 `idempotency_payload_conflict`,
`evidence_active_limit`, `evidence_rate_limit`, `evidence_transaction_conflict`
or `unsupported_evidence_database`. SQL/input/exception text is not echoed.
Idempotency key is unique per workspace; same key + changed request is 409.
Replay retains the original actor history even if another admin replays it.

## Admission, dispatch and worker execution

Limits: 3 queued/running jobs and 10 new jobs in a rolling hour per workspace,
including cancelled/failed jobs in the hourly count. No process-local limiter.
Admission inserts/locks a workspace revision row before checking limits and
idempotency; job and outbox commit together. PostgreSQL design assumes READ
COMMITTED isolation; concurrent admissions serialize through a row UPDATE.
SQLite concurrency is tested; actual PostgreSQL concurrency is **not verified**.

After admission commits, the API attempts bounded dispatch of at most 20
queued/expired jobs in that workspace. Broker failure leaves the job queued and
outbox durable. The same authorized admin repair endpoint redispatches queued
jobs and expired running leases; outbox `sent_at` is advisory, not an execution
acknowledgment. Duplicate deliveries are intentional and safe at claim time.
There is no background outbox sweeper in this delivery. If the queue/worker is
missing, UI must show `queued`; it must not invent progress or completion.

The existing Celery app explicitly registers
`app.backlink_catalog.fetch_worker.run_job`. Dispatch uses queue `low_priority`
and a single positional job ID, never URLs or credentials. Existing
`celery -A app.celery_app:celery_app worker` deployments must actually consume
`low_priority`; registration alone does not prove a worker/broker is running.
No task decorator with a synchronous dev/no-op fallback is used for dispatch.
The registration function is pure and does not import config/database at module
import; the actual task lazily opens the existing `SessionLocal` at execution.

CAS claim allows queued work or an expired running lease. Lease is 60 seconds;
task soft/hard limits are 40/50 seconds, safe-fetch default budget is 15 seconds,
max attempts is 3. Duplicate current claims return without fetching. Hard kills
leave recoverable leases; expired third attempts become failed when redispatched.
Ordinary worker failures terminate with `worker_failure` (no automatic retry),
controlled transport failure becomes an immutable unverifiable capture.

Before and after fetch the worker checks consent and original actor/account
authorization. Completion checks state, unexpired lease, attempt and consent in
one conditional UPDATE, then inserts at most one capture in the same transaction.
Stale attempts cannot overwrite a newer attempt; cancellation cannot be replaced
by success. Running cancellation is best effort: a request already sent may
finish externally, but its result is not saved after cancellation. Authorization
checks are point-in-time; external account changes immediately after the final
check are not transactionally locked with completion. No raw fetch transaction
is held open during network I/O.

## Verification and remaining work

Offline tests use a private per-test SQLite file with FKs, mocked fetch/job
transport, real catalog router and real workspace-guard function with its tenant
DB boundary redirected to that private SQLite. They cover roles, IDOR, actor
history, strict requests, limits, SQLite concurrent admission, idempotency,
outbox rollback/failure/repair, exact target query, lease/attempt CAS, cancellation,
consent/account revocation, result readback, DB/ORM capture immutability, task
registration and explicit migration idempotence.

```sh
PYTHONPATH=backend python3 -m pytest -q backend/tests/bl3_jobs --confcutdir=backend/tests/bl3_jobs
PYTHONPATH=backend python3 -m pytest -q backend/tests/bl3_fetch --confcutdir=backend/tests/bl3_fetch
PYTHONPATH=backend python3 -m pytest -q backend/tests/test_backlink_evidence_parser.py backend/tests/test_backlink_evidence_api.py --confcutdir=backend/tests/bl3_jobs
```

The `--confcutdir` excludes the parent fixture that creates tables on the default
application database. No `app.main` tests, installs, server, paid/live provider,
production DB or deploy. PostgreSQL DDL is compiled only; real PostgreSQL locks,
trigger execution, broker delivery and production worker execution are untested.
Results for this change: jobs/schedules/startup009 57 passed; safe fetch 64;
parser 65; analyzer API 41; startup008/runner 40; draft contract 6.
Each suite ran in a separate pytest process with --confcutdir. No full runtime
application or real worker was started in those isolated runs.
Migration DDL dry-run, Python compilation and `git diff --check` passed.

Schedules and startup 009 are described below; actual broker/worker/PostgreSQL
operation remains a main/operator verification step, not an offline test claim.

## Schedule API (frontend contract)

All three endpoints require admin/superadmin and the existing workspace guard.
Prefix is the same `/api/v1/backlink-catalog/{workspace_id}/evidence`.

| Method | Path | Body / response |
| --- | --- | --- |
| GET | `/schedules` | `ScheduleView[]`; limit 20 (1–100), offset 0 (0–10000) |
| POST | `/schedules` | source_url, target_url, terms_reviewed:true, enabled:false (default), interval_seconds:86400 (default); returns ScheduleView |
| PATCH | `/schedules/{id}` | expected_version, enabled, terms_reviewed, all required; returns ScheduleView |

POST uses the exact job URL/consent validation. Interval is a strict integer
86400–31536000 seconds. No job idempotency key is needed (only null accepted).
POST is not idempotent; do not silently retry creation. URLs/interval are immutable;
create a disabled replacement to change them. PATCH requires current version;
stale version is 409 `schedule_version_conflict`, missing/cross-tenant ID is 404.
Enabling requires literal terms_reviewed:true or returns 409 `terms_required`.
Disabling/revoking increments version, invalidating pending jobs of prior revisions.
The modifying admin becomes the schedule actor. UI must present recurring-fetch
consent explicitly; creating a schedule defaults disabled, never globally enables.

ScheduleView fields: id, workspace_id, actor_id, source_url, target_url,
target_digest, terms_reviewed, enabled, version, interval_seconds, next_due,
retry_after, created_at, updated_at. Times are UTC Unix seconds. Display URLs and
target digest follow JobView privacy rules. next_due starts creation + interval.

Tick selects at most 20 due enabled/consented rows with PostgreSQL SKIP LOCKED.
Schedule lock, slot admission and next_due update share a transaction. Stable job
key `schedule:{id}:{version}:{due_epoch}` uses existing workspace uniqueness;
public manual job requests reserve/reject the `schedule:` prefix (422).
Admission retains the same workspace caps (3 active, 10/hour), including manual
jobs. On capacity conflict the slot stays due with a one-hour retry_after, avoiding
per-minute admission floods. Success advances to the first future interval slot,
skipping missed slots rather than replaying an outage backlog. No infinite job
queue is generated. Failed authorization disables the schedule and bumps version.
Worker checks schedule enabled, consent and revision before fetch and after fetch;
final check locks schedule through capture commit. Revoked authorization cancels
execution without capture. Already completed captures remain immutable; manual
jobs keep their existing job consent rules. A request already in flight cannot
be recalled. Identity/account checks remain point-in-time as described above.

Tick registration and its 60-second Beat entry are conditional on strict
`BL3_PERIODIC_TICK_ENABLED=true` (default false). The task itself rechecks this
flag before opening a session. Queue is low_priority; only the existing Celery
worker executes it. This lifecycle flag does not set cadence or consent; those
remain per schedule in DB. There is no API thread, custom cron or startup worker.
Broker failure leaves admitted jobs repairable through dispatch-pending; tick
only dispatches workspaces admitted in that tick, not a global outbox sweeper.
