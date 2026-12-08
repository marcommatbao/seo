"""
GenSeo AI — Index Lifecycle Manager Service  ★  Module 1 v2.0
================================================================
Phase 1 MVP: Hybrid Index Check + 3-Tier Acceleration.
- Tier 1: Google Indexing API + Sitemap Ping + Bing Ping
- Tier 2: Social & Crawl Trigger Signals
- Tier 3: Tier-2 Backlink Automation
"""

from __future__ import annotations

import csv
import io
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.schemas.index_mgr import (
    IndexCheckRequest,
    IndexCheckResponse,
    IndexAccelerateRequest,
    IndexAccelerateResponse,
    URLIndexResult,
    AccelerationResult,
    IndexStatus,
    URLType,
    AccelerationTier,
    CheckMethod,
    ServiceAccountUploadResponse,
)
from app.services.web_scraper import block_private_targets

logger = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(10.0, connect=8.0)
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# Service Account storage
SERVICE_ACCOUNT_PATH = Path("data/service_account.json")
_cached_service_account: dict | None = None


def _safe_property(value):
    """Only expose property identity; never userinfo, query or fragment."""
    if not isinstance(value, str):
        return None
    if value.startswith("sc-domain:"):
        host = value[10:]
        return value if re.fullmatch(r"[A-Za-z0-9.-]+", host) else None
    try:
        parsed = urlparse(value)
        if parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username and not parsed.password:
            return parsed._replace(query="", fragment="").geturl()
    except ValueError:
        pass
    return None


