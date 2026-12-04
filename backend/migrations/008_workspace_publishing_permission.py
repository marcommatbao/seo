"""Opt-in additive DDL. Run explicitly BEFORE deploying ORM consumers.

No database/config import, automatic application, true backfill or downgrade.
Caller supplies a connection and owns the transaction. CLI prints PostgreSQL DDL.
"""
from sqlalchemy import inspect, text

DDL = "ALTER TABLE workspaces ADD COLUMN publishing_enabled BOOLEAN NOT NULL DEFAULT false"


def run_migration(connection, schema=None):
    if "publishing_enabled" not in {c["name"] for c in inspect(connection).get_columns("workspaces", schema=schema)}:
        if schema not in (None, 'public'):
            raise ValueError('Unsupported publication schema')
        connection.execute(text(DDL if schema is None else DDL.replace(
            'ALTER TABLE workspaces', 'ALTER TABLE public.workspaces')))


if __name__ == "__main__":
    print(DDL.replace("ADD COLUMN", "ADD COLUMN IF NOT EXISTS") + ";")
