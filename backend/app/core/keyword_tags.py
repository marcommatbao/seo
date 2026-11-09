"""
Predefined keyword tags for the Rank Tracker.
The `tracked_keywords.tags` column (JSON) already exists — this is just the
canonical palette the UI renders and the API validates against.
"""
from __future__ import annotations

KEYWORD_TAGS = [
    {"id": "brand",         "label": "Brand",      "color": "#01696f"},
    {"id": "product",       "label": "Product",    "color": "#006494"},
    {"id": "blog",          "label": "Blog",       "color": "#437a22"},
    {"id": "competitor",    "label": "Competitor", "color": "#a12c7b"},
    {"id": "local",         "label": "Local",      "color": "#da7101"},
    {"id": "informational", "label": "Info",       "color": "#7a39bb"},
    {"id": "commercial",    "label": "Commercial", "color": "#d19900"},
]

VALID_TAG_IDS = {t["id"] for t in KEYWORD_TAGS}

import re as _re

_MAX_TAG_LEN = 40


def _norm_custom(t) -> str:
    """Normalise a free-form group tag: collapse whitespace, trim, cap length."""
    return _re.sub(r"\s+", " ", str(t)).strip()[:_MAX_TAG_LEN]


def sanitize_tags(tags) -> list[str]:
    """Keep the predefined tag ids AND custom 'service group' tags (free-form,
    normalised), de-duplicated case-insensitively, order preserved. Custom
    groups (e.g. 'Tạo mã QR') are stored verbatim and rendered with a default
    colour by the UI."""
    if not isinstance(tags, list):
        return []
    seen, out = set(), []
    for raw in tags:
        if raw in VALID_TAG_IDS:
            key, val = raw, raw
        else:
            val = _norm_custom(raw)
            if not val:
                continue
            key = val.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(val)
    return out
