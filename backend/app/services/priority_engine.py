"""
GenSeo AI — Priority Engine
==============================
Tính toán Impact / Effort / Priority Score cho danh sách issues,
sắp xếp theo thứ tự ưu tiên cao nhất → thấp nhất.

Usage:
    from app.services.priority_engine import PriorityManager

    pm = PriorityManager()
    prioritized = pm.calculate_priority(issues)
"""

from __future__ import annotations
from typing import Optional


# ══════════════════════════════════════════════════════════════════════
#  Bảng Impact mặc định (thang 1–10, 10 = nghiêm trọng nhất)
# ══════════════════════════════════════════════════════════════════════

DEFAULT_IMPACT: dict[str, int] = {
    # ── Technical (Crawl & Index) ─────────────────────────
    "canonical_mismatch":       10,
    "mixed_content":            9,
    "broken_links":             9,
    "redirect_chain":           8,
    "missing_robots_txt":       8,
    "missing_sitemap":          7,
    "slow_page_speed":          7,
    "orphan_page":              8,

    # ── On-Page SEO ───────────────────────────────────────
    "missing_title":            9,
    "missing_h1":               9,
    "multiple_h1":              7,
    "title_too_long":           5,
    "title_too_short":          6,
    "missing_meta_desc":        6,
    "meta_desc_too_long":       4,
    "thin_content":             7,
    "keyword_stuffing":         6,
    "missing_alt_text":         4,

    # ── Structured Data ───────────────────────────────────
    "missing_jsonld":           5,
    "missing_og":               3,
    "invalid_schema":           6,

    # ── Security ──────────────────────────────────────────
    "no_https":                 10,
    "insecure_forms":           8,
}


# ══════════════════════════════════════════════════════════════════════
#  Bảng Effort mặc định (giờ ước lượng)
# ══════════════════════════════════════════════════════════════════════

EFFORT_CATEGORIES: dict[str, dict] = {
    "technical_fix": {
        "label": "Sửa kỹ thuật",
        "hours": 4,
        "effort_level": "TB",
    },
    "content_fix": {
        "label": "Sửa nội dung",
        "hours": 2,
        "effort_level": "Thấp",
    },
    "content_creation": {
        "label": "Viết nội dung mới",
        "hours": 6,
        "effort_level": "Cao",
    },
    "quick_fix": {
        "label": "Sửa nhanh",
        "hours": 0.5,
        "effort_level": "Thấp",
    },
    "config_change": {
        "label": "Thay đổi cấu hình",
        "hours": 1,
        "effort_level": "Thấp",
    },
}

# Map issue_type → effort category
ISSUE_TO_EFFORT: dict[str, str] = {
    "canonical_mismatch":   "technical_fix",
    "mixed_content":        "technical_fix",
    "broken_links":         "technical_fix",
    "redirect_chain":       "technical_fix",
    "missing_robots_txt":   "config_change",
    "missing_sitemap":      "config_change",
    "slow_page_speed":      "technical_fix",
    "orphan_page":          "content_fix",

    "missing_title":        "quick_fix",
    "missing_h1":           "quick_fix",
    "multiple_h1":          "content_fix",
    "title_too_long":       "quick_fix",
    "title_too_short":      "quick_fix",
    "missing_meta_desc":    "quick_fix",
    "meta_desc_too_long":   "quick_fix",
    "thin_content":         "content_creation",
    "keyword_stuffing":     "content_fix",
    "missing_alt_text":     "content_fix",

    "missing_jsonld":       "technical_fix",
    "missing_og":           "quick_fix",
    "invalid_schema":       "technical_fix",

    "no_https":             "technical_fix",
    "insecure_forms":       "technical_fix",
}

# Action title templates
ACTION_TITLES: dict[str, str] = {
    "canonical_mismatch":   "Khắc phục lỗi Canonical không khớp. Đảm bảo mỗi trang chỉ có 1 canonical duy nhất",
    "mixed_content":        "Khắc phục lỗi Mixed Content (HTTP/HTTPS). Đảm bảo tất cả tài nguyên dùng HTTPS",
    "broken_links":         "Sửa các liên kết hỏng (404). Đảm bảo redirect hoặc cập nhật URL mới",
    "redirect_chain":       "Rút gọn chuỗi Redirect. Đảm bảo chỉ còn tối đa 1 redirect",
    "missing_robots_txt":   "Tạo file robots.txt. Đảm bảo Googlebot có thể crawl đúng cấu trúc",
    "missing_sitemap":      "Tạo và submit Sitemap XML. Đảm bảo Google index đầy đủ trang",
    "slow_page_speed":      "Tối ưu tốc độ tải trang. Đảm bảo LCP dưới 2.5 giây",
    "orphan_page":          "Thêm internal links cho trang mồ côi. Đảm bảo Googlebot phát hiện được trang",

    "missing_title":        "Thêm thẻ Title còn thiếu. Đảm bảo chứa từ khóa chính trong 60 ký tự",
    "missing_h1":           "Thêm thẻ H1 còn thiếu. Đảm bảo mỗi trang có đúng 1 thẻ H1 chứa keyword",
    "multiple_h1":          "Gộp thẻ H1 trùng lặp. Đảm bảo chỉ có 1 thẻ H1 duy nhất",
    "title_too_long":       "Rút gọn Title quá dài. Đảm bảo dưới 60 ký tự để hiển thị đầy đủ trên SERP",
    "title_too_short":      "Mở rộng Title quá ngắn. Đảm bảo từ 30-60 ký tự mô tả chính xác nội dung",
    "missing_meta_desc":    "Thêm Meta Description. Đảm bảo 120-155 ký tự có CTA hấp dẫn",
    "meta_desc_too_long":   "Rút gọn Meta Description. Đảm bảo dưới 155 ký tự",
    "thin_content":         "Bổ sung nội dung mỏng. Đảm bảo tối thiểu 300 từ chất lượng, có chiều sâu",
    "keyword_stuffing":     "Giảm mật độ từ khóa nhồi nhét. Đảm bảo dưới 2.5% và viết tự nhiên",
    "missing_alt_text":     "Thêm Alt Text cho hình ảnh. Đảm bảo mô tả có chứa từ khóa liên quan",

    "missing_jsonld":       "Thêm Schema JSON-LD. Đảm bảo Google hiểu cấu trúc dữ liệu của trang",
    "missing_og":           "Thêm Open Graph tags. Đảm bảo hiển thị đẹp khi chia sẻ lên MXH",
    "invalid_schema":       "Sửa Schema Markup không hợp lệ. Đảm bảo pass Google Rich Results Test",

    "no_https":             "Chuyển đổi sang HTTPS. Đảm bảo bảo mật và tín hiệu xếp hạng cho Google",
    "insecure_forms":       "Sửa form không bảo mật. Đảm bảo submit qua HTTPS",
}


