"""
Domain matching utilities for SERP ownership detection.

The bug this fixes: ownership checks used a naive `workspace_domain in candidate`
substring test. That fails whenever www / path / protocol differ between the
workspace's configured site_url and the domain Google returns in SERP results.
e.g. site_url="https://www.matbao.net" → "www.matbao.net" is NOT a substring of
"matbao.net", so a #1 featured snippet on matbao.net was counted as NOT owned.
"""
from __future__ import annotations

from urllib.parse import urlparse


def normalize_domain(value: str | None) -> str:
    """
    Reduce a URL or bare domain to a normalized registrable host:
      'https://www.matbao.net/hosting/x.html?q=1' -> 'matbao.net'
      'www.matbao.net'                            -> 'matbao.net'
      'matbao.net'                                -> 'matbao.net'
    Strips protocol, www., path, query, port. Lowercased.
    Returns '' if nothing usable.
    """
    if not value:
        return ""
    v = value.strip().lower()
    # Add a scheme so urlparse treats bare domains as netloc, not path
    if "://" not in v:
        v = "//" + v
    host = urlparse(v).netloc or ""
    # Drop credentials + port
    host = host.split("@")[-1].split(":")[0]
    # Drop leading www.
    if host.startswith("www."):
        host = host[4:]
    return host.strip(".")


def domain_matches(site_domain: str | None, candidate: str | None) -> bool:
    """
    True if `candidate` (a URL or domain from SERP) belongs to `site_domain`
    (the workspace's domain). Matches the registrable host exactly OR any of
    its subdomains, but NOT lookalikes.

      domain_matches('matbao.net', 'https://www.matbao.net/x')  -> True
      domain_matches('www.matbao.net', 'matbao.net')            -> True
      domain_matches('matbao.net', 'blog.matbao.net')           -> True   (subdomain)
      domain_matches('matbao.net', 'matbao.net.evil.com')       -> False
      domain_matches('matbao.net', 'notmatbao.net')             -> False
    """
    site = normalize_domain(site_domain)
    cand = normalize_domain(candidate)
    if not site or not cand:
        return False
    return cand == site or cand.endswith("." + site) or site.endswith("." + cand)


def url_on_site(site_domain: str | None, url: str | None) -> bool:
    """CHẶT (dùng khi GỬI URL đi — Indexing API, IndexNow, trang "Bài viết mới"): URL http(s) có host
    đúng bằng tên miền website hoặc subdomain của nó. Khác domain_matches (dùng cho đối chiếu SERP):
      - không nhận tên miền CHA (website blog.site.com không gửi được site.com / co.uk)
      - không nhận userinfo, dấu "\\", khoảng trắng / ký tự điều khiển (trình duyệt hiểu
        "https://evil.com\\@site.com" là evil.com — review 15/10)
    """
    from urllib.parse import urlsplit
    site = normalize_domain(site_domain)
    if not site or not url:
        return False
    if any(c in url for c in ("\\", " ")) or any(ord(c) < 32 or ord(c) == 127 for c in url):
        return False
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or parts.username or parts.password or "@" in parts.netloc:
        return False
    if host.startswith("www."):
        host = host[4:]
    return bool(host) and (host == site or host.endswith("." + site))
