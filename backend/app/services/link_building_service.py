"""
GenSeo AI — Link Building Automation Service  ★  Module 12
==========================================================
12A: Prospect Finder  |  12B: Outreach Email Generator
12C: Campaign Manager |  12D: Link Velocity Monitor
"""

from __future__ import annotations

import json
import logging
# (import random removed — the only users fabricated metrics; see 12A/12D notes)
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
# 12A — Link Prospect Finder
# ═══════════════════════════════════════════════════════════════

# 12A — Link Prospect Finder  ·  REMOVED 2026-08-20
#
# ProspectFinderService.find_prospects() never discovered anything. It walked a
# hardcoded SAMPLE_PROSPECTS list — invented domains, DR scores, traffic numbers,
# contact names and email addresses ("techblog.vn", DR 62, editor@techblog.vn,
# "Minh Trần", ...) — and wrote those rows into the LinkProspect table as though
# they had been found by analysis. Nothing imported it: the Link Building page
# called /link-building/prospects/search, a route that was never registered, and
# the 404 was swallowed. That accident is the only reason fabricated contacts
# never reached customer data.
#
# Deleted rather than left dormant, so nobody "fixes" the 404 by wiring the UI
# back to it. A real implementation needs an actual backlink data source
# (DataForSEO Backlinks API is already integrated elsewhere in this codebase,
# and it is metered/paid) — build it against that, never against a sample array.
# Until then the UI says the feature is unavailable and points at Competitor
# Gap, which is genuine analysis.


# ═══════════════════════════════════════════════════════════════
# 12B — AI Outreach Email Generator
# ═══════════════════════════════════════════════════════════════

class OutreachEmailService:
    """Generate personalized outreach emails using AI."""

    TEMPLATES = {
        "guest_post": {
            "subject": "Guest Post Collaboration — {site_name}",
            "body": """Xin chào {first_name},

Tôi là [Your Name] từ [Your Brand]. Tôi đã theo dõi {site_name} từ lâu và rất ấn tượng với bài viết "{article_title}" gần đây.

Tôi muốn đề xuất viết một bài guest post chất lượng cao cho {site_name} về chủ đề liên quan đến niche của bạn. Bài viết sẽ:

✅ 100% original, không AI-generated
✅ Ít nhất 2,000 từ với data/research cụ thể
✅ Bao gồm infographic/hình ảnh chất lượng
✅ Phù hợp hoàn toàn với editorial guidelines của bạn

Tôi có thể gửi 2-3 đề xuất topic để bạn chọn. Bạn nghĩ sao?

Trân trọng,
[Your Name]""",
        },
        "broken_link": {
            "subject": "Broken Link Found on {site_name} — Quick Fix",
            "body": """Xin chào {first_name},

Tôi đang đọc bài viết tuyệt vời "{article_title}" trên {site_name} và nhận thấy một link bị hỏng:

🔗 Link chết: {broken_link_url}

Tôi có một bài viết chất lượng có thể thay thế hoàn hảo:
→ {replacement_url}

Bài viết này cover cùng chủ đề, được cập nhật mới nhất 2026, và có đầy đủ data/research.

Đây chỉ là gợi ý nhỏ — hy vọng giúp ích cho readers của bạn! 🙂

Trân trọng,
[Your Name]""",
        },
        "resource_page": {
            "subject": "Resource Suggestion for {site_name}",
            "body": """Xin chào {first_name},

Tôi thấy trang resources "{article_title}" trên {site_name} rất hữu ích cho cộng đồng.

Tôi muốn gợi ý thêm một resource mà readers của bạn sẽ thấy giá trị:
→ {replacement_url}

Resource này bao gồm:
✅ Hướng dẫn chi tiết step-by-step
✅ Data nghiên cứu mới nhất 2026
✅ Free templates/tools đi kèm

Nếu phù hợp, rất vui nếu được thêm vào danh sách resources!

Trân trọng,
[Your Name]""",
        },
        "digital_pr": {
            "subject": "Exclusive Data/Story for {site_name}",
            "body": """Xin chào {first_name},

Tôi từ [Your Brand], chúng tôi vừa hoàn thành nghiên cứu/khảo sát mới:

📊 "[Research Title]"
Highlights:
• Data point 1: [interesting statistic]
• Data point 2: [surprising finding]
• Data point 3: [actionable insight]

Nghiên cứu này chưa publish ở đâu — tôi muốn offer exclusive cho {site_name}.

Bạn có muốn xem full report? Tôi có thể gửi ngay.

Trân trọng,
[Your Name]""",
        },
    }

    @staticmethod
    async def generate_email(prospect_id: int, template_type: str, custom_value_prop: str, db, use_ai: bool = True) -> dict:
        """Generate a personalized outreach email for a prospect."""
        from app.models.link_building import LinkProspect, OutreachEmail

        prospect = db.query(LinkProspect).filter(LinkProspect.id == prospect_id).first()
        if not prospect:
            return {"error": "Prospect not found"}

        vars_dict = {
            "first_name": prospect.contact_name or "bạn",
            "site_name": prospect.domain,
            "article_title": prospect.page_title or "nội dung",
            "broken_link_url": prospect.broken_link_url or "",
            "replacement_url": prospect.replacement_url or "[Your URL]",
        }

        subject, body = "", ""

        if use_ai:
            import json
            from app.core.gemini import get_gemini_model
            model = get_gemini_model(json_mode=True)

            prompt = f"""Viết email outreach xin backlink (link building) gửi cho {vars_dict['first_name']} (đại diện {vars_dict['site_name']}).
Mong muốn: Đặt link hoặc hợp tác Guest Post qua bài viết "{vars_dict['article_title']}".
Loại outreach: {template_type}
Giá trị cung cấp thêm từ chúng tôi: {custom_value_prop if custom_value_prop else 'Nội dung chất lượng cao, có dẫn chứng và data cụ thể'}

Yêu cầu CỰC KỲ QUAN TRỌNG:
1. Viết email lịch sự, cá nhân hóa, tự nhiên và chuyên nghiệp bằng Tiếng Việt.
2. Ngắn gọn (3-4 đoạn nhỏ), đi thẳng vào vấn đề, không vòng vo.
3. KHÔNG KHUÔN MẪU, văn phong cởi mở, không tạo áp lực.
4. CHỈ TRẢ VỀ JSON hợp lệ với format: {{"subject": "Tiêu đề email", "body": "Nội dung email..."}}
"""
            try:
                response = await model.generate_content_async(prompt)
                text = response.text.strip()
                if text.startswith("```"):
                    text = text.split("```")[1].replace("json", "", 1).strip()
                data = json.loads(text)
                subject = data.get("subject", "")
                body = data.get("body", "")
            except Exception as e:
                logger.warning(f"AI Email Generation failed: {e}. Falling back to template.")
                use_ai = False

        if not use_ai or not subject:
            template = OutreachEmailService.TEMPLATES.get(template_type, OutreachEmailService.TEMPLATES["guest_post"])
            subject = template["subject"].format(**vars_dict)
            body = template["body"].format(**vars_dict)
            if custom_value_prop:
                body = body.replace("✅ 100% original", f"✅ {custom_value_prop}\n✅ 100% original")

        email = OutreachEmail(
            prospect_id=prospect_id, template_type=template_type,
            subject=subject, body=body, personalization_vars=vars_dict,
            sequence_step=1, status="draft",
        )
        db.add(email)
        db.commit()
        db.refresh(email)

        return {
            "id": email.id, "subject": subject, "body": body,
            "template_type": template_type, "variables": vars_dict,
        }

    @staticmethod
    def get_follow_up_templates() -> list[dict]:
        """Return follow-up email templates."""
        return [
            {"step": 2, "delay_days": 3, "subject": "Quick follow-up — {site_name}",
             "body": "Xin chào {first_name}, tôi gửi email trước đó về cơ hội hợp tác. Bạn đã có cơ hội xem chưa? Rất mong nhận phản hồi!"},
            {"step": 3, "delay_days": 7, "subject": "Lần cuối — cơ hội hợp tác {site_name}",
             "body": "Xin chào {first_name}, đây là follow-up cuối cùng. Nếu bạn không quan tâm, tôi hoàn toàn hiểu. Chúc {site_name} phát triển!"},
        ]


