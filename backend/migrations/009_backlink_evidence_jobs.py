"""Opt-in additive tables only. No config, DB connection, boot hook or downgrade.

Call run_migration(connection) explicitly after reviewing printed PostgreSQL DDL.
The external workspaces stub is never created/modified by this migration.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import inspect
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import postgresql
from app.backlink_catalog.fetch_models import metadata, TABLES, POSTGRES_IMMUTABILITY, POSTGRES_TRIGGER


def run_migration(connection):
    if not inspect(connection).has_table('workspaces'):
        raise ValueError('evidence_requires_existing_workspaces')
    metadata.create_all(connection, tables=TABLES, checkfirst=True)


if __name__ == '__main__':
    for table in TABLES:
        print(str(CreateTable(table).compile(dialect=postgresql.dialect())) + ';')
        for index in sorted(table.indexes, key=lambda i: i.name):
            print(str(CreateIndex(index).compile(dialect=postgresql.dialect())) + ';')
    print(POSTGRES_IMMUTABILITY + ';')
    print(POSTGRES_TRIGGER + ';')
