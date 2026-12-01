# BL3 supplied-HTML API — 2026-12-01

Implemented offline API slice; BL3 automation remains incomplete.

`POST /api/v1/backlink-catalog/{workspace_id}/evidence/analyze`

Uses the existing injected authenticated principal, active-user check, workspace
access guard and admin/superadmin writer check. Viewer/editor receive 403;
unauthenticated/inactive actors receive 401. Tenant failures retain the existing
guard semantics (including cross-account 404); superadmin retains its existing
cross-workspace authority. Roles/workspaces in the body cannot grant access.
The endpoint has no DB dependency or draft/catalog lookup. Production principal
and workspace guards may perform their existing authentication/tenant DB reads;
the analyzer itself never reads a DB, fetches, renders, or writes anything.

All keys below are required, including nullable keys. Unknown keys are rejected
at both levels. Example is synthetic **TESTONLY**, not captured live evidence:

```json
{
  "envelope": {
    "source_url": "https://source.example.test/TESTONLY",
    "final_url": "https://source.example.test/TESTONLY",
    "target_url": "https://target.example.test/TESTONLY",
    "captured_at": "2026-12-01T00:00:00Z",
    "method": "GET",
    "http_status": 200,
    "content_type": "text/html",
    "body_complete": true,
    "truncated": false,
    "browser_rendered": false,
    "js_required": false,
    "login_required": false,
    "challenge": false
  },
  "html": "<a href=\"https://target.example.test/TESTONLY\">TESTONLY</a>"
}
```

`source_url`, `final_url`, `target_url`: strict strings, 1–2048 characters;
lexically invalid URLs yield analyzer `error/invalid_url`, with unsafe display
URLs null. `captured_at`: null or ISO datetime with `T` and timezone (no numeric
epoch, date-only or naive value). No timestamp is invented. `method`: exactly
`GET`, `browser`, `unknown`; this is a caller assertion, not verified provenance.
`http_status`: null or strict integer 100–599, never boolean. `content_type`:
null or string up to 256 characters. The six flags are strict boolean or null.
`html`: null or string, maximum 512,000 characters and 1,000,000 UTF-8 bytes.
Malformed encodings and validation failures use static errors.

Response is the typed serialization of `EvidenceResult`: state, reason,
source_url, final_url, target_url, captured_at, method, http_status,
content_sha256, matches, matches_truncated, verification_scope, parser_policy,
source, match_policy, freshness, live_verified, index_status,
claimed_link_policy, content_type, all six capture flags, limitations.
Matches contain ordinal, href, text, empty_anchor, rel, nofollow, sponsored,
ugc, follow_interpretation; tuple fields serialize as JSON arrays.

States are `present_in_supplied_document`,
`absent_in_complete_static_document`, `unknown`, `unverifiable`, `error`.
Missing/incomplete flags cannot establish a complete static negative. Parser
limits return `unverifiable/parser_limit`; invalid HTTP envelope types fail 422
rather than being coerced. See [offline parser notes](BACKLINK-EVIDENCE-LOG.md)
for matching and conservative document semantics.

Literal response invariants: `live_verified=false`,
`verification_scope="supplied_html_unverified_origin"`,
`index_status="unknown"`, `freshness="unknown"`,
`source="caller_supplied_html"`, `parser_policy="offline-static-exact/v1"`,
`match_policy="exact_http_resource_fragment_ignored_no_www_alias"`,
`claimed_link_policy=null`. Input cannot override these fields. This output
cannot enter a trusted verified/lost pipeline without a separate trusted capture
and policy layer; it never sets a backlink/catalog status to `active`.

JSON content type required. Actual streamed request bytes are capped at 2 MiB
before JSON decoding, independently of Content-Length; escaped HTML counts toward
this cap and may be rejected even when decoded HTML fits. Existing decoder also
rejects duplicate keys, nonfinite constants, nesting over 16 and arrays over 500.
Body/schema/path validation returns 422 with static
`{"detail":"invalid_catalog_request"}` and no input/exception details.
Existing authentication/workspace errors retain their existing status/messages.

No rate limiter, per-user quota, concurrency limiter or execution timeout is
implemented in this slice. Parser work is bounded by HTML limits plus 20,000
nodes, depth 128, 2,000 anchors, 20 returned matches, 256 text characters per
anchor and bounded rel tokens. These bounds reduce per-request cost; they do
not prevent repeated authorized requests from consuming worker capacity. No
network timeout is needed because there is no network operation. Deployment
must separately review request rate/concurrency/time budgets.

Responses do not contain raw HTML. Display URLs lose query/fragment; URL-shaped
anchor text is sanitized by the existing parser. Arbitrary anchor text and URL
paths may still contain user-supplied secrets. This is not blanket DLP. Consumers
must render plain text safely and avoid submitting secrets in supplied content.

No UI, persisted observation/event, schema/migration, queue/job, network/provider/
AI integration, server or deployment was added. Full-app/staging verification
and backend deployment remain pending; deployment is blocked by storage outside
this local slice and requires main/operator action. No live readiness claim.

Validation actually run (each suite in a separate Python process, from backend):

```text
python3 -m pytest -q --confcutdir=tests tests/test_backlink_evidence_api.py       41 passed
python3 -m pytest -q --confcutdir=tests tests/test_backlink_evidence_parser.py    65 passed
python3 -m pytest -q --confcutdir=tests tests/test_backlink_catalog.py           110 passed
python3 -m pytest -q --confcutdir=tests tests/test_backlink_persistence.py        64 passed
python3 -m pytest -q --confcutdir=tests tests/test_backlink_brand_profiles.py     51 passed
python3 -m pytest -q --confcutdir=tests tests/test_backlink_content_workflow.py   16 passed
```

Scoped `python3 -m py_compile` passed for evidence_api.py, router.py and the new
API test file; `git diff --check` passed. The new suite uses a private FastAPI
app, actual guard AST with a fixture-scoped tenant boundary, principal dependency
overrides, denied DB dependency, socket denial and file/socket denial during
pure analysis. Existing persistence regressions use their private test fixtures.
No app.main import, live DB/config/secrets access, installs, servers or git writes.
