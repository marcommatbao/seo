# Workspace metadata transfer — local implementation

2026-11-30. Old source: seo.mk.dev.matbao.ai. Target: seo.vibe.tinhgon.xyz. No actual transfer or deployment performed. This transfers selected public configuration and private business metadata; credentials, history and connections require separate setup.

## Implementation

`backend/app/workspace_transfer/` exposes POST `/api/v1/workspace-transfer/export`, `/preview`, `/apply` and GET `/api/v1/workspace-transfer/workspaces`. All retain admin, existing MFA and account checks. Superadmin explicitly selects `account_id`; an admin cannot choose a different account. Readback includes inactive rows and only allowlisted metadata, IDs and active status, with `private, no-store`. The regular dashboard hides inactive rows and cannot confirm an import.

Version 1 format `genseo-workspace-metadata`: 128 KiB, 1–25 rows. Source metadata allowlist:

`name`, `site_url`, `platform_type`, `wp_api_url`, `nextjs_api_url`, `news_api_url`, `public_url_pattern`, `language`, `timezone`, `niche`, `industry`, `brand_colors`, `site_color`, `ga4_property_id`, `ga4_measurement_id`, `gsc_property`, `monthly_target`, `news_default_machuyenmuc`, `news_default_servicetype`.

No passwords, usernames, provider keys, credential JSON, OAuth references, source IDs, flags, counters, schedules, scans or automatic publication are transferred. Optional fields absent in the source response remain absent; backend defaults fill them during preview. IDs/GA4 values come from the JSON response, never screenshots. An allowlist cannot detect secrets inside arbitrary user-authored text; review metadata before downloading.

Preview signs actor/account, full normalized metadata, target snapshot and 10-minute expiry. Apply rechecks expiry, snapshot, duplicates and quota under the existing account write lock, then creates inactive rows in one transaction. No broad global lock was added. Input byte limits are checked against `len(content) + len(chunk)` before extending; apply has a separate safe 220000-byte size error. Existing quotas count inactive imports.

The UI disables expired confirmation. Apply starts a mutation lock. A successful POST is shown as successful only after authenticated, uncached GET readback confirms the returned IDs, all preview metadata and inactive state. Errors, malformed responses or failed confirmation leave an unknown outcome lock. The user must explicitly refresh, inspect the scoped readback (including inactive rows), and acknowledge manual resolution before starting a fresh preview. Matching rows are candidates only: the UI does not claim that this session created them. There is no automatic apply retry. Account selection stays locked during apply/uncertainty; identity/generation/abort guards discard stale responses. The lock lasts for the mounted panel; navigation/reload is not durable reconciliation. Server snapshot/conflict checks still reject duplicate/replayed imports.

## Old-source export without deploying the old server

Use [the downloadable, self-contained local exporter](workspace-transfer-source/exporter.html). Download this trusted tool to your **own computer** and open it as a local HTML file. It needs no install, server, CDN or network. The old server does not need the new export route.

1. In your own authenticated old-source browser session open the existing Workspaces page, then browser developer tools → Network. Refresh that page and select its existing **GET `/api/v1/workspaces/`** request.
2. Inspect its **Response** JSON. Save only that response body locally, without request/response headers, cookies or tokens. Do not export HAR, Copy as curl, auth storage, raw DB or environment configuration. Use only the existing secret-masked workspace response. If your deployed response exposes credentials, stop and obtain an authorized masked response; do not feed a secret dump into the tool.
3. Open the downloaded `exporter.html` on your computer and select that local response file (maximum 1 MiB, 1000 rows, nesting depth 8). The tool immediately projects the allowlist. Unknown values, credential fields, `password_set` flags and derived counters are ignored and never displayed or persisted. Source IDs are discarded; local array indices are temporary selection keys only. Files are data and are never executed.
4. Explicitly select 1–25 rows, enter your own source label, and inspect the selected metadata. Download the validated transfer JSON (maximum 128 KiB). The tool uses text nodes/textContent, no dangerous HTML insertion, browser storage or network access. It is a trusted local conversion tool, **not production inventory**. Delete local response/transfer files when no longer needed; they contain private business information.
5. In your own target admin session select the correct account where required, import this transfer JSON, inspect normalized preview metadata, then confirm before expiry. The target needs this feature deployed by the main operator before these controls exist there.
6. Wait for GET confirmation. If the outcome is unknown, use **Làm mới để đối chiếu**, inspect target IDs/metadata/status, resolve manually with the administrator, then acknowledge abandonment of that attempt. Never blindly retry. Imported rows remain inactive and are hidden from the normal active dashboard.
7. Re-enter credentials through secure configuration and reconnect Google separately; check each workspace before activation. No automatic provider calls, paid scans, publishing or scheduler activation are part of transfer.

