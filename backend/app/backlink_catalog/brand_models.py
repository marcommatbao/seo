"""Separate opt-in metadata: importing brand routes cannot change migration 005."""
from sqlalchemy import (Column, Integer, JSON, String, CheckConstraint, event,
                        ForeignKeyConstraint)
from sqlalchemy.orm import declarative_base

Base = declarative_base()
metadata = Base.metadata


class BrandSnapshot(Base):
    __tablename__ = 'bl_brand_snapshots'
    workspace_id = Column(Integer, primary_key=True)
    version = Column(Integer, primary_key=True)
    actor_id = Column(Integer, nullable=False)
    created_at = Column(Integer, nullable=False)
    profile = Column(JSON, nullable=False)
    __table_args__ = (CheckConstraint('workspace_id > 0'), CheckConstraint('version > 0'),
                      CheckConstraint('actor_id > 0'))


class BrandCurrent(Base):
    __tablename__ = 'bl_brand_current'
    workspace_id = Column(Integer, primary_key=True)
    version = Column(Integer, nullable=False)
    __table_args__ = (CheckConstraint('workspace_id > 0'), CheckConstraint('version > 0'),
        ForeignKeyConstraint(['workspace_id', 'version'],
            ['bl_brand_snapshots.workspace_id', 'bl_brand_snapshots.version'], ondelete='RESTRICT'))


class BrandAudit(Base):
    __tablename__ = 'bl_brand_audit'
    workspace_id = Column(Integer, primary_key=True)
    version = Column(Integer, primary_key=True)
    actor_id = Column(Integer, nullable=False)
    created_at = Column(Integer, nullable=False)
    action = Column(String(16), nullable=False)
    __table_args__ = (CheckConstraint("action IN ('create', 'update')"),
        CheckConstraint('actor_id > 0'),
        ForeignKeyConstraint(['workspace_id', 'version'],
            ['bl_brand_snapshots.workspace_id', 'bl_brand_snapshots.version'], ondelete='RESTRICT'))


def immutable(mapper, connection, target):
    raise ValueError('brand_history_is_immutable')


# Protect supported ORM use as well as the append-only service/API. Direct SQL
# administration remains a privileged operation, outside this application API.
for model in (BrandSnapshot, BrandAudit):
    event.listen(model, 'before_update', immutable)
    event.listen(model, 'before_delete', immutable)
