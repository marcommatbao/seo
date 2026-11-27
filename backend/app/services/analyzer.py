import json
from bs4 import BeautifulSoup

class SEOAnalyzer:
    """
    Trình phân tích SEO chấm điểm theo phương pháp trừ lùi từ 100 điểm.
    """
    
    # Định nghĩa tập luật (Rules) chấm điểm
    RULES = [
        {"id": "missing_h1", "type": "critical", "penalty": 20, "message": "Thiếu H1"},
        {"id": "multiple_h1", "type": "critical", "penalty": 15, "message": "Nhiều hơn 1 H1"},
        {"id": "missing_title", "type": "critical", "penalty": 20, "message": "Thiếu Title"},
        {"id": "title_too_long", "type": "warning", "penalty": 5, "message": "Title > 60 ký tự"},
        {"id": "orphan_page", "type": "critical", "penalty": 15, "message": "Trang mồ côi (0 inlinks)"},
        {"id": "missing_jsonld", "type": "warning", "penalty": 5, "message": "Thiếu JSON-LD"},
        {"id": "missing_og", "type": "info", "penalty": 1, "message": "Thiếu Open Graph"}
    ]

    def _get_issue(self, rule_id: str) -> dict:
        """Helper lấy thông tin issue từ RULES"""
        rule = next(r for r in self.RULES if r["id"] == rule_id)
        return {
            "rule_id": rule["id"],
            "type": rule["type"],
            "message": rule["message"],
            "penalty": rule["penalty"]
        }

    def analyze_page(self, html_data: str, word_count: int, inlinks_count: int, target_keyword: str = None, url: str = "") -> dict:
        """
        Phân tích mã HTML và trả về object JSON chứa điểm số và danh sách lỗi.
        
        Args:
            html_data (str): Chuỗi HTML của trang web.
            word_count (int): Số từ của bài viết (phục vụ mở rộng sau này).
            inlinks_count (int): Số lượng internal links trỏ đến trang này.
            target_keyword (str, optional): Từ khóa mục tiêu để kiểm tra.
            url (str, optional): URL của trang để kiểm tra slug.
            
        Returns:
            dict: JSON object chứa total_score, issue_counts, danh sách issues và validation keyword (nếu có).
        """
        soup = BeautifulSoup(html_data, "html.parser")
        issues = []
        
        # 1 & 2. Kiểm tra thẻ H1
        h1_tags = soup.find_all("h1")
        if len(h1_tags) == 0:
            issues.append(self._get_issue("missing_h1"))
        elif len(h1_tags) > 1:
            issues.append(self._get_issue("multiple_h1"))
            
        # 3 & 4. Kiểm tra thẻ Title
        title_tag = soup.find("title")
        if not title_tag or not title_tag.string or not title_tag.string.strip():
            issues.append(self._get_issue("missing_title"))
        else:
            title_text = title_tag.string.strip()
            if len(title_text) > 60:
                issues.append(self._get_issue("title_too_long"))
                
        # 5. Kiểm tra Inlinks (Trang mồ côi)
        if inlinks_count == 0:
            issues.append(self._get_issue("orphan_page"))
            
        # 6. Kiểm tra JSON-LD Schema
        jsonld_scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
        if not jsonld_scripts:
            issues.append(self._get_issue("missing_jsonld"))
            
        # 7. Kiểm tra Open Graph tags
        # Tìm các the meta có property bắt đầu bằng "og:"
        og_tags = soup.find_all("meta", attrs={"property": lambda x: x and x.startswith("og:")})
        if not og_tags:
            issues.append(self._get_issue("missing_og"))
            
        # Tính toán tổng điểm (max 100, min 0)
        total_penalty = sum(issue["penalty"] for issue in issues)
        total_score = max(0, 100 - total_penalty)
        
        # Thống kê số lượng lỗi theo mức độ phân loại
        counts = {
            "critical": sum(1 for i in issues if i["type"] == "critical"),
            "warning": sum(1 for i in issues if i["type"] == "warning"),
            "info": sum(1 for i in issues if i["type"] == "info")
        }
        
        result = {
            "total_score": total_score,
            "issue_counts": counts,
            "issues": issues
        }
        
        # 8. Gọi KeywordValidator nếu có target_keyword
        if target_keyword and url:
            from app.services.keyword_validator import KeywordValidator
            validator = KeywordValidator(target_keyword, html_data, url)
            result["keyword_validation"] = validator.run_full_validation()
            
        # Bạn có thể dùng json.dumps(result) nếu cần string chuẩn, 
        # nhưng trong FastAPI trả về dict sẽ tự parse thành JSON.
        return result

# =====================================================================
# Ví dụ sử dụng (có thể test trực tiếp):
if __name__ == "__main__":
    sample_html = """
    <html>
        <head>
            <title>Đây là một tiêu đề rất dài để test cảnh báo warning lớn hơn 60 ký tự</title>
        </head>
        <body>
            <h1>Heading 1 đầu tiên</h1>
            <h1>Heading 1 thứ hai báo lỗi</h1>
        </body>
    </html>
    """
    
    analyzer = SEOAnalyzer()
    
    # Test với trang mồ côi (inlinks = 0)
    report = analyzer.analyze_page(html_data=sample_html, word_count=500, inlinks_count=0)
    
    print(json.dumps(report, indent=4, ensure_ascii=False))
