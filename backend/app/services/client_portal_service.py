"""
GenSeo AI — Client Portal & White-Label Service  ★  Module 13
==============================================================
13A: Client Workspace     |  13B: White-Label Dashboard
13C: Automated Reports    |  13D: Approval Workflow
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone

from app.services.auth_service import AuthService

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════
# 13A — Client Workspace Service
# ═══════════════════════════════════════════════════════════════

class ClientWorkspaceService:
    """Manage client accounts with workspace-scoped access."""

    @staticmethod
    async def create_client(workspace_id: int, email: str, display_name: str,
                            role: str, company_name: str, visible_modules: list, db) -> dict:
        from app.models.client_portal import ClientAccount
        from app.models.auth import User
        from sqlalchemy import func

        # Client and staff identities must never share an email: staff
        # lookups resolve by email, so a shared address would let a client
        # login stand in for the staff account.
        if db.query(User).filter(func.lower(User.email) == email.strip().lower()).first():
            return {"error": "Email này đã thuộc về một tài khoản nội bộ"}

        pw = str(uuid.uuid4())[:12]
        client = ClientAccount(
            workspace_id=workspace_id, email=email,
            display_name=display_name,
            password_hash=AuthService.get_password_hash(pw),
            role=role, company_name=company_name,
            visible_modules=visible_modules,
        )
        db.add(client)
        db.commit()
        db.refresh(client)
        logger.info("👤 Created client: %s (%s)", display_name, email)
        return {
            "id": client.id, "email": email, "display_name": display_name,
            "role": role, "temp_password": pw,
            "visible_modules": visible_modules,
            "message": f"Client created. Temp password: {pw}",
        }

    @staticmethod
    async def update_modules(client_id: int, visible_modules: list, db) -> dict:
        from app.models.client_portal import ClientAccount

        client = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
        if not client:
            return {"error": "Client not found"}
        client.visible_modules = visible_modules
        db.commit()
        return {"id": client_id, "visible_modules": visible_modules}

    @staticmethod
    async def delete_client(client_id: int, db) -> dict:
        from app.models.client_portal import ClientAccount, ClientReport, ApprovalRequest

        client = db.query(ClientAccount).filter(ClientAccount.id == client_id).first()
        if not client:
            return {"error": "Client not found"}

        # Detach (not delete) historical reports/approvals — they're real SEO
        # work product and should survive the client account being removed;
        # without this, the FK constraint on client_id raises on db.commit().
        db.query(ClientReport).filter(ClientReport.client_id == client_id).update(
            {ClientReport.client_id: None}
        )
        db.query(ApprovalRequest).filter(ApprovalRequest.client_id == client_id).update(
            {ApprovalRequest.client_id: None}
        )
        db.delete(client)
        db.commit()
        return {"status": "success", "message": "Client deleted"}

    @staticmethod
    async def authenticate_client(email: str, password: str, db) -> dict:
        from app.models.client_portal import ClientAccount
        from starlette.concurrency import run_in_threadpool

        client = db.query(ClientAccount).filter(ClientAccount.email == email).first()
        # bcrypt off the event loop, and always once (dummy hash for unknown
        # emails) so response time does not reveal which emails are clients.
        pw_ok = await run_in_threadpool(
            AuthService.verify_password_or_dummy, password,
            client.password_hash if client else None,
        )
        if not client or not pw_ok:
            return {"error": "Invalid credentials"}
            
        if not client.is_active:
            return {"error": "Account is inactive"}
            
        client.last_login = datetime.now(timezone.utc)
        client.login_count += 1
        db.commit()
        
        # Issue JWT specifically for client use
        token = AuthService.create_access_token(
            data={"sub": client.email, "role": "client", "typ": "client",
                  "id": client.id, "workspace_id": client.workspace_id}
        )
        return {
            "access_token": token,
            "user": {
                "id": client.id,
                "email": client.email,
                "display_name": client.display_name,
                "role": "client",
                "workspace_id": client.workspace_id,
                "visible_modules": client.visible_modules
            }
        }


# ═══════════════════════════════════════════════════════════════
# 13B — White-Label Service
# ═══════════════════════════════════════════════════════════════

class WhiteLabelService:
    """Manage white-label branding configuration."""

    @staticmethod
    async def get_or_create_config(workspace_id: int, db) -> dict:
        from app.models.client_portal import WhiteLabelConfig

        config = db.query(WhiteLabelConfig).filter(
            WhiteLabelConfig.workspace_id == workspace_id
        ).first()
        if not config:
            config = WhiteLabelConfig(workspace_id=workspace_id)
            db.add(config)
            db.commit()
            db.refresh(config)

        return {
            "id": config.id, "brand_name": config.brand_name,
            "logo_url": config.logo_url, "custom_domain": config.custom_domain,
            "custom_domain_verified": config.custom_domain_verified,
            "primary_color": config.primary_color, "secondary_color": config.secondary_color,
            "accent_color": config.accent_color, "bg_color": config.bg_color,
            "sidebar_color": config.sidebar_color,
            "tagline": config.tagline, "footer_text": config.footer_text,
            "support_email": config.support_email, "is_active": config.is_active,
        }

    @staticmethod
    async def update_config(workspace_id: int, data: dict, db) -> dict:
        from app.models.client_portal import WhiteLabelConfig

        config = db.query(WhiteLabelConfig).filter(
            WhiteLabelConfig.workspace_id == workspace_id
        ).first()
        if not config:
            config = WhiteLabelConfig(workspace_id=workspace_id)
            db.add(config)

        for key in ["brand_name", "logo_url", "custom_domain",
                     "primary_color", "secondary_color", "accent_color",
                     "bg_color", "sidebar_color", "tagline",
                     "footer_text", "support_email"]:
            if key in data and data[key]:
                setattr(config, key, data[key])

        config.is_active = True
        db.commit()
        db.refresh(config)
        logger.info("🎨 White-label config updated for workspace %d", workspace_id)
        return {"status": "updated", "brand_name": config.brand_name}


# ═══════════════════════════════════════════════════════════════
# 13C — Automated Report Service
# ═══════════════════════════════════════════════════════════════

class ClientReportService:
    """Generate and deliver automated client reports — each section pulls
    real data for the workspace; sections with nothing to show say so
    honestly instead of falling back to placeholder numbers."""

    @staticmethod
    def _rankings_section(workspace_id: int, db) -> dict:
        from app.models.rank_tracker import TrackedKeyword
        keywords = (
            db.query(TrackedKeyword)
            .filter(TrackedKeyword.workspace_id == workspace_id, TrackedKeyword.is_active == True)
            .all()
        )
        if not keywords:
            return {"title": "🏆 Rankings Movement", "highlights": [],
                    "summary": "Chưa có từ khóa nào được theo dõi cho workspace này."}
        improved = sorted(
            [k for k in keywords if k.change_7d and k.change_7d > 0],
            key=lambda k: k.change_7d, reverse=True,
        )
        highlights = [
            {"keyword": k.keyword, "prev": k.previous_position, "curr": k.current_position,
             "change": f"+{k.change_7d}"}
            for k in improved[:5]
        ]
        total = len(keywords)
        up_count = len(improved)
        changes = [k.change_7d for k in keywords if k.change_7d]
        avg_change = round(sum(changes) / len(changes), 1) if changes else 0.0
        return {
            "title": "🏆 Rankings Movement",
            "highlights": highlights,
            "summary": f"{up_count}/{total} keywords tăng hạng, avg thay đổi {avg_change} bậc (7 ngày qua)",
        }

    @staticmethod
    async def _traffic_section(workspace_id: int) -> dict:
        from app.services.ga4_service import ga4_service
        result = await ga4_service.get_overview(workspace_id)
        if not result.get("success"):
            return {"title": "📊 Traffic Overview (GA4)", "has_data": False,
                     "note": result.get("error", "GA4 chưa kết nối")}
        return {
            "title": "📊 Traffic Overview (GA4)", "has_data": True,
            "metrics": {
                "sessions": result.get("sessions", 0),
                "users": result.get("users", 0),
                "pageviews": result.get("pageviews", 0),
                "bounce_rate": result.get("bounce_rate", 0),
                "conversions": result.get("conversions", 0),
            },
        }

    @staticmethod
    def _technical_section(workspace_id: int, db) -> dict:
        from app.models.seo_audit import AuditSession, AuditIssue
        session = (
            db.query(AuditSession)
            .filter(AuditSession.workspace_id == workspace_id, AuditSession.status == "completed")
            .order_by(AuditSession.completed_at.desc())
            .first()
        )
        if not session:
            return {"title": "🔧 Technical Issues", "has_data": False,
                     "note": "Chưa có lượt audit kỹ thuật nào hoàn thành cho workspace này."}
        issues = db.query(AuditIssue).filter(AuditIssue.session_id == session.id).all()
        fixed = [i for i in issues if i.is_fixed]
        pending = [i for i in issues if not i.is_fixed]
        return {
            "title": "🔧 Technical Issues", "has_data": True,
            "issues_found": len(issues), "issues_fixed": len(fixed),
            "critical": [f"{i.title} → Fixed" for i in fixed if i.severity == "critical"][:5],
            "pending": [i.title for i in pending][:5],
        }

    @staticmethod
    def _content_section(workspace_id: int, db) -> dict:
        from app.models.article import Article
        articles = (
            db.query(Article)
            .filter(Article.workspace_id == workspace_id, Article.status != "deleted")
            .order_by(Article.updated_at.desc())
            .limit(5)
            .all()
        )
        if not articles:
            return {"title": "📝 Content Published", "articles": [],
                     "note": "Chưa có bài viết nào trong Content Engine cho workspace này."}
        return {
            "title": "📝 Content Published",
            "articles": [
                {"title": a.title or a.primary_keyword or "(chưa có tiêu đề)",
                 "status": a.status, "word_count": a.word_count or 0}
                for a in articles
            ],
        }

    @staticmethod
    def _backlinks_section(workspace_id: int, db) -> dict:
        from app.models.backlink import BacklinkProfile
        profile = db.query(BacklinkProfile).filter(BacklinkProfile.workspace_id == workspace_id).first()
        if not profile:
            return {"title": "🔗 Backlinks Gained/Lost", "has_data": False,
                     "note": "Chưa có lượt scan backlink nào cho workspace này."}
        gained = profile.new_links_7d or 0
        lost = profile.lost_links_7d or 0
        return {
            "title": "🔗 Backlinks Gained/Lost", "has_data": True,
            "gained": gained, "lost": lost, "net": gained - lost,
            "total_backlinks": profile.total_backlinks or 0,
            "referring_domains": profile.referring_domains or 0,
        }

    @staticmethod
    def _gbp_section(workspace_id: int, db) -> dict:
        from app.models.local_seo import GBPProfile
        profile = db.query(GBPProfile).filter(GBPProfile.workspace_id == workspace_id).first()
        if not profile:
            return {"title": "📍 GBP Performance", "has_data": False,
                     "note": "Chưa kết nối Google Business Profile cho workspace này."}
        return {
            "title": "📍 GBP Performance", "has_data": True,
            "impressions": (profile.impressions_search or 0) + (profile.impressions_maps or 0),
            "calls": profile.clicks_phone or 0,
            "directions": profile.clicks_directions or 0,
            "reviews_total": profile.total_reviews or 0,
            "avg_rating": profile.average_rating or 0.0,
        }

    @staticmethod
    async def generate_report(workspace_id: int, client_id: int,
                              report_type: str, sections: list, db) -> dict:
        from app.models.client_portal import ClientReport

        now = datetime.now(timezone.utc)
        if report_type == "weekly":
            period_start = now - timedelta(weeks=1)
        elif report_type == "biweekly":
            period_start = now - timedelta(weeks=2)
        else:
            period_start = now - timedelta(days=30)

        section_builders = {
            "rankings": lambda: ClientReportService._rankings_section(workspace_id, db),
            "traffic": lambda: ClientReportService._traffic_section(workspace_id),
            "technical": lambda: ClientReportService._technical_section(workspace_id, db),
            "content": lambda: ClientReportService._content_section(workspace_id, db),
            "backlinks": lambda: ClientReportService._backlinks_section(workspace_id, db),
            "gbp": lambda: ClientReportService._gbp_section(workspace_id, db),
        }
        report_sections = []
        for s in sections:
            builder = section_builders.get(s)
            if not builder:
                continue
            result = builder()
            if hasattr(result, "__await__"):
                result = await result
            report_sections.append(result)

        # NOTE — PDF export and public sharing are NOT implemented.
        #
        # `pdf_url` / `shareable_link` used to be set to `/reports/{id}.pdf` and
        # `/r/{id}`, but nothing ever served those paths:
        #   * No PDF is rendered. Nothing in this method (or anywhere else)
        #     writes a file for the report — `sections` is the whole artifact.
        #   * Neither path is routed. The only StaticFiles mount is `/media`
        #     (see main.py), and there is no `/reports` or `/r` route, so both
        #     URLs 404 for every caller that tries to open them.
        # They are left NULL rather than stored as dead links, so the API never
        # claims a download/share that does not exist. `ClientReportOut` already
        # types both as Optional[str] = None, and no frontend or test reads them.
        #
        # Making these real needs: a PDF renderer, a file store + authenticated
        # download route, and (for sharing) a persisted signed/expiring token
        # plus a public viewer page — same conclusion as the sibling
        # `seo_report.create_shareable_link` fix. Deliberately not faked here.
        report = ClientReport(
            workspace_id=workspace_id, client_id=client_id if client_id else None,
            title=f"SEO Report — {report_type.capitalize()} ({now.strftime('%d/%m/%Y')})",
            report_type=report_type,
            period_start=period_start, period_end=now,
            sections=report_sections,
            pdf_url=None,
            shareable_link=None,
            status="ready",
        )
        db.add(report)
        db.commit()
        db.refresh(report)

        logger.info("📄 Report generated: %s", report.title)
        return {
            "id": report.id, "title": report.title,
            "sections": report_sections,
            "pdf_url": None,
            "shareable_link": None,
            "export_available": False,
            "detail": "Báo cáo đã tạo. Tải PDF và chia sẻ link công khai chưa khả dụng "
                      "(chưa có bộ sinh PDF và trang xem báo cáo), hãy xem trực tiếp "
                      "các mục trong hệ thống.",
            "status": "ready",
        }


# ═══════════════════════════════════════════════════════════════
# 13D — Approval Workflow Service
# ═══════════════════════════════════════════════════════════════

class ApprovalWorkflowService:
    """Content approval workflow for client sign-off."""

    @staticmethod
    async def submit_for_approval(workspace_id: int, client_id: int,
                                  content_type: str, content_title: str,
                                  content_url: str, preview_url: str,
                                  content_body: str, db) -> dict:
        from app.models.client_portal import ApprovalRequest

        # NOTE — `preview_url` is caller-supplied and is NOT generated here.
        #
        # It used to fall back to `/preview/{uuid4[:8]}` when the caller passed
        # nothing, which fabricated a link that resolves to nothing:
        #   * No such route exists. There is no `/preview/...` endpoint in the
        #     backend and no `/preview` page in the Next.js app — every
        #     generated link 404s.
        #   * Nothing is stored behind it. The random hex is never persisted as
        #     a lookup key, so even a future viewer page could not resolve it.
        # An absent preview is now stored as NULL rather than a dead link, so
        # the API never claims a preview that does not exist. A caller that has
        # a real preview (e.g. a staging URL for the content under review) still
        # passes it through unchanged — same honest-null rule as the sibling
        # `ClientReportService.generate_report` fix for `pdf_url`/`shareable_link`.
        clean_preview = (preview_url or "").strip() or None
        approval = ApprovalRequest(
            workspace_id=workspace_id,
            client_id=client_id if client_id else None,
            content_type=content_type,
            content_title=content_title,
            content_url=content_url,
            preview_url=clean_preview,
            content_body=content_body,
        )
        db.add(approval)
        db.commit()
        db.refresh(approval)

        logger.info("📋 Approval submitted: %s", content_title)
        result = {
            "id": approval.id, "content_title": content_title,
            "preview_url": approval.preview_url,
            "preview_available": bool(approval.preview_url),
            "status": "pending",
        }
        if not approval.preview_url:
            result["detail"] = ("Yêu cầu duyệt đã tạo. Không có bản xem trước "
                                "(người gửi không cung cấp link xem trước), "
                                "hãy xem nội dung trực tiếp trong yêu cầu.")
        return result

    @staticmethod
    async def review_approval(approval_id: int, action: str,
                              reviewer_name: str, comment: str,
                              inline_comments: list, db) -> dict:
        from app.models.client_portal import ApprovalRequest

        approval = db.query(ApprovalRequest).filter(
            ApprovalRequest.id == approval_id
        ).first()
        if not approval:
            return {"error": "Approval request not found"}

        approval.status = action
        approval.reviewer_name = reviewer_name
        approval.reviewer_comment = comment
        approval.inline_comments = inline_comments
        approval.reviewed_at = datetime.now(timezone.utc)
        db.commit()

        logger.info("✅ Approval %d -> %s by %s", approval_id, action, reviewer_name)
        return {
            "id": approval_id, "status": action,
            "reviewer": reviewer_name, "comment": comment,
        }
