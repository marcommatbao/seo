"""
GenSeo AI — Calendar Service  ★  Module 6 v5.0
=================================================
Core orchestrator for Content Calendar:
  - Create monthly calendar with AI scheduling
  - Batch content generation via Module 4 engine
  - Smart frequency recommendation
  - Approve/reject entries
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings

logger = logging.getLogger(__name__)

_GEMINI_CALL_TIMEOUT_SECONDS = 45


# ══════════════════════════════════════════════════════════════════════
#  Create Monthly Calendar
# ══════════════════════════════════════════════════════════════════════

async def create_monthly_calendar(
    db: Session,
    workspace_id: int,
    month: str,
    topics: list[dict],
    auto_schedule: bool = True,
) -> list:
    """
    Create calendar entries for a month.
    If auto_schedule=True, AI assigns optimal dates/times.
    
    Args:
        month: "YYYY-MM"
        topics: [{keyword, cluster_id, cluster_name, content_type, 
                  is_pillar, word_count_target, preferred_date}]
    
    Returns: list of created CalendarEntry objects
    """
    from app.models.calendar import CalendarEntry
    from app.models.workspace import Workspace

    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise ValueError("Workspace không tồn tại")

    # Parse month
    year, mon = int(month[:4]), int(month[5:7])

    if auto_schedule and topics:
        # AI assigns optimal dates
        scheduled_topics = await _ai_schedule_topics(topics, year, mon, ws.timezone or "Asia/Ho_Chi_Minh")
    else:
        # Use preferred_date or distribute evenly
        scheduled_topics = _manual_schedule_topics(topics, year, mon)

    entries = []
    for topic in scheduled_topics:
        entry = CalendarEntry(
            workspace_id=workspace_id,
            title=topic.get("keyword", "Untitled"),
            keyword=topic.get("keyword", ""),
            cluster_id=topic.get("cluster_id"),
            cluster_name=topic.get("cluster_name"),
            content_type=topic.get("content_type", "thong_tin"),
            is_pillar=topic.get("is_pillar", False),
            word_count_target=topic.get("word_count_target", 1500),
            scheduled_date=topic.get("scheduled_date"),
            month=month,
            status="draft",
        )
        db.add(entry)
        entries.append(entry)

    # Update workspace pending count
    ws.pending_count = (ws.pending_count or 0) + len(entries)
    ws.monthly_target = max(ws.monthly_target or 0, len(entries))

    db.commit()
    for e in entries:
        db.refresh(e)

    logger.info("Created %d calendar entries for %s (workspace %d)", len(entries), month, workspace_id)
    return entries


async def _ai_schedule_topics(
    topics: list[dict],
    year: int,
    month: int,
    tz_name: str,
) -> list[dict]:
    """Use Gemini to assign optimal publish dates/times."""
    settings = get_settings()

    import calendar
    _, days_in_month = calendar.monthrange(year, month)

    prompt = f"""Bạn là SEO scheduling expert. Phân bổ {len(topics)} bài viết vào tháng {month}/{year}.

BÀI VIẾT CẦN LÊN LỊCH:
{json.dumps([{{
    "keyword": t.get("keyword", ""),
    "cluster_name": t.get("cluster_name", ""),
    "is_pillar": t.get("is_pillar", False),
    "preferred_date": t.get("preferred_date", ""),
}} for t in topics], ensure_ascii=False, indent=2)}

QUY TẮC:
1. Ưu tiên Thứ 3, Thứ 4, Thứ 5 — giờ 08:00-10:00
2. Không đăng 2 bài cùng cluster trong 1 ngày
3. Pillar page đăng trước Supporting pages cùng cluster
4. Dãn đều trong tháng, không dồn cuối tháng
5. Nếu có preferred_date thì ưu tiên ngày đó
6. Tháng có {days_in_month} ngày

Trả về JSON array:
[
  {{
    "keyword": "...",
    "date": "YYYY-MM-DD",
    "time": "HH:MM"
  }}
]

