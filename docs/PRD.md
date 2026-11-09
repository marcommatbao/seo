# PRD — GenSeo AI v7.0

**Cập nhật:** 2026-04-28

---

## Mục tiêu sản phẩm

Xây dựng nền tảng SEO tự động hoá toàn diện, sử dụng AI (Google Gemini) để giúp các agency và doanh nghiệp tăng trưởng traffic tự nhiên thông qua: tạo nội dung, phân tích từ khoá, theo dõi thứ hạng, và phòng thủ trước AI Overview của Google.

---

## Target Users

- **SEO Agency** — quản lý nhiều khách hàng (workspace), cần báo cáo tự động và nội dung hàng loạt
- **In-house SEO Team** — cần công cụ phân tích cạnh tranh và tối ưu nội dung sẵn có
- **Content Marketer** — cần brief và bài viết chuẩn SEO nhanh, có ảnh AI

---

## Core Features

### Nội dung & AI
- Tạo bài viết bằng Gemini (gemini-3-flash-preview) theo brief chuẩn E-E-A-T
- Brief generator tự động từ từ khoá mục tiêu
- AI Copilot: inline suggestions, rewrite, expand trong editor
- Image pipeline: tạo ảnh bằng Imagen 4, tự upload lên WordPress
- Content scoring & quality check (miễn phí và trả phí)
- SERP Content Advisor: phân tích top 10 để tư vấn cấu trúc bài

### Từ khoá & SERP
- Keyword Intelligence: gợi ý, phân nhóm, lập kế hoạch topic cluster
- Competitor Analyzer: so sánh gap từ khoá với đối thủ
- SERP Analysis: phân tích kết quả tìm kiếm thực tế
- AIO Intelligence: theo dõi AI Overview của Google, citation source mapping

### Theo dõi & Cảnh báo
- Rank Tracker: theo dõi thứ hạng theo ngày
- Traffic Anomaly Detection: phát hiện bất thường lưu lượng qua GSC
- Content Decay Analyzer: xác định bài viết đang mất thứ hạng
- GEO Monitor: theo dõi hiển thị trên AI tổng quát (Geo AI)
- Deindex Monitor: cảnh báo khi trang bị loại khỏi index
- Telegram Alerts: thông báo realtime

### Tối ưu & Xuất bản
- Auto Optimizer: tự động đề xuất và áp dụng fix on-page
- Smart Scheduler: lên lịch đăng bài tự động
- WordPress Publisher: xuất bản trực tiếp qua REST API
- Internal Link Manager
- Index Manager (Google Indexing API)

### Phân tích & Báo cáo
- ROI Dashboard: tính toán giá trị traffic, chi phí nội dung
- Weekly Summary: báo cáo tự động gửi qua Telegram
- GSC Command: truy vấn Google Search Console nhanh
- SEO Audit Crawler: kiểm tra kỹ thuật toàn site
- Backlink Monitor & Social Backlink

### Workspace & Multi-tenant
- Mỗi workspace là một client riêng biệt (domain, GSC property, WP site)
- Phân quyền: superadmin / admin / editor / viewer
- Client Portal: dashboard riêng cho khách hàng xem báo cáo

---

## Out of Scope (v7.0)

- Tích hợp Google Ads / Paid Search
- Mobile app native (iOS / Android)
- Tích hợp CMS ngoài WordPress (Shopify, Webflow)
- Phân tích video SEO (YouTube)
- White-label hoàn toàn (custom domain per client)
