"""
GenSeo AI — Audit Log Pydantic Schemas
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field


# ──────────────────────────────────────────────────────────────────────
# Constants — standard action names
# ──────────────────────────────────────────────────────────────────────

class AuditAction:
    CREATE   = "CREATE"
    UPDATE   = "UPDATE"
    DELETE   = "DELETE"
    PUBLISH  = "PUBLISH"
    LOGIN    = "LOGIN"
    LOGOUT   = "LOGOUT"
    API_CALL = "API_CALL"
    EXPORT   = "EXPORT"
    IMPORT   = "IMPORT"
    # HTTP middleware auto-generates: "POST /api/v1/articles"


class AuditEntity:
    ARTICLE   = "article"
    WORKSPACE = "workspace"
    USER      = "user"
    KEYWORD   = "keyword"
    API_KEY   = "api_key"
    SETTING   = "setting"
    BACKLINK  = "backlink"
    INDEX_URL = "index_url"


# ──────────────────────────────────────────────────────────────────────
# Create — used by audit_log_service.log_action()
# ──────────────────────────────────────────────────────────────────────

class AuditLogCreate(BaseModel):
    workspace_id:   Optional[int]   = None
    user_id:        Optional[int]   = None
    user_email:     Optional[str]   = None
    user_role:      Optional[str]   = None

    action:         str             = Field(..., description="e.g. CREATE, UPDATE, DELETE, PUBLISH")
    entity_type:    Optional[str]   = None
    entity_id:      Optional[str]   = None
    entity_name:    Optional[str]   = None

    payload_before: Optional[Any]   = None
    payload_after:  Optional[Any]   = None

    http_method:    Optional[str]   = None
    http_path:      Optional[str]   = None
    status_code:    Optional[int]   = None

    ip_address:     Optional[str]   = None
    user_agent:     Optional[str]   = None

    status:         str             = "success"
    error_message:  Optional[str]   = None


# ──────────────────────────────────────────────────────────────────────
# Response — returned by API
# ──────────────────────────────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    id:             int
    created_at:     datetime

    workspace_id:   Optional[int]   = None
    user_id:        Optional[int]   = None
    user_email:     Optional[str]   = None
    user_role:      Optional[str]   = None

    action:         str
    entity_type:    Optional[str]   = None
    entity_id:      Optional[str]   = None
    entity_name:    Optional[str]   = None

    payload_before: Optional[Any]   = None
    payload_after:  Optional[Any]   = None

    http_method:    Optional[str]   = None
    http_path:      Optional[str]   = None
    status_code:    Optional[int]   = None

    ip_address:     Optional[str]   = None
    user_agent:     Optional[str]   = None

    status:         str
    error_message:  Optional[str]   = None

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────────────────────────────
# Paginated list response
# ──────────────────────────────────────────────────────────────────────

class AuditLogListResponse(BaseModel):
    total:  int
    page:   int
    limit:  int
    items:  list[AuditLogResponse]


# ──────────────────────────────────────────────────────────────────────
# Query filters
# ──────────────────────────────────────────────────────────────────────

class AuditLogFilters(BaseModel):
    workspace_id:   Optional[int]       = None
    user_id:        Optional[int]       = None
    user_email:     Optional[str]       = None
    action:         Optional[str]       = None   # exact match
    entity_type:    Optional[str]       = None
    entity_id:      Optional[str]       = None
    status:         Optional[str]       = None   # "success" | "failed"
    date_from:      Optional[datetime]  = None
    date_to:        Optional[datetime]  = None
    page:           int                 = Field(default=1, ge=1)
    limit:          int                 = Field(default=50, ge=1, le=500)
    # SaaS Phase 1 — phạm vi khách: log thuộc các workspace HOẶC do các user này
    # thực hiện. None = không giới hạn (superadmin).
    scope_workspace_ids: Optional[List[int]] = None
    scope_user_ids:      Optional[List[int]] = None
