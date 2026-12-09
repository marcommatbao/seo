# Saved GEO prompt sets

GEO Monitor offers a workspace-scoped library beside the scan prompt input.
Enter a name and save the current comma-separated prompts, confirm the save,
then find sets by name or prompt content. Loading replaces **only** the prompt
input; the user must explicitly start a scan. Deletion requires confirmation
and affects only the chosen library entry. Existing monitoring configurations,
scan history, providers, full-scan selection and fees are unaffected.

Vietnamese UI text is a proposal awaiting BA wording review in
`frontend/src/components/geo-prompt-sets/wording.ts`.

## API and storage

- `GET /api/v1/geo/visibility/prompt-sets?workspace_id=…`
- `POST` to the same URL with `{ "name": "…", "prompts": ["…"] }`
- `DELETE /api/v1/geo/visibility/prompt-sets/{id}?workspace_id=…`

All endpoints use the existing authenticated workspace access dependency and
its existing role/access policy. Cross-workspace IDs are not deletable.
Sets use their own `geo_saved_prompt_sets` SQLAlchemy table with UUID IDs,
workspace ID, name and JSON prompt list. The existing import of
`app.models.ai_visibility` before `Base.metadata.create_all` registers the table
on normal application startup. No change to `main.py`, no runtime migration or
production operation was performed for this implementation.

Names are trimmed, nonempty, one line, at most 100 Unicode codepoints.
Sets contain 1–50 prompts, each nonblank and at most 2,000 Unicode codepoints.
Saved-set and scan validators have separate count limits. Scan requests accept at
most 15 prompts (empty lists still allow the existing auto-generation flow).
Loading a saved set preserves every prompt without splitting or truncation. The
UI explains both limits: edit the input to select at most 15 prompts before
scanning a larger set; the saved set remains intact. Previously a scan silently capped
custom lists to 15; oversized requests now fail validation before provider calls.
The 2,000-character bound is explicit shared input validation added by this feature.
Comma-separated input semantics are preserved. Newline separation is not added;
saved prompts reject embedded commas/newlines so load/save roundtrips faithfully.
Duplicate names are allowed; every save creates a distinct entry.

The server commits and refreshes a new row. The frontend additionally reads
back the library and verifies the saved ID, name and prompts before reporting
success. Failed writes/readbacks remain visible as unconfirmed errors. Requests
are uncached and use the existing authenticated fetch wrapper. Component lifetime
abort signals and a workspace key prevent stale responses crossing workspace
changes; serialized mutations prevent old reads overwriting new writes.

## Local verification

No service stack, real database, or external AI provider is needed:

```bash
cd backend
DATABASE_URL=sqlite:///:memory: python3 -m pytest tests/test_geo_prompt_sets.py -q
```

```bash
cd frontend
./node_modules/.bin/tsc src/components/geo-prompt-sets/contracts.ts src/components/geo-prompt-sets/api.ts --rootDir src --outDir /tmp/geo-prompt-tests --module commonjs --target es2020 --skipLibCheck
GEO_TEST_BUILD=/tmp/geo-prompt-tests node --test tests/geo-prompt-sets.test.cjs
npx eslint src/components/geo-prompt-sets src/app/geo-monitor/page.tsx tests/geo-prompt-sets.test.cjs
npx tsc --noEmit --incremental false
```

Backend tests exercise isolated file-backed SQLite sessions and authenticated
route access, persistence readback, cross-workspace denial, validation and deletion, including full persistence of 20/50 prompts, rejection
of 51 saved prompts, and rejection of 16 scan prompts.
Frontend tests cover parsing, search, load roundtrips, limits, write/readback
failures, delete verification and late responses after abort. Layout uses the
existing one-column / `md:grid-cols-2` form grid and wrapping controls. Browser
visual checks at 375/768/1280 remain for integration review; no dev stack was
started for this change.