Chỉ trả về JSON, không giải thích."""

    try:
        from app.core.gemini import get_gemini_model
        model = get_gemini_model(json_mode=True, max_output_tokens=512)
        response = await asyncio.wait_for(
            model.generate_content_async(prompt), timeout=_GEMINI_CALL_TIMEOUT_SECONDS
        )
        text = response.text.strip()
        text = re.sub(r"^```json\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        schedule_data = json.loads(text)
    except Exception as e:
        logger.warning("AI scheduling failed, using manual: %s", e)
        return _manual_schedule_topics(topics, year, month)

    # Merge AI schedule with original topics
    result = []
    for i, topic in enumerate(topics):
        merged = {**topic}
        if i < len(schedule_data):
            ai = schedule_data[i]
            date_str = ai.get("date", f"{year}-{month:02d}-{(i*2+1):02d}")
            time_str = ai.get("time", "09:00")
            try:
                dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
                dt = dt.replace(tzinfo=timezone(timedelta(hours=7)))
                merged["scheduled_date"] = dt
            except ValueError:
                merged["scheduled_date"] = datetime(year, month, min(i * 2 + 1, 28), 9, 0,
                                                     tzinfo=timezone(timedelta(hours=7)))
        else:
            merged["scheduled_date"] = datetime(year, month, min(i * 2 + 1, 28), 9, 0,
                                                 tzinfo=timezone(timedelta(hours=7)))
        result.append(merged)

    return result


def _manual_schedule_topics(topics: list[dict], year: int, month: int) -> list[dict]:
    """Distribute topics evenly throughout the month."""
    import calendar
    _, days_in_month = calendar.monthrange(year, month)

    result = []
    interval = max(1, days_in_month // max(len(topics), 1))

    for i, topic in enumerate(topics):
        merged = {**topic}
        preferred = topic.get("preferred_date")
        if preferred:
            try:
                dt = datetime.strptime(preferred, "%Y-%m-%d")
                dt = dt.replace(hour=9, minute=0, tzinfo=timezone(timedelta(hours=7)))
                merged["scheduled_date"] = dt
            except ValueError:
                day = min(i * interval + 1, days_in_month)
                merged["scheduled_date"] = datetime(year, month, day, 9, 0,
                                                     tzinfo=timezone(timedelta(hours=7)))
        else:
            day = min(i * interval + 1, days_in_month)
            merged["scheduled_date"] = datetime(year, month, day, 9, 0,
                                                 tzinfo=timezone(timedelta(hours=7)))
        result.append(merged)

    return result


# ══════════════════════════════════════════════════════════════════════
#  Batch Content Generation
# ══════════════════════════════════════════════════════════════════════

async def batch_generate_content(
    db: Session,
    workspace_id: int,
    entry_ids: list[int] | None = None,
    generate_images: bool = True,
    inject_links: bool = True,
) -> dict:
    """
    Batch generate content for calendar entries using Module 4 engine.
    
    Returns:
        {success, total, generated, failed, errors}
    """
    from app.models.calendar import CalendarEntry
    from app.models.workspace import Workspace

    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        return {"success": False, "error": "Workspace not found"}

    # Get entries to generate
    query = db.query(CalendarEntry).filter(
        CalendarEntry.workspace_id == workspace_id,
        CalendarEntry.status.in_(["draft", "generating"]),
    )
    if entry_ids:
        query = query.filter(CalendarEntry.id.in_(entry_ids))

    entries = query.all()
    stats = {"success": True, "total": len(entries), "generated": 0, "failed": 0, "errors": []}

    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return {"success": False, "error": "Gemini API key chưa cấu hình"}

    from app.core.gemini import get_gemini_model
    model = get_gemini_model(json_mode=True, max_output_tokens=4096)

    for entry in entries:
        entry.status = "generating"
        db.commit()

        try:
            # Generate content via Gemini (simplified Module 4 pipeline)
            content_result = await _generate_single_article(model, entry, ws)

            if content_result.get("success"):
                entry.content_html = content_result.get("html", "")
                entry.meta_title = content_result.get("meta_title", entry.keyword)
                entry.meta_description = content_result.get("meta_description", "")
                entry.focus_keyword = entry.keyword
                entry.schema_jsonld = content_result.get("schema_jsonld")
                entry.seo_score = content_result.get("seo_score", 75)
                entry.eeat_score = content_result.get("eeat_score", 70)
                entry.title = content_result.get("title", entry.title)
                entry.status = "generated"
                stats["generated"] += 1

                # Generate images if configured
                if generate_images and settings.GEMINI_API_KEY:
                    try:
                        from app.services.image_pipeline import generate_and_upload_featured_image
                        img = await generate_and_upload_featured_image(ws, entry.title, entry.keyword)
                        if img:
                            entry.featured_image_url = img.get("url")
                            entry.featured_image_wp_id = img.get("id")
                    except Exception as img_err:
                        logger.warning("Image generation failed for entry %d: %s", entry.id, img_err)

                # Inject internal links
                if inject_links and entry.cluster_id:
                    try:
                        from app.services.internal_link_injector import (
                            get_cluster_published_urls,
                            inject_internal_links,
                        )
                        cluster_urls = get_cluster_published_urls(db, entry.cluster_id, workspace_id, entry.id)
                        if cluster_urls:
                            link_result = await inject_internal_links(
                                entry.content_html or "",
                                cluster_urls,
                                entry.keyword,
                                entry.title,
                            )
                            entry.content_html = link_result.get("html", entry.content_html)
                            entry.internal_links = link_result.get("links_injected", [])
                    except Exception as link_err:
                        logger.warning("Link injection failed for entry %d: %s", entry.id, link_err)
            else:
                entry.status = "draft"
                entry.error_message = content_result.get("error", "Generate failed")
                stats["failed"] += 1
                stats["errors"].append(f"Entry {entry.id}: {entry.error_message}")

        except Exception as e:
            entry.status = "draft"
            entry.error_message = str(e)
            stats["failed"] += 1
            stats["errors"].append(f"Entry {entry.id}: {str(e)}")
            logger.error("Content generation failed for entry %d: %s", entry.id, e)

        db.commit()

    return stats


async def _generate_single_article(model, entry, workspace) -> dict:
    """Generate one article using Gemini AI (simplified Module 4)."""
    seo_plugin = workspace.seo_plugin or "rankmath"
    meta_field = "Rank Math" if seo_plugin == "rankmath" else "Yoast SEO"

    prompt = f"""Bạn là SEO Content Writer. Viết bài viết SEO tiếng Việt hoàn chỉnh.

