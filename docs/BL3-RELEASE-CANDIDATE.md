# BL3 coordinated release candidate — 2026-12-04

Audience: product owner, DEV, QA and operator. Status: local candidate, NOT yet published/deployed or verified live.

## Delivered source slices

- DNS-pinned bounded source fetch with robots and explicit caller terms gate.
- Workspace-owned durable jobs, admission limits, transactional outbox, leases, cancellation/revocation and immutable captures.
- Optional per-workspace schedules: create disabled, explicit recurring consent, >=24h cadence, version CAS and slot deduplication. Global tick defaults off.
- Opt-in startup migration009, PostgreSQL transaction/advisory lock and scoped schema validation before API imports.
- Frontend job/capture/schedule controls with strict contracts, readback, no automatic write retries and no automatic source scan on page load.

## Independent main evidence

Named suites run in separate isolated processes: jobs/schedules/startup009 **57 passed**; safe fetch **64 passed**; parser **65 passed**; evidence API **41 passed**; startup008/runner **40 passed**; startup legacy migration **12 passed**; publication/draft guards **58 passed**. These totals are separate scoped suite results, not one full backend suite or coverage measurement.

Frontend job+schedule helpers **39 passed**; earlier independent evidence/catalog regressions **53 passed**; TypeScript full frontend passed. These are helper/mocked transport checks, not browser or authenticated API acceptance. Scoped lint passed in worker reports; full repo lint reported **1117 errors/318 warnings**, not release-clean.

Production build with default Turbopack failed because checkout node_modules is a symlink outside the workspace root. The diagnostic `next build --webpack` completed with exit 0 and generated the production route artifacts; log `/tmp/bl3-webpack-build.log`. This establishes a successful Webpack production build, not a default Turbopack, clean-install or container build. No clean-install/container build has been performed.

An initial worker pytest invocation omitted confcutdir and loaded the default-DB create_all fixture. Its target was not verified; do not claim no DB effect. It is excluded from reported passes. Subsequent main suites explicitly isolated fixtures.

## Rollout required — no broad stack redeploy

1. Review candidate diff and commit only approved release paths, scan secrets, push GitHub main; record source hash.
2. Set backend `APPLY_BACKLINK_EVIDENCE_MIGRATION=true` through normal config; keep `BL3_PERIODIC_TICK_ENABLED=false`. Do not assume flag name presence proves value.
3. Deploy API candidate; inspect `backlink009 schema verified` (verify exact code message) and health. On schema failure stop, preserve tables/old runtime; never drop or overwrite evidence.
4. Deploy real low_priority worker with same code and correct broker; verify task registration, queue and a single harmless controlled job. API 'online' does not imply worker exists. Do not embed a worker loop in API or use workspace cron/autostart.
5. Deploy frontend with same contract, test authenticated tenant roles, create/readback/cancel/revoke/capture; UI must keep queued honest when worker unavailable.
6. Explicitly approve one public source URL/target for real fetch, confirm robots/terms and inspect capture. No paid provider or CMS publication is involved.
7. Only after worker verification, configure Beat/worker periodic flag consistently and enable one consented schedule. No automatic enablement for four workspaces.

## Honest readiness assessment

Local contract/functionality: substantial scoped test evidence. Production artifact: pending. PostgreSQL constraints/locks/triggers/migration: not tested on actual server. Broker/worker/Beat delivery: not verified. Authenticated browser E2E/mobile/accessibility: not verified. Real source fetch: not performed. CMS draft/publication: separate blocked contract task; no publish permission granted.

Cannot label this candidate production-ready or assign a meaningful stability percentage. The next verifiable milestone is a successful production artifact and explicit migration009/worker/live-job evidence.
