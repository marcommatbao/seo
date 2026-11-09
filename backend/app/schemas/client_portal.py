"""
GenSeo AI — Client Portal & White-Label Schemas  ★  Module 13
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ═══════════ 13A — Client Account ═══════════

class ClientAccountOut(BaseModel):
    id: int
    workspace_id: int
    email: str
    display_name: str
    role: str = "viewer"
    is_active: bool = True
    visible_modules: Optional[list] = None
    company_name: Optional[str] = None
    last_login: Optional[datetime] = None
    login_count: int = 0
    class Config:
        from_attributes = True

class ClientCreateRequest(BaseModel):
    workspace_id: int
    email: str
    display_name: str
    role: str = "viewer"
    company_name: str = ""
    visible_modules: list[str] = ["dashboard", "rank_tracker", "backlinks", "reports"]

class ClientUpdateModulesRequest(BaseModel):
    client_id: int
    visible_modules: list[str]


# ═══════════ 13B — White-Label ═══════════

class WhiteLabelOut(BaseModel):
    id: int
    workspace_id: int
    logo_url: Optional[str] = None
    favicon_url: Optional[str] = None
    brand_name: str = "GenSeo AI"
    tagline: Optional[str] = None
    custom_domain: Optional[str] = None
    custom_domain_verified: bool = False
    primary_color: str = "#6366f1"
    secondary_color: str = "#06b6d4"
    accent_color: str = "#22c55e"
    bg_color: str = "#111315"
    sidebar_color: str = "#1A1D21"
    footer_text: Optional[str] = None
    support_email: Optional[str] = None
    is_active: bool = False
    class Config:
        from_attributes = True

class WhiteLabelUpdateRequest(BaseModel):
    workspace_id: int
    brand_name: str = "GenSeo AI"
    logo_url: str = ""
    custom_domain: str = ""
    primary_color: str = "#6366f1"
    secondary_color: str = "#06b6d4"
    accent_color: str = "#22c55e"
    bg_color: str = "#111315"
    sidebar_color: str = "#1A1D21"
    tagline: str = ""
    footer_text: str = ""
    support_email: str = ""


# ═══════════ 13C — Reports ═══════════

class ClientReportOut(BaseModel):
    id: int
    title: str
    report_type: str = "monthly"
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None
    sections: Optional[list] = None
    pdf_url: Optional[str] = None
    shareable_link: Optional[str] = None
    status: str = "generating"
    delivered_via_email: bool = False
    delivered_via_telegram: bool = False
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class GenerateReportRequest(BaseModel):
    workspace_id: int
    client_id: int = 0
    report_type: str = "monthly"
    sections: list[str] = ["rankings", "traffic", "technical", "content", "backlinks"]


# ═══════════ 13D — Approval Workflow ═══════════

class ApprovalRequestOut(BaseModel):
    id: int
    content_type: str
    content_title: Optional[str] = None
    content_url: Optional[str] = None
    preview_url: Optional[str] = None
    status: str = "pending"
    reviewer_name: Optional[str] = None
    reviewer_comment: Optional[str] = None
    inline_comments: Optional[list] = None
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    class Config:
        from_attributes = True

class SubmitApprovalRequest(BaseModel):
    workspace_id: int
    client_id: int = 0
    content_type: str = "blog_post"
    content_title: str
    content_url: str = ""
    preview_url: str = ""
    content_body: str = ""

class ReviewApprovalRequest(BaseModel):
    approval_id: int
    action: str = "approved"   # approved, rejected, revision_requested
    reviewer_name: str = ""
    comment: str = ""
    inline_comments: list[dict] = []


class ClientReviewRequest(BaseModel):
    """
    Review payload for the client-facing endpoint. No `approval_id` (it comes from
    the path) and no `reviewer_name` (taken from the authenticated ClientAccount,
    never client-supplied).
    """
    action: str = "approved"   # approved, rejected, revision_requested
    comment: str = ""
    inline_comments: list[dict] = []
