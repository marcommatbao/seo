# BL3 — frontend quản lý fetch job (một phần)

Đã thêm panel quản lý job trong bộ chọn website của EvidenceWorkspacePanel,
đứng cạnh phân tích HTML có sẵn. Cùng website được chọn, kể cả inactive; không
kích hoạt website, không ghi shared workspace store. Key chứa workspace ID,
user ID và role: đổi danh tính sẽ unmount, abort và xóa URL thô, intent, kết quả.
Dòng mô tả cũ của bộ chọn vẫn nói về HTML; panel mới nói rõ cùng lựa chọn áp dụng
cho job. Không thay wording hoặc hành vi của luồng HTML hiện tại.

Phạm vi này **không hoàn tất toàn bộ BL3**. Không có schedule API/UI, periodic
tick, polling, worker tự khởi động, provider/AI, scan tự động, publish hoặc CMS
call. Nhãn “Định kỳ chưa khả dụng” là thông tin, không có toggle giả.

## Nguồn và phạm vi file

Đã đọc skill `/home/coder/.claude/skills/ui-ux-resource-navigator/SKILL.md`.
Brief: công cụ nội bộ cho admin, React/Next.js, tiếng Việt, dùng form/list/details
và trạng thái vận hành. Tái sử dụng `catalog.module.css` cùng token/controls
hiện có; không thêm dependency, icon, chart hoặc tài nguyên ngoài. Wording mới
được tập trung trong `fetchjob-wording.ts`, đánh dấu đề xuất chờ duyệt nghiệp vụ.
Không có CLAUDE.md trong checkout (đối chiếu thêm tài liệu backend).

Contract được đọc trực tiếp, không suy từ mock:

- `backend/app/backlink_catalog/fetch_contracts.py`: request, JobView, CaptureView.
- `fetch_router.py`, `fetch_service.py`, `fetch_worker.py`: route, phân quyền,
  idempotency, readback, outbox, cancellation và trạng thái worker.
- `safe_fetch.py`, `evidence_parser.py`, `evidence_api.py`: URL policy, parser,
  provenance, giới hạn và cờ chưa xác minh.
- `docs/BL3-EVIDENCE-JOBS.md` và `docs/BL3-SAFE-FETCH.md`.

Tám file trong slice này: `FetchJobsPanel.tsx`, `fetchjob-contracts.ts`,
`fetchjob-api.ts`, `fetchjob-helpers.ts`, `fetchjob-wording.ts`,
`EvidenceWorkspacePanel.tsx` (chỉ import/mount),
`frontend/tests/backlink-fetch-jobs.test.cjs` và tài liệu này.
Không chỉnh backend, schema, startup patch hay các tài liệu đang dirty khác.

## Hành vi và API thực tế

Prefix `/api/v1/backlink-catalog/{workspace_id}/evidence`:

| Thao tác UI | Method / suffix | Quy tắc |
| --- | --- | --- |
| Mount / làm mới / phân trang | GET `/jobs?limit=20&offset=N` | Chỉ đọc; offset 0–10000; không polling |
| Tạo | POST `/jobs` | source_url, target_url, terms_reviewed=true, idempotency_key; không role/actor |
| Đọc lại / chi tiết | GET `/jobs/{id}` | Kiểm ID/workspace; sau create kiểm thêm SHA-256 target nguyên gốc |
| Hủy | POST `/jobs/{id}/cancel`, rồi GET detail | Xác nhận riêng; best effort, không tuyên bố dừng request đã gửi |
| Thu hồi | POST `/jobs/{id}/revoke-terms`, rồi GET detail | Xác nhận riêng; giữ capture cũ |
| Sửa điều phối | POST `/jobs/dispatch-pending` | Xác nhận phạm vi website, kiểm response examined/dispatched; không coi dispatched là thành công thu thập |
| Đọc capture của job | GET `/captures/{capture_id}` | Kiểm capture ID, job ID, workspace, provenance và parser result |

API helper cũng có GET danh sách captures giới hạn 20, offset 0–10000; UI hiện
đọc capture theo job, không tự tải toàn bộ thư viện. Mọi request cùng origin,
`credentials: include`, `cache: no-store`, AbortSignal; giữ nguyên cơ chế xác
thực chung của ứng dụng. UI không gửi role do người nhập hoặc actor ID.
Backend vẫn quyết định quyền. Panel admin/superadmin vì bộ chọn workspace hiện
có cũng chỉ dành cho hai role này; API backend cho phép viewer/editor đọc nhưng
slice này chưa tạo bộ chọn website mới cho họ.

URL tối đa 2048 ký tự theo parser, key 1–100 ký tự ASCII `[A-Za-z0-9_.:-]`.
Nguồn không query/fragment/credentials, chỉ hostname và cổng HTTP(S) mặc định,
chặn dạng host rõ ràng không phù hợp safe-fetch. Đích giữ nguyên query (thứ tự,
trùng khóa, hoa/thường), không fragment/credentials hoặc khóa nhạy cảm kể cả
khóa decode. Client chỉ kiểm lexical; DNS, robots và an toàn mạng do backend
quyết định. HTML input `maxLength` dùng giới hạn UTF-16 của trình duyệt nên có
thể chặt hơn với ký tự ngoài BMP; parser đếm Unicode code point đúng 2048.

Job lưu URL đầy đủ làm metadata riêng tư, API đọc trả URL đã bỏ query/fragment
và target_digest SHA-256. UI cảnh báo trước create: request đến nguồn có thể
được ghi log; không đăng nhập, không gửi secret; affirmation của user không
phải xác minh pháp lý. Không upload file trong form network fetch.

