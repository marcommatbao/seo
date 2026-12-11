"""Additive M4 table; default mode prints DDL only, never connects.

Existing startup imports content_planner before Base.metadata.create_all, so the
normal deployment path registers this table without modifying existing tables.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import postgresql
from app.geo_evaluations.models import GEOEvaluation  # noqa: F401
from app.models.article import Article  # noqa: F401 — FK metadata only
from app.models.auth import User  # noqa: F401 — FK metadata only
from app.models.content_planner import CPMeasurementBaseline


def run_migration(connection):
    CPMeasurementBaseline.__table__.create(connection, checkfirst=True)


if __name__ == '__main__':
    table = CPMeasurementBaseline.__table__
    print(str(CreateTable(table).compile(dialect=postgresql.dialect())) + ';')
    for index in table.indexes:
        print(str(CreateIndex(index).compile(dialect=postgresql.dialect())) + ';')
