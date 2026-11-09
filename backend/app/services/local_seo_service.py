"""
GenSeo AI — Local SEO Service  ★  Module 10
=============================================
10A: GBP Manager  |  10B: Geo-grid Rank
10C: NAP Monitor  |  10D: Schema Generator
"""

from __future__ import annotations

import json
import logging
import math
from typing import NoReturn, Optional

from fastapi import HTTPException

logger = logging.getLogger(__name__)


def _not_available(message: str) -> NoReturn:
    """Raise a consistent 'not yet built' response for Local SEO sub-features
    that have no real external API integration wired up yet (GBP, geo-grid
    rank checking, NAP consistency crawling). Product decision 2026-07-08:
    these ship as an honest "Sắp ra mắt" state instead of fabricated data —
    see frontend/src/app/local-seo/page.tsx.
    """
    raise HTTPException(
        status_code=501,
        detail={"available": False, "message": message},
    )


# ═══════════════════════════════════════════════════════════════
# 10A — GBP Manager Service
# ═══════════════════════════════════════════════════════════════

class GBPService:
    """Google Business Profile management."""

    @staticmethod
    async def sync_profile(profile_id: int, db) -> dict:
        """Sync GBP data via Google My Business API.

        NOT YET IMPLEMENTED — no Google Business Profile API OAuth/credentials
        are configured in this workspace. Do not fabricate a "synced" result.
        """
        from app.models.local_seo import GBPProfile
        profile = db.query(GBPProfile).filter(GBPProfile.id == profile_id).first()
        if not profile:
            return {"error": "Profile not found"}

        logger.info("🏢 GBP sync requested for '%s' — feature not yet available", profile.business_name)
        _not_available("Đồng bộ Google Business Profile — tính năng đang phát triển, cần tích hợp GBP API thật.")

    @staticmethod
    async def generate_review_reply(review_comment: str, rating: int, business_name: str) -> str:
        """AI-generate a review reply."""
        try:
            from app.config import get_settings
            s = get_settings()
            if not s.GEMINI_API_KEY:
                return _default_review_reply(rating)

            from app.core.gemini import get_gemini_model
            model = get_gemini_model(json_mode=False)

            prompt = (
                f"Bạn là chủ doanh nghiệp '{business_name}'. "
                f"Khách hàng để lại review {rating}/5 sao:\n"
                f'"{review_comment}"\n\n'
                "Hãy viết reply chuyên nghiệp, thân thiện, ngắn gọn (2-3 câu) bằng Tiếng Việt. "
                f"{'Cảm ơn và mời quay lại.' if rating >= 4 else 'Xin lỗi và cam kết cải thiện.'}"
            )
            resp = model.generate_content(prompt)
            return resp.text.strip()
        except Exception as e:
            logger.warning("AI review reply failed: %s", e)
            return _default_review_reply(rating)

    @staticmethod
    async def generate_gbp_post(profile_id: int, post_type: str, topic: str, db) -> dict:
        """AI-generate a GBP post."""
        from app.models.local_seo import GBPProfile
        profile = db.query(GBPProfile).filter(GBPProfile.id == profile_id).first()
        if not profile:
            return {"error": "Profile not found"}

        try:
            from app.config import get_settings
            s = get_settings()
            if not s.GEMINI_API_KEY:
                return {"content": f"[{post_type}] {topic} — {profile.business_name}", "title": topic}

            from app.core.gemini import get_gemini_model
            model = get_gemini_model(json_mode=True)

            prompt = (
                f"Viết bài Google Business Profile loại '{post_type}' cho '{profile.business_name}' "
                f"(ngành: {profile.category or 'general'}).\n"
                f"Chủ đề: {topic}\n\n"
                "Output JSON: {\"title\": \"...\", \"content\": \"...\"}\n"
                "Content tối đa 300 từ, Tiếng Việt, hấp dẫn và SEO-friendly."
            )
            resp = model.generate_content(prompt)
            text = resp.text.strip()
            if text.startswith("```"):
                text = text.split("```")[1].replace("json", "", 1).strip()
            return json.loads(text)
        except Exception as e:
            logger.warning("AI GBP post generation failed: %s", e)
            return {"title": topic, "content": f"Tin mới từ {profile.business_name}: {topic}"}

    @staticmethod
    def get_metrics(profile_id: int, db) -> dict:
        """Get GBP performance metrics."""
        from app.models.local_seo import GBPProfile, GBPReview
        profile = db.query(GBPProfile).filter(GBPProfile.id == profile_id).first()
        if not profile:
            return {}
        return {
            "impressions_search": profile.impressions_search or 0,
            "impressions_maps": profile.impressions_maps or 0,
            "clicks_website": profile.clicks_website or 0,
            "clicks_phone": profile.clicks_phone or 0,
            "clicks_directions": profile.clicks_directions or 0,
            "total_reviews": profile.total_reviews or 0,
            "average_rating": profile.average_rating or 0.0,
            "total_photos": profile.total_photos or 0,
            "reviews_this_month": 0,
            "avg_response_time_hours": None,
        }


