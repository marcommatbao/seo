# Chẩn đoán kiểm tra index hybrid

Luồng cũ dùng raw `status=indexed` và `confidence=95` của Google Search để hiển thị INDEXED/95%. Search chỉ là tín hiệu tìm kiếm, không phải URL Inspection. UI hiện ghi “Tìm thấy trong Google Search”, đếm riêng và không hiển thị confidence như xác suất. Raw status/confidence được giữ để tương thích; confidence đã deprecated. Tỷ lệ Google tiếp tục dùng helper hiện có: chỉ GSC với PASS/FAIL/NEUTRAL hợp lệ; NEUTRAL vẫn nằm trong mẫu số.

Kết quả hybrid bổ sung `measurement_status`: `verified_google`, `search_signal`, `crawler_heuristic`, `unavailable`. `diagnostics` ghi từng lớp đã chạy và GSC skipped khi không có đường kiểm tra. GSC có `attempt_status` success/unavailable/error/skipped, `reason_code` kiểm soát, HTTP status khi nhận được, property thực sự gửi (`site_url_used`) đã bỏ query/fragment; không chứa token/header/response body/exception thô. Không lấy property cấu hình hiện tại để gán lại kết quả lịch sử.

GSC token lấy từ `app.integrations.gsc_client.load_credentials(workspace_id)`; `_connection_id_for` tồn tại trong chính module này. Loader bảo vệ account và chỉ fallback token cũ của cùng workspace, không mượn global. `can_inspect(workspace_id)=True` chỉ thể hiện có đường thử lấy token. Loader có thể trả None cho nhiều nguyên nhân, nên token thiếu/lỗi chưa đủ chứng minh missing connection hay refresh failed: trả unknown. HTTP 403/404 cũng chưa chứng minh property chưa cấp quyền; giữ status và unknown. 429 là quota; lỗi transport có kiểu rõ ràng là transport. Verdict không hợp lệ là unknown_verdict và có thể fallback Search.

Batch/single inspection vẫn chỉ dành cho platform admin. Request có workspace sẽ kiểm tra quyền workspace và dùng `gsc_property` hoặc `site_url` của chính workspace; UI truyền workspace đang chọn. Không có workspace giữ luồng admin cũ. Trang hiển thị lý do GSC và link nội bộ `/settings/google`; không mở endpoint credential mới. Không tự rescan/submit hay thay OAuth.

Chưa kiểm chứng trạng thái kết nối/property thực tế vì không truy cập session, DB hoặc Google. Patch cải thiện phân loại và chẩn đoán, không tuyên bố đã sửa quyền property. Sitemap localhost là vấn đề nguồn riêng, không thay đổi ở patch này.

Kiểm tra offline: `PYTHONPATH=backend pytest -q --confcutdir=backend/index_scan_tests backend/index_scan_tests`; frontend `node --test tests/index-data-quality.test.cjs`, `tsc --noEmit --incremental false`, scoped eslint. Test mock HTTP và credential loader, chặn DNS/socket; không import app.main.
