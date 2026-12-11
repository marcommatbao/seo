# Lưu ý nghiệm thu đo lường trước khi dùng GA4 để ưu tiên nội dung

Kiểm tra 2026-12-11 cho matbao.net, workspace 2. Chỉ đọc dữ liệu; không đổi tracking, sự kiện hay quyền Google.

## Đã xác nhận

- GA4 và GSC đọc dữ liệu được sau khi cấp lại OAuth.
- Kỳ đối chiếu yêu cầu: 2026-11-11 đến 2026-12-08; GSC property https://www.matbao.net/, GA4 property 316693199.
- GSC query/page lấy mẫu tối đa 300 dòng; tổng cấp website là request không dimensions riêng trong code, không phải tổng 300 dòng.
- CDP needs cùng kỳ chạm giới hạn; không dùng tổng chat bị suppress để xếp ưu tiên.

## Chưa được suy ra từ dữ liệu hiện có

- GA4 key events/conversions không tự là số khách, lead hợp lệ hay đơn hàng.
- Lấy conversions chia sessions không phải session key-event rate đã xác nhận; nhiều sự kiện trong một phiên có thể khiến tỷ lệ này rất cao.
- Landing page (not set) xuất hiện nhiều; cần kiểm nguyên nhân, không mặc định là bot hoặc do server-side tracking.
- GSC click và GA4 sessions không bằng nhau về định nghĩa/phạm vi/timezone/consent; chênh lệch lớn cần rà chứ không dùng hệ số suy doanh thu.
- Không kết luận trang không có nhu cầu từ việc vắng mặt trong top landing pages hoặc top 300 queries.

## Checklist cho người phụ trách tracking

1. Xác nhận đúng web stream/domain, timezone property, phạm vi subdomain và consent mode; không tự đổi cấu hình trong lượt phân tích.
2. Kiểm sự kiện page_view/session_start, page_location và nguồn dữ liệu để giải thích landing page (not set).
3. Liệt kê key events đang đánh dấu và counting method, phân biệt page view/engagement với lead/order thực; xem duplication cùng interaction.
4. Kiểm chuỗi gửi form/tư vấn/đơn hàng bằng đích test được phép và đối chiếu kết quả backend/CRM. Không lấy click nút làm giao dịch thành công.
5. Chốt KPI: phiên organic có tương tác, lead đủ điều kiện, tỷ lệ session có key event, giao dịch/revenue khi đã nối đối soát.
6. Ghi mốc thay tracking và giữ baseline trước/sau; không gộp kỳ có thay tracking như thay đổi do nội dung SEO.

Nguồn chính thức về key event: https://support.google.com/analytics/answer/13965727?hl=en — đã đọc ngày 2026-12-11. Cần xem thêm cấu hình counting method của property thực tế; nguồn hướng dẫn không chứng minh property đang cấu hình đúng.

Không có private key, hồ sơ khách hàng, nội dung chat hoặc số liệu CDP nội bộ trong tài liệu này. Dữ liệu phân tích chi tiết lưu riêng ngoài Git.
