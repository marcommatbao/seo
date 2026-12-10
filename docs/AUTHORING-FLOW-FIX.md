# ContentAI authoring backend contract

The brief paths below are relative to `/api/content`; save-draft is relative
to the existing articles router.

Scope: brief generation and article save-draft only. No change to approval,
scheduling, publication or global credential policy. No provider calls are made
by the regression tests.

## Workspace credentials

Both `POST /brief/generate?workspace_id=…` and
`POST /items/{item_id}/brief/generate-ai?workspace_id=…` require workspace access.
The backend derives the account from the validated workspace owner, including
for a superadmin whose own account is NULL. Legacy NULL workspace ownership
maps to the existing internal-account contract; missing workspace or missing
owner account fails closed. Clients cannot choose a credential account.
The owner scope is applied during each actual async iterator step and cleanup,
then reset before returning chunks. Competitor scraping uses that owner too.

## Explicit brief replacement

Request additions (item generation):

```json
{"overwrite_existing": false, "expected_brief_revision": null}
```

If any brief exists, the default request returns HTTP 409 **before scraping or
calling Gemini**:

```json
{"detail":{"code":"BRIEF_EXISTS","message":"…","existing_brief_id":123,"existing_brief_revision":"sha256…"}}
```

Frontend must show an explicit action to replace the current brief. Only after
that user action, retry with `overwrite_existing: true` and the exact
`expected_brief_revision` from that response. Do not auto-confirm or auto-retry
409. A stale revision returns another 409. Permission to fix a slow generation
workflow is not permission to overwrite user content.

The backend checks the revision again under row locks when saving. If content
changed during generation, the stream ends with `BRIEF_SAVE_CONFLICT`; it does
not overwrite the current brief. Generation cost may already have occurred.

## SSE lifecycle and frontend handling

Existing wire framing remains `data: {"event":"…",…}\n\n`.

- `start`: request initialization only; no invented progress percentage.
- `chunk`: actual provider text.
- `complete`: `terminal: true`, `success: true`, `brief`, `raw`; item generation
  also sets `saved: true` only after the database commit.
- `error`: `terminal: true`, `success: false`, safe `message`, and one of
  `GEMINI_NOT_CONFIGURED`, `BRIEF_TIMEOUT`, `BRIEF_GENERATION_FAILED`, or
  `BRIEF_SAVE_CONFLICT` (the latter also has `saved: false`).

Missing key/client construction failure, provider failure, invalid JSON and
provider timeout end in a terminal error followed by EOF, without provider
exception strings or keys. Frontend must stop waiting on either terminal event;
EOF without a terminal event is interrupted/failed, never success. HTTP errors
before streaming must also clear the loading state.

Provider opening/idle waits are bounded to 45 seconds, total generation to
90 seconds. Optional pre-stream scraping is bounded to 20 seconds, giving at
most 111 seconds of upstream waiting including bounded iterator cleanup (excluding database/network delivery).
These bounds assume the event loop and provider coroutine honor cancellation.
Disconnect/timeout cancels local iteration; provider-side cancellation and
billing status are unknown. This is not a guarantee that cancelled calls are
unbilled. Cached shared SDK clients are not globally closed on request failure.

## Draft creation conflicts

`POST /save-draft` retains its existing response dictionary:
`success`, `article_id`, `status`, `is_new`, plus `created_at` or `updated_at`.
There is no new nested success envelope.

Creating with `planner_item_id` locks that planner row for the transaction.
Either existing link direction blocks duplicate creation with HTTP 409:

```json
{"detail":{"code":"PLANNER_ARTICLE_EXISTS","existing_article_id":"uuid","message":"…"}}
```

Frontend should offer to open the existing article. To update it, use the
existing save endpoint with explicit `article_id`; do not silently retry an
update or delete anything. A dangling forward link still blocks creation,
with `existing_article_id: null` if no same-workspace article can be resolved.
Article identifiers from other workspaces are not disclosed.

## Verification limits

`backend/tests/test_authoring_flow_fix.py` uses isolated SQLite fixtures and
mocked SDK/provider streams, covering terminal EOF, timeout, tenant contexts,
brief replacement conflicts and real save-draft route persistence. SQLite does
not implement PostgreSQL `FOR UPDATE`; production transaction serialization
is implemented in the queries but is not proved by a concurrent PostgreSQL
test here. No live keys, provider calls, publication, deployment or migrations
are involved.

Final backend verification: **68 passed**, 10 existing deprecation/schema warnings.
Command from `backend/` (test-only JWT value; isolated default database):

```sh
JWT_SECRET_KEY=isolated-authoring-tests-only-not-a-real-key \
DATABASE_URL=sqlite:////tmp/authoring-final-default.db PYTHONPATH=. \
pytest -q tests/test_authoring_flow_fix.py tests/test_geo_scan_context.py tests/test_content_draft_review.py
```

Python compile checks and `git diff --check` also passed. HEAD remained
`11ed69b`. Only the three backend implementation files, the new backend test,
and this document were edited for this backend task. Concurrent frontend work
and its verification document were left untouched.
