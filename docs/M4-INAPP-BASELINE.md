# M4a — In-app baseline persistence/readback

Status: `prepared`; M4 analytics/comparison remains incomplete. This slice attaches one immutable baseline to an existing CPItem and its verified, bidirectional Article link in internal workspace 2. It does not alter Article body, images, metadata, planner status, review decisions or publication permissions.

## API contract

Internal authenticated `admin`, `superadmin`, `editor`, with existing evidence-policy tenant/workspace access:

- `GET /api/v1/content-planner/items/{id}/measurement-baseline?workspace_id=2`
- `POST` to the same URL with `{ "report_id": "58370511-5f7f-4daf-a893-a138632fa11e", "canonical_candidate": "https://www.matbao.net/..." }`. Candidate is optional. Extra fields, paths, snapshot uploads and publication dates are rejected.

GET returns `internal_only`, workspace/item identity, current server-calculated Article body SHA-256, current revision hash, drift and `baseline` (null until saved). POST requires a nonempty unpublished draft and explicit existing report ID. One record per item is enforced by the primary key. A repeat with the same report/candidate returns the original baseline, even after revision drift; a different selection returns 409. No baseline update/delete endpoint or automatic revision append exists in this bounded slice. A future versioning contract must be approved separately.

Every request checks role, internal account/site, selected workspace access, CPItem, plan ownership, linked Article and reverse linkage. Revision calculation also checks selected CPEvidenceReview ownership. Report account and inclusion of workspace 2 are checked on create and read. **Selected-scope semantics:** reports may contain multiple sites; only workspace 2 batches are validated and selected, and each selected batch must have domain `matbao.net`. Workspace 1 batches and report-wide summary are never returned. A report lacking a valid selected cohort fails closed.

The baseline pins Article ID/update timestamp/body SHA, revision hash (`sha256-json-v1`, including selected evidence version), UTC creation time, selected report ID, per-batch fingerprints, prompt/platform/model/locale cohort and fingerprint, and per-platform positive/measured/unknown dimensions. Missing expected platform records count as unknown, never false. No snippets, response references, raw Article body, CDP raw rows/counts, filesystem artifacts or credentials are read into the baseline. Existing evidence metadata is copied only through a whitelist of source references, statuses, completeness and period/watermark fields; the evidence/review record is never changed or approved.

The canonical candidate must be an own-site HTTPS URL without credentials, query or fragment. It remains `unverified`; this is neither a canonical certification nor a publication assertion. The UI adds a small Measurement tab inside the existing ContentItemModal, requires an unchecked explicit confirmation, and verifies POST with a separate GET. Loading, denial, conflict, invalid and unconfirmed states block writes until reload; item/workspace changes abort requests. There is no auto-POST.

## Unknowns and interpretation

`status=prepared`. `publication_date`, `intervention_date`, `post_window`, `uplift`, `actual_period` and `source_updated_at` remain null; coverage remains `unknown`. Scan dates are preserved as report source dates. Offset-free source dates have ambiguous timezone; UTC baseline creation time does not refresh source data. Imported scan responses are labeled `user_import_unverified`; native batches are labeled `existing_database_snapshot`, without certifying provider provenance. Unknown models/locales remain null in the cohort. GEO counts are internal measurement dimensions, not an overall quality score or CDP metrics.

After Article content, publishable metadata or evidence version changes, GET reports `revision_changed` while returning the unchanged pinned baseline/hash. No new baseline is automatically created. The existing offline `m4_baseline.compare` remains unchanged and rejects comparisons in this first slice. No before/after, causal or uplift claim is made.

## DB registration and migration

`CPMeasurementBaseline` lives in `backend/app/models/content_planner.py` as `cp_measurement_baselines`. It references CPItem, Workspace, Article, GEOEvaluation and User. User and GEOEvaluation are explicitly imported for FK registration. Existing `app/main.py` imports content_planner before `Base.metadata.create_all`; no startup modification is needed. ORM update/delete hooks reject mutation; these are application guards, not database WORM privileges against direct SQL.

