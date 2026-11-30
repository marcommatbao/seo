# Backlink catalog — frontend runtime

Ngày 2026-11-30. Scope từ main: layout `docs/mockups/backlink-catalog/` đã được user duyệt; nối frontend vào backend catalog đã bàn giao. Chỉ frontend và log này. Không sửa backend/Index, plan, mockup hoặc dirty files khác. Không gọi API/DB/network thực, đọc secrets/env, cài dependency/browser, khởi động server, migration/deploy, commit/push. Không seed inventory hoặc thêm scenario/role switcher vào runtime.

## Triển khai

Nguồn: CLAUDE.md, BACKLINK-UI-MOCKUP.md, mockup HTML/wording, BACKLINK-PERSISTENCE-LOG.md, router/contracts/service/models thực, schema validator, page Link Building, auth hook/fetch patch, apiFetch và workspace store. Skill mb-frontend được áp dụng trong vai implementation worker, không redelegate.

Layout giữ cấu trúc đã duyệt: list/filter/detail, nhập → kiểm trước → chọn từng dòng → xác nhận → apply/readback → rollback/readback, bảng cuộn và native modal. Runtime sửa scope thành **catalog riêng của workspace**; mô tả public/demo trong mockup không được mang sang runtime. Không tạo chart/KPI hay giả lập nguồn. Tab mới giữ nguyên các module Link Building cũ.

File:

- `frontend/src/components/backlink-catalog/contracts.ts`: TS contracts và runtime response parsers, strict object keys/types/enums/null, URL scheme, report counts/order, trạng thái/revision persisted.
- `api.ts`: `/api/v1/backlink-catalog/{workspace_id}` same-origin qua helper `src/lib/apiFetch.ts`; GET entries/detail/batch, POST previews/apply/rollback, JSON content type, credentials include, no-store và AbortSignal. Entries lấy limit=500/offset=0 khớp cap catalog backend. Mã lỗi hiển thị tĩnh; bỏ error text không tin cậy từ helper.
- `state.ts`: import UTF-8 với byte cap 2 MiB trước decode, cap serialized request, 1–500 object trong **object chính xác `{ "rows": [...] }`**, lexical depth/array/duplicate-key checks, không NaN/Infinity/overflow coercion; admission guard; cryptorandom idempotency request; generation guard.
- `CatalogTab.tsx`, `catalog.module.css`, `wording.ts`: auth/workspace loading, read-only/write roles, list/search/review filters, GET detail/provenance, file/preview/selection/confirmation, readback/reconcile và rollback. Wording tập trung; unknown giữ riêng với 0/false. Styles theo token/màu module/mockup, responsive control wrap/bảng min-width 660, dialog giới hạn viewport.
- `frontend/src/app/link-building/page.tsx`: import + tab catalog, aria-pressed cho navigation hiện hữu; không thay module cũ.
- `frontend/tests/backlink-catalog.test.cjs`: unit tests offline dùng fixtures `unit.invalid` riêng trong tests, không được import bởi runtime.

## Hợp đồng và an toàn luồng

Reader: viewer/editor/admin/superadmin. Writer: admin/superadmin. Không client role switch; lấy `useAuth` hiện có và workspace list từ store; server là nguồn quyết định quyền. Chờ auth/workspace load, không dùng workspace mặc định chưa được đối chiếu. Session được keyed theo workspace + user ID + role: remount xóa file/rows/selection/preview/confirmation/token/detail/batch và hủy request/FileReader. Trong session, content thay đổi hủy request cũ, invalidates generation và xóa toàn draft. AbortController + generation kiểm tra trước mọi update async, kể cả FileReader completion. Không thêm cookie/sessionStorage/localStorage; cơ chế auth/store hiện hữu của app vẫn giữ nguyên.

Transport hiện hữu thực tế là `apiFetch` → global patched fetch (AppShell) bổ sung Bearer. Không có CSRF/refresh interceptor riêng được tìm thấy trong source hiện tại; module không tự tạo auth token hoặc cơ chế refresh mới. Dùng relative `/api/` để giữ proxy cùng origin, credentials include và transport sẵn có. Main cần kiểm chứng full-app auth trên staging; unit tests chỉ mock fetch, không chứng minh JWT/CSRF/session thật.

Preview gửi đúng `{rows}`; không gửi actor/role. Apply gửi duy nhất expected_revision, fingerprint, cryptorandom idempotency_token và selected_rows 1-based. Chỉ ready được tick, phải chọn rõ từng dòng. Invalid/duplicate/unvalidated/null input hoặc report errors chặn **toàn batch**, không partial apply. Unreviewed/excluded vẫn hiển thị riêng. Ready là metadata checklist, không phải quyền submit. Confirmation nêu workspace tên/ID, batch, actual selected count/skipped count, yêu cầu nhập workspace ID/count.

Token được tạo cho intent apply và giữ nguyên request khi mở lại xác nhận/retry sau GET đối soát. Đổi preview/selection/content/identity tạo intent mới. Không tự retry write. Unknown mutation outcome khóa đổi draft/chọn/apply; phải GET batch và entries trước. 409 khóa preview cũ, bắt kiểm trước lại. Hết hạn so với Unix seconds ×1000; không gửi stale request mới. Thành công chỉ khi GET batch.status/applied_revision hoặc rolled_back_revision đúng trạng thái và GET entries refresh đã hoàn tất, revision không lùi. Không suy từ report.persistence_applied (luôn false).

