"""Offline cache observation adapter; no provider calls or inferred evidence."""
import re
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlsplit, urlunsplit

FIELDS = ("has_ai_overview", "measurement_status", "error_reason", "observation_provenance",
          "observed_at", "references_complete", "source_references", "real_call_verified")


def safe_url(value):
    if not isinstance(value, str) or len(value) > 2048 or any(ord(c) < 33 for c in value) or "\\" in value:
        return None
    try:
        u = urlsplit(value)
        if u.scheme not in ("https", "http") or not u.hostname or u.username or u.password:
            return None
        if u.port not in (None, 80 if u.scheme == "http" else 443):
            return None
        host = u.hostname.encode("idna").decode().lower()
        # Query/fragment can contain credentials; retain bounded source URL paths only.
        return urlunsplit((u.scheme, host, u.path, "", ""))
    except (ValueError, UnicodeError):
        return None


def safe_reference_url(value):
    """DFS-only candidate extraction, without fetching or recursive decoding.

    Returns a sanitized URL and bounded provenance. Unresolved Google links
    remain provider evidence but cannot establish a publisher citation.
    """
    original = safe_url(value)
    if not original:
        return None, "invalid"
    parsed = urlsplit(value)
    google = parsed.hostname in ("google.com", "www.google.com")
    intermediary = google and parsed.path in ("/goto", "/url")
    if not intermediary:
        return original, "direct_reference"
    unresolved = (original, "unresolved_intermediary")
    if parsed.scheme != "https" or parsed.netloc not in ("google.com", "www.google.com") or parsed.path != "/goto":
        return unresolved
    try:
        if re.search(r"%(?![0-9a-fA-F]{2})", parsed.query) or ";" in parsed.query:
            return unresolved
        fields = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True,
                           max_num_fields=16, errors="strict")
        if any(not key for key, _ in fields):
            return unresolved
        destinations = [v for k, v in fields if k == "url"]
        if len(destinations) != 1:
            return unresolved
        destination = destinations[0]  # parse_qsl decodes exactly once.
        sanitized = safe_url(destination)
        if any(ord(c) < 33 or 127 <= ord(c) <= 159 for c in destination):
            return unresolved
        if not sanitized or "%" in destination:
            return unresolved
        target = urlsplit(destination)
        hostname = target.hostname.encode("idna").decode("ascii").lower()
        if hostname.encode("ascii").decode("idna").encode("idna").decode("ascii") != hostname:
            return unresolved
        labels = hostname.split(".")
        if (len(hostname) > 253 or len(labels) < 2 or
                not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]{1,59}", labels[-1]) or
                any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels) or
                labels[-1] in {"localhost", "local", "internal", "lan", "home", "corp", "private", "intranet", "localdomain", "arpa", "test", "invalid", "example", "onion"} or
                hostname in ("google.com", "www.google.com") and target.path in ("/goto", "/url") or
                any(k.lower() in {"url", "q", "redirect", "redirect_url", "redirect_uri", "next", "target", "destination"}
                    for k, _ in parse_qsl(target.query, max_num_fields=16, errors="strict"))):
            return unresolved
        # DNS syntax checks only: no lookup or claim of public address resolution.
        return sanitized, "google_goto_url_candidate"
    except (ValueError, UnicodeError):
        return unresolved


def reference_url_structure(value):
    """Bounded structural observation; never resolve or return query values."""
    invalid = dict(classification="invalid", hostname=None, query_present=False, query_keys=[])
    if not isinstance(value, str) or len(value) > 2048 or not safe_url(value):
        return invalid
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname.encode("idna").decode("ascii").lower()
        if hostname.encode("ascii").decode("idna").encode("idna").decode("ascii") != hostname:
            return invalid
        labels = hostname.split(".")
        if (len(hostname) > 253 or len(labels) < 2 or
                not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]{1,59}", labels[-1]) or
                any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                    for label in labels)):
            return invalid
        # Only the observed /goto shape allows encoding; values are never returned.
        if ";" in parsed.query or (
                any(c in parsed.query for c in ("%", "+")) and
                not (hostname in ("google.com", "www.google.com") and parsed.path == "/goto")):
            return invalid
        fields = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True,
                           max_num_fields=16, errors="strict")
        if any(not key for key, _ in fields):
            return invalid
        kind = "direct_candidate"
        if hostname in ("google.com", "www.google.com"):
            kind = "google_intermediary" if parsed.path in ("/goto", "/url") else "other_google"
        return dict(classification=kind, hostname=hostname, query_present=bool(parsed.query),
                    query_keys=sorted({k for k, _ in fields if k in ("q", "url")}))
    except (ValueError, UnicodeError):
        return invalid


def host(value):
    url = safe_url(value if "://" in (value or "") else "https://" + (value or ""))
    return urlsplit(url).hostname.removeprefix("www.") if url else None


