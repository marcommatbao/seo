# Google Settings — workspace chưa kích hoạt

Phạm vi độc lập: dùng API `include_inactive` đã triển khai từ `04fcc2b`.
Migration 008 vẫn cần cho publication permission của phần việc đang chờ; thay đổi
Google Settings này không chạy hay thay thế migration đó.

## File để main review riêng

- `frontend/src/app/settings/google/page.tsx`
- `frontend/src/lib/googleSettingsWorkspaces.ts` (mới)
- `frontend/tests/google-settings-workspaces.test.cjs` (mới)
- `docs/GOOGLE-INACTIVE-WORKSPACES.md` (mới)

Chỉ admin/superadmin gọi `/api/v1/workspaces/?include_inactive=true` tại Google
Settings. Các role khác giữ `/api/v1/workspaces/`. Shared workspace store và bộ
lọc mặc định không đổi. Backend tiếp tục quyết định quyền account/tenant/workspace.
`useAuth` cung cấp user/loading; chỉ mount phần dữ liệu khi có user. Child key
bao gồm ID và role, cleanup abort request cũ; lượt refresh mới cũng abort lượt
trước. Kiểm tra signal sau JSON ngăn response muộn cập nhật dữ liệu riêng tư.
Property requests cũng abort khi đổi kết nối/unmount. Callback toast nằm ở parent,
có ref chống phát lại khi load lại, role/identity đổi hoặc effect chạy lại.

Response workspace được kiểm tra các field cần hiển thị/binding, ID duy nhất,
boolean `is_active` nếu có, và kiểu dữ liệu các binding field. Payload thiếu/sai
báo lỗi thay vì giả thành danh sách trống. `is_active` vắng mặt được chấp nhận cho
response cũ; chỉ giá trị boolean false có nhãn “Chưa kích hoạt”.

Gán Google chỉ đọc không kích hoạt website, không cấp quyền xuất bản, không tạo
job hay tự consent. OAuth scopes và PUT binding hiện có được giữ nguyên.
Không sửa backend, schema, migration, workspace page hoặc OverviewStates.

## Kiểm chứng offline thực tế

Chạy từ `frontend/`, dùng dependency có sẵn, không cài thêm:

- `node --test tests/google-settings-workspaces.test.cjs`: 5/5 pass. Test thực thi
  helper TypeScript qua transpile trong bộ nhớ: role/query, parse tối thiểu và
  strict flag, payload lỗi, auth headers/no-store/signal, HTTP 403, abort trước
  fetch và trong lúc đọc JSON. Fetch được mock bằng fixture; không gọi mạng.
- `./node_modules/.bin/tsc --noEmit --incremental false`: pass toàn frontend.
- `./node_modules/.bin/eslint src/app/settings/google/page.tsx src/lib/googleSettingsWorkspaces.ts`:
  còn 2 lỗi `react-hooks/set-state-in-effect` ở load effect và property effect.
  Baseline trước sửa của page cũng có đúng 2 lỗi cùng rule/cùng luồng; helper
  không có lỗi. Không thêm disable hay thay config để bỏ qua lỗi.
- `git diff --check -- frontend/src/app/settings/google/page.tsx`: pass.
- Đối chiếu SHA-256 các file frontend đang dirty trước task: nguyên vẹn.

Chưa kiểm chứng browser/UI, đổi user trong runtime thực, bốn website live,
OAuth thực hoặc dữ liệu server. Không gọi network, khởi động server, chạy
migration, commit, stage, push hay deploy. Các thay đổi publication guard đang chờ
được giữ nguyên; main có thể chọn riêng bốn path trên để review/tích hợp sau.
