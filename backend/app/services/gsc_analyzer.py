"""
GenSeo AI — GSC Opportunity Analyzer Service  ★  Module 1B
============================================================
Analyzes Google Search Console export data to identify SEO opportunities:
QUICK WIN, CONTENT GAP, CANNIBALIZATION, FEATURED SNIPPET.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from typing import Optional

from app.schemas.audit import (
    GSCRow,
    GSCAnalysisRequest,
    GSCAnalysisResponse,
    GSCOpportunity,
    GSCOpportunityType,
)

logger = logging.getLogger(__name__)

# Default CTR benchmarks by position (based on industry averages)
DEFAULT_CTR_BENCHMARKS: dict[int, float] = {
    1: 0.28,
    2: 0.15,
    3: 0.11,
    4: 0.08,
    5: 0.06,
    6: 0.05,
    7: 0.04,
    8: 0.03,
    9: 0.03,
    10: 0.02,
}

# Question patterns for featured snippet detection
QUESTION_PATTERNS = [
    "là gì", "như thế nào", "bao nhiêu", "tại sao", "khi nào",
    "ở đâu", "cách", "hướng dẫn", "so sánh", "top", "best",
    "what is", "how to", "why", "when", "where", "which",
]


class GSCAnalyzer:
    """
    Analyzes GSC data to find SEO opportunities using a priority matrix.
    """

    def __init__(
        self,
        ctr_benchmarks: Optional[dict[int, float]] = None,
    ) -> None:
        self.ctr_benchmarks = ctr_benchmarks or DEFAULT_CTR_BENCHMARKS

    def analyze(self, request: GSCAnalysisRequest) -> GSCAnalysisResponse:
        """Run full GSC opportunity analysis."""
        if request.ctr_benchmarks:
            self.ctr_benchmarks = request.ctr_benchmarks

        data = request.data
        opportunities: list[GSCOpportunity] = []

        # ── 1. QUICK WIN: Position 4–15, High impressions, Low CTR ───
        quick_wins = self._find_quick_wins(data)
        opportunities.extend(quick_wins)

        # ── 2. CONTENT GAP: High impressions, Position > 20 ─────────
        content_gaps = self._find_content_gaps(data)
        opportunities.extend(content_gaps)

        # ── 3. CANNIBALIZATION: Multiple URLs same keyword ──────────
        cannibalization = self._find_cannibalization(data)
        opportunities.extend(cannibalization)

        # ── 4. FEATURED SNIPPET: Position 1–5, question query ───────
        snippet_opps = self._find_snippet_opportunities(data)
        opportunities.extend(snippet_opps)

        # Sort by Traffic Potential Score (descending)
        opportunities.sort(key=lambda x: x.traffic_potential_score, reverse=True)

        # Generate summary
        summary = self._generate_summary(
            total=len(data),
            quick_wins=len(quick_wins),
            gaps=len(content_gaps),
            cannibal=len(cannibalization),
            snippets=len(snippet_opps),
        )

        return GSCAnalysisResponse(
            success=True,
            total_rows_analyzed=len(data),
            opportunities=opportunities,
            summary=summary,
            quick_wins_count=len(quick_wins),
            content_gaps_count=len(content_gaps),
            cannibalization_count=len(cannibalization),
            snippet_opportunities_count=len(snippet_opps),
        )

    # ──────────────────────────────────────────────────────────────────
    #  Opportunity Finders
    # ──────────────────────────────────────────────────────────────────

    def _find_quick_wins(self, data: list[GSCRow]) -> list[GSCOpportunity]:
        """QUICK WIN: Position 4–15, High impressions, CTR below benchmark."""
        results: list[GSCOpportunity] = []
        for row in data:
            pos = round(row.position)
            if 4 <= pos <= 15 and row.impressions >= 50:
                benchmark_ctr = self._get_benchmark_ctr(pos)
                if row.ctr < benchmark_ctr:
                    ctr_gap = benchmark_ctr - row.ctr
                    traffic_potential = row.impressions * ctr_gap
                    results.append(GSCOpportunity(
                        type=GSCOpportunityType.QUICK_WIN,
                        url=row.url,
                        query=row.query,
                        impressions=row.impressions,
                        current_ctr=round(row.ctr, 4),
                        current_position=round(row.position, 1),
                        traffic_potential_score=round(traffic_potential, 1),
                        action=f"Tối ưu Title/Meta Description cho query '{row.query}' "
                               f"— CTR hiện tại {row.ctr:.1%} vs benchmark {benchmark_ctr:.1%}. "
                               f"Tiềm năng tăng +{traffic_potential:.0f} clicks/tháng.",
                    ))
        return results

    def _find_content_gaps(self, data: list[GSCRow]) -> list[GSCOpportunity]:
        """CONTENT GAP: High impressions but Position > 20."""
        results: list[GSCOpportunity] = []
        for row in data:
            if row.position > 20 and row.impressions >= 100:
                # Estimate potential if moved to top 5
                potential_ctr = self._get_benchmark_ctr(5)
                traffic_potential = row.impressions * potential_ctr
                results.append(GSCOpportunity(
                    type=GSCOpportunityType.CONTENT_GAP,
                    url=row.url,
                    query=row.query,
                    impressions=row.impressions,
                    current_ctr=round(row.ctr, 4),
                    current_position=round(row.position, 1),
                    traffic_potential_score=round(traffic_potential, 1),
                    action=f"Viết nội dung mới hoặc rewrite cho query '{row.query}' "
                           f"— Current position: {row.position:.0f}, "
                           f"cần nội dung chuyên sâu hơn để lên top 10.",
                ))
        return results

    def _find_cannibalization(self, data: list[GSCRow]) -> list[GSCOpportunity]:
        """CANNIBALIZATION: Multiple URLs ranking for same query."""
        # Group by query
        query_urls: dict[str, list[GSCRow]] = defaultdict(list)
        for row in data:
            query_urls[row.query.lower().strip()].append(row)

        results: list[GSCOpportunity] = []
        for query, rows in query_urls.items():
            unique_urls = set(r.url for r in rows)
            if len(unique_urls) > 1:
                # Sort by position to find the best one
                sorted_rows = sorted(rows, key=lambda r: r.position)
                total_impressions = sum(r.impressions for r in rows)
                best = sorted_rows[0]
                others = [r.url for r in sorted_rows[1:] if r.url != best.url]

                results.append(GSCOpportunity(
                    type=GSCOpportunityType.CANNIBALIZATION,
                    url=best.url,
                    query=query,
                    impressions=total_impressions,
                    current_ctr=round(best.ctr, 4),
                    current_position=round(best.position, 1),
                    traffic_potential_score=round(total_impressions * 0.05, 1),
                    action=f"Keyword cannibalization: {len(unique_urls)} URLs cùng rank cho '{query}'. "
                           f"Giữ URL chính: {best.url}, "
                           f"redirect/canonical các URL phụ: {', '.join(others[:3])}.",
                ))
        return results

    def _find_snippet_opportunities(self, data: list[GSCRow]) -> list[GSCOpportunity]:
        """FEATURED SNIPPET: Position 1–5, question-type query."""
        results: list[GSCOpportunity] = []
        for row in data:
            if row.position <= 5:
                query_lower = row.query.lower()
                is_question = any(pat in query_lower for pat in QUESTION_PATTERNS)
                if is_question:
                    traffic_potential = row.impressions * 0.10  # Snippet CTR boost ~10%
                    results.append(GSCOpportunity(
                        type=GSCOpportunityType.FEATURED_SNIPPET,
                        url=row.url,
                        query=row.query,
                        impressions=row.impressions,
                        current_ctr=round(row.ctr, 4),
                        current_position=round(row.position, 1),
                        traffic_potential_score=round(traffic_potential, 1),
                        action=f"Featured Snippet opportunity cho '{row.query}'. "
                               f"Bổ sung Q&A format, table, hoặc list có structured markup. "
                               f"Thêm FAQ Schema cho câu hỏi này.",
                    ))
        return results

    # ──────────────────────────────────────────────────────────────────
    #  Helpers
    # ──────────────────────────────────────────────────────────────────

    def _get_benchmark_ctr(self, position: int) -> float:
        """Get CTR benchmark for a given position."""
        pos = min(position, 10)
        return self.ctr_benchmarks.get(pos, 0.02)

    @staticmethod
    def _generate_summary(
        total: int,
        quick_wins: int,
        gaps: int,
        cannibal: int,
        snippets: int,
    ) -> list[str]:
        summary = [f"📊 Phân tích {total} dòng dữ liệu GSC."]

        if quick_wins > 0:
            summary.append(f"🎯 {quick_wins} Quick Wins — tối ưu Title/Meta để tăng CTR ngay.")
        if gaps > 0:
            summary.append(f"📝 {gaps} Content Gaps — cần viết nội dung mới/rewrite.")
        if cannibal > 0:
            summary.append(f"⚠️ {cannibal} Keyword Cannibalization — cần consolidate URLs.")
        if snippets > 0:
            summary.append(f"⭐ {snippets} Featured Snippet opportunities — thêm Q&A/table format.")

        return summary[:3]


# ══════════════════════════════════════════════════════════════════════
#  Module-level convenience
# ══════════════════════════════════════════════════════════════════════

_analyzer = GSCAnalyzer()


def analyze_gsc_data(request: GSCAnalysisRequest) -> GSCAnalysisResponse:
    """Module-level convenience wrapper."""
    return _analyzer.analyze(request)