# ══════════════════════════════════════════════════════════════════════
#  PriorityManager
# ══════════════════════════════════════════════════════════════════════

class PriorityManager:
    """
    Tính toán và sắp xếp danh sách lỗi SEO theo thứ tự ưu tiên.

    Priority Score = Impact × (10 / Effort_hours)
    → Impact càng cao + Effort càng thấp = Priority càng cao
    """

    def __init__(
        self,
        impact_map: Optional[dict[str, int]] = None,
        effort_map: Optional[dict[str, str]] = None,
    ):
        self.impact_map = impact_map or DEFAULT_IMPACT
        self.effort_map = effort_map or ISSUE_TO_EFFORT

    def calculate_priority(self, issues: list[dict]) -> list[dict]:
        """
        Nhận danh sách issues từ SEOAnalyzer.analyze_page()
        và trả về danh sách đã enriched + sắp xếp theo priority.

        Args:
            issues: list of dicts, mỗi dict có ít nhất:
                    {"rule_id": str, "type": str, "message": str, "penalty": int}

        Returns:
            list[dict] đã sắp xếp, mỗi item chứa thêm:
                - impact_score (1-10)
                - effort_category (tên nhóm effort)
                - effort_level ("Cao" / "TB" / "Thấp")
                - estimated_time ("4 giờ", "0.5 giờ", ...)
                - priority_score (float, càng cao càng cần fix trước)
                - action_title (tiêu đề hành động)
                - impact_label ("Cao" / "Trung bình" / "Thấp")
        """
        enriched: list[dict] = []

        for issue in issues:
            rule_id = issue.get("rule_id", "unknown")

            # ── Impact ────────────────────────────────────────────
            impact_score = self.impact_map.get(rule_id, 5)

            # ── Effort ────────────────────────────────────────────
            effort_key = self.effort_map.get(rule_id, "content_fix")
            effort_info = EFFORT_CATEGORIES.get(effort_key, EFFORT_CATEGORIES["content_fix"])
            effort_hours = effort_info["hours"]
            effort_level = effort_info["effort_level"]

            # ── Priority Score ────────────────────────────────────
            # Tránh chia cho 0
            priority_score = round(impact_score * (10 / max(effort_hours, 0.1)), 2)

            # ── Impact Label ──────────────────────────────────────
            if impact_score >= 8:
                impact_label = "Cao"
            elif impact_score >= 5:
                impact_label = "Trung bình"
            else:
                impact_label = "Thấp"

            # ── Time format ───────────────────────────────────────
            if effort_hours < 1:
                estimated_time = f"{int(effort_hours * 60)} phút"
            else:
                estimated_time = f"{int(effort_hours)} giờ"

            # ── Action Title ──────────────────────────────────────
            action_title = ACTION_TITLES.get(
                rule_id,
                f"Khắc phục lỗi {issue.get('message', rule_id)}"
            )

            enriched.append({
                **issue,
                "impact_score": impact_score,
                "impact_label": impact_label,
                "effort_category": effort_key,
                "effort_level": effort_level,
                "estimated_time": estimated_time,
                "priority_score": priority_score,
                "action_title": action_title,
            })

        # Sắp xếp: Priority Score giảm dần (cao nhất lên đầu)
        enriched.sort(key=lambda x: x["priority_score"], reverse=True)

        return enriched


# ══════════════════════════════════════════════════════════════════════
#  Module-level convenience
# ══════════════════════════════════════════════════════════════════════

_manager = PriorityManager()

def calculate_priority(issues: list[dict]) -> list[dict]:
    """Module-level wrapper."""
    return _manager.calculate_priority(issues)


# Test trực tiếp
if __name__ == "__main__":
    import json

    sample_issues = [
        {"rule_id": "missing_h1",    "type": "critical", "message": "Thiếu H1",                 "penalty": 20},
        {"rule_id": "title_too_long","type": "warning",  "message": "Title > 60 ký tự",         "penalty": 5},
        {"rule_id": "orphan_page",   "type": "critical", "message": "Trang mồ côi (0 inlinks)", "penalty": 15},
        {"rule_id": "missing_jsonld","type": "warning",  "message": "Thiếu JSON-LD",            "penalty": 5},
        {"rule_id": "missing_og",    "type": "info",     "message": "Thiếu Open Graph",         "penalty": 1},
    ]

    pm = PriorityManager()
    result = pm.calculate_priority(sample_issues)
    print(json.dumps(result, indent=2, ensure_ascii=False))
