# BL2 — nhật ký thao tác thủ công frontend

Phạm vi: frontend của checkout `/tmp/genseo-github-release-20261130`.
Đối chiếu `draft_contracts.py`, `draft_router.py`, `draft_service.py` và CLAUDE
của source workspace; không sửa source workspace, backend, schema hay migration.
Không deploy; persistent storage/backup vẫn là blocker triển khai backend.

## Hành vi

- Dùng endpoint hiện có `POST /api/v1/backlink-catalog/{workspace}/drafts/{id}/actions`.
  Body strict: version, expected_sequence, idempotency_key, action, source,
  source_url (bắt buộc có khóa, có thể null với copied/opened). Gửi/đăng cần URL
  công khai theo contract/service hiện tại. Không truyền actor/role/verification.
- Chỉ admin/superadmin writer của CatalogSession hiện tại được ghi. Chỉ hiện
  controls cho bản approved; khóa khi chưa đọc dữ liệu, stale/dependency không
  khớp, revision không current, đang xử lý hoặc chưa xác nhận kết quả trước.
  Backend vẫn quyết định quyền, sequence, approval và dependency thực tế.
- Bốn nút “Ghi nhận…” chỉ lưu lời khai. Không clipboard, mở browser, điền form,
  gửi email, AI/provider, submit hay publish. Approved không chứng minh backlink.
- Dialog dùng native modal/focus restoration hiện có, focus mặc định Hủy; hiển thị
  workspace ID, pack, revision, sequence, action, căn cứ và URL chính xác.
- Mỗi intent có body đóng băng và crypto.randomUUID một lần khi mở xác nhận.
  Không retry POST tự động. Nhận phản hồi POST hợp lệ rồi GET current và trang
  history chứa sequence, kiểm sự kiện/chi tiết/content digest trước thông báo ghi.
- Mất phản hồi, 409, sai contract hoặc lỗi GET sau POST: khóa ghi. GET đối soát
  đọc current → history phân trang → current và yêu cầu sequence/version ổn định.
  Backend event_view **không trả token/request_digest**: chỉ hiển thị ứng viên;
  kể cả khớp field/sequence vẫn không chứng minh intent đã ghi. Đọc lại danh sách
  không mở khóa này. Không cung cấp nút gửi lại hay ghi đè xung đột.
- Khóa và intent chỉ nằm trong component/session hiện tại, không có localStorage
  hay sessionStorage. Reload/unmount mất bộ nhớ này; UI không thể bảo đảm đối soát
  xuyên reload với contract hiện tại. Không suy đoán thành công sau reload.
  CatalogSession hiện có keyed theo workspace/user/role và abort khi dispose;
  không thay đổi workspace inactive/unavailable thành demo.
- Lịch sử vẫn đọc được cho viewer; action có nhãn tiếng Việt, căn cứ/URL dạng
  text inert, timestamp và actor ID. Observation chỉ chấp nhận operator_claimed /
  unverified; không nhận verified giả. Lịch sử/đối soát giới hạn tới offset 10000;
  không đọc đầy đủ thì không xác nhận hay mở khóa thao tác chưa rõ kết quả.

## UI/UX và giới hạn kiểm chứng

Áp dụng `/home/coder/.claude/skills/ui-ux-resource-navigator/SKILL.md`:
tool vận hành Next/React tiếng Việt; tái sử dụng catalog formGrid/dialog/button,
CSS/token sẵn có và native dialog. Không thêm thư viện, chart, tile, asset ngoài,
font hay dữ liệu mẫu. Trạng thái loading/error/read-only/stale/unknown outcome
được giữ hoặc bổ sung; labels gắn với input, dialog có accessible title.
Wording tập trung ở `actionWording` (wording đề xuất cho review nghiệp vụ).
Không chạy server/browser: chưa xác minh trực quan responsive 375/768/1280,
contrast, keyboard thực tế, screen reader hoặc tích hợp backend/auth live.

## Kiểm thử offline

Strict helper compiler (exit 0):

```bash
node frontend/node_modules/typescript/bin/tsc frontend/src/components/backlink-catalog/{brand-contracts,brand-state,brand-api,contracts,state,api,content-contracts,content-api,action-helpers,wording}.ts frontend/src/lib/apiFetch.ts --outDir /tmp/backlink-action-tests --module commonjs --target es2022 --strict --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/backlink-action-tests node --test frontend/tests/backlink-catalog.test.cjs frontend/tests/backlink-brand-profile.test.cjs frontend/tests/backlink-runtime.test.cjs frontend/tests/backlink-actions.test.cjs
```

32 passed, 0 failed: 24 existing tests trong ba file được nêu trên và 8 tests mới.
Tests mới thực thi parser/helper/API bằng fetch stub: toàn enum, thiếu URL,
strict unknown fields/types, approved/current/writer/dependency guard, immutable
crypto intent, fake verification, POST body/method/credentials/signal, GET readback,
network/409/malformed/mismatch/readback failure, abort và candidate không có proof.
Không chỉ kiểm regex; không gọi test API authenticated/live.

Final checks:

```bash
# cwd frontend
node node_modules/typescript/bin/tsc --noEmit --incremental false
node node_modules/eslint/bin/eslint.js src/components/backlink-catalog/{content-contracts,content-api,action-helpers,wording}.ts src/components/backlink-catalog/RuntimeWorkflow.tsx
# cwd repository
 git diff --check
```

Cả ba exit 0. Vòng kiểm đầu phát hiện truy cập ref khi render (ESLint) và thiếu
field optional ở nhánh history revision (full tsc); đã sửa, chạy lại strict helper
compiler + toàn bộ 32 tests + scoped ESLint + full tsc thành công. Không install,
server, secret/env read, git write/commit/push hay deploy.
