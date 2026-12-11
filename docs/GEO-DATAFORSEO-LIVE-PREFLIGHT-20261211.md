# DataForSEO live preflight — 11/12/2026

Phạm vi: sửa prerequisite URL đã xác nhận, kiểm chứng offline. Không thực hiện
live reference verification, gọi provider, đọc credential/auth-state, DB thật,
commit, push hay deploy. Main chịu trách nhiệm tích hợp và thao tác triển khai.

## Kết quả prerequisite

`DataForSEOService.BASE_URL` là `https://api.dataforseo.com/v3`; `_post` nối trực
tiếp base với endpoint. Hai caller đã truyền `/v3/serp/google/organic/live/advanced`,
tạo URL sai `https://api.dataforseo.com/v3/v3/serp/google/organic/live/advanced`.
Cả hai được đổi sang `/serp/google/organic/live/advanced`, nhất quán với
`get_serp_organic` dùng endpoint tương đối `/serp/...`. Không sửa `_post` để tự
rewrite endpoint chưa biết; không thay payload, parser, credential hay cơ chế lỗi.

Tên caller được đối chiếu source: vị trí khoảng 613 là
`get_keyword_advertisers`, vị trí khoảng 695 là `check_serp_ai_overview`.
`get_serp_features` thực tế là handler DB-only trong
`backend/app/api/routes/rank_tracker.py`; không có method cùng tên ở DFS service
và handler đó không phát request provider. Test bao phủ hai caller DFS thực tế,
không tạo hoặc đổi tên API để khớp tên trong mô tả ban đầu.

## Kiểm chứng

`backend/tests/test_dataforseo_request_urls.py` giữ `_post` thật và HTTPX request
construction, thay transport bằng `httpx.MockTransport`; circuit breaker được
mock để không truy cập Redis. Fixture chỉ cung cấp auth header giả, không đọc
credential. Assert URL outbound chính xác
`https://api.dataforseo.com/v3/serp/google/organic/live/advanced`, đúng một `/v3`.
Kiểm tra POST, toàn bộ JSON payload, số task (100 + 1), keyword, locale mặc định
và tùy chọn, depth mặc định/clamp 1–50, device/OS và async AIO flag. Caller quảng
cáo giữ một task, depth 20 và không thêm async flag.

Chạy từ repository root với bootstrap có socket guard và SQLite in-memory,
không nạp env-file:

```sh
PYTHONPATH=backend python3 /tmp/run-geo-aio-offline.py -q \
  backend/tests/test_dataforseo_request_urls.py \
  backend/tests/test_geo_aio_parser_patch.py \
  backend/tests/test_aio_integrity.py \
  backend/tests/test_geo_evidence_readback.py \
  backend/tests/test_geo_serpapi_followup.py
```

Kết quả: **95 passed, 1 warning in 4.63s**, exit 0; gồm **5 test mới** về
request construction. Warning là Pydantic class-based config deprecation tại
`app/schemas/auth.py:52`. `git diff --check` cũng đạt. Fixture pass chỉ chứng minh
request construction và regression offline, không chứng minh quyền API, số dư,
provider availability hoặc dữ liệu references thật.

## Còn thiếu cho live verification

Direct HTTP diagnostic tới DFS chưa được hỗ trợ bởi luồng chẩn đoán ứng dụng
đã xác nhận trong phạm vi này; không thêm endpoint HTTP mới hoặc đường vòng gọi
provider. Sửa URL là prerequisite source, chưa phải bằng chứng runtime đã nhận
bản sửa. Main cần tích hợp/triển khai theo quyền vận hành rồi xác định luồng kiểm
chứng hiện có và quyền gọi provider riêng trước một lượt live phù hợp.

Chưa có response DataForSEO thật chứa references được kiểm chứng. Không kết luận
về URL/domain/ordinal từ provider thật, tính đầy đủ references, nguyên nhân thiếu
references lịch sử hoặc chi phí. Bằng chứng SerpAPI đã ghi ở
[GEO-AIO-PARSER-PATCH-20261211.md](GEO-AIO-PARSER-PATCH-20261211.md) không thay thế
bằng chứng DataForSEO. Không chạy lại scan trong công việc này.
