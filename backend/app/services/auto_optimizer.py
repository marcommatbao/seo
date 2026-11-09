"""
GenSeo AI — Auto Optimizer (Phase 7B)  ★  v1.0
===============================================
Schedules smart refreshes for warning/moderate decay pages.
"""

import logging
from typing import Optional
from datetime import datetime, timezone
import json

from app.config import get_settings
from app.models.database import SessionLocal
from app.models.content_decay import ContentDecay
from app.models.article import Article

logger = logging.getLogger(__name__)


async def schedule_auto_refreshes(workspace_id: int) -> dict:
    """Smart scheduling for pages with warning/moderate decay."""
    from app.core.gemini import get_gemini_model
    model = get_gemini_model(json_mode=True, max_output_tokens=512)

    db = SessionLocal()
    try:
        decay_list = db.query(ContentDecay).filter(
            ContentDecay.workspace_id == workspace_id,
            ContentDecay.severity.in_(["warning", "moderate"]),
            # Column values per model comment: needs_review|rewriting|refreshed|ignored
            ContentDecay.status.notin_(["rewriting", "refreshed", "ignored"])
        ).all()
        
        if not decay_list:
            return {"success": True, "message": "Không có bài viết cần refresh."}
            
        queued_count = 0
        
        for item in decay_list:
            # Decide action based on CTR drop vs Position drop
            prompt = f"""Phân tích dữ liệu sụt giảm (Decay) của trang Web:
- Keyword: {item.top_keyword}
- Clicks trend: {item.clicks_trend_pct}%
- Impressions trend: {item.impressions_trend_pct}%
- CTR p1 to p3: {item.avg_ctr_p1}% -> {item.avg_ctr_p3}%
- Position p1 to p3: {item.avg_position_p1} -> {item.avg_position_p3}
- Severity: {item.severity}

Dựa trên dữ liệu trên, hãy chọn 1 HÀNH ĐỘNG duy nhất phù hợp nhất:
1. "title_refresh": Nếu Impressions vẫn tốt nhưng CTR sụt giảm (tiêu đề kém hấp dẫn).
2. "partial_update": Nếu Impressions giảm, Position giảm nhẹ (cần thêm section/Nội dung mới).
3. "full_rewrite": Nếu tất cả đều giảm mạnh.

Trả về CHỈ JSON theo định dạng: {{"action": "title_refresh|partial_update|full_rewrite", "reason": "Lý do ngắn gọn"}}"""
            
            try:
                response = model.generate_content(prompt)
                text = response.text.strip()
                if text.startswith("```"):
                    text = text.split("```")[1].replace("json", "", 1).strip()
                decision = json.loads(text)
                action = decision.get("action", "partial_update")
                reason = decision.get("reason", "Mặc định")
            except Exception as e:
                logger.warning(f"AI Decision failed: {e}")
                action = "partial_update"
                reason = "Fallback"
                
            # NOTE: category/generation_status/target_url/system_prompt were
            # never real columns on Article (verified via direct
            # instantiation — raises TypeError) — this used to crash before
            # ever queuing the refresh. `action`/`reason` are passed to the
            # generation task via `config` instead, so no info is lost.
            article = Article(
                workspace_id=workspace_id,
                title=f"[{action.upper()}] {item.page_title or item.page_url}",
                focus_keyword=item.top_keyword or "",
                status="draft",
            )
            db.add(article)
            db.flush()

            item.status = "rewriting"

            # Queue to background
            from app.tasks import generate_content
            config = {
                "article_id": article.id,
                "mode": action,
                "reason": reason,
                "decay_id": item.id,
                "target_url": item.page_url
            }
            if hasattr(generate_content, "delay"):
                async_result = generate_content.delay(workspace_id, article.focus_keyword, config)
                article.celery_task_id = getattr(async_result, "id", None)
            else:
                generate_content(None, workspace_id, article.focus_keyword, config)
                
            queued_count += 1
            
        db.commit()
        return {"success": True, "message": f"Đã lên lịch refresh cho {queued_count} bài viết."}
    except Exception as e:
        logger.error(f"Error scheduling refreshes: {e}")
        db.rollback()
        return {"success": False, "error": str(e)}
    finally:
        db.close()
