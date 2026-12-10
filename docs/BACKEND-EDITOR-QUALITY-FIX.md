# Editor backend quality contract

Backend-only change; no body drafts, publishing, migrations, provider calls or deployment performed. Tests use fake provider responses and isolated SQLite.

## Image credentials

`POST /api/content/generate-section-image`, `/enhance-images`, `/generate-thumbnail` require a nonzero authorized `workspace_id` (400 when absent). Access is checked before resolving the existing workspace owner's account via `scan_account_id`; invalid/missing ownership fails closed. A superadmin also uses that workspace account, never an implicit platform context. Normal credential resolver policy still applies, including explicitly permitted internal-account fallback.

Section/enhance keep existing SSE events. Credentials are scoped around each actual async iterator step and its close, reset before yielding to the caller, including provider exceptions, cancellation, and concurrent requests. Thumbnail scopes prompt generation, image generation and persistence together. No raw environment key lookup added. Missing keys do not initialize the image SDK.

## POST /api/content/score and /rescore

Existing response fields remain; these are the exact changed/additional fields (JSON example when measurements are unavailable):

```json
{
  "success": true,
  "total_score": null,
  "grade": null,
  "score_kind": "local_heuristic_only",
  "local_heuristic_score": 42,
  "local_heuristic_max": 85,
  "body_h1": {"count": 0, "template_status": "unknown"},
  "serp_benchmark": {
    "avg_word_count": null,
    "your_word_count": 600,
    "provenance": {
      "status": "unavailable",
      "source": "serp_provider_chain+page_scrape",
      "successpages": 0,
      "fetched_at": "2026-12-10T00:00:00+00:00"
    },
    "serp_features": [],
    "top_results": [],
    "competitor_benchmark": [],
    "ai_overview_detected": null,
    "ai_overview_status": "Unavailable"
  }
}
```

Example local score is illustrative, not a fixed score. `local_heuristic_score` is the existing local rubric excluding SERP length, topic and semantic bonuses, out of 85. It is neither ranking probability nor an AI-origin judgment. `total_score` and `grade` are available only with a positive measured average; `score_kind` then becomes `serp_informed_heuristic`. Even this score is a heuristic, not measured ranking ability.

`provenance.status` is `observed` when every attempted URL has a successful measured count; `partial` when some succeed; `unavailable` when none succeed or provider fails/is absent/returns empty results. `successpages` is the denominator of the average. `fetched_at` is the UTC attempt timestamp, including unavailable attempts. Source identifies the provider-chain/page-scrape method, not a guessed winning vendor. Failed pages never contribute snippet estimates or default 1,500 words. A successful zero-word measurement stays `0`, counts in the denominator, and differs from `null`; an average of zero cannot be used as a ratio denominator, so total/grade remain null.

Each `top_results` and `competitor_benchmark` row includes:

```json
{
  "position": 1,
  "title": "Result title",
  "url": "https://example.com/page",
  "domain": "example.com",
  "snippet": "SERP description; never measured body text",
  "word_count": null,
  "estimated_word_count": null,
  "headings_count": null,
  "measurement_status": "unavailable"
}
```

For successful scrape, `word_count` and `headings_count` are numbers (including zero), `measurement_status` is `observed`. Competitor rows additionally have `content_type: null` and `headings_est: null` (no fabricated article classification/heading estimate). Legacy `estimated_word_count` remains null; consumers must use `word_count`.

Length breakdown has `score: null`, `status: "unavailable"` without a positive measured denominator. Topic/LSI objects have `status: "observed" | "unavailable"`; `score` and `score_pct` are nullable when there are no comparison signals or topic coverage is disabled. Their breakdown rows are also nullable. A genuinely measured zero coverage remains zero.

Authorized Article DB metadata supplies `meta_title` then `title`, with body H1 used only when article title metadata is not supplied. Empty meta_title falls back to Article.title. Meta description keeps the existing explicit-request override. Missing body H1 is annotated with unknown CMS template status and a conditional inspection suggestion; backend never inserts one or rewrites body. History receives only available benchmark totals; rescore nullable model columns reflect unavailable totals.

