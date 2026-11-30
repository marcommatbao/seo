# Catalog persistence/API — bounded backend slice

Ngày: 2026-11-30. Chỉ backend theo scope được giao; không hoàn thành toàn BL0/BL1.
Không sửa frontend, shared logs, catalog validator/schema cũ, Index/AIO hoặc dirty files
khác. UI mockup do worker khác chuẩn bị, chưa tích hợp HTTP. Không seed inventory,
Launchpad import, AI/provider/network calls, config/secret/application DB reads,
install, server, migration thật, commit/push hoặc deploy.

## Source audit và thiết kế

Đã đọc CLAUDE.md, PLAN-BACKLINK-OPPORTUNITIES.md, BACKLINK-IMPLEMENTATION-LOG.md,
validator/schema/tests catalog; models/database.py, models/auth.py,
middleware/auth_middleware.py, routes/backlink.py, package initializers,
standalone migration 002/003, và section startup metadata/route registration main.py.
Chỉ đọc source, không import app.main/database/auth trong tests.

- DB hiện có synchronous SQLAlchemy Session; canonical get_db không tự commit.
- Auth có admin/superadmin/editor/viewer; guard hiện tại cho admin/superadmin mọi
  workspace, editor/viewer có danh sách rỗng cũng được mọi workspace. Catalog giữ
  nguyên convention này, không sửa generic auth/policy. Workspace isolation là
  partition record theo workspace, không phải thu hẹp quyền admin sẵn có.
- Production wiring nhận get_current_user_or_api_key và assert_workspace_access
  thực từ app. Key bị dependency sẵn có cap thành viewer; write bị router từ chối.
  Principal role/ID lấy từ server, không nhận từ body. Auth key có thể ghi
  last_used_at bằng cơ chế sẵn có; catalog service không tự commit.
- Guard workspace chạy trước role write. Viewer/editor/admin/superadmin đọc catalog
  trong workspace được phép. Chỉ admin/superadmin tạo preview/apply/rollback.
  Curator nghiệp vụ ánh xạ **admin**, không thêm role `curator` (literal này bị 403).
- Preview và batch riêng cả actor+workspace. Đọc preview/apply/rollback bởi actor
  khác hoặc workspace khác trả 404 ngay cả khi admin khác có quyền workspace đó.
  Catalog entry đã apply được các reader có quyền cùng workspace đọc.
- Main startup có Base.metadata.create_all. Bảng catalog dùng **metadata riêng**
  trong package app/backlink_catalog không import app.models/app.services initializer.
  Do đó registration không đưa bảng mới vào startup create_all. Migration 005 chỉ
  opt-in bằng connection do caller cấp, theo convention standalone migrations.
- Service dùng loader có đường dẫn cố định chỉ nạp file validator thuần hiện có,
  tránh services/__init__.py import AI/config. Không refactor initializer chung.

## File bàn giao

- backend/app/backlink_catalog/__init__.py: package cô lập initializer.
- models.py: Revision, Batch, Entry, Reference, Audit; metadata riêng.
- contracts.py: frozen strict Pydantic request contracts, forbid extra.
- service.py: validator reuse, durable preview, CAS apply, rollback, audit.
- router.py: dependency-injected authenticated HTTP router, byte/row caps.
- backend/app/main.py: chỉ bốn dòng wiring tại section backlink router.
- backend/migrations/005_backlink_catalog.py: opt-in additive DDL; mặc định chỉ in.
- backend/tests/test_backlink_persistence.py: HTTP + transactions/readback SQLite tạm.
- Tài liệu này. Không đổi hai file offline catalog đã có.

## HTTP contract cho frontend sau gate UI

Prefix `/api/v1/backlink-catalog`; workspace_id là integer dương.
Production chấp nhận Bearer staff hoặc X-API-Key theo auth hiện hữu; API key chỉ đọc.
Tất cả POST yêu cầu `Content-Type: application/json`.

| Method/path | Request | Response |
|---|---|---|
| GET /{workspace_id}/entries | query limit=100 (1..500), offset=0 (0..500) | `{revision, entries:[{id,version,batch_id,entry}]}`; order platform_id |
| GET /{workspace_id}/entries/{entry_id} | none | `{id,version,batch_id,entry}` |
| POST /{workspace_id}/previews | `{rows:[CatalogEntry raw objects]}` | Batch view |
| GET /{workspace_id}/previews/{preview_id} | none | Batch view, creator only |
| POST /{workspace_id}/previews/{preview_id}/apply | `{expected_revision,fingerprint,idempotency_token,selected_rows}` | Batch view |
| POST /{workspace_id}/previews/{preview_id}/rollback | `{expected_revision}` | Batch view |

