"""Bounded static observations on the existing fetch; no rendering or URL requests."""
from urllib.parse import urljoin, urlsplit, urlunsplit

from app.schemas.geo import LandingCheck


LOCATIONS = {
    'title': 'title', 'h1': 'h1', 'description': 'meta[name=description]',
    'canonical': 'link[rel=canonical]', 'internal_links': 'a[href]',
    'cta_candidate': 'a[href],button,input[type=submit]',
    'structured_data_presence': 'script[type=application/ld+json],[itemscope],[typeof]',
}


def _http_target(raw, base):
    # Resolve only for comparison. Never return queries, credentials or fragments.
    if not isinstance(raw, str) or len(raw) > 2048:
        return None
    try:
        if any(ord(c) < 33 for c in raw) or '\\' in raw or not raw:
            return None
        parts = urlsplit(urljoin(base, raw))
        if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
            return None
        _ = parts.port
        return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, '', ''))
    except ValueError:
        return None


def landing_checks(soup, source_url, *, complete=False):
    """Absence refers only to complete fetched HTML, never the rendered DOM.

    Counts avoid echoing page text, href tokens, schema claims or attributes.
    No link is fetched; validity, headers and browser experience remain untested.
    """
    source = _http_target(source_url, '')
    safe_source = source if source and len(source) <= 2048 else ''

    def finding(rule, status, evidence):
        return LandingCheck(rule=rule, source_url=safe_source,
            observed_status=status, evidence=evidence, location=LOCATIONS[rule])

    nodes = soup.find_all(True, limit=10001)
    if len(nodes) > 10000 or not safe_source:
        return [finding(rule, 'unknown', 'Parsing budget or source URL unavailable; render/headers untested.')
                for rule in LOCATIONS]
    # Ignore inert markup and all script text; scripts are data, never instructions.
    filtered = []
    for node in nodes:
        inert = False
        for depth, parent in enumerate(node.parents):
            if depth >= 64:
                return [finding(rule, 'unknown', 'DOM depth budget exceeded; render/headers untested.')
                        for rule in LOCATIONS]
            inert |= parent.name in ('script', 'style', 'noscript', 'template')
        if not inert:
            filtered.append(node)
    nodes = filtered
    active = [n for n in nodes if n.name not in ('script', 'style', 'noscript', 'template')]
    counts = {
        'title': sum(n.name == 'title' and bool(n.get_text(strip=True)) for n in active),
        'h1': sum(n.name == 'h1' for n in active),
        'description': sum(n.name == 'meta' and str(n.get('name', '')).lower() == 'description'
                           and bool(str(n.get('content', '')).strip()) for n in active),
        'canonical': sum(n.name == 'link' and 'canonical' in n.get('rel', []) for n in active),
        'internal_links': 0,
        'structured_data_presence': sum(
            (n.name == 'script' and str(n.get('type', '')).lower() == 'application/ld+json')
            or n.has_attr('itemscope') or n.has_attr('typeof') for n in nodes),
    }
    host = urlsplit(safe_source).netloc
    base_tags = [n for n in active if n.name == 'base' and n.has_attr('href')]
    link_base = _http_target(base_tags[0].get('href'), safe_source) if base_tags else safe_source
    usable_canonical = 0
    candidates = 0
    for n in active:
        target = _http_target(n.get('href'), link_base) if link_base else None
        if n.name == 'link' and 'canonical' in n.get('rel', []) and target:
            usable_canonical += 1
        if n.name == 'a' and target and not str(n.get('href', '')).startswith('#'):
            counts['internal_links'] += urlsplit(target).netloc == host
        # Structural affordances only: no language/intent/conversion inference.
        candidates += (n.name == 'button' and not n.has_attr('disabled')) or (
            n.name == 'input' and str(n.get('type', '')).lower() == 'submit'
            and not n.has_attr('disabled')) or (n.name == 'a' and bool(target)
            and str(n.get('role', '')).lower() == 'button')
    results = []
    for rule in LOCATIONS:
        if rule == 'cta_candidate':
            results.append(finding(rule, 'candidate' if candidates else 'unknown',
                f'Static action candidates: {candidates}; intent, visibility and rendered UX unknown.'))
            continue
        count = counts[rule]
        status = 'present' if count else 'absent' if complete else 'unknown'
        evidence = f'Fetched HTML matches: {count}; rendered DOM and HTTP headers untested.'
        if not count and not complete:
            evidence = 'No static match; document completeness unknown; rendered DOM/headers untested.'
        if rule == 'canonical' and count:
            status = 'present' if usable_canonical else 'unknown'
            evidence = f'HTML declarations: {count}; HTTP(S) targets: {usable_canonical}; headers/selection untested.'
        if rule == 'internal_links' and not link_base:
            status, evidence = 'unknown', 'HTML base URL unusable; internal target resolution unknown.'
        if rule == 'structured_data_presence':
            evidence = (f'Static declarations: {count}; syntax, schema validity and eligibility untested.'
                        if count or complete else 'Document incomplete; presence unknown; schema validity and eligibility untested.')
        results.append(finding(rule, status, evidence))
    return results
