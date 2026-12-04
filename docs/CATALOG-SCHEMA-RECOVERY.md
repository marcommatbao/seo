# Catalog schema recovery

The live Catalog form failure at 2026-12-04T10:33 reports PostgreSQL
`relation bl_catalog_entries does not exist`. This is a backend schema readiness
failure, not a client input error. Jobs migration 009 was verified, but Catalog
005–007 were never applied. Do not ask users to keep filling/retrying the form
until the backend schema is ready.

## Explicit startup recovery

Main operator reviews this patch, confirms the intended existing PostgreSQL
DATABASE_URL and public.workspaces, then sets
`APPLY_BACKLINK_CATALOG_MIGRATION=true` and deploys using `deploy_start.py`.
The flag defaults to false and accepts only literal true/false. No periodic
activation, website fetch or CMS write is involved. No 003 is required by these
metadata migrations. Existing 008 and 009 opt-ins keep their own behavior and
default false; enabled startup order is 005–007, then 008, then 009, then app.main.

Recovery holds a stable transaction advisory lock (78128005007), uses local
5-second lock and 30-second statement timeouts, requires public as the default
schema and validates unqualified workspaces resolves to public.workspaces.
Within one transaction it checks existing Catalog tables, runs the existing
005–007 runner in order, and reads back readiness. Errors stop startup before
application execution, suppress connection details and dispose the engine.
Successful completion emits exactly `catalog005007 schema verified`.

Readiness covers all tables declared by 005/006 and the explicit 007 TABLES,
including catalog references and foreign key targets. It checks model columns,
type affinity/string lengths, nullability, PKs, FKs (including delete behavior),
unique keys and indexes. This is scoped verification, not proof of all constraint
expressions, defaults, triggers or immutable-history semantics. 007's FK metadata
stubs are not migrated. Existing structural mismatches fail; no automatic repair,
seed inventory or reset of defaults/data is performed.

## Operator verification and rollback

Main must confirm the success log and inspect schema on the intended database,
then verify the authenticated Catalog flow against real inventory. Empty inventory
is valid and must not be replaced by fabricated entries. A failure emits a static
error; diagnose with scoped privileged schema inspection before retrying.
After recovery, main may return this one-time flag to false. Application rollback
or flag disable retains tables and existing data; do not drop populated tables.
This patch has only offline fake PostgreSQL and private SQLite verification;
no live database, configuration or deployment was changed by its implementation.
