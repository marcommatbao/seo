# BL0/BL1 foundation — offline catalog preview

Ngày thực hiện: 2026-11-30. Phạm vi được giao: lát cắt hẹp đầu tiên của
`PLAN-BACKLINK-OPPORTUNITIES.md`, không phải hoàn thành BL0 hoặc BL1 toàn bộ.
Không sửa plan, log AIO, Index, presentation hoặc các file có sẵn đang dirty.

## Đã bàn giao

- `backend/app/schemas/backlink_catalog.py`: Pydantic v2 strict contracts,
  `schema_version="backlink-catalog/v1"`, unknown fields bị từ chối ở mọi model.
- `backend/app/services/backlink_catalog.py`: `preview_import(rows, *, existing=None)`;
  chỉ nhận list dictionary đã decode JSON; trả `ImportReport`, không mở file,
  không đọc env/config, không gọi DB/network/provider hoặc ghi dữ liệu.
- `backend/tests/test_backlink_catalog.py`: fixture hoàn toàn **TEST ONLY**, dùng
  domain `.test`; không phải catalog, không dùng làm seed/live.
- Tài liệu này dành cho BA/DEV/QA; không thay baseline kiểm thử ứng dụng.

Không tải/copy catalog Launchpad; không có nguồn thật được kiểm chứng. Số 20 trong
plan là mục tiêu đề xuất, số 500 trong giới hạn batch là cap kỹ thuật; cả hai đều
không phải inventory hoặc số nguồn sử dụng được.

## Contract và cách gọi

Entry bắt buộc có version, platform ID, tên/platform/category, submit URL,
provenance, imported_at, last_reviewed_at, niches/languages/regions, eligibility,
requires_account, cost, terms review, claimed/observed policy và active/deprecated.
Các trường nullable vẫn bắt buộc có key để biểu diễn unknown rõ ràng.
Provenance chứa source URL/name/method/date/evidence, software license nullable và
review quyền dataset riêng. **MIT của software không cấp quyền dataset hoặc quyền
submit.** Review approved/rejected cần URL bằng chứng, ngày, reviewer và basis.

Ví dụ fragment **TEST ONLY** (không phải entry đầy đủ):

```json
{
  "schema_version": "backlink-catalog/v1",
  "platform_id": "test-only-a",
  "name": "TEST ONLY synthetic platform",
  "submit_url": "https://test-only.example.test/Submit?Type=A",
  "cost": {
    "status": "unknown", "amount_minor": null, "currency": null,
    "source_url": null, "checked_on": null
  }
}
```

Entry đầy đủ có thể xem trong hàm `entry()` của module test. Chi phí verified dùng
integer minor units không âm, currency ba chữ hoa, URL/ngày bằng chứng; zero chỉ
là free khi đã verified. Không xác minh mã ISO currency hoặc số chữ số thập phân
trong lát cắt này. Unknown cost không được mang amount=0. Bool/string/float không
được coi là integer cost; requires_account chỉ bool hoặc null.

Ngày dùng `YYYY-MM-DD`; imported_at dùng timestamp có timezone và giây, dạng
`YYYY-MM-DDTHH:MM:SS[.ffffff]Z` hoặc offset `+HH:MM`/`-HH:MM`. Chấp nhận Python
`date`/aware `datetime` tương ứng. Evidence/review không được sau ngày imported_at;
last_reviewed_at nếu có phải bao phủ các ngày evidence. Không lấy giờ runtime làm
mốc nên timestamp tương lai so với đồng hồ thực không bị kiểm riêng. Cần curator
kiểm tra tính thật của bằng chứng; validator chỉ kiểm cấu trúc và mâu thuẫn.

Một report cho `[entry()]` fixture hiện tại có input=1, valid=1, ready=1,
invalid=duplicates=unreviewed=excluded=unvalidated=0. Đây là **một fixture tổng hợp**,
không phải đo inventory. Observed policy vẫn unknown và có warning riêng; claimed
policy không tự trở thành observed. Không có nghĩa đã có backlink hoặc được phép
tự gửi. `ready` chỉ là vượt qua checklist metadata hiện tại.

### Import thuần offline

