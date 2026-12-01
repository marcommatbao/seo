# Celery Redis configuration fallback

Main verification: native run `d14dffc632714d33b0a9e0faabb76abd` ended
`codex_turn_failed` after saving files; this was not a successful worker completion.
Main reviewed the diff and reran from backend:
`python3 -m pytest config_tests/test_celery_redis_config.py -q --junitxml=/tmp/celery-redis-main.xml`:
**15 passed in 0.75s**; py_compile and diff-check passed. No live worker or
backend deployment verification was performed.

Scope: narrow source patch against clean HEAD `0836dbe`. No CLAUDE source file
was found in this checkout (including tracked filenames). Configuration and
Celery's settings consumers were inspected directly.

## Cause and behavior

The supplied live variable-name inventory reports `REDIS_URL` present and
`CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` absent. Previously both Celery
settings defaulted to localhost independently of the configured Redis server.
This explains the configuration mismatch; live worker connectivity was not tested.

`Settings` now resolves missing, empty, or whitespace-only Celery URLs in a
Pydantic after-model validator, after defaults and settings sources are loaded:

- Nonempty explicit Celery URLs are preserved independently and verbatim.
- When `REDIS_URL` is explicitly supplied through a settings source, each blank
  Celery URL copies that exact string, including auth, TLS, DB index and query.
- Without an explicit `REDIS_URL`, legacy local defaults remain broker
  `redis://localhost:6379/0` and results `redis://localhost:6379/1`.
- Explicitly supplying local Redis `/0` makes both fallbacks use `/0`; no index
  rewriting or manual password URI construction occurs.

Existing string validation is retained; this patch does not add URL syntax or
connection validation. Tenant-scoped credential access remains unchanged. No
Google fields or encryption keys are inferred from similarly named variables.

## Offline verification

Command:

```sh
python3 -m pytest -q --noconftest backend/config_tests/test_celery_redis_config.py
python3 -m py_compile backend/app/config.py backend/config_tests/test_celery_redis_config.py
git diff --check
```

Results: **15 passed**; compilation and whitespace checks passed. Tests load the
actual config module without `app.main`, replace the process environment with
synthetic inputs, disable env files, and block socket creation, connections and
DNS. They cover authenticated Redis/rediss URL preservation, omitted/empty/blank
values, independent overrides, init precedence, legacy defaults, the cached
settings entrypoint, absent unrelated secret aliases and tenant credential
resolution. The initial test-loader failure was corrected by registering the
isolated module for Pydantic deferred annotation resolution.

## Remaining limits

No real env/config secret values, network, database or provider were accessed;
no dependencies installed, workers/beat/paid calls started, Git writes or deploys
performed. Passing offline settings tests does not establish worker health.
A missing worker still requires an actual deployed worker connected to the
resolved broker. The reported storage block still prevents backend deployment;
this patch does not resolve it.

Missing `GSC_CLIENT_ID` / `GSC_CLIENT_SECRET` must be supplied through the intended
Google setup; their values cannot be invented. Missing `KEY_ENCRYPTION_SECRET`
requires its own intended configuration and is not aliased to `CONNECT_SECRET`.
Commit/push and deployment remain with the main operator.
