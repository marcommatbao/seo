"""
Cluster Planner Service
Auto-schedule supporting articles after Pillar is created/scheduled.
"""
from datetime import datetime, timedelta
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class ClusterPlanner:
    """
    Given a cluster with Pillar + Supporting articles,
    generate a publish schedule with staggered dates.
    """

    # Default gap days between articles (after Pillar)
    DEFAULT_GAPS = [3, 7, 14, 21, 28]

    @staticmethod
    def generate_schedule(
        cluster_name: str,
        cluster_id: int,
        pillar_keyword: str,
        pillar_word_count: int,
        pillar_content_type: str,
        supporting_articles: list[dict],
        pillar_publish_date: datetime,
        publish_time: str = "08:00",
        skip_weekends: bool = True,
    ) -> dict:
        """
        Generate a staggered publish schedule for a cluster.

        Args:
            cluster_name: Name of the cluster
            pillar_keyword: Main pillar keyword
            pillar_word_count: Word count for pillar
            pillar_content_type: Content type for pillar
            supporting_articles: List of supporting article specs
            pillar_publish_date: When to publish the pillar
            publish_time: Time to publish (HH:MM)
            skip_weekends: Whether to skip Sat/Sun

        Returns:
            Dict with schedule_plan array and metadata
        """
        schedule_plan = []

        # Parse time
        hour, minute = 8, 0
        try:
            parts = publish_time.split(":")
            hour, minute = int(parts[0]), int(parts[1])
        except Exception:
            pass

        # Pillar entry
        pillar_dt = pillar_publish_date.replace(hour=hour, minute=minute, second=0)
        schedule_plan.append({
            "keyword": pillar_keyword,
            "role": "pillar",
            "content_type": pillar_content_type,
            "word_count": pillar_word_count,
            "scheduled_at": pillar_dt.isoformat(),
            "day_label": pillar_dt.strftime("%d/%m"),
            "time_label": f"{hour:02d}:{minute:02d}",
            "reason": "Pillar article — đăng trước nhất",
            "gap_days": 0,
        })

        # Supporting articles — staggered gaps
        total_words = pillar_word_count
        for i, article in enumerate(supporting_articles):
            gap = ClusterPlanner.DEFAULT_GAPS[min(i, len(ClusterPlanner.DEFAULT_GAPS) - 1)]
            scheduled = pillar_dt + timedelta(days=gap)

            # Skip weekends if requested
            if skip_weekends:
                while scheduled.weekday() >= 5:  # Sat=5, Sun=6
                    scheduled += timedelta(days=1)

            word_count = article.get("word_count_estimate", 1500)
            total_words += word_count

            schedule_plan.append({
                "keyword": article.get("keyword", ""),
                "role": "supporting",
                "content_type": article.get("content_type", ""),
                "word_count": word_count,
                "scheduled_at": scheduled.isoformat(),
                "day_label": scheduled.strftime("%d/%m"),
                "time_label": f"{hour:02d}:{minute:02d}",
                "reason": f"Supporting — đăng sau Pillar {gap} ngày để có internal link",
                "gap_days": gap,
                "search_intent": article.get("search_intent", "informational"),
            })

        return {
            "cluster_name": cluster_name,
            "cluster_id": cluster_id,
            "total_articles": len(schedule_plan),
            "total_words": total_words,
            "schedule_plan": schedule_plan,
            "estimated_complete": schedule_plan[-1]["scheduled_at"] if schedule_plan else None,
            "pillar_keyword": pillar_keyword,
        }


cluster_planner = ClusterPlanner()
