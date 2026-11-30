# BL2 manual content workflow and BL3 observation boundary

## Main independent verification

Native worker run `be4beff50d2d4e85876485c9cb2a3fbb` ended with
`codex_turn_failed` after saving the files; it is not a successful completion.
Main read this handover and independently ran from `backend/`:
`python3 -m pytest tests/test_backlink_content_workflow.py tests/test_backlink_brand_profiles.py tests/test_backlink_catalog.py tests/test_backlink_persistence.py -q --junitxml=/tmp/seo-bl2-main.xml`.
Result: **241 passed in 31.23s**, exit 0; `git diff --check` passed.
These are isolated HTTP/private SQLite checks, not PostgreSQL concurrency,
staging migration, full-app auth, browser E2E or BL3 automated monitoring.

2026-11-30. Backend-only local implementation. No live operations, application
startup/import, credentials/config reads, AI/provider/network, installation,
external submission/publishing/email, real DB/migration, server, commit or deploy.
Preexisting dirty Index/AIO/frontend/catalog files preserved except two catalog
router lines including this opt-in router. No shared documentation changed.

## Delivered scope and reuse decision

Read CLAUDE.md, backlink roadmap, persistence/brand logs and isolated package/test
sources. Audited OutreachCampaign and OutreachProspect fields: campaign defaults
`auto_followup=True`; prospect mixes contacted/won/lost, email counters and legacy
link results. Reusing those writes would activate or imply unrelated email/link
semantics. This slice therefore reuses catalog Entry/Reference, workspace identity,
BrandSnapshot/BrandCurrent and catalog router/auth/request decoder; it does not
create campaign/prospect, update legacy statuses or create legacy Backlink records.
Future campaign linkage needs an explicit adapter with tenant validation.

New files: backend/app/backlink_catalog/draft_{contracts,models,service,router}.py,
backend/migrations/007_backlink_content_workflow.py,
backend/tests/test_backlink_content_workflow.py and this log. Migration 007 was the
next unused number at inspection. No app.main edits or startup metadata registration.

Manual content packs pin exact workspace BrandSnapshot version and catalog Entry
version plus payload digest. Each revision creates a durable catalog Reference;
existing catalog rollback checks this reference, and restrictive FK also blocks
entry deletion. Full content is supplied by operator; no generated facts or AI.
Content revisions and event/audit rows are append-only in service and protected by
ORM update/delete hooks. Direct/bulk SQL can bypass hooks: no claim of DB role or
trigger immutability. History retention/redaction needs a subsequent policy.

## API contract for future frontend

Prefix `/api/v1/backlink-catalog/{workspace_id}`; reuse current injected principal
and actual workspace guard. Active viewer/editor/admin/superadmin read. Only
admin/superadmin write, including draft editing: editor write has not been enabled
without an explicit existing permission contract. Existing guard's unrestricted
admin and empty-workspace-list behavior is preserved. No role/actor request fields.
**Proposed conservative review policy:** admin/superadmin may approve their own
manual draft; this is documented implementation policy, not owner approval of a
business rubric or a four-eyes control. No invented reviewer role.

| Method and path | Request / response |
| --- | --- |
| GET /drafts | array of current views; limit 1..100 default 50, offset 0..10000 |
| POST /drafts | DraftWrite with expected_version=0; new view with server UUID |
| GET /drafts/{id} | current view |
| PUT /drafts/{id} | full DraftWrite with exact expected_version; new revision |
| GET /drafts/{id}/versions/{version} | retained immutable revision; historical decision label |
| GET /drafts/{id}/history | event array ordered by sequence; same pagination caps |
| POST /drafts/{id}/decisions | Decision; returns appended event |
| POST /drafts/{id}/actions | Action; returns appended event |
| POST /drafts/{id}/observations | Observation; returns appended event |

Strict frozen contracts forbid extra fields/coercion. DraftWrite requires
`expected_version`, `entry_id`, `entry_version`, `brand_version`, `content`.
Content requires title <=255, short_description <=500, body <=8000, target_url,
language tag <=32, claims list <=20 of plain text <=500, sources list <=20 URLs.
All text is plain single-line text under the existing brand validation rule:
no blank/control/HTML angle brackets. Multiline authored bodies are deliberately
not supported by this initial contract. Empty claims/sources explicitly means
none supplied, not externally verified facts. URLs <=2048 use existing lexical
HTTP(S) validation, reject credentials/IP/internal forms; no DNS or reachability
proof and no fetch security claim.

Decision requires `version`, `expected_sequence`, `decision` approved|rejected,
`source` plain <=500, `idempotency_key` 16..64 ASCII letters/digits/_/-.
Action requires the same version/sequence/key, `action` copied|opened|
manually_submitted|published_claimed, source, source_url (explicit nullable).
Submitted/published claims require a source_url. Copy/open only log explicit
operator intent; the server never opens browsers, fills forms or submits anything.
Observation requires version/sequence/key, state unknown|present|absent|
unverifiable|error|stale, source and non-null source_url. Every observation event
forces method=operator_claimed, verification=unverified. These are reported claims;
manual present/absent never count as verified presence/loss or Google index state.
Observations can be retained for rejected/stale drafts without granting actions.

