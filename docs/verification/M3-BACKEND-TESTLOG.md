# M3 backend test log — 2026-12-10

Base HEAD: `7cb9978`. Scope: backend revision review only. Frontend files being
changed by the independent task were not edited by this implementation.

## Commands

Run from repository root with synthetic test-only configuration:

```bash
JWT_SECRET_KEY=isolated-test-key-not-a-live-secret-123456 \
DATABASE_URL=sqlite:///:memory: PYTHONPATH=backend \
pytest -q backend/tests/test_content_draft_review.py backend/tests/test_content_evidence_review.py

JWT_SECRET_KEY=isolated-test-key-not-a-live-secret-123456 \
DATABASE_URL=sqlite:///:memory: PYTHONPATH=backend \
python3 backend/migrations/011_content_draft_review.py

git diff --check -- backend/app/api/routes/content_planner.py backend/app/models/content_planner.py
```

The migration command printed additive PostgreSQL CREATE TABLE/INDEX DDL only;
no migration ran against a runtime database. The test migration calls operate on
per-test temporary SQLite fixtures, including fresh creation, repeated execution
and preservation of an existing review/Article/item.

## Coverage and results

- New HTTP/SQLite suite checks server actor, persisted readback and superseding
  decision history, ORM immutability and pending/valid/stale state.
- Title, HTML, meta title/description, schema, keyword, image alt and source-version
  edits invalidate approval; stale expected hash returns 409.
- Actual existing `/articles/save-draft` metadata update preserves title/content/
  image/link and makes GET review-state stale; its old review hash is rejected.
- Viewer/editor/external/null-admin ownership denied; internal superadmin allowed;
  missing authentication returns 401. Null/external workspace owner, wrong site,
  wrong Article/item, missing reverse link, empty content, duplicate Article and
  NULL item workspace are denied.
- Fake actor/AI-passed fields, invalid sources/dates, incomplete checklist and
  unverified selected public links are rejected. Missing evidence cannot approve.
- Review execution runs with socket connection attempts forbidden; Article remains
  draft with no schedule. Internal evidence canary is absent from review responses;
  no new Article/public/provider serialization is introduced.
- Existing M2 suite is included to catch regressions in evidence permissions,
  scope, persistence and sensitive-input handling.

**Final run: 72 passed, 7 warnings in 50.14s.** The warnings are existing
Pydantic configuration deprecations and the legacy SaveDraftRequest.schema_json
field-name warning. DDL printing and scoped `git diff --check` both exited 0.

## Limits

No full-app browser/MFA test, PostgreSQL concurrency test, live CMS/provider call,
real draft creation or deployment was performed. Local pilot site/ownership
validation does not verify remote CMS credentials. Human factual/technical/legal
checks are attestations; there is no automated truth or detector score.

## Exact files in this backend slice

- `backend/app/api/routes/content_planner.py`: review endpoints and pilot scope.
- `backend/app/models/content_planner.py`: additive audit model and ORM guards.
- `backend/app/schemas/draft_review.py`: strict human review/source/checklist input.
- `backend/app/services/draft_review.py`: revision hashing, readiness and serialization.
- `backend/migrations/011_content_draft_review.py`: additive offline DDL/migration helper.
- `backend/tests/test_content_draft_review.py`: isolated regression suite.
- `docs/M3-BACKEND-REVIEW.md`: API/frontend contract and main draft instructions.
- `docs/verification/M3-BACKEND-TESTLOG.md`: this verification record.

The independent frontend task advanced HEAD to `b02c873` during verification
(`fix(planner): expose unscheduled briefs and improve select contrast`). Its commit
contains frontend changes and its own verification document. This implementation
made no commit and left the backend slice uncommitted.

Workspace 1's unverified CMS is explicitly outside the enabled pilot and denied
even for superadmin. The confirmed workspace-2 pilot does not perform remote CMS
verification or grant permission to publish.
