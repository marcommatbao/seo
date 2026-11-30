# Brand / BL2 / BL3 — đề xuất UI và nền frontend offline

## Main kiểm chứng độc lập

Worker run `da099d872f0147e788e0ad498c618f7b` kết thúc `codex_turn_failed`
sau khi lưu file, không phải completion thành công. Main đã chạy lại strict
compile các helper vào `/tmp/backlink-brand-main-tests`, hai test module
`backlink-brand-profile.test.cjs` và `backlink-catalog.test.cjs`: **20 passed,
0 failed**. Full frontend TypeScript `--noEmit --incremental false`, scoped ESLint
ba file brand và test mới, `node --check` hai script mockup: đều exit 0.
Chưa mount editor, browser QA hoặc staging E2E; kết quả này không thay thế chúng.

**[ĐỀ XUẤT — chờ duyệt]** · 2026-11-30. Chỉ frontend helpers và mockup; chưa gắn brand editor vào ứng dụng. Catalog đã được duyệt bố cục không đồng nghĩa brand form, BL2 detail hoặc wording này đã được duyệt. Không khẳng định user-ready, ổn định trên staging hoặc BL3 đã hoạt động.

## Mở mockup

Mở trực tiếp [hồ sơ brand](mockups/backlink-workflow/index.html), [nội dung/duyệt](mockups/backlink-workflow/content.html), [bằng chứng](mockups/backlink-workflow/evidence.html) bằng trình duyệt, không cần server. Tất cả trang có banner TEST ONLY và nhãn chờ duyệt; chỉ bộ nhớ trang, tải lại/đổi trang mất dữ liệu. Không dùng cookie/storage, clipboard, API, CDN hoặc mở URL gửi bài. CSP chặn connect và form submission. Catalog được liên kết để đối chiếu bố cục; mockup cũ giữ nguyên.

- Brand: nhập thông tin công khai, xem trước/sau, xác nhận lưu giả lập, nhận thông báo đọc lại giả lập. Không nhập dữ liệu riêng tư. Các ô trống là chưa cung cấp. Form này là đề xuất UX, chưa validate toàn bộ schema/backend, không phải công cụ kiểm contract; vùng và NAP đang trình bày phẳng cho rà soát.
- Nội dung: duyệt đúng revision đang hiển thị; xem bản sao giả lập; khai báo đã gửi. Sửa nội dung tăng revision và vô hiệu hóa duyệt, bản sao, claim của revision trước. Không tự gửi và không ghi clipboard. Đây là flow BL2 minh họa, chưa nối API BL2 của worker độc lập. Chưa có snapshot brand được liên kết thật giữa các trang.
- Bằng chứng: BL3 tự động **chưa khả dụng**; URL/thời điểm/độ mới chưa biết. Claim gửi/công bố không chứng minh backlink hiện diện, index hoặc ranking. Tình huống stale không giả vờ kết luận present/absent.
- Bộ chọn tình huống TEST ONLY ở từng trang: empty/loading/forbidden/error/partial/unknown/stale/collision. Unknown, stale và collision khóa bề mặt ghi; không tự retry. Không có chuyển role/workspace hoặc dữ liệu demo trong runtime.

## Brief, tham chiếu và hệ thống

Tool SEO nội bộ tiếng Việt cho người vận hành/admin rà soát brand, duyệt nội dung và phân biệt claim với evidence; dữ liệu form/text, mật độ cân bằng, theme tối như catalog hiện hữu. Tham chiếu trực tiếp: catalog mockup đã duyệt và `CatalogTab`/CSS hiện có; dùng các nguyên tắc workflow/evidence trong plan. Không tải nguồn ngoài, tài nguyên hoặc thư viện mới; không dashboard/chart.

Áp dụng [skill UI/UX Resource Navigator](/home/coder/.claude/skills/ui-ux-resource-navigator/SKILL.md): hệ thống token trước, trạng thái đủ, chữ tập trung, chưa biết không thành số 0, giao việc kèm giới hạn kiểm chứng. CSS tái dùng stylesheet catalog qua local import: canvas/surface/raised/text/muted/accent/border, system font, spacing bội số 4/8, radius 8, focus ring và reduced motion. Bổ sung grid form hai cột xuống một cột dưới 600px. Native form/button/select/dialog, Escape/focus restore trong source. Không icon/font/ảnh bên ngoài nên không phát sinh tài nguyên cần kiểm license. Chưa đo contrast, performance hoặc trợ năng bằng browser; theme sáng chưa được thiết kế/kiểm trong extension này.

Wording toàn bộ mockup tập trung trong `wording.js`; banner chờ duyệt xuất hiện trên cả ba trang. Cần BA duyệt wording, field grouping, trạng thái và flow; prompt tích hợp sau duyệt: giữ token/catalog framework, dùng quyền thật từ app, nối typed API, không mang TEST ONLY vào runtime, khóa mutation khi kết quả chưa rõ, kiểm browser trước release.

## Exact files thêm mới

- `frontend/src/components/backlink-catalog/brand-contracts.ts`: strict runtime parsers/type cho profile/NAP/write/view hiện tại; trường bắt buộc nullable, không coercion; text/codepoint/list/version/URL bounded. Không BL2 speculative schema.
- `frontend/src/components/backlink-catalog/brand-api.ts`: `apiFetch` cùng origin/auth hiện hữu, GET current, GET exact version, PUT full snapshot; AbortSignal, workspace response validation, không raw exceptions, không tự retry.
- `frontend/src/components/backlink-catalog/brand-state.ts`: real role matrix, phân biệt unloaded/error với loaded-missing, explicit expected_version, reconciliation classification, boundary disposal.
- `frontend/tests/backlink-brand-profile.test.cjs`: 10 named offline tests, fixture riêng, không seed/runtime data.
- `docs/mockups/backlink-workflow/index.html`, `content.html`, `evidence.html`: ba trang nhỏ.
- `docs/mockups/backlink-workflow/styles.css`, `wording.js`, `app.js`: local styles, wording, tương tác bộ nhớ.
- `docs/BACKLINK-WORKFLOW-UI.md`: tài liệu này.

