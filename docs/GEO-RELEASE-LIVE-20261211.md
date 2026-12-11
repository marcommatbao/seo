# GEO release live verification — 2026-12-11

Release code commit: `bf60471` on `marcommatbao/seo` main. Existing stack `seo`
reused; no new stack, migration, access-scope or data-path changes.

## Deployment

- Backend deployment `cmximwdst00j40i5f9xixmhld`, job
  `cmximwdta00jg0i5fl0paneec`: succeeded; project reports version **51**, online.
- Frontend deployment `cmximx88m00jy0i5frkrw3uap`, job
  `cmximx88z00ka0i5f2tgtmfhg`: succeeded; project reports version **55**, online.
- Source main was `bf60471` when both redeploys were requested. Platform metadata
  does not independently expose running image commit; deployed behavior below
  corroborates the prompt-policy and evidence changes, not exact image attestation.
- Backend `/health` and frontend `/login`: **HTTP 200**.

## Authenticated application checks

Existing user-authorized session, workspace **1 / Mắt Bão Invoice / matbao.in**.
Ten checks passed: authenticated library read, create 201, persistence across page
reload, name search, exact load roundtrip, load without scan, cancel delete,
confirmed delete 200, preservation of existing entries, exact scan prompt count.
The uniquely timestamped QA set was deleted; existing entries were preserved.
Actual GEO page screenshots captured at 375/768/1280; no document horizontal
overflow and no recorded page JS exceptions. Browsers closed after verification.

One authorized paid quick scan was executed, not an unlimited scan:

- Request: one explicit prompt, `auto_generate_prompts=false`, `full_scan=false`.
- Response **200**, **one unique prompt / two engine rows** (previous bug produced
  fifteen unique prompts). No additional provider scan was launched for readback.
- Coverage: **valid 1 / missing 1 / error 0**, `scores_available=true`,
  `measurement_complete=false`. Scores 0 and zero mentions/citations apply to
  the available observations; they are not proof of complete engine coverage.
- Enrichment carried forward with original `2026-12-09T09:11:39.943743` timestamp.
- Independent new browser context/overview GET returned **200** with matching
  coverage, completeness, scores and **one prompt / two rows**: persisted readback
  verified. Paid monetary amount is unknown because no cost field was returned.

Temporary private evidence: `/tmp/geo-auth-session/postrelease-bf60471/` including
`results.json`, `readback.json`, and screenshots. Authentication state and secrets
must never be copied into this repository.

## Operations and limitations

Runtime is managed by Vibe Host, not a local Compose stack. To redeploy/recover,
use the existing frontend/backend project pages or MCP `redeploy_project` for
`cmx2subuq03p00i5fg18680jb` and `cmx2sunyq00281b9a47swsdct` respectively; inspect
job/build/runtime logs before retrying. Do not use local `docker compose` commands
against these platform resources. Previous platform deployments: frontend v54,
backend v50. Preserve previous images for platform-supported rollback. No fake
Compose restart command or verified auto-stop expiry is asserted: these are not
exposed/verified by the available platform metadata.

Offline evidence includes 132 backend tests, 14 frontend tests, scoped lint zero
errors/three warnings, clean-install TypeScript/build pass, frontend full and
production audits zero findings, backend audit 107 dependencies/zero known vulns.
Live restricted-role/cross-workspace denial using non-admin identities was not
performed; isolated tests cover it. AIO references remain incomplete for this scan.
BA approval and full product Gate 2 are not granted by this scoped patch release.
