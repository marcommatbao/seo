# CDP M0 — Offline evidence inventory và sanitizer audit

Ngày thực hiện: 2026-12-10. Baseline: `9d9c5c9dbc78d86d69f6beb7252fceb8b7ddf655`.
Phạm vi được giao: M0a + M0c của `PLAN-CDP-SEO-GEO`; M0b live/partition,
M1 corpus và brief do MAIN xử lý riêng. Plan được giữ nguyên, kể cả trạng thái lịch sử trong file.

## Evidence artifact và provenance

Snapshot nội bộ: `/tmp/genseo-cdp-m0-evidence.json`, quyền `0600`.
Đây là file riêng tư ngoài git, không phải kho lưu trữ bền vững; cần bàn giao qua kho nội bộ
được duyệt trước khi `/tmp` bị dọn. Không đưa snapshot vào brief, prompt, export hoặc tài liệu public.

Đã đọc trực tiếp các file sau, ghi SHA-256 của bytes nguồn và thời điểm đọc UTC vào snapshot:

- `/tmp/cdp-evidence-matbaonet/needs-map.json`
- `/tmp/cdp-evidence-matbaonet/issues.json`
- `/tmp/cdp-evidence-matbaonet/search-pages.json`
- `/tmp/cdp-evidence-matbaonet/search-queries-diagnostic.json`
- `/tmp/cdp-evidence-matbaonet/content-performance-diagnostic.json`
- `/tmp/genseo-evaluation-50-readback.json`

Snapshot giữ site/workspace, status/reason, period/freshness, coverage tổng hợp và report reference.
Không sao chép raw rows, issue text, customer text, nhãn nhu cầu hay URL nguồn.
URL còn nhìn thấy được đối chiếu sanitizer tại chỗ; snapshot chỉ giữ hash và kết quả idempotence.
Ngày đọc/thu thập gốc không có bằng chứng: `unknown`. Mtime được ghi riêng, không coi là acquisition time.
Ngày tạo report và scan date nếu có chỉ thuộc report/batch đó, không đại diện freshness CDP.
Hash chứng minh identity của file được đọc, không chứng minh nguồn upstream đầy đủ.

## Trạng thái và giới hạn

| Nguồn | Quan sát offline | Gap / diễn giải bắt buộc |
|---|---|---|
| Needs, matbao.net / workspace 2 | `ready`; requested period 2026-11-12..2026-12-09 | Freshness/watermark unknown; tổng hợp theo source events, không phải khách hàng duy nhất; ready không chứng minh upstream đầy đủ |
| Issues, cùng scope | `ready` | Không có period/watermark đã xác nhận; không chép nội dung issue vào git hoặc xem là cơ hội viết bài đã duyệt |
| Search pages, cùng scope | `partial`; chỉ biết redaction **96/100** | Capped/possibly truncated; không suy corpus absent, không suy toàn bộ redaction là bug; freshness unknown |
| Search queries diagnostic | `failed / budget_exceeded` | Không phải zero traffic/empty; query estimate cụ thể không được cung cấp |
| Content performance diagnostic | `failed / budget_exceeded` | Không có metric để diễn giải hiệu quả; period thực tế unknown |
| GEO readback có sẵn | File JSON đọc được; report ID và batch provenance ở snapshot | Không có trường status CDP tương ứng: giữ unknown; presence không thay mention/citation; không gọi provider lại |

Budget **50 MiB** được xác nhận từ code `MAX_BYTES` và tests: áp dụng cho dry-run và execution.
Diagnostic xác nhận failure reason, không cung cấp query bytes estimate, scan thực tế hay hóa đơn.
**Partition metadata: unknown.** Không suy từ tên bảng hoặc hậu tố thời gian.
Không đề xuất tăng cap; LIMIT/site filter không tự chứng minh giảm bytes scanned.

## Sanitizer: bằng chứng thực và synthetic

Căn cứ: `backend/app/cdp/service.py`, `PII`, `safe_text`, `safe_page_url` và nhánh
`read_rows` áp dụng sanitizer cho URL. `safe_page_url` kiểm origin/credentials/port,
giải mã path bằng `unquote` một lần trước regex, rồi bỏ query và fragment.

Đã kiểm tra output search-pages thực tế: marker redaction khớp baseline đã biết;
URL còn nhìn thấy giữ nguyên khi chạy sanitizer lại. Output không giữ raw URL của marker,
nên **không thể tái dựng, đoán URL hay gán nguyên nhân cho từng dòng bị redaction**.
Các ví dụ sau hoàn toàn synthetic, không lấy từ URL/customer text thật.