def _default_review_reply(rating: int) -> str:
    if rating >= 4:
        return "Cảm ơn bạn đã dành thời gian đánh giá! Chúng tôi rất vui khi bạn hài lòng. Hẹn gặp lại!"
    return "Cảm ơn bạn đã phản hồi. Chúng tôi xin lỗi về trải nghiệm chưa tốt và sẽ cải thiện ngay."


# ═══════════════════════════════════════════════════════════════
# 10B — Local Rank Tracker (Geo-grid) Service
# ═══════════════════════════════════════════════════════════════

class GeoGridService:
    """Geo-grid local rank tracking with heat map."""

    @staticmethod
    def generate_grid_points(center_lat: float, center_lng: float,
                             grid_size: int = 5, radius_km: float = 5.0) -> list[dict]:
        """Generate a grid of points around the center location."""
        points = []
        step = (radius_km * 2) / (grid_size - 1) if grid_size > 1 else 0
        km_per_lat = 111.0
        km_per_lng = 111.0 * math.cos(math.radians(center_lat))

        start_lat = center_lat - (radius_km / km_per_lat)
        start_lng = center_lng - (radius_km / km_per_lng)

        for row in range(grid_size):
            for col in range(grid_size):
                lat = start_lat + (row * step / km_per_lat)
                lng = start_lng + (col * step / km_per_lng)
                points.append({
                    "point_lat": round(lat, 6),
                    "point_lng": round(lng, 6),
                    "point_label": f"R{row+1}C{col+1}",
                    "row": row,
                    "col": col,
                })
        return points

    @staticmethod
    async def check_rank_at_point(keyword: str, lat: float, lng: float,
                                   business_name: str = None) -> dict:
        """Check local rank at a specific geographic point.

        NOT YET IMPLEMENTED — no DataForSEO SERP / Google Maps API credentials
        are configured. Do not fabricate rank numbers or silently write nulls
        that look like a completed (but empty) check.
        """
        logger.info("📍 Geo-grid rank check requested for '%s' at (%.4f, %.4f) — feature not yet available", keyword, lat, lng)
        _not_available("Kiểm tra thứ hạng local pack theo lưới toạ độ — tính năng đang phát triển, cần tích hợp DataForSEO/Google Maps API thật.")

    @staticmethod
    def rank_to_color(rank: Optional[int]) -> str:
        """Convert rank to heat map color."""
        if rank is None:
            return "#6b7280"   # gray — not found
        if rank <= 3:
            return "#22c55e"   # green — Local Pack
        if rank <= 7:
            return "#eab308"   # yellow — page 1
        if rank <= 15:
            return "#f97316"   # orange — page 2
        return "#ef4444"       # red — poor


# ═══════════════════════════════════════════════════════════════
# 10C — NAP Consistency Monitor Service
# ═══════════════════════════════════════════════════════════════

