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

## Kết quả P0a/P0b — 2026-12-11

- P0a inventory + static drift checker đã hoàn thành; 246 candidate callsites được phân loại trong manifest. Đây không phải số request hoặc bằng chứng hard-cap. Audit command exit0; main 15 inventory/ledger tests pass (1 HTTP deselected).
- P0b diagnostics đã triển khai revision3c75e69, backend jobcmxifr01w0zz30i5f3mtqd8i0 succeeded. Main kiểm độc lập23tests P0 (dependency GA4 cài trong /tmp test-only), thử đọc thực hai property cùng kỳ2026-11-11..12-08 thành công.
- Net: observed key-event counts có ở first_visit/page_view; không dùng làm đơn hàng hoặc lead đủ điều kiện. In: có observed purchase/generate_lead, vẫn chưa đối soát giao dịch. Không suy countingMethod hoặc cấu hình marked-key-event từ DataAPI đếm. Số liệu chi tiết lưu private ngoàiGit, không đưa vào bài.
- Chưa thay tracking/key-events/consent hoặc IAM, chưa bật worker/publish/paidautomation. Metadata AdminAPI/countingmethod và businessdefinitions còn cần xác minh.
- Slice tiếp: atomic budget admission tổng1triệuVND/tháng hai site theo MINI-SPEC-GENSEO-P0-BUDGET.md, mặc định chưaactivate và thiếu rate/FX thì blocked trướcdispatch. Không đóng toàn bộP0 khi chưa triển khai đủcoverage và test concurrencyPostgreSQL.

Hiện chưa tăng ngân sách, chưa bật automation/publish/worker hay thực hiện API AI trả phí trong lượt P0 này. P0 tổng thể vẫn đang thực hiện.
