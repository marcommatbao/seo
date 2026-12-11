# Tiến độ thực thi masterplan

## P0 — Đang thực hiện (2026-12-11)

Phạm vi đã được giao: kiểm kê paid sinks và xác minh đo lường GA4 trước khi mở tự động hóa sâu. Tổng ngân sách app API đã chốt 1.000.000 VNĐ/tháng cho hai website, hosting riêng. Cơ cấu chia nhóm/site vẫn đề xuất, không tự áp dụng.

### Lát cắt P0a: audit chi phí

- Kiểm tra các đường viết brief/bài, ảnh, GEO, search/grounding và BigQuery, gồm retry/fallback/background.
- Đối chiếu với ledger pilot hiện có, chỉ rõ sink chưa được bảo vệ.
- Tạo inventory và mini-spec nối budget trước triển khai guard thật.
- Không cấu hình cap USD mặc định của pilot thành ngân sách app; không tuyên bố hard cap đã hoạt động.

### Lát cắt P0b: chẩn đoán GA4 chỉ đọc

- Thêm chẩn đoán sự kiện có giới hạn theo workspace, dùng kết nối OAuth hiện có.
- Không thu event parameters, thông tin cá nhân hoặc từng người dùng.
- Giữ định nghĩa business conversion chưa xác minh cho đến khi đối soát nghiệp vụ.
- Không đổi key events, tag, consent, attribution hoặc dữ liệu Google.

### Gate trước khi đóng P0

1. Audit có danh sách callsite và phạm vi chưa phủ, kiểm tra phát hiện callsite mới có giới hạn được ghi rõ.
2. Diagnostics được test auth, ngày, scope, response rỗng/lỗi và null; main thử đọc thực tế hai site sau deploy.
3. Rate card/FX/fees và nguồn usage có bằng chứng; thiết kế reserve/reconcile tổng hai site chưa nhầm với ledger pilot.
4. Hard-cap implementation và race PostgreSQL chỉ báo đạt khi đã thực sự chạy; không lấy unit/mock thay operational acceptance.

Hiện chưa tăng ngân sách, chưa bật automation/publish/worker hay thực hiện API AI trả phí trong lượt P0 này. Đây là tiến độ, không phải completion artifact.