THÔNG TIN:
- Keyword: {entry.keyword}
- Loại bài: {entry.content_type or "thong_tin"}
- Là Pillar: {"Có" if entry.is_pillar else "Không"}
- Cluster: {entry.cluster_name or "N/A"}
- Độ dài mục tiêu: {entry.word_count_target or 1500} từ
- Niche: {workspace.niche or "general"}
- SEO Plugin: {meta_field}

YÊU CẦU:
1. Title tối ưu 50-60 ký tự, keyword đầu tiên
2. Meta description 140-155 ký tự, có CTA
3. H1 → H2 → H3 hierarchy logic
4. Nội dung E-E-A-T: Experience + Expertise + Authority + Trust
5. Đoạn văn 3-5 câu, đan xen dài ngắn
6. KHÔNG dùng: "Trong bài viết này...", "Hãy cùng khám phá...", "Tóm lại..."
7. Internal links placeholder: {{{{internal_link}}}}
8. Alt text gợi ý cho vị trí đặt ảnh

Trả về JSON:
{{
  "success": true,
  "title": "H1 title (50-60 ký tự)",
  "meta_title": "SEO title cho {meta_field} (50-60 ký tự)",
  "meta_description": "Meta description (140-155 ký tự)",
  "html": "<h1>...</h1><p>...</p><h2>...</h2>...",
  "seo_score": 75,
  "eeat_score": 70,
  "schema_jsonld": "{{\\"@type\\":\\"Article\\",\\"headline\\":\\"...\\"}}"
}}

