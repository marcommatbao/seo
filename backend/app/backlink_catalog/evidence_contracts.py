"""Pure offline evidence values. Adapter assertions are never proof of live origin."""
from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True)
class CaptureEnvelope:
    source_url: str
    final_url: str
    target_url: str
    captured_at: datetime | None = None
    method: Literal['GET', 'browser', 'unknown'] = 'unknown'
    http_status: int | None = None
    content_type: str | None = None
    body_complete: bool | None = None
    truncated: bool | None = None
    browser_rendered: bool | None = None
    js_required: bool | None = None
    login_required: bool | None = None
    challenge: bool | None = None


@dataclass(frozen=True)
class AnchorEvidence:
    ordinal: int
    href: str  # Display only: query and fragment removed; never use for identity.
    text: str
    empty_anchor: bool
    rel: tuple[str, ...]
    nofollow: bool
    sponsored: bool
    ugc: bool
    follow_interpretation: str  # Attribute interpretation, not an SEO guarantee.


@dataclass(frozen=True)
class EvidenceResult:
    state: str
    reason: str | None
    source_url: str | None
    final_url: str | None
    target_url: str | None
    captured_at: datetime | None
    method: str
    http_status: int | None
    content_sha256: str | None
    matches: tuple[AnchorEvidence, ...] = ()
    matches_truncated: bool = False
    verification_scope: str = 'supplied_html_unverified_origin'
    parser_policy: str = 'offline-static-exact/v1'
    source: str = 'caller_supplied_html'
    match_policy: str = 'exact_http_resource_fragment_ignored_no_www_alias'
    freshness: str = 'unknown'
    live_verified: bool = False
    index_status: str = 'unknown'
    claimed_link_policy: None = None
    content_type: str | None = None
    body_complete: bool | None = None
    truncated: bool | None = None
    browser_rendered: bool | None = None
    js_required: bool | None = None
    login_required: bool | None = None
    challenge: bool | None = None
    limitations: tuple[str, ...] = (
        'caller_capture_assertions_not_authenticated', 'static_tokenizer_no_rendering',
    )
