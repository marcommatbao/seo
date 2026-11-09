"""
GenSeo AI — Weekly SEO Summary Service  ★  v1.0
===================================================
Aggregates 7-day GSC/GA4 data into a structured weekly digest.
Uses Gemini AI ONLY for summarization — all data is real GSC metrics.

Flow:
  1. Pull GSC data for current vs. previous week
  2. Calculate deltas for Clicks, Impressions, CTR, Position
  3. Identify Top Gainers and Top Losers
  4. Feed structured data to Gemini → produces a professional summary
  5. Push summary to Telegram as a formatted message
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from app.models.database import SessionLocal
from app.models.workspace import Workspace

logger = logging.getLogger(__name__)

# Khi một lời gọi GSC lỗi (rate-limit, mạng, auth hỏng), các hàm _fetch_* trả về
# None — KHÔNG trả về 0/[] — để không ai nhầm "gọi hỏng" thành "tuần này bằng 0".
# Một số 0 bịa ra sẽ biến thành "-100% traffic" trong báo cáo Telegram và trong
# JSON đưa cho Gemini, tức là tin xấu giả không phân biệt được với tin xấu thật.
GSC_FETCH_FAILED_NOTE = "chưa lấy được (lỗi GSC)"


# ═══════════════════════════════════════════════════════════════
#  1. Generate Weekly Summary
# ═══════════════════════════════════════════════════════════════

async def generate_weekly_summary(workspace_id: int) -> dict:
    """Generate a complete weekly SEO summary for a workspace."""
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
        # Current week: 7 days ago → 3 days ago (GSC delay)
        cw_end = now - timedelta(days=3)
        cw_start = cw_end - timedelta(days=6)
        # Previous week
        pw_end = cw_start - timedelta(days=1)
        pw_start = pw_end - timedelta(days=6)

        # ── Fetch site-wide totals ──
        cw_totals = _fetch_totals(service, site_url, cw_start, cw_end)
        pw_totals = _fetch_totals(service, site_url, pw_start, pw_end)

        # Không có số liệu tuần này thì KHÔNG dựng báo cáo. Thà không có báo cáo
        # còn hơn gửi một báo cáo dựng trên số 0 bịa ra (sẽ thành "-100%").
        if cw_totals is None:
            return {
                "success": False,
                "error": f"Dữ liệu tổng quan tuần này {GSC_FETCH_FAILED_NOTE} — chưa tạo được báo cáo, thử lại sau.",
            }

        # ── Fetch page-level data ──
        cw_pages = _fetch_pages(service, site_url, cw_start, cw_end)
        pw_pages = _fetch_pages(service, site_url, pw_start, pw_end)

        # ── Fetch keyword data ──
        cw_queries = _fetch_queries(service, site_url, cw_start, cw_end)
        pw_queries = _fetch_queries(service, site_url, pw_start, pw_end)

        # Mọi mục lấy hụt đều được ghi lại ở đây rồi đi thẳng vào report,
        # tin nhắn Telegram và JSON đưa cho Gemini — không im lặng nuốt.
        data_issues: list[str] = []

        # ── Calculate deltas (chỉ khi CẢ HAI tuần đều lấy được số thật) ──
        delta_note: Optional[str] = None
        if pw_totals is None:
            delta_note = f"Dữ liệu tổng quan tuần trước {GSC_FETCH_FAILED_NOTE} — không so sánh được tuần này với tuần trước."
            data_issues.append(delta_note)
            clicks_delta = imp_delta = ctr_delta = pos_delta = None
        else:
            clicks_delta = _pct(pw_totals["clicks"], cw_totals["clicks"])
            imp_delta = _pct(pw_totals["impressions"], cw_totals["impressions"])
            ctr_delta = cw_totals["ctr"] - pw_totals["ctr"]
            pos_delta = cw_totals["position"] - pw_totals["position"]
            if clicks_delta is None or imp_delta is None:
                delta_note = "Tuần trước không có click/impression nào nên không tính được % thay đổi."
                data_issues.append(delta_note)

        # ── Top Gainers / Losers (Pages) ──
        changes = []
        pages_comparable = cw_pages is not None and pw_pages is not None
        if not pages_comparable:
            missing = [w for w, d in (("tuần này", cw_pages), ("tuần trước", pw_pages)) if d is None]
            data_issues.append(
                f"Dữ liệu URL {' và '.join(missing)} {GSC_FETCH_FAILED_NOTE} — không xếp hạng được URL tăng/giảm."
            )
        else:
            pw_map = {p["url"]: p for p in pw_pages}
            for p in cw_pages:
                prev = pw_map.get(p["url"])
                if prev and prev["clicks"] >= 3:
                    change = _pct(prev["clicks"], p["clicks"])
                    if change is None:   # không có mốc so sánh → bỏ qua, không bịa 0
                        continue
                    changes.append({**p, "prev_clicks": prev["clicks"], "change_pct": change})

        changes.sort(key=lambda x: x["change_pct"], reverse=True)
        top_gainers = changes[:5]
        top_losers = sorted(changes, key=lambda x: x["change_pct"])[:5]

        # ── Top Gainers / Losers (Keywords) ──
        q_changes = []
        queries_comparable = cw_queries is not None and pw_queries is not None
        if not queries_comparable:
            missing = [w for w, d in (("tuần này", cw_queries), ("tuần trước", pw_queries)) if d is None]
            data_issues.append(
                f"Dữ liệu từ khóa {' và '.join(missing)} {GSC_FETCH_FAILED_NOTE} — không xếp hạng được từ khóa tăng/giảm."
            )
        else:
            pw_qmap = {q["query"]: q for q in pw_queries}
            for q in cw_queries:
                prev = pw_qmap.get(q["query"])
                if prev and prev["clicks"] >= 3:
                    change = _pct(prev["clicks"], q["clicks"])
                    if change is None:
                        continue
                    q_changes.append({**q, "prev_clicks": prev["clicks"], "change_pct": change})

        q_changes.sort(key=lambda x: x["change_pct"], reverse=True)
        top_keyword_gainers = q_changes[:5]
        top_keyword_losers = sorted(q_changes, key=lambda x: x["change_pct"])[:5]

        # ── Build structured report ──
        report = {
            "workspace": ws.name,
            "site_url": site_url,
            "period": f"{cw_start.strftime('%d/%m')} - {cw_end.strftime('%d/%m/%Y')}",
            "overview": {
                "clicks": cw_totals["clicks"],
                "clicks_delta": _round_or_none(clicks_delta, 1),
                "impressions": cw_totals["impressions"],
                "impressions_delta": _round_or_none(imp_delta, 1),
                "avg_ctr": round(cw_totals["ctr"], 2),
                "ctr_delta": _round_or_none(ctr_delta, 2),
                "avg_position": round(cw_totals["position"], 1),
                "position_delta": _round_or_none(pos_delta, 1),
                # delta = null nghĩa là CHƯA SO SÁNH ĐƯỢC, không phải "không đổi".
                "delta_available": clicks_delta is not None and imp_delta is not None,
                "delta_note": delta_note,
            },
            # Trạng thái thật của từng mảng dữ liệu — đi kèm báo cáo ra Telegram
            # và vào JSON đưa cho Gemini để không ai suy diễn trên số bịa.
            "data_status": {
                "overview_comparable": pw_totals is not None,
                "pages_comparable": pages_comparable,
                "queries_comparable": queries_comparable,
                "issues": data_issues,
            },
            "top_gainers": [
                {
                    "url": g["url"],
                    "clicks": g["clicks"],
                    "prev_clicks": g["prev_clicks"],
                    "change": f"+{g['change_pct']:.0f}%",
                }
                for g in top_gainers if g["change_pct"] > 0
            ][:5],
            "top_losers": [
                {
                    "url": l["url"],
                    "clicks": l["clicks"],
                    "prev_clicks": l["prev_clicks"],
                    "change": f"{l['change_pct']:.0f}%",
                }
                for l in top_losers if l["change_pct"] < 0
            ][:5],
            "top_keywords_gainers": [
                {
                    "query": g["query"],
                    "clicks": g["clicks"],
                    "prev_clicks": g["prev_clicks"],
                    "change": f"+{g['change_pct']:.0f}%",
                }
                for g in top_keyword_gainers if g["change_pct"] > 0
            ][:5],
            "top_keywords_losers": [
                {
                    "query": l["query"],
                    "clicks": l["clicks"],
                    "prev_clicks": l["prev_clicks"],
                    "change": f"{l['change_pct']:.0f}%",
                }
                for l in top_keyword_losers if l["change_pct"] < 0
            ][:5],
        }

        # ── GEO/AEO Score (latest snapshot, best-effort) ──
        report["geo"] = _fetch_geo_score(db, workspace_id)

        # ── Content Health (bounded, best-effort) ──
        report["content_health"] = _fetch_content_health(db, workspace_id)

        # ── Generate AI Summary ──
        ai_summary = await _generate_ai_summary(report)
        report["ai_summary"] = ai_summary

        # ── Build Telegram message ──
        telegram_msg = _build_telegram_message(report)
        report["telegram_message"] = telegram_msg

        return {"success": True, "report": report}

    except Exception as exc:
        logger.error("Weekly summary failed: %s", exc, exc_info=True)
        return {"success": False, "error": str(exc)}
    finally:
        db.close()


# ═══════════════════════════════════════════════════════════════
#  2. Send to Telegram
# ═══════════════════════════════════════════════════════════════

async def send_weekly_telegram(workspace_id: int) -> dict:
    """Generate and send the weekly summary to Telegram."""
    result = await generate_weekly_summary(workspace_id)
    if not result.get("success"):
        return result

    report = result["report"]
    msg = report.get("telegram_message", "")

    if not msg:
        return {"success": False, "error": "No message generated"}

    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws or not ws.telegram_chat_id or not ws.telegram_bot_token:
            return {"success": False, "error": "Telegram chưa cấu hình"}

        from app.services.telegram_service import send_from_workspace
        sent = await send_from_workspace(ws, msg)
        if not sent:
            return {"success": False, "error": "Gửi Telegram thất bại"}

        return {"success": True, "sent": True}
    except Exception as e:
        logger.error("Telegram send failed: %s", e)
        return {"success": False, "error": str(e)}
    finally:
        db.close()


# ═══════════════════════════════════════════════════════════════
#  Helpers
# ═══════════════════════════════════════════════════════════════

def _fetch_totals(service, site_url: str, start, end) -> Optional[dict]:
    """Fetch site-wide totals from GSC.

    Returns None nếu lời gọi GSC lỗi — khác hẳn với dict toàn 0, nghĩa là GSC
    trả lời thành công nhưng tuần đó thật sự không có dữ liệu.
    """
    try:
        resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start.strftime("%Y-%m-%d"),
                "endDate": end.strftime("%Y-%m-%d"),
                "type": "web",
            },
        ).execute()
        rows = resp.get("rows", [])
        if rows:
            r = rows[0]
            return {
                "clicks": r.get("clicks", 0),
                "impressions": r.get("impressions", 0),
                "ctr": r.get("ctr", 0) * 100,
                "position": r.get("position", 0),
            }
        # GSC trả lời OK nhưng không có dòng nào → số 0 này là số THẬT.
        return {"clicks": 0, "impressions": 0, "ctr": 0, "position": 0}
    except Exception as e:
        logger.error("GSC totals fetch failed: %s", e)
        return None


def _fetch_pages(service, site_url: str, start, end) -> Optional[list[dict]]:
    """Fetch page-level data from GSC. None = gọi hỏng, [] = thật sự rỗng."""
    try:
        resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start.strftime("%Y-%m-%d"),
                "endDate": end.strftime("%Y-%m-%d"),
                "dimensions": ["page"],
                "rowLimit": 50,
                "type": "web",
            },
        ).execute()
        return [
            {
                "url": r["keys"][0],
                "clicks": r.get("clicks", 0),
                "impressions": r.get("impressions", 0),
            }
            for r in resp.get("rows", [])
        ]
    except Exception as e:
        logger.error("GSC pages fetch failed: %s", e)
        return None


def _fetch_queries(service, site_url: str, start, end) -> Optional[list[dict]]:
    """Fetch query-level data from GSC. None = gọi hỏng, [] = thật sự rỗng."""
    try:
        resp = service.searchanalytics().query(
            siteUrl=site_url,
            body={
                "startDate": start.strftime("%Y-%m-%d"),
                "endDate": end.strftime("%Y-%m-%d"),
                "dimensions": ["query"],
                "rowLimit": 50,
                "type": "web",
            },
        ).execute()
        return [
            {
                "query": r["keys"][0],
                "clicks": r.get("clicks", 0),
                "impressions": r.get("impressions", 0),
            }
            for r in resp.get("rows", [])
        ]
    except Exception as e:
        logger.error("GSC queries fetch failed: %s", e)
        return None


def _pct(old: float, new: float) -> Optional[float]:
    """% thay đổi. None = KHÔNG tính được (tuần trước bằng 0 → không có mốc so
    sánh); 0.0 chỉ dành cho trường hợp thật sự không đổi."""
    if old == 0:
        return 0.0 if not new else None
    return ((new - old) / old) * 100


def _round_or_none(value: Optional[float], digits: int) -> Optional[float]:
    """Giữ nguyên None thay vì biến nó thành 0 khi làm tròn."""
    return None if value is None else round(value, digits)


async def _generate_ai_summary(report: dict) -> str:
    """Use Gemini to write a brief professional summary."""
    from app.config import get_settings
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return ""

    try:
        from google import genai
        from google.genai import types

        client = __import__("app.core.gemini", fromlist=["gemini_client"]).gemini_client(settings.GEMINI_API_KEY, 45000)

        prompt = f"""Bạn là một Chuyên gia SEO Cấp cao. Hãy phân tích báo cáo hiệu suất tuần qua và đưa ra Insights thực chiến dành cho team triển khai.

