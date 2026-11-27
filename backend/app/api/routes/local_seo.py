"""
GenSeo AI — Local SEO Routes  ★  Module 10
=============================================
10A: GBP  |  10B: Geo-grid  |  10C: NAP  |  10D: Schema
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models.database import SessionLocal
from app.models.auth import User
from app.middleware.auth_middleware import (
    require_workspace_access, assert_workspace_access, get_current_active_user,
)
from app.models.local_seo import (
    GBPProfile, GBPReview, GBPPost,
    LocalRankGrid, LocalRankPoint,
    NAPProfile, NAPCitation,
    LocalSchema,
)
from app.schemas.local_seo import (
    GBPProfileCreate, GBPProfileOut, GBPReviewOut, GBPReviewReply,
    GBPPostCreate, GBPPostOut, GBPMetricsOut,
    GeoGridCreate, GeoGridOut, GeoGridHeatMap, GeoGridPointOut,
    NAPProfileCreate, NAPProfileOut, NAPCitationOut, NAPCheckResult,
    LocalSchemaCreate, LocalSchemaOut, SUPPORTED_SCHEMA_TYPES,
)
from app.services.local_seo_service import (
    GBPService, GeoGridService, NAPService, LocalSchemaService,
)

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ═══════════════════════════════════════════════════════════════
# 10A — GBP Manager
# ═══════════════════════════════════════════════════════════════

@router.get("/gbp/profiles")
def list_gbp_profiles(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(GBPProfile).filter(GBPProfile.workspace_id == workspace_id).all()


@router.post("/gbp/profiles")
def create_gbp_profile(data: GBPProfileCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    profile = GBPProfile(**data.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.post("/gbp/profiles/{profile_id}/sync")
async def sync_gbp_profile(profile_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    profile = db.query(GBPProfile).filter(GBPProfile.id == profile_id).first()
    if not profile:
        return {"error": "Profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    return await GBPService.sync_profile(profile_id, db)


@router.get("/gbp/profiles/{profile_id}/metrics")
def get_gbp_metrics(profile_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    profile = db.query(GBPProfile).filter(GBPProfile.id == profile_id).first()
    if not profile:
        return {"error": "Profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    return GBPService.get_metrics(profile_id, db)


@router.get("/gbp/profiles/{profile_id}/reviews")
def list_reviews(profile_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    profile = db.query(GBPProfile).filter(GBPProfile.id == profile_id).first()
    if not profile:
        return {"error": "Profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    return db.query(GBPReview).filter(GBPReview.gbp_profile_id == profile_id).order_by(GBPReview.created_at.desc()).all()


@router.post("/gbp/reviews/{review_id}/ai-reply")
async def ai_reply_review(review_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    review = db.query(GBPReview).filter(GBPReview.id == review_id).first()
    if not review:
        return {"error": "Review not found"}
    profile = db.query(GBPProfile).filter(GBPProfile.id == review.gbp_profile_id).first()
    if not profile:
        return {"error": "Profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    reply = await GBPService.generate_review_reply(review.comment or "", review.rating or 5, profile.business_name)
    review.ai_suggested_reply = reply
    db.commit()
    return {"reply": reply}


@router.post("/gbp/reviews/{review_id}/reply")
def submit_review_reply(review_id: int, data: GBPReviewReply, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    review = db.query(GBPReview).filter(GBPReview.id == review_id).first()
    if not review:
        return {"error": "Review not found"}
    profile = db.query(GBPProfile).filter(GBPProfile.id == review.gbp_profile_id).first()
    if not profile:
        return {"error": "Profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    review.reply = data.reply_text
    review.reply_status = "replied"
    db.commit()
    return {"success": True}


@router.get("/gbp/profiles/{profile_id}/posts")
def list_gbp_posts(profile_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    profile = db.query(GBPProfile).filter(GBPProfile.id == profile_id).first()
    if not profile:
        return {"error": "Profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    return db.query(GBPPost).filter(GBPPost.gbp_profile_id == profile_id).order_by(GBPPost.created_at.desc()).all()


@router.post("/gbp/posts")
def create_gbp_post(data: GBPPostCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    profile = db.query(GBPProfile).filter(GBPProfile.id == data.gbp_profile_id).first()
    if not profile:
        return {"error": "Profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    post = GBPPost(**data.model_dump())
    if data.scheduled_at:
        post.status = "scheduled"
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


@router.post("/gbp/posts/{profile_id}/ai-generate")
async def ai_generate_gbp_post(profile_id: int, post_type: str = "update", topic: str = "", db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    profile = db.query(GBPProfile).filter(GBPProfile.id == profile_id).first()
    if not profile:
        return {"error": "Profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    return await GBPService.generate_gbp_post(profile_id, post_type, topic, db)


# ═══════════════════════════════════════════════════════════════
# 10B — Local Rank Tracker (Geo-grid)
# ═══════════════════════════════════════════════════════════════

@router.get("/geo-grid/grids")
def list_grids(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(LocalRankGrid).filter(LocalRankGrid.workspace_id == workspace_id).all()


@router.post("/geo-grid/grids")
def create_grid(data: GeoGridCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    grid = LocalRankGrid(**data.model_dump())
    db.add(grid)
    db.commit()
    db.refresh(grid)

    # Generate grid points
    points = GeoGridService.generate_grid_points(
        grid.center_lat, grid.center_lng, grid.grid_size, grid.radius_km
    )
    for pt in points:
        db.add(LocalRankPoint(
            grid_id=grid.id,
            point_lat=pt["point_lat"],
            point_lng=pt["point_lng"],
            point_label=pt["point_label"],
        ))
    db.commit()
    # This 2nd commit expires grid's loaded attributes (expire_on_commit is
    # the SessionLocal default) — without a refresh, FastAPI's encoder
    # serializes it as an empty object instead of the actual row.
    db.refresh(grid)
    return grid


@router.get("/geo-grid/grids/{grid_id}/heatmap")
def get_heatmap(grid_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    grid = db.query(LocalRankGrid).filter(LocalRankGrid.id == grid_id).first()
    if not grid:
        return {"error": "Grid not found"}
    assert_workspace_access(grid.workspace_id, current_user)

    points = db.query(LocalRankPoint).filter(LocalRankPoint.grid_id == grid_id).all()
    point_data = []
    pack_ranks = []
    org_ranks = []
    in_pack = 0

    for p in points:
        color = GeoGridService.rank_to_color(p.rank_local_pack)
        point_data.append({
            "id": p.id, "point_lat": p.point_lat, "point_lng": p.point_lng,
            "point_label": p.point_label, "rank_local_pack": p.rank_local_pack,
            "rank_organic": p.rank_organic, "competitor_1_name": p.competitor_1_name,
            "competitor_1_rank": p.competitor_1_rank, "competitor_2_name": p.competitor_2_name,
            "competitor_2_rank": p.competitor_2_rank, "checked_at": p.checked_at, "color": color,
        })
        if p.rank_local_pack is not None:
            pack_ranks.append(p.rank_local_pack)
            if p.rank_local_pack <= 3:
                in_pack += 1
        if p.rank_organic is not None:
            org_ranks.append(p.rank_organic)

    total = len(points)
    return {
        "grid_id": grid.id, "keyword": grid.keyword,
        "center_lat": grid.center_lat, "center_lng": grid.center_lng,
        "grid_size": grid.grid_size, "radius_km": grid.radius_km,
        "points": point_data,
        "avg_local_pack_rank": round(sum(pack_ranks) / len(pack_ranks), 1) if pack_ranks else None,
        "avg_organic_rank": round(sum(org_ranks) / len(org_ranks), 1) if org_ranks else None,
        "coverage_local_pack_pct": round(in_pack / total * 100, 1) if total > 0 else 0,
    }


@router.post("/geo-grid/grids/{grid_id}/check")
async def check_grid_ranks(grid_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    grid = db.query(LocalRankGrid).filter(LocalRankGrid.id == grid_id).first()
    if not grid:
        return {"error": "Grid not found"}
    assert_workspace_access(grid.workspace_id, current_user)

    points = db.query(LocalRankPoint).filter(LocalRankPoint.grid_id == grid_id).all()
    checked = 0
    for p in points:
        result = await GeoGridService.check_rank_at_point(grid.keyword, p.point_lat, p.point_lng)
        p.rank_local_pack = result.get("rank_local_pack")
        p.rank_organic = result.get("rank_organic")
        p.competitor_1_name = result.get("competitor_1_name")
        p.competitor_1_rank = result.get("competitor_1_rank")
        checked += 1
    db.commit()
    return {"checked": checked, "total": len(points)}


@router.delete("/geo-grid/grids/{grid_id}")
def delete_grid(grid_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    grid = db.query(LocalRankGrid).filter(LocalRankGrid.id == grid_id).first()
    if not grid:
        return {"error": "Grid not found"}
    assert_workspace_access(grid.workspace_id, current_user)

    db.query(LocalRankPoint).filter(LocalRankPoint.grid_id == grid_id).delete()
    db.query(LocalRankGrid).filter(LocalRankGrid.id == grid_id).delete()
    db.commit()
    return {"success": True}


# ═══════════════════════════════════════════════════════════════
# 10C — NAP Consistency Monitor
# ═══════════════════════════════════════════════════════════════

@router.get("/nap/profiles")
def list_nap_profiles(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(NAPProfile).filter(NAPProfile.workspace_id == workspace_id).all()


@router.post("/nap/profiles")
def create_nap_profile(data: NAPProfileCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    profile = NAPProfile(**data.model_dump())
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.post("/nap/profiles/{profile_id}/check")
async def check_nap_consistency(profile_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    profile = db.query(NAPProfile).filter(NAPProfile.id == profile_id).first()
    if not profile:
        return {"error": "NAP profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    return await NAPService.check_consistency(profile_id, db)


@router.get("/nap/profiles/{profile_id}/citations")
def list_citations(profile_id: int, status: str = None, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    profile = db.query(NAPProfile).filter(NAPProfile.id == profile_id).first()
    if not profile:
        return {"error": "NAP profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    q = db.query(NAPCitation).filter(NAPCitation.nap_profile_id == profile_id)
    if status:
        q = q.filter(NAPCitation.status == status)
    return q.order_by(NAPCitation.directory_name).all()


@router.post("/nap/citations/{citation_id}/fix-suggestion")
async def generate_fix(citation_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    citation = db.query(NAPCitation).filter(NAPCitation.id == citation_id).first()
    if not citation:
        return {"error": "Citation not found"}
    profile = db.query(NAPProfile).filter(NAPProfile.id == citation.nap_profile_id).first()
    if not profile:
        return {"error": "NAP profile not found"}
    assert_workspace_access(profile.workspace_id, current_user)
    suggestion = await NAPService.generate_fix_suggestions(citation_id, db)
    return {"suggestion": suggestion}


# ═══════════════════════════════════════════════════════════════
# 10D — Local Schema Auto-Generator
# ═══════════════════════════════════════════════════════════════

@router.get("/schema/types")
def list_schema_types():
    return SUPPORTED_SCHEMA_TYPES


@router.get("/schema/list")
def list_schemas(workspace_id: int = Depends(require_workspace_access), db: Session = Depends(get_db)):
    return db.query(LocalSchema).filter(LocalSchema.workspace_id == workspace_id).all()


@router.post("/schema/generate")
def generate_schema(data: LocalSchemaCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    assert_workspace_access(data.workspace_id, current_user)
    jsonld = LocalSchemaService.generate_jsonld(data.model_dump())
    schema = LocalSchema(**data.model_dump(), generated_jsonld=jsonld)
    db.add(schema)
    db.commit()
    db.refresh(schema)
    return schema


@router.get("/schema/{schema_id}")
def get_schema(schema_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    schema = db.query(LocalSchema).filter(LocalSchema.id == schema_id).first()
    if not schema:
        return {"error": "Schema not found"}
    assert_workspace_access(schema.workspace_id, current_user)
    return schema


@router.post("/schema/{schema_id}/inject-wp")
async def inject_schema_wp(schema_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    schema = db.query(LocalSchema).filter(LocalSchema.id == schema_id).first()
    if not schema:
        return {"error": "Schema not found"}
    assert_workspace_access(schema.workspace_id, current_user)
    return await LocalSchemaService.inject_to_wordpress(schema_id, db)


@router.get("/directories")
def list_directories():
    """List all supported directories for NAP checking."""
    from app.services.local_seo_service import DIRECTORIES
    return DIRECTORIES