Additive migration `backend/migrations/012_content_measurement_baseline.py` follows 010/011: `run_migration(connection)` creates only this table with `checkfirst=True`; standalone invocation prints PostgreSQL DDL without connecting. No existing table is modified. Rollback of this code can leave the additive table intact; preserve baseline records rather than dropping data.

## Verification

Targeted tests use isolated temporary SQLite databases and dummy JWT only. The new backend fixture forbids outbound socket connections. Tests cover FastAPI real JWT roles, unauthenticated/tenant/workspace denial, source alignment, missing Article/report, wrong-domain report, duplicate cohort, strict request shape, selected multi-site scope, immutable repeat/readback, drift, migration idempotence and ORM mutation rejection. Frontend mock tests cover GET-only load, explicit POST + GET, scope validation, readback mismatch, abort and blocked error states. See execution results in the handoff; tests do not certify production data or browser rendering.

## needs_main_action

No production read/write, migration, baseline creation, commit, push, build deployment, provider query, paid call or CMS operation was performed. Main must verify the deployed revision, internal access, workspace 2 item 1/Article linkage and existing report `58370511-5f7f-4daf-a893-a138632fa11e`; apply the additive table through the normal deployment process, then explicitly create baseline for item 1 using that report and GET read it back. Check selected batch fingerprints, Article hash, status `prepared`, provenance, unknown periods, null intervention/post-window/uplift, and unchanged Article/review/publication state. Any conflicting existing baseline must be preserved and investigated. This document does not authorize additional production actions or mark M4 complete.

## Local execution results

- `DATABASE_URL=sqlite:////tmp/m4-unit-default.db JWT_SECRET_KEY=dummy-m4-test-secret-only-at-least-32 PYTHONPATH=backend pytest -q backend/tests/test_measurement_baseline.py backend/tests/test_content_draft_review.py backend/tests/test_content_evidence_review.py backend/tests/test_m4_baseline.py`: **106 passed**, 7 existing Pydantic/schema warnings.
- `node --test frontend/tests/measurement-baseline.test.mjs frontend/tests/draft-review.test.mjs frontend/tests/content-evidence-api.test.mjs frontend/tests/content-evidence-panel.test.mjs`: **21 passed**.
- From `frontend`: `./node_modules/.bin/tsc --noEmit --incremental false`: passed.
- Migration 012 DDL-only invocation: passed, all five FK targets present; SQLite migration is tested twice without loss of the existing baseline.
- `git -c core.whitespace=cr-at-eol diff --check`: passed. Existing modal CRLF is preserved (plain diff-check treats those existing line endings as whitespace).

Changed files (repo-relative):

- `backend/app/models/content_planner.py`
- `backend/app/api/routes/content_planner.py`
- `backend/app/services/measurement_baseline.py`
- `backend/migrations/012_content_measurement_baseline.py`
- `backend/tests/test_measurement_baseline.py`
- `frontend/src/app/content-planner/components/ContentItemModal.tsx`
- `frontend/src/components/measurement-baseline/api.ts`
- `frontend/src/components/measurement-baseline/MeasurementPanel.tsx`
- `frontend/tests/measurement-baseline.test.mjs`
- `docs/M4-INAPP-BASELINE.md`


## Main live acceptance — 2026-12-11

Revision d67d67c: backend deployment cmxibrzi20eyt0i5fws6waji8 and frontend cmxibs8940ez90i5f9goewkpk succeeded. Main independently ran106backend/21frontend tests and full TypeScript: passed. POST baseline item1/workspace2 with existing report58370511-5f7f-4daf-a893-a138632fa11e followed by exact GET equality passed; Article body hash matched live draft, selected cohort60observations/30questions in2batches, statusprepared, canonicalunverified, publication/intervention/postwindow/upliftnull. Authenticated Chromium selected plan1 then item1 Measurement: HTTP200, pinnedrevision and platformknown/unknown table rendered. Same-title item4 exists without Article linkage; it legitimately returns409, was not merged/deleted. Initial browser selection opened that item; baseline itself was not recreated. No provider refresh, paid GEO, publication or actual schedule. Full M4 comparison/impact remains incomplete.
