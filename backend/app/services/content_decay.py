"""
GenSeo AI — Content Decay Detection Service  ★  v1.0
=======================================================
Identifies pages losing organic performance over 90 days.

Algorithm (100% hard GSC data — no AI guessing):
  Divide 90-day window into 3 periods of 30 days each.
  P1 = oldest 30d  |  P2 = middle 30d  |  P3 = newest 30d

  Decay Score = weighted sum of:
    40% — Clicks decline  (P1→P3)
    30% — Impressions decline (P1→P3)
    20% — Position worsening (P1→P3)
    10% — CTR decline (P1→P3)

  Severity:
    ≥70  → critical  (immediate rewrite needed)
    ≥40  → warning   (needs optimization)
    ≥20  → moderate  (monitor closely)
    <20  → healthy   (skip)
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.models.database import SessionLocal
from app.models.workspace import Workspace
from app.models.content_decay import ContentDecay

logger = logging.getLogger(__name__)


async def run_decay_detection(workspace_id: int) -> dict:
    """Analyze all pages using GSC 90-day trend data."""
    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            return {"success": False, "error": "Workspace not found"}

        site_url = ws.gsc_property or ws.site_url
        if not site_url:
            return {"success": False, "error": "Workspace chưa cấu hình GSC"}

        from app.integrations.gsc_client import get_gsc_service, resolve_gsc_property
        service = get_gsc_service(workspace_id)
        if not service:
            return {"success": False, "error": "GSC chưa kết nối"}

        try:
            site_url = resolve_gsc_property(service, site_url)
        except Exception as e:
            logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
            return {"success": False, "error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}"}

        now = datetime.now()
        p3_end = now - timedelta(days=3)
        p3_start = p3_end - timedelta(days=29)
        p2_end = p3_start - timedelta(days=1)
        p2_start = p2_end - timedelta(days=29)
        p1_end = p2_start - timedelta(days=1)
        p1_start = p1_end - timedelta(days=29)

        periods = [
            ("p1", p1_start, p1_end),
            ("p2", p2_start, p2_end),
            ("p3", p3_start, p3_end),
        ]

        page_data: dict[str, dict] = {}
        for period_name, start, end in periods:
            try:
                resp = service.searchanalytics().query(
                    siteUrl=site_url,
                    body={
                        "startDate": start.strftime("%Y-%m-%d"),
                        "endDate": end.strftime("%Y-%m-%d"),
                        "dimensions": ["page"],
                        "rowLimit": 200,
                        "type": "web",
                    },
                ).execute()

                for row in resp.get("rows", []):
                    url = row["keys"][0]
                    if url not in page_data:
                        page_data[url] = {}
                    page_data[url][period_name] = {
                        "clicks": row.get("clicks", 0),
                        "impressions": row.get("impressions", 0),
                        "ctr": round(row.get("ctr", 0) * 100, 2),
                        "position": round(row.get("position", 0), 1),
                    }
            except Exception as e:
                logger.error("GSC fetch failed for %s (%s): %s", period_name, site_url, e)

        if not page_data:
            return {"success": False, "error": "Không có dữ liệu GSC"}

        decay_items: list[ContentDecay] = []

        for url, periods_data in page_data.items():
            p1 = periods_data.get("p1")
            p3 = periods_data.get("p3")
            p2 = periods_data.get("p2")

            if not p1 or not p3:
                continue
            if p1["clicks"] < 5:
                continue

            clicks_change = _pct_change(p1["clicks"], p3["clicks"])
            imp_change = _pct_change(p1["impressions"], p3["impressions"])
            pos_change = p3["position"] - p1["position"]
            ctr_change = _pct_change(p1["ctr"], p3["ctr"])

            click_decay = max(0, -clicks_change)
            imp_decay = max(0, -imp_change)
            pos_decay = max(0, pos_change * 5)
            ctr_decay = max(0, -ctr_change)

            decay_score = round(
                click_decay * 0.40
                + imp_decay * 0.30
                + min(pos_decay, 50) * 0.20
                + ctr_decay * 0.10,
                1,
            )

            if decay_score >= 70:
                severity = "critical"
            elif decay_score >= 40:
                severity = "warning"
            elif decay_score >= 20:
                severity = "moderate"
            else:
                continue  # healthy, skip

            diagnosis = _build_diagnosis(clicks_change, imp_change, pos_change, ctr_change)
            top_kw = await _get_top_keyword(service, site_url, url, p3_start, p3_end)

            record = ContentDecay(
                workspace_id=workspace_id,
                page_url=url,
                clicks_p1=p1["clicks"],
                clicks_p2=p2["clicks"] if p2 else 0,
                clicks_p3=p3["clicks"],
                impressions_p1=p1["impressions"],
                impressions_p2=p2["impressions"] if p2 else 0,
                impressions_p3=p3["impressions"],
                avg_position_p1=p1["position"],
                avg_position_p3=p3["position"],
                avg_ctr_p1=p1["ctr"],
                avg_ctr_p3=p3["ctr"],
                clicks_trend_pct=round(clicks_change, 1),
                impressions_trend_pct=round(imp_change, 1),
                decay_score=decay_score,
                severity=severity,
                diagnosis=diagnosis,
                top_keyword=top_kw,
            )
            decay_items.append(record)

        decay_items.sort(key=lambda x: x.decay_score, reverse=True)

        db.query(ContentDecay).filter(
            ContentDecay.workspace_id == workspace_id,
            ContentDecay.is_resolved == False,
        ).delete()
        db.flush()

        for item in decay_items:
            db.add(item)
        db.commit()

        critical = sum(1 for d in decay_items if d.severity == "critical")
        warning = sum(1 for d in decay_items if d.severity == "warning")

        return {
            "success": True,
            "total_detected": len(decay_items),
            "critical": critical,
            "warning": warning,
            "moderate": sum(1 for d in decay_items if d.severity == "moderate"),
        }

    except Exception as exc:
        logger.error("Content decay detection failed: %s", exc, exc_info=True)
        return {"success": False, "error": str(exc)}
    finally:
        db.close()


async def get_decay_summary(workspace_id: int) -> dict:
    db = SessionLocal()
    try:
        items = db.query(ContentDecay).filter(ContentDecay.workspace_id == workspace_id).all()
        active = [i for i in items if not i.is_resolved]
        return {
            "total": len(active),
            "critical": sum(1 for i in active if i.severity == "critical"),
            "warning": sum(1 for i in active if i.severity == "warning"),
            "moderate": sum(1 for i in active if i.severity == "moderate"),
            "resolved": sum(1 for i in items if i.is_resolved),
            "avg_decay_score": round(sum(i.decay_score for i in active) / max(1, len(active)), 1),
        }
    finally:
        db.close()


async def get_decay_list(
    workspace_id: int,
    severity: Optional[str] = None,
    page: int = 1,
    per_page: int = 20,
) -> dict:
    db = SessionLocal()
    try:
        query = db.query(ContentDecay).filter(ContentDecay.workspace_id == workspace_id)
        if severity:
            query = query.filter(ContentDecay.severity == severity)

        total = query.count()
        total_pages = max(1, (total + per_page - 1) // per_page)
        records = (
            query.order_by(ContentDecay.decay_score.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return {
            "success": True,
            "items": [r.to_dict() for r in records],
            "pagination": {"page": page, "total": total, "total_pages": total_pages},
        }
    finally:
        db.close()


async def update_decay_status(decay_id: int, status: str) -> dict:
    db = SessionLocal()
    try:
        record = db.query(ContentDecay).filter(ContentDecay.id == decay_id).first()
        if not record:
            return {"success": False, "error": "Not found"}
        record.status = status
        if status in ("refreshed", "ignored"):
            record.is_resolved = True
            record.resolved_at = datetime.now(timezone.utc)
        db.commit()
        return {"success": True, "id": decay_id, "status": status}
    finally:
        db.close()


def _pct_change(old: float, new: float) -> float:
    if old == 0:
        return 0.0
    return ((new - old) / old) * 100


def _build_diagnosis(clicks_pct: float, imp_pct: float, pos_delta: float, ctr_pct: float) -> str:
    parts = []
    if clicks_pct <= -50:
        parts.append(f"🔴 Clicks giảm nghiêm trọng {clicks_pct:.0f}%")
    elif clicks_pct <= -20:
        parts.append(f"⚠️ Clicks giảm {clicks_pct:.0f}%")
    if imp_pct <= -30:
        parts.append(f"📉 Impressions giảm mạnh {imp_pct:.0f}%")
    elif imp_pct <= -15:
        parts.append(f"📉 Impressions giảm {imp_pct:.0f}%")
    if pos_delta >= 5:
        parts.append(f"⬇️ Thứ hạng tụt {pos_delta:.1f} bậc")
    elif pos_delta >= 2:
        parts.append(f"⬇️ Thứ hạng giảm nhẹ {pos_delta:.1f} bậc")
    if ctr_pct <= -30:
        parts.append(f"🖱️ CTR giảm mạnh {ctr_pct:.0f}%")
    if not parts:
        parts.append("📊 Xu hướng suy giảm chung")
    return " | ".join(parts)


async def _get_top_keyword(service, site_url: str, page_url: str, start, end) -> Optional[str]:
    try:
        from app.integrations.gsc_client import resolve_gsc_property
        site_url = resolve_gsc_property(service, site_url)
        resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start.strftime("%Y-%m-%d"),
                "endDate": end.strftime("%Y-%m-%d"),
                "dimensions": ["query"],
                "dimensionFilterGroups": [{
                    "filters": [{"dimension": "page", "expression": page_url}]
                }],
                "rowLimit": 1,
                "type": "web",
            },
        ).execute()
        rows = resp.get("rows", [])
        return rows[0]["keys"][0] if rows else None
    except Exception:
        return None


async def ai_analyze_decay(decay_id: int) -> dict:
    from app.services.keyword_intelligence import _call_gemini
    
    db = SessionLocal()
    try:
        record = db.query(ContentDecay).filter(ContentDecay.id == decay_id).first()
        if not record:
            return {"success": False, "error": "Decay record not found"}
        
        prompt = f"""
