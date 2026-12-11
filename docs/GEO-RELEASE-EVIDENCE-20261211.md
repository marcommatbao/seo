# Local GEO release preparation — 2026-12-11

Target: `release/geo-integrity-20261211`, GitHub `marcommatbao/seo`, base
`51f19f3135ada0884fef4ed1fc9b358e8350ea3d`. This evidence is from the merged
GitHub worktree, not the original dirty source checkout. No commit, push or deploy.
There was no root CLAUDE.md in this snapshot. Source PLAN sections 8–9 were read;
source historical pass counts, audit findings and approval claims were not reused.

## Merge decisions

Only ITEM1–4 hunks were brought over. Retained GitHub's
`assert_workspace_access(..., db)`, `geo_scan_scope`, account-scoped cache prefix,
canonical engine ordering, real search-volume aggregation and provider provenance.
Retained saved-prompt ORM/schema/components and existing routes (no duplicates),
API base behavior, evaluation reports and dashboard/glossary additions.
No model, apiFetch, auth/middleware, dependency/config/env/Docker, backlink,
index or presentation edits. Source and sibling checkouts were not changed.

Nonempty prompts retain order and duplicates; expansion is explicit. Cache identity
includes prompt policy, evidence policy, industry, competitors and expansion flag.
Readback derives coverage from persisted observations; unknown scores remain NULL;
write failures propagate and cannot populate success cache. Quick enrichment chains
retain original measurement date. Existing-workspace checks supplement tenant guards.
UI loaders abort stale completions and workspace keys reset local state.

## Executed checks

System `python3`; no installation. From repository root, with
`DATABASE_URL=sqlite:///:memory:`, a fabricated `JWT_SECRET_KEY` used only for tests,
and `PYTHONPATH=/tmp/geo-offline:backend`:

```sh
python3 -m pytest backend/tests/test_geo_scan_prompt_scope.py backend/tests/test_geo_evidence_readback.py backend/tests/test_geo_nullable_consumers.py backend/tests/test_geo_prompt_sets.py backend/tests/test_aio_integrity.py backend/tests/test_geo_scan_context.py -q --tb=short --junitxml=/tmp/geo-merged-selected.xml
python3 -m pytest backend/tests/test_geo_item3_isolation.py -xq --tb=short --junitxml=/tmp/geo-isolation.xml
```

Results: **104 passed** and **28 passed**, respectively; **132 total**, one existing
Pydantic deprecation warning in each invocation. Tests use only private SQLite
fixtures and stubbed providers. `/tmp/geo-offline/sitecustomize.py` replaces
`socket.socket.connect` and `socket.create_connection` with a RuntimeError to
forbid network connections. No actual DB, provider, auth-state or secret access.

Fixture adaptations: AST scan test supplies the newer topic-volume helper boundary;
route forwarding test isolates the credential context (tested independently by the
existing geo_scan_context suite). Isolation fixture creates Account/Plan tables and
an internal account so the actual GitHub tenant/credential guards can run. The saved
prompt suite's existing GitHub tenant fixture was sufficient and remains unchanged.
Initial runs failed collection without the fabricated JWT setting, then exposed
missing fixture boundaries/tables; combined diagnostic runs were interrupted.
Those runs are not counted as successful evidence.

Frontend repeatable harness (writes temporary outputs only, cleans them afterward):

```sh
GEO_NODE_MODULES='/home/coder/workspace/projects/AI SEO Automation/frontend/node_modules' node frontend/tests/geo-release-validation.cjs
```

Executed frontend checks: **14 passed** (8 lifecycle and 6 saved-prompt fixtures).
Scoped ESLint on the two pages and dashboard types: **0 errors, 3 warnings**,
all retained unused AI Defense views. Dependency tree borrowed read-only; these
results do not certify the target lockfile's installation. ESLint also prints its
React detection fallback because target has no installed node_modules.

`git diff --check`: passed. Full TypeScript via a temporary compiler harness using
borrowed modules completed with **3 dependency-resolution diagnostics** outside
changed files: `@tiptap/react/menus`, `dagre`, `react-sparklines`. No TypeScript pass
claim; an earlier naive module mapping produced cascading diagnostics and was
corrected before this final count.

## Unresolved release gates

No node_modules installation/build, live provider/reference
completeness verification, PostgreSQL concurrency/readback, browser authenticated
integration, deployed-image revision correlation, BA wording approval or Gate 2 was
performed. Full TypeScript remains unpassed under the borrowed dependency setup.
Main must independently audit the deploy gate; this document is local evidence,
not approval or a statement that production is ready.

## Files

- Routes: backend/app/api/routes/{ai_visibility,dashboard_overview,geo_score}.py
- Schemas: backend/app/schemas/{ai_visibility,geo}.py
- Services: backend/app/services/{ai_visibility_service,aio_integrity,geo_monitor,weekly_summary}.py
- UI: frontend/src/app/{ai-defense,geo-monitor}/page.tsx; frontend/src/components/dashboard/types.ts
- New backend tests: backend/tests/test_geo_{scan_prompt_scope,evidence_readback,item3_isolation,nullable_consumers}.py
- New frontend test/harness: frontend/tests/ai-defense-lifecycle.test.mjs; frontend/tests/geo-release-validation.cjs
- This release evidence document.

