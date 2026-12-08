# Index remediation — phased execution record

Date: 2026-12-07. Scope: GenSEO at seo.vibe.tinhgon.xyz and source-quality diagnostics for matbao.in. User authorizes phased remediation; no public-site publication, bulk submit, paid generation or credential extraction implied.

## Phase 1 — source validation and truthful coverage (doing)

Source observation: a limited HTTPS read of https://matbao.in/sitemap.xml returned HTTP200 with loc values rooted at http://localhost:3002. One public article URL returned HTTP200. This does not prove all historical failures have the same cause.

Earlier pending patch independently passed14 Index tests; fixes relative/nested URL resolution, scoped credentials, error provenance and preservation of reliable Google observations. Additional preflight and nullable coverage work is running; not yet independently validated or released. Existing500 error rows remain historical failures, not500 verified not-indexed URLs.

Exit gate: invalid sitemap targets rejected before bulk inspection; safe reason counts; SSRF protection unchanged; zero reliable Google observations shown as unavailable, not measured0%; named tests, TypeScript and compatibility checks pass.

## Phase 2 — fix website source (blocked on repository identification)

No matching authorized matbao.in repository was identified by bounded directory-name discovery under projects/share-projects. This is not proof no repository exists. Need actual source repository/path and deployment identity. Do not infer production origin variable names or rewrite absolute localhost loc values automatically.

Exit gate: site owner deploys or authorizes verified source change; public sitemap/robots/nested maps/canonical/redirect checks return correct public origins. GenSEO source fixes alone cannot close this gate.

## Phase 3 — single-URL Google check then bounded retry (pending)

Requires correct workspace/property and authorized read credentials/session. Agent currently has no authenticated application session; user browser session is separate. Do not request cookie/admin token/OTP via chat. Prefer existing scoped read key for diagnosis; inspection triggering uses existing authenticated UI and quota protections. One URL first, no Google Indexing API submission.

Exit gate: source/property/time/method/verdict inspected; unknown/error distinct; only after source gate cleared retry a bounded URL cohort. Retain previous results/history; no blanket deletion or500-URL rescan.

## Phase 4 — scan restart recovery and acceptance (pending)

Audit process-memory job behavior; checkpoint, lease, heartbeat and deduplication before claiming recovery. Reuse existing job mechanisms where suitable, not API-thread worker hacks. Verify cancellation/restart and workspace isolation on the real deployment separately from private SQLite/helper tests.

## Release and evidence rules

Each phase records source hash, changed paths, exact commands/counts, runtime evidence and remaining blockers. No false aggregate readiness percentages. Changes to source matbao.in and application GenSEO are separate releases. Backup user-confirmed; credentials and encrypted keys never enter this document. No new migration or job activation is assumed from this record.
