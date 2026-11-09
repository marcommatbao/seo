"""
Schema (JSON-LD) Generator — DETERMINISTIC
==========================================
Builds Schema.org JSON-LD from an Article's existing fields (no LLM), so output
is predictable + validatable. Supports Article/BlogPosting, FAQPage (parsed from
real Q&A in the HTML), and HowTo (parsed from "Bước N"/"Step N" headings).

De-dup with WordPress SEO plugins: RankMath/Yoast already auto-generate an
Article/BlogPosting block from the focus keyword. So for the `wordpress` target
we EMIT ONLY the value-add blocks (FAQPage/HowTo) and let the plugin own Article.
For `nextjs` (no plugin) we emit the full graph (Article + FAQ + HowTo).
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

try:
    from bs4 import BeautifulSoup
except Exception:  # pragma: no cover
    BeautifulSoup = None

_HOWTO_HEADING = re.compile(r"^\s*(?:bước|step)\s*\d+\s*[:.\-–]?\s*(.+)$", re.I)


# ── helpers ──────────────────────────────────────────────────────────────
def _strip(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def _first_image(article) -> str | None:
    # prefer images_json url, else first <img src> in content
    try:
        for img in json.loads(article.images_json or "[]"):
            u = img.get("url") if isinstance(img, dict) else None
            if u:
                return u
    except Exception:
        pass
    m = re.search(r'<img[^>]+src="(https?://[^"]+)"', article.content_html or "", re.I)
    return m.group(1) if m else None


def _iso(dt) -> str | None:
    if not dt:
        return None
    if getattr(dt, "tzinfo", None) is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def parse_faqs(content_html: str) -> list[dict]:
    """Extract Q&A from headings that end with '?' (answer = text until next heading)."""
    if not content_html or BeautifulSoup is None:
        return []
    soup = BeautifulSoup(content_html, "html.parser")
    faqs: list[dict] = []
    for h in soup.find_all(["h2", "h3"]):
        q = h.get_text(" ", strip=True)
        if not q.endswith("?"):
            continue
        parts = []
        for sib in h.find_next_siblings():
            if sib.name in ("h2", "h3"):
                break
            txt = sib.get_text(" ", strip=True)
            if txt:
                parts.append(txt)
        answer = " ".join(parts).strip()
        if q and answer and len(answer) > 15:
            faqs.append({"question": q, "answer": answer[:1000]})
    return faqs


def parse_howto_steps(content_html: str) -> list[dict]:
    """Extract steps from headings like 'Bước 1: ...' / 'Step 2 - ...'."""
    if not content_html or BeautifulSoup is None:
        return []
    soup = BeautifulSoup(content_html, "html.parser")
    steps: list[dict] = []
    for h in soup.find_all(["h2", "h3"]):
        m = _HOWTO_HEADING.match(h.get_text(" ", strip=True))
        if not m:
            continue
        name = m.group(1).strip()
        parts = []
        for sib in h.find_next_siblings():
            if sib.name in ("h2", "h3"):
                break
            txt = sib.get_text(" ", strip=True)
            if txt:
                parts.append(txt)
        text = " ".join(parts).strip()
        if name:
            steps.append({"name": name[:110], "text": (text or name)[:500]})
    return steps


# ── per-type builders ────────────────────────────────────────────────────
def generate_article_schema(article, workspace) -> tuple[dict, list[str]]:
    warnings: list[str] = []
    headline = (article.meta_title or article.title or "").strip()[:110]
    desc = (article.meta_description or _strip(article.content_html)[:160]).strip()
    image = _first_image(article)
    if not image:
        warnings.append("Thiếu ảnh (image) — rich result cần ít nhất 1 ảnh.")
    published = _iso(getattr(article, "published_at", None)) or _iso(getattr(article, "created_at", None))
    if not getattr(article, "published_at", None):
        warnings.append("Bài chưa publish — datePublished tạm dùng ngày tạo.")
    site = (workspace.site_url or "").rstrip("/") if workspace else ""
    url = getattr(article, "wp_post_url", None) or site or None
    if not getattr(article, "wp_post_url", None):
        warnings.append("Chưa có URL bài (mainEntityOfPage tạm dùng domain).")

    publisher = {"@type": "Organization", "name": (workspace.name if workspace else "") or "Website",
                 **({"url": site} if site else {})}
    # No structured author column → fall back to the site as Organization author.
    author = {"@type": "Organization", "name": (workspace.name if workspace else "") or "Website"}
    warnings.append("Chưa có tác giả riêng — dùng tên site làm author. Thêm tác giả để E-E-A-T tốt hơn.")

    schema = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": headline,
        "description": desc,
        **({"image": [image]} if image else {}),
        "author": author,
        "publisher": publisher,
        **({"datePublished": published} if published else {}),
        "dateModified": _iso(getattr(article, "updated_at", None)) or published,
        **({"mainEntityOfPage": {"@type": "WebPage", "@id": url}} if url else {}),
        "keywords": ", ".join([k for k in [getattr(article, "primary_keyword", None),
                                           getattr(article, "focus_keyword", None)] if k]),
        **({"articleSection": workspace.niche} if workspace and getattr(workspace, "niche", None) else {}),
    }
    return schema, warnings


def generate_faq_schema(faqs: list[dict]) -> dict | None:
    if len(faqs) < 3:
        return None
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": f["question"],
             "acceptedAnswer": {"@type": "Answer", "text": f["answer"]}}
            for f in faqs
        ],
    }


def generate_howto_schema(article, steps: list[dict]) -> dict | None:
    if len(steps) < 2:
        return None
    return {
        "@context": "https://schema.org",
        "@type": "HowTo",
        "name": (article.title or "")[:110],
        "step": [
            {"@type": "HowToStep", "position": i + 1, "name": s["name"], "text": s["text"]}
            for i, s in enumerate(steps)
        ],
    }


def detect_schema_type(article, faqs=None, steps=None) -> dict:
    faqs = faqs if faqs is not None else parse_faqs(article.content_html or "")
    steps = steps if steps is not None else parse_howto_steps(article.content_html or "")
    types = ["BlogPosting"]
    if len(faqs) >= 3:
        types.append("FAQPage")
    if len(steps) >= 2:
        types.append("HowTo")
    return {"types": types, "faq_count": len(faqs), "step_count": len(steps)}


# ── orchestrator (decision engine, 4 modes) ───────────────────────────────
SCHEMA_MODES = ("disabled", "auto_safe", "custom_append_only", "custom_override")


def build_schema(article, workspace, schema_mode: str = "auto_safe",
                 has_seo_plugin: bool = False, target: str | None = None) -> dict:
    """
    Decision engine. Returns {schema_type, schema_json, graph, warnings,
    detected, schema_mode, has_seo_plugin, duplicate_risk}.

    `has_seo_plugin`: True when the WP site runs RankMath/Yoast (they already
    emit Article/BlogPosting). `target` is a back-compat shim:
    'wordpress' → has_seo_plugin=True, 'nextjs' → has_seo_plugin=False.

    Modes:
      disabled            → nothing.
      auto_safe (default) → suppress Article when a plugin is present (avoid
                            duplicate); include Article only when no plugin.
      custom_append_only  → only FAQ/HowTo (never Article), regardless of plugin.
      custom_override     → full graph incl. Article; warns about duplication
                            when a plugin is present.
    """
    if target is not None:
        has_seo_plugin = (target == "wordpress")
    if schema_mode not in SCHEMA_MODES:
        schema_mode = "auto_safe"

    faqs = parse_faqs(article.content_html or "")
    steps = parse_howto_steps(article.content_html or "")
    detected = detect_schema_type(article, faqs, steps)

    warnings: list[str] = []
    duplicate_risk = "low"

    if schema_mode == "disabled":
        return {"schema_type": "none", "schema_json": "", "graph": [], "warnings": [],
                "detected": detected, "schema_mode": schema_mode,
                "has_seo_plugin": has_seo_plugin, "duplicate_risk": "low"}

    # Decide whether to include the Article/BlogPosting block.
    if schema_mode == "custom_override":
        include_article = True
        if has_seo_plugin:
            warnings.append("custom_override trên site có RankMath/Yoast → có thể TRÙNG Article schema của plugin.")
            duplicate_risk = "high"
    elif schema_mode == "custom_append_only":
        include_article = False
    else:  # auto_safe
        include_article = not has_seo_plugin
        if has_seo_plugin:
            warnings.append("Phát hiện plugin SEO → bỏ Article (để plugin tự sinh), chỉ thêm FAQ/HowTo để tránh trùng.")

    graph: list[dict] = []
    if include_article:
        art, w = generate_article_schema(article, workspace)
        graph.append(art)
        warnings.extend(w)

    faq = generate_faq_schema(faqs)
    if faq:
        graph.append(faq)
    howto = generate_howto_schema(article, steps)
    if howto:
        graph.append(howto)

    if not graph:
        warnings.append("Không tạo được schema nào phù hợp (thiếu Article/FAQ/HowTo).")

    # ALWAYS @graph for consistency (single node still wrapped).
    payload = {"@context": "https://schema.org", "@graph": [
        {k: v for k, v in g.items() if k != "@context"} for g in graph
    ]} if graph else {}

    schema_type = "+".join(g["@type"] for g in graph) or "none"
    return {
        "schema_type": schema_type,
        "schema_json": json.dumps(payload, ensure_ascii=False, indent=2) if payload else "",
        "graph": graph,
        "warnings": warnings,
        "detected": detected,
        "schema_mode": schema_mode,
        "has_seo_plugin": has_seo_plugin,
        "duplicate_risk": duplicate_risk,
    }


# ── WordPress-safe injection ───────────────────────────────────────────────
# Reliable across any theme/plugin: emit JSON-LD as a <script> inside the post
# content, wrapped in markers so re-publishing REPLACES (never duplicates) it.
# (rank_math_schema meta wasn't reliable — RankMath stores its own internal
# format there, so raw JSON-LD posted to it doesn't render.)
_SCHEMA_START = "<!-- genseo-schema -->"
_SCHEMA_END = "<!-- /genseo-schema -->"


def strip_schema_block(html: str) -> str:
    html = html or ""
    return re.sub(
        re.escape(_SCHEMA_START) + r".*?" + re.escape(_SCHEMA_END),
        "", html, flags=re.S,
    ).rstrip()


def _html_safe_json(s: str) -> str:
    """Make serialized JSON safe inside an HTML <script> element.

    Inside <script>, the HTML parser ends the element at the first
    "</script" regardless of JSON quoting — article/FAQ text containing it
    would close the block and inject live markup into the published post.
    The \\uXXXX forms are equivalent JSON, so the schema value is unchanged.
    """
    return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def inject_schema_script(html: str, schema_json: str) -> str:
    """Idempotently put schema_json as a JSON-LD <script> at the end of the HTML."""
    base = strip_schema_block(html)
    if not schema_json or not schema_json.strip():
        return base
    block = (f"\n{_SCHEMA_START}\n"
             f'<script type="application/ld+json">\n{_html_safe_json(schema_json)}\n</script>\n'
             f"{_SCHEMA_END}")
    return base + block


def build_schema_meta(schema_json: str, schema_mode: str, plugin_hint: str = "none") -> dict:
    """
    Build the _genseo_schema_* post-meta dict the WP helper reads (method='meta').
    Empty schema → empty dict (publisher writes nothing).
    """
    if not schema_json or not schema_json.strip():
        return {}
    import hashlib
    from datetime import datetime, timezone
    types: list[str] = []
    try:
        d = json.loads(schema_json)
        nodes = d.get("@graph") if isinstance(d, dict) and "@graph" in d else [d]
        for n in (nodes if isinstance(nodes, list) else []):
            if isinstance(n, dict) and n.get("@type"):
                types.append(n["@type"])
    except Exception:
        pass
    return {
        "_genseo_schema_jsonld": schema_json,
        "_genseo_schema_hash": hashlib.sha256(schema_json.encode("utf-8")).hexdigest()[:16],
        "_genseo_schema_mode": schema_mode or "auto_safe",
        "_genseo_schema_types": json.dumps(types, ensure_ascii=False),
        "_genseo_schema_plugin_hint": plugin_hint or "none",
        "_genseo_schema_updated_at": datetime.now(timezone.utc).isoformat(),
        "_genseo_schema_source": "genseo-ai",
    }


def validate_jsonld(schema_json: str) -> dict:
    """Lightweight JSON-LD validation: parse + required keys + collect @types."""
    errors: list[str] = []
    if not schema_json or not schema_json.strip():
        return {"valid": False, "errors": ["Schema rỗng."], "types": []}
    try:
        data = json.loads(schema_json)
    except Exception as e:
        return {"valid": False, "errors": [f"JSON không hợp lệ: {e}"], "types": []}

    nodes = data.get("@graph") if isinstance(data, dict) and "@graph" in data else [data]
    types: list[str] = []
    seen_types: list[str] = []
    for n in nodes if isinstance(nodes, list) else []:
        if not isinstance(n, dict):
            errors.append("Mỗi node phải là object.")
            continue
        t = n.get("@type")
        if not t:
            errors.append("Node thiếu @type.")
        else:
            types.append(t)
            if t in seen_types:
                errors.append(f"Trùng @type '{t}' (nhiều block cùng loại).")
            seen_types.append(t)
        if t == "FAQPage" and not n.get("mainEntity"):
            errors.append("FAQPage thiếu mainEntity.")
        if t == "HowTo" and not n.get("step"):
            errors.append("HowTo thiếu step.")
    if isinstance(data, dict) and "@context" not in data:
        errors.append("Thiếu @context.")
    return {"valid": not errors, "errors": errors, "types": types}
