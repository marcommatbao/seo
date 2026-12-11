# Planner quality check and scheduling reason fix

Base: `929c0c4`; working tree was clean before this patch. No commit, push or deploy performed.

## Confirmed source bug

At the base revision, `backend/app/api/routes/content_planner.py:1143` reads
`brief.content_html`. The actual `ContentBrief` model has no such attribute.
An existing brief therefore triggers an AttributeError/HTTP 500. The fallback
also measured planner notes/title rather than the linked article, and the
comparison loop repeated the nonexistent brief attribute access.

The quality endpoint now measures only `Article.content_html`. It checks the
item's workspace, the plan's workspace (when present), the Article workspace,
both link directions, competing reverse links and other items sharing the
Article. Inconsistent links return 409 `ARTICLE_LINK_CONFLICT`. No linked or
available Article returns 409 `ARTICLE_DRAFT_REQUIRED` unless another reverse
link conflicts. Empty or fewer than 50 visible characters returns 422
`ARTICLE_CONTENT_TOO_SHORT`; notes/title/brief never substitute for article text.
Script/style content is excluded and HTML entities are decoded.

Comparison uses at most 50 published Article rows in the same workspace,
ordered by Article ID, excluding the source Article. Bodies without five words
are excluded from the comparison set. This is bounded internal similarity,
not internet plagiarism detection. An empty usable corpus yields null, not 0.
AI/human scores remain null and verdict is `unavailable`. The existing
`run_full_quality_check(..., use_gptzero=False)` implementation runs local
readability/Jaccard checks only and does not invoke either detector/provider.

The response preserves `plagiarism_score` as a compatibility field and exposes
`internal_similarity` as the same nullable value. It also returns source Article
ID, SHA-256 of the exact HTML body, UTC `checked_at`, readability and measurement
provenance. The modal reads the API field `plagiarism_score` with a numeric guard,
shows unavailable values honestly and maps known errors to safe instructions.
It retains the existing **Mở bản nháp** action for an already linked draft;
quality checking itself never generates an Article.

The current CPItem mapping has **no persisted quality score/hash/provenance
columns**. This patch adds no schema or migration: measurements/hash/provenance
are response data, and a generic `quality_checked` activity is persisted. Optional
mapped legacy quality columns receive null only if nullable; unavailable values
are not written into NOT NULL columns. Article content, images, score columns,
CMS state, publication flags and readiness holds are unchanged.

## Scheduling capability contract

The supplied main reproduction confirmed GET capability previously returned
409 with `detail: "workspace_publication_held"`. This patch preserves HTTP 409
and returns a safe structured detail:

```json
{"detail":{"ready":false,"code":"WORKSPACE_PUBLICATION_HELD","message":"Workspace chưa được cho phép xuất bản"}}
```

Authorization and active-workspace checks still run before this response. A held
workspace returns before worker inspection. An allowed workspace still uses the
existing worker capability check (`PUBLISH_WORKER_UNAVAILABLE` / `PUBLISH_WORKER_READY`).
The frontend accepts both the old detail string and the new object, gives an
administrator prerequisite for publication hold, and a separate worker message.
Unknown capability remains disabled and distinct from uncertain schedule-submit
confirmation (`scheduleUnknown`). No scheduling/publishing gate was removed.
Other legacy scheduling routes exist; their live operational state was not
verified by this patch. No scheduling or publish POST was executed against a
live system. No workers were started.

## Offline verification

From repository root:

```bash
DATABASE_URL=sqlite:// JWT_SECRET_KEY=offline-fixture-key-at-least-32-characters PYTHONPATH=backend QUALITY_RESPONSE_FIXTURE=/tmp/planner-quality-response.json pytest -q backend/tests/test_planner_quality_scheduling_fix.py backend/tests/test_editor_backend_honesty.py --tb=short
QUALITY_RESPONSE_FIXTURE=/tmp/planner-quality-response.json node --test frontend/tests/planner-quality-scheduling-fix.test.cjs
```

Backend: 36 passed. The new regression uses actual FastAPI routing, JWT auth,
SQLite tables, ContentBrief/CPItem/Article models and generic activity commit.
It covers workspace 401/403/404, plan/article/reverse/shared-link conflicts,
unlinked/missing and empty/short drafts, actual body instead of notes, bounded
published workspace corpus, empty corpus null, detector guards, and structured
capability hold versus missing worker. Network/provider calls are not needed.

Frontend: 3 passed. The test executes transpiled actual modal/page source with
controlled hooks and real React static rendering, stubbing unrelated children.
It consumes the exact exported SQLite endpoint response, invokes the actual
quality handler/capability effect, verifies null-safe output, sanitized errors,
legacy/new hold reasons and disabled scheduling. This is an isolated component
regression, not a browser E2E or a live operational verification.

Frontend TypeScript: `cd frontend && ./node_modules/.bin/tsc --noEmit --incremental false --pretty false` passed.
`git -c core.whitespace=cr-at-eol diff --check` passed; original LF/CRLF formats are preserved.

Main retains release and live reproduction verification. Recheck the actual
quality POST after applying the patch; inspect scheduling capability with GET
only and leave publishing permission/worker activation to the separate authorized
operational process. Reverting these four source files restores prior behavior;
there is no migration or content mutation to roll back.


## Main live verification — 2026-12-11

Revision62cd7c9 deployed successfully: backend cmxicsdez0feu0i5fexr463o0, frontend cmxicsnea0ffg0i5fhnbc0w2y. Main independent related backend87passed; exact SQLite response frontend fixture passed and full TypeScript passed. Actual quality POST item2 and item4 workspace2 returnedHTTP200, correct linkedArticle IDs, source local_deterministic, ai_score=null and similarity=null with no corpus. Capability GET returned409 structured WORKSPACE_PUBLICATION_HELD. No publication flags/worker activation/schedule/publish POST performed. Four live Article bodySHA256 unchanged, allstatusdraft scheduled_atnull. API quality check records generic activity only; does not approve content or prove factual/Internet plagiarism correctness. Browser response rendering is covered by component fixture; live button-click rendering was not separately repeated in this checkpoint.