# ═══════════════════════════════════════════════════════════════
# 12C — Outreach Campaign Manager
# ═══════════════════════════════════════════════════════════════

class CampaignManagerService:
    """Manage outreach campaigns with stats tracking."""

    @staticmethod
    async def get_campaign_stats(workspace_id: int, db) -> dict:
        """Get aggregate campaign stats for a workspace."""
        from app.models.link_building import OutreachCampaign

        campaigns = db.query(OutreachCampaign).filter(
            OutreachCampaign.workspace_id == workspace_id
        ).all()

        total_sent = sum(c.emails_sent or 0 for c in campaigns)
        total_opened = sum(c.emails_opened or 0 for c in campaigns)
        total_replied = sum(c.emails_replied or 0 for c in campaigns)
        total_won = sum(c.links_won or 0 for c in campaigns)

        return {
            "total_campaigns": len(campaigns),
            "total_sent": total_sent,
            "total_opened": total_opened,
            "total_replied": total_replied,
            "total_won": total_won,
            "open_rate": round(total_opened / total_sent * 100, 1) if total_sent else 0,
            "reply_rate": round(total_replied / total_sent * 100, 1) if total_sent else 0,
            "win_rate": round(total_won / total_replied * 100, 1) if total_replied else 0,
        }


# ═══════════════════════════════════════════════════════════════
# 12D — Link Velocity Monitor
# ═══════════════════════════════════════════════════════════════

# 12D — Link Velocity Monitor  ·  REMOVED 2026-08-20
#
# LinkVelocityService.get_velocity_summary() fabricated metrics two ways:
#
#   1. With no backlinks on file it invented eight weeks of history with
#      random.randint() — new/lost link counts, spam counts, DA buckets — wrote
#      them into LinkVelocityRecord and returned them as measurements, complete
#      with a "safe"/"warning"/"danger" risk verdict.
#   2. BOTH branches (including the one computing from real Backlink rows)
#      attached _generate_disavow(), which returned invented spam domains
#      ("spam-directory-123.com", "link-farm-vn.net", ...) as disavow advice.
#      Acting on that would mean disavowing domains that never linked to you.
#
# Nothing imported it — the live GET /link-building/velocity route reads
# LinkVelocitySnapshot, populated by _take_velocity_snapshot_sync() in
# api/routes/link_building.py, which counts real Backlink rows. Deleted so the
# fabricating version cannot be mistaken for the real one.