| Fixture synthetic | Kết quả hiện tại | Phân loại |
|---|---|---|
| `/standards/iso-270012022` | `[redacted]` | False positive xác nhận trên mã tiêu chuẩn public do fixture định nghĩa |
| `/guides/2026-12-10` | `[redacted]` | False positive xác nhận trên ngày public do fixture định nghĩa |
| Mã tiêu chuẩn trên được percent-encode | `[redacted]` | Cùng false positive sau một lần giải mã |
| Phone giả, phone có dấu phân cách, email/phone percent-encoded trong path | `[redacted]` | Chặn PII có chủ đích |
| `session-id`, credentials, explicit port, external/cross-site host, URL thiếu scheme | `[redacted]` | Chặn theo policy hiện có; không mặc định là bug |
| Path an toàn, PII giả chỉ ở query/fragment | Giữ origin/path, bỏ query/fragment | Làm sạch có chủ đích |
| Path an toàn của từng workspace, `www`, năm ngắn | Giữ URL đúng site | Positive controls |
| Text `Public standard ISO 270012022` | `[redacted]` | `safe_text` dùng chung regex nên cũng có synthetic false positive |

Regex `(?:\+?\d[\s().-]*){7,}` khớp nhóm chữ số dài, bao gồm ngày có dấu phân cách.
Đây là nguyên nhân tái hiện được cho fixture; **không phải bằng chứng rằng các URL thật
bị redaction đều mang ngày/mã tiêu chuẩn**, cũng không đồng nghĩa baseline redaction là số bug.
Tests mô tả current behavior và ghi rõ false positive; không đổi expected thành yêu cầu giữ URL,
không xfail hoặc sửa policy chỉ để tests xanh. Chưa audit exhaustively mọi encoding hay mọi loại PII.

## Sửa nhỏ nhất được đề xuất, chưa apply

- Giữ fail-closed, origin allowlist và numeric/PII guards hiện tại. Trước khi sửa, privacy/CDP owner
  cần phân loại mẫu nguồn trong vùng riêng tư; không khôi phục URL từ marker.
- Nếu owner xác nhận cần giữ ngày/mã public, cân nhắc exception thật hẹp cho cấu trúc public
  đã xác minh, ràng buộc host/path/context; không miễn chặn mọi chuỗi số hoặc chỉ whitelist hostname.
  Phải kiểm email, phone, ID và encoded PII quanh exception trước review riêng.
- Với budget: xin sanitized partition/schema metadata trước. Chỉ đề xuất projection/pushdown
  khi query-plan evidence chứng minh giảm scan; nếu không đủ, CDP owner cấp aggregate nhỏ đã duyệt.
  Chưa có metadata thì không có query patch có căn cứ ở lượt này.

## Owner pending và gates

| Dependency | Owner | Gate trước bước phụ thuộc |
|---|---|---|
| Partition, period/watermark, coverage upstream và aggregate nhỏ | CDP owner — pending | Metadata được xác minh; dry-run trong cap trước execution được MAIN cho phép |
| Taxonomy `so_nong` / `so_am`, count unit và freshness | CDP/BA owner — pending | Không diễn giải nhãn unknown thành mức ưu tiên chắc chắn |
| Phân loại redaction nguồn và exception policy | Privacy + CDP owner — pending | Review riêng, negative PII/encoding/scope controls pass trước mọi sửa runtime |
| Retention và nơi lưu snapshot bền vững | Evidence/privacy owner — pending | Kho riêng có quyền; chỉ tham chiếu đã làm sạch đi sang tài liệu |
| Corpus/canonical và brief pilot | MAIN/content owner — pending | M1 riêng: audit corpus và human review, không suy absent từ pages partial |

M0a offline artifact và M0c characterization đã có. Gate sửa sanitizer/chạy query mới chưa đóng.
Nguồn budget-blocked vẫn blocked; không gate toàn bộ M1 nếu MAIN có needs và corpus đủ điều kiện.
Không xác nhận human approval nội dung, production readiness hay MS4 closure từ audit này.

## Kiểm chứng thực tế

Từ repo root:

```bash
PYTHONPATH=backend python3 -m pytest --confcutdir=backend/sanitizer_audit_tests backend/sanitizer_audit_tests/test_cdp_sanitizer_audit.py -q
PYTHONPATH=backend DATABASE_URL=sqlite:// JWT_SECRET_KEY=offline-cdp-audit-only-secret python3 -m pytest --noconftest backend/tests/test_cdp_bigquery.py backend/tests/test_cdp_evidence.py -q
```

- Audit synthetic: **19 passed**, exit 0.
- CDP regression: **150 passed**, exit 0; một warning Pydantic config deprecation hiện có.
- Harness regression bỏ global conftest truy cập configured DB, dùng SQLite memory và mocked SDK;
  không phải live/HTTP+DB production acceptance.
- Snapshot được parse lại, kiểm quyền `0600`, baseline redaction và sanitizer idempotence trên URL visible.
- Không runtime patch, migration, model/API/provider call, live query, paid run, commit hoặc deploy.