Chỉ trả về JSON hợp lệ."""

    # Slice 3: enforced content guardrails (additive, kill-switch aware)
    try:
        from app.services.policy_adapter_service import get_guardrails_block
        _gb = get_guardrails_block("content_engine")
        if _gb:
            prompt = f"{prompt}\n\n{_gb}"
    except Exception:
        pass

    try:
        response = await asyncio.wait_for(
            model.generate_content_async(prompt), timeout=_GEMINI_CALL_TIMEOUT_SECONDS
        )
        text = response.text.strip()
        text = re.sub(r"^```json\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        data = json.loads(text)
        data["success"] = True
        return data
    except Exception as e:
        logger.error("Gemini article generation failed: %s", e)
        return {"success": False, "error": str(e)}


# ══════════════════════════════════════════════════════════════════════
#  Smart Frequency Recommendation
# ══════════════════════════════════════════════════════════════════════

async def smart_frequency_recommend(
    db: Session,
    workspace_id: int,
    niche: str | None = None,
    competitor_domains: list[str] | None = None,
) -> dict:
    """AI recommends optimal publishing frequency."""
    from app.models.workspace import Workspace

    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        return {"error": "Workspace not found"}

    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        # Return default recommendation
        return {
            "workspace_id": workspace_id,
            "niche_competition": "medium",
            "site_authority": "medium",
            "recommended_posts_per_month": 15,
            "recommended_posts_per_week": 4,
            "pillar_ratio": "30%",
            "supporting_ratio": "70%",
            "best_publish_days": ["Thứ 3", "Thứ 4", "Thứ 5"],
            "best_publish_time": "08:00-10:00",
            "reasoning": "Đề xuất mặc định (AI chưa cấu hình)",
            "cluster_priorities": [],
        }

    from app.core.gemini import get_gemini_model
    model = get_gemini_model(json_mode=True, max_output_tokens=512)

    site_niche = niche or ws.niche or "general"
    competitors = ", ".join(competitor_domains or [])

    prompt = f"""Bạn là SEO strategist. Phân tích và đề xuất tần suất đăng bài tối ưu.

THÔNG TIN SITE:
- URL: {ws.site_url}
- Niche: {site_niche}
- Đã publish tháng này: {ws.published_count or 0}
- Mục tiêu hiện tại: {ws.monthly_target or 0} bài/tháng
- Đối thủ: {competitors or "N/A"}

PHÂN TÍCH VÀ ĐỀ XUẤT:
Trả về JSON:
{{
  "niche_competition": "low/medium/high",
  "site_authority": "low/medium/high",
  "recommended_posts_per_month": 15,
  "recommended_posts_per_week": 4,
  "pillar_ratio": "30%",
  "supporting_ratio": "70%",
  "best_publish_days": ["Thứ 3", "Thứ 4", "Thứ 5"],
  "best_publish_time": "08:00-10:00",
  "reasoning": "Giải thích ngắn gọn lý do",
  "cluster_priorities": ["Cluster cần ưu tiên 1", "Cluster 2"]
}}

Chỉ trả JSON."""

    try:
        response = await asyncio.wait_for(
            model.generate_content_async(prompt), timeout=_GEMINI_CALL_TIMEOUT_SECONDS
        )
        text = response.text.strip()
        text = re.sub(r"^```json\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        data = json.loads(text)
        data["workspace_id"] = workspace_id
        return data
    except Exception as e:
        logger.error("Smart frequency failed: %s", e)
        return {
            "workspace_id": workspace_id,
            "niche_competition": "medium",
            "site_authority": "medium",
            "recommended_posts_per_month": 15,
            "recommended_posts_per_week": 4,
            "pillar_ratio": "30%",
            "supporting_ratio": "70%",
            "best_publish_days": ["Thứ 3", "Thứ 4", "Thứ 5"],
            "best_publish_time": "08:00-10:00",
            "reasoning": f"Fallback recommendation (AI error: {e})",
            "cluster_priorities": [],
        }


# ══════════════════════════════════════════════════════════════════════
#  Approve / Reject Entries
# ══════════════════════════════════════════════════════════════════════

def approve_entries(db: Session, workspace_id: int, entry_ids: list[int] | None = None, month: str | None = None) -> dict:
    """Approve entries for publishing queue."""
    from app.models.calendar import CalendarEntry

    query = db.query(CalendarEntry).filter(
        CalendarEntry.workspace_id == workspace_id,
        CalendarEntry.status == "generated",
    )
    if entry_ids:
        query = query.filter(CalendarEntry.id.in_(entry_ids))
    if month:
        query = query.filter(CalendarEntry.month == month)

    entries = query.all()
    for e in entries:
        e.status = "approved"

    db.commit()
    return {"approved": len(entries)}


def reject_entry(db: Session, entry_id: int) -> dict:
    """Reject / return entry to draft."""
    from app.models.calendar import CalendarEntry
    entry = db.query(CalendarEntry).filter(CalendarEntry.id == entry_id).first()
    if not entry:
        return {"success": False, "error": "Entry không tồn tại"}
    entry.status = "draft"
    entry.content_html = None
    db.commit()
    return {"success": True, "message": f"Entry '{entry.title}' trả về draft"}
