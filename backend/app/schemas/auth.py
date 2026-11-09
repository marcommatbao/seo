"""
GenSeo AI — Auth Schemas
"""
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional, List
from datetime import datetime

_VALID_ROLES = {"viewer", "editor", "admin", "superadmin"}


def _bcrypt_max_bytes(v):
    # bcrypt 5 từ chối mật khẩu > 72 byte (tiếng Việt có dấu 2-3 byte/ký tự)
    if v is not None and len(v.encode("utf-8")) > 72:
        raise ValueError("Mật khẩu quá dài (tối đa 72 byte — khoảng 24-72 ký tự tuỳ dấu)")
    return v


class UserBase(BaseModel):
    email: EmailStr = Field(..., max_length=254)
    display_name: str = Field(..., min_length=1, max_length=100)
    role: str = Field("viewer", pattern=r"^(viewer|editor|admin|superadmin)$")
    workspace_ids: List[int] = []
    is_active: bool = True
    avatar_url: Optional[str] = Field(None, max_length=500)

    @field_validator("role")
    @classmethod
    def role_must_be_valid(cls, v: str) -> str:
        if v not in _VALID_ROLES:
            raise ValueError(f"Role must be one of: {', '.join(_VALID_ROLES)}")
        return v


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=128)

    _pw_bytes = field_validator("password")(_bcrypt_max_bytes)


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = Field(None, max_length=254)
    display_name: Optional[str] = Field(None, min_length=1, max_length=100)
    role: Optional[str] = Field(None, pattern=r"^(viewer|editor|admin|superadmin)$")
    workspace_ids: Optional[List[int]] = None
    is_active: Optional[bool] = None
    avatar_url: Optional[str] = Field(None, max_length=500)
    password: Optional[str] = Field(None, min_length=8, max_length=128)

    _pw_bytes = field_validator("password")(_bcrypt_max_bytes)


class UserOut(UserBase):
    id: int
    account_id: Optional[int] = None
    last_login: Optional[datetime] = None
    login_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserOut


class TokenData(BaseModel):
    email: Optional[str] = None
    user_id: Optional[int] = None
    role: Optional[str] = None


class LoginRequest(BaseModel):
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=128)


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(..., max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    _pw_bytes = field_validator("new_password")(_bcrypt_max_bytes)