`app.services.__init__` có sẵn import AI engine rồi config. Không sửa file đó theo
phạm vi được giao. Do vậy **chưa dùng normal package import của service trong
entrypoint offline**. Cách nạp file trực tiếp hiện được test (chạy từ backend):

```python
import importlib.util
from pathlib import Path

path = Path('app/services/backlink_catalog.py')
spec = importlib.util.spec_from_file_location('_offline_backlink_catalog', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
# rows là list dictionary do caller cung cấp; không đọc file trong service.
report = module.preview_import(rows, existing=[])
print(report.model_dump_json())
```

Ví dụ loader đọc source Python như mọi module loader; bản thân service không mở
file. Schema import chỉ dùng stdlib/Pydantic; package schemas hiện import thêm
schema SEO thuần. Trước HTTP wiring phải xử lý boundary initializer/import theo
phạm vi riêng. Không tuyên bố normal import `app.services.backlink_catalog` đã
an toàn startup chỉ vì module mới thuần.

## Semantics để BA/QA đối soát

- ID là slug ASCII lowercase, bắt đầu chữ, chữ/số và dấu gạch nối đơn giữa các
  nhóm, tối đa 64 ký tự; không trim/lowercase ID ngầm.
- URL chỉ http/https, host IDNA lowercase; bỏ default port tương ứng scheme.
  Từ chối credential, whitespace/control, backslash và encoded control/backslash,
  malformed percent escapes, port khác chuẩn, host label lỗi và IP literal IPv6.
  Chỉ nhận host kiểu DNS; IPv4 số có thể qua lexical check. Không DNS/network và
  **không phải bảo vệ SSRF trên network sink**. Không chứng minh host tồn tại,
  public, an toàn, nhận submission hoặc cho phép crawl.
- Giữ URL gốc trong entry; không lowercase/decode path/query, không sort query,
  bỏ trailing slash, fragment hoặc dấu `?`/`#` rỗng. Empty path khác `/`, fragment
  khác vẫn được xem là key khác: lựa chọn bảo thủ, không tự gộp lịch sử.
- Trùng khi **ID hoặc normalized submit URL** trùng. Dòng hợp lệ đầu giữ cả hai
  key, kể cả khi nó đụng snapshot; dòng invalid không giữ key. Dòng trùng không
  được cộng ready. Snapshot hợp lệ cũng giữ cả hai key; snapshot tự trùng/invalid
  làm từ chối cả preview. Không merge/update/diff field hoặc ghi đè.
- `valid_count` gồm mọi dòng qua schema, kể cả duplicate. Trong valid, bốn nhóm
  duplicate/ready/unreviewed/excluded không giao nhau. Invalid là dòng đã kiểm và
  thất bại, không phải dòng chưa kiểm. Input = valid + invalid + unvalidated.
- Unknown quyền dataset/terms/cost/eligibility/account/review-date/language/region
  có warning và loại khỏi ready. Deprecated, rejected rights/terms hoặc ineligible
  thành excluded. Unknown claimed/observed policy cảnh báo nhưng không tự chặn
  checklist ready. Freshness TTL và taxonomy nghiệp vụ chưa chốt; chưa áp dụng.
- `rows` có chỉ số 1-based, status, errors/warnings dạng field+code, hash content
  và provenance summary (method/ngày/review status/source URL fingerprint).
  Không đưa entry, URL gốc, nội dung bằng chứng, exception/context/input vào report.
  Truy nguyên đầy đủ bằng hash entry và dữ liệu đầu vào do caller quản lý; report
  không phải bản sao catalog. Lỗi unknown key dùng tên `field` cố định để tránh
  lộ secret từ key. Tối đa 32 errors mỗi dòng, không coi đó là toàn bộ lỗi.
- SHA-256 canonical JSON sorted keys, ASCII, compact, versioned; không có runtime
  timestamp. Hash entry gồm toàn bộ dữ liệu đã validate, cả raw URL và provenance.
  Vì vậy đổi spelling URL gốc vẫn đổi hash dù duplicate key có thể giống nhau.
  Batch hash ràng buộc report và snapshot đã validate; thứ tự snapshot không quan
  trọng, thứ tự incoming quan trọng vì first-wins. Invalid raw payload không được
  hash; hai payload invalid có cùng sanitized errors có thể cùng report hash.
  **Không dùng hash preview này làm apply/idempotency token.**
