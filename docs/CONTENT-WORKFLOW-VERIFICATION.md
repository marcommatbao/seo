# Content workflow verification — 2026-12-10

Backend investigation at HEAD `d91c2c6`. No frontend files edited by this task. Concurrent frontend changes belong to the other worker. No live provider requests, runtime queries, secret inspection, production writes, publish, commit, or deployment performed.

## Exact route and request for main verification

`backend/app/main.py` mounts `content.router` at `/api/v1/content` (line 1002), and `content_ai_routes.router` at `/api/content` (line 1066). Scoring is **POST `/api/v1/content/score?workspace_id=2`**. There is no score handler in `content_ai.router`; changing scoring to `/api/content/score` would be wrong. The Next.js catch-all delegates to `frontend/src/lib/backend-proxy.ts`; frontend runtime/proxy behavior has not been exercised here.

Authenticated request using the existing session forwarding or staff bearer token:

```http
POST /api/v1/content/score?workspace_id=2
Content-Type: application/json
Authorization: Bearer <existing staff session token>
```

```json
{
  "html": "<actual editor HTML, or saved docs/content-drafts/M3-01-DNS-POINTING.html>",
  "keyword": "DNS",
  "language": "vi",
  "site_url": null,
  "include_topic_coverage": true,
  "article_id": null,
  "title": "DNS: hướng dẫn trỏ tên miền về hosting",
  "meta_title": "DNS: hướng dẫn trỏ tên miền chính xác",
  "meta_description": "<actual editor description>"
}
```

Use the real saved article ID when verifying history persistence. A saved article must belong to the requested workspace. When metadata is omitted (`null`), the saved article supplies it; explicit editor strings, including empty strings, describe the current editor state.

No provider produces HTTP 200 with `success: true`, `total_score: null`, `grade: null`, a local heuristic score, unavailable benchmark provenance, and `SERP_PROVIDER_UNAVAILABLE`. Provider exceptions/timeouts produce `SERP_BENCHMARK_UNAVAILABLE`; failed individual scrapes remain unavailable measurements. These responses do not manufacture a SERP score or write a score-history entry. Unexpected scoring failures remain HTTP 500 with the safe `CONTENT_SCORING_FAILED` code and enum-only route log.

## Prioritized defects and verification matrix

| Priority | Finding | Result | Evidence / limitation |
|---|---|---|---|
| P0 | Actual user screenshot HTTP 500 | **Unverified root cause** | Saved HTML with unavailable provider did not reproduce a 500 before changes. No screenshot body, runtime traceback, or deployed response examined here. Do not claim this specific incident resolved until main verifies it. |
| P0 | Score ignores query workspace; superadmin NULL tenant can use platform context instead of article/workspace owner | **Fixed** | Resolve authorized article/workspace owner with `scan_account_id`; keep `tenant_scope` around awaited scorer. Real JWT superadmin/account NULL → workspace/account 1 HTTP tests. Workspace/article mismatch rejected. |
| P0 | Rescore provider call lacks workspace owner context | **Fixed** | Same scope resolution around scorer; actual rescore route and SQLite write exercised. |
| P1 | Editor title/meta-title extras discarded; unsaved draft metadata not scored | **Fixed** | Request schema accepts both nullable fields; editor values take precedence, saved metadata used when omitted. Actual editor payload shape exercised. |
| P1 | Localized editor language passed directly to provider | **Fixed for common aliases** | Vietnamese/English aliases normalized; HTTP test records actual `language_code=vi`. Other provider language support not certified. |
| P1 | Benchmark requested default DataForSEO depth 50; unbounded returned page text and no aggregate provider deadline | **Fixed** | Scoring requests depth 10 through shared adapter; at most 10 benchmark pages, 50,000 returned chars/page, 25s SERP deadline, 12s/page, 15s topic phase. Defaults for unrelated consumers unchanged. Word counts remain measured on full extracted page text. |
| P1 | Raw unexpected exception returned/logged by score and rescore | **Fixed at these handlers** | Safe codes and enum-only route logs, including history-save failures. Injected private text absent from response and route logs. Shared provider modules retain existing logging policies; this is not a global logging audit. |
| P1 | Standalone full article and combined writing pipeline use caller provider context | **Fixed** | Authorized workspace owner scoped during each SSE iteration and close. Missing workspace fails closed. Standalone completion and pipeline `article_ready` verified with provider stream mocked; images/upload explicitly disabled. |
| P2 | `None` arithmetic/comparison or SDK/schema serialization suspected | **Not reproduced** | Actual saved HTML scored through HTTP with measured and missing benchmark data; JSON null fields serialized successfully. No Gemini SDK call occurs in the scoring service. Gemini live generation/model compatibility remains unverified. |
| P2 | Save/reload, full browser rendering, proxy cookie forwarding, paid provider, image generation/upload, publication | **Not verified here** | Main owns full-stack browser and one bounded real benchmark check. Writing `article_ready` is an editor payload, not an automatic save or publication. No publication permission granted. |