Bạn là chuyên gia Phân tích Dữ liệu SEO.
URL bị rớt hạng: {record.page_url}
Từ khóa chính: {record.top_keyword or "Không xác định"}

Biến động Google Search Console (P1: 90-60 ngày trước, P3: 30 ngày qua):
- Clicks: P1({record.clicks_p1}) → P3({record.clicks_p3}) [{record.clicks_trend_pct}%]
- Impressions: P1({record.impressions_p1}) → P3({record.impressions_p3}) [{record.impressions_trend_pct}%]
- Vị trí trung bình: P1({record.avg_position_p1}) → P3({record.avg_position_p3})
- CTR: P1({record.avg_ctr_p1}%) → P3({record.avg_ctr_p3}%)

Hãy chẩn đoán logic nguyên nhân CỤ THỂ theo dữ liệu trên (VD: Imp rớt do Google thay đổi Layout/mất index, hoặc Pos rớt do đối thủ SEO tốt hơn, hay CTR rớt do title không còn hấp dẫn) và đề xuất bước khắc phục kỹ thuật, ngắn gọn, súc tích (1-2 đoạn văn). Trình bày đơn giản, không cần dùng markdown phức tạp.
"""
        ai_suggestion = await _call_gemini(prompt)
        return {
            "success": True,
            "ai_suggestion": ai_suggestion
        }
    except Exception as exc:
        logger.error("Error in ai_analyze_decay: %s", exc)
        return {"success": False, "error": str(exc)}
    finally:
        db.close()


async def auto_rewrite_critical(workspace_id: int) -> dict:
    """Auto-queues critically decayed content for AI rewriting."""
    from app.models.database import SessionLocal
    from app.models.content_decay import ContentDecay
    from app.models.article import Article

    db = SessionLocal()
    try:
        criticals = db.query(ContentDecay).filter(
            ContentDecay.workspace_id == workspace_id,
            ContentDecay.severity == "critical",
            # Column values per model comment: needs_review|rewriting|refreshed|ignored
            ContentDecay.status.notin_(["rewriting", "refreshed", "ignored"])
        ).all()

        if not criticals:
            return {"success": True, "message": "Không có bài viết critical decay nào cần rewrite"}

        queued_count = 0
        errors: list[dict] = []
        from app.tasks import generate_content
        for decay in criticals:
            # Isolate per-item failures (same shape as /bulk-smart-schedule in
            # api/routes/articles.py): one bad decay row must NOT discard the
            # rewrites already queued earlier in this same run, which is what
            # the function-level `db.rollback()` below used to do.
            # SAVEPOINT rather than a bare try/except because PostgreSQL marks
            # the whole transaction as aborted on any failed statement — after
            # a failed flush the final db.commit() would fail too, so the
            # per-item rollback has to be a real one.
            try:
                with db.begin_nested():
                    # NOTE: `category`/`generation_status` were never real columns on
                    # Article (verified via direct instantiation — both raise
                    # TypeError) — this constructor used to crash before ever
                    # reaching the generation task, silently discarding every
                    # critical-decay row into a generic 500.
                    article = Article(
                        workspace_id=workspace_id,
                        title=decay.page_title or f"Rewrite (Decay): {decay.page_url}",
                        focus_keyword=decay.top_keyword or "Decay Rewrite",
                        status="draft",
                    )
                    db.add(article)
                    db.flush()

                    decay.status = "rewriting"

                    config = {
                        "article_id": article.id,
                        "mode": "rewrite",
                        "decay_id": decay.id,
                        "target_url": decay.page_url
                    }
                    if hasattr(generate_content, "delay"):
                        async_result = generate_content.delay(workspace_id, article.focus_keyword, config)
                        article.celery_task_id = getattr(async_result, "id", None)
                    else:
                        generate_content(None, workspace_id, article.focus_keyword, config)

                queued_count += 1
            except Exception as item_err:
                logger.warning(
                    "Auto-rewrite failed for decay %s (%s): %s",
                    getattr(decay, "id", "?"), getattr(decay, "page_url", "?"), item_err
                )
                errors.append({
                    "decay_id": getattr(decay, "id", None),
                    "page_url": getattr(decay, "page_url", None),
                    "error": str(item_err),
                })
                continue

        db.commit()

        failed_count = len(errors)
        message = f"Đã queue {queued_count} bài viết cho quá trình Auto-Rewrite."
        if failed_count:
            message += f" {failed_count} bài lỗi đã được bỏ qua (chi tiết trong log)."
        result = {
            # Partial success is still success — but a run where EVERY item
            # failed is a failure, and the caller route turns that into a 400
            # instead of reporting "queued 0" as if it worked.
            "success": queued_count > 0 or failed_count == 0,
            "message": message,
            "queued_count": queued_count,
            "failed_count": failed_count,
            "errors": errors,
        }
        if not result["success"]:
            result["error"] = (
                f"Cả {failed_count} bài critical decay đều lỗi khi queue rewrite "
                f"(lỗi đầu tiên: {errors[0]['error']})"
            )
        return result
    except Exception as e:
        logger.error(f"Error in auto_rewrite_critical: {e}")
        db.rollback()
        return {"success": False, "error": str(e)}
    finally:
        db.close()


async def track_rewrite_impact(decay_id: int) -> dict:
    """Tracks post-optimization impact using GSC data (14-day window)."""
    from app.models.database import SessionLocal
    from app.models.content_decay import ContentDecay
    from app.models.workspace import Workspace
    from app.integrations.gsc_client import get_gsc_service, resolve_gsc_property
    import json

    db = SessionLocal()
    try:
        decay = db.query(ContentDecay).filter(ContentDecay.id == decay_id).first()
        if not decay or decay.status not in ["refreshed", "rewritten"]:
            return {"success": False, "error": "Not refreshed/rewritten yet"}

        if not decay.resolved_at:
            return {"success": False, "error": "No resolved_at date to start tracking"}

        now = datetime.now()
        days_since_resolve = (now - decay.resolved_at).days
        if days_since_resolve < 14:
            decay.recovery_status = "tracking"
            db.commit()
            return {"success": True, "message": "Still tracking impact (needs 14 days)."}

        ws = db.query(Workspace).filter(Workspace.id == decay.workspace_id).first()
        site_url = ws.gsc_property or ws.site_url
        service = get_gsc_service(ws.id)
        if not service:
             return {"success": False, "error": "GSC service unavailable"}

        try:
            site_url = resolve_gsc_property(service, site_url)
        except Exception as e:
            logger.warning("GSC property resolution failed for '%s': %s", site_url, e)
            return {"success": False, "error": f"Không tìm thấy property GSC khớp với '{site_url}': {e}"}

        start_date = decay.resolved_at.strftime("%Y-%m-%d")
        end_date = (decay.resolved_at + timedelta(days=14)).strftime("%Y-%m-%d")
        
        try:
            resp = service.searchanalytics().query(
                siteUrl=site_url,
                body={
                    "startDate": start_date,
                    "endDate": end_date,
                    "dimensions": ["page"],
                    "rowLimit": 10
                }
            ).execute()
        except Exception as e:
            return {"success": False, "error": f"GSC api error: {e}"}
        
        post_clicks = 0
        post_imp = 0
        post_pos = 0.0
        
        for row in resp.get("rows", []):
            if row["keys"][0] == decay.page_url:
                post_clicks = row.get("clicks", 0)
                post_imp = row.get("impressions", 0)
                post_pos = row.get("position", 0.0)
                break
                
        p1_clicks_scaled = (decay.clicks_p1 or 0) * (14/30)
        
        if post_clicks > p1_clicks_scaled * 0.9:
            status = "success" 
        else:
            status = "failed"
            
        decay.recovery_status = status
        decay.recovery_data = json.dumps({
            "post_clicks": post_clicks,
            "post_impressions": post_imp,
            "post_position": round(post_pos, 1)
        })
        db.commit()
        return {
            "success": True, 
            "status": status,
            "data": {
                "post_clicks": post_clicks,
                "post_impressions": post_imp,
                "post_position": round(post_pos, 1)
            }
        }
    except Exception as e:
        db.rollback()
        logger.error(f"Error in track_rewrite_impact: {e}")
        return {"success": False, "error": str(e)}
    finally:
        db.close()

