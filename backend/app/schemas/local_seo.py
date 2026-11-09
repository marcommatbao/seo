"""
GenSeo AI — Local SEO Schemas  ★  Module 10
=============================================
Pydantic schemas for 10A-10D.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════════
# 10A — GBP Manager
# ═══════════════════════════════════════════════════════════════

class GBPProfileCreate(BaseModel):
    workspace_id: int
    business_name: str
    gbp_account_id: Optional[str] = None
    gbp_location_id: Optional[str] = None
    place_id: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    category: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class GBPProfileOut(GBPProfileCreate):
    id: int
    total_reviews: int = 0
    average_rating: float = 0.0
    total_photos: int = 0
    impressions_search: int = 0
    impressions_maps: int = 0
    clicks_website: int = 0
    clicks_phone: int = 0
    clicks_directions: int = 0
    last_synced_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class GBPReviewOut(BaseModel):
    id: int
    reviewer_name: Optional[str] = None
    rating: int = 5
    comment: Optional[str] = None
    reply: Optional[str] = None
    ai_suggested_reply: Optional[str] = None
    reply_status: str = "pending"
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class GBPReviewReply(BaseModel):
    reply_text: str

class GBPPostCreate(BaseModel):
    gbp_profile_id: int
    post_type: str = "update"
    title: Optional[str] = None
    content: str
    image_url: Optional[str] = None
    cta_type: Optional[str] = None
    cta_url: Optional[str] = None
    event_start: Optional[datetime] = None
    event_end: Optional[datetime] = None
    offer_code: Optional[str] = None
    offer_terms: Optional[str] = None
    scheduled_at: Optional[datetime] = None

class GBPPostOut(GBPPostCreate):
    id: int
    status: str = "draft"
    published_at: Optional[datetime] = None
    gbp_post_id: Optional[str] = None
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class GBPMetricsOut(BaseModel):
    impressions_search: int = 0
    impressions_maps: int = 0
    clicks_website: int = 0
    clicks_phone: int = 0
    clicks_directions: int = 0
    total_reviews: int = 0
    average_rating: float = 0.0
    total_photos: int = 0
    reviews_this_month: int = 0
    avg_response_time_hours: Optional[float] = None


# ═══════════════════════════════════════════════════════════════
# 10B — Local Rank Tracker (Geo-grid)
# ═══════════════════════════════════════════════════════════════

class GeoGridCreate(BaseModel):
    workspace_id: int
    keyword: str
    center_lat: float
    center_lng: float
    grid_size: int = Field(default=5, ge=3, le=9)
    radius_km: float = Field(default=5.0, ge=1.0, le=50.0)
    check_frequency: str = "weekly"

class GeoGridOut(GeoGridCreate):
    id: int
    is_active: bool = True
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class GeoGridPointOut(BaseModel):
    id: int
    point_lat: float
    point_lng: float
    point_label: Optional[str] = None
    rank_local_pack: Optional[int] = None
    rank_organic: Optional[int] = None
    competitor_1_name: Optional[str] = None
    competitor_1_rank: Optional[int] = None
    competitor_2_name: Optional[str] = None
    competitor_2_rank: Optional[int] = None
    checked_at: Optional[datetime] = None
    # Derived
    color: str = "#22c55e"   # For heat map: green(1-3), yellow(4-7), orange(8-15), red(16+)
    class Config:
        from_attributes = True

class GeoGridHeatMap(BaseModel):
    grid_id: int
    keyword: str
    center_lat: float
    center_lng: float
    grid_size: int
    radius_km: float
    points: list[GeoGridPointOut]
    avg_local_pack_rank: Optional[float] = None
    avg_organic_rank: Optional[float] = None
    coverage_local_pack_pct: float = 0.0  # % of points in Local Pack


# ═══════════════════════════════════════════════════════════════
# 10C — NAP Consistency Monitor
# ═══════════════════════════════════════════════════════════════

class NAPProfileCreate(BaseModel):
    workspace_id: int
    business_name: str
    address: str
    phone: str
    website: Optional[str] = None

class NAPProfileOut(NAPProfileCreate):
    id: int
    citation_score: float = 0.0
    total_citations: int = 0
    consistent_count: int = 0
    inconsistent_count: int = 0
    missing_count: int = 0
    last_checked_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class NAPCitationOut(BaseModel):
    id: int
    directory_name: str
    directory_url: Optional[str] = None
    listing_url: Optional[str] = None
    found_name: Optional[str] = None
    found_address: Optional[str] = None
    found_phone: Optional[str] = None
    name_match: bool = False
    address_match: bool = False
    phone_match: bool = False
    status: str = "unchecked"
    fix_suggestion: Optional[str] = None
    last_checked_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class NAPCheckResult(BaseModel):
    citation_score: float
    total: int
    consistent: int
    inconsistent: int
    missing: int
    citations: list[NAPCitationOut]


# ═══════════════════════════════════════════════════════════════
# 10D — Local Schema Generator
# ═══════════════════════════════════════════════════════════════

class LocalSchemaCreate(BaseModel):
    workspace_id: int
    schema_type: str = "LocalBusiness"
    business_name: str
    description: Optional[str] = None
    address_json: Optional[dict] = None
    geo_json: Optional[dict] = None
    opening_hours: Optional[list] = None
    price_range: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    image_urls: Optional[list] = None
    service_area: Optional[dict] = None
    additional_properties: Optional[dict] = None

class LocalSchemaOut(LocalSchemaCreate):
    id: int
    generated_jsonld: Optional[str] = None
    wp_post_id: Optional[int] = None
    injected_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

SUPPORTED_SCHEMA_TYPES = [
    "LocalBusiness", "Restaurant", "BarOrPub", "CafeOrCoffeeShop",
    "MedicalSpa", "DaySpa", "HealthAndBeautyBusiness",
    "Dentist", "MedicalClinic", "Pharmacy",
    "RealEstateAgent", "InsuranceAgency",
    "LegalService", "AccountingService",
    "AutoRepair", "AutoDealer",
    "GymOrFitnessCenter", "SportsActivityLocation",
    "ITService", "TechCompany", "ProfessionalService",
    "Store", "ShoppingCenter", "ClothingStore",
    "Hotel", "LodgingBusiness",
    "EducationalOrganization", "School",
]