AI Overview fields are nullable/unavailable unless the provider explicitly supplies has_ai_overview; absence of provider data is never evidence of absence. Topic coverage source distinguishes scraped_pages, serp_snippets and scraped_pages+serp_snippets. LSI source is serp_titles+snippets; these heuristic signals do not masquerade as measured page word counts.

## Local quality checks

`POST /api/content/ai/quality-check-inline` and planner item quality check retain existing fields and add local metrics/provenance:

```json
{
  "ai_score": null,
  "human_score": null,
  "plagiarism_score": null,
  "verdict": "unavailable",
  "flagged_count": 0,
  "flagged_sentences": [],
  "error": null,
  "source": "local_deterministic",
  "readability": {},
  "provenance": {
    "ai_origin": {"status": "unavailable", "source": null},
    "readability": {"status": "unavailable", "source": "local_heuristic"},
    "similarity": {"status": "unavailable", "source": "local_shingle_jaccard", "comparison_count": 0}
  }
}
```

With enough text, readability contains existing word/sentence counts, average sentence length, complex-word/passive/transition percentages and heuristic readability_score; provenance becomes observed. With comparison items, similarity is the local shingle comparison percentage and provenance becomes observed. Zero measured similarity differs from no corpus (`null`). This is internal similarity, not internet plagiarism proof. No active quality check calls GPTZero, Originality, Copyleaks or Gemini. No AI/human percentage or per-sentence probability is asserted. The legacy service functions remain outside the active runner; fabricated 0.8 sentence probability was removed.

## Frontend integration required (no frontend edits by this backend worker)

- `content-engine/components/SEOSidebar.tsx`: nullable total/grade, average, breakdown and topic/LSI scores; show local rubric separately; read provenance and actual word_count; guard `.toLocaleString`, subtraction, sorting and progress geometry. Never coalesce unknown to zero or 1,500.
- `content-engine/components/QualityScoreWidget.tsx`: render local readability/similarity and unavailable AI origin, never convert null probabilities to 0%.
- `content-planner/components/ContentItemModal.tsx`: same nullable probability/similarity contract; guard `.toFixed` and comparisons. Planner backend audit text already avoids numeric AI formatting.
- Saved NLP/history renderers must accept nullable totals/grades/breakdown scores. Benchmark-unavailable checks are not appended as zero-valued history records.

## Backend compatibility and verification

`schemas/content.py` NLP models accept nullable scores and preserve provenance/local score fields. `content_engine.py` parsing preserves these fields and avoids `float(None)` and numeric logging of unknown totals. This is a compatibility adjustment only; generation/draft/publish behavior is unchanged.

Isolated validation command (dummy JWT value only; no real key):

```sh
JWT_SECRET_KEY=isolated-test-only-not-a-real-secret DATABASE_URL=sqlite:////tmp/editor-backend-honesty.db PYTHONPATH=backend python3 -m pytest -q backend/tests/test_editor_backend_honesty.py backend/tests/test_authoring_flow_fix.py backend/tests/test_tenant_credentials.py --disable-warnings
```


## Main live acceptance — 2026-12-10

Revision a7f1601 deployed: backend job cmxhcfzif00n40i5f8tdhhfhm and frontend cmxhcg5w100nn0i5f6mguitmq succeeded. Main verification74backendtests/30frontendtests passed; fullTypeScript passed. Authenticated Chromium confirmed savedbodyloads, no automaticSERPbenchmark call, unavailablebenchmarklabel, realArticlemetadata, removedhumanizechecklist and localqualitylimitations visible. PreviewAPI nowreturns meta_title/meta_description. Three draftbodySHA256 and metadata unchanged afterdeploy,statusdraft. Imageprovider calls mocked only: workspacekeyscope proven in tests, realmodel/quota/imageoutput unverified; no paidimagegeneration orCMSwrites.
