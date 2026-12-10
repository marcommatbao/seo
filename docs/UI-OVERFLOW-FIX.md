# Content Engine overflow fix — 2026-12-10

Base: clean HEAD `3623790`. No commit, push, deployment, credentials, live requests, provider calls or draft writes performed.

## Cause and scoped change

`AppShell.tsx:71` renders an auto-minimum-width flex `main` with a desktop left margin of 240px (68px collapsed). The reported 210px nav is also covered. The page's `.root` and nested `.editorContainer` did not bound intrinsic width. `.editorToolbar` used `flex-wrap: nowrap`; its groups, count and actions imposed a large intrinsic width alongside the fixed 320px outline and quality panels. Existing 1600/1199px viewport queries did not account for space consumed by navigation or a nested parent. Existing editor overflow clipping could then conceal content.

Only `ContentEngine.module.css` production code changes:

- `.root`: inline-size container, border-box, width/max-width 100%, min-width 0. Inline-size containment stops descendants contributing an oversized intrinsic width to the app main; no global shell change.
- `.editorContainer`, `.editorLayout`, `.editorHeader`, `.editorMain`, `.editorScroll`, `.editorPaper`, `.editorToolbar`, `.pageHeader`, `.briefSidebar`, `.briefSidebarContent`, `.qualityDisclosure`, `.seoSidebar` and immediate header children: constrain shrinkable widths.
- `.editorToolbar`, `.toolGroup`, `.wordCountBar`: wrap; fixed icon buttons retain their width. Save status wraps. `.editorHeader` and its action group wrap; handlers and labels are untouched.
- `.editorLayout` and `.editorMain`: remove clipping. `.editorContainer` grows vertically instead of trapping wrapped controls in a fixed height. `.editorPaper` stays at most 800px inside available width.
- Named container query at 1400px moves outline to a full-width top panel, retaining its close/toggle behavior. At 900px, editor and quality stack vertically. Quality disclosure remains accessible, open by existing state, with its summary available at every size.
- `.tiptapContent`: long text wraps, images/video fit, tables/table wrappers and preformatted code scroll locally. `.aiPreviewDiff` uses `repeat(2, minmax(0, 1fr))`.

No page-wide overflow hiding, zoom/scaling, font shrinking, quality removal, backend or scoring changes. CSS retains CRLF. `git -c core.whitespace=cr-at-eol diff --check` passes (plain diff-check treats preserved CRLF as whitespace).

## Offline evidence

`frontend/tests/editor-layout.test.cjs` renders the actual extracted EditorToolbar with React SSR and production page CSS in Chromium. Shell, top actions, outline, quality sidebar and hostile article content are synthetic fixtures; this is not a live authenticated page or a complete editor integration test. Browser network requests are blocked. Existing quality tests separately SSR the real SEO sidebar.

20 combinations pass: desktop widths 1366, 1440, 1920 × nav margins 68, 210, 240 × extra nested inset 0, 180; mobile width 375 × nav 0 × inset 0, 180. Assertions check document width, SEO right edge, every toolbar/top action button's horizontal visibility, local table scrolling, readable paper width and Save/Publish labels.

Same fixture with HEAD CSS reproduces the regression at 1920/nav210: document width 2177, SEO right 2153.33, buttons outside viewport. Patched CSS: document width 1920, SEO right 1896, buttons in viewport.

| Viewport | Nav | Document width | SEO right |
| --- | --- | --- | --- |
| 1920 | 240 | 1920 | 1896 |
| 1440 | 240 | 1440 | 1416 |
| 1366 | 240 | 1366 | 1342 |
| 375 | 0 | 375 | 351 |

Commands used from `frontend`:

```sh
PLAYWRIGHT_MODULE=/tmp/ads-notification-browser-tools/node_modules/playwright \
PLAYWRIGHT_CHROMIUM_EXECUTABLE=/home/coder/.cache/ms-playwright/chromium_headless_shell-1223/chrome-headless-shell-linux64/chrome-headless-shell \
LAYOUT_SCREENSHOT_DIR=/tmp \
node --test tests/editor-layout.test.cjs tests/editor-quality.test.cjs
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/app/content-engine/page.tsx src/app/content-engine/components/ContentEditor.tsx
```

Node: 6/6 pass, no skips. TypeScript: exit 0. Scoped ESLint: exit 1, existing 50 errors/11 warnings in the two unchanged TSX files. No clean lint claim. Test file updates only replace the old viewport-query assertion with the new container-query contract and add browser regression coverage. Playwright tooling is external; no dependency/lockfile changes. Set the two Playwright environment variables to local equivalents elsewhere; missing module explicitly skips browser coverage.

Evidence logs: `/tmp/seo-overflow-tests.log`, `/tmp/seo-overflow-baseline-tests.log`, `/tmp/seo-overflow-tsc.log`, `/tmp/seo-overflow-lint.log`. Fixture screenshots: `/tmp/editor-layout-{375,1366,1440,1920}.png`; desktop and mobile screenshots visually inspected, not production screenshots.

## Main release verification still required

After main releases, use the authenticated live browser with GET-only behavior; do not trigger save/publish, refresh scoring or providers. At 1920/1440/1366/375 and actual nav widths, measure `document.documentElement.scrollWidth <= document.documentElement.clientWidth`, SEO aside bounding right <= viewport, and every toolbar/Save/Publish button within the viewport horizontally (scroll vertically where needed). Check outline open/closed and quality reachable. Confirm tables/images/long content remain locally contained and controls have no ancestor clipping. Offline fixtures cannot establish the final live result.


## Main live verification

Frontend revision b3f683d deployment cmxhd51lb00xs0i5fsymztp4l succeeded. Authenticated Chromium device_scale_factor=1 at1920/1440/1366/768/375 measured documentWidth equal viewport at every width; no oversized elements beyond right edge. Quality heading right edge remains within viewport when disclosure open; at narrow widths quality stacks vertically. Actual1920 screenshot visually inspected; toolbar wraps and full quality column visible. Main reran offline Chromium fixture with external Playwright path: exit0; TypeScript exit0. No save/publish/generation/score requests were triggered. Existing draft changed since prior baseline (user activity possible); no draft writes or overwrites performed during layout fix.
