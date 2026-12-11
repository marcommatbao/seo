# Non-admin live authorization verification — 2026-12-11

User explicitly selected temporary account creation for this test. Existing
superadmin created exactly one viewer and one editor in internal account 1,
workspace scope `[1]`. Credentials were random/in-memory and are not retained
here. Normal application login was used, not JWT forgery or impersonation.

Both identities passed these nine live checks (**18/18 total**):

| Check | Result per identity |
|---|---|
| `/auth/me` role/account/workspace | 200, requested role, account 1, `[1]` |
| workspace 1 saved prompt sets | 200 |
| workspace 2 saved prompt sets | 403 |
| workspace 1 GEO overview | 200 |
| workspace 2 GEO overview | 403 |
| workspace 1 GEO history | 200 |
| workspace 2 GEO history | 403 |
| `/auth/users` | 403 |
| workspace list | 200, exactly workspace 1 |

Normal logout returned 200; subsequent `/auth/me` returned 401 for both tokens.
Admin deletion returned 200 for both test-owned accounts and subsequent listing
confirmed each absent. Browser closed. Application audit traces are retained as
normal operational records. No existing user role, business record, publication
opt-in or integration credential changed. No paid scan occurred in this test.

Private safe-field evidence: `/tmp/geo-nonadmin-live.json`; no passwords/tokens.
This demonstrates same-account workspace isolation and admin-route denial for
these actual viewer/editor sessions. It does not establish cross-account live
isolation or editor write permissions; no foreign customer tenant was invented
and no mutation was used to test denied scans. Cross-account offline tests remain
separate evidence. BA sign-off/Gate 2 is not conferred by these checks.
