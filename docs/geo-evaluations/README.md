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

Live rollout 2026-12-09: revision `2ee4a52`; backend job
`cmxfxtbkh02dw0i5f28jmt4rb` and frontend job `cmxfxtskk02ec0i5fjududef5`
both succeeded. Historical report `58370511-5f7f-4daf-a893-a138632fa11e`
("AI Visibility — 50 câu — 09/12/2026") previewed, saved and exact readback
verified with four batches/100 observations, listed under workspaces 1 and 2.
Gemini mentions=6/50; AIO mentions measured=6/50 (44 unknown), citations
measured=1/50 (49 unknown), AIO presence=49/50. Page HTTP 200 and deployed
bundle contains report tab. Browser click-through remains unverified.
