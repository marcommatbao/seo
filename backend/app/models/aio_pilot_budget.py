"""Visibility pilot-only tables. Pure metadata: importing never opens a database.

Explicit migration registration; deliberately not attached to startup create_all.
"""
from sqlalchemy import (MetaData, Table, Column, Integer, BigInteger, String,
                        CheckConstraint, ForeignKeyConstraint)

metadata = MetaData()
periods = Table(
    'aio_pilot_budget_periods', metadata,
    Column('workspace_id', Integer, primary_key=True),
    Column('month', String(7), primary_key=True),
    Column('cap', BigInteger, nullable=False),
    Column('fixed', BigInteger, nullable=False),
    Column('reserved', BigInteger, nullable=False, server_default='0'),
    Column('settled', BigInteger, nullable=False, server_default='0'),
    CheckConstraint('workspace_id > 0'),
    CheckConstraint('cap >= 0 AND fixed >= 0 AND reserved >= 0 AND settled >= 0'),
    CheckConstraint('fixed + reserved + settled <= cap'),
)
reservations = Table(
    'aio_pilot_budget_reservations', metadata,
    Column('workspace_id', Integer, primary_key=True),
    Column('key', String(80), primary_key=True),
    Column('month', String(7), nullable=False),
    Column('amount', BigInteger, nullable=False),
    Column('state', String(16), nullable=False),
    Column('billed', BigInteger),
    ForeignKeyConstraint(['workspace_id', 'month'],
                         ['aio_pilot_budget_periods.workspace_id', 'aio_pilot_budget_periods.month']),
    CheckConstraint('amount > 0'),
    CheckConstraint("state IN ('reserved', 'uncertain', 'settled', 'released')"),
    CheckConstraint("(state IN ('reserved', 'uncertain') AND billed IS NULL) OR "
                    "(state = 'settled' AND billed >= 0 AND billed <= amount) OR "
                    "(state = 'released' AND billed = 0)"),
)
