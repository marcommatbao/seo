"""Versioned, immutable allowlist. Never serialize a Workspace model."""
import re
from datetime import datetime
from typing import Literal
from urllib.parse import parse_qsl, urlsplit, urlunsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

MAX_BYTES = 131072
MAX_ROWS = 25


def public_url(value: str, *, site: bool = False) -> str:
    value = value.strip()
    if len(value) > 500 or any(c.isspace() or ord(c) < 32 for c in value) or "\\" in value:
        raise ValueError("Invalid URL")
    if "://" not in value:
        value = "https://" + value
    u = urlsplit(value)
    if u.scheme.lower() not in ("http", "https") or not u.hostname or u.username or u.password or u.fragment:
        raise ValueError("Invalid public URL")
    _ = u.port
    # Only explicitly harmless public routing parameters survive; values remain bounded.
    if u.query and (not site or any(k not in ("lang", "page") or not re.fullmatch(r"[A-Za-z0-9_-]{1,16}", v)
                                  for k, v in parse_qsl(u.query, keep_blank_values=True, strict_parsing=True))):
        raise ValueError("Unsafe URL query")
    return urlunsplit((u.scheme.lower(), u.netloc.lower(), u.path, u.query, ""))


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Metadata(Strict):
    name: str = Field(min_length=1, max_length=255)
    site_url: str = Field(max_length=500)
    platform_type: Literal["wordpress", "nextjs", "cms_headless", "matbao_news"] = "wordpress"
    wp_api_url: str | None = Field(default=None, max_length=500)
    nextjs_api_url: str | None = Field(default=None, max_length=500)
    news_api_url: str | None = Field(default=None, max_length=500)
    public_url_pattern: str | None = Field(default=None, max_length=500)
    language: str = Field(default="vi", min_length=1, max_length=10)
    timezone: str = Field(default="Asia/Ho_Chi_Minh", max_length=50)
    niche: str | None = Field(default=None, max_length=255)
    industry: str | None = Field(default=None, max_length=100)
    brand_colors: str | None = Field(default=None, max_length=255)
    site_color: str = Field(default="#3B82F6", max_length=20)
    ga4_property_id: str | None = Field(default=None, pattern=r"^[0-9]{1,30}$")
    ga4_measurement_id: str | None = Field(default=None, pattern=r"^G-[A-Z0-9]{1,30}$")
    gsc_property: str | None = Field(default=None, max_length=500)
    monthly_target: StrictInt = Field(default=0, ge=0, le=10000)
    news_default_machuyenmuc: StrictInt | None = Field(default=None, ge=0, le=10000)
    news_default_servicetype: StrictInt | None = Field(default=None, ge=0, le=10000)

    @field_validator("name")
    @classmethod
    def name_valid(cls, v):
        if not v.strip():
            raise ValueError("Empty name")
        return v.strip()

    @field_validator("site_url")
    @classmethod
    def site(cls, v):
        return public_url(v, site=True)

    @field_validator("wp_api_url", "nextjs_api_url", "news_api_url", "public_url_pattern")
    @classmethod
    def endpoint(cls, v):
        return public_url(v) if v is not None else None

    @field_validator("gsc_property")
    @classmethod
    def gsc(cls, v):
        if v is None:
            return v
        if v.startswith("sc-domain:") and re.fullmatch(r"sc-domain:[A-Za-z0-9.-]{1,253}", v):
            return v
        return public_url(v)

    @field_validator("timezone")
    @classmethod
    def zone(cls, v):
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Invalid timezone") from None
        return v

    @field_validator("site_color", "brand_colors")
    @classmethod
    def colors(cls, v):
        if v is not None and not re.fullmatch(r"#[0-9A-Fa-f]{6}(\s*,\s*#[0-9A-Fa-f]{6}){0,15}", v):
            raise ValueError("Invalid colors")
        return v


ALLOWLIST = tuple(Metadata.model_fields)


class TransferFile(Strict):
    format: Literal["genseo-workspace-metadata"]
    version: Literal[1]
    source_label: str = Field(min_length=1, max_length=100)
    exported_at: datetime
    workspaces: tuple[Metadata, ...] = Field(min_length=1, max_length=MAX_ROWS)

    @field_validator("version", mode="before")
    @classmethod
    def version_integer(cls, v):
        if type(v) is not int:
            raise ValueError("Invalid version")
        return v

    @field_validator("exported_at")
    @classmethod
    def timestamp(cls, v):
        if v.tzinfo is None:
            raise ValueError("Timestamp requires timezone")
        return v


class ExportRequest(Strict):
    workspace_ids: list[StrictInt] = Field(min_length=1, max_length=MAX_ROWS)


class ApplyRequest(Strict):
    preview_token: str = Field(min_length=1, max_length=200000)