Dữ liệu JSON báo cáo tuần (tổng quan, URL tăng/giảm, Từ khóa tăng/giảm):
{json.dumps(report, ensure_ascii=False, indent=2)}

YÊU CẦU:
1. Trả về ĐÚNG nội dung nhận xét và chiến lược tuần tới, KHÔNG bao gồm tiêu đề "Báo cáo tuần" ở đầu (để tránh lặp lại tiêu đề Telegram).
2. Cấu trúc bài viết gồm 2 phần rõ ràng (chọn lọc top 1-2 highlight quan trọng nhất chứ không liệt kê lại toàn bộ số):
   - 🎯 Tình Hình Tuần Qua (Đánh giá chung qua data, có gì đáng chú ý ở URLs và Keywords không?)
   - ⚡ Chiến Lược Trọng Tâm Mới (Đề xuất 2-3 hành động xử lý các trang rớt top, tận dụng các trang đang lên).
3. Ngôn từ ngắn gọn, dứt khoát, chuyên nghiệp (sử dụng gạch đầu dòng Markdown). Tuyệt đối không bịa số liệu, chỉ chẩn đoán dựa vào JSON.
4. QUAN TRỌNG — dữ liệu thiếu: trường nào có giá trị null (ví dụ clicks_delta, impressions_delta) nghĩa là CHƯA LẤY ĐƯỢC/CHƯA SO SÁNH ĐƯỢC, KHÔNG phải bằng 0 và KHÔNG phải "không đổi". Nếu "data_status" liệt kê issues hoặc có *_comparable = false, hãy nói thẳng phần đó chưa có dữ liệu để đánh giá; tuyệt đối không suy ra xu hướng tăng/giảm (nhất là "sụt giảm mạnh") cho phần đó."""

        try:
            from app.services.policy_adapter_service import get_guardrails_block
            _gb = get_guardrails_block("weekly_summary")
            if _gb:
                prompt = f"{prompt}\n\n{_gb}"
        except Exception:
            pass

        response = await client.aio.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(thinking_config=types.ThinkingConfig(thinking_budget=0), 
                temperature=0.3,
                max_output_tokens=1024,
            ),
        )
        return response.text.strip()
    except Exception as e:
        logger.error("AI summary generation failed: %s", e)
        return ""


def _fmt_delta(value: Optional[float], fmt: str) -> str:
    """Delta chưa tính được thì nói thẳng, KHÔNG in '+0.0%' như thể không đổi."""
    if value is None:
        return "chưa so sánh được"
    return fmt.format(value)


def _delta_arrow(value: Optional[float]) -> str:
    if value is None:
        return "❔"
    return "📈" if value >= 0 else "📉"


def _build_telegram_message(report: dict) -> str:
    """Build formatted Telegram message from report data."""
    ov = report["overview"]

    # Direction arrows
    click_arrow = _delta_arrow(ov.get("clicks_delta"))
    imp_arrow = _delta_arrow(ov.get("impressions_delta"))

    lines = [
        f"🗓 *BÁO CÁO SEO TUẦN*",
        f"📍 {report['workspace']} | {report['period']}",
        "",
        f"━━━ TỔNG QUAN ━━━",
        f"{click_arrow} Clicks: *{ov['clicks']:,}* ({_fmt_delta(ov.get('clicks_delta'), '{:+.1f}%')})",
        f"{imp_arrow} Impressions: *{ov['impressions']:,}* ({_fmt_delta(ov.get('impressions_delta'), '{:+.1f}%')})",
        f"🎯 CTR: *{ov['avg_ctr']:.2f}%* ({_fmt_delta(ov.get('ctr_delta'), '{:+.2f}%')})",
        f"📊 Avg Position: *#{ov['avg_position']:.1f}* ({_fmt_delta(ov.get('position_delta'), '{:+.1f}')})",
    ]

    # Thiếu dữ liệu thì báo NGAY dưới tổng quan, trước mọi nhận định.
    issues = (report.get("data_status") or {}).get("issues") or []
    if issues:
        lines.append("")
        lines.append("━━━ ⚠️ THIẾU DỮ LIỆU ━━━")
        for issue in issues:
            lines.append(f"• {issue}")

    if report.get("top_gainers"):
        lines.append("")
        lines.append("━━━ TOP TĂNG ━━━")
        for g in report["top_gainers"][:3]:
            short_url = g["url"].split("/")[-1] or g["url"].split("/")[-2]
            lines.append(f"🟢 /{short_url[:30]} → {g['change']}")

    if report.get("top_losers"):
        lines.append("")
        lines.append("━━━ TOP GIẢM ━━━")
        for l in report["top_losers"][:3]:
            short_url = l["url"].split("/")[-1] or l["url"].split("/")[-2]
            lines.append(f"🔴 /{short_url[:30]} → {l['change']}")

    if report.get("top_keywords_gainers"):
        lines.append("")
        lines.append("━━━ TOP KEYWORDS TĂNG ━━━")
        for k in report["top_keywords_gainers"][:3]:
            lines.append(f"🟢 {k['query'][:30]} → {k['change']}")

    if report.get("top_keywords_losers"):
        lines.append("")
        lines.append("━━━ TOP KEYWORDS GIẢM ━━━")
        for k in report["top_keywords_losers"][:3]:
            lines.append(f"🔴 {k['query'][:30]} → {k['change']}")

    geo = report.get("geo")
    if geo and geo.get("has_data"):
        lines.append("")
        lines.append("━━━ 🌐 GEO SCORE ━━━")
        chg = geo.get("geo_score_change", 0.0)
        chg_str = f" ({'+' if chg >= 0 else ''}{chg} vs lần trước)" if chg else ""
        lines.append(f"Điểm GEO: {geo['geo_score']}/100{chg_str}")
        for e in geo.get("engines", []):
            if e.get("coverage_pct") is None:
                continue
            lines.append(
                f"{e['icon']} {e['name']}: {e['coverage_pct']}% "
                f"({e['cited']}/{e['total']} keyword)"
            )
        gaps = geo.get("weak_engine")
        if gaps:
            lines.append(f"⚠️ Cần cải thiện citation trên: {gaps}")

    health = report.get("content_health")
    if health and health.get("has_data"):
        c = health["counts"]
        lines.append("")
        lines.append("━━━ 📊 CONTENT HEALTH ━━━")
        lines.append(f"🟢 Healthy: {c.get('healthy', 0)} · 🟡 Declining: {c.get('declining', 0)} · 🔴 At Risk: {c.get('at_risk', 0)} · 🆘 Critical: {c.get('critical', 0)}")
        worst = health.get("worst", [])
        if worst:
            lines.append("Cần xử lý gấp:")
            for w in worst[:3]:
                kw = w.get("primary_keyword") or w.get("title") or "bài viết"
                act = {"optimize": "Optimize", "refresh": "Refresh", "rewrite": "Viết lại"}.get(w.get("recommended_action"), w.get("recommended_action"))
                lines.append(f"🆘 {kw[:40]} ({w['health_score']}/100) → {act}")

    if report.get("ai_summary"):
        lines.append("")
        lines.append("━━━ AI PHÂN TÍCH ━━━")
        lines.append(report["ai_summary"][:500])

    return "\n".join(lines)


def _fetch_geo_score(db, workspace_id: int) -> dict:
    """Latest GEO Score + per-engine coverage for the weekly Telegram summary."""
    try:
        from app.models.ai_visibility import AIVisibilitySnapshot
        from app.core.geo_engines import GEO_ENGINES, SCORING_ENGINES, compute_geo_score
        from sqlalchemy import desc

        snaps = (
            db.query(AIVisibilitySnapshot)
            .filter(AIVisibilitySnapshot.workspace_id == workspace_id)
            .order_by(desc(AIVisibilitySnapshot.scan_date))
            .limit(2)
            .all()
        )
        if not snaps:
            return {"has_data": False}
        snap = snaps[0]
        total = snap.total_prompts_scanned or 0
        if not total:
            return {"has_data": False}

        def _eff(s):
            if s.geo_score:
                return s.geo_score
            tk = s.total_prompts_scanned or 0
            if not tk:
                return 0.0
            return compute_geo_score({
                GEO_ENGINES[k]["platform"]: (getattr(s, f'{GEO_ENGINES[k]["platform"]}_citations', 0) or 0) / tk
                for k in SCORING_ENGINES
            })

        geo_score = _eff(snap)
        change = round(geo_score - _eff(snaps[1]), 1) if len(snaps) > 1 else 0.0

        engines = []
        worst = None
        for k in SCORING_ENGINES:
            cfg = GEO_ENGINES[k]
            cit = getattr(snap, f'{cfg["platform"]}_citations', 0) or 0
            pct = round((cit / total) * 100, 1)
            engines.append({"icon": cfg["icon"], "name": cfg["name"],
                            "coverage_pct": pct, "cited": cit, "total": total})
            if worst is None or pct < worst[1]:
                worst = (cfg["name"], pct)

        return {
            "has_data": True,
            "geo_score": geo_score,
            "geo_score_change": change,
            "engines": engines,
            "weak_engine": worst[0] if worst and worst[1] < 50 else None,
        }
    except Exception as exc:
        logger.warning("GEO score fetch for weekly summary failed: %s", exc)
        return {"has_data": False}


def _fetch_content_health(db, workspace_id: int) -> dict:
    """Bounded content-health counts + worst articles for the weekly summary."""
    try:
        from app.services.content_health_service import compute_workspace_health
        results = compute_workspace_health(workspace_id, db)
        if not results:
            return {"has_data": False}
        counts = {"healthy": 0, "declining": 0, "at_risk": 0, "critical": 0}
        for r in results:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        worst = sorted(
            [r for r in results if r["recommended_action"] != "none"],
            key=lambda x: x["health_score"],
        )[:3]
        return {"has_data": True, "counts": counts, "worst": worst}
    except Exception as exc:
        logger.warning("Content health fetch for weekly summary failed: %s", exc)
        return {"has_data": False}