Rollback trước hết GET batch và entries lấy revision **hiện tại**, dialog nêu batch selected count + workspace và tác động xóa metadata batch; POST chỉ expected_revision, sau đó GET batch + entries lại. Backend quyết định modified/reference/concurrency conflict; UI không hứa rollback luôn khả dụng. Batch vẫn lưu trên server khi xóa draft cục bộ; không giả vờ xóa batch hoặc undo server bằng reset UI.

React render escaped text, không HTML injection, không đưa raw API exception vào thông báo. Detail hiển thị provenance/evidence đầy đủ (summary + raw metadata dạng text), URL HTTP(S) đã validate với noopener/noreferrer, không tự fetch nguồn ngoài. Native dialog có showModal/focus trap/Escape và restore focus; aria-live, label, focus-visible, scroll region trong code. Chưa kiểm bằng browser/reader.

## Kiểm chứng offline

Không chạy build/server/browser/network. Dùng toolchain đã cài trong frontend, không install.

```bash
cd frontend
./node_modules/.bin/tsc src/components/backlink-catalog/contracts.ts src/components/backlink-catalog/state.ts src/components/backlink-catalog/api.ts src/lib/apiFetch.ts --outDir /tmp/backlink-frontend-tests --module commonjs --target es2022 --strict --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/backlink-frontend-tests node --test tests/backlink-catalog.test.cjs
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/components/backlink-catalog
./node_modules/.bin/eslint src/app/link-building/page.tsx
```

Tests: **10 passed, 0 failed**. Bao gồm valid/invalid contracts, null/unknown và Unix expiry, persisted status, admission, cryptorandom stable intent, delayed generation invalidation, malicious/oversize/duplicate/deep import, exact transport methods/path/body/headers/signal, tenant response mismatch, safe errors và abort. Đây là test executable modules offline, không live API/E2E hay browser component test. Kết quả final TypeScript/lint bên dưới.

Page lint baseline đo bằng `git show HEAD:frontend/src/app/link-building/page.tsx` vào `/tmp/backlink-page-baseline.tsx`, rồi eslint stdin với original filename. Baseline **12 errors + 14 warnings** (any, unused imports/state, existing hooks). Không sửa baseline ngoài scope.

## needs_main_action

1. Review frontend diff và contract, xác nhận canonical staging/schema/auth/proxy; main tự migration/deploy trong phạm vi được giao.
2. Chạy full-app E2E trên canonical staging sau migration: viewer/editor read-only, admin/superadmin write, forbidden/cross-workspace/actor, actual licensed input preview/selection/apply/readback/rollback, idempotent retry và conflict/expiry/reference paths. Không dùng unit fixtures làm nguồn thật.
3. Browser QA 375/768/1280: bảng/modal, tab keyboard, focus/Escape/restore, screen reader/live, lỗi/empty/loading; race workspace/user/role/content trong FileReader/request; network unknown apply/rollback rồi GET reconcile, same intent retry. Browser trước đó không có Chromium; không cài/chạy trong scope này.
4. PostgreSQL concurrency, auth/CSRF/refresh (nếu deployment có), same-origin proxy validation và staging regression do main thực hiện. Không tuyên bố frontend đang live hoặc migration/E2E đã xong.

## Main verification và đích staging — 2026-11-30

Native worker run `4f6a1571fb7b48b885da5100fa907d7d` kết thúc timeout, không phải
completion thành công. Các file trên đã được lưu trước timeout. Main giữ lại chúng,
kiểm diff tab integration và chạy độc lập:

- `node node_modules/typescript/bin/tsc --noEmit --incremental false`: exit 0.
- `node node_modules/eslint/bin/eslint.js src/components/backlink-catalog`: exit 0.
- Compile contracts/state/api/apiFetch với strict TypeScript vào `/tmp/backlink-frontend-main-tests`: exit 0.
- `BACKLINK_TEST_BUILD=/tmp/backlink-frontend-main-tests node --test tests/backlink-catalog.test.cjs`: **10 passed, 0 failed**.

User đã duyệt bố cục và xác nhận Coolify app `g13chc5h9xvgmmnlg9r8axc4`
(`seo.mk.dev.matbao.ai`, repo `mat-bao-ai/seo`, deployed branch `main`) là beta chuẩn.
Coolify metadata đặt app trong `team-manager`, environment id 9 tên `production`;
nhãn này không tự chứng minh app production hoặc DB staging đã tách. Quyền user giao
là migration/E2E trên beta, không mở rộng ghi lên production.

Main chưa xác minh actual DB/volume: Docker workspace là `trieunt-c`, không có
container; Coolify server metadata dùng `host.docker.internal` không phân giải trong
workspace; chưa có SSH alias tới host đó. `mb-deploy status` đọc được app nhưng
latest deployment API trả 404. Vibe Host tìm `seo` trả 0 dự án. Tool AI Factory
list_production_apps có schema yêu cầu các filter nhưng server từ chối chuỗi rỗng,
nên chưa tra được owner/backup bằng tool này; không suy rằng sổ không có dữ liệu.

Migration 005 chưa chạy; chưa build/deploy code đang dirty lên beta, chưa full-app
browser/E2E. Cần đường truy cập vận hành được cấp tới host/stack hiện hữu để kiểm
DB/schema/volume và backup trước migration; không tạo stack thay thế hoặc lấy SSH key
Coolify. Chưa có chứng cứ PostgreSQL concurrency, real JWT/API key hay browser QA.