Batch view gồm `id,workspace_id,revision,fingerprint,expires_at,status,report,
selected_rows,applied_revision,rolled_back_revision`. `expires_at` là UTC Unix seconds;
status preview/applied/rolled_back. Revision lúc preview là revision cần gửi apply.
Rollback gửi revision catalog **hiện tại** từ GET entries. Batch view không trả
payload raw; report giữ trạng thái của từng dòng, warning/error đã sanitize,
bao gồm unreviewed/excluded. Raw metadata đã apply có trong list/detail.
`report.persistence_applied=false` vẫn chỉ mô tả kết quả validator preview gốc;
trạng thái persisted apply phải đọc batch.status/applied_revision.

Apply request chỉ chứa ID qua path, revision, fingerprint, token và lựa chọn row;
**không nhận lại payload rows, actor hay role**. Fingerprint 64 lowercase hex;
idempotency token 16..64 ASCII chữ/số/underscore/hyphen. selected_rows gồm index
1-based integer strict 1..500, không rỗng, không trùng; thứ tự là một phần request
idempotency. Retry cùng batch + revision + fingerprint + token + selection trả lại
kết quả apply ban đầu, kể cả sau revision khác hoặc hết hạn preview. Token khác /
selection khác sau apply là 409. Token unique theo workspace, giữ cả sau rollback.
Retry apply sau rollback là 409. Retry rollback cùng expected_revision ban đầu trả
batch rolled_back; expected_revision khác là 409.

422 cho body/schema/size; 401 thiếu/không active principal; 403 quyền/role;
404 entry/batch ngoài phạm vi hoặc không tồn tại; 409 conflict/admission/integrity/
expiry/DB transaction. Body lỗi chỉ trả code tĩnh, không echo exception/input/key
không tin cậy. SQLAlchemy lỗi mutation được rollback và trả
`catalog_transaction_conflict`, không có SQL/parameter/raw exception.
Path/query validation theo FastAPI sẵn có. Catalog không thay global auth error
handler, middleware hoặc error behavior của toàn app.

## Admission, immutable preview và limits

- Preview có thể ghi batch/audit/revision bootstrap, **không ghi Entry**. Tối đa
  500 rows; catalog một workspace tối đa 500 entries (bounded slice, không phải
  inventory thật). Preview không update/merge catalog cũ.
- Byte cap **2 MiB/request**, kể cả chunked/Content-Length sai hoặc thiếu: kiểm
  từng chunk trước append, rồi mới JSON decode. Trước decode, lexical scanner
  chặn array trên 500 elements và nesting trên 16. JSON duplicate keys, NaN/
  Infinity, sai encoding/shape/schema bị từ chối; không dùng request.json().
  Sau decode vẫn dùng preflight/schema strict của validator cũ cho mỗi row.
- Invalid/duplicate/unvalidated bất kỳ hoặc report batch error làm **cả batch
  không apply được**, dù chỉ chọn row ready. Không silent partial success.
- Unreviewed/excluded vẫn được lưu trong preview/report. Chỉ row status `ready`
  do validator server tính mới có thể chọn. Việc chọn tập con ready là explicit
  selection; row ready không được chọn cũng không tự apply. Unknown readiness
  không được nâng thành ready, chọn unknown/excluded trả 409 atomic.
- Chỉ lưu payload đã validate; invalid raw không lưu. Fingerprint mới SHA-256
  canonical full validated payload + report + UUID server + actor/workspace +
  revision + expiry. **Không dùng report.content_hash cũ làm token authoritative**.
  Không phải MAC bảo vệ trước attacker đã có quyền sửa DB; DB ACL vẫn cần thiết.
- TTL preview **1800 seconds**, hằng số bounded không đọc config mới. Không
  cập nhật imported_at/review dates/evidence để tạo freshness giả. Chưa áp dụng
  taxonomy/freshness nghiệp vụ chưa chốt; `ready` chỉ metadata checklist cũ,
  không có nghĩa ready-to-submit, live backlink hoặc quyền tự gửi.

## Transactions, concurrency và rollback

Router owns transaction: commit đúng một lần sau operation+response materialize;
service chỉ flush, không begin/commit/rollback riêng. Lỗi sau CAS cũng rollback
revision, entry, batch mutation, audit cùng transaction. Auth có thể đã mở read
transaction, không gọi Session.begin lồng trên nó.

Revision row theo workspace, `UPDATE ... WHERE revision=expected` CAS đòi rowcount=1
trước insert/delete. Apply/rollback khóa batch FOR UPDATE; rollback khóa entries
FOR UPDATE, kiểm original payload/fingerprint/version/normalized URL/số lượng
trước xóa. PostgreSQL unique workspace+platform và workspace+normalized URL là
lớp admission cuối; token unique theo workspace. Race bootstrap revision đầu tiên
có thể trả 409, caller tạo preview lại. Race preview/read snapshot có thể cho preview
stale, apply vẫn phải thắng CAS; không có claim preview giữ lock đến apply.

