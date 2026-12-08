"""Bounded, read-only CMS source. Never repairs sitemap or measures index status."""
from __future__ import annotations

from dataclasses import dataclass

import ipaddress
import re
from urllib.parse import quote, unquote, urlsplit, urlunsplit

import httpx
from fastapi import HTTPException
from app.utils.url_validator import safe_fetch, validate_external_url


def public_url(value: str, site_url: str | None = None, *, allow_query: bool = False) -> str:
    """Lexical public origin guard; DNS guard belongs to outbound CMS fetch."""
    value = value.strip()
    if len(value) > 2000 or any(ord(c) < 33 or c == '\\' for c in value):
        raise ValueError('invalid_url')
    p = urlsplit(value)
    host = p.hostname or ''
    if p.scheme not in ('http', 'https') or p.username or p.password or (p.query and not allow_query):
        raise ValueError('invalid_url')
    if not re.fullmatch(r'[a-zA-Z0-9.-]+', host) or '.' not in host or any(not re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?', label) for label in host.split('.')):
        raise ValueError('invalid_host')
    if host.endswith(('.local', '.internal', '.localhost')) or host == 'localhost':
        raise ValueError('invalid_host')
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        if re.fullmatch(r'[0-9.]+', host):
            raise ValueError('invalid_host')
    else:
        if not ip.is_global or ip.is_multicast:
            raise ValueError('invalid_host')
    port = p.port
    if port not in (None, 80 if p.scheme == 'http' else 443):
        raise ValueError('invalid_port')
    decoded = unquote(p.path)
    if '%' in decoded or '\\' in decoded or any(ord(c) < 32 for c in decoded) or any(x in ('.', '..') for x in decoded.split('/')):
        raise ValueError('invalid_path')
    # Encoded separators are ambiguous between proxies and application routers.
    if re.search(r'%2f|%5c|%00', p.path, re.I):
        raise ValueError('invalid_path')
    normalized = urlunsplit((p.scheme, host.lower(), p.path or '/', p.query if allow_query else '', ''))
    if site_url:
        site = urlsplit(public_url(site_url))
        if (p.scheme, host.lower()) != (site.scheme, site.hostname):
            raise ValueError('wrong_origin')
    return normalized


def pattern_url(pattern: str, slug: str, site: str) -> str:
    if pattern.count('{slug}') != 1 or '{' in pattern.replace('{slug}', '') or '}' in pattern.replace('{slug}', ''):
        raise ValueError('missing_public_url_pattern')
    # Placeholder must occur in the path, never in authority/query/fragment.
    p = urlsplit(pattern)
    if '{slug}' not in p.path or p.query or p.fragment:
        raise ValueError('invalid_public_url_pattern')
    public_url(pattern.replace('{slug}', 'probe'), site)
    if not isinstance(slug, str) or not slug or slug != slug.strip():
        raise ValueError('invalid_slug')
    decoded = unquote(slug)
    if '%' in decoded or re.search(r'%2f|%5c', slug, re.I):
        raise ValueError('invalid_slug')
    if any(not part or part in ('.', '..') for part in decoded.split('/')) or any(c in decoded for c in '\\?#:') or any(ord(c) < 33 for c in decoded):
        raise ValueError('invalid_slug')
    return public_url(pattern.replace('{slug}', quote(decoded, safe='/-._~')), site)


@dataclass
class CmsPage:
    rows: list[dict]
    has_next: bool | None = None
    total: int | None = None


async def read_page(ws, page: int, limit: int) -> CmsPage:
    # Reuse verified headless API shape, not the unbounded corpus adapter.
    from app.services.cms_headless_service import _endpoint, _headers
    base = ws.nextjs_api_url or ''
    try:
        public_url(base)
        validate_external_url(base, 'cms_source')
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await safe_fetch(client, _endpoint(base, 'articles'), max_redirects=0,
                params={'page': page, 'limit': limit}, headers=_headers(ws.nextjs_api_key))
        response.raise_for_status()
        payload = response.json()
        rows = payload.get('data')
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError('invalid_list')
        meta = payload.get('meta')
        meta = meta if isinstance(meta, dict) else {}
        total = meta.get('total')
        total = total if type(total) is int and total >= 0 else None
        has_next = meta.get('hasNextPage')
        has_next = has_next if type(has_next) is bool else None
        return CmsPage(rows[:limit], has_next, total)
    except Exception:
        raise HTTPException(502, detail={'code': 'cms_source_unavailable', 'message': 'Không đọc được danh sách CMS; kiểm tra cấu hình nguồn.'}) from None


def preview_rows(ws, rows: list[dict]) -> dict:
    origin = public_url(ws.site_url)
    accepted, rejected, seen = [], {}, set()
    duplicates = 0
    for row in rows:
        status = str(row.get('status') or '').lower()
        if row.get('isPublished') is False or row.get('published') is False or status in ('draft', 'private', 'pending', 'scheduled', 'future', 'unpublished', 'archived', 'trash', 'deleted', 'inactive'):
            rejected['not_public'] = rejected.get('not_public', 0) + 1
            continue
        try:
            url = None
            for key in ('public_url', 'url', 'link'):
                if isinstance(row.get(key), str):
                    try:
                        url = public_url(row[key], ws.site_url, allow_query=True)
                        break
                    except ValueError:
                        pass
            provenance = 'cms_list'
            if not url:
                url = pattern_url(ws.public_url_pattern or '', row.get('slug') or '', ws.site_url)
                provenance = 'public_url_pattern'
            if url in seen:
                duplicates += 1
                continue
            seen.add(url)
            accepted.append({'url': url, 'source': provenance,
                'publication_status': 'published' if status in ('published', 'publish') else 'unknown'})
        except (ValueError, TypeError):
            rejected['invalid_public_url'] = rejected.get('invalid_public_url', 0) + 1
    return {'workspace_id': ws.id, 'source': 'cms_list',
        'source_origin': urlunsplit((*urlsplit(origin)[:2], '', '', '')),
        'fetched': len(rows), 'accepted': len(accepted), 'rejected': sum(rejected.values()),
        'duplicates': duplicates, 'reason_counts': rejected, 'urls': accepted,
        'warnings': ['sitemap_not_repaired', 'unknown_publication_status_requires_review'],
        'max_inspection_urls': 10}
