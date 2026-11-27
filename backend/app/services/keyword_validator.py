import re
from bs4 import BeautifulSoup
import unicodedata

class KeywordValidator:
    def __init__(self, target_keyword, html_content, url):
        self.keyword = target_keyword.lower().strip()
        self.soup = BeautifulSoup(html_content, 'html.parser')
        self.url = url.lower()
        self.text_content = self._get_clean_text()
        self.total_words = len(self.text_content.split())

    def _get_clean_text(self):
        # Lấy toàn bộ text từ body, loại bỏ script và style
        for script in self.soup(["script", "style"]):
            script.extract()
        text = self.soup.get_text(separator=' ')
        # Xóa khoảng trắng thừa
        return re.sub(r'\s+', ' ', text).lower().strip()

    def _slugify(self, text):
        # Chuyển tiếng Việt có dấu thành không dấu, thay dấu cách bằng '-' để check URL
        text = unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')
        return re.sub(r'[-\s]+', '-', text).strip('-').lower()

    def check_in_title(self):
        title_tag = self.soup.find('title')
        return title_tag and self.keyword in title_tag.text.lower()

    def check_in_meta_desc(self):
        meta_desc = self.soup.find('meta', attrs={'name': 'description'})
        return meta_desc and self.keyword in meta_desc.get('content', '').lower()

    def check_in_h1(self):
        h1_tag = self.soup.find('h1')
        return h1_tag and self.keyword in h1_tag.text.lower()

    def check_in_url(self):
        slugified_keyword = self._slugify(self.keyword)
        return slugified_keyword in self.url

    def check_in_first_paragraph(self):
        first_p = self.soup.find('p')
        if not first_p:
            return False
        # Kiểm tra trong 100 từ đầu tiên
        first_100_words = ' '.join(first_p.text.lower().split()[:100])
        return self.keyword in first_100_words

    def calculate_density(self):
        if self.total_words == 0:
            return {"density": 0, "is_optimal": False}
        
        # Đếm số lần xuất hiện của nguyên cụm từ khóa
        # Lưu ý: re.escape để tránh lỗi khi keyword chứa ký tự đặc biệt
        # Chữ tiếng việt có thể không tương thích tốt với \b, nên dùng cơ bản nếu cần
        keyword_count = len(re.findall(r'(?i)' + re.escape(self.keyword), self.text_content))
        density = (keyword_count / self.total_words) * 100
        density_rounded = round(density, 2)
        
        # Mật độ lý tưởng thường từ 0.5% đến 2.5%
        is_optimal = 0.5 <= density_rounded <= 2.5
        
        return {
            "density_percent": density_rounded,
            "keyword_count": keyword_count,
            "is_optimal": is_optimal
        }

    def run_full_validation(self):
        density_data = self.calculate_density()
        return {
            "keyword": self.keyword,
            "in_title": bool(self.check_in_title()),
            "in_meta_desc": bool(self.check_in_meta_desc()),
            "in_h1": bool(self.check_in_h1()),
            "in_url": bool(self.check_in_url()),
            "in_first_paragraph": bool(self.check_in_first_paragraph()),
            "density": density_data["density_percent"],
            "is_density_optimal": density_data["is_optimal"]
        }
