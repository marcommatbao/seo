# M2 — Internal evidence review contract

Implemented against `f161241`, 2026-12-10. Deployed runtime revision `0398591`; M1 briefs still need human review.

Live readback: backend job `cmxh7g9vp0hlr0i5fxbeig4c9` and frontend job
`cmxh7ggvr0hmj0i5fqrrdtxax` succeeded. Workspace 2 pilot plan ID 1 is draft;
items 1/2/3 are idea, article_id/publish_date null. Each has a manual brief and
version-1 evidence record, review_status=pending; PUT/GET exact readback verified.
Existing item serializer does not expose evidence; deployed frontend bundle has
panel code. Browser click-through remains unverified. Main rerun: 32 backend
tests (including legacy internal superadmin) and 8 frontend tests passed.
The successful live evidence PUT/GET establishes additive table availability,
not an independent PostgreSQL index/FK inventory audit.
No M3 generation, revision approval, CMS/publish, provider queries or paid AI.

## API and boundary

`GET|PUT /api/v1/content-planner/items/{item_id}/evidence-review?workspace_id=2`

Requires active session, **internal superadmin/admin/editor**, internal account 1 (legacy NULL account follows existing internal-account convention),
workspace access, confirmed site mapping (1 → matbao.in, 2 → matbao.net).
Viewer, external accounts and mismatched site are denied. Explicit workspace is mandatory.
Item and its plan/linked Article, plus reverse Article links, must align with the workspace;
legacy NULL item ownership does not grant access. No user/actor/workspace/approval in the write body.
GET of an existing item without evidence returns 200, `version: 0`, `evidence: null`.
An absent/wrong-workspace item returns 404; inconsistent plan/article returns 409.

One record per CPItem in `cp_evidence_reviews`, no evidence relationship added to CPItem/Brief/Article serializers.
Neither existing exports nor provider prompts read this table. Activity reuses CPActivity with only
`evidence_review_saved` + session actor; no source, decision, count or rationale in activity.
GET/PUT response: `{item_id, workspace_id, internal_only: true, review_status: "pending", version, actor_id, updated_at, evidence}`.
`pending` is fixed: persistence is not content approval or revision review.

PUT body (version 0 creates; later version must equal persisted version):

```json
{
  "version": 0,
  "decision": "defer",
  "confidence": "needs_review",
  "rationale": "Broader corpus and technical review pending",
  "priority_reason": "Useful question; current sources have limits",
  "content_owner": null,
  "effort_reason": null,
  "sources": [{
    "kind": "cdp_needs", "reference": "M0:needs-net",
    "status": "ready", "requested_start": "2026-11-12", "requested_end": "2026-12-09",
    "actual_start": null, "actual_end": null, "watermark": null,
    "maximum_bytes_billed": 52428800, "row_limit": 100,
    "count": null, "count_unit": "unknown", "completeness": "unknown", "reason": "Freshness and upstream completeness unknown"
  }],
  "public_urls": []
}
```

- Decisions: `update/create_candidate/consolidate_candidate/defer/technical_referral`.
  Confidence: `observed/hypothesis/needs_review`. Optional owner is unassigned, never inferred from actor.
- At most 12 sources and 12 public URLs. Source kinds: `cdp_needs/cdp_issues/search_pages/search_queries/content_performance/geo_report/corpus_audit`.
- Source status: `ready/partial/unknown/blocked/stale`; completeness: `partial/unknown/bounded_return`.
  `bounded_return` describes returned scope, never complete upstream coverage. Unknown count is NULL, not zero.
  Non-null count needs unit `source_rows/events/groups/observations/pages`, never unique customers by inference.
- Requested and actual date ranges independently require both ordered dates or both NULL. Watermark nullable;
  acquisition/review time is never substituted for freshness. UI watermark input is UTC.
- Optional caps describe the referenced read, not permission to execute: bytes 0..50 MiB, row limit 1..100.
  Count integer 0..1,000,000. Rationale ≤800, priority reason ≤400, owner ≤100, effort/source reason ≤240.
- References ≤120, opaque `[A-Za-z0-9_.:#-]`, no filesystem paths. UUID references supported.
  Main/evidence owner must relocate private snapshot to approved storage and resolve opaque refs privately;
  neither API nor UI accesses or returns a server path. No private snapshot was read for M2.
