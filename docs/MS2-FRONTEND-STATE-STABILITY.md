# MS2 — Frontend state stability

## Main resume verification — 2026-12-07

Worker `b1zy90ci0` had no completion record when the previous session ended;
its saved files and earlier logs were not treated as successful completion.
Main reran the scoped TypeScript compiler and the 14 named frontend test modules:
**136 passed, 0 failed, 0 skipped**, report `/tmp/ms2-resumed-main.tap`.
Full frontend TypeScript and `git -c core.whitespace=cr-at-eol diff --check`
passed. These remain offline helper/hook tests, not browser or deployed API E2E.

Local implementation on HEAD `13f89d29eb8ac4e6437224c2a5a724122d0a46ba`, 2026-12-04. Frontend only; not a release/runtime approval. Source CLAUDE and `PLAN-MODULE-STABILITY.md` read. Existing backend/startup/acceptance/docs changes and concurrent MS1 work preserved. No network, installs, live API/provider/AI/CMS/DB, env secrets, server, agents, git writes or deployment performed.

## Changes and confirmed contracts

- `frontend/src/lib/moduleRequests.ts`: independent abort + generation channels; controlled HTTP/decode/business/network errors; no response-body reflection or retries. Real fetch receives AbortSignal.
- `frontend/src/app/gsc-command/page.tsx`: decay tab keyed by workspace/site; per-entity pending lock. Detect requires `success: true`; resolve requires matching `id`, `status: resolved`, `action`, and no business failure. The actual route returns this object (not null); missing record returns HTTP 200 `{error: ...}` and is rejected. Success triggers the existing unresolved-list GET; no optimistic removal. Failed mutation retains rows. Failed readback retains existing rows with an alert. Resolve means local record resolution, not a Google fix. No mutation automatically retried.
- `frontend/src/app/article-manager/useArticleManager.ts`: list/count independent channels, workspace + full filter key, layout-bound current identity and cleanup; stale success/error/finally ignored even when fetch ignores abort. Data cleared on next query and failure. Stable callbacks/effect dependencies preserved. Existing hook has no server pagination input: API asks for 100 items; pagination is local ArticleTable state, so no invented page API was added.
- `frontend/src/app/article-manager/page.tsx`: no workspace-1 fallback; initial selection comes from confirmed workspace list. Table/upload modal keyed by workspace. Error has alert role; totals toolbar hidden while loading/error rather than presenting unknown totals as confirmed zero.
- `frontend/src/app/article-manager/components/ArticleTable.tsx`: old workspace instance cannot refresh or show mutation toasts after unmount; delayed refresh callbacks are guarded. Static mutation/read errors replace raw `res.text()` and server detail reflection. No automatic deletion/retry added.
- `frontend/src/app/index-manager/page.tsx`: workspace-keyed component isolates dashboard/history/URL/poll/mutation state. Independent dashboard (status + history), URL, poll, and scan-start channels; URL identity includes workspace/tab/filter/search and generation covers pagination requests. Cleanup aborts old channels; polling cannot cancel dashboard/URL requests. Poll callback reads current refresh callback, avoiding stale filters. Dashboard/URL data clear during loading/failure; explicit loading and alerts; unknown scan progress is nullable and displays “—”. Missing workspace blocks scan/check/acceleration initiation. Existing global service-account operation permission remains unchanged.

No chart redesign, API/business-rule change or new module introduced. Existing helper `DashboardRequest` was inspected; it does not expose mutation/schema validation or independently consumable identity, so a small pure channel was added without changing its consumers.

## Offline validation

- `frontend/tests/ms2-frontend-state.test.cjs`: 20 executable tests. Uses compiled production request helpers and a small hook runner executing the actual Article hook (no new framework). Covers delayed A after B 403/500/malformed, search/status changes, unmount, no missing-workspace request, abort ignored, independent channels, current-page validation, controlled parse/network errors, exact resolve contract/business failure and detect rejection. Source assertions are supplemental only.
- Scoped helper compilation: `frontend/node_modules/.bin/tsc -p /tmp/ms2-test-config.json`, exit 0. Compiles actual backlink-catalog dependencies, store, apiFetch, existing stability helper and new moduleRequests to `/tmp/ms2-frontend-build`. Initial temporary config missed ES2022/node types; corrected without dependency installation.
- Regression command (run from frontend): `NODE_PATH="$PWD/node_modules" BACKLINK_TEST_BUILD=/tmp/ms2-frontend-build node --test tests/backlink-{actions,brand-profile,catalog,evidence,evidence-report,evidence-workspaces,fetch-jobs,runtime,schedules}.test.cjs tests/frontend-stability.test.cjs tests/workspace-inactive-visibility.test.cjs tests/workspace-publishing.test.cjs tests/google-settings-workspaces.test.cjs tests/ms2-frontend-state.test.cjs`. Result recorded below.
- Full TypeScript: `cd frontend && ./node_modules/.bin/tsc --noEmit --incremental false`. Final result recorded below. Earlier iterations caught misplaced nested-component guards and a retry payload binding; corrected before final verification.
- ESLint run using `--stdin --stdin-filename <actual path> --format json` on HEAD content and working content, preserving identical filenames/configuration. No blanket disable or config edit. Whole-file lint remains failing; this is explicitly not a clean-lint claim.

| Actual frontend path | HEAD errors/warnings | Working errors/warnings |
|---|---:|---:|
| src/app/gsc-command/page.tsx | 49 / 10 | 49 / 10 |
| src/app/index-manager/page.tsx | 3 / 6 | 2 / 0 |
| src/app/article-manager/page.tsx | 3 / 2 | 3 / 1 |
| src/app/article-manager/useArticleManager.ts | 3 / 0 | 2 / 0 |
| src/app/article-manager/components/ArticleTable.tsx | 11 / 3 | 3 / 2 |
| src/lib/moduleRequests.ts (new) | — | 0 / 0 |

Remaining Index errors are synchronous state reset at dashboard/URL request initiation in effects (`react-hooks/set-state-in-effect`), replacing earlier forward-reference/memoization errors; not claimed to be identical baseline diagnostics. Article hook retains the same rule at effect-based load/reset. Broader GSC/ArticleTable errors remain outside this bounded slice. Lint detail: `/tmp/ms2-lint-final.json`; test logs: `/tmp/ms2-tests-final.txt`; full typecheck: `/tmp/ms2-tsc-final.txt` (ephemeral local artifacts).

`git -c core.whitespace=cr-at-eol diff --check` passes; ArticleTable already uses CRLF and those endings are preserved. Plain diff --check reports CR on added CRLF lines; no repository config changed.

## Limits / handoff

Browser rendering/accessibility/responsive behavior unverified; no server started. The hook runner is not React DOM/StrictMode/browser acceptance. Index UI wiring and mutation readback are not browser-tested. Production/helper tests cannot prove live auth, GSC permission, provider/CMS behavior, or persistence. No full MS2/MS3 external acceptance or deployment claim. Unknown mutation outcomes require manual readback; no automatic mutation retry. Main owns independent validation and later publication/integration.
