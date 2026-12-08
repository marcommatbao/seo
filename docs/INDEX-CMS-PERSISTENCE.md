# CMS inspection persistence contract

Backend scope: explicit CMS source inspection, on HEAD `6b0dd81`. Manual
`require_gsc: false` remains the existing hybrid path. No frontend changes.

## Requests and pagination

`POST /api/v1/index/cms-url-preview` (platform admin + workspace access):

```json
{"workspace_id":7,"page":1,"limit":20}
```

Page is an integer 1–100; limit is an integer 1–20. Exactly one CMS list request;
no follow-up page fetch, publishing, sitemap repair or index measurement.
Additive response fields: `page: integer`, `limit: integer`,
`has_next: boolean | null`, `total: integer | null`, `requests_used: 1`.
Only CMS `meta.hasNextPage` (strict boolean) and `meta.total` (nonnegative
integer, excluding boolean) supply pagination metadata. Missing/invalid values
are null; 20 returned rows do not establish another page. Existing preview
counts describe this page only. CMS article bodies are not returned.

`POST /api/v1/index/inspect-bulk` (platform admin + workspace access):

```json
{"workspace_id":7,"urls":["https://example.com/Case?q=A"],"require_gsc":true}
```

`require_gsc` is a strict boolean, default false. Strict inspection accepts 1–10
unique public URLs in the workspace origin, keeping path/query case and query
strings. Fragments are removed and host/default port normalized. It uses the
workspace's configured GSC property, not a caller-supplied `site_url`. Actual
property is the provider's `site_url_used`, which may differ from configuration.
No crawler/search fallback. Stop after the first unavailable/unreliable result;
remaining URLs count as unattempted.

## Durable response and readback

Additive response: `batch_id: string` (server UUID), `batch: ScanSession`.
Existing `results`, `total` (attempted count), `requested`, `unattempted`,
`require_gsc`, `crawler_fallback`, and `warnings` remain.
Successful results include `source: "cms_inspection"` and `observed_at: string`
(UTC ISO datetime captured after Google returns).

`GET /api/v1/index/scan-history/7?batch_id=<uuid>&limit=20` reads only authorized
workspace sessions. A foreign or absent batch returns an empty sessions array.
Omitting batch_id retains the existing history list. `total_sessions` is the
returned list length, not an unbounded total.

`ScanSession` uses existing `id`, `workspace_id`, `status`, `started_at`,
`completed_at`, `total_urls`, `checked_urls`, `checkpoint_url`, `results_summary`.
For these batches, `results_summary` is an object, not encoded JSON in the API:

```json
{
  "schema_version": 1,
  "source": "cms_inspection",
  "configured_property": "sc-domain:example.com",
  "requested_urls": ["https://example.com/Case?q=A"],
  "accepted": 1,
  "errors": 0,
  "unattempted": 0,
  "google_checked_urls": 1,
  "google_indexed_urls": 1,
  "measured_google_index_rate": 100.0,
  "observations": [{
    "url": "https://example.com/Case?q=A",
    "status": "indexed",
    "verdict": "PASS",
    "check_method": "gsc_api",
    "source": "cms_inspection",
    "site_url_used": "https://example.com/",
    "observed_at": "2026-12-08T01:02:03+00:00"
  }],
  "attempt_errors": []
}
```

Counts are integers; rate is number|null (null when accepted=0).
`site_url_used` is string|null: absent actual property stays null, never filled
from configured property. Error items are `{url: string, observed_at: string,
reason_code: string}` and contain no raw provider error/credential data.
The example is synthetic, not a measured site total.

`GET /api/v1/index/workspace-urls/7` retains existing pagination and adds
`source: string|null`, `site_url_used: string|null`, `observed_at: string|null`
to each row, resolved from its current session observation. Legacy source and
actual property stay null. Legacy observed_at uses its existing checked_at.
Readback does not fabricate historical properties from today's workspace.

## Storage, lifecycle and schema

Reuse `UrlIndexStatus` (unique workspace + exact URL) and **BulkScanSession**
(the actual model name in this checkout; there is no IndexScanSession model).
`results_summary_json` is the existing Text JSON column; schema_version=1 metadata
and bounded observations reside there. No model/table/column additions, no 010
migration, startup hook or migration-runner change is required. Prerequisite:
existing index tables and existing `check_method` column must already exist.
No live schema check or migration was run for this work.

Commit a running session before provider calls. Each accepted observation and
its session progress commit together in a bounded transaction, then finalization
commits and refreshes the session before responding. No provider call occurs
inside a DB transaction. Accepted means success=true, method=gsc_api and verdict
PASS/FAIL/NEUTRAL. Latest status is derived from verdict. Failed/crawler/search/
missing-verdict attempts change only session error counters, preserving prior
reliable URL data, session pointer and timestamp. No failed-only URL row is added.

Completed means all requested URLs yielded reliable observations. Partial means
at least one accepted observation plus errors/unattempted URLs. Failed means no
accepted observations. Cancellation finalizes known progress. An unavailable DB
returns 503 with code `inspection_persistence_failed` and batch_id; finalization
is best-effort if storage itself is unavailable. Process death/DB outage can
leave a running record; no background recovery or false completion is claimed.

Persistence retry for the same batch/workspace/URL is idempotent. Each explicit
request gets a new UUID and history entry; there is no client replay token and
no exactly-once claim for Google calls. Calls are not retried on persistence
failure. Each new explicit request legitimately makes another observation.
No cross-property deindex inference is made; current strict inspection clears
alert fields on the updated URL. Older observations remain in session history.
The existing bulk scanner has inline writes, not a reusable commit helper; this
bounded helper uses those same models/identity instead of parallel tables.

Legacy localhost rows remain untouched. With 500 legacy rows and N new distinct
public URLs, stored total becomes 500+N. Dashboard's existing `google_measurement`
counts only reliable GSC observations; unknown rows remain unknown. Stored total
and measured rate are never the total Google index for the entire site.

## Verification and operational limits

Run separately (existing global backend/tests fixtures access configured DB):

```sh
PYTHONPATH=backend python3 -m pytest -q backend/cms_source_tests --disable-warnings
PYTHONPATH=backend python3 -m pytest -q backend/index_scan_tests --disable-warnings
```

CMS tests inject a private SQLAlchemy base/SQLite engine before model imports,
use actual ORM constraints and new Sessions, AST-isolated real routes and
MockTransport. Tests block real DNS/socket connections. No app.main import,
OAuth/session integration test, live CMS/GSC/provider, configured DB, installation,
server, deploy or git mutation was performed.

Operational warning stays separate from inspection measurements:
`sitemap_not_repaired` remains in warnings. This backend does not repair sitemap,
clear/rehost legacy history, auto-fetch CMS pages, or establish a full corpus
size. CLAUDE.md was absent from this checkout; no other repository's instructions
were substituted. Frontend consumption is a later task.
