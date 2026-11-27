"""
GenSeo AI — Conversion Config Model
====================================
Per-workspace conversion value configuration for ROI estimation.
"""

from __future__ import annotations
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, Float, String, DateTime
from app.models.database import Base


class ConversionConfig(Base):
    """Per-workspace conversion value settings."""
    __tablename__ = "conversion_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    workspace_id = Column(Integer, nullable=False, unique=True, index=True)

    # Value per conversion type (VND)
    value_per_lead = Column(Float, default=500_000, comment="500K đ / lead")
    value_per_sale = Column(Float, default=2_000_000, comment="2M đ / sale")
    value_per_signup = Column(Float, default=200_000, comment="200K đ / signup")
    value_per_pageview = Column(Float, default=500, comment="500 đ / pageview (brand awareness)")

    # Close rate: % of leads that become customers
    close_rate = Column(Float, default=0.3, comment="30% leads → customers")

    currency = Column(String(10), default="VND")

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))
