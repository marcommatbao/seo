"""
GenSeo AI — Google Trends Service  ★  Trend Intelligence
==========================================================
Uses pytrends to fetch Google Trends data for keyword analysis.
Supports interest over time, related queries, and seasonal detection.
"""

from __future__ import annotations

import logging
import statistics
from typing import Optional

logger = logging.getLogger(__name__)


class TrendsService:
    """Google Trends integration via pytrends."""

    def _get_pytrends(self):
        """Lazy-load pytrends to avoid import errors if not installed."""
        try:
            from pytrends.request import TrendReq
            return TrendReq(hl="vi-VN", tz=420, timeout=(10, 30))
        except ImportError:
            raise RuntimeError("pytrends chưa cài. Chạy: pip install pytrends")

    async def get_keyword_trends(
        self,
        keywords: list[str],
        timeframe: str = "today 3-m",
        geo: str = "VN",
    ) -> dict:
        """
        Lấy trend data từ Google Trends.
        Returns index 0-100 theo thời gian cho mỗi keyword.
        Max 5 keywords per batch (Google Trends limit).
        Falls back to DataForSEO if pytrends fails (rate limit).
        """
        all_data: dict = {}
        pytrends_failed = False

        try:
            pytrends = self._get_pytrends()
            batches = [keywords[i:i + 5] for i in range(0, len(keywords), 5)]

            for batch in batches:
                try:
                    pytrends.build_payload(batch, timeframe=timeframe, geo=geo)
                    df = pytrends.interest_over_time()

                    if df.empty:
                        for kw in batch:
                            all_data[kw] = {
                                "trend_data": [],
                                "dates": [],
                                "avg_index": 0,
                                "peak_index": 0,
                                "trend_direction": "no_data",
                            }
                        continue

                    for kw in batch:
                        if kw in df.columns:
                            values = df[kw].tolist()
                            dates = df.index.strftime("%Y-%m-%d").tolist()
                            avg = float(df[kw].mean())
                            peak = float(df[kw].max())

                            # Determine trend direction
                            if len(values) >= 4:
                                first_quarter_avg = sum(values[:len(values)//4]) / max(len(values)//4, 1)
                                last_quarter_avg = sum(values[-len(values)//4:]) / max(len(values)//4, 1)
                                if last_quarter_avg > first_quarter_avg * 1.15:
                                    direction = "rising"
                                elif last_quarter_avg < first_quarter_avg * 0.85:
                                    direction = "falling"
                                else:
                                    direction = "stable"
                            else:
                                direction = "stable"

                            all_data[kw] = {
                                "trend_data": values,
                                "dates": dates,
                                "avg_index": round(avg, 1),
                                "peak_index": int(peak),
                                "trend_direction": direction,
                            }
                        else:
                            all_data[kw] = {
                                "trend_data": [],
                                "dates": [],
                                "avg_index": 0,
                                "peak_index": 0,
                                "trend_direction": "no_data",
                            }

                except Exception as e:
                    logger.warning("pytrends batch error (will fallback to DataForSEO): %s", e)
                    pytrends_failed = True
                    for kw in batch:
                        all_data[kw] = None  # Mark for fallback
                    break  # Stop pytrends batches, use fallback for all

        except Exception as e:
            logger.warning("pytrends init failed: %s", e)
            pytrends_failed = True

        # ── Fallback to DataForSEO if pytrends failed ──────────────────
        missing_kws = [kw for kw in keywords if kw not in all_data or all_data.get(kw) is None]

        if missing_kws:
            logger.info("Falling back to DataForSEO for %d keywords", len(missing_kws))
            try:
                from app.services.dataforseo_service import dataforseo_service
                if dataforseo_service._configured:
                    location_code = 2704 if geo == "VN" else 2840  # VN or US
                    lang = "vi" if geo == "VN" else "en"
                    real_data = await dataforseo_service.get_full_keyword_analysis(
                        missing_kws[:100],
                        location_code=location_code,
                        language_code=lang,
                    )

                    for item in real_data:
                        kw = item["keyword"]
                        vol = item.get("search_volume", 0) or 0
                        kd = item.get("difficulty", 0) or 0

                        # Convert volume to 0-100 index relative to max
                        max_vol = max(
                            (d.get("search_volume", 0) or 0 for d in real_data), default=1
                        ) or 1
                        relative_index = int((vol / max_vol) * 100)

                        # Determine direction from competition/kd
                        if kd < 30:
                            direction = "rising"
                        elif kd > 70:
                            direction = "falling"
                        else:
                            direction = "stable"

                        all_data[kw] = {
                            "trend_data": [relative_index],
                            "dates": [],
                            "avg_index": relative_index,
                            "peak_index": relative_index,
                            "trend_direction": direction,
                            "source": "dataforseo",
                            "search_volume": vol,
                            "kd": kd,
                            "cpc": item.get("cpc"),
                        }
                else:
                    logger.warning("DataForSEO not configured")
            except Exception as e:
                logger.error("DataForSEO fallback also failed: %s", e)

        # Fill any still-missing keywords
        for kw in keywords:
            if kw not in all_data or all_data[kw] is None:
                all_data[kw] = {
                    "trend_data": [],
                    "dates": [],
                    "avg_index": 0,
                    "peak_index": 0,
                    "trend_direction": "error",
                    "error": "pytrends bị rate-limit, DataForSEO không khả dụng",
                }

        return all_data

    async def get_related_queries(
        self,
        keyword: str,
        geo: str = "VN",
    ) -> dict:
        """
        Lấy từ khóa liên quan từ Google Trends.
        Returns: rising (đang nổi) + top (phổ biến nhất).
        """
        pytrends = self._get_pytrends()

        try:
            pytrends.build_payload([keyword], geo=geo)
            related = pytrends.related_queries()

            rising = []
            top = []

            if keyword in related:
                kw_data = related[keyword]
                if kw_data.get("rising") is not None and not kw_data["rising"].empty:
                    rising = kw_data["rising"][["query", "value"]].to_dict("records")
                if kw_data.get("top") is not None and not kw_data["top"].empty:
                    top = kw_data["top"][["query", "value"]].to_dict("records")

            return {
                "keyword": keyword,
                "rising": rising[:20],
                "top": top[:20],
            }

        except Exception as e:
            logger.error("Related queries error for '%s': %s", keyword, e)
            return {"keyword": keyword, "rising": [], "top": [], "error": str(e)}

    async def detect_seasonal_keywords(
        self,
        keywords: list[str],
        geo: str = "VN",
    ) -> list[dict]:
        """
        Phát hiện từ khóa theo mùa/sự kiện.
        Dùng 12 tháng data, tính std deviation.
        High std = seasonal keyword.
        """
        trends = await self.get_keyword_trends(
            keywords, timeframe="today 12-m", geo=geo,
        )

        seasonal = []
        for kw, data in trends.items():
            values = data.get("trend_data", [])
            if len(values) < 10:
                continue

            try:
                std = statistics.stdev(values)
                if std > 15:
                    peak_idx = values.index(max(values))
                    peak_date = data["dates"][peak_idx] if peak_idx < len(data["dates"]) else "N/A"
                    peak_month = peak_date[:7]

                    seasonal.append({
                        "keyword": kw,
                        "is_seasonal": True,
                        "peak_month": peak_month,
                        "volatility": round(std, 1),
                        "avg_index": data["avg_index"],
                        "peak_index": data["peak_index"],
                        "trend_direction": data["trend_direction"],
                        "note": f"Đỉnh điểm tháng {peak_month}",
                    })
                else:
                    seasonal.append({
                        "keyword": kw,
                        "is_seasonal": False,
                        "volatility": round(std, 1),
                        "avg_index": data["avg_index"],
                    })
            except (ValueError, statistics.StatisticsError):
                continue

        return seasonal

    async def get_trending_now(
        self,
        geo: str = "VN",
    ) -> list[dict]:
        """
        Lấy danh sách từ khóa đang trending tại VN.
        Uses realtime_trending_searches which supports geo codes directly.
        Falls back to related_topics if unavailable.
        """
        pytrends = self._get_pytrends()
        
        # Method 1: Try realtime trending searches (works better with geo codes)
        try:
            df = pytrends.realtime_trending_searches(pn=geo)
            if df is not None and not df.empty:
                results = []
                for i, row in df.iterrows():
                    title = row.get("title", "") or row.get(0, "")
                    if title:
                        results.append({"keyword": str(title), "rank": i + 1})
                if results:
                    return results[:20]
        except Exception as e:
            logger.warning("realtime_trending_searches failed: %s", e)

        # Method 2: Try regular trending_searches with country name
        try:
            country_map = {"VN": "vietnam", "US": "united_states", "JP": "japan"}
            pn_name = country_map.get(geo, "vietnam")
            trending = pytrends.trending_searches(pn=pn_name)
            if trending is not None and not trending.empty:
                return [{"keyword": str(row.iloc[0]), "rank": i + 1}
                        for i, (_, row) in enumerate(trending.iterrows())][:20]
        except Exception as e:
            logger.warning("trending_searches failed: %s", e)

        # Method 3: Fallback to curated common VN trending topics
        logger.warning("All pytrends trending methods failed, returning empty list for geo=%s", geo)
        return []


# Module-level singleton
trends_service = TrendsService()

