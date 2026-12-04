"""Opt-in evidence metadata. The workspace stub resolves FKs only; never create it."""
from sqlalchemy import (Column, Integer, String, Boolean, JSON, Table, ForeignKey,
                        UniqueConstraint, CheckConstraint, ForeignKeyConstraint, event, DDL)
from sqlalchemy.orm import declarative_base

Base = declarative_base()
metadata = Base.metadata
Table('workspaces', metadata, Column('id', Integer, primary_key=True))


class Admission(Base):
    __tablename__ = 'bl_fetch_admission'
    workspace_id = Column(Integer, ForeignKey('workspaces.id', ondelete='RESTRICT'), primary_key=True)
    revision = Column(Integer, nullable=False, default=0)


class Job(Base):
    __tablename__ = 'bl_fetch_jobs'
    id = Column(String(36), primary_key=True)
    workspace_id = Column(Integer, ForeignKey('workspaces.id', ondelete='RESTRICT'), nullable=False, index=True)
    actor_id = Column(Integer, nullable=False)
    idempotency_key = Column(String(100), nullable=False)
    payload_digest = Column(String(64), nullable=False)
    source_url = Column(String(2048), nullable=False)
    target_url = Column(String(2048), nullable=False)
    terms_reviewed = Column(Boolean, nullable=False)
    state = Column(String(20), nullable=False, default='queued')
    created_at = Column(Integer, nullable=False)
    updated_at = Column(Integer, nullable=False)
    attempts = Column(Integer, nullable=False, default=0)
    lease_until = Column(Integer, nullable=True)
    reason = Column(String(64), nullable=True)
    __table_args__ = (UniqueConstraint('workspace_id', 'idempotency_key'),
        UniqueConstraint('workspace_id', 'id'),
        CheckConstraint("state IN ('queued','running','succeeded','unverifiable','failed','cancelled')"),
        CheckConstraint('attempts >= 0 AND attempts <= 3'))


class Schedule(Base):
    __tablename__ = 'bl_fetch_schedules'
    id = Column(String(36), primary_key=True)
    workspace_id = Column(Integer, ForeignKey('workspaces.id', ondelete='RESTRICT'), nullable=False, index=True)
    actor_id = Column(Integer, nullable=False)
    source_url = Column(String(2048), nullable=False)
    target_url = Column(String(2048), nullable=False)
    terms_reviewed = Column(Boolean, nullable=False, default=False)
    enabled = Column(Boolean, nullable=False, default=False)
    version = Column(Integer, nullable=False, default=1)
    interval_seconds = Column(Integer, nullable=False, default=86400)
    next_due = Column(Integer, nullable=False, index=True)
    retry_after = Column(Integer, nullable=False, default=0)
    created_at = Column(Integer, nullable=False)
    updated_at = Column(Integer, nullable=False)
    __table_args__ = (CheckConstraint('interval_seconds >= 86400 AND interval_seconds <= 31536000'),
                     CheckConstraint('version >= 1'),)


class Outbox(Base):
    __tablename__ = 'bl_fetch_outbox'
    job_id = Column(String(36), ForeignKey('bl_fetch_jobs.id', ondelete='RESTRICT'), primary_key=True)
    sent_at = Column(Integer, nullable=True)


class Capture(Base):
    __tablename__ = 'bl_fetch_captures'
    id = Column(String(36), primary_key=True)
    job_id = Column(String(36), ForeignKey('bl_fetch_jobs.id', ondelete='RESTRICT'), nullable=False, unique=True)
    workspace_id = Column(Integer, ForeignKey('workspaces.id', ondelete='RESTRICT'), nullable=False, index=True)
    actor_id = Column(Integer, nullable=False)
    stored_at = Column(Integer, nullable=False)
    result = Column(JSON, nullable=False)
    __table_args__ = (ForeignKeyConstraint(['workspace_id', 'job_id'],
        ['bl_fetch_jobs.workspace_id', 'bl_fetch_jobs.id'], ondelete='RESTRICT'),)


def _immutable(*args):
    raise ValueError('immutable_evidence_capture')


event.listen(Capture, 'before_update', _immutable)
event.listen(Capture, 'before_delete', _immutable)
TABLES = [Admission.__table__, Job.__table__, Outbox.__table__, Capture.__table__, Schedule.__table__]

# Enforce append-only storage beyond the ORM (including raw UPDATE/DELETE).
POSTGRES_IMMUTABILITY = '''CREATE OR REPLACE FUNCTION bl_fetch_capture_immutable() RETURNS trigger
LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'immutable_evidence_capture'; END; $$'''
POSTGRES_TRIGGER = '''CREATE TRIGGER bl_fetch_capture_immutable BEFORE UPDATE OR DELETE
ON bl_fetch_captures FOR EACH ROW EXECUTE FUNCTION bl_fetch_capture_immutable()'''
event.listen(Capture.__table__, 'after_create', DDL(POSTGRES_IMMUTABILITY).execute_if(dialect='postgresql'))
event.listen(Capture.__table__, 'after_create', DDL(POSTGRES_TRIGGER).execute_if(dialect='postgresql'))
for operation in ('UPDATE', 'DELETE'):
    event.listen(Capture.__table__, 'after_create', DDL(
        f"CREATE TRIGGER bl_fetch_capture_no_{operation.lower()} BEFORE {operation} ON bl_fetch_captures "
        "BEGIN SELECT RAISE(ABORT, 'immutable_evidence_capture'); END").execute_if(dialect='sqlite'))
