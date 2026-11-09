"""
API routes for cluster planning
"""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
import logging

from app.services.cluster_planner import cluster_planner
from app.models.auth import User
from app.middleware.auth_middleware import assert_workspace_access, get_current_active_user

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Cluster Planning"])


class SupportingArticleSpec(BaseModel):
    keyword: str
    content_type: str = ""
    word_count_estimate: int = 1500
    search_intent: str = "informational"


class ClusterPlanRequest(BaseModel):
    cluster_name: str
    cluster_id: int
    pillar_keyword: str
    pillar_word_count: int = 1500
    pillar_content_type: str = ""
    supporting_articles: list[SupportingArticleSpec] = []
    pillar_publish_date: str  # ISO format or YYYY-MM-DD
    publish_time: str = "08:00"
    skip_weekends: bool = True


class ConfirmPlanRequest(BaseModel):
    workspace_id: int
    cluster_name: str
    cluster_id: int
    schedule_plan: list[dict]


@router.post("/generate")
async def generate_cluster_plan(req: ClusterPlanRequest):
    """Generate a staggered schedule plan for a cluster."""
    try:
        # Parse the publish date
        try:
            pub_date = datetime.fromisoformat(req.pillar_publish_date)
        except ValueError:
            pub_date = datetime.strptime(req.pillar_publish_date, "%Y-%m-%d")

        result = cluster_planner.generate_schedule(
            cluster_name=req.cluster_name,
            cluster_id=req.cluster_id,
            pillar_keyword=req.pillar_keyword,
            pillar_word_count=req.pillar_word_count,
            pillar_content_type=req.pillar_content_type,
            supporting_articles=[a.dict() for a in req.supporting_articles],
            pillar_publish_date=pub_date,
            publish_time=req.publish_time,
            skip_weekends=req.skip_weekends,
        )

        return {"success": True, **result}

    except Exception as e:
        logger.error("Cluster plan generation failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/confirm")
async def confirm_cluster_plan(
    req: ConfirmPlanRequest,
    current_user: User = Depends(get_current_active_user),
):
    """
    Confirm and save the cluster schedule.
    Creates draft articles for each item in the plan.
    """
    assert_workspace_access(req.workspace_id, current_user)
    try:
        from app.models.database import SessionLocal
        from app.models.article import Article

        db = SessionLocal()
        created = []

        try:
            for item in req.schedule_plan:
                # Check if article already exists for this keyword
                existing = (
                    db.query(Article)
                    .filter(
                        Article.workspace_id == req.workspace_id,
                        Article.primary_keyword == item["keyword"],
                    )
                    .first()
                )

                if existing:
                    # Update schedule
                    existing.status = "scheduled"
                    if item.get("scheduled_at"):
                        existing.scheduled_at = datetime.fromisoformat(item["scheduled_at"])
                    created.append({
                        "keyword": item["keyword"],
                        "action": "updated",
                        "article_id": existing.id,
                    })
                else:
                    # Create new draft
                    article = Article(
                        workspace_id=req.workspace_id,
                        title=f"[Draft] {item['keyword']}",
                        primary_keyword=item["keyword"],
                        status="scheduled",
                        content_html="",
                        meta_description="",
                        word_count=item.get("word_count", 0),
                    )
                    if item.get("scheduled_at"):
                        article.scheduled_at = datetime.fromisoformat(item["scheduled_at"])

                    db.add(article)
                    db.flush()
                    created.append({
                        "keyword": item["keyword"],
                        "action": "created",
                        "article_id": article.id,
                    })

            db.commit()

        finally:
            db.close()

        return {
            "success": True,
            "articles": created,
            "total": len(created),
            "cluster_name": req.cluster_name,
            "message": f"Đã lên kế hoạch {len(created)} bài cho cluster \"{req.cluster_name}\"",
        }

    except Exception as e:
        logger.error("Confirm cluster plan failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
