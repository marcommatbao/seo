# Frontend authoring workflow

Scope: frontend only, starting at HEAD 11ed69b. Concurrent backend edits were not modified. No commit, deployment, live AI/provider calls or production writes.

- Planner modal uses “Mở bản nháp” and includes the linked UUID in the content-engine URL.
- The active page reads the planner item first, validates workspace, then loads its linked article through the preview API. Failures block authoring; an empty existing draft retains its ID and planner relationship on save.
- Without an article, the page reads the stored brief. Manual outline schemas use the existing briefDocument helper. Opening the editor and its existing body-generation action are explicit user actions; hydration makes no POST. Regeneration requires confirmation, with no linked-item 404 fallback to standalone generation.
- Both brief-generation consumers use buffered SSE parsing, including final frames at EOF, explicit terminal validation, duplicate-request locks, unmount abort, 120-second deadline and 60-second idle bounds. The timeout message says server processing may continue; it makes no billing-cancellation claim.

Validation: selected frontend regression suite 76/76 passed (7 new workflow tests plus 69 existing tests). Full frontend TypeScript check passed with no errors. Tests mock fetch/streams; no live AI or browser E2E was run.

Commands from frontend:

```sh
node --test tests/authoring-workflow.test.cjs tests/*.mjs tests/ms3-article-source-routing.test.cjs tests/workspace-publishing.test.cjs tests/workspace-inactive-visibility.test.cjs
npx tsc --noEmit --incremental false
```

Changed frontend files: content-engine/page.tsx, content-engine/components/BriefGenerator.tsx, content-planner/components/ContentItemModal.tsx, components/ContentPlanner/useBriefGenerator.ts, lib/authoringWorkflow.ts and tests/authoring-workflow.test.cjs.


## Main deployed verification

Backend 7bfce33 job cmxhbcnh2006d0i5fwyoszufs succeeded; frontend explicit workspace fix68fade7 job cmxhbjdex009r0i5fde9ynyo8 succeeded. Authenticated Chromium entered /content-engine?planner_item_id=1&workspace_id=2; loaded existing Article UUID d7da678d-53ef-4ae6-a0e5-ec341c3c226a and rendered saved HTML. Observed relevant requests GET only, no generation POST, no provider replay. Main fixed item/brief hydration URLs to actual /api/v1/content-planner paths and Article UUID type; full tsc passed. Core authoring backend test file15passed; related frontend tests passed including revisionguard caller tests. Actual paid regeneration latency not benchmarked. Existing editor score/sidebar heuristics (SERPaverage/AIscore/humanize claims) are not M3 factual validation and remain a separate quality gap; do not use them to invent statistics/customerstories.