Một `FetchIntent` đóng băng request, dùng crypto.randomUUID một lần; submit
khóa đồng bộ trước await và chỉ thực hiện một POST. Thay đổi input xóa intent
và affirmation; yêu cầu mới dùng key mới. Không random key trong lúc pending.
Sau response hợp lệ, GET readback kiểm workspace, ID, target digest. Nếu readback
lỗi, giữ accepted ID để user chủ động GET lại. Không có accepted ID thì chỉ có
thể đọc danh sách/chi tiết; **không chứng minh job thuộc lần tạo đó chỉ từ URL**,
vì JobView không trả idempotency key hay payload digest. Không tự replay POST,
kể cả 409, network error, response malformed hoặc abort. Thay đổi input sau một
lần gửi tạo ý định mới có thể tạo job trùng; UI nhắc kiểm tra job cũ trước.

Queued không phải fetch thành công. Succeeded chỉ là parser có thể diễn giải
tài liệu, kể cả trường hợp không thấy link; phải đọc capture result. HTTP 409
bao gồm active cap 3 và rolling-hour cap 10 do server quản lý. Không bịa timer
hoặc tự retry, 429 được xử lý nếu proxy/server trả về, không coi đó là status
admission hiện tại. HTTP 500 có thông báo tĩnh nhờ kiểm cấu hình/migration 009,
không khẳng định mọi 500 là thiếu schema. Không hiển thị body lỗi/exception.

Captures chỉ render text React và URL đã bỏ query/fragment, không link tự mở,
HTML injection hay raw HTML. Hiển thị transport `dns_pinned_http/v1` tách biệt
`caller_supplied_html` / `supplied_html_unverified_origin`, `live_verified=false`,
parser/match policy, HTTP/content type, các cờ completeness/login/JS/challenge,
anchor text và rel/nofollow/sponsored/ugc, truncation. `stored_at` là thời gian
lưu UTC, không thay `captured_at` null bằng thời gian giả. Không kết luận live,
index, độ mới, link mất hoặc bảo đảm SEO. Không thêm export báo cáo URL thô.

## Kiểm chứng offline

Dùng symlink node_modules đã cài; không install hoặc server. Compile helper
riêng để không dùng artifact cũ của các lượt trước:

```sh
node frontend/node_modules/typescript/bin/tsc frontend/src/components/backlink-catalog/{fetchjob-contracts,fetchjob-api,fetchjob-helpers,fetchjob-wording,evidence-contracts,evidence-api,evidence-wording,evidence-workspaces,evidence-report,brand-contracts,brand-state,brand-api,contracts,state,api,content-contracts,content-api,action-helpers,wording}.ts frontend/src/lib/apiFetch.ts --outDir /tmp/bl3-jobs-ui-tests --module commonjs --target es2022 --strict --skipLibCheck
BACKLINK_TEST_BUILD=/tmp/bl3-jobs-ui-tests node --test frontend/tests/backlink-fetch-jobs.test.cjs
BACKLINK_TEST_BUILD=/tmp/bl3-jobs-ui-tests node --test frontend/tests/backlink-evidence.test.cjs frontend/tests/backlink-evidence-workspaces.test.cjs frontend/tests/backlink-evidence-report.test.cjs frontend/tests/backlink-catalog.test.cjs frontend/tests/backlink-brand-profile.test.cjs frontend/tests/backlink-runtime.test.cjs frontend/tests/backlink-actions.test.cjs
cd frontend
./node_modules/.bin/tsc --noEmit --incremental false
./node_modules/.bin/eslint src/components/backlink-catalog/{FetchJobsPanel.tsx,EvidenceWorkspacePanel.tsx,fetchjob-contracts.ts,fetchjob-api.ts,fetchjob-helpers.ts,fetchjob-wording.ts} tests/backlink-fetch-jobs.test.cjs
```

Kết quả cuối ghi ở phần kiểm chứng bên dưới. Tests chạy code parser/API/helper
thật, chỉ mock fetch. Wiring/render safety có source assertions bổ sung, không
thay thế kiểm thử React interaction hoặc browser. Đã dùng native form, label,
fieldset/legend, nút xác nhận/quay lại bàn phím, aria-busy/status/alert và CSS
responsive có sẵn. Chưa đo contrast thực tế, thử viewport 375/768/1280, screen
reader, focus thực tế hoặc E2E browser. Chưa chạy Next production build; full
tsc và lint kiểm tra tích hợp tĩnh, không xác minh browser runtime.

## Điều kiện chạy thật và bàn giao

Cần main/operator review và apply migration 009 đúng database đã được xác nhận,
rồi có broker và Celery worker thực sự nhận queue low_priority. Không tự start
worker, không dùng GET như health check khi schema chưa sẵn sàng. Broker thiếu
có thể để job queued; dispatch repair không chứng minh worker hoạt động.
Không DB/env secret, real network provider, API thật, CMS/publish, key test,
scan automation, Git write, commit/push/deploy hoặc agent khác trong lượt này.
Main review/commit/push sau; lịch định kỳ là task backend riêng tiếp theo.

Kết quả: strict helper compile đạt; 25/25 test fetch jobs mới và 53/53 regression
frontend đạt. Scoped ESLint đạt, full frontend TypeScript đạt (exit 0),
`git diff --check` đạt. Hai test bổ sung kiểm abort sau POST và các mã 409 thực
của admission. Sau chỉnh wording cuối, helper được compile riêng lại vào
`/tmp/bl3-jobs-ui-final`, cùng 25 test đạt; full tsc/lint được kiểm tra lại.