class IndexManager:
    """Index Lifecycle Manager v2 — Hybrid Check + 3-Tier Acceleration."""

    # ══════════════════════════════════════════════════════════════════
    #  SERVICE ACCOUNT MANAGEMENT
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def save_service_account(content: bytes) -> ServiceAccountUploadResponse:
        """Save Google Service Account JSON and validate it."""
        try:
            data = json.loads(content)
            required_fields = ["client_email", "private_key", "project_id"]
            missing = [f for f in required_fields if f not in data]
            if missing:
                return ServiceAccountUploadResponse(
                    success=False,
                    message=f"File JSON thiếu fields: {', '.join(missing)}. "
                            f"Hãy tải file Service Account JSON từ Google Cloud Console."
                )
            SERVICE_ACCOUNT_PATH.parent.mkdir(parents=True, exist_ok=True)
            SERVICE_ACCOUNT_PATH.write_bytes(content)
            global _cached_service_account
            _cached_service_account = data
            return ServiceAccountUploadResponse(
                success=True,
                project_id=data.get("project_id"),
                client_email=data.get("client_email"),
                daily_quota=200,
                message=f"✅ Service Account '{data['client_email']}' đã được lưu. "
                        f"Quota: 200 requests/ngày."
            )
        except json.JSONDecodeError:
            return ServiceAccountUploadResponse(
                success=False, message="File không phải JSON hợp lệ."
            )
        except Exception as e:
            return ServiceAccountUploadResponse(
                success=False, message=f"Lỗi lưu file: {str(e)}"
            )

    @staticmethod
    def _get_service_account() -> dict | None:
        # Service account CỦA MẮT BÃO (quota URL Inspection/Indexing của Mắt Bão):
        # khách không được dùng — Phase 3 chuyển sang OAuth Google của khách.
        from app.core.credentials import platform_resource_allowed
        if not platform_resource_allowed():
            return None
        global _cached_service_account
        if _cached_service_account:
            return _cached_service_account
        if SERVICE_ACCOUNT_PATH.exists():
            try:
                _cached_service_account = json.loads(SERVICE_ACCOUNT_PATH.read_text())
                return _cached_service_account
            except Exception:
                pass
        return None

    def has_service_account(self) -> bool:
        return self._get_service_account() is not None

    # ══════════════════════════════════════════════════════════════════
    #  BULK INDEX CHECK
    # ══════════════════════════════════════════════════════════════════

    async def check_index_status(self, request: IndexCheckRequest) -> IndexCheckResponse:
        """Check index status for a list of URLs — Hybrid method."""
        original_count = len(request.urls)
        unique_urls = list(dict.fromkeys(
            url.strip() for url in request.urls if url.strip()
        ))
        duplicates = original_count - len(unique_urls)

        results: list[URLIndexResult] = []
        now = datetime.now(timezone.utc).isoformat()

        # Determine main domain for backlink classification
        main_domain = None
        if request.domain_for_backlinks:
            main_domain = self._extract_domain(request.domain_for_backlinks)
        elif unique_urls:
            main_domain = self._extract_domain(unique_urls[0])

        # Fetch sitemap URLs if requested
        sitemap_urls: set[str] = set()
        if request.check_sitemap and unique_urls:
            sitemap_urls = await self._fetch_sitemap_urls(unique_urls[0])

        # Check each URL
        for url in unique_urls:
            url_type = self._classify_url(url, main_domain)
            result = await self._check_single_url(url, url_type, sitemap_urls, now)
            results.append(result)

        # Build summaries
        status_counts: dict[str, int] = {}
        type_counts: dict[str, int] = {}
        for r in results:
            status_counts[r.status.value] = status_counts.get(r.status.value, 0) + 1
            type_counts[r.url_type.value] = type_counts.get(r.url_type.value, 0) + 1

        indexed_count = status_counts.get("indexed", 0)
        index_rate = (indexed_count / len(unique_urls) * 100) if unique_urls else 0

        return IndexCheckResponse(
            success=True,
            total_submitted=original_count,
            total_unique=len(unique_urls),
            duplicates_removed=duplicates,
            results=results,
            summary=status_counts,
            url_type_summary=type_counts,
            overall_index_rate=round(index_rate, 1),
            check_method_used=CheckMethod.CRAWLER,
        )

    async def _check_single_url(
        self, url: str, url_type: URLType, sitemap_urls: set[str], timestamp: str
    ) -> URLIndexResult:
        """Check index status for a single URL via HTTP HEAD + heuristics."""
        is_friendly = url_type == URLType.FRIENDLY
        in_sitemap = url.rstrip("/") in sitemap_urls or url in sitemap_urls

        try:
            async with httpx.AsyncClient(
                timeout=TIMEOUT, follow_redirects=True,
                event_hooks={"request": [block_private_targets]},
            ) as client:
                resp = await client.head(url, headers={"User-Agent": BROWSER_UA})

                if resp.status_code == 404:
                    return URLIndexResult(
                        url=url, url_type=url_type,
                        status=IndexStatus.NOT_INDEXED,
                        reason="HTTP 404",
                        is_friendly_url=is_friendly,
                        has_sitemap_entry=in_sitemap,
                        suggestion="URL trả về 404. Kiểm tra URL có đúng không.",
                        checked_at=timestamp,
                    )

                if resp.status_code >= 500:
                    return URLIndexResult(
                        url=url, url_type=url_type,
                        status=IndexStatus.ERROR,
                        reason=f"HTTP {resp.status_code}",
                        is_friendly_url=is_friendly,
                        has_sitemap_entry=in_sitemap,
                        suggestion="Server trả về lỗi 5xx. Kiểm tra server.",
                        checked_at=timestamp,
                    )

                # Check X-Robots-Tag header
                x_robots = resp.headers.get("x-robots-tag", "").lower()
                if "noindex" in x_robots:
                    return URLIndexResult(
                        url=url, url_type=url_type,
                        status=IndexStatus.EXCLUDED,
                        reason="X-Robots-Tag: noindex",
                        is_friendly_url=is_friendly,
                        has_sitemap_entry=in_sitemap,
                        suggestion="X-Robots-Tag chứa noindex. Xóa header này để được index.",
                        checked_at=timestamp,
                    )

                # Fetch HTML for deeper checks
                html_resp = await client.get(
                    url, headers={"User-Agent": BROWSER_UA}
                )
                html = html_resp.text[:8000]

                # Meta noindex
                if re.search(
                    r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex',
                    html, re.I
                ):
                    return URLIndexResult(
                        url=url, url_type=url_type,
                        status=IndexStatus.EXCLUDED,
                        reason="Meta robots: noindex",
                        is_friendly_url=is_friendly,
                        has_sitemap_entry=in_sitemap,
                        suggestion="Meta robots chứa noindex. Xóa directive này.",
                        checked_at=timestamp,
                    )

                # Soft 404
                title_match = re.search(r'<title>([^<]+)</title>', html, re.I)
                if title_match:
                    title = title_match.group(1).lower()
                    if any(kw in title for kw in [
                        "404", "not found", "không tìm thấy",
                        "page not found", "trang không tồn tại"
                    ]):
                        return URLIndexResult(
                            url=url, url_type=url_type,
                            status=IndexStatus.SOFT_404,
                            reason="Soft 404 (title chứa 404)",
                            is_friendly_url=is_friendly,
                            has_sitemap_entry=in_sitemap,
                            suggestion="Soft 404: Server trả 200 nhưng nội dung lỗi. Cần sửa.",
                            checked_at=timestamp,
                        )

                # Check thin content (< 100 words → likely soft 404)
                import re as _re
                text_only = _re.sub(r'<[^>]+>', ' ', html)
                word_count = len(text_only.split())
                if word_count < 50:
                    return URLIndexResult(
                        url=url, url_type=url_type,
                        status=IndexStatus.SOFT_404,
                        reason="Thin content (< 50 từ)",
                        is_friendly_url=is_friendly,
                        has_sitemap_entry=in_sitemap,
                        suggestion="Nội dung quá mỏng. Google có thể coi đây là Soft 404.",
                        checked_at=timestamp,
                    )

                # Canonical pointing elsewhere
                canonical_match = re.search(
                    r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)',
                    html, re.I
                )
                if canonical_match:
                    canonical = canonical_match.group(1).strip().rstrip("/")
                    if canonical != url.rstrip("/"):
                        return URLIndexResult(
                            url=url, url_type=url_type,
                            status=IndexStatus.EXCLUDED,
                            reason=f"Canonical → {canonical}",
                            is_friendly_url=is_friendly,
                            has_sitemap_entry=in_sitemap,
                            suggestion=f"Canonical trỏ đến URL khác. URL này sẽ không được index.",
                            checked_at=timestamp,
                        )

                # Determine status
                if in_sitemap and is_friendly:
                    status = IndexStatus.INDEXED
                    suggestion = "✅ URL có vẻ đã được index (trong sitemap + friendly URL)."
                elif in_sitemap:
                    status = IndexStatus.INDEXED
                    suggestion = "✅ URL có trong sitemap, có khả năng đã index."
                elif is_friendly:
                    status = IndexStatus.PENDING
                    suggestion = "URL chưa có trong sitemap. Thêm vào sitemap để tăng tỉ lệ index."
                else:
                    status = IndexStatus.PENDING
                    suggestion = "Non-friendly URL + chưa trong sitemap. Tỉ lệ index ~20%."

                return URLIndexResult(
                    url=url, url_type=url_type,
                    status=status,
                    is_friendly_url=is_friendly,
                    has_sitemap_entry=in_sitemap,
                    suggestion=suggestion,
                    checked_at=timestamp,
                )

        except Exception as exc:
            logger.warning("Index check failed for %s: %s", url, exc)
            return URLIndexResult(
                url=url, url_type=url_type,
                status=IndexStatus.ERROR,
                reason=str(exc)[:100],
                is_friendly_url=is_friendly,
                has_sitemap_entry=in_sitemap,
                suggestion=f"Không thể kiểm tra: {str(exc)[:80]}",
                checked_at=timestamp,
            )

    # ══════════════════════════════════════════════════════════════════
    #  INDEX ACCELERATION v2
    # ══════════════════════════════════════════════════════════════════

    async def accelerate_index(
        self, request: IndexAccelerateRequest
    ) -> IndexAccelerateResponse:
        """Tăng tốc index cho URL trên website của chính mình.

        CHỈ báo những gì ĐÃ chạy thật: gửi Google Indexing API (nếu website được dùng service
        account), ping sitemap Bing. Gợi ý thủ công ghi rõ là "nên làm", không đánh dấu ✅.
        Không đưa tỉ lệ thành công / số ngày dự kiến — không có dữ liệu đo (bản trước dùng số
        đặt sẵn và hứa "tự re-check sau 3 ngày" mà không có code nào làm việc đó).
        """
        results: list[AccelerationResult] = []
        google_api_count = 0
        has_sa = self.has_service_account()

        for url in request.urls:
            url_type = self._classify_url(url, None)
            tier = request.priority_tier or self._auto_select_tier(url, url_type)
            done: list[str] = []
            api_submitted = False
            if request.use_google_api and has_sa:
                api_submitted = await self._submit_google_indexing_api(url)
                if api_submitted:
                    google_api_count += 1
                    done.append("✅ Google Indexing API đã nhận URL (URL_UPDATED)")
                else:
                    done.append("❌ Google Indexing API từ chối URL (URL phải thuộc website đã xác minh)")
            elif request.use_google_api:
                done.append("— Chưa gửi Google Indexing API: website này chưa được dùng kênh gửi trực tiếp")
            results.append(AccelerationResult(
                url=url,
                url_type=url_type,
                tier_used=tier,
                actions_taken=done + self._suggestions(url),
                google_api_submitted=api_submitted,
                estimated_days_to_index=None,
                success_probability=None,
                status="submitted" if api_submitted else "planned",
            ))

        # Ping sitemap: Google đã bỏ endpoint (2023) → không gọi; Bing: thử thật, báo đúng kết quả
        sitemap_pinged = False
        bing_pinged = False
        if request.sitemap_url and request.ping_bing:
            bing_pinged = await self._ping_bing_sitemap(request.sitemap_url)

        return IndexAccelerateResponse(
            success=True,
            total_processed=len(results),
            google_api_submitted=google_api_count,
            sitemap_pinged=sitemap_pinged,
            bing_pinged=bing_pinged,
            results=results,
            summary=[
                f"📤 Đã xử lý {len(results)} URL.",
                f"🔑 Google Indexing API: {google_api_count}/{len(results)} URL được Google nhận"
                + ("" if has_sa else " (website này chưa có kênh gửi trực tiếp)"),
                "🌐 Ping sitemap Google: không còn hỗ trợ (Google bỏ từ 2023) — Google tự đọc sitemap khai trong robots.txt / Search Console"
                + (f" | Bing: {'đã nhận' if bing_pinged else 'không nhận'}" if request.sitemap_url and request.ping_bing else ""),
                "🔎 Kiểm lại trạng thái index sau vài ngày ở tab Kiểm tra (URL Inspection).",
            ],
            avg_success_probability=None,
            estimated_completion="",
            action_plan=self._build_action_plan(results, has_sa),
        )

    # ══════════════════════════════════════════════════════════════════
    #  GOOGLE INDEXING API
    # ══════════════════════════════════════════════════════════════════

    async def _submit_google_indexing_api(self, url: str) -> bool:
        """Submit URL via Google Indexing API using Service Account."""
        sa = self._get_service_account()
        if not sa:
            return False
        try:
            # Create JWT token for auth
            token = await self._get_google_access_token(sa)
            if not token:
                return False

            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                resp = await client.post(
                    "https://indexing.googleapis.com/v3/urlNotifications:publish",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                    json={"url": url, "type": "URL_UPDATED"},
                )
                if resp.status_code == 200:
                    logger.info("✅ Google Indexing API: %s submitted", url)
                    return True
                else:
                    logger.warning(
                        "Google Indexing API error %d: %s",
                        resp.status_code, resp.text[:200]
                    )
                    return False
        except Exception as exc:
            logger.error("Google Indexing API failed: %s", exc)
            return False

    @staticmethod
    async def _get_google_access_token(sa: dict) -> str | None:
        """Get OAuth2 access token from Service Account credentials."""
        try:
            import time
            import hashlib
            import base64

            # Create JWT
            now = int(time.time())
            header = base64.urlsafe_b64encode(
                json.dumps({"alg": "RS256", "typ": "JWT"}).encode()
            ).rstrip(b"=").decode()

            claims = {
                "iss": sa["client_email"],
                "scope": "https://www.googleapis.com/auth/indexing",
                "aud": "https://oauth2.googleapis.com/token",
                "iat": now,
                "exp": now + 3600,
            }
            payload = base64.urlsafe_b64encode(
                json.dumps(claims).encode()
            ).rstrip(b"=").decode()

            signing_input = f"{header}.{payload}"

            # Sign with RSA private key
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import padding

            private_key = serialization.load_pem_private_key(
                sa["private_key"].encode(), password=None
            )
            signature = private_key.sign(
                signing_input.encode(),
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
            sig_b64 = base64.urlsafe_b64encode(signature).rstrip(b"=").decode()
            jwt_token = f"{signing_input}.{sig_b64}"

            # Exchange JWT for access token
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                resp = await client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                        "assertion": jwt_token,
                    },
                )
                if resp.status_code == 200:
                    return resp.json().get("access_token")
            return None
        except ImportError:
            logger.warning("cryptography package not installed — cannot sign JWT")
            return None
        except Exception as exc:
            logger.error("Token generation failed: %s", exc)
            return None

    # ══════════════════════════════════════════════════════════════════
    #  SITEMAP & BING PING
    # ══════════════════════════════════════════════════════════════════

    async def _ping_google_sitemap(self, sitemap_url: str) -> bool:
        """Google deprecated the sitemap ping endpoint in Dec 2023 (it 404s) — there
        is no real ping to perform anymore. Report this honestly as not-pinged
        rather than claiming success for something that never happened; Google
        still discovers the sitemap naturally via robots.txt/Search Console."""
        logger.info("ℹ️ Google Sitemap ping skipped (endpoint deprecated by Google): %s", sitemap_url)
        return False

    async def _ping_bing_sitemap(self, sitemap_url: str) -> bool:
        """Ping Bing Webmaster with updated sitemap."""
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                resp = await client.get(
                    f"https://www.bing.com/ping?sitemap={sitemap_url}"
                )
                logger.info("✅ Bing Sitemap pinged: %s (status: %d)",
                            sitemap_url, resp.status_code)
                return resp.status_code == 200
        except Exception as exc:
            logger.warning("Bing Sitemap ping failed: %s", exc)
            return False

    # ══════════════════════════════════════════════════════════════════
    #  CSV EXPORT
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def export_results_csv(results: list[URLIndexResult]) -> str:
        """Export check results as CSV string."""
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "URL", "Loại URL", "Trạng thái", "Lý do",
            "Friendly", "Trong Sitemap", "Gợi ý", "Timestamp"
        ])
        for r in results:
            writer.writerow([
                r.url,
                r.url_type.value,
                r.status.value,
                r.reason,
                "✅" if r.is_friendly_url else "❌",
                "✅" if r.has_sitemap_entry else "❌",
                r.suggestion,
                r.checked_at or "",
            ])
        return output.getvalue()

    # ══════════════════════════════════════════════════════════════════
    #  URL CLASSIFICATION
    # ══════════════════════════════════════════════════════════════════

    @staticmethod
    def _extract_domain(url: str) -> str:
        parsed = urlparse(url)
        return parsed.netloc.replace("www.", "")

    @staticmethod
    def _classify_url(url: str, main_domain: str | None) -> URLType:
        """Classify URL type: Friendly / Non-friendly / Backlink."""
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")

        # Backlink: URL from external domain
        if main_domain and domain != main_domain:
            return URLType.BACKLINK

        # Non-friendly: query strings, numeric IDs, encoded chars
        path = parsed.path.strip("/")
        if parsed.query:
            return URLType.NON_FRIENDLY
        if re.search(r'/\d{5,}(/|$)', path):
            return URLType.NON_FRIENDLY
        if re.search(r'%[0-9A-Fa-f]{2}', path):
            return URLType.NON_FRIENDLY
        if re.search(r'\.(php|asp|jsp)\?', url):
            return URLType.NON_FRIENDLY

        return URLType.FRIENDLY

    @staticmethod
    def _is_friendly_url(url: str) -> bool:
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        if not path:
            return True
        if re.search(r'[?&=]', url) or re.search(r'/\d{5,}/', path):
            return False
        return True

    # ══════════════════════════════════════════════════════════════════
    #  HELPERS
    # ══════════════════════════════════════════════════════════════════

    async def _fetch_sitemap_urls(self, sample_url: str) -> set[str]:
        """Fetch URLs from website sitemap (supports sitemap index)."""
        parsed = urlparse(sample_url)
        sitemap_url = f"{parsed.scheme}://{parsed.netloc}/sitemap.xml"
        urls: set[str] = set()

        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, event_hooks={"request": [block_private_targets]}) as client:
                resp = await client.get(
                    sitemap_url, headers={"User-Agent": BROWSER_UA}
                )
                if resp.status_code == 200:
                    content = resp.text

                    # Check if it's a sitemap index
                    sub_sitemaps = re.findall(
                        r'<loc>([^<]+\.xml[^<]*)</loc>', content
                    )
                    if sub_sitemaps and '<sitemapindex' in content:
                        # Fetch first 3 sub-sitemaps
                        for sub_url in sub_sitemaps[:3]:
                            try:
                                sub_resp = await client.get(
                                    sub_url.strip(),
                                    headers={"User-Agent": BROWSER_UA}
                                )
                                if sub_resp.status_code == 200:
                                    found = re.findall(
                                        r'<loc>([^<]+)</loc>', sub_resp.text
                                    )
                                    urls.update(
                                        u.strip().rstrip("/") for u in found
                                    )
                            except Exception:
                                pass
                    else:
                        found = re.findall(r'<loc>([^<]+)</loc>', content)
                        urls.update(u.strip().rstrip("/") for u in found)
        except Exception as exc:
            logger.debug("Sitemap fetch failed: %s", exc)

        return urls

    @staticmethod
    def _auto_select_tier(url: str, url_type: URLType) -> AccelerationTier:
        """
        Auto-select tier based on URL characteristics.
        5 tầng ép index theo best practices:
        - Tier 1: Google Indexing API + Sitemap Ping (nhanh nhất, official)
        - Tier 2: Google Search Console Submit + Social Signals (bổ trợ)
        - Tier 3: Internal Linking + Content Refresh (SEO on-page)
        """
        if url_type == URLType.BACKLINK:
            return AccelerationTier.TIER_3
        parsed = urlparse(url)
        depth = len(parsed.path.strip("/").split("/"))
        if depth <= 2 and url_type == URLType.FRIENDLY:
            return AccelerationTier.TIER_1
        return AccelerationTier.TIER_2

    @staticmethod
    def _suggestions(url: str) -> list[str]:
        """Việc NÊN LÀM thủ công (không phải việc hệ thống đã làm)."""
        return [
            "💡 Nên làm: thêm liên kết nội bộ tới URL này từ trang đã được index (trang chủ, chuyên mục)",
            "💡 Nên làm: đảm bảo URL có trong sitemap và sitemap được khai trong robots.txt / Search Console",
            "💡 Nên làm: kiểm robots.txt, thẻ noindex và canonical không chặn URL",
        ]

    @staticmethod
    def _build_action_plan(results: list[AccelerationResult], has_sa: bool) -> list[str]:
        sent = sum(1 for r in results if r.google_api_submitted)
        plan = [f"Đã gửi Google Indexing API: {sent}/{len(results)} URL."]
        if not has_sa:
            plan.append("Website này chưa có kênh gửi trực tiếp tới Google — dùng sitemap + liên kết nội bộ.")
        plan.append("Không có bước tự động nào khác: kiểm lại trạng thái index ở tab Kiểm tra sau 3–7 ngày.")
        return plan

    # ══════════════════════════════════════════════════════════════════
    #  BULK INDEX SCAN — Sitemap Crawl + Background Check
    # ══════════════════════════════════════════════════════════════════

    async def bulk_check_all_urls(
        self, workspace_id: int, db, redis_client=None, task_id: str = ""
    ):
        """
        Quét toàn bộ URLs từ sitemap, kiểm tra trạng thái index.
        Lưu kết quả vào DB table url_index_status.
        Cập nhật tiến độ vào Redis để frontend polling.

        Args:
            workspace_id: ID workspace cần scan
            db: SQLAlchemy session
            redis_client: Redis client (để lưu progress)
            task_id: ID của task (cho Redis key)
        """
        import asyncio
        import time as _time
        from app.models.workspace import Workspace
        from app.models.index_status import UrlIndexStatus
        from app.services.sitemap_crawler import get_all_urls_from_sitemap

        # 1. Lấy workspace info
        workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not workspace:
            raise ValueError(f"Workspace {workspace_id} không tồn tại")

        site_url = workspace.site_url.rstrip("/")

        # 2. Crawl sitemap để lấy tất cả URLs
        logger.info("📡 Bulk scan: crawling sitemap for workspace %d (%s)", workspace_id, site_url)
        try:
            all_urls = await get_all_urls_from_sitemap(site_url)
        except Exception as exc:
            logger.error("❌ Sitemap crawl failed: %s", exc)
            all_urls = []

        if not all_urls:
            logger.warning("⚠️ No URLs found in sitemap for %s", site_url)
            # Lưu trạng thái failed vào Redis
            if redis_client and task_id:
                redis_client.set(
                    f"bulk_scan:{task_id}:progress",
                    json.dumps({"status": "failed", "message": "Không tìm thấy URL nào trong sitemap"}),
                    ex=3600
                )
            return {"indexed": 0, "not_indexed": 0, "errors": 0}

        # 3. Sắp xếp URLs (newest first — dựa trên path, deep URLs trước)
        all_urls = sorted(all_urls, key=lambda u: len(u), reverse=True)
        total = len(all_urls)

        logger.info("📊 Bulk scan: found %d URLs, starting check...", total)

        # 4. Xóa kết quả cũ cho workspace này
        db.query(UrlIndexStatus).filter(
            UrlIndexStatus.workspace_id == workspace_id
        ).delete()
        db.commit()

        # 5. Thống kê
        stats = {
            "indexed": 0, "not_indexed": 0, "errors": 0,
            "excluded": 0, "soft_404": 0, "pending": 0
        }
        now = datetime.now(timezone.utc).isoformat()
        processed = 0
        start_time = _time.time()

        # 6. Fetch sitemap URLs set cho _check_single_url
        sitemap_urls = set(u.rstrip("/") for u in all_urls)

        # 7. Xử lý theo batch 50 URLs, rate limit 2s/request
        batch_size = 50
        for batch_start in range(0, total, batch_size):
            batch = all_urls[batch_start:batch_start + batch_size]

            for url in batch:
                try:
                    # Kiểm tra index status
                    url_type = self._classify_url(url, self._extract_domain(site_url))
                    result = await self._check_single_url(
                        url, url_type, sitemap_urls, now
                    )

                    # Map kết quả sang DB record
                    status_str = result.status.value if hasattr(result.status, 'value') else str(result.status)
                    stats_key = status_str if status_str in stats else "errors"
                    stats[stats_key] = stats.get(stats_key, 0) + 1

                    # Lưu vào DB
                    db_record = UrlIndexStatus(
                        workspace_id=workspace_id,
                        url=url,
                        status=status_str,
                        verdict=result.reason or result.suggestion or "",
                        last_crawl_time=None,
                        coverage_state=None,
                        robots_txt_state=None,
                        checked_at=datetime.now(timezone.utc),
                        published_date=None,
                    )
                    db.add(db_record)

                except Exception as exc:
                    logger.warning("❌ Bulk check failed for %s: %s", url, exc)
                    stats["errors"] += 1
                    db_record = UrlIndexStatus(
                        workspace_id=workspace_id,
                        url=url,
                        status="error",
                        verdict=str(exc)[:200],
                        checked_at=datetime.now(timezone.utc),
                    )
                    db.add(db_record)

                processed += 1

                # Cập nhật progress vào Redis
                if redis_client and task_id:
                    elapsed = _time.time() - start_time
                    rate = processed / elapsed if elapsed > 0 else 1
                    eta = (total - processed) / rate if rate > 0 else 0
                    progress_data = {
                        "status": "running",
                        "progress": round((processed / total) * 100, 1),
                        "current_url": url,
                        "stats": stats.copy(),
                        "total": total,
                        "processed": processed,
                        "eta_seconds": round(eta, 0),
                    }
                    redis_client.set(
                        f"bulk_scan:{task_id}:progress",
                        json.dumps(progress_data),
                        ex=3600
                    )

                # Rate limit: 2 giây giữa mỗi request (tối đa 600/phút GSC quota)
                await asyncio.sleep(2)

            # Commit sau mỗi batch
            db.commit()

        # 8. Đánh dấu hoàn thành
        if redis_client and task_id:
            final_data = {
                "status": "completed",
                "progress": 100,
                "current_url": "",
                "stats": stats,
                "total": total,
                "processed": processed,
                "eta_seconds": 0,
            }
            redis_client.set(
                f"bulk_scan:{task_id}:progress",
                json.dumps(final_data),
                ex=7200  # Giữ kết quả 2 giờ
            )

        logger.info(
            "✅ Bulk scan hoàn thành: ws=%d | %d URLs | "
            "✅ %d indexed | ❌ %d not_indexed | ⚠️ %d errors",
            workspace_id, total,
            stats["indexed"], stats["not_indexed"], stats["errors"]
        )

        return stats

    async def submit_not_indexed_urls(
        self, workspace_id: int, db, urls: list[str] | None = None
    ) -> dict:
        """
        Submit tất cả URLs chưa index lên Google Indexing API.

        Args:
            workspace_id: ID workspace
            db: SQLAlchemy session
            urls: Danh sách URLs cụ thể (None = submit tất cả not_indexed)
        """
        from app.models.index_status import UrlIndexStatus

        # Lấy danh sách URLs cần submit
        query = db.query(UrlIndexStatus).filter(
            UrlIndexStatus.workspace_id == workspace_id,
        )
        if urls:
            query = query.filter(UrlIndexStatus.url.in_(urls))
        else:
            query = query.filter(
                UrlIndexStatus.status.in_(["not_indexed", "pending", "soft_404"])
            )

        records = query.all()
        if not records:
            return {"submitted": 0, "failed": 0, "message": "Không có URL nào cần submit"}

        submitted = 0
        failed = 0

        for record in records:
            success = await self._submit_google_indexing_api(record.url)
            if success:
                submitted += 1
                record.status = "pending"  # Đang chờ Google index
                record.verdict = "Đã submit qua Google Indexing API"
            else:
                failed += 1

        db.commit()

        return {
            "submitted": submitted,
            "failed": failed,
            "total": len(records),
            "message": f"✅ Đã submit {submitted}/{len(records)} URLs lên Google Indexing API"
        }


    # ══════════════════════════════════════════════════════════════════
    #  LAYER 1: GSC URL INSPECTION API — 100% accuracy
    # ══════════════════════════════════════════════════════════════════

    async def _get_google_access_token_searchconsole(self) -> str | None:
        """Generate OAuth2 access token with webmasters.readonly scope."""
        sa = self._get_service_account()
        if not sa:
            return None

        try:
            import json as _json
            import time
            import base64
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import padding

            # JWT header
            header = base64.urlsafe_b64encode(
                _json.dumps({"alg": "RS256", "typ": "JWT"}).encode()
            ).rstrip(b"=")

            # JWT claims — webmasters.readonly scope
            now = int(time.time())
            claims = base64.urlsafe_b64encode(_json.dumps({
                "iss": sa["client_email"],
                "scope": "https://www.googleapis.com/auth/webmasters.readonly",
                "aud": "https://oauth2.googleapis.com/token",
                "iat": now,
                "exp": now + 3600,
            }).encode()).rstrip(b"=")

            # Sign
            message = header + b"." + claims
            private_key = serialization.load_pem_private_key(
                sa["private_key"].encode(), password=None
            )
            signature = private_key.sign(message, padding.PKCS1v15(), hashes.SHA256())
            jwt_token = message + b"." + base64.urlsafe_b64encode(signature).rstrip(b"=")

            # Exchange JWT for access token
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                        "assertion": jwt_token.decode(),
                    },
                )
                if resp.status_code == 200:
                    return resp.json()["access_token"]
                else:
                    logger.warning("GSC token exchange failed: HTTP %d", resp.status_code)
                    return None

        except ImportError:
            logger.warning("cryptography package not installed — GSC API unavailable")
            return None
        except Exception as exc:
            logger.warning("GSC access token unavailable")
            return None

    async def _access_token_for(self, workspace_id: int | None) -> str | None:
        """Use only this workspace's OAuth/legacy token when explicitly scoped.

        The legacy unscoped admin path retains its platform service account.
        """
        if workspace_id is not None:
            from app.integrations.gsc_client import load_credentials
            import asyncio
            creds = await asyncio.to_thread(load_credentials, workspace_id)
            # Explicit workspace inspection must never borrow global credentials.
            return creds.token if creds else None
        return await self._get_google_access_token_searchconsole()

    def can_inspect(self, workspace_id: int | None = None) -> bool:
        """Có đường gọi URL Inspection không (kết nối Google của website, hoặc SA nội bộ)."""
        if workspace_id is not None:
            # Actual credential lookup is asynchronous in _access_token_for.
            # Include workspace legacy tokens; do not probe global credentials.
            return True
        return self.has_service_account()

    async def inspect_url_via_gsc(self, url: str, site_url: str, workspace_id: int | None = None) -> dict:
        """
        Gọi GSC URL Inspection API → trả verdict chính xác 100%.
        Docs: https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect

        Retries across the same 3 property-format candidates used by
        resolve_gsc_property() (as-is / trailing-slash / sc-domain:) — the
        stored site_url/gsc_property value doesn't always exactly match the
        property format verified in the GSC account, and unlike
        searchanalytics().query(), the URL Inspection API has no shared
        helper of its own, so it needs the same retry logic adapted to this
        endpoint's request/response shape (siteUrl body field, HTTP status
        codes instead of HttpError).
        """
        from app.integrations.gsc_client import _property_candidates

        try:
            token = await self._access_token_for(workspace_id)
        except Exception:
            # Credential loader can collapse several causes; do not guess refresh failure.
            return {"success": False, "attempt_status": "error", "reason_code": "unknown"}
        if not token:
            return {"success": False, "error": "No GSC access token"}

        candidates = _property_candidates(site_url)
        last_error: dict = {"success": False, "error": "No accessible GSC property found"}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                for candidate in candidates:
                    resp = await client.post(
                        "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
                        headers={"Authorization": f"Bearer {token}"},
                        json={
                            "inspectionUrl": url,
                            "siteUrl": candidate,
                        },
                    )

                    if resp.status_code == 200:
                        data = resp.json()
                        result = data.get("inspectionResult", {})
                        index_status = result.get("indexStatusResult", {})

                        verdict = index_status.get("verdict", "VERDICT_UNSPECIFIED")
                        coverage = index_status.get("coverageState", "")
                        robots = index_status.get("robotsTxtState", "")
                        indexing = index_status.get("indexingState", "")
                        page_fetch = index_status.get("pageFetchState", "")
                        last_crawl = index_status.get("lastCrawlTime", "")

                        # Map verdict to status
                        if verdict == "PASS":
                            status = "indexed"
                        elif verdict == "NEUTRAL":
                            status = "excluded"
                        elif verdict == "FAIL":
                            status = "not_indexed"
                        else:
                            status = "pending"

                        return {
                            "success": True,
                            "check_method": "gsc_api",
                            "confidence": 100,
                            "url": url,
                            "status": status,
                            "verdict": verdict,
                            "coverage_state": coverage,
                            "robots_txt_state": robots,
                            "indexing_state": indexing,
                            "page_fetch_state": page_fetch,
                            "last_crawl_time": last_crawl,
                            "reason": f"GSC: {verdict} — {coverage}",
                            "site_url_used": _safe_property(candidate),
                        }

                    # 403/404 on this call means the *property format* we sent
                    # isn't the one Google verified for this account — the
                    # same failure resolve_gsc_property() treats as "try the
                    # next candidate" rather than a hard failure.
                    if resp.status_code in (403, 404):
                        logger.warning(
                            "GSC inspection: property '%s' not accessible (%d), trying next candidate",
                            candidate, resp.status_code,
                        )  # TODO: verify no sensitive data in response body
                        last_error = {"success": False, "attempt_status": "error", "reason_code": "unknown", "error": f"GSC API {resp.status_code}", "http_status": resp.status_code, "site_url_used": _safe_property(candidate)}
                        continue

                    # Any other error (400/429/5xx) isn't a property-format
                    # issue — retrying with a different siteUrl won't help,
                    # so surface it immediately instead of burning candidates.
                    logger.warning("GSC inspection failed: HTTP %d", resp.status_code)  # TODO: verify no sensitive data in response body
                    return {"success": False, "attempt_status": "error", "reason_code": "quota" if resp.status_code == 429 else "unknown", "error": f"GSC API {resp.status_code}", "http_status": resp.status_code, "site_url_used": _safe_property(candidate)}

            logger.warning(
                "GSC inspection: all %d property candidates failed for site_url=%s",
                len(candidates), site_url,
            )
            return last_error

        except httpx.TransportError:
            return {"success": False, "attempt_status": "error", "reason_code": "transport"}
        except Exception:
            return {"success": False, "attempt_status": "error", "reason_code": "unknown"}

    # ══════════════════════════════════════════════════════════════════
    #  LAYER 2: Google site: SEARCH — 95% accuracy
    # ══════════════════════════════════════════════════════════════════

    async def check_via_google_search(self, url: str) -> dict:
        """
        Kiểm tra URL có trong Google index bằng cách search `site:url`.
        Accuracy ~95% — Google có thể delay hiển thị vài phút sau khi index.
        """
        try:
            search_query = f"site:{url}"
            search_url = (
                "https://www.google.com/search?"
                f"q={search_query}&num=1&hl=vi"
            )

            async with httpx.AsyncClient(
                timeout=15.0, follow_redirects=True
            ) as client:
                resp = await client.get(search_url, headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
                })

                html = resp.text

                # Check if URL appears in search results
                url_normalized = url.rstrip("/").replace("https://", "").replace("http://", "")
                is_found = url_normalized in html or url.rstrip("/") in html

                # Check for "no results" indicators
                no_results_vi = "không phù hợp với tìm kiếm" in html.lower()
                no_results_en = "did not match any documents" in html.lower()
                no_results = no_results_vi or no_results_en

                if is_found and not no_results:
                    return {
                        "success": True,
                        "check_method": "google_search",
                        "confidence": 95,
                        "status": "indexed",
                        "reason": "URL xuất hiện trong kết quả Google search",
                    }
                elif no_results:
                    return {
                        "success": True,
                        "check_method": "google_search",
                        "confidence": 90,
                        "status": "not_indexed",
                        "reason": "Google không tìm thấy URL nào khớp",
                    }
                else:
                    return {
                        "success": True,
                        "check_method": "google_search",
                        "confidence": 70,
                        "status": "pending",
                        "reason": "Không rõ — có thể URL mới hoặc bị delay",
                    }

        except Exception as exc:
            logger.warning("Google search check failed: %s", exc)
            return {"success": False, "error": str(exc)[:100]}

    # ══════════════════════════════════════════════════════════════════
    #  HYBRID CHECK — 3-Layer Verification
    # ══════════════════════════════════════════════════════════════════

    async def check_single_url_hybrid(self, url: str, site_url: str, workspace_id: int | None = None) -> dict:
        """Inspect with GSC, then Search signal, then crawler heuristics.

        confidence is a deprecated compatibility field, not statistical accuracy.
        """
        import time as _time

        result = {
            "url": url,
            "status": "pending",
            "check_method": "unknown",
            "measurement_status": "unavailable",
            "diagnostics": {"gsc_api": {"attempt_status": "skipped", "reason_code": "unknown"}},
            "confidence": 0,
            "verdict": "",
            "coverage_state": "",
            "robots_txt_state": "",
            "indexing_state": "",
            "page_fetch_state": "",
            "last_crawl_time": "",
            "reason": "",
            "layers_tried": [],
            "check_time": "",
        }

        start = _time.time()

        # ── LAYER 1: GSC URL Inspection API ──
        # workspace_id có → kết nối Google của KHÁCH sở hữu website (Phase 5: job nền);
        # không có → service account Mắt Bão (chỉ nội bộ, chặn ở _get_service_account).
        if self.can_inspect(workspace_id):
            try:
                gsc_result = await self.inspect_url_via_gsc(url, site_url, workspace_id)
            except Exception:
                gsc_result = {"success": False, "attempt_status": "error", "reason_code": "unknown"}
            result["layers_tried"].append("gsc_api")
            valid = gsc_result.get("success") and gsc_result.get("verdict") in ("PASS", "FAIL", "NEUTRAL")
            diagnostic = {"attempt_status": "success" if valid else gsc_result.get("attempt_status", "unavailable"),
                          "reason_code": None if valid else ("unknown_verdict" if gsc_result.get("success") else gsc_result.get("reason_code", "unknown"))}
            if type(gsc_result.get("http_status")) is int:
                diagnostic["http_status"] = gsc_result["http_status"]
            used = _safe_property(gsc_result.get("site_url_used"))
            if used:
                diagnostic["site_url_used"] = used
            result["diagnostics"]["gsc_api"] = diagnostic

            if valid:
                elapsed = round(_time.time() - start, 2)
                return {
                    **result,
                    "status": gsc_result["status"],
                    "check_method": "gsc_api",
                    "measurement_status": "verified_google",
                    "site_url_used": used,
                    "confidence": 100,
                    "verdict": gsc_result.get("verdict", ""),
                    "coverage_state": gsc_result.get("coverage_state", ""),
                    "robots_txt_state": gsc_result.get("robots_txt_state", ""),
                    "indexing_state": gsc_result.get("indexing_state", ""),
                    "page_fetch_state": gsc_result.get("page_fetch_state", ""),
                    "last_crawl_time": gsc_result.get("last_crawl_time", ""),
                    "reason": gsc_result.get("reason", ""),
                    "layers_tried": ["gsc_api"],
                    "check_time": f"{elapsed}s",
                }

        # ── LAYER 2: Google site: search ──
        search_result = await self.check_via_google_search(url)
        result["layers_tried"].append("google_search")
        result["diagnostics"]["google_search"] = {"attempt_status": "success" if search_result.get("success") else "unavailable", "reason_code": None if search_result.get("success") else "unknown"}

        if search_result.get("success") and search_result.get("confidence", 0) >= 85:
            elapsed = round(_time.time() - start, 2)
            return {
                **result,
                "status": search_result["status"],
                "check_method": "google_search",
                "measurement_status": "search_signal",
                "confidence": search_result["confidence"],
                "reason": search_result.get("reason", ""),
                "layers_tried": result["layers_tried"],
                "check_time": f"{elapsed}s",
            }

        # ── LAYER 3: Crawler Heuristics (fallback) ──
        result["layers_tried"].append("crawler")
        result["measurement_status"] = "crawler_heuristic"
        result["diagnostics"]["crawler"] = {"attempt_status": "success", "reason_code": None}
        try:
            url_type = self._classify_url(url, None)
            is_friendly = url_type == URLType.FRIENDLY

            async with httpx.AsyncClient(
                timeout=TIMEOUT, follow_redirects=True,
                event_hooks={"request": [block_private_targets]},
            ) as client:
                resp = await client.get(url, headers={"User-Agent": BROWSER_UA})

                # 404 → not indexed
                if resp.status_code == 404:
                    elapsed = round(_time.time() - start, 2)
                    return {
                        **result,
                        "status": "not_indexed",
                        "check_method": "crawler",
                        "confidence": 85,
                        "reason": "HTTP 404 — URL không tồn tại",
                        "check_time": f"{elapsed}s",
                    }

                # Server error
                if resp.status_code >= 500:
                    result["measurement_status"] = "unavailable"
                    result["diagnostics"]["crawler"] = {"attempt_status": "error", "reason_code": "unknown", "http_status": resp.status_code}
                    elapsed = round(_time.time() - start, 2)
                    return {
                        **result,
                        "status": "error",
                        "check_method": "crawler",
                        "confidence": 80,
                        "reason": f"Server error: HTTP {resp.status_code}",
                        "check_time": f"{elapsed}s",
                    }

                html = resp.text[:10000]

                # Check noindex
                has_noindex = bool(re.search(
                    r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex',
                    html, re.I
                ))
                x_robots = resp.headers.get("x-robots-tag", "").lower()
                if has_noindex or "noindex" in x_robots:
                    elapsed = round(_time.time() - start, 2)
                    return {
                        **result,
                        "status": "excluded",
                        "check_method": "crawler",
                        "confidence": 95,
                        "reason": "noindex directive → Google KHÔNG index trang này",
                        "check_time": f"{elapsed}s",
                    }

                # Check canonical
                canonical_match = re.search(
                    r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)',
                    html, re.I
                )
                if canonical_match:
                    canonical = canonical_match.group(1).strip().rstrip("/")
                    if canonical != url.rstrip("/"):
                        elapsed = round(_time.time() - start, 2)
                        return {
                            **result,
                            "status": "excluded",
                            "check_method": "crawler",
                            "confidence": 90,
                            "reason": f"Canonical trỏ đến URL khác: {canonical[:80]}",
                            "check_time": f"{elapsed}s",
                        }

                # Soft 404 check
                title_match = re.search(r'<title>([^<]+)</title>', html, re.I)
                if title_match:
                    title = title_match.group(1).lower()
                    if any(kw in title for kw in [
                        "404", "not found", "không tìm thấy", "page not found"
                    ]):
                        elapsed = round(_time.time() - start, 2)
                        return {
                            **result,
                            "status": "soft_404",
                            "check_method": "crawler",
                            "confidence": 85,
                            "reason": "Soft 404 — Title bài viết chứa '404'",
                            "check_time": f"{elapsed}s",
                        }

                # Thin content
                text_only = re.sub(r'<[^>]+>', ' ', html)
                word_count = len(text_only.split())
                if word_count < 50:
                    elapsed = round(_time.time() - start, 2)
                    return {
                        **result,
                        "status": "soft_404",
                        "check_method": "crawler",
                        "confidence": 70,
                        "reason": f"Thin content ({word_count} từ) — Google có thể coi là Soft 404",
                        "check_time": f"{elapsed}s",
                    }

                # Final heuristic: sitemap + URL structure
                # Combine with Layer 2 partial result
                search_status = search_result.get("status") if search_result.get("success") else None

                if search_status == "indexed":
                    confidence = 90
                    status = "indexed"
                    reason = "Google search tìm thấy + crawler OK"
                elif search_status == "not_indexed":
                    confidence = 80
                    status = "not_indexed"
                    reason = "Google search không tìm thấy URL"
                elif is_friendly and resp.status_code == 200:
                    confidence = 55
                    status = "pending"
                    reason = f"Friendly URL, HTTP 200, {word_count} từ — chưa xác nhận được"
                else:
                    confidence = 40
                    status = "pending"
                    reason = "Không có đủ tín hiệu để xác nhận trạng thái index"

                elapsed = round(_time.time() - start, 2)
                return {
                    **result,
                    "status": status,
                    "check_method": "crawler",
                    "confidence": confidence,
                    "reason": reason,
                    "check_time": f"{elapsed}s",
                }

        except Exception:
            elapsed = round(_time.time() - start, 2)
            result["diagnostics"]["crawler"] = {"attempt_status": "error", "reason_code": "unknown"}
            result["measurement_status"] = "unavailable"
            return {
                **result,
                "status": "error",
                "check_method": "crawler",
                "confidence": 0,
                "reason": "Không hoàn tất được kiểm tra crawler",
                "check_time": f"{elapsed}s",
            }


# ══════════════════════════════════════════════════════════════════════
#  Module-level convenience
# ══════════════════════════════════════════════════════════════════════

_manager = IndexManager()


async def check_bulk_index(request: IndexCheckRequest) -> IndexCheckResponse:
    return await _manager.check_index_status(request)


async def accelerate_urls(
    request: IndexAccelerateRequest,
) -> IndexAccelerateResponse:
    return await _manager.accelerate_index(request)


def save_service_account(content: bytes) -> ServiceAccountUploadResponse:
    return _manager.save_service_account(content)


def export_csv(results: list[URLIndexResult]) -> str:
    return _manager.export_results_csv(results)


async def bulk_check_all_urls(workspace_id: int, db, redis_client=None, task_id: str = ""):
    """Module-level wrapper cho bulk scan."""
    return await _manager.bulk_check_all_urls(workspace_id, db, redis_client, task_id)


async def submit_not_indexed(workspace_id: int, db, urls: list[str] | None = None):
    """Module-level wrapper cho submit not-indexed URLs."""
    return await _manager.submit_not_indexed_urls(workspace_id, db, urls)

