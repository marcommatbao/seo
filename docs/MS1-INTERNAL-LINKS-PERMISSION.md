# MS0/MS1 — quyền ghi Internal Links (backend)

## Main kiểm chứng độc lập sau khi nối lại phiên

2026-12-07: main chạy riêng bộ `tests/internal_links_permission` với
`--confcutdir=tests/internal_links_permission`: **49 passed in 12.08s**;
publication foundation/regressions trong tiến trình riêng: **52 passed in 30.40s**,
một cảnh báo Pydantic cũ. Bằng chứng JUnit `/tmp/ms1-resumed-main.xml` và
`/tmp/ms1-publishing-resumed.xml`. Không gọi CMS/provider thật hoặc chạy migration.

Ngày 2026-12-04. Baseline local HEAD: `13f89d29eb8ac4e6437224c2a5a724122d0a46ba`.
User đã duyệt MS0/MS1 và policy: **is_active AND publishing_enabled** cho ghi
nội dung public CMS, reuse publication permission, không schema mới.
Đây là evidence source/local tests; chưa commit/push/deploy/runtime verification.
Frontend MS2 và các file startup/acceptance/docs đang dirty thuộc phần việc khác.

## Manifest call graph và boundary đã kiểm

| Entry | Scope server / guard | Transport và kết quả |
|---|---|---|
| `POST /api/v1/internal-links/approve-apply/{opp_id}` | Active user → admin/superadmin + MFA session `otp` → load opportunity từ DB → `assert_workspace_access(opp.workspace_id)` (tenant/account, không nhận workspace client) → service nạp lại opportunity và đối chiếu workspace đã xác minh | `InternalLinkDiscovery.approve_and_apply`: CMS → `_apply_via_cms` → `cms_link_source.update_cms_article_content` → PATCH `/api/v1/admin/articles/{id}`; WP → POST `/wp-json/wp/v2/posts/{post_id}` |
| `POST /api/v1/internal-links/link-repair/apply/{workspace_id}` | Workspace dependency + active user + cùng admin/MFA/tenant check, fresh publication preflight trước enqueue | `start_repair` → `_run_repair_guarded` → `apply_repairs`: nạp Workspace DB, check trước login/read; mỗi bài → shared CMS PATCH helper với DB session riêng |
| `POST /api/v1/internal-links/update/{opp_id}` | Admin/MFA + entity-owned workspace tenant check | Chỉ pending/approved/rejected; approved chỉ lưu duyệt, không ghi CMS. Route và service đều từ chối tự đặt applied |
| Discover/list/scan/progress và repair scan | Giữ workspace/auth hiện hữu | Không thêm publication/admin/MFA gate vào đọc/discover; connection-test readers không đổi |

CMS helper có đúng hai caller production tìm được: discovery và repair, đã cập nhật
cả hai. Helper bắt buộc DB + workspace thật; thiếu scope hoặc destination không
khớp Workspace DB thì fail closed. Không nhận callback quyền từ request; không
truyền lambda/no-op. `publication_check` hiện hữu mở transaction ngắn mới, đọc
flags trực tiếp, tránh ORM cache; check lại ngay trước PATCH/POST sau lần đọc
nguồn cuối, sau await/rate limit/login.

Đã đối chiếu publisher helpers hiện hữu: `cms_headless_service` có guard trước
PATCH/POST và publish flip, `nextjs_publisher_service` và `news_publisher_service`
reuse check trước transport; `publisher_service`/`wp_publisher` thuộc suite 52
hiện hữu. Internal Links **không gọi các publisher này**, không tạo bài mới,
không upload media. `wp_publisher.upload_media_to_wp` có caller ở publisher và
`articles.py`, không reachable từ ba entry MS1 trên; không đổi contract helper
đó hoặc CMS draft trong patch này. Không tuyên bố inventory toàn repo đã kín.

## Write truth và giới hạn concurrency

- CMS: re-fetch đúng source slug, đối chiếu `_id` và content gốc trước PATCH;
  opportunity có CMS ID cũ khác source hiện tại thì 409. Chỉ gửi field content.
- WP: đọc `context=edit` raw; re-fetch đúng post ID và so content trước POST.
- Sau mỗi write, đọc lại đúng ID + raw content chính xác; không dùng 2xx làm
  bằng chứng applied. CMS business `success:false`/JSON không hợp lệ cũng thất bại.
- Chỉ sau readback mới commit applied/approved_at/applied_at và counter repair.
  Blocked giữ pending/approved; rollback local changes khi HTTPException,
  không commit target URL repoint trước write. Không tạo lịch sử applied giả.
- Batch xác minh **từng bài**, dừng khi write outcome chưa xác minh được;
  counter chỉ gồm bài đã đọc lại thành công, giữ kết quả trước đó khi bị hold.
- Đây là kiểm tra optimistic bằng đọc lại, **không phải provider CAS/version lock**.
  Không tìm thấy conditional write/ETag contract đã được xác minh ở connector này.
  Thay đổi nguồn đã thấy trước check sẽ bị chặn; edit giữa GET cuối và write vẫn
  có race. Không thêm framework/schema hoặc hứa atomic no-overwrite. Cần CMS/WP
  conditional revision contract + sandbox concurrency test trước khi chứng nhận
  loại bỏ hoàn toàn race này.