Không sửa CatalogTab/page, backend, shared implementation logs hoặc plan. Không install/network/provider/config/secret/DB/server/deploy/commit/push; không chạy backend tests song song worker.

## Contract và tích hợp còn lại

API cố định `/api/v1/backlink-catalog/{workspace}/brand-profile`: GET current, PUT `{expected_version, profile}`, GET `/versions/{version}`. Theo brand_contracts/router/log hiện tại: viewer/editor/admin/superadmin đọc, admin/superadmin ghi; app phải lấy actual user/role và workspace qua context như CatalogTab. Backend vẫn là lớp phân quyền quyết định.

GET current 404 trả null (chưa có profile), không thành transport unavailable; GET history 404 vẫn là lỗi. Chỉ state `loaded` có current null mới sinh expected_version=0. PUT không có idempotency token: không tự retry; 409 giữ bản nháp và yêu cầu đọc lại/so sánh. PUT thành công còn phải GET exact retained version và current khớp toàn snapshot trước khi helper trả success; khác biệt, malformed response, lỗi mạng hoặc readback thất bại không được tuyên bố đã xác nhận.

Reconciliation helper chỉ nói snapshot có nội dung khớp/đã bị thay thế/cần review/hiện chưa có. Nó **không chứng minh PUT của actor này đã chạy**, không cấp phép tự retry và không phải mutation state machine đã tích hợp. Caller cần khóa thao tác ghi khi outcome unknown, đọc current và retained version expected+1, hiển thị khác biệt và để người dùng quyết định intent mới. Nếu có concurrent update, không tự ghi đè. API chưa mount nên chưa có runtime flow để thực thi chính sách khóa này.

Tích hợp phải tạo session theo workspace + user.id + role thật, dispose `BrandBoundary` khi bất kỳ identity nào đổi/unmount, bỏ draft/approval riêng, và check capture/accepts trước cập nhật state. API kiểm aborted signal trước/sau request, kể cả transport bỏ qua abort. Tạo request mới trong cùng session vẫn cần generation guard ở controller/UI sau duyệt; chưa có React editor hoặc event wiring.

## Kiểm chứng thực tế

Dùng toolchain đã cài. Chạy từ repo root:

```bash
node frontend/node_modules/typescript/bin/tsc frontend/src/components/backlink-catalog/brand-contracts.ts frontend/src/components/backlink-catalog/brand-state.ts frontend/src/components/backlink-catalog/brand-api.ts frontend/src/components/backlink-catalog/contracts.ts frontend/src/components/backlink-catalog/state.ts frontend/src/components/backlink-catalog/api.ts frontend/src/lib/apiFetch.ts --outDir /tmp/backlink-brand-tests --module commonjs --target es2022 --strict --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/backlink-brand-tests node --test frontend/tests/backlink-brand-profile.test.cjs frontend/tests/backlink-catalog.test.cjs
node --check docs/mockups/backlink-workflow/app.js
node --check docs/mockups/backlink-workflow/wording.js
node --check frontend/tests/backlink-brand-profile.test.cjs
cd frontend
node node_modules/typescript/bin/tsc --noEmit --incremental false
node node_modules/eslint/bin/eslint.js src/components/backlink-catalog/brand-contracts.ts src/components/backlink-catalog/brand-api.ts src/components/backlink-catalog/brand-state.ts tests/backlink-brand-profile.test.cjs
```

- Scoped compile PASS; brand **10/10**, catalog regression **10/10**, tổng **20 passed, 0 failed**. Brand-only run trước đó cũng 10/10. Bao gồm strict/null/bounds/URL/NAP, exact transport/readback, missing-vs-error, tenant/version mismatch, safe errors, conflict/no-retry, concurrent update, abort/delayed response, role/expected_version, reconciliation không nhận vơ actor.
- JS syntax PASS. Static local-link/wording/sink check bằng Python HTMLParser + regex: **3 trang, 24 local references**, CSS import tồn tại, static wording keys tồn tại; không fetch/XHR/WebSocket/storage/cookie/innerHTML/external URL trong script. Đây chỉ static check, không phải browser test. Checker được chạy inline, không thêm dependency.
- ESLint lần đầu: 6 lỗi `no-require-imports` trong harness `.cjs`. Đã thêm ngoại lệ duy nhất có giải thích cho CommonJS harness theo pattern catalog; chạy lại toàn bộ file mới: **PASS, 0 errors**. Không đổi lint config.
- Full TypeScript `--noEmit --incremental false`: **PASS**, exit 0.

Chưa kiểm browser/visual 375/768/1280, tương phản, keyboard/focus thực, screen reader, CSP/file-origin thực trên từng browser; mới có breakpoint/native semantics trong source. Không cài browser hoặc khởi động service. Chưa có live staging/auth/proxy/PostgreSQL/E2E, chưa kiểm BL2 backend hoặc monitor. Con số backend 225 tests do main đã chạy trước là bối cảnh, không phải lượt kiểm của deliverable này.

Còn lại trước tuyên bố UI dùng được: duyệt mockup/wording → mount editor với app identity và mutation lock → nối BL2 contract đã chốt → browser QA và canonical staging integration. BL3 tiếp tục hiển thị chưa khả dụng cho đến khi có evidence/job thật.