def observe(prompt, brand, domain, competitors, cache):
    data = (cache or {}).get(prompt)
    row = dict(prompt=prompt, platform="ai_overview", is_mentioned=None, is_cited=None,
        has_ai_overview=None, measurement_status="unavailable", error_reason="missing_cache",
        observation_provenance=None, model=None, observed_at=None,
        references_complete=None, source_references=None, real_call_verified=False,
        citation_url=None, citation_position=None, snippet="", competitor_aio_domains=[])
    if not isinstance(data, dict):
        return row
    provider = data.get("provider")
    if provider in ("serpapi", "dataforseo"):
        row.update(observation_provenance=f"{provider}_serp_cache/v1",
                   model=f"google_aio_{provider}")
    if data.get("check_failed"):
        reason = data.get("error_reason")
        allowed = {"quota_exhausted", "rate_limited", "provider_task_failed", "provider_request_failed"}
        safe_code = isinstance(reason, str) and re.fullmatch(r"provider_status_[0-9]{5}", reason)
        row["error_reason"] = reason if isinstance(reason, str) and (reason in allowed or safe_code) else "provider_check_failed"
        return row
    if type(data.get("has_ai_overview")) is not bool:
        row["error_reason"] = "invalid_cache"
        return row
    row.update(has_ai_overview=data["has_ai_overview"], measurement_status="observed",
               error_reason=None, observed_at=datetime.now(timezone.utc), real_call_verified=True)
    if not row["has_ai_overview"]:
        row.update(is_mentioned=False, is_cited=False, source_references=[])
        return row
    refs = data.get("references")
    complete = data.get("references_complete") is True and isinstance(refs, list) and len(refs) <= 100
    safe_refs = []
    positions = []
    for source_position, ref in enumerate((refs if isinstance(refs, list) else [])[:100], 1):
        url = safe_url(ref.get("url")) if isinstance(ref, dict) else None
        if url:
            safe_refs.append({"url": url, "domain": urlsplit(url).hostname})
            if ref.get("resolution_kind") in ("google_goto_url_candidate", "unresolved_intermediary"):
                safe_refs[-1]["resolution_kind"] = ref["resolution_kind"]
                if ref["resolution_kind"] == "unresolved_intermediary":
                    complete = False
            # Adapter-owned ordinal counts raw entries before filtering/dedup.
            # Legacy caches have no ordinal; never use provider rank/position fields.
            ordinal = ref.get("_source_ordinal", source_position)
            positions.append(ordinal if type(ordinal) is int and 1 <= ordinal <= 100 else None)
        else:
            complete = False
    row.update(source_references=safe_refs, references_complete=True if complete else None)
    target = host(domain)
    for i, ref in enumerate(safe_refs):
        if ref.get("resolution_kind") != "unresolved_intermediary" and target and host(ref["url"]) == target:
            row.update(is_cited=True, citation_url=ref["url"], citation_position=positions[i])
            break
    if row["is_cited"] is None and complete and target:
        row["is_cited"] = False
    text = data.get("aio_text")
    if isinstance(text, str) and text.strip():
        # Mention requires answer text, never a source URL or a generated snippet.
        row["is_mentioned"] = bool(brand.strip() and re.search(
            r"(?<!\w)" + re.escape(brand.strip()) + r"(?!\w)", text, re.I))
    row["competitor_aio_domains"] = [host(c) for c in competitors if host(c) and any(r.get("resolution_kind") != "unresolved_intermediary" and host(r["url"]) == host(c) for r in safe_refs)]
    return row


def observation_fields(row):
    get = row.get if isinstance(row, dict) else lambda key, default=None: getattr(row, key, default)
    result = {key: get(key) for key in FIELDS}
    result["measurement_status"] = result["measurement_status"] or "legacy_unknown"
    result["real_call_verified"] = result["real_call_verified"] is True
    return result


def keyword_row(row):
    get = row.get if isinstance(row, dict) else lambda key, default=None: getattr(row, key, default)
    fields = observation_fields(row)
    known = fields["measurement_status"] == "observed"
    return dict(keyword=get("prompt"), search_volume=get("search_volume", 0) or 0,
        is_mentioned=get("is_mentioned") if known else None,
        is_cited=get("is_cited") if known else None, citation_position=get("citation_position"),
        competitor_aio_domains=get("competitor_aio_domains") or [],
        feature_denominator_eligible=known and fields["has_ai_overview"] is not None,
        citation_denominator_eligible=known and get("is_cited") is not None, **fields)


def metric_coverage(results):
    """Signal-specific denominators; preserve legacy evidence without backfill."""
    def eligible(row, field):
        return (row.get('platform') != 'ai_overview' or row.get('measurement_status') == 'observed') and type(row.get(field)) is bool
    valid = [r for r in results if eligible(r, 'is_cited') and (r.get('is_cited') is True or eligible(r, 'is_mentioned'))]
    errors = sum(bool(r.get('error_reason')) and r.get('error_reason') not in ('missing_cache', 'invalid_cache') for r in results if r not in valid)
    return valid, dict(valid_count=len(valid), error_count=errors,
        missing_count=len(results)-len(valid)-errors,
        feature_valid_count=sum(r.get('platform') == 'ai_overview' and r.get('measurement_status') == 'observed' and type(r.get('has_ai_overview')) is bool for r in results),
        citation_valid_count=sum(eligible(r, 'is_cited') for r in results),
        mention_valid_count=sum(eligible(r, 'is_mentioned') for r in results))


def enrichment_origin(snapshot):
    """Original enrichment date; never relabel an undated carried value as fresh."""
    measured = getattr(snapshot, "enrichment_measured_at", None)
    if measured is not None or getattr(snapshot, "enrichment_carried_forward", False):
        return measured
    # Legacy full snapshots predate explicit enrichment dates.
    return getattr(snapshot, "created_at", None)
