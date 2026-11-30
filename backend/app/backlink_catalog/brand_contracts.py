"""Reviewed, plain-text workspace snapshots; null means unknown, never inferred."""
import ipaddress
import re
from typing import Annotated, Literal
from urllib.parse import urlsplit
from pydantic import BeforeValidator, Field
from app.schemas.backlink_catalog import Contract, URL


def plain(value):
    if isinstance(value, str) and (not value.strip() or '<' in value or '>' in value
            or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)):
        raise ValueError('invalid_plain_text')
    return value


def public_url(value):
    # Lexical only. No fetch/DNS; future network sinks MUST apply SSRF protection.
    if isinstance(value, str):
        host = urlsplit(value).hostname or ''
        if '.' not in host or host.endswith(('.localhost', '.local', '.internal')):
            raise ValueError('invalid_public_url')
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError('invalid_public_url')
        if any(c in value for c in '<>"') or re.search(r'%(?:3c|3e|22)', value, re.I):
            raise ValueError('invalid_public_url')
    return value


Label = Annotated[str, Field(min_length=1, max_length=255), BeforeValidator(plain)]
Short = Annotated[str, Field(min_length=1, max_length=500), BeforeValidator(plain)]
Long = Annotated[str, Field(min_length=1, max_length=8000), BeforeValidator(plain)]
SiteURL = Annotated[URL, BeforeValidator(public_url)]
Version = Annotated[int, Field(ge=1, le=2147483647)]


class PublicNAP(Contract):
    """Only business information explicitly intended for public citation."""
    business_name: Label | None
    street_address: Short | None
    locality: Label | None
    region: Label | None
    postal_code: Annotated[str, Field(min_length=1, max_length=32), BeforeValidator(plain)] | None
    country_code: Annotated[str, Field(pattern=r'^[A-Z]{2}$')] | None
    phone: Annotated[str, Field(pattern=r'^\+?[0-9 ()-]{3,32}$')] | None


class BrandProfile(Contract):
    schema_version: Literal['backlink-brand-profile/v1']
    brand_name: Label | None
    site_url: SiteURL | None
    short_description: Short | None
    long_description: Long | None
    language: Annotated[str, Field(pattern=r'^[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8}){0,2}$', max_length=32)] | None
    industry: Label | None
    regions: Annotated[list[Label], Field(max_length=20)] | None
    public_nap: PublicNAP | None
    # Supplied text only; this records review intent, not truth/license verification.
    reviewed_claim_text: Long | None


class BrandWrite(Contract):
    expected_version: Annotated[int, Field(ge=0, le=2147483646)]
    profile: BrandProfile


class BrandView(Contract):
    workspace_id: Annotated[int, Field(gt=0)]
    version: Version
    actor_id: Annotated[int, Field(gt=0)]
    created_at: Annotated[int, Field(ge=0)]
    profile: BrandProfile
