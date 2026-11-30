# BL1 — workspace brand profile backend foundation

2026-11-30. Local backend slice only. No frontend/UI, provider/AI/network, real
DB/migration, install, secret/env reads, app.main import, campaign mutation,
server, commit/push or deploy. Staging migration/E2E remains blocked by previously
reported remote host access; no external access attempted in this slice.

Main independent verification after worker completion: read `brand_service.py`
and `brand_router.py`; from `backend/` ran `python3 -m pytest tests/test_backlink_brand_profiles.py tests/test_backlink_catalog.py tests/test_backlink_persistence.py -q --junitxml=/tmp/seo-bl-brand-main.xml`:
**225 passed in 21.96s**, exit 0. `git diff --check` passed. These remain isolated
HTTP/private SQLite checks, not PostgreSQL concurrency, real authentication,
staging migration, frontend or deployed end-to-end verification.

## Reuse audit and scope

Read CLAUDE.md, PLAN-BACKLINK-OPPORTUNITIES.md, BACKLINK-PERSISTENCE-LOG.md,
BACKLINK-FRONTEND-LOG.md and actual catalog contracts/models/service/router/tests,
migration numbering, workspace model/schema/settings route, workspace route,
and workspace guard source. Broader brand-name search also inspected AI Visibility,
white-label portal, GEO and copilot contracts. One exploratory rg included absent
`models/geo.py` (exit 2); existing `schemas/geo.py` was read instead. No test failed.

Workspace already owns name/site_url/language/niche/industry/brand_colors. These
are site configuration, not reviewed brand descriptions or immutable revisions.
AIVisibilitySnapshot.brand_name is measurement context; WhiteLabelConfig.brand_name
brands the portal; GEO/copilot brand fields are request inputs. No suitable existing
reviewed versioned business profile was found. Reuse workspace_id as identity;
no separate brand ID/domain, workspace settings copy, automatic backfill, settings
write or invented default claims. Caller must explicitly supply every field,
using null for unknown. Existing workspace settings remain the source for their
original features; this profile is a separately reviewed snapshot for future BL
content. Changing settings does not rewrite history or silently sync this profile.

## Exact files

- `backend/app/backlink_catalog/brand_contracts.py`: strict frozen versioned
  Pydantic profile, NAP, write/view models.
- `brand_models.py`: BrandSnapshot, BrandCurrent, BrandAudit on separate metadata.
- `brand_service.py`: append/read, current pointer, expected-version CAS, audit;
  caller owns transaction, service only flushes.
- `brand_router.py`: injected catalog access/writer dependencies and typed views.
- `backend/app/backlink_catalog/router.py`: only inclusion of brand router through
  existing factory, reusing guards and bounded body decoder. No main.py change.
- `backend/migrations/006_backlink_brand_profiles.py`: additive opt-in metadata;
  default PostgreSQL DDL printing only. Number 006 was unused. 005 untouched and
  still emits catalog tables only. Neither metadata joins startup create_all.
- `backend/tests/test_backlink_brand_profiles.py`: private SQLite/isolated HTTP.
- This log. Other dirty/untracked Index/AIO/catalog/frontend/presentation work kept.

## API contract

Prefix `/api/v1/backlink-catalog`, positive workspace_id. Existing catalog auth
wiring supplies principal and workspace guard; no new auth or UI surface.

| Method/path | Input | Output |
| --- | --- | --- |
| GET /{workspace_id}/brand-profile | none | current BrandView, 404 if absent |
| GET /{workspace_id}/brand-profile/versions/{version} | version 1..2147483647 | exact retained BrandView, 404 if absent |
| PUT /{workspace_id}/brand-profile | `{expected_version, profile}` | newly persisted BrandView |

PUT creates with expected_version=0; updates with current version. Full replacement,
not PATCH. Every success appends version+1, including identical content. No
idempotency token: retry with old expected_version returns 409. On ambiguous HTTP
outcome, GET current/history before deciding to submit another version.

BrandView: `{workspace_id, version, actor_id, created_at, profile}`. created_at is
server UTC Unix seconds; actor_id comes only from authenticated principal.

Profile requires all keys:

- `schema_version`: literal `backlink-brand-profile/v1`.
- `brand_name`: plain text <=255 or null; `site_url`: HTTP(S) <=2048 or null.
- `short_description`: <=500; `long_description`: <=8000; each text or null.
- `language`: bounded language tag <=32 or null; `industry`: <=255 or null.
- `regions`: up to 20 plain labels <=255 each, or null (empty list means explicitly
  no supplied regions, not unknown).
- `public_nap`: null or object requiring `business_name`, `street_address`,
  `locality`, `region`, `postal_code`, `country_code`, `phone`; each may be null.
  Name/locality/region <=255, street <=500, postal <=32, country uppercase two
  letters, phone 3..32 ASCII digits/spaces/parentheses/hyphen/optional leading +.
- `reviewed_claim_text`: explicit user supplied plain text <=8000 or null. This
  records supplied wording, not verified truth, license, certification or approval
  for publication. No auto-generated marketing facts or licensed/verified flags.

Unknown fields, coercions, blank text, control characters (including newlines),
HTML angle brackets, unsafe URL scheme/credentials/control escapes/IP literals,
single-label/internal host forms and HTML URL characters are rejected. Plain text
only; no rendering or fetch. URL validation is lexical, not DNS/SSRF verification;
future fetch/render consumers must apply their own security boundaries. It does
not prove a domain is public, owned, reachable or suitable for submission.

