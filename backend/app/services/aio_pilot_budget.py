"""Offline pilot budget foundation, USD integer microcost, NOT ACTIVATED.

Caller owns transaction (engine.begin), authentication and workspace guard.
No commits, configuration imports, provider execution or legacy sink protection.
Every mutation locks the period row via UPDATE, including idempotent retries.
"""
import re
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.models.aio_pilot_budget import periods, reservations

MAX_MICROS = 1_000_000_000_000


def micro_usd(value: Decimal) -> int:
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
        raise ValueError('USD requires a finite nonnegative Decimal')
    scaled = value * 1_000_000
    if scaled != scaled.to_integral_value() or scaled > MAX_MICROS:
        raise ValueError('USD precision/range exceeded')
    return int(scaled)


def month_at(now: datetime) -> str:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('Timezone-aware timestamp required')
    return now.astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).strftime('%Y-%m')


def _scope(workspace, month):
    if type(workspace) is not int or workspace <= 0 or not re.fullmatch(r'[0-9]{4}-(0[1-9]|1[0-2])', month):
        raise ValueError('Invalid workspace/month')
    return (periods.c.workspace_id == workspace) & (periods.c.month == month)


def _role(role, admin=False):
    if role not in (('superadmin', 'admin') if admin else ('superadmin', 'admin', 'editor')):
        raise PermissionError('Pilot budget write permission required')


def _key(key):
    if not isinstance(key, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', key):
        raise ValueError('Invalid idempotency key')


def configure(conn, workspace, month, *, role, cap=Decimal('299'), fixed=Decimal('0')):
    """Trusted admin operation. Upsert changes cap/fixed, NEVER usage counters."""
    _role(role, admin=True)
    scope = _scope(workspace, month)
    cap, fixed = micro_usd(cap), micro_usd(fixed)
    if fixed > cap:
        raise ValueError('Fixed costs exceed cap')
    insert = pg_insert if conn.dialect.name == 'postgresql' else sqlite_insert
    conn.execute(insert(periods).values(workspace_id=workspace, month=month, cap=cap, fixed=fixed)
                 .on_conflict_do_nothing(index_elements=['workspace_id', 'month']))
    result = conn.execute(update(periods).where(scope, periods.c.reserved + periods.c.settled + fixed <= cap)
                          .values(cap=cap, fixed=fixed))
    if result.rowcount != 1:
        raise ValueError('Cap below committed costs')


def read(conn, workspace, month):
    row = conn.execute(select(periods).where(_scope(workspace, month))).mappings().first()
    return dict(row) if row else None


def _lock(conn, workspace, month):
    result = conn.execute(update(periods).where(_scope(workspace, month)).values(cap=periods.c.cap))
    if result.rowcount != 1:
        raise ValueError('Budget period not configured')


def reserve(conn, workspace, month, key, amount, *, role):
    _role(role)
    _key(key)
    amount = micro_usd(amount)
    if not amount:
        raise ValueError('Reservation must be positive')
    _lock(conn, workspace, month)
    lookup = (reservations.c.workspace_id == workspace) & (reservations.c.key == key)
    previous = conn.execute(select(reservations).where(lookup)).mappings().first()
    if previous:
        if previous['month'] != month or previous['amount'] != amount:
            raise ValueError('Idempotency payload conflict')
        return dict(previous)
    admitted = conn.execute(update(periods).where(_scope(workspace, month),
        periods.c.fixed + periods.c.reserved + periods.c.settled + amount <= periods.c.cap)
        .values(reserved=periods.c.reserved + amount))
    if admitted.rowcount != 1:
        raise ValueError('Pilot budget exhausted')
    conn.execute(reservations.insert().values(workspace_id=workspace, month=month, key=key,
                                             amount=amount, state='reserved'))
    return dict(conn.execute(select(reservations).where(lookup)).mappings().one())


def reconcile(conn, workspace, key, *, role, outcome, billed=None):
    """uncertain retains full hold; release requires confirmed no charge.

    Settle only known charge <= reserved upper bound; larger invoices need
    operator reconciliation and retain the original hold, never silently debit.
    """
    _role(role)
    _key(key)
    if outcome not in ('uncertain', 'settled', 'released'):
        raise ValueError('Invalid outcome')
    charge = micro_usd(billed) if billed is not None else None
    if (outcome == 'settled' and charge is None) or (outcome != 'settled' and billed is not None):
        raise ValueError('Invalid billed amount')
    lookup = (reservations.c.workspace_id == workspace) & (reservations.c.key == key)
    row = conn.execute(select(reservations).where(lookup)).mappings().first()
    if row is None:
        raise ValueError('Reservation not found')
    _lock(conn, workspace, row['month'])
    row = conn.execute(select(reservations).where(lookup)).mappings().one()
    target_charge = 0 if outcome == 'released' else charge
    if row['state'] in ('settled', 'released'):
        if row['state'] != outcome or row['billed'] != target_charge:
            raise ValueError('Terminal outcome conflict')
        return
    if charge is not None and charge > row['amount']:
        raise ValueError('Charge exceeds reservation; hold retained')
    if outcome != 'uncertain':
        conn.execute(update(periods).where(_scope(workspace, row['month'])).values(
            reserved=periods.c.reserved - row['amount'], settled=periods.c.settled + target_charge))
    conn.execute(update(reservations).where(lookup).values(state=outcome, billed=target_charge))
