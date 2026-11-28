"""Default prints PostgreSQL DDL only. Operator supplies connection to apply.
Dry run: cd backend && python3 migrations/002_aio_pilot_budget.py
Rollback before use only: drop reservations then periods; retain used ledgers.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import postgresql
from app.models.aio_pilot_budget import metadata


def run_migration(connection):
    metadata.create_all(connection, checkfirst=True)


if __name__ == '__main__':
    for table in metadata.sorted_tables:
        print(str(CreateTable(table).compile(dialect=postgresql.dialect())) + ';')
