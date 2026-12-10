# Phase 1: internal BigQuery CDP evidence

Fixed source: `tough-anagram-490809-k3.cdp_share_seo`, location
`asia-southeast1`. Only account 1 with confirmed mapping `{1: matbao.in, 2: matbao.net}` can use
this admin-only integration. The selected workspace DB site_url must exactly match
its mapped bare host or root HTTP/HTTPS URL. Cross-site roots are rejected.
The authenticated principal must also belong to internal account 1; established
legacy NULL workspace/user ownership maps to account 1, including the existing
superadmin. Other explicit account ownership remains denied. No request accepts SQL, project, table, site or
arbitrary workspace overrides. Optional `workspace_id` defaults to 1 and accepts
only 1 or 2 on all three endpoints; status/schema/needs include `workspace_id` and
`site` metadata, including sanitized provider failure responses.

## Credential prerequisite (main/operator)

For VibeHost env-only deployment, configure `CDP_GOOGLE_SERVICE_ACCOUNT_JSON`
as a backend **secret** environment variable containing the dedicated service-account
JSON (maximum 32768 UTF-8 bytes). Credentials are constructed directly in memory;
no temporary file is created. Never put its contents in docs, logs, source control,
build arguments or frontend environment variables.

Alternatively, mount a dedicated service-account JSON file outside the repository
and set `CDP_GOOGLE_APPLICATION_CREDENTIALS` to its **file path**. An explicitly set
`GOOGLE_APPLICATION_CREDENTIALS` file path is also supported when dedicated JSON is
absent, but must contain the same dedicated identity. Never paste JSON into either
path variable. Setting both dedicated JSON and dedicated path variables is rejected
(even if empty). Explicit JSON takes precedence over the generic path; empty,
invalid, oversized or mismatched JSON fails closed without any fallback.
Required identity: `genseo-reader@tough-anagram-490809-k3.iam.gserviceaccount.com`,
project_id `tough-anagram-490809-k3`, type service_account, Google OAuth token URI.
Grant dataset Data Viewer and project Job User. No existing GSC key, unrelated JSON env
variable, user ADC or SDK credential fallback is used. No secret is returned
or logged. Credential configuration and live availability are verified separately by the operator.
Install the pinned backend dependency through normal deployment tooling;
implementation/tests do not require installing the SDK locally.

## Admin API (existing visibility router)

Prefix: `/api/v1/geo/visibility/cdp`.

- `GET /status?workspace_id=2`: validates local credential configuration only. `configured`
  explicitly means provider permissions have **not** been verified.
- `GET /schema?workspace_id=2`: calls only `get_table` on the six approved names below.
  Main can use this after mounting credentials to verify location/schema
  without submitting any query job or scanning table data. No list/dataset scan.
- `GET /needs?start=2026-11-01&end=2026-11-30&workspace_id=2`: inclusive weekly DATE bounds,
  maximum interval 90 days; returns internal weekly needs evidence only.

Approved metadata: nhu_cau_chat_theo_tuan, van_de_khach_hay_gap,
tu_khoa_search_console_28_ngay, trang_search_console_28_ngay,
hieu_qua_bai_viet, ai_visibility_theo_ngay.
The first three validate approved field names, scalar modes and compatible
actual types. DATE is required for weekly tuan; other representations fail
closed pending a reviewed mapping. The last three remain metadata-only even
after discovery. Issues/GSC are also not queried in this phase: their approved
schemas have no date field for arbitrary requested period filtering.

Only weekly needs SELECT is implemented, with explicit columns and parameterized
site variants/period. Site variants are exact selected-host root HTTP/HTTPS properties,
bare host, and sc-domain property (matbao.in for workspace 1, matbao.net for 2); subdomains, suffix matches and caller variants
are excluded. Discovery checks table location before a SELECT.

Each read first dry-runs with cache disabled; missing estimate or estimate over
50 MiB fails closed. The execution also has maximum_bytes_billed=50 MiB.
BigQuery billing minimums apply; this is a per-job cap, not a monthly budget.
Each RPC/result wait has a 15-second timeout (not a single endpoint deadline),
retries disabled, maximum 100 returned rows and page size 100. Timeout attempts
job cancellation; cancellation cannot guarantee that billing has not occurred.
Exactly 100 rows is marked possibly_truncated. No pagination or unlimited reads.
There are no cloud data writes; SELECT jobs are the sole data-plane operation.

Statuses distinguish not_configured, no_permission, region_mismatch,
schema_mismatch, empty, partial and failed. Empty means a successful read with
no rows, never missing permission/configuration. Provider errors and raw rows
are never logged or serialized. Schema fields contain metadata only.

## Data policy and limits

Source owner asserts these are internal aggregates without PII. No raw GA4,
chat messages, user IDs, or archive code are used. Output text is limited to
240 characters and redacts email-like values, phone/long digit sequences,
identifier labels, control characters and URLs. Screening is conservative but
cannot establish that arbitrary natural language contains no person names;
source governance remains required. No anonymity claim is made. A suppression
threshold and approved free-text taxonomy have not been provided; these remain
operator policy prerequisites before broader exposure. Do not connect this
API to publication, AI prompts, or content generation. Internal counts and
needs evidence must never be inserted into published content.

No live query, secret change, deployment or archive execution was performed.
`docs/CDP-DISCOVERY.md` is maintained separately and must be preserved.