# 50+ directories to check
DIRECTORIES = [
    {"name": "Google Business", "url": "https://business.google.com", "priority": "critical"},
    {"name": "Bing Places", "url": "https://www.bingplaces.com", "priority": "high"},
    {"name": "Apple Maps", "url": "https://mapsconnect.apple.com", "priority": "high"},
    {"name": "Facebook", "url": "https://facebook.com", "priority": "critical"},
    {"name": "Zalo Business", "url": "https://zalo.me", "priority": "high"},
    {"name": "Foursquare", "url": "https://foursquare.com", "priority": "medium"},
    {"name": "Yelp", "url": "https://yelp.com", "priority": "medium"},
    {"name": "TripAdvisor", "url": "https://tripadvisor.com", "priority": "medium"},
    {"name": "Yellow Pages VN", "url": "https://yp.vn", "priority": "medium"},
    {"name": "Hotfrog", "url": "https://hotfrog.vn", "priority": "low"},
    {"name": "Trustpilot", "url": "https://trustpilot.com", "priority": "medium"},
    {"name": "Grab", "url": "https://grab.com", "priority": "medium"},
    {"name": "Shopee", "url": "https://shopee.vn", "priority": "medium"},
    {"name": "Tiki", "url": "https://tiki.vn", "priority": "low"},
    {"name": "Waze", "url": "https://waze.com", "priority": "low"},
    {"name": "HERE Maps", "url": "https://here.com", "priority": "low"},
    {"name": "TomTom", "url": "https://tomtom.com", "priority": "low"},
    {"name": "Vietnam Business", "url": "https://vietnambusiness.tv", "priority": "low"},
    {"name": "DiaChiMuaSam.com", "url": "https://diachimuasam.com", "priority": "low"},
    {"name": "CocCoc", "url": "https://coccoc.com", "priority": "medium"},
]


class NAPService:
    """NAP (Name/Address/Phone) consistency monitoring."""

    @staticmethod
    async def check_consistency(profile_id: int, db) -> dict:
        """Check NAP consistency across all directories.

        NOT YET IMPLEMENTED — no directory crawler/API is wired up. Previously
        this silently created "unchecked" NAPCitation rows and derived a
        citation_score from them, which looked like a real (if empty) result.
        Raise instead of writing fabricated/placeholder rows.
        """
        from app.models.local_seo import NAPProfile
        profile = db.query(NAPProfile).filter(NAPProfile.id == profile_id).first()
        if not profile:
            return {"error": "NAP profile not found"}

        logger.info("🔍 NAP consistency check requested for '%s' — feature not yet available", profile.business_name)
        _not_available("Kiểm tra tính nhất quán NAP trên các directory — tính năng đang phát triển, cần tích hợp crawler/API directory thật.")

    @staticmethod
    async def generate_fix_suggestions(citation_id: int, db) -> str:
        """AI-generate fix suggestion for inconsistent citation."""
        from app.models.local_seo import NAPCitation, NAPProfile
        citation = db.query(NAPCitation).filter(NAPCitation.id == citation_id).first()
        if not citation:
            return "Citation not found"

        profile = db.query(NAPProfile).filter(NAPProfile.id == citation.nap_profile_id).first()
        issues = []
        if citation.found_name and not citation.name_match:
            issues.append(f"Tên: '{citation.found_name}' → Sửa thành '{profile.business_name}'")
        if citation.found_address and not citation.address_match:
            issues.append(f"Địa chỉ: '{citation.found_address}' → Sửa thành '{profile.address}'")
        if citation.found_phone and not citation.phone_match:
            issues.append(f"SĐT: '{citation.found_phone}' → Sửa thành '{profile.phone}'")

        suggestion = f"Cần sửa trên {citation.directory_name}:\n" + "\n".join(issues) if issues else "Không tìm thấy thông tin trên directory này — cần tạo listing mới."
        citation.fix_suggestion = suggestion
        db.commit()
        return suggestion


# ═══════════════════════════════════════════════════════════════
# 10D — Local Schema Auto-Generator Service
# ═══════════════════════════════════════════════════════════════

