# M3 backend pilot: revision review contract

Scope: additive review of existing Article drafts, based on HEAD `7cb9978`.
This delivers the small backend review slice of M3, not all M3 acceptance.
No frontend changes, generation/provider/CDP requests, detector calls, CMS writes,
live data operations, commit, push or deployment are part of this work.

## API contract for the later M3 frontend

Existing prefix: `/api/v1/content-planner`.

| Request | Result |
|---|---|
| `GET /items/{id}/review-state?workspace_id=2` | Current server hash, current source version, latest review and append-only history |
| `POST /items/{id}/review?workspace_id=2` | Append a human decision for the expected current hash; return the same state contract |

Both endpoints are enabled only for confirmed pilot workspace 2 (.net);
workspace 1 (.in, unverified headless CMS) is denied, including for superadmin.
They require authenticated internal admin/superadmin, active internal
account and active internal workspace ownership (legacy NULL maps to internal
account 1), confirmed pilot site, aligned plan and an unambiguous two-way Article
link in that workspace. Explicit external account ownership remains denied.
Site verification uses the existing local CDP pilot site allowlist;
this does **not** assert that external CMS credentials/connectivity are verified.
No CMS validation or dispatch is performed.

POST example (substitute hash from GET after reading the actual Article):

```json
{
  "expected_hash": "<64 lowercase hexadecimal characters from current_hash>",
  "decision": "approved",
  "human_confirmed": true,
  "reason": "Reviewed the actual draft and its dated public sources",
  "checklist": {
    "factual_claims_checked": true,
    "public_sources_checked": true,
    "readability_checked": true,
    "duplication_cannibalization_checked": true,
    "injection_leak_checked": true,
    "unsupported_claims_removed": true,
    "technical_legal_checked": true
  },
  "public_sources": [
    {"url": "https://www.matbao.net/tin-tuc/example", "last_checked": "2026-12-10"}
  ]
}
```

`decision` is `needs_changes` or `approved`; reason, checklist, dated public
sources and explicit human confirmation are required for either. Approval requires
all checklist checks and verification of every public URL in the selected M2
evidence version. Technical/legal checks include verifying price/SLA/legal claims
with the responsible specialist; pending or unsupported claims must be removed or
returned as `needs_changes`. These are human attestations, not automated truth,
plagiarism, AI-origin or legal scores. Actor ID/time come from the server. Client
actor IDs, AI-passed assertions and unknown input fields are rejected.

Only explicit own-site HTTPS links without query/fragment/credentials/PII are
accepted. `wiki.matbao.net` is allowed for the `.net` workspace; `.in` links are
not accepted for `.net`. Last-checked cannot be in the future. The server does
not fetch these links or claim they were checked automatically.

Response fields:

- `current_hash`, `hash_algorithm: sha256-json-v1`, `current_source_version`.
- `review_status: none | stale | valid`. `valid` means the latest review matches
  the current revision; inspect its `decision` as well.
- `pilot_ready` is true only for the latest matching `approved` review. A later
  `needs_changes` decision supersedes earlier approval, even for the same hash.
- `grants_publish_permission` is always false; `internal_only` is true.
- `latest_review` and `history` contain decision, server actor/time, source
  version, hash, reason, checklist and explicit public source checks. Raw M2
  evidence, internal references/counts and CDP text are never included.

Hash inputs: Article ID, item/workspace IDs, title, content HTML, meta title and
description, primary/focus keywords, schema JSON/type/auto/mode, full images JSON
(including URLs and alt text), featured media ID, intent/audience/tone, plus the
server-selected M2 evidence version and payload. JSON objects are canonicalized;
array order and HTML text are retained. Internal evidence is used only locally
for hashing, never copied into Article, provider context or the review response.
No public serializers or existing provider integrations were extended.

A metadata/image/content or selected evidence edit changes the hash without any
mutation hook. Old reviews remain visible as stale. Restoring exactly the same
hashed content/source version yields the same hash. Legacy planner `approved`
or Article `scheduled` never grants M3 approval. Existing publication routes and
permission/hold behavior remain separate; this backend does not wire a new gate
into legacy publishing. The later pilot UI must require `pilot_ready` before
claiming editorial readiness and must never auto-schedule/publish.

Errors: unauthenticated 401; role/ownership/site denial 403/404; missing/empty
Article, missing/ambiguous/reversed/cross-workspace links or stale hash 409;
invalid input, incomplete approval checklist or missing selected source checks
422. Approval without a selected evidence record/public links is 409. On 409,
reload Article and state, repeat human review and submit the new hash. An unlinked
item deliberately returns 409; main must create the draft via the existing route.

## Storage and migration

`CPDraftReview` in `backend/app/models/content_planner.py` registers
`cp_draft_reviews` through the existing startup import before `create_all`.
No Article engine, enum or existing column is duplicated. HTTP provides no edit
or delete review route; ORM update/delete raises an error. Direct SQL performed
by a privileged DB operator is outside this application-level immutability guard.
Foreign keys retain audit linkage; deleting a reviewed Article/item may require
an explicit retention decision rather than silently cascading the review log.

`backend/migrations/011_content_draft_review.py` prints PostgreSQL DDL by default
without opening a connection. `run_migration(connection)` adds only the missing
table/index, idempotently. No live migration was run. Deployment owner should use
the existing migration/startup process; rollback disables these new endpoints
while retaining the additive audit table and data, without deleting volumes.

## needs_main_action: three manually written drafts

No live linkage was inspected or invented. CPItem IDs 1, 2 and 3 in workspace 2
remain main's handoff targets, not test fixtures or assumed existing Articles.

1. Review the manual briefs and pending evidence; verify own-site public sources,
   record actual check dates and resolve technical/legal claims with their owner.
2. Re-read each item. If `article_id` already exists, verify the two-way linkage
   and edit that Article; do not create a second one. On inconsistent linkage,
   stop and resolve it explicitly rather than guessing/reassigning IDs.
3. Create each missing draft with existing
   `POST /api/v1/articles/save-draft`, supplying `workspace_id: 2`, the actual
   `planner_item_id` (1/2/3), manually authored `title`, `content_html`, SEO meta
   and images if present. Retain returned `article_id`. The existing route sets
   the two-way planner link. For subsequent saves, send that `article_id`.
4. Reload via the existing Article detail/preview API and GET review-state;
   confirm correct item/site/content/meta/images. Keep all three pending:
   `review_status: none`, `pilot_ready: false`. Do not POST an approval during
   import, schedule or publish them.
5. A later authorized human reads the exact saved revision and records a real
   decision with its hash. A frontend can consume this contract in a separate
   M3 slice after its save queue/context isolation work is ready.

## Verification

See `docs/verification/M3-BACKEND-TESTLOG.md`. Tests use temporary SQLite files
and dependency overrides, not runtime databases or external services. Full-app
browser/MFA acceptance and PostgreSQL concurrency have not been run; this is not
closure of all M3/MS4 requirements.
