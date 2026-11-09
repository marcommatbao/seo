"""
GenSeo AI — Local SEO Models  ★  Module 10
=============================================
10A: GBP Manager  |  10B: Local Rank (Geo-grid)
10C: NAP Monitor  |  10D: Local Schema Generator
"""

from __future__ import annotations

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean,
    DateTime, ForeignKey, JSON, func,
)
from app.models.database import Base


# ═══════════════════════════════════════════════════════════════
# 10A — Google Business Profile (GBP)
# ═══════════════════════════════════════════════════════════════

class GBPProfile(Base):
    """Google Business Profile linked to a workspace."""
    __tablename__ = "gbp_profiles"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    business_name = Column(String(255), nullable=False)
    gbp_account_id = Column(String(100))
    gbp_location_id = Column(String(100))
    place_id = Column(String(100))
    address = Column(Text)
    phone = Column(String(50))
    website = Column(String(500))
    category = Column(String(200))
    latitude = Column(Float)
    longitude = Column(Float)
    # Metrics snapshot
    total_reviews = Column(Integer, default=0)
    average_rating = Column(Float, default=0.0)
    total_photos = Column(Integer, default=0)
    impressions_search = Column(Integer, default=0)
    impressions_maps = Column(Integer, default=0)
    clicks_website = Column(Integer, default=0)
    clicks_phone = Column(Integer, default=0)
    clicks_directions = Column(Integer, default=0)
    last_synced_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class GBPReview(Base):
    """Individual review on GBP."""
    __tablename__ = "gbp_reviews"

    id = Column(Integer, primary_key=True, index=True)
    gbp_profile_id = Column(Integer, ForeignKey("gbp_profiles.id"), nullable=False)
    review_id = Column(String(200), unique=True)
    reviewer_name = Column(String(200))
    rating = Column(Integer)  # 1-5
    comment = Column(Text)
    reply = Column(Text)
    ai_suggested_reply = Column(Text)
    reply_status = Column(String(20), default="pending")  # pending, replied, skipped
    created_at = Column(DateTime)
    replied_at = Column(DateTime)


class GBPPost(Base):
    """Scheduled/published GBP posts."""
    __tablename__ = "gbp_posts"

    id = Column(Integer, primary_key=True, index=True)
    gbp_profile_id = Column(Integer, ForeignKey("gbp_profiles.id"), nullable=False)
    post_type = Column(String(30))  # update, event, offer, product
    title = Column(String(300))
    content = Column(Text)
    image_url = Column(String(500))
    cta_type = Column(String(30))   # learn_more, book, order, call, shop
    cta_url = Column(String(500))
    # Event / Offer fields
    event_start = Column(DateTime)
    event_end = Column(DateTime)
    offer_code = Column(String(50))
    offer_terms = Column(Text)
    # Status
    status = Column(String(20), default="draft")  # draft, scheduled, published, failed
    scheduled_at = Column(DateTime)
    published_at = Column(DateTime)
    gbp_post_id = Column(String(200))
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 10B — Local Rank Tracker (Geo-grid)
# ═══════════════════════════════════════════════════════════════

class LocalRankGrid(Base):
    """Geo-grid configuration: defines grid of check points around the business."""
    __tablename__ = "local_rank_grids"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    keyword = Column(String(300), nullable=False)
    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)
    grid_size = Column(Integer, default=5)   # 5×5 = 25 points
    radius_km = Column(Float, default=5.0)   # Search radius
    check_frequency = Column(String(20), default="weekly")  # daily, weekly, monthly
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())


class LocalRankPoint(Base):
    """Individual rank check result for one geo-grid point."""
    __tablename__ = "local_rank_points"

    id = Column(Integer, primary_key=True, index=True)
    grid_id = Column(Integer, ForeignKey("local_rank_grids.id"), nullable=False)
    point_lat = Column(Float, nullable=False)
    point_lng = Column(Float, nullable=False)
    point_label = Column(String(100))         # e.g. "Quận 1", "Hoàn Kiếm"
    rank_local_pack = Column(Integer)         # Position in Maps Pack (1-3, or null)
    rank_organic = Column(Integer)            # Organic position
    competitor_1_name = Column(String(200))
    competitor_1_rank = Column(Integer)
    competitor_2_name = Column(String(200))
    competitor_2_rank = Column(Integer)
    serp_features = Column(JSON)              # featured_snippet, paa, etc.
    checked_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 10C — NAP Consistency Monitor
# ═══════════════════════════════════════════════════════════════

class NAPProfile(Base):
    """Canonical NAP (Name/Address/Phone) for a business."""
    __tablename__ = "nap_profiles"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    business_name = Column(String(255), nullable=False)
    address = Column(Text, nullable=False)
    phone = Column(String(50), nullable=False)
    website = Column(String(500))
    citation_score = Column(Float, default=0.0)  # 0-100
    total_citations = Column(Integer, default=0)
    consistent_count = Column(Integer, default=0)
    inconsistent_count = Column(Integer, default=0)
    missing_count = Column(Integer, default=0)
    last_checked_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())


class NAPCitation(Base):
    """NAP listing found on a specific directory/platform."""
    __tablename__ = "nap_citations"

    id = Column(Integer, primary_key=True, index=True)
    nap_profile_id = Column(Integer, ForeignKey("nap_profiles.id"), nullable=False)
    directory_name = Column(String(100), nullable=False)  # Google, Bing, Foursquare, Zalo, FB
    directory_url = Column(String(500))
    listing_url = Column(String(500))
    found_name = Column(String(255))
    found_address = Column(Text)
    found_phone = Column(String(50))
    found_website = Column(String(500))
    name_match = Column(Boolean, default=False)
    address_match = Column(Boolean, default=False)
    phone_match = Column(Boolean, default=False)
    status = Column(String(20), default="unchecked")   # consistent, inconsistent, missing, unchecked
    fix_suggestion = Column(Text)
    last_checked_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())


# ═══════════════════════════════════════════════════════════════
# 10D — Local Schema Generator
# ═══════════════════════════════════════════════════════════════

class LocalSchema(Base):
    """Generated LocalBusiness JSON-LD schema markup."""
    __tablename__ = "local_schemas"

    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)
    schema_type = Column(String(100), nullable=False)  # LocalBusiness, Restaurant, MedicalSpa, ITService...
    business_name = Column(String(255))
    description = Column(Text)
    address_json = Column(JSON)           # PostalAddress
    geo_json = Column(JSON)               # GeoCoordinates
    opening_hours = Column(JSON)          # List of OpeningHoursSpecification
    price_range = Column(String(10))      # $, $$, $$$, $$$$
    phone = Column(String(50))
    website = Column(String(500))
    image_urls = Column(JSON)
    service_area = Column(JSON)           # For multi-location: GeoShape/AdministrativeArea
    additional_properties = Column(JSON)  # menu, hasMap, paymentAccepted, etc.
    generated_jsonld = Column(Text)       # The final JSON-LD output
    wp_post_id = Column(Integer)          # If injected into WP
    injected_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
