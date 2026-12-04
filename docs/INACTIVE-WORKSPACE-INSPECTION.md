# Preview quản trị website chưa kích hoạt

Trạng thái: đã triển khai trong working tree; chưa commit, deploy hoặc kiểm thử trình duyệt/live. Đây là một lát cắt dashboard, không mở toàn bộ utilities cho website inactive.

Khi danh sách website vận hành tải thành công và không có website active, dashboard hiển thị thêm **Xem site chưa kích hoạt** cho admin/superadmin. Panel dùng danh sách quản trị hiện có `GET /api/v1/workspaces/?include_inactive=true`, lọc inactive và yêu cầu chọn rõ website. Không tự chọn mục đầu tiên; không ghi lựa chọn này vào workspace store hoặc URL vận hành. Khi vẫn có site active, dashboard hoạt động như trước; chưa thêm đường vào preview trong nhánh này.

`GET /api/v1/workspace-inspection/{workspace_id}` được đăng ký bằng router dependency-injected với `get_db`, `get_current_active_user` và `assert_workspace_access` hiện có. Chỉ admin/superadmin; guard tenant chạy với session của request, khác tenant/mất website trả 404, ID không dương trả 422. Superadmin giữ phạm vi hiện có. Response có `Cache-Control: private, no-store`.

Snapshot chỉ chọn bốn cột `id`, `name`, `site_url`, `is_active`; không load/serialize toàn bộ ORM, không đọc credential, cache điểm SEO hoặc lịch sử bài viết. Không có article counts vì lát cắt này chỉ cung cấp metadata. `operational_state` là active/inactive; `mode=read_only`. `gsc_availability` và `ga4_availability` luôn `unknown`: endpoint không kiểm tra kết nối hay bảng cache Google, không gọi overview/provider, không tạo lịch sử và không diễn giải thiếu dữ liệu thành số 0. Kết nối CMS có sẵn không tạo lịch sử analytics.

Handler và tenant guard chỉ SELECT trong `no_autoflush`, không commit/flush, lazy populate, khởi động scan hoặc gọi services. Luồng xác thực dùng dependency chuẩn hiện có; thay đổi này không sửa hành vi của authentication/account lifecycle. `disabled_capabilities=[activate,scan,publish,edit]` mô tả **khung inspection này**, không phải policy bảo vệ mọi API khác. Các route cũ vẫn có thể cho phép ghi vào workspace inactive theo quyền hiện tại. AppShell, AI chat, global active selection và quyền publisher mặc định đang chờ publication 008 đều không đổi.

Frontend kiểm tra kiểu response và ID/state, dùng GET no-store với AbortSignal; hủy request khi đổi lựa chọn/unmount, xóa dữ liệu cũ ngay khi chọn và remount panel theo user ID/role. Không có activation/scan/write action hoặc link điều hướng trong kết quả; URL chỉ hiển thị dưới dạng text, kể cả URL không an toàn. Loading, empty, lỗi và retry có nhãn tiếng Việt tập trung trong helper. Retry xóa lựa chọn và tải lại danh sách, không tự chạy inspection.

## Kiểm chứng offline

- Backend: `cd backend && PYTHONPATH=. pytest -q offline_tests/test_workspace_inspection.py`: 11 passed. FastAPI riêng + SQLite file riêng; principal được DI, chạy nguyên thân guard auth hiện có qua AST để tránh khởi tạo services/config. Bao gồm admin/superadmin/editor/viewer/401, tenant khác, missing, ID sai và active/inactive. Chặn socket connect, commit, flush và SQL ngoài SELECT/PRAGMA; SQLite query_only bật sau fixture. Không import app.main hoặc đọc DB thật. Không phải kiểm thử JWT/account lifecycle end-to-end.
- Frontend: `cd frontend && node --test tests/workspace-inspection.test.cjs`: helper transport/parser/error/abort và kiểm tra wiring lifecycle/dashboard; chưa chạy browser E2E.
- Scoped ESLint trên dashboard page, panel và helper: pass. Full TypeScript `--noEmit --incremental false`: pass cả lượt đầu và lượt cuối sau khi chuẩn hóa lỗi transport.
- Bộ hồi quy frontend offline (backlink helpers, stability, workspace transfer, Google settings, publication và inactive visibility): 107 passed sau khi transpile helper/store vào `/tmp/inspection-regression-build`, đặt `BACKLINK_TEST_BUILD`, `WORKSPACE_TRANSFER_TEST_BUILD` và `NODE_PATH`. Lượt chạy glob ban đầu thiếu các build-path bắt buộc nên fail harness; không dùng kết quả đó để kết luận lỗi sản phẩm. Không chạy test backend-proxy vì test đó khởi động loopback server, ngoài giới hạn yêu cầu.
- `git diff --check`: pass. Không sửa baseline ngoài phạm vi.

Không đổi schema/migration, không install, khởi động server, gọi mạng/provider/live DB hoặc thao tác git ghi. Giữ nguyên các chỉnh sửa publication/workspaces/OverviewStates có sẵn.
