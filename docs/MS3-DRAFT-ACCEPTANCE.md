# MS3 — application draft acceptance

Main independent checks: `python3 -m pytest --confcutdir=acceptance_tests acceptance_tests/ms3_test_drafts.py -q` from backend:
**5 passed in 5.40s**, five Pydantic schema_json warnings. Compile production save
helpers to `/tmp/ms3-draft-main-build`; `ms3-draft-save.test.cjs`: **11 passed**.
Full frontend TypeScript and CRLF-aware diff check passed. No browser/live CMS
or real database verification performed; authenticated browser MS3 remains pending.

Status: **private HTTP + pure editor-save helper PASS; authenticated browser acceptance PENDING**.
Baseline supplied: `b0a242d`, existing dirty startup/helper/acceptance/plan work preserved. No commit, deploy, server, provider, CMS or live database operations.

## Scope and isolation

This verifies **application database drafts**, not drafts in WordPress, Headless CMS (matbao.in), or matbao.net News. Those external destinations and their credential warnings remain outside this test. Publishing/upload/generation routes are never mounted or called. No publication flag or credential policy is bypassed.

Run the single explicit module with the existing `acceptance_tests` private harness. `--confcutdir` excludes parent test fixtures. It supplies a temporary SQLite file, blocks socket connect/DNS, substitutes the database package and forbids settings reads. The MS3 fixture loads real Article/Planner models, request schemas and the actual save/get/content handler bodies via AST, removing decorators to avoid importing the application startup/audit runtime. These handlers execute their real SQLAlchemy persistence and the actual TipTap converter; there is no alternate test implementation of draft persistence. No `app.main` import occurs. The viewer middleware function body is extracted without executing startup; authentication claims are synthetic, while its current-role lookup uses the private users table. JWT verification, OTP/login and complete application middleware integration are **not** verified.

`CLAUDE.md` was absent at repository root; filename search found no repository CLAUDE file. MS3 requirements were read from `docs/PLAN-MODULE-STABILITY.md` (left untouched).

## Executed cases

| ID | Actual assertion | Result |
|---|---|---|
| MS3-30 | POST create, GET with a fresh HTTP client, exact Vietnamese HTML/data URI, metadata/schema and featured-image list; partial POST update preserves omitted original fields | PASS |
| MS3-31 | Real PATCH then GET in exact workspace; edited HTML retains inline image and original metadata; other-workspace PATCH returns 404; real JSON-to-HTML converter retains inline image | PASS |
| MS3-32 | Foreign-account GET/POST/PATCH denied 404; same-account user assigned another workspace denied 403; stored original remains unchanged | PASS |
| MS3-33 | Real viewer middleware rejects POST/PATCH 403 using current DB viewer role despite synthetic admin claim; unauthenticated GET/POST/PATCH return 401 | PASS |
| MS3-34 | Actual save queue serializes writes and refuses saved acknowledgment for an older snapshot after further typing | PASS |
| MS3-35 | Late workspace A completion cannot acknowledge saved after switching to independent B; queued A writes never dispatch after disposal; cleanup/reactivation invalidates earlier responses | PASS |
| MS3-36 | Actual HTTP-save helper rejects 401/403/500, malformed JSON, missing success contract, network failure and simulated timeout; no saved acknowledgment; caller input fixture unchanged | PASS |
| MS3-37 | Explicit success contract accepted with editor HTML snapshot supplied | PASS |
| MS3-38 | Injected real SQL UPDATE failure returns HTTP 500; subsequent GET returns original HTML | PASS |

Article has status draft/scheduled/publishing/published/failed, with no approval field or version-history model. Approval invalidation is **not applicable** here; no workflow was invented. Original source state means the supplied original content, image list and metadata retained through edits of other fields; it does not mean an immutable revision archive.

## Confirmed bugs and focused fixes

- `save-draft` overwrote omitted content/SEO/image metadata with request defaults on existing rows, including featured-image-only saves. Update only explicitly supplied fields; explicit empty values still work.
- Full Article serialization omitted `images_json`; editor also read it at the wrong response nesting. Return it and read `article.images_json`.
- Editor accepted malformed JSON as a successful save. Require explicit `success: true`, fail on HTTP/decode/network errors, and bound draft requests to 30 seconds.
- Overlapping autosaves could finish out of typing order and show an obsolete saved marker. Serialize writes, invalidate acknowledgment on edits, retain one newly created article ID, and send exact editor HTML alongside JSON to preserve supported HTML attributes.
- Page header save bypassed editor autosave coordination. Register the editor save action for the header button.
- Workspace/article changes retained editor selection/content and accepted late preview/save/featured-image responses. Clear page draft selection on context change, gate/remount editor by workspace/source identity, and ignore obsolete responses. A newly assigned ID for the same unsaved editor does not remount it and discard typing. This implementation clears the previous editor on switch; it does not maintain a per-workspace unsaved draft cache.

## Reproduction commands and results

From repository root:

```bash
cd backend
pytest -q --confcutdir=acceptance_tests acceptance_tests/ms3_test_drafts.py
```

Result: **5 passed**, 5 pre-existing Pydantic warnings about `schema_json` shadowing BaseModel. Network blocked by private harness.

From repository root:

```bash
frontend/node_modules/.bin/tsc frontend/src/lib/draftSave.ts frontend/src/lib/moduleRequests.ts --target es2020 --module commonjs --lib es2020,dom --skipLibCheck --outDir /tmp/ms3-draft-build
BACKLINK_TEST_BUILD=/tmp/ms3-draft-build node --test frontend/tests/ms3-draft-save.test.cjs
cd frontend
node_modules/.bin/tsc --noEmit --incremental false
```

Helper compilation and tests: **11 passed**, zero failures. Full frontend TypeScript: **exit 0**.

## Pending browser acceptance and practical limits

These tests do not mount React or TipTap DOM, and do not prove the integrated editor reload/render/selection behavior in a browser. The input-retention assertion is a pure caller-state assertion, not a DOM assertion. Timeout uses an already-expired synthetic AbortSignal, not a 30-second wall-clock browser run. HTTP reload opens a fresh client against the same private database, not a browser reload or process restart.

Pending: authenticated browser save/reload/image rendering; typing during draft creation/manual save; same-key article changes; workspace A → B → A with delayed success/error; featured image failure; role/tenant/OTP matrix on the assembled application. Clean authenticated runtime/browser access is not available in this isolated task; prior reported Playwright/auth prerequisites remain for main runtime verification. Available headless tooling alone does not supply an authenticated running application. Do not report full MS3/browser acceptance as complete.

Queue ordering covers this mounted editor's acknowledged writes; it does not add server optimistic concurrency or solve simultaneous browser tabs. An HTTP timeout has an unknown server commit outcome; the UI reports failure/unconfirmed, and this change makes no exactly-once guarantee. Switching context clears unsaved editor selection; no browser prompt or durable recovery cache is introduced. CMS draft semantics, live images, external credential warnings and the other worker's ArticleManager platform-tab fix need their separate verification.
