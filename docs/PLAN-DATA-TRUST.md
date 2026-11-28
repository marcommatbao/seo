# GenSEO Data Trust & Verified Actions Plan

**Status:** Proposed execution plan — implementation starts with P0 after this document is reviewed in the same workstream.
**Source baseline:** `main` at 7a49c9e, beta Coolify app `g13chc5h9xvgmmnlg9r8axc4`.

## Context

GenSEO has broad SEO operations coverage, but a measurement audit found two classes of product risk: (1) unavailable data can appear as zero/default/estimated values, and (2) UI/API actions can claim success while only writing a local flag or draft. The product rule is strict: user-visible metrics must trace to a real measurement/API/DB row, and actions must be read-back verified.

## Goal

Make GenSEO a provenance-first SEO operations platform where every metric declares its source/state and every write action reaches a verified terminal state.

## Constraints

- No mock, demo, simulated, guessed, or hardcoded metric shown as measured data.
- Unknown/unavailable/failed/stale states must remain distinct from numeric zero.
- Google Indexing API/IndexNow acceptance is not presented as Google indexing.
- Never send outreach email or mutate a CMS unless the integration actually performs and verifies it.
- Preserve current real workflows and workspace isolation.
- Use existing providers/integrations; do not add paid APIs without an explicit cost decision.
- Vietnamese UI; API/schema names remain English.
- All production changes go through GitLab `main` and Coolify SHA verification.

## Scope A — P0 Data Trust Contract

- Define shared state vocabulary: `measured`, `estimated`, `suggestion`, `not_measured`, `failed`, `stale`.
- Add source/measured-at/provenance fields to high-value metric responses.
- Replace remaining high-impact unknown→0 fallbacks: ROI, GSC coverage, backlink profile, AI Defense zero-click, GEO volume/sentiment.
- Reconcile glossary wording with actual backend formulas.
- Add regression tests for null/failed provider paths.

## Scope B — P0 Verified Actions

- Terminal action states: `requested`, `accepted`, `applied`, `readback_verified`, `failed`, `suggestion`.
- Index Boost: retain preflight, real IndexNow/WP/GSC actions, scheduled recheck and readback.
- Internal links: only `approve-apply` may claim CMS application; status-only endpoint cannot set `applied`.
- Outreach: record draft only unless a real SMTP delivery integration is added and verified.
- AI Defense/GEO fixes: suggestion or draft until CMS write + readback exists.
- Deployment marker: label as recorded/pending recheck, not deployed.

## Scope C — P1 GSC/Agency Workflow

- GSC opportunity queue links every item to its source batch/row.
- Coverage/decay/submit flows distinguish read, suggestion, DB-only transition, and external write.
- Client Portal reports show artifact/source/delivery state; no email-delivered claim without delivery.
- Workspace isolation negative tests for every cost-bearing or write endpoint.

## Scope D — P1 AI Copilot

- AI may triage, explain, draft, summarize and propose diffs.
- Apply flow: preview → explicit confirmation → external write → readback → audit log → rollback where possible.
- Store provider/model/prompt/time/location/language and real-call flag for AI observations.
- Never use AI to invent search volume, KD, citation, traffic, revenue or index status.

## Scope E — P2 Product Differentiation & UAT

- Agency report versions, comments, approvals and real delivery integration.
- Vietnamese-first templates and workspace-level operational playbooks.
- UAT matrix per workspace for Index Boost, GSC, GEO, ROI, backlink, AI Defense and Client Portal.
- Accessibility/responsive review at 375/768/1280 plus keyboard/focus checks.

## Audit Before Build

Completed baseline audit on `main` 7a49c9e. Verified and fixed/deployed in prior batches: Index Boost preflight/readback, GEO provenance and honest volume/sentiment, ROI/competitive fake-zero paths, GSC disconnected decay, demo page, Calendar queue false success, backlink zero state, organic ETV fallback, AI Defense zero-click fallback, and coverage AI workspace ownership. Remaining working-tree changes are the final AI Defense suggestion mutation fix and ROI null safety; these are included in P0 execution.

## Design Choice (one approach)

Use a small, explicit provenance/terminal-state contract at each existing module boundary rather than introducing a new data platform. Keep provider-specific raw evidence, normalize only the response state/source metadata, and make UI rendering state-aware. Implement P0 in small batches: one backend contract/action group, focused tests, TypeScript/build, commit/push, Coolify deploy, SHA/live checks.

## Test Plan

- Focused unit/API tests for each changed source and negative tenant cases.
- Full backend suite only from `backend/` with an isolated venv and `python -m pytest tests/`; never run bare pytest at repo root.
- Frontend `tsc --noEmit` and production `npm run build` using bounded memory.
- Static scan for fake constants, `Math.random`, demo values and unverified success wording.
- Live unauthenticated checks: route status, auth 401, negative-control 404, deployment commit SHA.
- Authenticated UAT must be performed by the owner in a browser/test account; credentials never enter chat.

## Success Criteria

- No high-severity verified fake-zero/LLM-estimate/action-not-performed finding remains in the audited modules.
- Every changed metric has source/state and preserves null when unknown.
- Every changed action's success maps to an actual external/DB write and readback, or is explicitly labeled suggestion/draft.
- Full backend tests pass; TypeScript/build pass.
- GitLab main, Coolify live SHA and GitHub clean snapshot are explicitly recorded.
- UAT checklist is completed by workspace owner for real connected workspaces.

## Execution Order

1. Commit/test current P0 working-tree fixes (AI Defense suggestion mutation, ROI null safety).
2. Run static audit and focused tests; commit/push/deploy; verify SHA.
3. Implement remaining P0 contract gaps only when source evidence confirms them.
4. Implement P1 verified actions and GSC/client workflow.
5. Implement P2 AI copilot/report differentiation.
6. Run owner UAT and close findings with evidence.
