"""Opt-in metadata. External table copies resolve FKs, never migrate those copies."""
from sqlalchemy import Column, Integer, String, JSON, ForeignKeyConstraint, CheckConstraint, UniqueConstraint, event
from sqlalchemy.orm import declarative_base
from .models import Entry, Reference
from .brand_models import BrandSnapshot

Base = declarative_base()
metadata = Base.metadata
for table in (Entry.__table__, Reference.__table__, BrandSnapshot.__table__):
    table.to_metadata(metadata)


class DraftCurrent(Base):
    __tablename__ = 'bl_draft_current'
    id = Column(String(36), primary_key=True)
    workspace_id = Column(Integer, nullable=False)
    version = Column(Integer, nullable=False)
    sequence = Column(Integer, nullable=False)
    decision = Column(String(16), nullable=False)
    __table_args__ = (UniqueConstraint('workspace_id', 'id'), CheckConstraint('workspace_id > 0 AND version > 0 AND sequence > 0'), CheckConstraint("decision IN ('draft', 'approved', 'rejected')"))


class DraftRevision(Base):
    __tablename__ = 'bl_draft_revisions'
    pack_id = Column(String(36), primary_key=True)
    version = Column(Integer, primary_key=True)
    workspace_id = Column(Integer, nullable=False)
    entry_id = Column(String(36), nullable=False)
    entry_version = Column(Integer, nullable=False)
    entry_digest = Column(String(64), nullable=False)
    brand_version = Column(Integer, nullable=False)
    reference_id = Column(String(36), nullable=False)
    content = Column(JSON, nullable=False)
    digest = Column(String(64), nullable=False)
    actor_id = Column(Integer, nullable=False)
    created_at = Column(Integer, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(['workspace_id', 'pack_id'], ['bl_draft_current.workspace_id', 'bl_draft_current.id'], ondelete='RESTRICT'),
        ForeignKeyConstraint(['workspace_id', 'brand_version'], ['bl_brand_snapshots.workspace_id', 'bl_brand_snapshots.version'], ondelete='RESTRICT'),
        ForeignKeyConstraint(['entry_id'], ['bl_catalog_entries.id'], ondelete='RESTRICT'),
        ForeignKeyConstraint(['reference_id'], ['bl_catalog_references.id'], ondelete='RESTRICT'),
        CheckConstraint('version > 0 AND entry_version > 0 AND brand_version > 0 AND actor_id > 0'))


class DraftEvent(Base):
    __tablename__ = 'bl_draft_events'
    pack_id = Column(String(36), primary_key=True)
    sequence = Column(Integer, primary_key=True)
    version = Column(Integer, nullable=False)
    workspace_id = Column(Integer, nullable=False)
    actor_id = Column(Integer, nullable=False)
    created_at = Column(Integer, nullable=False)
    token = Column(String(64), nullable=True)
    request_digest = Column(String(64), nullable=False)
    payload = Column(JSON, nullable=False)
    __table_args__ = (UniqueConstraint('pack_id', 'token'),
        ForeignKeyConstraint(['pack_id', 'version'], ['bl_draft_revisions.pack_id', 'bl_draft_revisions.version'], ondelete='RESTRICT'),
        CheckConstraint('sequence > 0 AND version > 0 AND workspace_id > 0 AND actor_id > 0'))


def immutable(mapper, connection, target):
    raise ValueError('draft_history_is_immutable')


for model in (DraftRevision, DraftEvent):
    event.listen(model, 'before_update', immutable)
    event.listen(model, 'before_delete', immutable)

TABLES = [DraftCurrent.__table__, DraftRevision.__table__, DraftEvent.__table__]
