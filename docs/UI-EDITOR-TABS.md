# Editor workspace tabs

Frontend change from clean `2be475b`. No commits, push, deployment, live API/provider calls, secrets or real draft writes. User-edited drafts were not opened or overwritten.

## UX contract

- Horizontal tabs: **Soạn thảo** (default), **Kiểm tra bài**, **Benchmark SERP**. Only the selected workspace is shown; tools do not become a long page above the article.
- Actual TipTap stays mounted inside a `hidden` tabpanel. No tab-dependent key, content reset or save invocation. Existing autosave/manual save and registered save callback remain intact; typing still schedules existing autosave.
- Independent collapsible outline stays in editing view. Checks/benchmark use the full available workspace width with no right aside. Writing paper retains its existing 800px maximum within the expanded canvas.
- Checks use horizontal Metadata, Heading, Liên kết, Hình ảnh and Rà soát câu buttons. The old gauge and seven tiny icon tabs are removed. Schema editing, Copilot and internal-link suggestions are restored separately under the explicit “Công cụ bổ sung” section below these checks. Top Save/Publish and permissions are unchanged.
- One SEOSidebar owns benchmark state/cancellation. Its two panels remain mounted. Only explicit refresh calls scoring; tab changes do not. Source, measured pages, timestamp and partial/error/unknown states remain visible. Cached results can predate unsaved edits.
- Accessible tablist/tab/tabpanel relationships, roving tabIndex, Left/Right wrap, Home/End, visible focus and 44px targets. Group buttons expose pressed state and control a labelled section.

## Content and SEO limitations

No Flesch score, “Dễ đọc” classification, SEO grade or AI-origin inference. Local sentence observations count whitespace-separated units and sentences over 30 units **cần rà soát**; the threshold is a review hint, not Vietnamese readability validation.

Language comes from actual brief `language`, otherwise explicit `vi`, including the scoring payload. Real Article title/meta title/meta description are displayed and forwarded independently from body HTML. Missing metadata is labelled missing rather than replaced by brief/body guesses.

Word count target is advisory; density is descriptive without a mandatory good threshold. H1 depends on CMS template. Images and links have no required minimum. No invented customer experience/statistics. Offline checks cannot approve publication: published indexability, canonical, robots, performance, factual accuracy, originality and ranking remain unverified.

## Offline evidence

Actual React/TipTap fixture bundles ContentEditor and production components/CSS into Chromium. All requests are locally intercepted; no services/DB/provider/network. Existing typing autosave is intercepted, then zero writes occur from switching tabs/sections. One explicit refresh uses synthetic provenance; its result persists across switches.

Checks cover editor DOM identity, unsaved sentinel HTML, image, ProseMirror selection, editor scroll position, undo, registered save callback, keyboard, absent Flesch labels and absent right aside. All three views measure document width and actual visible toolbar/tab buttons at 375/768/1366/1440/1920.

Updated existing layout fixture retains whole-document width, every actual extracted toolbar button, synthetic top Save/Publish visibility, local table scrolling and paper width checks. It replaces the right column with the intended full-width panel. 26 viewport/nav/inset combinations include 768px. These are offline fixtures, not live authenticated results.

Commands from repository root:

```sh
mkdir -p /tmp/editor-tabs-save-build
./frontend/node_modules/.bin/tsc frontend/src/lib/draftSave.ts --outDir /tmp/editor-tabs-save-build --target ES2020 --module commonjs --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/editor-tabs-save-build \
PLAYWRIGHT_MODULE=/tmp/ads-notification-browser-tools/node_modules/playwright \
PLAYWRIGHT_CHROMIUM_EXECUTABLE=/home/coder/.cache/ms-playwright/chromium_headless_shell-1223/chrome-headless-shell-linux64/chrome-headless-shell \
node --test frontend/tests/editor-tabs.test.cjs frontend/tests/editor-quality.test.cjs frontend/tests/editor-layout.test.cjs frontend/tests/ms3-draft-save.test.cjs
cd frontend
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/app/content-engine/components/{ContentEditor,SEOSidebar,QualityScoreWidget,WorkspaceTabs}.tsx src/app/content-engine/components/editorQuality.ts
```

18/18 focused Node tests pass, no skips. Full frontend TypeScript passes. Lint is not clean: baseline ContentEditor 30 errors/5 warnings and SEOSidebar 27 errors/1 warning. Final lint retains ContentEditor's baseline and the existing sidebar synchronous-effect reset diagnostic; other changed TS/TSX files are clean. CRLF retained in originally CRLF files. Evidence: `/tmp/tabs-tests.log`, `/tmp/tabs-tsc.log`, `/tmp/tabs-lint.json`, `/tmp/tabs-lint-baseline.log`. Whitespace check: `git -c core.whitespace=cr-at-eol diff --check`.

## Main acceptance still required

- Deploy existing shared frontend through main's release process; worker did not deploy.
- Authenticated browser at all five widths with actual nav open/collapsed. Intercept every non-GET before entering an unsaved sentinel, including autosave. Never save/publish/generate/refresh benchmark against live services.
- Verify content/images/selection/undo/scroll, outline state, actual toolbar/top actions and document width. Confirm current draft identity and preserve the user's latest image edit. Leave without persisting the sentinel.
- Review the five-group presentation and the explicitly opened supplemental tools. Offline fixtures establish no live SEO/provider readiness.

## Supplemental tools followup

`SupplementalEditorTools.tsx` extracts Copilot, normalized anchor-range matching, internal-link suggestions/preview/insertion, and article schema generate/edit/validate/save plus workspace schema defaults from `/tmp/editor-sidebar-before-tabs.tsx` (3623790 backup). Existing API paths and backend permissions remain unchanged. No backend changes, live calls, generated schema/data, commits or deployment were performed.

Checks contains an initially closed “Công cụ bổ sung” section. Opening it mounts no tool until the user selects one. Leaving Checks unmounts this section and resets the explicit choice; returning cannot trigger schema reads. Copilot shares the existing benchmark score (unknown stays null), editor and keyword; internal links receives workspace/editor/keyword. Only selecting Schema for a persisted article ID reads its saved schema. Workspace settings are read only on explicit expansion; saving defaults is disabled until the read succeeds.

Paid Copilot/link analysis and schema generation require their existing buttons. Changing schema mode only changes local state, never generates. Schema validation/save and workspace default writes require explicit save buttons. No effects write or generate schema. Link insertion remains explicit and uses structured TipTap content rather than interpolated HTML. Advanced tools are labelled pending independent provider verification; no rich-result guarantee, Flesch, gauges, old score presentation or Humanize was restored.

Focused offline browser assertions cover closed/unmounted tools, no requests through workspace switching or opening the section, no Copilot/link auto-requests, one schema GET after explicit selection, no mode-change generation, and no remount/read on returning to Checks. All requests are intercepted. Existing editor identity, selection, images, undo, scroll, keyboard and viewport checks remain in place.

Followup validation: 7/7 tests pass (tabs, quality and layout), zero skips; supplemental component ESLint passes. Full frontend `tsc --noEmit --incremental false` and whitespace check pass. Evidence: `/tmp/supplemental-tests.log`, `/tmp/supplemental-tsc-final.log`.
