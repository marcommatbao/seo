# CDP demand map — internal evidence (steps 1–2)

Offline implementation only. Main performs any live reads, deployment, and production changes.
No AI calls, UI, publishing, supplied-URL fetching, or generated/public content integration.
No customer text or internal source counts belong in generated/public content automatically.

## Usage

These GET paths are relative to the existing router that mounts `/cdp`.
Use existing admin authentication. Tenant/workspace checks remain mandatory.
Start with Matbao.net: `workspace_id=2`; workspace 1 is exclusively Matbao.in.
The default remains workspace 1 for compatibility; explicitly pass 2 for Matbao.net.

| Path | Parameters | Source |
| --- | --- | --- |
| `/cdp/needs-map` | `workspace_id=2&start=YYYY-MM-DD&end=YYYY-MM-DD` | `nhu_cau_chat_theo_tuan` |
| `/cdp/needs` | same ordered date range, at most 90 days apart | same source rows |
| `/cdp/issues` | `workspace_id=2` only | `van_de_khach_hay_gap` |
| `/cdp/search-queries` | `workspace_id=2` only | `tu_khoa_search_console_28_ngay` |
| `/cdp/search-pages` | `workspace_id=2` only | `trang_search_console_28_ngay` |
| `/cdp/content-performance` | `workspace_id=2` only | `hieu_qua_bai_viet` |

Evidence endpoints reject additional parameters, including period filters and SQL.
Schemas/types were confirmed from saved metadata, then are validated against actual
provider table metadata before each read. Only the fixed project
`tough-anagram-490809-k3`, dataset `cdp_share_seo`, region `asia-southeast1` and
reviewed tables/columns are supported. AI visibility remains metadata-only.
All reads reuse one explicit-column SELECT helper: exact site variants passed as
parameters, 50 MiB dry-run and execution billing caps, 100 returned rows, 15-second
provider operation timeouts, no retries, cancellation on result failure.
There is no arbitrary SQL, project, table or site input. No raw-chat/GA4 reads or raw-row logging.

## Interpretation and limits

- `ready` means the bounded read succeeded; `empty` means no rows, not zero demand.
  `partial` indicates a reached cap or ambiguous map grouping. Configuration failures
  return `not_configured`; other failures remain `failed` or explicit permission/schema
  errors. Null metrics stay null; zero remains a measured zero. Negative, nonfinite,
  wrong-type metrics fail closed. Counts require integers.
- Needs map groups the source `san_pham` / `nhu_cau` labels only. There is no AI,
  classification, scoring, ranking, or inferred priority. `so_nong` and `so_am`
  retain their original names; their business meaning is unconfirmed.
- Each weekly key (week, product, source need label) contributes at most once.
  Repeated keys suppress totals rather than choosing which count is authoritative.
  Counts across distinct weeks are source events, never deduplicated people/users.
  No guarantee of unique users within or across source categories is available.
- Totals are nullable per metric. Any null contributing value makes that metric
  unknown. A cap, duplicate weekly key, or redacted grouping label suppresses totals;
  `totals_complete` is false. Missing weeks are not filled with fabricated zeros.
  Completeness describes returned source rows only, not upstream collection coverage.
- Issues and GSC have no confirmed date columns. Their actual period and watermark
  remain unknown. `28_ngay` in a table name does not prove any actual start/end.
  Table modification time is metadata, never a data watermark.
- Content `du_lieu_den` provides the maximum watermark among returned non-null rows
  only, not a whole-table freshness guarantee. Missing dates/caps set its partial
  indicator. Publication dates do not establish the observation window.
- Text uses the existing bounded PII redaction. Page URLs preserve only HTTP(S)
  selected-domain or www hosts, strip query/fragment, reject credentials, ports,
  external hosts and identifiable paths. No URL is fetched. Rejected URLs become
  `[redacted]`; null URLs remain null. Redaction is conservative and may hide labels.

## Main verification / review template

After reviewing this patch, main can run bounded authenticated reads on the confirmed
app with workspace 2. Check schema, access denials, billing budgets, response status,
unknown GSC/issue windows, and content returned-row watermark before using evidence.
Do not treat offline tests as proof of live permissions or freshness.

Private review draft (keep outside tracked files): selected site; requested needs
period; read statuses/cap flags; source taxonomy; evidence gaps; nullable totals
completeness; known/unknown watermark; human review decision. Do not copy raw
customer text or internal counts into this tracked document. No sample production
numbers or fabricated evidence are supplied here.

Offline validation, from `backend`:

```sh
PYTHONPATH=. JWT_SECRET_KEY=offline-cdp-test-only-secret DATABASE_URL=sqlite:////tmp/cdp-offline-steps12.sqlite pytest -q tests/test_cdp_bigquery.py tests/test_cdp_evidence.py
```