Source contract inspected locally in `/home/coder/workspace/projects/AI SEO Automation/`: frontend `src/app/workspaces/page.tsx` fetches `/api/v1/workspaces/`; backend `app/api/routes/workspace.py` returns `WorkspaceDashboard`; `app/schemas/workspace.py` defines `{total_workspaces, active_workspaces, total_published_month, total_pending, workspaces: WorkspaceResponse[]}`. It is **not** `items` or a bare array. Existing source list authorization remains unchanged and only returns visible active workspaces. This does not prove the live deployment matches the local checkout; inspect the actual response as above. No source host access or credentials were used.

## Offline checks and generated validator

From repository root (installed tools only):

```sh
(cd backend && python3 -m pytest offline_tests/test_workspace_transfer.py -q)
frontend/node_modules/.bin/tsc frontend/src/lib/workspaceTransfer.ts --outDir /tmp/workspace-transfer-build --target es2022 --module commonjs --lib es2022,dom,dom.iterable --typeRoots frontend/node_modules/@types --skipLibCheck
WORKSPACE_TRANSFER_TEST_BUILD=/tmp/workspace-transfer-build node --test frontend/tests/workspace-transfer.test.cjs
(cd frontend && node_modules/.bin/tsc --noEmit --incremental false)
(cd frontend && node_modules/.bin/eslint src/lib/workspaceTransfer.ts src/components/workspaces/WorkspaceTransfer.tsx src/app/workspaces/page.tsx)
git diff --check
```

The static page embeds generated CommonJS validator code behind a local `exports` object; no browser module server/build is needed. It contains only the shared contracts/parsers and source projection, not API transport or mutation helpers. To regenerate after changing the shared helper:

```sh
python3 - <<'PY'
from pathlib import Path
s = Path('frontend/src/lib/workspaceTransfer.ts').read_text()
s = s[:s.index('export async function transferRequest')] + s[s.index('/** Scan JSON'):s.index('export type MutationState')]
Path('/tmp/workspace-transfer-exporter.ts').write_text(s)
PY
frontend/node_modules/.bin/tsc /tmp/workspace-transfer-exporter.ts --outDir /tmp/workspace-transfer-static --target es2022 --module commonjs --lib es2022,dom,dom.iterable --typeRoots frontend/node_modules/@types --skipLibCheck
python3 - <<'PY'
from pathlib import Path
p = Path('docs/workspace-transfer-source/exporter.html')
s = p.read_text()
start = s.index('"use strict";')
end = s.index('let rows=[];')
s = s[:start] + Path('/tmp/workspace-transfer-static/workspace-transfer-exporter.js').read_text() + '\n' + s[end:]
p.write_text(s)
PY
```

Tests execute the generated static validator in a VM and exercise mutation transitions, readback mismatch/account/status/ID checks, projection and inert malicious properties, byte/depth/duplicate-key limits. Backend tests use private SQLite and dependency-injected FastAPI, never `app.main`.

Remaining release validation: authenticated browser E2E, actual source/target deployment compatibility, PostgreSQL simultaneous writers and operational activation of inactive imports. Readback is bounded to 1000 rows and fails closed if existing metadata is invalid or the response exceeds the client bound (2 MiB). No credential migration, authenticated E2E, production inventory or live transfer is claimed. Main owns commits, push and deployment after review.

Latest local results: **85 backend tests**, **30 frontend helper/static-tool tests** passed. The original 82 backend and 24 frontend checks are included. Other `backend/tests` suites were not run: their shared autouse fixture opens the configured default DB, contrary to this task's offline-only constraint. No dependencies installed, external provider/network requests made, real DB opened, `app.main` imported, git writes or deployment performed.

Full frontend `tsc --noEmit --incremental false` passed. Scoped ESLint for the transfer helper/panel passed. Including the existing `src/app/workspaces/page.tsx` in lint reports 5 errors and 3 warnings in unchanged page code (including explicit `any`); this slice does not claim that page lint is clean. `git diff --check` passed.