Current/revision view: id, workspace_id, version, current_version, sequence,
decision (draft|approved|rejected|historical), stale, entry_id, entry_version,
brand_version, content, digest, actor_id, created_at, observation='unknown'.
Observation remains unknown because there is no machine verifier. Claim history
is available separately. No aggregation/rate/coverage denominator fabricated.
Event includes sequence, version, authenticated actor_id, server UTC epoch time,
kind and relevant fields. Decision/action/observation records also bind content
SHA256 digest, brand version, entry ID/version/payload digest. Revision events are
the minimal append audit. Historical approvals remain visible in history.

All writes use shared JSON decoder's 2 MiB actual streamed-byte cap, nesting 16,
array 500 predecode limit, duplicate-key/NaN rejection, then narrower field limits.
Body errors static 422; authorization 401/403; scoped missing 404; stale version,
sequence/dependencies/idempotency/approval and DB conflicts static 409. No SQL,
raw exception, request content or secret echo in these mutation errors.

## State, integrity and retry limits

Revision edit always changes current version, increments sequence, resets decision
to draft and preserves older content/approval. Approval/rejection must name exact
current revision and sequence. Approved outbound manual log also requires current
brand/catalog versions and matching entry payload digest. Changed brand/catalog
blocks approval/actions; operator must explicitly revise against current values
and approve again. Read exposes stale independently of historical approval state.

Current pack row is locked for mutation; conditional sequence UPDATE checks
rowcount. BrandCurrent/Entry rows are locked while validating approval/action
or creating content. Unique revision PK, event sequence PK and pack+token unique
constraint prevent duplicate append. Retry with exact actor+kind+full original
request/key returns original event only, including after later changes: it never
reexecutes the action. Different payload/actor with reused key conflicts. A new
request needs current sequence. Create has no idempotency key: an ambiguous create
must be reconciled by listing/readback, not blindly retried. Edit retry with old
expected_version returns conflict. PostgreSQL deadlock/serialization failures
are redacted conflicts; caller can retry after readback.

Services only flush; router owns commit/rollback of pack, references, revisions
and audit. No startup create_all or service commit. Three new tables have separate
metadata. Copies of catalog Entry/Reference and brand snapshot tables resolve
external FKs only; migration creates **only** the explicit three draft tables.
005 then 006 must exist before opt-in 007. Composite snapshot FK enforces tenant+
version; catalog/reference IDs are checked against tenant with locked Entry in
service, since existing catalog has no matching composite candidate key. Future
writers must use this protocol. Current pointer consistency is service/CAS based;
not advertised as a trigger-enforced immutable database system.

## Verification actually performed

Private temporary SQLite foreign_keys=ON and isolated FastAPI HTTP dependency
overrides; actual existing workspace guard extracted from source AST. Socket/DNS
are denied. No app.main, global DB/config/JWT initialization.

Sequential runs from backend:

- `python3 -m pytest tests/test_backlink_content_workflow.py -q`: **16 passed**
  in 6.73s. First added rollback test initially failed because its synthetic
  preexisting catalog row was not validator-compatible; test fixture now removes
  that unused row before real preview/apply. Final test exercises actual existing
  rollback service and observes entry_referenced; no production code workaround.
- Existing catalog: **110 passed** in 0.65s.
- Existing brand: **51 passed** in 12.47s.
- Existing persistence: **64 passed** in 18.53s. Existing total **225 passed**.
- Scoped py_compile: pass. Migration 007 default PostgreSQL DDL printing: pass,
  no connection. Final DDL/import/whitespace checks recorded below.

Coverage: HTTP/service readback, real guard roles/tenant, authenticated actor,
strict caps, exact revision approvals, editing invalidation, retained immutable
history, dependency staleness, submitted-action idempotency and conflicts,
rejection, manual evidence labels, transaction ownership, forced CAS failure,
actual catalog rollback blocking, restrictive FK and ORM history protection.
No SQLite result proves simultaneous PostgreSQL writers, deployed migration,
real JWT/API key/proxy authentication, browser E2E or live stability.

## Remaining / needs_main_action

Main independently review/integrate and coordinate frontend against this contract.
Migration 007 is prepared, NOT applied. Confirm canonical staging endpoint/DB/
volumes and authorized access before migration 005/006/007, then verify PostgreSQL
concurrency, rollback retention and full authentication/E2E. Roll back application
wiring while retaining all draft/history/reference tables; no destructive downgrade.

BL3 fetching, hardened SSRF/DNS/redirect matching, robots/terms, bounded jobs,
provider adapters, trusted present/absent transitions, freshness and reporting are
intentionally pending. No crawler or legacy fake sent/won/active bridge added.
No claim that full BL2/BL3 roadmap, brand UI, deployment or live stability is done.

Final checks: migration 007 output contains exactly three CREATE TABLE statements
for draft tables only; isolated router/model import excludes app.main/app.config/
app.models/app.services: PASS. `git diff --check`: exit 0. Explicit whitespace
check over seven new scoped files: PASS. Scoped py_compile rerun: exit 0.
