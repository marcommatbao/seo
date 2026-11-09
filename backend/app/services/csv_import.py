"""
Parse CSV từ Ahrefs / Semrush / Moz / Generic
→ chuẩn hóa về Backlink model.
"""

from __future__ import annotations
import csv, io, logging
from datetime import datetime, timezone
from typing   import Optional
from uuid     import UUID

from app.models.link_building import (
    Backlink, LinkType, LinkStatus,
    DrTier,
)

logger = logging.getLogger(__name__)

# ── Column mapping cho từng tool ──────

COLUMN_MAP = {
    "ahrefs": {
        "source_url":    ["Referring page URL", "URL From"],
        "target_url":    ["Anchor and target URL", "URL To", "Target URL"],
        "anchor_text":   ["Anchor", "Anchor text"],
        "link_type":     ["Link type", "Type"],
        "domain_rating": ["Domain Rating", "DR"],
        "first_seen":    ["First seen", "Date found"],
        "http_status":   ["HTTP code", "Status"],
    },
    "semrush": {
        "source_url":    ["Source URL", "Page From"],
        "target_url":    ["Target URL", "Page To"],
        "anchor_text":   ["Anchor Text", "Anchor"],
        "link_type":     ["Follow", "Link Attribute"],
        "domain_rating": ["Authority Score", "AS"],
        "first_seen":    ["First Seen", "Date Discovered"],
    },
    "moz": {
        "source_url":    ["Page URL", "Source URL"],
        "target_url":    ["Target URL", "Linked Page"],
        "anchor_text":   ["Anchor Text"],
        "domain_rating": ["Domain Authority", "DA"],
        "spam_score":    ["Spam Score"],
    },
    "generic": {
        # User tự map — tên cột bất kỳ
        "source_url":    ["source_url", "from_url",
                          "referring_url", "page_url"],
        "target_url":    ["target_url", "to_url",
                          "destination_url"],
        "anchor_text":   ["anchor_text", "anchor"],
        "link_type":     ["link_type", "follow",
                          "nofollow"],
        "domain_rating": ["dr", "da",
                          "domain_rating",
                          "domain_authority"],
        "spam_score":    ["spam_score", "spam"],
    },
}


def detect_tool(headers: list[str]) -> str:
    """Auto-detect CSV từ tool nào."""
    headers_lower = [h.lower() for h in headers]

    if "domain rating" in headers_lower \
    or "url from" in headers_lower:
        return "ahrefs"

    if "authority score" in headers_lower \
    or "page from" in headers_lower:
        return "semrush"

    if "domain authority" in headers_lower \
    or "spam score" in headers_lower:
        return "moz"

    return "generic"


def _get_col(
    row:     dict,
    field:   str,
    tool:    str,
    default: Optional[str] = None,
) -> Optional[str]:
    """
    Lấy giá trị từ row theo field mapping.
    """
    candidates = COLUMN_MAP.get(tool, {}).get(
        field, []
    )
    for col in candidates:
        if col in row and row[col]:
            return str(row[col]).strip()
    return default


def _parse_link_type(val: Optional[str]) -> LinkType:
    if not val:
        return LinkType.unknown
    v = val.lower()
    if "nofollow" in v or v in ("false", "0", "no"):
        return LinkType.nofollow
    if "ugc" in v:
        return LinkType.ugc
    if "sponsored" in v:
        return LinkType.sponsored
    if "dofollow" in v or v in ("true", "1", "yes"):
        return LinkType.dofollow
    return LinkType.unknown


def _parse_dr_tier(dr: Optional[int]) -> DrTier:
    if not dr:
        return DrTier.low
    if dr >= 80: return DrTier.premium
    if dr >= 60: return DrTier.high
    if dr >= 30: return DrTier.medium
    return DrTier.low


def parse_csv_file(
    content:      str | bytes,
    workspace_id: int,
) -> tuple[list[dict], str, int]:
    """
    Parse CSV → list of dicts sẵn sàng insert.
    Returns: (rows, detected_tool, total_count)
    """
    if isinstance(content, bytes):
        # Handle BOM
        content = content.decode(
            "utf-8-sig", errors="replace"
        )

    reader  = csv.DictReader(io.StringIO(content))
    headers = reader.fieldnames or []
    tool    = detect_tool(list(headers))
    rows    = []
    now     = datetime.now(timezone.utc)

    for raw in reader:
        source_url = _get_col(raw, "source_url", tool)
        target_url = _get_col(raw, "target_url", tool)

        # Skip nếu thiếu URL cốt lõi
        if not source_url or not target_url:
            continue

        # Normalize URLs
        source_url = source_url.strip()
        target_url = target_url.strip()

        # Lấy source domain + target domain
        from urllib.parse import urlparse
        try:
            source_domain = urlparse(
                source_url
            ).netloc.replace("www.", "")
            target_domain = urlparse(
                target_url
            ).netloc.replace("www.", "")
        except Exception:
            continue

        # Skip nếu domain rỗng (URL malformed, không có netloc)
        if not source_domain or not target_domain:
            continue

        # Parse metrics
        dr_raw  = _get_col(raw, "domain_rating", tool)
        dr      = int(float(dr_raw)) if dr_raw else None

        spam_raw  = _get_col(raw, "spam_score", tool)
        try:
            spam = float(spam_raw) if spam_raw else None
            # Normalize 0-100 → 0.0-1.0 (Moz style)
            if spam and spam > 1:
                spam = spam / 100
        except Exception:
            spam = None

        link_type = _parse_link_type(
            _get_col(raw, "link_type", tool)
        )

        # Parse date
        date_raw = _get_col(raw, "first_seen", tool)
        try:
            first_seen = datetime.fromisoformat(
                date_raw.replace("Z", "+00:00")
            ) if date_raw else now
        except Exception:
            first_seen = now

        rows.append({
            "workspace_id":  workspace_id,
            "target_url":    target_url,
            "target_domain": target_domain,
            "source_url":    source_url,
            "source_domain": source_domain,
            "anchor_text":   _get_col(
                raw, "anchor_text", tool
            ),
            "link_type":     link_type,
            "status":        (
                "nofollow"
                if link_type == LinkType.nofollow
                else "active"
            ),
            "domain_rating": dr,
            "spam_score":    spam,
            "dr_tier":       _parse_dr_tier(dr).value,
            "is_spam":       (spam or 0) > 0.5,
            "data_source":   "csv_import",
            "first_seen_at": first_seen,
        })

    return rows, tool, len(rows)
