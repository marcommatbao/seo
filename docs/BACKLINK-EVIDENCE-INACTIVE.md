# Phân tích HTML cho website chưa kích hoạt

## Kiểm chứng độc lập của main

Worker run `6d56c9cc362442c2866f74dc27ce6996` kết thúc `codex_turn_failed`
sau khi lưu file; không coi là completion thành công. Main đã chạy lại strict
helper compiler, sáu module test bằng build `/tmp/bl-inactive-main-tests`:
**47 passed, 0 failed**. Full frontend TypeScript, scoped ESLint theo danh sách
bên dưới và `git diff --check` đều exit 0. Chưa kiểm browser/authenticated API,
chưa commit/push/deploy trong lượt này.

Phạm vi roadmap: hoàn tất phần UI local cho phân tích supplied HTML trên site inactive; phase tổng thể vẫn partial. Không xác minh live, không activation, không publish/job, không lưu kết quả.

## Cách dùng

Đăng nhập admin/superadmin → Link Building → Catalog cơ hội → Chọn website để phân tích HTML. Bộ chọn riêng hiển thị tên, URL đã bỏ query/fragment và trạng thái hoạt động. Luôn chọn rõ một website, kể cả khi chỉ có một hàng; không tự chọn theo global workspace. Điền metadata, chọn HTML UTF-8 và đồng ý gửi để phân tích. Đổi website sẽ xóa metadata, HTML, kết quả và consent qua keyed remount.

CatalogSession giữ bộ chọn active hiện có và khóa ws/user/role; form evidence cũ đã chuyển ra ngoài session, chỉ còn một form. Không đưa inactive vào global store, không thay đổi brand/draft/idempotency. Khi không có active workspace, trang cha không dùng workspace mặc định 1 và không mount các tab vận hành hay bật cấu hình quét; tab Catalog vẫn truy cập được để chọn site cho evidence. Sidebar/AppShell không có early return vì thiếu active workspace.

## Quyền và ranh giới

Chỉ admin/superadmin gọi GET `/api/v1/workspaces/?include_inactive=true` với credentials include, no-store và AbortSignal. Danh sách phải có ID nguyên dương duy nhất, name/site_url là chuỗi và is_active là boolean bắt buộc; thiếu is_active bị từ chối, không suy đoán false. Không có ID nhập tay hoặc fallback. Viewer/editor chỉ thấy thông báo read-only và không tải danh sách inactive hay thấy form gửi.

Danh sách riêng không phải lớp phân quyền: backend hiện có `workspace.list_workspaces` giới hạn include_inactive cho admin/superadmin và lọc account. `main.py` gắn catalog với `assert_workspace_access`; `backlink_catalog/router.py` chạy access trước writer; evidence endpoint dùng writer đó. Guard kiểm tenant/account/role và không yêu cầu Workspace.is_active; `core/tenant.py` tìm owner bằng workspace ID, không lọc active. Không sửa guard/backend.

Khóa user/role ở panel ngoài, khóa workspace/user/role ở form trong; generation và AbortController chặn danh sách/file/API cũ, kể cả transport trả sau abort. Empty list khác lỗi tải; lỗi dùng wording cố định, không phản chiếu body máy chủ. URL hiển thị qua displayUrl, nội dung render text React, không tạo link/HTML executable. Wording tập trung tại evidence-wording.ts để business review. Dùng CSS/native form hiện có, không thêm dependency/chart.

## Kiểm chứng local

Toolchain đã cài qua symlink frontend/node_modules, không install hoặc server/network/DB.

```bash
node frontend/node_modules/typescript/bin/tsc frontend/src/components/backlink-catalog/{evidence-contracts,evidence-api,evidence-wording,evidence-workspaces,brand-contracts,brand-state,brand-api,contracts,state,api,content-contracts,content-api,action-helpers,wording}.ts frontend/src/lib/apiFetch.ts --outDir /tmp/bl-inactive-tests --module commonjs --target es2022 --strict --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/bl-inactive-tests node --test frontend/tests/backlink-evidence.test.cjs frontend/tests/backlink-evidence-workspaces.test.cjs frontend/tests/backlink-catalog.test.cjs frontend/tests/backlink-brand-profile.test.cjs frontend/tests/backlink-runtime.test.cjs frontend/tests/backlink-actions.test.cjs
cd frontend
node node_modules/typescript/bin/tsc --noEmit --incremental false
node node_modules/eslint/bin/eslint.js src/components/backlink-catalog/{CatalogTab,EvidencePanel,EvidenceWorkspacePanel}.tsx src/components/backlink-catalog/{evidence-api,evidence-workspaces,evidence-wording}.ts tests/backlink-evidence-workspaces.test.cjs
```

Strict helper compilation pass; 47/47 tests pass (9 evidence + 32 catalog/brand/runtime/actions + 6 workspace tests). Tests thực thi role gate, query/credentials/cache/signal, strict shape, selection mapping, delayed abort, generation; source assertions bổ sung kiểm wiring key/single form/store isolation. Full frontend tsc pass, scoped lint pass, diff whitespace check pass. Parent link-building lint có baseline 12 errors/13 warnings; đối chiếu HEAD bằng ESLint stdin cùng filename cho đúng cùng số lỗi, không blanket disable hay sửa ngoài phạm vi.

Chưa kiểm browser, keyboard/mobile/contrast/screen reader hoặc API live; không khẳng định site đã được kích hoạt hay feature đã triển khai. Fetch trong test được mock. Giữ nguyên pending publication/migration008/workspaces/Overview; không commit/push/deploy.
