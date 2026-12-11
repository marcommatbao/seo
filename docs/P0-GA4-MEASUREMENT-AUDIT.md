# P0b — GA4 measurement diagnostics

Backend-only read-only diagnostics. No tracking/configuration changes, OAuth scope
upgrades, new secrets, Admin SDK dependency or automatic event marking.

## Operator request

Use an existing authenticated admin/superadmin session. The endpoint enforces
both the role and workspace/account guard inside the handler on every mount,
including an internal mount; it does not rely only on the outer router guard.

```http
GET /api/v1/ga4/measurement-diagnostics/1?start_date=2026-11-01&end_date=2026-11-30&limit=30
GET /api/v1/ga4/measurement-diagnostics/2?start_date=2026-11-01&end_date=2026-11-30&limit=30
```

Dates must be ISO `YYYY-MM-DD`, start <= end, at most 90 days inclusive.
Limit defaults to 30 and is bounded to 1–50. Workspace 1 is expected to resolve
property `405256251`; workspace 2 `316693199`. These are operator expectations,
not hardcoded routing: compare returned `property_id` with the current connection.
Do not query both through one workspace or treat a configured domain as verified.

Each request reuses `get_ga4_client(workspace)`, including existing OAuth owner
and `analytics.readonly` scope checks. It reads property-specific Data API metadata
(timeout 15 seconds) then one report (timeout 20 seconds), with retry disabled and
no pagination. Only `eventName`, `eventCount`, and metadata-supported `keyEvents`
are requested, ordered by keyEvents descending then eventCount descending.
If keyEvents is unsupported, eventCount ordering alone applies; no deprecated
metric is substituted. Metadata failure does not trigger a guessed report.

## Response contract

- `success=true`, `status=observed`: `events` is a bounded observed list, possibly
  empty. Counts are aggregates for the requested period, not property totals.
  `row_count` is upstream report row count; `truncated` indicates the top list cap.
- Each event has `event_name`, nullable `event_count` and `key_event_count`,
  `status=observed`, `configured_as_key_event=null`, `counting_method=null`.
  Real zero stays zero; missing/invalid/nonfinite/negative values stay null.
  Identifiers outside GA event-name syntax are omitted and counted in
  `excluded_unsafe_names`; no URL, event parameters or raw user data is returned.
  A malformed value may be null in an otherwise successful report.
- `metric_support` comes from Data API metadata. This describes query schema,
  not configured key events. `property_timezone` comes from report metadata;
  `data_quality` exposes thresholding and other-row data loss flags.
- `measurement_status=configuration_unverified` always. `configuration` and
  `streams` explicitly remain unverified with null values: no Admin API call is
  made in this implementation. A zero key-event count does not prove an event
  is unmarked; a positive count does not establish its current configuration.
- `business_meaning=owner_verification_required`; `orders`, `revenue`, and
  `customer_conversion_rate` are null. The owner must confirm event meaning,
  order/revenue implementation, counting method and intended business goals.
- Failures return `success=false`, `events=null`, and `status` such as
  `unsupported_schema`, `invalid_response`, `permission_denied`,
  `authentication_required` or `upstream_error`. Structured Google insufficient
  scope reasons return `needs_scope` and `required_scope=analytics.readonly`.
  A generic 403 is not automatically labelled a scope problem. No upstream
  exception text is exposed; failures never become zero-count empty reports.
  Bounds violations return HTTP 422; access denial returns HTTP 403/404.

No Admin API credentials are requested. Admin key-event configuration, counting
method and stream/domain verification remain a separate authorized read-only
operator check after deployment. Do not interpret this diagnostic as that check.

## Legacy organic conversions

Existing `conversion_rate` is retained for consumers (including ai-defense UI).
It remains the legacy `conversions / max(sessions,1) * 100` calculation.
Added `conversion_rate_definition=key_event_count_div_sessions_times_100_not_session_rate`,
`event_per_session_ratio` (unscaled, null for zero sessions),
`session_key_event_rate=null`, `customer_conversion_rate=null`, and
`measurement_status=configuration_unverified` clarify its meaning. The legacy
`conversions` metric remains unchanged in this path; it is not validated by the
new diagnostic's schema check. `revenue_definition` identifies existing revenue
as GA4 totalRevenue, not verified order revenue. No frontend change is included.

## Validation and remaining verification

Local tests use real FastAPI routing/guards and real GA4 protobuf request/response
classes with fake Data API calls and temporary SQLite metadata tables. No live
Google calls, paid models, production writes, commits or deployment occur.
After deployment, main/operator should run the two GETs separately, record
property IDs, period/timezone, schema support, counts and quality flags, then
confirm definitions with the owner. Live configuration is not verified here.