- HTTPS links only to confirmed own-site hosts (workspace 2 also wiki.matbao.net), ≤600 characters,
  without credentials, port, query, fragment or detected sensitive path. These are **links only**, never fetched.
  Link validation does not establish canonical/factual verification.
- Extra fields rejected at every structured level. Text screening rejects email markers, long phone-like sequences,
  controls, markup, obvious credential/path markers. It is conservative heuristic screening, **not anonymization**
  or proof that all PII is absent. Only short editorial summaries belong here; no raw CDP rows/chat/customer stories.
- 422 invalid input; 403 denied; 409 stale version (atomic SQL version predicate or unique create conflict).
  Successful PUT increments version, commits actor + generic activity atomically and returns persisted record.
  Client performs independent GET and checks exact response and version increment. A raced readback is unconfirmed.

## UI integration

Existing ContentItemModal has a **Căn cứ & quyết định nội bộ** tab. Unsaved items cannot store evidence.
Panel reuses `.ds`, planner module CSS, Lucide and apiFetch. Small content-evidence module holds API/types,
wording and panel. Wording is **[ĐỀ XUẤT — chờ BA duyệt]**. No new dependency/planner/stack.
Form shows stored version/time, pending review, source provenance/period/UTC watermark, status, count unit,
coverage and cap metadata. Blank values stay unknown; partial/stale notices do not become zero/pass.
Users inspect scoped fields and explicitly check confirmation before a separate evidence save/readback.
Loading/empty/denied/error/invalid/saving/conflict/unconfirmed/saved states are distinct.
Conflict/unconfirmed require reload before another write. Scope-keyed remount and effect cleanup abort both
reads and writes/readback on item/workspace change; late responses cannot populate a new scope.
An abort cannot undo a server write already committed: revisit and read back before retrying.

## Migration / main preconditions

`backend/migrations/010_content_evidence_review.py` prints PostgreSQL DDL and indexes with no connection by default.
`run_migration(connection)` creates this table only, idempotently. Existing route/model imports register it before
`Base.metadata.create_all` in app startup, so normal deployment startup also creates it. No ALTER/backfill required.
Requires existing `cp_items`, `workspaces`, `users`, DDL privilege, compatible SQLAlchemy JSON and unchanged base schema.
Registration is confirmed in `app/main.py`: planner route/model imports precede `_init_db_with_retry()`.
Startup can continue after DB initialization times out; a healthy process alone does not prove schema creation.
Migration 010 is not an automatic numbered-migration runner: executing the file prints DDL only.
Use successful normal startup or main's reviewed `run_migration(connection)` against the verified target,
then confirm the table, foreign keys and workspace index. `checkfirst` does not repair an existing malformed table.
This is a file/fixture-tested migration, **not executed against deployment DB**. Main must verify target DB,
back up under existing operations procedure, review generated DDL, deploy code and confirm table/index + authenticated readback.
Rollback: previous app ignores the independent table; retain records/table for recovery. Do not drop evidence automatically.
Pilot write/retention policy and durable private-reference mapping remain main/evidence-owner responsibilities.
No automatic retention worker or bulk importer is introduced.

## Prepared main-only pilot workflow (not executed)

First inspect existing plans/items in **workspace 2** through the current authenticated client; reuse any matching pilot.
Do not attach docs to arbitrary existing items. Main selects exact plan/item IDs after review, records them and reads them back.
The following command shapes use main's existing approved auth configuration; no live credentials are created/read here:

```bash
# MAIN sets GENSEO_URL and MAIN_CURL_AUTH_CONFIG using its existing authorized session.
# plan.json: {"name":"CDP SEO GEO M1 pilot","month":"2026-12","status":"draft","target_posts":3}
curl --fail-with-body --config "$MAIN_CURL_AUTH_CONFIG" -H 'Content-Type: application/json' \
  --data-binary @plan.json "$GENSEO_URL/api/v1/content-planner/plans?workspace_id=2"
# After recording PLAN_ID from response and confirming its workspace:
curl --fail-with-body --config "$MAIN_CURL_AUTH_CONFIG" \
  "$GENSEO_URL/api/v1/content-planner/plans/$PLAN_ID"
# For each reviewed item-N.json: plan_id must be exact PLAN_ID; status stays idea.
curl --fail-with-body --config "$MAIN_CURL_AUTH_CONFIG" -H 'Content-Type: application/json' \
  --data-binary @item-N.json "$GENSEO_URL/api/v1/content-planner/items?workspace_id=2"
# Read the exact returned ITEM_ID before adding evidence:
curl --fail-with-body --config "$MAIN_CURL_AUTH_CONFIG" \
  "$GENSEO_URL/api/v1/content-planner/items/$ITEM_ID?workspace_id=2"
curl --fail-with-body --config "$MAIN_CURL_AUTH_CONFIG" \
  "$GENSEO_URL/api/v1/content-planner/items/$ITEM_ID/evidence-review?workspace_id=2"
# evidence-N.json uses the actual GET version, never blindly reset to zero.
curl --fail-with-body --config "$MAIN_CURL_AUTH_CONFIG" -X PUT -H 'Content-Type: application/json' \
  --data-binary @evidence-N.json "$GENSEO_URL/api/v1/content-planner/items/$ITEM_ID/evidence-review?workspace_id=2"
curl --fail-with-body --config "$MAIN_CURL_AUTH_CONFIG" \
  "$GENSEO_URL/api/v1/content-planner/items/$ITEM_ID/evidence-review?workspace_id=2"
```

