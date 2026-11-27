"""
Topical Authority Map Service
=============================
Generates a hub-spoke topical authority map from content planner items.
Groups items by cluster → pillar → supporting content structure.
Also generates new topic suggestions via Gemini AI.
"""
import os
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def build_topical_map(items: list[dict], workspace_name: str = "") -> dict:
    """
    Build topical authority map from Content Planner items.
    
    Returns hub-spoke structure:
    {
        "hubs": [
            {
                "id": str,
                "label": str,
                "type": "hub",
                "children": [
                    {
                        "id": str,
                        "label": str,
                        "type": "pillar" | "supporting",
                        "status": str,
                        "keyword": str,
                        "word_count": int,
                        "content_type": str,
                        "children": [...]
                    }
                ]
            }
        ],
        "stats": {...},
        "gaps": [str]
    }
    """
    if not items:
        return {"hubs": [], "stats": _empty_stats(), "gaps": []}

    # Group items by tags/category/funnel stage
    clusters: dict[str, list[dict]] = {}
    
    for item in items:
        # Determine cluster key from tags, funnel_stage, or content_type
        tags = item.get("tags") or []
        if isinstance(tags, str):
            try:
                tags = json.loads(tags)
            except (json.JSONDecodeError, TypeError):
                tags = [tags] if tags else []
        
        cluster_key = (
            tags[0] if tags
            else item.get("funnel_stage_label") or item.get("funnel_stage")
            or item.get("content_type_label") or item.get("content_type")
            or "Uncategorized"
        )
        
        if cluster_key not in clusters:
            clusters[cluster_key] = []
        clusters[cluster_key].append(item)

    # Build hub-spoke structure
    hubs = []
    total_items = 0
    published_count = 0
    total_words = 0
    
    for cluster_name, cluster_items in sorted(clusters.items(), key=lambda x: -len(x[1])):
        # Find pillar candidates (highest word count or priority)
        sorted_items = sorted(
            cluster_items,
            key=lambda x: (
                x.get("word_count_target") or 0,
                1 if x.get("priority") == "critical" else 0,
            ),
            reverse=True,
        )
        
        pillar = sorted_items[0] if sorted_items else None
        supporting = sorted_items[1:] if len(sorted_items) > 1 else []
        
        hub_children = []
        
        if pillar:
            pillar_node = {
                "id": f"item-{pillar.get('id', 0)}",
                "label": pillar.get("title", pillar.get("primary_keyword", "Untitled")),
                "type": "pillar",
                "status": pillar.get("status", "idea"),
                "status_label": pillar.get("status_label", ""),
                "status_color": pillar.get("status_color", "#6b7280"),
                "keyword": pillar.get("primary_keyword", ""),
                "word_count": pillar.get("word_count_target", 0),
                "content_type": pillar.get("content_type_label", pillar.get("content_type", "")),
                "item_id": pillar.get("id"),
                "children": [],
            }
            
            for sp in supporting:
                sp_node = {
                    "id": f"item-{sp.get('id', 0)}",
                    "label": sp.get("title", sp.get("primary_keyword", "Untitled")),
                    "type": "supporting",
                    "status": sp.get("status", "idea"),
                    "status_label": sp.get("status_label", ""),
                    "status_color": sp.get("status_color", "#6b7280"),
                    "keyword": sp.get("primary_keyword", ""),
                    "word_count": sp.get("word_count_target", 0),
                    "content_type": sp.get("content_type_label", sp.get("content_type", "")),
                    "item_id": sp.get("id"),
                }
                pillar_node["children"].append(sp_node)
            
            hub_children.append(pillar_node)
        
        hub = {
            "id": f"hub-{cluster_name}",
            "label": cluster_name,
            "type": "hub",
            "item_count": len(cluster_items),
            "children": hub_children,
        }
        hubs.append(hub)
        
        # Stats
        for item in cluster_items:
            total_items += 1
            if item.get("status") == "published":
                published_count += 1
            total_words += item.get("word_count_target") or 0

    # Calculate coverage/gaps
    content_types_used = set()
    funnel_stages_used = set()
    for item in items:
        if item.get("content_type"):
            content_types_used.add(item["content_type"])
        if item.get("funnel_stage"):
            funnel_stages_used.add(item["funnel_stage"])

    all_funnel = {"tofu", "mofu", "bofu"}
    missing_funnels = all_funnel - funnel_stages_used

    gaps = []
    if missing_funnels:
        funnel_labels = {"tofu": "Top-of-Funnel", "mofu": "Mid-of-Funnel", "bofu": "Bottom-of-Funnel"}
        for f in missing_funnels:
            gaps.append(f"Thiếu nội dung {funnel_labels.get(f, f)} — cần thêm bài cho giai đoạn này")
    
    if total_items < 5:
        gaps.append("Số lượng bài viết ít — cần tối thiểu 10-15 bài để xây dựng Topical Authority")
    
    if len(hubs) == 1:
        gaps.append("Chỉ có 1 cluster — nên mở rộng sang 3-5 chủ đề liên quan để tăng authority")

    avg_words = round(total_words / max(total_items, 1))
    if avg_words < 1500:
        gaps.append(f"Avg word count thấp ({avg_words}) — nên nhắm 2000+ từ/bài cho pillar content")

    stats = {
        "total_items": total_items,
        "total_hubs": len(hubs),
        "published": published_count,
        "coverage_pct": round(published_count / max(total_items, 1) * 100, 1),
        "total_words": total_words,
        "avg_words": avg_words,
        "content_types_count": len(content_types_used),
        "funnel_coverage": list(funnel_stages_used),
    }

    return {
        "hubs": hubs,
        "stats": stats,
        "gaps": gaps,
    }


def _empty_stats():
    return {
        "total_items": 0, "total_hubs": 0, "published": 0,
        "coverage_pct": 0, "total_words": 0, "avg_words": 0,
        "content_types_count": 0, "funnel_coverage": [],
    }
