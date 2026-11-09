"""
Schema Validation + Duplicate-Risk Assessor
===========================================
Deeper than schema_generator.validate_jsonld(): on top of JSON/structure checks
it scores duplicate risk (vs RankMath/Yoast), flags missing required fields, and
catches content mismatches (FAQPage without enough Q&A, HowTo without steps).
"""
from __future__ import annotations

import json

_ARTICLE_TYPES = {"Article", "BlogPosting", "NewsArticle"}
_REQUIRED_ARTICLE = ["headline", "description", "image", "author"]


def _nodes(data) -> list:
    if isinstance(data, dict) and "@graph" in data:
        g = data["@graph"]
        return g if isinstance(g, list) else []
    return [data] if isinstance(data, dict) else []


def assess(schema_json: str, *, has_seo_plugin: bool = False,
           faq_count: int = 0, step_count: int = 0) -> dict:
    """
    Returns {valid, duplicate_risk: low|medium|high, errors[], warnings[], types[]}.
    `errors` = blocking (invalid). `warnings` = non-blocking advisories.
    """
    errors: list[str] = []
    warnings: list[str] = []

    if not schema_json or not schema_json.strip():
        # empty schema is "valid" (nothing to inject) — not an error
        return {"valid": True, "duplicate_risk": "low", "errors": [], "warnings": [], "types": []}

    try:
        data = json.loads(schema_json)
    except Exception as e:
        return {"valid": False, "duplicate_risk": "low",
                "errors": [f"JSON không hợp lệ: {e}"], "warnings": [], "types": []}

    nodes = _nodes(data)
    if not nodes:
        errors.append("Không tìm thấy node schema (cần object hoặc @graph).")
    if isinstance(data, dict) and "@context" not in data:
        errors.append("Thiếu @context.")

    types: list[str] = []
    seen: list[str] = []
    has_article = False
    for n in nodes:
        if not isinstance(n, dict):
            errors.append("Mỗi node phải là object.")
            continue
        t = n.get("@type")
        if not t:
            errors.append("Node thiếu @type.")
            continue
        types.append(t)
        if t in seen:
            errors.append(f"Trùng @type '{t}' trên cùng một trang.")
        seen.append(t)

        if t in _ARTICLE_TYPES:
            has_article = True
            for f in _REQUIRED_ARTICLE:
                if not n.get(f):
                    warnings.append(f"{t}: thiếu '{f}' (rich result yếu hơn).")
        if t == "FAQPage":
            me = n.get("mainEntity") or []
            if len(me) < 3:
                warnings.append(f"FAQPage chỉ có {len(me)} câu hỏi (nên ≥3 để đủ mạnh).")
        if t == "HowTo":
            st = n.get("step") or []
            if len(st) < 2:
                warnings.append(f"HowTo chỉ có {len(st)} bước (nên ≥2).")

    # Article + BlogPosting both present = semantic duplicate.
    if len({t for t in types if t in _ARTICLE_TYPES}) > 1:
        errors.append("Có nhiều hơn 1 loại Article/BlogPosting cùng trang — trùng ngữ nghĩa.")

    # Content-mismatch (from the live parse, not just the JSON).
    if "FAQPage" in types and faq_count and faq_count < 3:
        warnings.append(f"FAQ thực tế chỉ {faq_count} câu — FAQPage có thể bị Google bỏ qua.")
    if "HowTo" in types and step_count and step_count < 2:
        warnings.append("HowTo thiếu chuỗi bước rõ ràng.")

    # Duplicate-risk vs SEO plugin.
    duplicate_risk = "low"
    if has_seo_plugin and has_article:
        duplicate_risk = "high"
        warnings.append("Site có RankMath/Yoast + bạn xuất Article → NGUY CƠ TRÙNG cao. "
                        "Dùng chế độ 'An toàn' để bỏ Article.")
    elif any("thiếu" in w for w in warnings):
        duplicate_risk = "medium"

    return {
        "valid": not errors,
        "duplicate_risk": duplicate_risk,
        "errors": errors,
        "warnings": warnings,
        "types": types,
    }
