# Frontend stability — 04/12/2026

## Main kiểm chứng độc lập

Worker run `25c8ae4ce32a42cba3980c58cf9045c0` kết thúc `codex_turn_failed`
sau khi lưu code/test, không phải completion thành công. Main đã compile lại
vào `/tmp/frontend-stability-main-tests` và chạy 11 module test bên dưới:
**77 passed, 0 failed, 0 skipped**. Full TypeScript `--noEmit --incremental false`
và `git diff --check` đều exit 0. Main đã đọc helper chống stale dashboard.
Không chạy browser/API live, build, commit/push hoặc deploy trong lượt kiểm này.

Đã sửa bốn lỗi source-review trong working tree đang có thay đổi. Phạm vi: sáu file source frontend, tài liệu này và một file regression test mới. Giữ nguyên các thay đổi publication/backend/migration, UI publication và tài liệu có sẵn. Không commit/push/deploy, network, DB, đọc secrets/env, install, server hoặc agent. Không có CLAUDE.md trong repository khi tìm bằng `rg --files -g '*CLAUDE*'`; đã đọc các source thực tế liên quan.

## Hành vi sau sửa

- `workspaceStore.ts`: khi tải danh sách thành công, chọn lại ID còn trong danh sách hoặc website đầu tiên theo hành vi hiện có. Danh sách rỗng xóa ID/name/domain và reset trạng thái. Khi tải lỗi, vẫn giữ danh sách xác nhận trước đó theo cơ chế retry hiện có.
- `link-building/page.tsx`: bỏ bản sao danh sách/ID local, dùng danh sách active của store; chỉ ID có membership khi store đã loaded được truyền vào các tab thao tác và modal lịch quét. Key theo ID để remount các tab khi đổi website. Callback refresh từ website cũ không được bắt đầu lại request. Catalog/evidence vẫn có thể mở khi không có website active; bộ chọn inactive độc lập và không ghi vào store.
- `linkBuildingStability.ts` và page: mỗi dashboard request xóa dữ liệu trước đó, abort request cũ và kiểm generation kể cả transport bỏ qua abort. State gắn ID, render chỉ đọc state đúng ID hiện tại; lỗi có thông báo cố định và nút thử lại. Không hiển thị KPI A khi đang chọn B hoặc B tải lỗi.
- `evidence-workspaces.ts`: URL metadata phải qua lexical HTTP(S) validation có sẵn trước khi dùng `displayUrl`. Domain thiếu scheme như `example.com`, URL trống, scheme không hợp lệ hoặc credentials được báo malformed; không crash render và không tự sửa URL.
- `apiFetch.ts`: thêm `kind` optional (`network`, `decode`, `http`) vào nhánh lỗi, giữ `ok/data/error/status`. HTTP thành công nhưng JSON hỏng trả decode với status gốc; lỗi transport trả thông báo cố định, không phản chiếu exception. HTTP lỗi vẫn giữ status và thông báo detail/message có cấu trúc như trước; body không phải JSON không được phản chiếu. Hai consumer evidence ánh xạ decode sang malformed, không lộ nội dung phản hồi/exception trong thông báo evidence.

## Kiểm chứng thực tế

Chạy từ `frontend`, dùng dependencies đã có:

```bash
./node_modules/.bin/tsc src/components/backlink-catalog/{evidence-contracts,evidence-api,evidence-wording,evidence-workspaces,evidence-report,brand-contracts,brand-state,brand-api,contracts,state,api,content-contracts,content-api,action-helpers,wording}.ts src/lib/{apiFetch,linkBuildingStability}.ts src/store/workspaceStore.ts --outDir /tmp/frontend-stability-tests --module commonjs --target es2022 --strict --skipLibCheck
NODE_PATH="$PWD/node_modules" BACKLINK_TEST_BUILD=/tmp/frontend-stability-tests node --test tests/frontend-stability.test.cjs tests/backlink-evidence.test.cjs tests/backlink-evidence-workspaces.test.cjs tests/backlink-evidence-report.test.cjs tests/backlink-catalog.test.cjs tests/backlink-brand-profile.test.cjs tests/backlink-runtime.test.cjs tests/backlink-actions.test.cjs tests/google-settings-workspaces.test.cjs tests/workspace-publishing.test.cjs tests/workspace-inactive-visibility.test.cjs
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/app/link-building/page.tsx src/lib/apiFetch.ts src/lib/linkBuildingStability.ts src/store/workspaceStore.ts src/components/backlink-catalog/evidence-api.ts src/components/backlink-catalog/evidence-workspaces.ts tests/frontend-stability.test.cjs
```

- Strict scoped compile: đạt. Lần gọi ban đầu từ root thiếu Node type resolution; chạy lại từ frontend như trên đạt, không cài gì.
- Test: **77/77 đạt**, không skip: 53 evidence/catalog/brand/runtime/actions/report hiện có, 5 Google, 10 workspace publishing/inactive và 9 regression mới.
- Regression mới thực thi store thật với HTTP mock để kiểm danh sách rỗng xóa active metadata; membership; B thất bại không giữ A và response A muộn bị loại kể cả bỏ qua abort; hủy request khi unmount; URL malformed; HTTP 200 JSON hỏng phân loại decode; cả hai consumer evidence map malformed; HTTP status/structured message vẫn đúng và network exception được che. Source assertions bổ sung kiểm page wiring ID tag, cleanup, keyed tabs, error UI và catalog độc lập.
- Full frontend TypeScript: đạt, exit 0.
- Lint changed source: còn baseline tại page (10 errors/12 warnings) và apiFetch (1 error `any`). Các helper/store/evidence sửa trong lượt này đạt lint. Đối chiếu HEAD bằng ESLint stdin cùng filename/cwd: page vốn 12 errors/13 warnings; apiFetch vốn 1 error. Không thêm blanket disable; test harness chỉ dùng disable cục bộ cho CommonJS imports như các test hiện có.
- `git diff --check`: đạt.

## Giới hạn

Đây là test offline với mock fetch và assertions source; chưa chạy browser/E2E hoặc API thật theo giới hạn yêu cầu. URL metadata lỗi làm cả danh sách evidence báo malformed có kiểm soát. Danh sách active chỉ được xác nhận lại khi cơ chế loadWorkspaces hiện có chạy; không thêm polling, tự activation hoặc thay đổi backend. Các baseline lint ngoài phạm vi vẫn còn. Full build/server/deploy không chạy.
