from sqlalchemy import Column, String, Integer, JSON, DateTime, UniqueConstraint
from sqlalchemy.sql import func
from app.models.database import Base


class GEOEvaluation(Base):
    __tablename__ = 'geo_evaluations'
    id = Column(String(36), primary_key=True)
    account_id = Column(Integer, nullable=False, index=True)
    fingerprint = Column(String(64), nullable=False)
    dataset = Column(JSON, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    __table_args__ = (UniqueConstraint('account_id', 'fingerprint', name='uq_geo_evaluations_dataset'),)


class GEOEvaluationBatch(Base):
    """A source batch may belong to only one report in its account (atomic dedup)."""
    __tablename__ = 'geo_evaluation_batches'
    account_id = Column(Integer, primary_key=True)
    fingerprint = Column(String(64), primary_key=True)
    report_id = Column(String(36), nullable=False, index=True)