- Luôn `mode="preview"`, `persistence_applied=false`, `network_performed=false`.
  Không trả catalog entries cần apply hoặc tự thực hiện bất kỳ side effect nào.

## Giới hạn đầu vào

Batch/snapshot tối đa 500 dòng mỗi bên. Batch quá lớn: không kiểm dòng nào,
valid=invalid=0, unvalidated=input, rows rỗng và lỗi batch rõ ràng. Shape không phải
list: input/unvalidated=null; không giả định biết số dòng. Snapshot lỗi cũng để
batch unvalidated. Caller không được coi report có lỗi batch là đã validate.

Preflight mỗi dòng: dict tối đa 40 key, key tối đa 100 ký tự, depth tối đa 6,
512 node, list tối đa 20 phần tử, string tối đa 2048 và tổng giá trị text tối đa
32768 ký tự. Contract siết tiếp: text 500, nhãn 100, URL 2048, ID 64,
niches/languages/regions tối đa 20. Không parser JSON text/CSV, không nhận stream,
file, generator hoặc HTTP body. Caller phải cap **byte size trước JSON decode**;
service chỉ giới hạn object đã ở RAM. Chưa có HTTP upload/resource boundary.

## Kiểm chứng thực tế

Không có `conftest.py` trong repo tại lượt kiểm; đã đọc `backend/pytest.ini`,
fixture/module liên quan và package initializer trước khi chạy. Test mới nạp
module thực, guard socket/DNS và file/import trong bài test tương ứng; không mock
subject under test, DB hay provider để tạo kết quả giả.

Chạy tuần tự từ `backend`:

```bash
python3 -m pytest tests/test_backlink_catalog.py -q --junitxml=/tmp/seo-bl1-worker.xml
```

- Lần đầu: collection error vì dư dấu `}` trong fixture nested mới. Chưa có test
  chạy ở lần này; sửa riêng fixture mới rồi chạy lại: **96 passed**.
- Bổ sung timestamp/encoded URL/provenance/count/hash/caps coverage: **110 passed**
  ở lần chạy cuối, không skip. JUnit tại `/tmp/seo-bl1-worker.xml`.
- Scoped compile ba file Python: **PASS** (cache đặt trong `/tmp`).
  `git diff --check` và whitespace check riêng bốn file mới: **PASS**.
  Không chạy app, full regression, integration DB hoặc E2E.
- Python3 môi trường hiện có Pydantic **2.13.5**, trong khi constraints repo ghim
  **2.14.1**. Không cài dependency; chưa xác nhận trên đúng bản pin của repo.

### Main kiểm chứng độc lập

Sau khi worker hoàn tất, main đã đọc schema, validator/report và tài liệu bàn giao.
Từ `backend/`, chạy `python3 -m pytest tests/test_backlink_catalog.py -q --junitxml=/tmp/seo-bl1-main.xml`:
**110 passed in 0.61s**, exit 0. `python3 -m py_compile app/schemas/backlink_catalog.py app/services/backlink_catalog.py tests/test_backlink_catalog.py`
và `git diff --check` đều exit 0. Kết quả chỉ xác nhận lát cắt offline trên môi trường
hiện có; không mở rộng thành claim API/DB/UI/live hoặc toàn bộ BL0/BL1 đã hoàn tất.

## Chưa bàn giao và lát cắt tiếp

Chưa hoàn thành audit BL0 về curator/role/freshness/taxonomy/quota; chưa có nguồn
thật, license/terms review thực tế, metric, filters nghiệp vụ, brand profile,
API/UI/CSV, migration, DB import apply/rollback/idempotency/concurrency, campaign,
submission, monitor/evidence fetching, provider hoặc deployment. Không thay đổi
baseline ứng dụng hoặc tuyên bố gate production đã pass.

Lát cắt tiếp: BA chốt curator, taxonomy, checklist/freshness và nguồn có quyền;
DEV xử lý pure import boundary, thiết kế preview→apply contract với role matrix,
version/idempotency và collision diff, rồi mới persistence/migration và staging
integration có scope riêng. UI cần gate mockup/wording của plan. Không dùng fixture
TEST ONLY này làm inventory hay seed thật.