- Revoke commit trước fresh check chặn dispatch. Không thể thu hồi request đã
  dispatch; timeout/readback mismatch là unknown, cần reconcile đúng post/content
  trước thao tác lại. Không tự retry/rollback write bên ngoài.
- Batch vẫn dùng asyncio task + Redis progress hiện hữu, không durable qua restart;
  MS4 nằm ngoài patch. Nếu Redis lỗi, progress có thể thiếu evidence; không suy
  counter 0 là không có write. Không có bảo đảm exactly-once/concurrent batch lease.

## API / UI compatibility

- Held: HTTP **409**, `{"detail":"workspace_publication_held"}`; không nuốt thành
  `success:false` HTTP 200. Source mismatch: 409 `cms_source_changed`.
- Apply thất bại nghiệp vụ/readback: controller trả 409 `internal_link_not_applied`,
  không trả raw provider body. Success giữ shape hiện có `{success,id,status,apply_note}`.
- Repair start vẫn trả started rồi poll; revoke giữa batch không thể thay HTTP start
  đã trả. Progress `status:"blocked", success:false, error:<safe code>` và giữ counter
  trước đó; unknown write trả `status:"done", success:false, error:"cms_write_unverified"`.
  `done` nghĩa kết thúc chạy, không đồng nghĩa mọi bài thành công; xem failed/results.
- UI MS2 cần xử lý non-2xx và terminal blocked, giữ cơ hội chưa applied; không tự
  retry mutation. Không sửa frontend trong patch này.
- Audit logs route có actor ID/workspace/opportunity, HTTP outcome; repair start có
  actor/workspace. Không thêm raw HTML/token/credential vào audit. Background batch
  không có durable actor history mới; đây không phải một audit/outbox subsystem.

## File allowlist đã đổi

1. `backend/app/api/routes/internal_links.py`
2. `backend/app/services/internal_link_discovery.py`
3. `backend/app/services/cms_link_source.py`
4. `backend/app/services/cms_link_repair.py`
5. `backend/tests/internal_links_permission/conftest.py`
6. `backend/tests/internal_links_permission/test_guards.py`
7. `docs/MS1-INTERNAL-LINKS-PERMISSION.md`

Không sửa `main.py`, startup helper, acceptance, frontend, các docs khác; không git
write, install, server, service thật, configured DB, env/secrets hoặc app.main import.

## Kiểm chứng local và lệnh chạy lại

Chạy từ `backend/`, từng process riêng:

```bash
python3 -m pytest -q --confcutdir=tests/internal_links_permission tests/internal_links_permission
python3 -m pytest -q --confcutdir=tests/publication_permission tests/publication_permission/test_foundation.py tests/publication_permission/test_regressions.py
python3 -m pytest -q --confcutdir=tests/publication_permission tests/publication_permission/test_draft_contract.py
python3 -c 'import runpy; runpy.run_path("tests/internal_links_permission/conftest.py"); import pytest; raise SystemExit(pytest.main(["-q", "--confcutdir=tests/internal_links_permission", "tests/test_internal_link_urls.py", "tests/test_cms_link_repair.py", "-k", "not TestUrlFieldNormalization"]))'
```

- MS1 expanded, final rerun sau polish: **49 passed**, 8.93 giây.
- Existing publication: **52 passed**, một Pydantic config deprecation warning.
- Existing draft contract: **6 passed**, process riêng.
- Existing internal URL/repair: **59 passed, 4 deselected**, một pytest anyio
  assert-rewrite warning do bootstrap. Bỏ `TestUrlFieldNormalization` vì ba test
  import route workspace/config graph; không mở configured DB để chạy chúng.
- Lần chạy MS1 đầu: 5 failed / 36 passed vì fixture CMS thiếu platform_type và
  AST test harness bỏ default db=None. Sửa fixture/harness, không nới guard;
  41 passed rồi mở rộng lên 49. Lần URL collection đầu lỗi thiếu SessionLocal
  stand-in; thêm fail-closed stand-in, lần sau 59 passed. Không che failures cũ.

Suite MS1 dùng SQLite file trong pytest tmp_path và httpx.MockTransport, chặn socket
connect/subprocess/default HTTP client, cấm settings/default DB; không import
app.main. Test chạy actual services/guard và actual ORM với fixture credentials,
chỉ stub key decoder/login/target discovery. Handler tests compile AST của handler
và workspace guard thật + tenant helper thật, **chưa phải ASGI/auth middleware E2E**.
Có role/MFA deny, tenant A opportunity dưới B, missing scope, held/inactive, allowed
mock-only, revoke giữa read/write, source mismatch, readback/business failure/timeout,
applied state và batch counters từng bài. Không chứng minh PostgreSQL concurrency,
CMS draft capability, live provider, browser, deployment hoặc restart durability.

Bước tiếp theo: main independent review patch + staged auth/tenant/MFA integration
và provider conditional-write contract; commit/push/deploy chỉ do main trong phạm vi
riêng. Không cần/chưa thực hiện production write cho lượt MS1 này.

Scoped `git diff --check` cho bốn file code MS1: pass. Whole-tree diff check
báo whitespace ở frontend do worker khác đang sửa; giữ nguyên, không tính là
lỗi patch backend hoặc tự sửa ngoài allowlist. HEAD cuối vẫn như baseline.
