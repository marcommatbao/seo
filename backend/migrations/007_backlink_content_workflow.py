"""Additive opt-in DDL; requires catalog 005 and brand 006. No connection default."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import postgresql
from app.backlink_catalog.draft_models import metadata, TABLES


def run_migration(connection):
    metadata.create_all(connection, tables=TABLES, checkfirst=True)


if __name__ == '__main__':
    for table in TABLES:
        print(str(CreateTable(table).compile(dialect=postgresql.dialect())) + ';')
