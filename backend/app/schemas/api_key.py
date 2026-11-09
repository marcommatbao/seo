"""
GenSeo AI — API Key Pydantic schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class ApiKeyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Human label for this key")
    workspace_ids: Optional[List[int]] = Field(
        None, description="Restrict to specific workspaces; null = inherit from your account"
    )
    expires_at: Optional[datetime] = Field(None, description="Expiry date; null = never expires")


class ApiKeyResponse(BaseModel):
    id: int
    name: str
    key_prefix: str
    scopes: List[str]
    workspace_ids: Optional[List[int]]
    is_active: bool
    expires_at: Optional[datetime]
    last_used_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class ApiKeyCreated(ApiKeyResponse):
    """Returned only on creation — includes the plaintext key (shown once)."""
    key: str = Field(..., description="Full API key — save this, it will NOT be shown again")
