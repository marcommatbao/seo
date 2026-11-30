"""Opt-in brand DDL only by default; caller supplies connection/transaction.
Rollback application wiring, retain snapshots/audit; no destructive downgrade.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import postgresql
from app.backlink_catalog.brand_models import metadata


def run_migration(connection):
    metadata.create_all(connection, checkfirst=True)


if __name__ == '__main__':
    for table in metadata.sorted_tables:
        print(str(CreateTable(table).compile(dialect=postgresql.dialect())) + ';')
