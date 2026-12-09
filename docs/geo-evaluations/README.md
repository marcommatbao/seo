# GEO evaluation reports

Named immutable reports group existing scan batches without calling providers.
UI: GEO Monitor → Báo cáo đánh giá. Supports history, JSON preview/import,
eligible native snapshot selection, workspace/platform filtering, per-question
evidence, and conservative same-cohort report comparison. Partial dimensions
keep null; each metric displays its own measured denominator and unknown count.

Imported JSON is explicitly `imported_scan_response`, not newly measured or
DB-native provenance. Native snapshots are eligible only with complete rows;
incomplete native data requires original response JSON. All report operations
check access to every included workspace and require a single owning account.
Source fingerprints prevent duplicate imports. Save performs readback.

Tables register through the existing visibility router before startup create_all.
No provider calls, scan changes or job dispatch are introduced. Rollback UI/API
code without dropping additive geo_evaluations/geo_evaluation_batches tables.

Validation 2026-12-09: 43 focused backend regressions passed, 5 Node helper/API
tests passed, targeted ESLint and git diff --check passed. Full visual browser
checks and full release-checkout typecheck remain unverified. Existing frontend
build is checked by Vibe Host deployment before promotion.

Historical import prepared from four original response files (50 questions,
100 observations) using app.geo_evaluations.prepare_import. Main performs
preview → create → readback in the existing live backend, never a paid rescan.