Public item payload summary: `{plan_id: EXACT_ID, title: TITLE_BELOW, status: "idea", content_type: "blog_post"}`.
Leave notes/brief empty; **do not import brief docs automatically**. Review and manual brief creation are separate existing workflow.
Internal evidence payload starts from the example, without counts; owner/effort remain null until assigned.

| Pilot title | Decision / confidence | Rationale / priority summary | Opaque corpus ref and own-site link |
|---|---|---|---|
| Trỏ tên miền về hosting | update / observed | Existing same-intent article observed; validate current DNS/email behavior and broader KB before scope closes | `M1-01-DNS-POINTING`, https://www.matbao.net/tin-tuc/huong-dan-tro-ten-mien-ve-hosting-don-gian-nhat-2672 |
| Tên miền không truy cập được | create_candidate / hypothesis | Candidate only; corpus gap unconfirmed. Useful triage requires technical sources and testing | `M1-02-DOMAIN-TRIAGE`, no verified target URL |
| Email hết hạn tên miền thật hay giả | consolidate_candidate / needs_review | Related sources have different intent; security/editor must choose target, no merge/delete authorized | `M1-03-EXPIRY-EMAIL-AUTHENTICITY`, https://wiki.matbao.net/kb/canh-bao-email-gia-mao-nguoi-dung/ |

Add corpus source as `kind: corpus_audit, status: partial, completeness: partial`, period/watermark/count NULL.
Optional GEO source ref `58370511-5f7f-4daf-a893-a138632fa11e` has unknown freshness; it does not prove demand for a pilot.
M0 issues undated, pages partial, queries/performance blocked (`reason: budget_exceeded`); do not backfill dates/counts from assumptions.
These commands/payload summaries are preparation for main, not claims that plan/items/briefs now exist.

## Finalization verification — 2026-12-10

Run from `backend` (fixture-only SQLite and a non-deployed test signing value):

```bash
DATABASE_URL=sqlite:////tmp/genseo-m2-finalize-harness.db JWT_SECRET_KEY=m2-local-fixture-only-not-a-deployed-secret-0123456789 PYTHONPATH=. /usr/bin/python3 -m pytest -q tests/test_content_evidence_review.py
```

Result: **31 passed**, 6 existing Pydantic deprecation warnings. Earlier collection attempts failed because
the alternate virtualenv lacked `bs4`, then because system Python needed an explicit fixture JWT setting;
neither was a product failure. No live credentials were read.

Run from `frontend`:

```bash
node --test tests/content-evidence-api.test.mjs tests/content-evidence-panel.test.mjs
npx eslint src/components/content-evidence/api.ts src/components/content-evidence/EvidencePanel.tsx src/components/content-evidence/wording.ts
npx tsc --noEmit --incremental false
```

Results: **8 passed**, scoped lint **exit 0**, TypeScript **exit 0**.
Including `src/app/content-planner/components/ContentItemModal.tsx` in lint returns 6 errors and 2 warnings;
the same diagnostics are present in the HEAD version, verified with ESLint stdin. No unrelated lint fixes applied.
`git diff --check` flags CRLF on the five added/changed modal lines; the existing modal uses CRLF.
Migration 010 DDL print also exited 0 using the fixture SQLite URL; PostgreSQL execution remains untested.
Panel tests use static rendering with mocked hooks, not browser interaction/E2E.
No commit, deploy, provider request, pilot import or live schema/data write was performed.
