"""Opt-in catalog metadata: deliberately separate from startup Base.metadata."""
from sqlalchemy import Column, Integer, String, JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import declarative_base

Base = declarative_base()
metadata = Base.metadata


class Revision(Base):
    __tablename__ = 'bl_catalog_revisions'
    workspace_id = Column(Integer, primary_key=True)
    revision = Column(Integer, nullable=False, default=0)


class Batch(Base):
    __tablename__ = 'bl_catalog_batches'
    id = Column(String(36), primary_key=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    actor_id = Column(Integer, nullable=False)
    revision = Column(Integer, nullable=False)
    fingerprint = Column(String(64), nullable=False)
    payload = Column(JSON, nullable=False)
    report = Column(JSON, nullable=False)
    expires_at = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default='preview')
    token = Column(String(64), nullable=True)
    selection = Column(JSON, nullable=True)
    applied_revision = Column(Integer, nullable=True)
    rolled_back_revision = Column(Integer, nullable=True)
    __table_args__ = (UniqueConstraint('workspace_id', 'token'),)


class Entry(Base):
    __tablename__ = 'bl_catalog_entries'
    id = Column(String(36), primary_key=True)
    workspace_id = Column(Integer, nullable=False, index=True)
    platform_id = Column(String(64), nullable=False)
    normalized_url = Column(String(2048), nullable=False)
    batch_id = Column(String(36), ForeignKey('bl_catalog_batches.id', ondelete='RESTRICT'), nullable=False)
    payload = Column(JSON, nullable=False)
    fingerprint = Column(String(64), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    __table_args__ = (UniqueConstraint('workspace_id', 'platform_id'),
                      UniqueConstraint('workspace_id', 'normalized_url'))


class Reference(Base):
    """Future integrations must register references here (no workflow wired yet)."""
    __tablename__ = 'bl_catalog_references'
    id = Column(String(36), primary_key=True)
    entry_id = Column(String(36), ForeignKey('bl_catalog_entries.id', ondelete='RESTRICT'), nullable=False, index=True)
    owner_key = Column(String(100), nullable=False)


class Audit(Base):
    __tablename__ = 'bl_catalog_audit'
    id = Column(String(36), primary_key=True)
    batch_id = Column(String(36), ForeignKey('bl_catalog_batches.id', ondelete='RESTRICT'), nullable=False, index=True)
    workspace_id = Column(Integer, nullable=False)
    actor_id = Column(Integer, nullable=False)
    action = Column(String(20), nullable=False)
    revision = Column(Integer, nullable=False)
    created_at = Column(Integer, nullable=False)
