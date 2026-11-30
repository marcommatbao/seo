"""Opt-in additive migration; default prints DDL, never opens application DB.
Caller supplies connection and owns transaction. Retain batch history on rollback;
application rollback disables routes, does not drop populated tables.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import postgresql
from app.backlink_catalog.models import metadata


def run_migration(connection):
    metadata.create_all(connection, checkfirst=True)


if __name__ == '__main__':
    for table in metadata.sorted_tables:
        print(str(CreateTable(table).compile(dialect=postgresql.dialect())) + ';')
        for index in sorted(table.indexes, key=lambda i: i.name):
            print(str(CreateIndex(index).compile(dialect=postgresql.dialect())) + ';')