Limits: timeouts bound cooperative async I/O; synchronous HTML parsing and full HTTP response download are not memory-capped by `max_content_chars`, which caps returned extracted text only. The existing snippet-based topic fallback retains its declared source; no new fabricated fallback was added. AIO detection still uses the provider's existing mechanism; depth 10 can observe fewer features than depth 50.

## Offline tests

`backend/tests/test_content_workflow_http.py` mounts the actual routers at their production prefixes in an isolated FastAPI app, with real auth dependencies, signed JWT/session claims, superadmin NULL account, real SQLite account/workspace/article metadata and history. Only provider transport/stream responses are mocked. Startup tasks and the entire production app are intentionally not booted. Existing service/auth/authoring regressions also run.

```bash
cd backend
JWT_SECRET_KEY=offline-test-secret-at-least-32-characters \
DATABASE_URL=sqlite:////tmp/benchmark-test-default.db \
python3 -m pytest -q \
  tests/test_content_workflow_http.py \
  tests/test_editor_backend_honesty.py \
  tests/test_authoring_flow_fix.py \
  tests/test_geo_scan_context.py \
  tests/test_serp_provider_chain.py --tb=short
```

Initial test attempts exposed missing test JWT environment and a missing required fixture `site_url`; both were corrected before the successful runs. These were fixture setup errors, not reproductions of the user incident.

Final result: **65 passed**, 12 existing schema/deprecation warnings, in 24.23 seconds. `python3 -m py_compile` for all changed backend modules and the new HTTP test passed. `git diff --check -- backend docs/CONTENT-WORKFLOW-VERIFICATION.md` passed.


## Main actual live failure and repair

Main reproduced HTTP500 detail no such group on actual image-bearing draft. Root cause in content_scoring image alt calculation: slicing re.Match via match[1:] raises IndexError no such group. Replaced with explicit group(1) extraction; added HTTPimagealt positive/missingalt regression. Afterbackendf6c1061, firstactualbody request422 due base64imageHTML>500000. Frontendae43f4f strips embeddedimagebytes only from scoringcopy, retains img/alt and savedbodyunchanged. Actual score returnedHTTP200~6seconds/provenancepartial5pages. Afterfrontenddeploy cmxhg0eqs02o10i5fchz3kj97 succeeded, authenticatedbrowser clickedactual Cậpnhậtbenchmark and displayed953averagewords/5pages withpartialwarning; no500/422. This is a measured returned subset, not allTop10 or rankingguarantee.

Mainverification46backendregressions passed,6ChromiumUItests passed,fulltscpassed. Threecolumnslive1920/1440/1366/375 fitviewport withqualityvisible; actualuserdraftbodySHA256unchanged,statusdraft. No draftoverwrite,publication,humanapproval or paidimage/bodygeneration inthisrepair. Existingopen/save linksverifiedearlier; full imageproviderquality/CMSworkflow remainsnotclaimed.
