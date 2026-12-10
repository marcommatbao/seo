# Backlog scaling UI — verification

Base: `5720cdb`. Scope: frontend Calendar/List only. This change does not close M3.

## Implemented

- Existing polished cards retained. Calendar renders a sliced preview: desktop >=1200px 3 cards, tablet >=768px 2 cards (one grid row), mobile 1 card. `matchMedia` subscriptions update the slice. SSR/initial hydration renders zero preview cards, then reads viewport and stored preference, avoiding an oversized/collapsed-preview flash.
- Header counts every loaded unscheduled item after workspace, plan, status, content type and priority filters. Both `publish_date` and `deadline` must be absent. Counter shows `Đang hiển thị X/N bài`.
- `Cập nhật gần nhất` sorts by parsed `updated_at`, falling back to valid `created_at`; equal timestamps use ID deterministically. Unknown dates remain last in their original order. Priority does not affect ordering.
- Accessible collapse control uses `aria-expanded`/`aria-controls`; localStorage key includes workspace and plan. New scope defaults expanded. Storage failures preserve usable in-memory toggling. Collapse changes do not fetch data.
- View-all opens the existing List with an unscheduled scope chip and clear button, preserving upstream filters. TanStack handles existing search/sort/filter plus 10-row client pagination. Search/filter resets page; scope/workspace/plan changes remount list state. Direct brief/evidence buttons use the existing optional modal-tab callback; existing article links remain.
- Select-all selects the current page. Bulk payload derives only from selected visible page rows, not raw selection keys. Selection clears on page/search/filter/sort changes. Loaded-scope checking and request sequencing prevent stale workspace rows from appearing in this List/Calendar.
- Frontend content-type parameter corrected from `page_type` to the endpoint's existing `content_type`. No backend files or API contract changed.

## Data coverage limit

`backend/app/api/routes/content_planner.py:list_items` already paginates with `page`, `per_page`, `total`, `total_pages`. Existing UI requests 200 rows; this patch keeps that bound and does not fetch further pages. A response is complete only when numeric `total <= loaded items.length`. Otherwise Calendar/List explicitly explain that counts, search and pagination cover loaded rows (up to 200), and navigation says `Xem N bài đã tải` instead of falsely claiming `Xem tất cả N bài`. Filter further to obtain a complete loaded set. Exact global unscheduled counts above that bound require further pagination work.

## Checks performed

From `frontend/`:

```sh
npx tsc --noEmit
```

Passed, full project TypeScript.

```sh
./node_modules/.bin/tsc src/components/backlink-catalog/{evidence-contracts,evidence-api,evidence-wording,evidence-workspaces,evidence-report,brand-contracts,brand-state,brand-api,contracts,state,api,content-contracts,content-api,action-helpers,wording}.ts src/lib/{apiFetch,linkBuildingStability}.ts src/store/workspaceStore.ts --outDir /tmp/backlog-stability-build --module commonjs --target es2022 --strict --skipLibCheck
NODE_PATH="$PWD/node_modules" BACKLINK_TEST_BUILD=/tmp/backlog-stability-build node --test tests/frontend-stability.test.cjs tests/planner-discovery.test.mjs tests/content-evidence-panel.test.mjs
```

28 passed, 0 failed. Fixtures are in-memory test items only. Tests cover rendered 30-item slicing/counts, timezone ordering, unknown dates, collapse scope persistence/denied storage, simulated media subscriptions and SSR snapshot, actual TanStack pagination/search/page selection, List markup/direct-action labels, date exclusions and transfer/reset/bulk guard wiring. Page transitions and scope-reset wiring include source assertions; these are not browser E2E tests.

Initial attempt to run `frontend-stability.test.cjs` without its required `BACKLINK_TEST_BUILD` failed during harness startup; rerun above with compiled helpers passed.

Targeted ESLint against CalendarTab, ListView, page, backlog and useBacklogPreview: 18 errors, 16 warnings, same counts/rules per existing file as HEAD baseline compiled via `git show HEAD:<path> | eslint --stdin --stdin-filename <path>`. Both new helper/hook files have zero lint findings. Existing findings include `any`, hook dependencies/effect warnings and page `Date.now` purity. No claim that repository lint is clean.

`git -c core.whitespace=cr-at-eol diff --check` passed. Existing CRLF files retain CRLF; existing LF files retain LF.

## Handoff / progress

Implementation and offline checks complete. No commit, push, deploy, live service calls, DB writes, secrets or production fixtures. Browser validation remains with main: real three-item set plus explicitly intercepted 30-item fixture, responsive widths, keyboard interaction, storage reload/denial, filter transfer, search/page resets and workspace selection safety. No visual/browser claims made here.

Unrelated edits appeared concurrently in `docs/content-drafts/M3-01-DNS-POINTING.html`, `M3-02-DOMAIN-TRIAGE.html`, `M3-03-EXPIRY-EMAIL.html`; they were not edited or reverted by this task.


Main live 2026-12-10: frontend deployment cmxhaibnu018v0i5fi2drry13 succeeded. Authenticated Chromium confirms actual3items preview3 at1440px and1 at375px, collapse hidespreview, reopen works, Xem tất cả3bài switchesList with unscheduledfilter, preservesworkspace2 and displays3/3 page1/1. Synthetic30-item tests provide paginationcoverage, no30fake productionitemscreated. Main standalone planner-discovery tests16passed; workercombined28passed. No Article content/date mutation from UI test.
