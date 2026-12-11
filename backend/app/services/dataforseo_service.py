"""
GenSeo AI — DataForSEO Service  ★  v1.0
=========================================
Integrates DataForSEO API for:
  - Search Volume, CPC, Competition
  - Keyword Difficulty (KD)
  - Domain Metrics (DA, backlinks, referring domains)

Free tier: ~$0.001/keyword. Max 1000 keywords/batch.
"""

from __future__ import annotations

import base64
import logging
from typing import Optional
from urllib.parse import urlsplit

from app.services.aio_integrity import safe_reference_url, reference_url_structure

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class DataForSEOService:
    """DataForSEO REST API client."""

    BASE_URL = "https://api.dataforseo.com/v3"

    # SaaS Phase 2: đọc MỖI LẦN dùng (khoá theo khách đang gọi). Trước đây chụp lúc
    # khởi tạo singleton → mọi khách dùng tài khoản DataForSEO của Mắt Bão.
    @property
    def login(self):
        return get_settings().DATAFORSEO_LOGIN

    @property
    def password(self):
        return get_settings().DATAFORSEO_PASSWORD

    @property
    def _configured(self) -> bool:
        return bool(self.login and self.password)

    def _auth_header(self) -> str:
        token = base64.b64encode(
            f"{self.login}:{self.password}".encode()
        ).decode()
        return f"Basic {token}"

    async def _post(self, endpoint: str, payload: list) -> dict:
        """Make authenticated POST request to DataForSEO."""
        if not self._configured:
            raise ValueError("DataForSEO chưa cấu hình — thêm DATAFORSEO_LOGIN/PASSWORD vào .env")

        from app.infrastructure.circuit_breaker import CircuitBreaker, CircuitOpenError

        cb = CircuitBreaker.for_api("dataforseo")
        if not cb.can_execute():
            raise CircuitOpenError("dataforseo circuit is OPEN — no fallback configured")

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                r = await client.post(
                    f"{self.BASE_URL}{endpoint}",
                    headers={
                        "Authorization": self._auth_header(),
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                if r.status_code == 403:
                    logger.error("DataForSEO 403 Forbidden for %s — API plan không hỗ trợ endpoint này", endpoint)
                    raise ValueError(
                        f"DataForSEO trả về 403 Forbidden cho endpoint {endpoint}. "
                        f"Gói API hiện tại không hỗ trợ tính năng này. "
                        f"Vui lòng nâng cấp gói DataForSEO Labs tại https://app.dataforseo.com/"
                    )
                r.raise_for_status()
                result = r.json()
        except Exception:
            cb.record_failure()
            raise
        cb.record_success()
        return result

    # ══════════════════════════════════════════════════════════════════
    #  1. Keyword Search Volume + CPC + Competition
    # ══════════════════════════════════════════════════════════════════

    async def get_keyword_data(
        self,
        keywords: list[str],
        location_code: int = 2704,  # Vietnam
        language_code: str = "vi",
    ) -> list[dict]:
        """
        Batch keyword data: Volume, CPC, Competition, Monthly Searches.
        Max 1000 keywords/request.
        """
        if not keywords:
            return []

        payload = [{
            "keywords": keywords[:1000],
            "location_code": location_code,
            "language_code": language_code,
        }]

        try:
            response = await self._post(
                "/keywords_data/google_ads/search_volume/live",
                payload,
            )

            results = []
            tasks = response.get("tasks", [])
            if tasks and tasks[0].get("result"):
                for item in tasks[0]["result"]:
                    if not item:
                        continue
                    results.append({
                        "keyword": item.get("keyword", ""),
                        "search_volume": item.get("search_volume", 0),
                        "competition": item.get("competition", 0),
                        "competition_level": item.get("competition_level", ""),
                        "cpc": item.get("cpc", 0),
                        "monthly_searches": item.get("monthly_searches", []),
                    })
            return results

        except Exception as e:
            logger.error("DataForSEO keyword data error: %s", e)
            raise

    # ══════════════════════════════════════════════════════════════════
    #  1b. SERP organic — nguồn tra SERP ỔN ĐỊNH (trả tiền theo lượt)
    # ══════════════════════════════════════════════════════════════════

    async def get_serp_organic(
        self,
        keyword: str,
        location_code: int = 2704,   # Vietnam — đã tra lại qua API locations
        language_code: str = "vi",
        depth: int = 20,
    ) -> dict:
        """Tra SERP Google, trả đúng hình dạng của SerpApi để thay thẳng được.

        Dùng live/REGULAR chứ không phải live/advanced. Đo thật 22-09-2026 trên
        cùng một từ khoá: cả hai **cùng giá $0,0035** và cùng trả 19 kết quả
        organic, nhưng regular mất 5,8s còn advanced mất 27,2s.

        Advanced chỉ đáng dùng khi cần các khối đặc biệt (featured snippet,
        AI overview, People Also Ask) — Rank Tracker cần nên vẫn giữ advanced;
        việc dò content gap chỉ cần tên miền nên regular là đủ.
        """
        payload = [{
            "keyword": keyword,
            "location_code": location_code,
            "language_code": language_code,
            "device": "desktop",
            "depth": depth,
        }]
        response = await self._post("/serp/google/organic/live/regular", payload)

        tasks = response.get("tasks") or []
        if not tasks:
            raise ValueError("DataForSEO SERP không trả tasks")
        task = tasks[0]
        if task.get("status_code") != 20000:
            raise ValueError(
                f"DataForSEO SERP {task.get('status_code')}: {task.get('status_message')}"
            )

        result = (task.get("result") or [{}])[0] or {}
        organic = []
        for item in (result.get("items") or []):
            if item.get("type") != "organic":
                continue
            organic.append({
                "position": item.get("rank_absolute") or len(organic) + 1,
                "title": item.get("title") or "",
                "link": item.get("url") or "",
                "snippet": item.get("description") or "",
            })
        return {"organic_results": organic}

    # ══════════════════════════════════════════════════════════════════
    #  2. Keyword Difficulty (KD)
    # ══════════════════════════════════════════════════════════════════

    async def get_keyword_difficulty(
        self,
        keywords: list[str],
        location_code: int = 2704,
        language_code: str = "vi",
    ) -> list[dict]:
        """Keyword Difficulty 0-100 for each keyword."""
        if not keywords:
            return []

        payload = [{
            "keywords": keywords[:1000],
            "location_code": location_code,
            "language_code": language_code,
        }]

        try:
            response = await self._post(
                "/dataforseo_labs/google/bulk_keyword_difficulty/live",
                payload,
            )

            results = []
            tasks = response.get("tasks", [])
            if tasks and tasks[0].get("result"):
                # bulk endpoint nests rows under result[0].items[]
                for res in tasks[0]["result"]:
                    for item in (res.get("items") or []):
                        if not item:
                            continue
                        results.append({
                            "keyword": item.get("keyword", ""),
                            "difficulty": item.get("keyword_difficulty"),
                        })
            return results

        except Exception as e:
            logger.error("DataForSEO KD error: %s", e)
            raise

    # ══════════════════════════════════════════════════════════════════
    #  3. Domain Metrics (DA, backlinks, referring domains)
    # ══════════════════════════════════════════════════════════════════

    async def get_domain_metrics(self, domain: str) -> dict:
        """
        Domain authority, backlinks, referring domains, broken links.
        """
        payload = [{"target": domain}]

        try:
            response = await self._post(
                "/backlinks/domain_pages_summary/live",
                payload,
            )

            tasks = response.get("tasks", [])
            if tasks and tasks[0].get("result"):
                result = tasks[0]["result"][0]
                return {
                    "domain": domain,
                    "domain_rank": result.get("rank", 0),
                    "backlinks_total": result.get("backlinks", 0),
                    "referring_domains": result.get("referring_domains", 0),
                    "broken_backlinks": result.get("broken_backlinks", 0),
                    "referring_pages": result.get("referring_pages", 0),
                    "dofollow": result.get("referring_links_types", {}).get("dofollow", 0),
                    "nofollow": result.get("referring_links_types", {}).get("nofollow", 0),
                }

            return {"domain": domain, "error": "No data returned"}

        except Exception as e:
            logger.error("DataForSEO domain metrics error: %s", e)
            raise

    # ══════════════════════════════════════════════════════════════════
    #  4. Combined: Keyword Data + Difficulty
    # ══════════════════════════════════════════════════════════════════

    async def get_full_keyword_analysis(
        self,
        keywords: list[str],
        location_code: int = 2704,
        language_code: str = "vi",
    ) -> list[dict]:
        """
        Get Volume + CPC + Competition + KD in one call (2 API requests).
        Returns merged results.
        """
        import asyncio

        vol_task = self.get_keyword_data(keywords, location_code, language_code)
        kd_task = self.get_keyword_difficulty(keywords, location_code, language_code)

        vol_data, kd_data = await asyncio.gather(vol_task, kd_task, return_exceptions=True)

        # Build KD lookup
        kd_map = {}
        if isinstance(kd_data, list):
            for item in kd_data:
                kd_map[item["keyword"]] = item.get("difficulty", 0)

        # Merge
        results = []
        if isinstance(vol_data, list):
            for item in vol_data:
                kw = item["keyword"]
                item["difficulty"] = kd_map.get(kw, 0)
                results.append(item)
        elif isinstance(kd_data, list):
            results = kd_data

        return results

    # ══════════════════════════════════════════════════════════════════
    #  5. Account Balance
    # ══════════════════════════════════════════════════════════════════

    async def get_balance(self) -> dict:
        """Check remaining DataForSEO balance."""
        if not self._configured:
            return {"error": "Not configured"}

        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(
                f"{self.BASE_URL}/appendix/user_data",
                headers={"Authorization": self._auth_header()},
            )
            r.raise_for_status()
            data = r.json()
            tasks = data.get("tasks", [])
            if tasks and tasks[0].get("result"):
                result = tasks[0]["result"][0]
                return {
                    "login": result.get("login", ""),
                    "money_balance": result.get("money", {}).get("balance", 0),
                    "money_total_spent": result.get("money", {}).get("total", 0),
                }
            return {"error": "Could not fetch balance"}

    # ══════════════════════════════════════════════════════════════════
    #  6. Ranked Keywords (Competitor Organic Keywords)
    # ══════════════════════════════════════════════════════════════════

    async def get_ranked_keywords(
        self,
        target: str,
        location_code: int = 2704,
        language_code: str = "vi",
        limit: int = 50,
        offset: int = 0,
        position_from: int = 1,
        position_to: int = 100,
        order_by: str = "keyword_data.keyword_info.search_volume,desc",
        filters: list | None = None,
    ) -> dict:
        """
        Lấy danh sách keyword organic mà 1 domain đang ranking.

        Endpoint: /v3/dataforseo_labs/google/ranked_keywords/live
        Cost: ~$0.05 / request

        Returns: {total_count, items: [{keyword_data, ranked_serp_element}]}
        """
        if not self._configured:
            raise ValueError("DataForSEO chưa cấu hình")

        payload = [{
            "target": target.replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/"),
            "location_code": location_code,
            "language_code": language_code,
            "limit": min(limit, 1000),
            "offset": offset,
            "order_by": [order_by],
            "filters": filters,
        }]

        # Remove None filters
        if payload[0]["filters"] is None:
            del payload[0]["filters"]

        try:
            response = await self._post(
                "/dataforseo_labs/google/ranked_keywords/live",
                payload,
            )

            tasks = response.get("tasks", [])
            if not tasks:
                logger.warning("DataForSEO ranked_keywords: no tasks in response for %s. Full response: %s",  # TODO: verify no sensitive data in response body
                               target, str(response)[:500])
                return {"total_count": 0, "items": []}

            task = tasks[0]
            status_code = task.get("status_code", 0)
            status_message = task.get("status_message", "")

            if status_code != 20000:
                logger.error("DataForSEO ranked_keywords API error for %s: [%d] %s",
                             target, status_code, status_message)
                return {"total_count": 0, "items": [], "error": f"API Error [{status_code}]: {status_message}"}

            if not task.get("result"):
                logger.warning("DataForSEO ranked_keywords: empty result for %s (status: %d %s)",
                               target, status_code, status_message)
                return {"total_count": 0, "items": []}

            result = task["result"][0]
            total_count = result.get("total_count", 0)
            raw_items = result.get("items", [])

            items = []
            for item in raw_items:
                kw_data = item.get("keyword_data", {})
                kw_info = kw_data.get("keyword_info", {})
                serp_elem = item.get("ranked_serp_element", {})
                serp_info = serp_elem.get("serp_item", {})

                # Extract SERP features
                serp_features = []
                if serp_info.get("type"):
                    serp_features.append(serp_info["type"])
                # Also check if featured snippet, etc.
                rank_group = serp_elem.get("serp_item", {}).get("rank_group", 0)

                # Build full URL from domain + relative path
                relative_url = serp_info.get("relative_url", "") or ""
                full_url = serp_info.get("url", "") or ""
                # Prefer full url if available, else reconstruct from target + relative
                if not full_url and relative_url:
                    full_url = f"https://{target.rstrip('/')}{relative_url}"
                elif not full_url:
                    full_url = relative_url

                items.append({
                    "keyword": kw_data.get("keyword", ""),
                    "position": serp_elem.get("serp_item", {}).get("rank_absolute", 0),
                    "search_volume": kw_info.get("search_volume", 0) or 0,
                    "etv": serp_info.get("etv", 0.0) or 0.0,
                    "url": full_url,
                    "keyword_difficulty": kw_info.get("keyword_difficulty", None),
                    "cpc": kw_info.get("cpc", None),
                    "competition": kw_info.get("competition", None),
                    "competition_level": kw_info.get("competition_level", None),
                    "search_intent": kw_data.get("search_intent_info", {}).get("main_intent", None),
                    "serp_features": serp_features,
                    "monthly_searches": kw_info.get("monthly_searches", []),
                })

            logger.info("DataForSEO ranked_keywords: %s → %d/%d items",
                        target, len(items), total_count)
            return {"total_count": total_count, "items": items}

        except Exception as e:
            logger.error("DataForSEO ranked_keywords error for %s: %s", target, e, exc_info=True)  # TODO: verify no sensitive data in response body
            raise

    # ══════════════════════════════════════════════════════════════════
    #  7. Paid Keywords (Competitor Ads Keywords)
    # ══════════════════════════════════════════════════════════════════

    async def get_paid_keywords(
        self,
        target: str,
        location_code: int = 2704,
        language_code: str = "vi",
        limit: int = 100,
        offset: int = 0,
        order_by: str = "keyword_data.keyword_info.search_volume,desc",
        filters: list | None = None,
    ) -> dict:
        """
        Lấy danh sách keyword paid/ads mà 1 domain đang chạy trên Google Ads.

        Endpoint: /v3/dataforseo_labs/google/ranked_keywords/live
        Uses item_types: ["paid"] to get only paid results.
        Cost: ~$0.05 / request

        Returns: {total_count, items: [{keyword, ad_position, search_volume, cpc, etv,
                   estimated_paid_traffic_cost, url, ...}]}
        """
        if not self._configured:
            raise ValueError("DataForSEO chưa cấu hình")

        clean_target = target.replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/")

        payload = [{
            "target": clean_target,
            "location_code": location_code,
            "language_code": language_code,
            "item_types": ["paid"],
            "limit": min(limit, 1000),
            "offset": offset,
            "order_by": [order_by],
            "filters": filters,
        }]

        if payload[0]["filters"] is None:
            del payload[0]["filters"]

        try:
            response = await self._post(
                "/dataforseo_labs/google/ranked_keywords/live",
                payload,
            )

            tasks = response.get("tasks", [])
            if not tasks:
                logger.warning("DataForSEO paid_keywords: no tasks for %s", target)
                return {"total_count": 0, "items": []}

            task = tasks[0]
            status_code = task.get("status_code", 0)
            status_message = task.get("status_message", "")

            if status_code != 20000:
                logger.error("DataForSEO paid_keywords error for %s: [%d] %s",
                             target, status_code, status_message)
                return {"total_count": 0, "items": [],
                        "error": f"API Error [{status_code}]: {status_message}"}

            if not task.get("result"):
                logger.warning("DataForSEO paid_keywords: empty result for %s", target)
                return {"total_count": 0, "items": []}

            result = task["result"][0]
            total_count = result.get("total_count", 0)
            raw_items = result.get("items", [])

            # Parse paid metrics from the domain-level summary
            metrics = result.get("metrics", {})
            paid_metrics = metrics.get("paid", {})

            items = []
            for item in raw_items:
                kw_data = item.get("keyword_data", {})
                kw_info = kw_data.get("keyword_info", {})
                serp_elem = item.get("ranked_serp_element", {})
                serp_info = serp_elem.get("serp_item", {})

                # Build full URL
                relative_url = serp_info.get("relative_url", "") or ""
                full_url = serp_info.get("url", "") or ""
                if not full_url and relative_url:
                    full_url = f"https://{clean_target}{relative_url}"
                elif not full_url:
                    full_url = relative_url

                # Ad-specific fields
                ad_position = serp_info.get("rank_absolute", 0)
                etv = serp_info.get("etv", 0.0) or 0.0
                cpc = kw_info.get("cpc", 0.0) or 0.0
                search_volume = kw_info.get("search_volume", 0) or 0

                # Estimate monthly ad spend for this keyword: etv × cpc
                estimated_spend = round(etv * cpc, 2) if etv and cpc else 0.0

                items.append({
                    "keyword": kw_data.get("keyword", ""),
                    "ad_position": ad_position,
                    "search_volume": search_volume,
                    "etv": etv,
                    "cpc": cpc,
                    "estimated_spend": estimated_spend,
                    "url": full_url,
                    "keyword_difficulty": kw_info.get("keyword_difficulty"),
                    "competition": kw_info.get("competition"),
                    "competition_level": kw_info.get("competition_level"),
                    "search_intent": kw_data.get("search_intent_info", {}).get("main_intent"),
                    "ad_type": serp_info.get("type", "paid"),
                    "title": serp_info.get("title", ""),
                    "description": serp_info.get("description", ""),
                    "monthly_searches": kw_info.get("monthly_searches", []),
                })

            logger.info("DataForSEO paid_keywords: %s → %d/%d items",
                        target, len(items), total_count)
            return {
                "total_count": total_count,
                "items": items,
                "paid_metrics": {
                    "etv": paid_metrics.get("etv", 0),
                    "count": paid_metrics.get("count", 0),
                    "estimated_paid_traffic_cost": paid_metrics.get("estimated_paid_traffic_cost", 0),
                },
            }

        except Exception as e:
            logger.error("DataForSEO paid_keywords error for %s: %s", target, e, exc_info=True)  # TODO: verify no sensitive data in response body
            raise


    # ══════════════════════════════════════════════════════════════════
    #  8. Keyword-First Ads Lookup (who bids on this keyword?)
    # ══════════════════════════════════════════════════════════════════

    async def get_keyword_advertisers(
        self,
        keyword: str,
        location_code: int = 2704,
        language_code: str = "vi",
    ) -> dict:
        """
        Tìm các domain đang chạy Google Ads cho 1 keyword cụ thể.

        Endpoint: /v3/serp/google/organic/live/advanced
        Returns: list of advertisers with ad copy, position, landing URL.
        """
        payload = [{
            "keyword": keyword,
            "location_code": location_code,
            "language_code": language_code,
            "device": "desktop",
            "os": "windows",
            "depth": 20,
        }]

        try:
            response = await self._post("/serp/google/organic/live/advanced", payload)
            advertisers = []

            tasks = response.get("tasks", [])
            if not tasks or not tasks[0].get("result"):
                return {"keyword": keyword, "advertisers": []}

            result = tasks[0]["result"][0]
            items = result.get("items", []) or []

            for item in items:
                item_type = item.get("type", "")
                if item_type not in ("paid", "paid_subtypes"):
                    continue

                domain = item.get("domain", "")
                title = item.get("title", "")
                description = item.get("description", "")
                url = item.get("url", item.get("displayed_link", ""))
                position = item.get("rank_absolute", 0)

                advertisers.append({
                    "domain": domain,
                    "ad_position": position,
                    "title": title,
                    "description": description,
                    "url": url,
                    "breadcrumb": item.get("breadcrumb", ""),
                    "ad_extensions": item.get("extra", {}),
                })

            logger.info("Keyword advertisers for '%s': %d ads found", keyword, len(advertisers))
            return {
                "keyword": keyword,
                "advertisers": sorted(advertisers, key=lambda x: x["ad_position"]),
                "total_count": result.get("items_count", len(advertisers)),
            }

        except Exception as e:
            logger.error("get_keyword_advertisers error for '%s': %s", keyword, e, exc_info=True)  # TODO: verify no sensitive data in response body
            raise


    # ══════════════════════════════════════════════════════════════════
    #  9. Detect AI Overview (SERP API)
    # ══════════════════════════════════════════════════════════════════

    async def check_serp_ai_overview(
        self,
        keywords: list[str],
        location_code: int = 2704,  # Vietnam
        language_code: str = "vi",
        depth: int = 50,
        *,
        reference_diagnostics: bool = False,
    ) -> dict[str, dict]:
        """
        Check actual presence of AI Overview on SERP for multiple keywords.
        Returns: { keyword: { has_ai_overview, references, serp_features } }
        """
        if not self._configured:
            return {}

        import asyncio

        results: dict[str, dict] = {}
        # DataForSEO allows up to 100 tasks per request for SERP Advanced
        # We will chunk into 100 keywords per payload
        chunks = [keywords[i:i+100] for i in range(0, len(keywords), 100)]

        for chunk in chunks:
            payload = []
            for kw in chunk:
                payload.append({
                    "keyword": kw,
                    "location_code": location_code,
                    "language_code": language_code,
                    "device": "desktop",
                    "os": "windows",
                    "depth": max(1, min(depth, 50)),
                    "load_async_ai_overview": True, # Crucial for AI Overview data
                })

            try:
                response = await self._post("/serp/google/organic/live/advanced", payload)
                tasks = response.get("tasks", [])
                
                for task in tasks:
                    kw = task.get("data", {}).get("keyword", "")
                    if not kw or task.get("status_code", 20000) != 20000 or not task.get("result"):
                        if kw:
                            # Task-level failure (rate limit / invalid task / no result):
                            # the check itself did NOT run — mark it so callers don't
                            # read this as a real "no AI Overview" measurement.
                            code = task.get("status_code")
                            reason = f"provider_status_{code}" if type(code) is int and 10000 <= code <= 99999 else "provider_task_failed"
                            results[kw] = {"has_ai_overview": False, "references": [], "serp_features": [], "check_failed": True, "error_reason": reason}
                        continue
                        
                    result = task["result"][0]
                    if not isinstance(result.get("items"), list):
                        results[kw] = {"check_failed": True, "error_reason": "provider_task_failed"}
                        continue
                    items = result["items"]
                    
                    has_ai_overview = False
                    aio_text_from_dfs = ""
                    references = []
                    seen_reference_urls = set()
                    source_ordinal = 0
                    structure_diagnostics = []

                    def add_references(raw):
                        nonlocal source_ordinal
                        if not isinstance(raw, list):
                            return
                        for ref in raw:
                            source_ordinal += 1
                            url, resolution = safe_reference_url(ref.get("url") if isinstance(ref, dict) else None)
                            if reference_diagnostics and source_ordinal <= 100:
                                structure_diagnostics.append({
                                    "source_ordinal": source_ordinal,
                                    **reference_url_structure(ref.get("url") if isinstance(ref, dict) else None),
                                    "candidate_url": url if resolution == "google_goto_url_candidate" else None,
                                    "resolution_kind": resolution,
                                    "destination_candidate": resolution == "google_goto_url_candidate",
                                })
                            if url and url not in seen_reference_urls:
                                seen_reference_urls.add(url)
                                references.append({"domain": urlsplit(url).hostname, "url": url,
                                                   "_source_ordinal": source_ordinal})
                                if resolution in ("google_goto_url_candidate", "unresolved_intermediary"):
                                    references[-1]["resolution_kind"] = resolution

                    organic_results = []
                    serp_features = set()

                    for item in items:
                        item_type = item.get("type", "")
                        if item_type:
                            serp_features.add(item_type)

                        if item_type == "ai_overview":
                            has_ai_overview = True
                            # Extract AIO text + cited references
                            aio_text_parts = []
                            for aio_item in (item.get("items") or []):
                                if not isinstance(aio_item, dict):
                                    continue
                                # DataForSEO nests text in sub-items
                                t = aio_item.get("text") or aio_item.get("snippet") or aio_item.get("description") or ""
                                if t:
                                    aio_text_parts.append(t.strip())
                                add_references(aio_item.get("references"))
                            # Also check top-level text fields
                            if not aio_text_parts:
                                top_text = item.get("text") or item.get("snippet") or item.get("description") or ""
                                if top_text:
                                    aio_text_parts.append(top_text.strip())
                            aio_text_from_dfs = " ".join(aio_text_parts)[:5000]

                            # Also check top-level references (some DFS responses put them here)
                            add_references(item.get("references"))

                        elif item_type == "organic" and len(organic_results) < 10:
                            url = item.get("url", "")
                            domain = item.get("domain", "")
                            if url and domain:
                                organic_results.append({
                                    "domain": domain,
                                    "url": url,
                                    "title": item.get("title", ""),
                                    "description": item.get("description", ""),
                                    "position": item.get("rank_group", len(organic_results) + 1),
                                })

                    results[kw] = {
                        "has_ai_overview": has_ai_overview,
                        "references": references,
                        "organic_results": organic_results,
                        "serp_features": list(serp_features),
                        "aio_text": aio_text_from_dfs if has_ai_overview else "",
                    }

                    if reference_diagnostics:
                        results[kw]["reference_diagnostics"] = structure_diagnostics

            except Exception as e:
                logger.error("check_serp_ai_overview request failed")
                for kw in chunk:
                    if kw not in results:
                        # Whole-chunk request failure (network error, 403, exhausted
                        # balance…): fail closed — flag it instead of silently
                        # reporting "no AI Overview" as if it had been measured.
                        results[kw] = {"has_ai_overview": False, "references": [], "serp_features": [], "check_failed": True, "error_reason": "provider_request_failed"}

        for observation in results.values():
            observation["provider"] = "dataforseo"
        return results


# Singleton
dataforseo_service = DataForSEOService()
"""
from app.config import get_settings

if not get_settings().DATAFORSEO_LOGIN:
    logger.warning("DataForSEO chưa cấu hình — thêm credentials vào .env")
"""