## Release dependency remediation — 2026-12-11

Only frontend/package.json, frontend/package-lock.json and this evidence changed
for this follow-up. Existing GEO work and all release-only direct dependencies
retained. No commit/push/deploy, auth-state, DB, provider or secret access.
Backend pip-audit passed per main handoff; not rerun here.

Baseline /tmp/geo-hardening-evidence/release-npm-audit.json: 2 critical, 9 high,
9 moderate, 0 low (20 vulnerable package entries). Next was direct production.

Direct owners: Next and eslint-config-next aligned to 16.4.6; all existing direct
Tiptap packages pinned 3.34.0 (core peer also 3.34.0); PostCSS minimum 8.5.34,
source-map-js minimum 1.2.2; existing sharp override minimum raised to 0.35.5.
No direct dependencies or overrides added. Existing PostCSS override resolves
8.5.34 above Next's pinned 8.5.23, within the same major. sharp resolves 0.35.6
within Next 16.4.6's own optional ^0.35.5 range.

Targeted transitive refresh: cross-spawn 7.1.2 (ESLint accepts ^7.0.6),
@humanfs/node 0.16.8, js-yaml 4.3.3, nanoid 3.3.20, prosemirror-view 1.44.3,
zod 4.6.7 (react-hooks accepts ^3.25.0 || ^4.0.0), brace-expansion 1.1.22 /
5.1.4, typescript-eslint family 8.75.0. Vulnerable markdown-it path disappeared
with Tiptap's new graph. Sole same-path transitive major: minimatch 10.2.4 to
11.0.12; registry confirms updated owner typescript-estree 8.75.0 explicitly
requires ^11.0.1. No forced major override; ESLint's minimatch remains 3.1.5.

Engine metadata: Next 16.4.6 and sharp 0.35.6 require Node >=20.9.0;
minimatch 11.0.12 and brace-expansion 5.1.4 require Node 20 or >=22.
Use Node 20.9+ in the 20 line or >=22 for this tooling tree (Node 21 excluded).
Host Node 22.23.2 / npm 10.9.8 satisfies these constraints. Tiptap and Next peers
accept React 19.2.3. Verify deployment Node before actual install/build.

Executed in frontend with --cache /tmp/geo-release-npm-cache because default
~/.npm is read-only:

```sh
npm install --package-lock-only --ignore-scripts --no-audit
npm update cross-spawn js-yaml nanoid markdown-it prosemirror-view zod @humanfs/node typescript-eslint @typescript-eslint/eslint-plugin @typescript-eslint/parser @typescript-eslint/type-utils @typescript-eslint/typescript-estree @typescript-eslint/utils brace-expansion minimatch --package-lock-only --ignore-scripts --no-audit
npm audit --json
npm audit --omit=dev --json
```

Both lock-only operations exited 0. Both audits exited 0 with **0 critical,
0 high, 0 moderate, 0 low, 0 info**. No unresolved advisories returned by either
registry audit. Raw final JSON: /tmp/geo-hardening-evidence/release-npm-audit-after.json
and /tmp/geo-hardening-evidence/release-npm-audit-after-prod.json.
Manifest dependency maps match lockfile root; git diff --check passed.

Disk began at 499 MiB available and fell to approximately 148 MiB while caching
registry metadata. No node_modules or lifecycle scripts installed. Task-owned
/tmp/geo-release-npm-cache remains: harness rejected removal with rule
"rm -f style commands are not permitted. Use a safer approach"; no alternate
removal attempted. No user cache/file deleted.

Main still needs to provision disk, perform a clean install, full TypeScript,
lint/tests against this actual lockfile, and production build. Earlier borrowed
module test results and three TypeScript resolution errors do not certify the
updated tree; no fake declaration shim added. Dependency audit success is not
full source security approval, Gate 2 or deployment approval.

## Clean-install release verification — 2026-12-11

The preceding build/disk blockers were subsequently resolved by authorized cleanup
of inactive temporary build outputs; source, DBs, authentication state and evidence
were preserved. `npm ci --no-audit --no-fund` installed 531 packages from this exact
lockfile. On that installed tree, full `tsc --noEmit --incremental false`, the
`geo-release-validation.cjs` test/lint harness, and `npm run build` all exited **0**.
The earlier three dependency-resolution diagnostics are superseded by this actual
clean-install TypeScript pass. Disk remaining after build: approximately 3.6 GB.

Main independently verified frontend full/production audits: **0 findings** each;
backend `pip-audit -r backend/requirements.txt`: **107 dependencies, 0 known
vulnerabilities**. Scoped source security review found no confirmed new high or
critical issue, not whole-repository certification. Backend merged-source evidence
remains **132 tests passed**. No new wording/business approval is asserted.

User explicitly requested release to the existing `seo.vibe.tinhgon.xyz` stack
and post-release verification; access scope and persistent data configuration are
not changed. Release base/remote main rechecked as
`51f19f3135ada0884fef4ed1fc9b358e8350ea3d` immediately before publication. No database
migration is required by these hunks. Retain platform previous deployments for
rollback; a source ref is not proof of the previous running image. Post-deploy
verification results will be recorded separately; local success does not yet
establish that the running application has these changes.
