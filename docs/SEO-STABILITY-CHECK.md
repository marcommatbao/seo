# Bounded SEO stability check — 2026-11-28

Scope: current GEO audit service/schema/route, landing readiness and existing frontend audit-readiness caller; latest AIO implementation log read. One confirmed integration defect repaired; no second defect established. No new feature or roadmap completion claim.

## Confirmed defect and repair

The backend now returns HTTP 200 typed partial/unavailable envelopes with null readiness_score and an error code. AnalysisTab only handled non-2xx failures and hid results carrying error, leaving these outcomes silent. Its score type also incorrectly required a number.

Updated the existing caller to type status/source/advice states and nullable score, display controlled failure notices, clear stale results at a new request, and render score/checklist only for available advice with non-null score. Content handoff requires available advice and nonempty actions. Unavailable never becomes zero; an actual advisory zero still renders. No layout, chart, dashboard or landing-check UI added. Partial deterministic evidence remains in the API; UI consumption remains pending.

Files changed in this pass:
- frontend/src/app/geo-monitor/page.tsx (only existing audit caller)
- frontend/tests/geo-audit-readiness.test.mjs (three regression cases rendering the extracted actual caller with controlled state; not browser/auth/network integration)
- docs/SEO-STABILITY-CHECK.md

## Contract and parser review

Inspected additive response fields, route serialization, bounded landing-node/depth handling, JSON-LD script/count limits and malformed JSON/recursion handling. No additional confirmed integration defect identified in this bounded review. Existing post-download 3 MiB check is not a streaming download cap.

Migrations 002/003 inspected read-only. 002 creates isolated budget tables; 003 adds nullable observation columns and does not alter existing-column nullability. Neither migrates GEO readiness scores; no schema change is needed for this caller repair. Existing target columns with incompatible definitions are not repaired by 003's skip-if-present logic: target schema/readback must be verified by the operator. No target DB was inspected and no migration applied.

## Actual validation

- Backend, sequential named suite: `python3 -m pytest tests/test_landing_readiness.py tests/test_geo_audit_evidence.py tests/test_aio_pilot.py tests/test_aio_pilot_budget.py tests/test_aio_integrity.py -q --junitxml=/tmp/seo-stability-final-worker.xml`: **90 passed**, one existing Pydantic Config deprecation warning.
- Frontend: `node --test tests/aio-observation.test.mjs tests/geo-audit-readiness.test.mjs`: **9 passed** (6 existing + 3 new). Cases cover partial/source failure, missing checklist on failed advice, valid zero and additive evidence. Initial test-file write used an incorrect relative path and failed; corrected before the successful nine-test run.
- Changed page and new test ESLint: exit 0, no diagnostics. This is not whole-product lint/security verification.
- `node node_modules/typescript/bin/tsc --noEmit --incremental false`: exit 0, no diagnostics.
- `git diff --check`: passed, including final documentation.

## Pending / not activated

Real JWT/API-key/authenticated deployed integration; migration 002/003 target review/application/readback; PostgreSQL concurrency; deployment identity and acceptance; whole-product lint, dependency and security gates remain pending. Budget execution is **NOT_ACTIVATED**; old legacy paid scans remain unprotected. No production-ready claim.

No workers, paid/live network, secrets/env inspection, main-app import, live DB, migration application, installation, build/dev server, commit, push or deployment. Prior AIO changes and presentation/index_manager work preserved.