PUT requires JSON and uses existing decoder caps before decode: 2 MiB actual
streamed bytes including chunked, depth 16, arrays <=500; then narrower profile
field/list caps. Duplicate JSON keys, NaN/Infinity, malformed input rejected.
Body errors return static `invalid_catalog_request` (422), without input echo.
No SQL/raw exception/profile content logs. Framework path validation retains
existing FastAPI/catalog behavior. Brand history response uses typed contract.

Active viewer/editor/admin/superadmin can read; only admin/superadmin can write.
The actual existing guard grants admin/superadmin all workspaces and users with
empty workspace_ids all workspaces. This slice preserves that policy rather than
claiming new membership restrictions. API keys are viewer under existing principal
dependency (not reimplemented here). Unauthorized workspace access is 403;
lookup always uses (workspace_id, version), so authorized lookup in a different
workspace cannot expose another tenant's history and returns 404 when absent.
Like existing catalog, workspace guard does not validate workspace existence and
isolated metadata has no FK into global workspaces. No new workspace lifecycle
policy is introduced here. Missing/inactive principal is 401; unknown role is 403.

## Atomicity, history and privacy

Snapshot composite PK ensures unique version in each workspace. Pointer composite
FK references a retained snapshot, positive versions/IDs have CHECK constraints.
Update uses conditional UPDATE on expected version and checks rowcount. Duplicate
first-create/update candidate versions fail at PK; route rolls back SQLAlchemy
failures and returns static 409 `brand_transaction_conflict`. Known stale read/CAS
returns 409 `stale_brand_version`. Entire request transaction includes snapshot,
pointer and audit; failures roll back all three, including after pointer update.
Service never commits. Route materializes typed result before commit.

Service/API never update/delete snapshots or audits; ORM before_update/delete
hooks also reject those operations. Privileged direct/bulk SQL can bypass ORM
hooks: this is not database-trigger tamper protection. DB roles/operational ACLs
remain required. No snapshot deletion, redaction or destructive schema downgrade
endpoint is exposed. Future content packs must reference composite workspace+version
with restrictive FK; they must never dynamically resolve current profile when
reproducing older content. No content pack/campaign integration yet.

Audit contains workspace/version/actor/time/action only, not snapshot text, phone,
address, claims or hash of personal content. NAP is optional public business data,
not contacts/personnel database; no email/contact credentials/free-form metadata
fields. Profiles are returned only through authorized tenant-scoped reads. Future
retention/redaction/export requirements need separate design before expansion.

Brand pointer/version is independent of catalog Revision; no catalog preview
fingerprint includes brand, so brand changes do not stale catalog-only previews.
A future content draft dependent on profile must pin exact brand version and
invalidate its own approval on changed content; no implicit publishing, submission,
verification, campaign transition or provider call occurs here.

## Local verification and actual results

From backend, sequential explicit runs using installed python3, no installs:

```bash
python3 -m pytest tests/test_backlink_brand_profiles.py -q --junitxml=/tmp/seo-bl-brand.xml
python3 -m pytest tests/test_backlink_catalog.py -q --junitxml=/tmp/seo-bl-brand-catalog-regression.xml
python3 -m pytest tests/test_backlink_persistence.py -q --junitxml=/tmp/seo-bl-brand-persistence-regression.xml
```

- Initial brand coverage 46 passed in 9.32s; expanded with ORM immutability and
  forced CAS-miss rollback: **51 passed in 9.10s**, exit 0, no skips/failures.
- Existing catalog **110 passed in 0.58s**, exit 0.
- Existing persistence **64 passed in 10.49s**, exit 0. Total **225 passed**.
- Tests use actual services, private temporary file SQLite, foreign_keys=ON,
  transaction readback and FastAPI TestClient principal overrides. Execute actual
  assert_workspace_access function extracted via AST, not a hand-copied stub;
  avoid importing global auth DB/config/JWT. Deny socket connect/DNS in fixture.
- Covers allowed read/denied write roles, authenticated actor/body spoofing,
  cross-tenant lookup, first/create/update/history, explicit unknown, sequential
  competing same-version intents, forced CAS rowcount miss, injected audit failure
  after pointer/snapshot mutation, rollback ownership, FK/PK/CHECK constraints,
  hostile fields/URLs/markup, strict shape, duplicate keys/depth/array/byte limits
  before decode (fixed and chunked), catalog revision unchanged.
- Scoped py_compile with PYTHONPYCACHEPREFIX=/tmp/seo-bl-brand-pycache: brand
  contracts/models/service/router, catalog router, migration 006 and new test;
  exit 0.
- `python3 migrations/006_backlink_brand_profiles.py > /tmp/seo-bl-brand-ddl.sql`
  and 005 DDL-only run to `/tmp/seo-bl-brand-005-ddl.sql`: exit 0, no connection.
  Import-isolation and DDL separation assertions: PASS; no app.main/models/
  services/config initialization, no brand tables in migration 005 output.

## Remaining work / needs_main_action

Main independently reviews and verifies this patch. Migration 006 has NOT run
against staging/PostgreSQL; do not report live. No SQLite result proves simultaneous
PostgreSQL writers, production isolation level, real JWT/API key/CSRF or proxy E2E.
Actual host/DB/volume verification and authorized migration require restored
operational access to canonical beta; do not create a duplicate stack.

Brand editor UI/mockup is not approved and remains unimplemented. BL2 content pack
version pinning, review/approval invalidation, quota/provider integration and any
approved manual workflow integration remain separate slices. BL3 evidence-based
monitoring/jobs and observation semantics remain unfinished. No real inventory,
claims or provider data seeded.

Final `git diff --check`: exit 0. Explicit whitespace check over all eight scoped
files, including untracked brand files/log: PASS. No frontend/build/live checks.
