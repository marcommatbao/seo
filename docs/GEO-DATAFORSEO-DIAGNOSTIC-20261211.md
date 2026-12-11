# DataForSEO AIO diagnostic — 11/12/2026

Endpoint phục vụ main kiểm chứng trực tiếp. Kết quả live bên dưới được ghi sau
triển khai; không suy reference đầy đủ từ HTTP thành công.

## Live verification — 2026-12-11

Code `63067e1`, backend deployment `cmxirlcmy02tm0i5fr8wzm1os` / job
`cmxirlcnd02ty0i5fx86a2u84` succeeded. Main made exactly one authenticated request
for workspace 1 using existing scoped configured credentials and the query
“Doanh nghiệp cần lưu trữ hoá đơn điện tử trong bao lâu”. No credential was
exported, SerpAPI was not disabled, and no scan/business record was written.

Result: **HTTP 200**, provider `dataforseo`, provenance
`dataforseo_serp_live/advanced`, status `observed`, `has_ai_overview=true`,
**one sanitized reference at source ordinal 1**: `https://google.com/goto`.
`references_complete=null`. This is a Google intermediary path, NOT verified
final publisher content or a brand citation. Query/fragment sanitization means
no destination is established. No redirect resolution, guessed backfill or
additional paid query was attempted. Amount billed is unknown; max-one-task
limit is not a guaranteed USD cap. Private safe evidence:
`/tmp/geo-dataforseo-direct-live.json`.

Live provider dispatch and reference parsing are demonstrated. Full final-source
comparison remains **unverified**, not passed. Offline fixtures cover URL/ordinal
correctness; they do not prove that this returned intermediary is a valid final
citation. Future verification requires trustworthy original destination evidence,
not a loop that calls paid queries until a favorable result appears.

## Request và quyền

`POST /api/v1/dataforseo/aio-diagnostic`

```json
{"workspace_id": 1, "keyword": "một từ khóa cần kiểm chứng"}
```

Dùng workspace ID thực mà phiên đăng nhập được phép truy cập. Body chỉ nhận
hai trường trên: workspace_id số nguyên dương (không nhận bool), keyword là
một chuỗi 1–200 ký tự, trim khoảng trắng. Từ chối array/list, chuỗi nhiều dòng,
URL có scheme hoặc bắt đầu www., và mọi trường thêm (kể cả URL/provider/depth).
Một chuỗi biểu diễn một query; không tách dấu phẩy thành nhiều task.

Dùng dependency thật `require_admin` và `require_mfa_if_admin`, cùng
`assert_workspace_access(..., db)` trước service. Chính sách MFA hiện hành:
platform admin/superadmin phải bật MFA và phiên có OTP; tenant admin và template
được miễn theo middleware hiện có. Không sửa chính sách MFA toàn ứng dụng.
Workspace khác account trả 404; editor/viewer 403; anonymous 401.
`geo_scan_scope` chọn account chủ workspace, kể cả superadmin. Cả login/password
phải resolve từ credential store trong scope (resolve_field với env_value=None);
chỉ có env hoặc thiếu credential trả 409, không dispatch. Không thêm credential.

## Giới hạn task, thời gian và tiền

- Rate limit hiện có: 1 request/phút theo key user/IP, qua singleton SlowAPI.
  Tính chia sẻ giữa worker và fallback memory phụ thuộc cấu hình limiter hiện có;
  đây không phải trần chi phí toàn account hoặc toàn thời gian.
- Mỗi request được phép gửi tối đa **một HTTP POST, một task** đến
  `https://api.dataforseo.com/v3/serp/google/organic/live/advanced`.
- Payload cố định: một keyword, language_code=vi, location_code=2704,
  device=desktop, os=windows, depth=10, load_async_ai_overview=true.
- Gọi method `check_serp_ai_overview` một lần; `_post` hiện tại không retry,
  circuit breaker chỉ cho phép/chặn và ghi trạng thái. Không fallback provider.
  Bị chặn trước dispatch có thể không gửi task nào.
- `asyncio.wait_for` giới hạn lượt service ở 25 giây, hủy HTTP coroutine khi hết
  hạn (transport gốc timeout 60 giây). DB/credential lookup trước đó không thuộc
  deadline này. Timeout 504 không chứng minh provider chưa xử lý/chưa tính tiền.
- **Không bảo đảm trần USD.** `aio_pilot_budget.py` là foundation ghi rõ
  NOT ACTIVATED, không phải guard đang áp dụng cho DataForSEO. Không kích hoạt
  reservation/migration hoặc ghi budget mới trong diagnostic không lưu nghiệp vụ.
  Giá thực tùy tài khoản/provider và async AIO; không suy giá từ depth/task count.
  Response công khai `monetary_cap_guaranteed=false`, `max_tasks=1`.

## Response và dữ liệu

Chỉ trả provenance cố định DataForSEO, measurement_status observed/unknown,
has_ai_overview bool/null, tối đa 100 references có URL được safe_url làm sạch
(bỏ query/fragment, từ chối userinfo/URL lỗi), ordinal adapter `_source_ordinal`
hoặc null, và số references đã lọc. Ordinal là thứ tự nguồn, không phải rank.
Không trả keyword, snippet, answer text, organic results, raw provider response,
credential hay lỗi exception. references_complete luôn null; danh sách rỗng
không chứng minh không có citation. Thiếu kết quả/check_failed trả unknown và
has_ai_overview=null, không suy thành false. Lỗi bất ngờ 502, timeout 504 với
message cố định. Không tạo scan, không ghi business data. Limiter/circuit có thể
ghi counter hạ tầng như trước. URL path vẫn là dữ liệu provider: không chia sẻ
bằng chứng nếu path chứa thông tin nhạy cảm.

## Main kiểm chứng live an toàn

1. Inspect diff và deploy theo quy trình hiện hành; xác minh đúng đích và account.
   Worker không deploy, không dùng session/secret live trong offline tests.
2. Dùng phiên admin hợp lệ/MFA theo chính sách, chọn đúng workspace đã cấu hình
   credential trong account store. Không copy credential vào request/env mới.
3. Gửi đúng **một** POST với một keyword không nhạy cảm. Không tự retry, poll,
   gọi balance hay gọi scan phụ. Provider vẫn có thể tính phí khi timeout.
4. Ghi HTTP status, provider/provenance, measurement_status, has_ai_overview,
   reference_count, URL đã rà soát và source_ordinal. Unknown/zero refs là kết quả
   hợp lệ để báo thiếu bằng chứng; không tuyên bố đủ references hoặc live verified
   chỉ từ offline test. Không lưu Authorization/cookie/raw provider response.

## Kiểm thử offline và rollback

Từ thư mục backend, dùng dependency sẵn có, chặn socket bằng runner gốc:

```sh
python3 /tmp/run-geo-aio-offline.py tests/test_dataforseo_diagnostic.py tests/test_dataforseo_request_urls.py -q
```

Auth identity dummy, SQLite in-memory, provider AsyncMock/HTTPX MockTransport;
không auth-state thật, DB thật, provider thật hay network. Kiểm tra authorization,
MFA, workspace/account scope, không env fallback, validation, lỗi sạch, payload,
URL duy nhất, không retry khi transport lỗi. Rate limiter được tắt trong fixture
để test guards độc lập, không tuyên bố đã kiểm chứng Redis/rate-limit vận hành.

Rollback: bỏ AIODiagnosticRequest và handler /aio-diagnostic cùng imports chỉ
phục vụ diagnostic; không thay service hoặc endpoint cũ. Không migration hay
business data cần rollback. Việc gỡ endpoint không hoàn lại phí provider đã nhận.