Rollback chỉ xóa Entry của đúng batch đã apply bởi đúng actor trong workspace;
không đụng Entry batch khác. Reference FK RESTRICT và explicit check chặn entry
đã tham chiếu. Modified/missing/version changed bị chặn cả batch, không xóa một
phần. Batch + append-only Audit preview/apply/rollback giữ nguyên sau rollback;
retry không thêm audit trùng. Chưa có API chỉnh Entry/reference hoặc liên kết
campaign hiện hữu; integration sau này **phải** dùng Reference FK/registration và
cùng workspace revision/lock protocol trước khi bật. Không suy references legacy
đã được wired. Không thể bảo vệ arbitrary external writer bỏ qua mọi protocol.

SQLite tests kiểm chứng transactions/constraints/CAS **tuần tự** và readback thực,
không chứng minh PostgreSQL concurrent isolation/lock ordering. Cần PostgreSQL
integration race tests trước deployment; không gọi chúng trong scope offline này.

## Kiểm chứng

Lệnh chạy tuần tự từ backend, không full-suite hoặc app startup:

```
python3 -m pytest tests/test_backlink_persistence.py -q --junitxml=/tmp/seo-bl-persistence.xml
python3 -m pytest tests/test_backlink_catalog.py -q --junitxml=/tmp/seo-bl-catalog-regression.xml
```

Lần đầu command dùng sai path ghi file test khi cwd đã là backend: file not found,
exit 4, **0 tests chạy**. Sửa đường dẫn, lượt đầu persistence 55 passed; sau thêm
audit/expiry/constraints/atomic failure: 64 passed. Kết quả cuối sau chỉnh lock và
wiring sẽ được ghi bên dưới. Không có test thất bại đã bị đổi assertion để pass.

## needs_main_action

1. Review patch/API contract và gate UI riêng; chưa tích hợp frontend.
2. Xác nhận staging chuẩn/schema/backup; review PostgreSQL DDL và chủ động gọi
   migration 005 với connection+transaction do operator sở hữu. Không có migration
   application DB đã chạy, không có bảng được tạo bởi startup mới.
3. Kiểm PostgreSQL concurrency thực: hai preview cùng revision, same-token retry,
   conflicting tokens, concurrent modification/reference insertion và rollback;
   kiểm auth DB-backed/JWT/API-key integration trên staging. Offline tests override
   principal và dùng guard tương đương source đã audit, không tuyên bố JWT validation
   hoặc workspace DB runtime đã kiểm chứng.
4. Migration rollback khi đã có dữ liệu: disable router/version app, giữ bảng,
   batch/audit/reference; không DROP/populated data. Import rollback API chỉ xử lý
   entries batch hợp lệ, không phải downgrade schema. Chưa deploy/restart.
5. Chốt taxonomy/freshness/curator nghiệp vụ và nguồn licensed thực trước inventory;
   không dùng synthetic TEST ONLY fixtures làm seed.

### Kết quả cuối

- Persistence HTTP/SQLite: **64 passed in 16.26s**, exit 0, JUnit
  `/tmp/seo-bl-persistence.xml` (sau chỉnh lock và wiring).
- Catalog regression: **110 passed in 0.69s**, exit 0, JUnit
  `/tmp/seo-bl-catalog-regression.xml`. Tổng hai module: **174 passed**, không skip.
- `PYTHONPYCACHEPREFIX=/tmp/seo-bl-pycache python3 -m py_compile
  app/backlink_catalog/__init__.py app/backlink_catalog/models.py
  app/backlink_catalog/contracts.py app/backlink_catalog/service.py
  app/backlink_catalog/router.py app/main.py migrations/005_backlink_catalog.py
  tests/test_backlink_persistence.py`: exit 0.
- `python3 migrations/005_backlink_catalog.py > /tmp/seo-bl-catalog-ddl.sql`:
  exit 0, chỉ PostgreSQL DDL dry-run, không connection/application DB.
- Isolated router import với assert không có app.main/app.models/app.services/
  app.config trong sys.modules: PASS, exit 0.
- `git diff --check`: exit 0; kiểm whitespace riêng cả untracked scoped files:
  PASS. Không broad-suite, PostgreSQL runtime hoặc deploy verification.

### Main kiểm chứng độc lập

Main đọc router, service và hợp đồng/giới hạn trong tài liệu sau khi worker hoàn tất.
Từ `backend/`, chạy `python3 -m pytest tests/test_backlink_catalog.py tests/test_backlink_persistence.py -q --junitxml=/tmp/seo-bl-persistence-main.xml`:
**174 passed in 14.36s**, exit 0. `git diff --check` exit 0. Đây là kiểm chứng
HTTP cô lập/SQLite và validator, chưa phải full-app auth, PostgreSQL concurrency
hoặc bản triển khai thật. Migration 005 chưa áp dụng; UI vẫn là mockup offline
chờ duyệt, chưa nối các endpoint này.
