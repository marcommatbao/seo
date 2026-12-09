# Chẩn đoán GEO không có kết quả

GEO đọc credential qua `get_settings()` và ngữ cảnh xác thực hiện tại
(`backend/app/core/credentials.py`). Superadmin không có ngữ cảnh tenant nên
đọc cấu hình môi trường của platform. Tài khoản khách ưu tiên credential riêng;
chỉ tài khoản được phép fallback mới dùng môi trường platform khi thiếu khoá riêng.

Phân biệt cấu hình quản trị với nguồn dùng khi scan:
metadata `GET /api/v1/account/credentials` có `source=platform` chỉ nói tuyến
phân giải được chọn, không xác nhận biến môi trường có giá trị.
`configured=false` ở đây nói chưa có credential tenant được lưu.
Trạng thái từ settings phản ánh credential được phân giải trong ngữ cảnh gọi;
việc nhập credential cho một account không tự cấu hình môi trường platform
cho superadmin. Không in khoá hoặc dump toàn bộ môi trường khi chẩn đoán.

Với Gemini, mỗi prompt thiếu client trả `measurement_status=unavailable`,
`error_reason=provider_not_configured`; lỗi khởi tạo/gọi provider trả
`provider_request_failed`. Response không chứa exception gốc. Mention/citation
chưa biết giữ `null`, `real_call_verified=false`; các dòng này không tham gia
mẫu số visibility/GEO. `scores_available=false` nghĩa là không có observation
đủ điều kiện tính điểm, không phải đã đo và thương hiệu không xuất hiện.

AIO chỉ dùng observation từ SerpAPI/DataForSEO; không fallback sang Gemini
ước tính. Thiếu cache observation được báo unavailable riêng cho từng prompt.
Sau khi cấu hình được sửa theo quy trình vận hành, dedup cache hiện tại có thể
trả kết quả scan cũ trong tối đa 5 phút; bản sửa này không thay cache policy.
