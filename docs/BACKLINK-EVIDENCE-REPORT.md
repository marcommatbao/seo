# Báo cáo JSON từ HTML được cung cấp

Main đã kiểm chứng độc lập: compile helper vào `/tmp/bl-report-main-tests`, chạy
bảy module frontend nêu bên dưới: **53 passed, 0 failed**. Full TypeScript,
scoped ESLint và `git diff --check` đều exit 0. Kết quả này là test offline,
không chứng minh browser tải file hoặc API có đăng nhập đã được kiểm thử.
Không commit/push/deploy trong lượt kiểm chứng của main.

Phạm vi cục bộ: EvidencePanel cung cấp nút **Tải báo cáo JSON** sau phản hồi phân tích đã qua `parseEvidence`, có trạng thái `present_in_supplied_document` hoặc `absent_in_complete_static_document`. Không xuất khi chưa có kết quả, đang xử lý, lỗi, unknown hoặc unverifiable. Đổi input, hủy, đổi workspace hoặc quyền làm mất kết quả đủ điều kiện. Không thêm API, lưu DB, storage trình duyệt, provider hoặc tác vụ nền.

Giao diện dùng lại CSS của EvidencePanel và wording tiếng Việt tập trung. Nút có nhãn chữ và ghi chú quyền riêng tư. Nội dung anchor chỉ là chuỗi JSON, không render HTML.

## Contract v1

`schema`: `genseo-supplied-html-evidence/v1`. Envelope chỉ có `schema`, `scope`, `result`, `exported_at`; scope chỉ có ID workspace thực tế đang phân tích và `metadata_privacy: user_private_business_metadata`. Không thêm tên workspace, email, user ID hoặc định danh tự tạo.

`result` là bản sao tách biệt, đóng băng đệ quy, đã kiểm tra strict contract hiện hành. Giữ nguyên source, parser/match policy, verification_scope, `live_verified: false`, freshness/index unknown, limitations và `content_sha256` của HTML do parser trả về. Không chứa HTML gốc, tên tệp tải lên, request headers hoặc URL request nguyên bản. Response contract bắt buộc URL nguồn/cuối/đích và href không có query/fragment; dữ liệu không hợp lệ bị từ chối, không âm thầm bỏ trường.

`captured_at` giữ nguyên khai báo ban đầu, kể cả null; không dùng ngày xuất để bù ngày thu thập. `exported_at` là thời gian người dùng bấm tải ở trình duyệt, không được xác thực và không chứng minh độ mới của HTML.

Serialization sắp xếp khóa object theo thứ tự UTF-16, giữ thứ tự array và chuỗi Unicode, không thêm whitespace. `canonicalReportSnapshot` bỏ riêng exported_at để tạo nội dung ổn định; không phải công cụ so sánh báo cáo. Không tạo chữ ký hoặc digest mới. `content_sha256` chỉ là digest nội dung HTML được cung cấp, không chứng minh nguồn gốc, tính toàn vẹn báo cáo hay trạng thái trang live. Parser báo cáo chỉ nhận strict schema và tối đa 2 MiB UTF-8; lỗi luôn dùng mã cố định, UI không phản chiếu chi tiết lỗi.

## Quyền riêng tư và giới hạn

Tải tên cố định `evidence-report.json` bằng JSON Blob/object URL, gỡ link sau click và thu hồi URL sau 1 giây. Không upload báo cáo, không iframe, không storage và không có yêu cầu mạng mới khi xuất. Phân tích HTML hiện hữu vẫn dùng API của ứng dụng.

ID workspace, path URL, thời gian và anchor có thể chứa thông tin kinh doanh riêng tư. Không cam kết DLP: anchor và path không bị xóa hoặc thay thế tự động. Người dùng cần xem lại tệp trước khi chia sẻ. Query/fragment không được xuất; token nằm trong path hoặc anchor vẫn có thể tồn tại.

Chưa triển khai import/so sánh hai tệp. URL hiển thị đã bỏ query không đủ xác nhận cùng tài nguyên chính xác; report không có hash định danh target từ URL request gốc. Cùng workspace, policy, URL hiển thị hoặc content digest không tự chứng minh khả năng so sánh. Không suy ra link mất, live verification, index hay trusted capture từ báo cáo.

Kiểm chứng bằng test helper offline, TypeScript và lint có phạm vi. Chưa kiểm giao diện trong trình duyệt, bàn phím, screen reader hoặc responsive thực tế; không tuyên bố đã chạy browser E2E.

## Kết quả kiểm tra local

- Compile helper: `node frontend/node_modules/typescript/bin/tsc frontend/src/components/backlink-catalog/{evidence-contracts,evidence-api,evidence-wording,evidence-workspaces,evidence-report,brand-contracts,brand-state,brand-api,contracts,state,api,content-contracts,content-api,action-helpers,wording}.ts frontend/src/lib/apiFetch.ts --outDir /tmp/bl-report-tests --module commonjs --target es2022 --strict --skipLibCheck` — đạt.
- `BACKLINK_TEST_BUILD=/tmp/bl-report-tests node --test frontend/tests/backlink-evidence.test.cjs frontend/tests/backlink-evidence-workspaces.test.cjs frontend/tests/backlink-evidence-report.test.cjs frontend/tests/backlink-catalog.test.cjs frontend/tests/backlink-brand-profile.test.cjs frontend/tests/backlink-runtime.test.cjs frontend/tests/backlink-actions.test.cjs` — 53 đạt, 0 lỗi (9 evidence, 6 selector, 6 report, 32 regression).
- Trong `frontend`: `./node_modules/.bin/tsc --noEmit --incremental false` — đạt toàn frontend.
- Trong `frontend`: `./node_modules/.bin/eslint src/components/backlink-catalog/EvidencePanel.tsx src/components/backlink-catalog/evidence-report.ts src/components/backlink-catalog/evidence-wording.ts tests/backlink-evidence-report.test.cjs` — đạt.
- `git diff --check` — đạt. Không commit/push, cài dependency, bật server hay truy cập mạng.