class LocalSchemaService:
    """Generate LocalBusiness JSON-LD schema markup."""

    SCHEMA_TEMPLATES = {
        "LocalBusiness": "LocalBusiness",
        "Restaurant": "Restaurant",
        "CafeOrCoffeeShop": "CafeOrCoffeeShop",
        "BarOrPub": "BarOrPub",
        "MedicalSpa": "MedicalSpa",
        "DaySpa": "DaySpa",
        "Dentist": "Dentist",
        "MedicalClinic": "MedicalClinic",
        "ITService": "ProfessionalService",
        "TechCompany": "LocalBusiness",
        "RealEstateAgent": "RealEstateAgent",
        "AutoRepair": "AutoRepair",
        "GymOrFitnessCenter": "ExerciseGym",
        "Hotel": "Hotel",
        "Store": "Store",
    }

    @staticmethod
    def generate_jsonld(schema_data: dict) -> str:
        """Generate JSON-LD markup from schema data."""
        schema_type = schema_data.get("schema_type", "LocalBusiness")
        mapped_type = LocalSchemaService.SCHEMA_TEMPLATES.get(schema_type, schema_type)

        jsonld = {
            "@context": "https://schema.org",
            "@type": mapped_type,
            "name": schema_data.get("business_name", ""),
        }

        if schema_data.get("description"):
            jsonld["description"] = schema_data["description"]

        if schema_data.get("phone"):
            jsonld["telephone"] = schema_data["phone"]

        if schema_data.get("website"):
            jsonld["url"] = schema_data["website"]

        if schema_data.get("price_range"):
            jsonld["priceRange"] = schema_data["price_range"]

        # Address
        if schema_data.get("address_json"):
            addr = schema_data["address_json"]
            jsonld["address"] = {
                "@type": "PostalAddress",
                "streetAddress": addr.get("street", ""),
                "addressLocality": addr.get("city", ""),
                "addressRegion": addr.get("region", ""),
                "postalCode": addr.get("postal_code", ""),
                "addressCountry": addr.get("country", "VN"),
            }

        # Geo coordinates
        if schema_data.get("geo_json"):
            geo = schema_data["geo_json"]
            jsonld["geo"] = {
                "@type": "GeoCoordinates",
                "latitude": geo.get("lat"),
                "longitude": geo.get("lng"),
            }

        # Opening hours
        if schema_data.get("opening_hours"):
            jsonld["openingHoursSpecification"] = []
            for oh in schema_data["opening_hours"]:
                jsonld["openingHoursSpecification"].append({
                    "@type": "OpeningHoursSpecification",
                    "dayOfWeek": oh.get("days", []),
                    "opens": oh.get("opens", "08:00"),
                    "closes": oh.get("closes", "22:00"),
                })

        # Images
        if schema_data.get("image_urls"):
            jsonld["image"] = schema_data["image_urls"]

        # Service area for multi-location
        if schema_data.get("service_area"):
            sa = schema_data["service_area"]
            jsonld["areaServed"] = {
                "@type": sa.get("type", "City"),
                "name": sa.get("name", ""),
            }

        # hasMap
        if schema_data.get("geo_json"):
            geo = schema_data["geo_json"]
            jsonld["hasMap"] = f"https://maps.google.com/?q={geo.get('lat')},{geo.get('lng')}"

        # Additional properties
        if schema_data.get("additional_properties"):
            jsonld.update(schema_data["additional_properties"])

        return json.dumps(jsonld, ensure_ascii=False, indent=2)

    @staticmethod
    async def inject_to_wordpress(schema_id: int, db) -> dict:
        """Inject JSON-LD schema into WordPress post/page via API."""
        from app.models.local_seo import LocalSchema
        schema = db.query(LocalSchema).filter(LocalSchema.id == schema_id).first()
        if not schema or not schema.generated_jsonld:
            return {"error": "Schema not found or not generated"}

        # Same class of mock as sync_profile/check_rank_at_point/check_consistency
        # above (never actually calls WordPressClient.fix_schema, which IS real and
        # already used elsewhere — but wiring it properly needs a target WP post_id
        # this route/model doesn't collect yet). Honest-disable for consistency with
        # the rest of the Local SEO Suite instead of a half-real integration.
        _not_available("Inject Schema vào WordPress — tính năng đang phát triển, cần chọn bài viết WordPress đích trước khi tích hợp WordPressClient thật.")
