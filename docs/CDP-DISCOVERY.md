# CDP discovery — GenSEO phase 1

Ngày: 09/12/2026. Baseline local: `86344d8`, working tree sạch trước lượt này.
Trạng thái: discovery tài liệu/code local; **chưa xác định CDP thật, chưa kết nối**.

## Phạm vi được giao

Theo roadmap người dùng giao: ưu tiên `matbao.in`, dùng tín hiệu nhu cầu tổng hợp từ CDP để hỗ trợ đề xuất nội dung. Phase 1 chỉ đọc; không tự xuất bản, không đổi tracking, không nhận PII, không dùng API trả phí. Lượt này chỉ đọc tài liệu local trong bốn project được chỉ định và code abstraction GenSEO, ghi tài liệu này. Không gọi mạng, đọc env/secret/browser profile, dữ liệu khách hàng, chạy app, thêm env key, connector vendor, deploy hay commit.

## Bằng chứng và mức tin cậy

Các đường dẫn project dưới đây nằm dưới `/home/coder/workspace/projects/`. Dòng tham chiếu là bản local lúc khảo sát; nội dung tài liệu về runtime chưa được kiểm tra trực tiếp.

| Nguồn | Bằng chứng | Kết luận giới hạn |
|---|---|---|
| `thuyet-trinh-cdp/README.md:3,26` | HTML là nháp thuyết trình, không triển khai CDP thật, không gọi Odoo/BigQuery; mục tiêu không phải kết quả live | Đây là repo presentation, không phải repo backend CDP |
| `thuyet-trinh-cdp/PLAN.md:30,57,59,279` | Không xây CDP thật; không endpoint/auth/migration; sơ đồ `/decide`, Odoo, BigQuery chỉ biểu đạt giải pháp; latency là yêu cầu | `/decide` không phải API contract đã triển khai, không có base URL đáng tin cậy |
| `thuyet-trinh-cdp/docs/SOURCE_MAP.md:54–72` | Mô tả identity, hash liên hệ, nối chat/đơn, sync Odoo read-only và activation riêng | Đây là định hướng nguồn, không cấp quyền đọc PII hay chứng minh pipeline tồn tại; hash ID không phải dữ liệu vô danh |
| `plan-kpi-2027/README.md:87,93` | CDP website → vòng đời → bán kèm còn là kế hoạch, chưa xây dựng/kiểm chứng | Không dùng target KPI làm bằng chứng CDP sẵn sàng hoặc uplift thực |
| `tracking-audit-os/README.md:1–8,64`; `docs/API.md` | Sản phẩm audit tracking, có URL staging được ghi là `https://tracking-audit-os.mk.dev.matbao.ai`; API mô tả nghiệp vụ audit | Metadata của Tracking Audit OS, không phải CDP aggregate endpoint; URL chỉ được đọc từ tài liệu, không gọi |
| GenSEO `docs/GEO-PROMPTS-MATBAO.md:58` | Không coi ảnh lịch CDP/đồng bộ Odoo/giờ chạy là trạng thái đã xác minh | Không suy kết nối từ lịch hoặc ảnh roadmap |

Không tìm thấy base URL CDP, repo triển khai CDP hoặc đặc tả endpoint aggregate đã xác nhận trong phạm vi tài liệu Markdown đã tìm. Không đọc HTML/PDF/ZIP, env, secret, database hay customer records. Kết quả này không chứng minh CDP không tồn tại ở nơi khác.

## GenSEO: phần có thể tái sử dụng

- `backend/app/services/connectors/base.py:28–87`: capability metadata, kết quả test và cấu trúc connector có thể tham khảo về thiết kế. Framework phục vụ CMS/hosting với `apply()`, upload, patch và purge; `SAFE_OPS` vẫn gồm thao tác ghi. Không dùng nhãn low/medium hay `dry_run` làm ranh giới quyền chỉ đọc CDP.
- `backend/app/services/connectors/registry.py:8–27`: chỉ đăng ký WordPress, Cloudflare và bundle; stack lạ fallback về bundle. Không đưa CDP vào fallback này hoặc coi bundle là CDP kết nối thành công.
- `backend/app/models/connector.py:12–36`: cấu hình theo workspace/site và trạng thái test có thể tham khảo; model có `config_json` nhạy cảm. Không dùng storage credential này làm thiết kế bảo mật CDP mặc định, không đọc credential thực.
- `backend/app/api/routes/ga4.py:72–103,124–135`: cách kiểm tra `require_workspace_access`, chọn khoảng ngày và trả aggregate overview/top pages/channels phù hợp để tham khảo. Prefix trong `backend/app/main.py:1043` là `/api/v1/ga4`; đây là API GenSEO cho GA4, không phải CDP.
- `backend/app/services/ga4_service.py:36–89,153–208`: service/provider boundary, kiểm tra account sở hữu kết nối, scope chỉ đọc và response success/error có thể tham khảo. Credential/client resolution là Google-specific, không dùng lại cho vendor chưa biết. Không chạy service vì có thể đọc credential và gọi mạng.

Chưa có contract chung CDP trong các abstraction đã kiểm tra. Cần adapter chỉ đọc riêng sau khi có contract thật; discovery này không triển khai adapter, không đổi GA4 hoặc CMS.

## Contract đầu vào phase 1

Đây là contract phía consumer theo phạm vi đã được người dùng cho phép, **không phải mô tả API vendor hiện hữu**. Tín hiệu phải được tổng hợp và làm sạch tại nguồn trước khi đến GenSEO; không kéo bản ghi cá nhân về để tổng hợp.

| Trường | Yêu cầu |
|---|---|
| `site` | Host chuẩn thuộc allowlist; pilot chỉ `matbao.in`, gắn đúng workspace/account bằng mapping đã xác nhận |
| `period_start`, `period_end`, `timezone`, `granularity` | Khoảng thời gian rõ, đầu bao gồm/cuối không bao gồm; ngày hoặc tuần; không timestamp từng cá nhân |
| `event` | Mã sự kiện từ taxonomy đã duyệt; không chứa free text, ID hoặc event payload thô |
| `topic` | Mã/chủ đề nhu cầu từ taxonomy đã duyệt; không query/chat/form/ticket raw hoặc nội dung do khách nhập |
| `count` | Số sự kiện tổng hợp, nguyên không âm; mô tả cách đếm, deduplicate và mẫu số nếu có tỷ lệ; không tự đổi thành số người |
| `source_ref`, `schema_version`, `generated_at`, `data_through` | Định danh báo cáo/nguồn không chứa secret hoặc ID khách, phiên bản schema, thời điểm tạo và watermark độ mới |
| `coverage`, `suppression` | Cho biết complete/partial/unknown và quy tắc ẩn nhóm nhỏ; nhóm bị ẩn không được trả count thật hoặc diễn giải thành 0 |

Grain: một dòng mỗi `site × time bucket × event × topic`; không chiều phân đoạn cá nhân. Không nhận user/customer/session/device/transaction IDs, email, SĐT, IP, cookie, hashed identifiers, URL có query/fragment, chat transcript hay raw event JSON. Event/topic phải allowlist, không chỉ lọc tên field. Response có field ngoài contract phải bị từ chối, không ghi raw payload vào log.

Owner dữ liệu cần chốt taxonomy, timezone, freshness SLA, định nghĩa count, cửa sổ truy vấn tối đa, giới hạn trang/dòng, retention và ngưỡng nhóm nhỏ trước khi kết nối. Chưa có số ngưỡng được duyệt; thiếu suppression policy thì chưa nhận dữ liệu. Nguồn phải xử lý cả rủi ro suy ngược qua nhóm chồng lặp/lấy hiệu giữa kỳ; không coi aggregation tự động bảo đảm vô danh.

Thiếu dữ liệu, stale, partial, suppressed và lỗi quyền là các trạng thái riêng; không thay bằng 0 hay mock rồi ghi connected. Đầu ra dự kiến chỉ là nhu cầu/chủ đề kèm nguồn, kỳ, giới hạn và brief để người duyệt; không suy quan hệ nhân quả hoặc uplift từ count.

## Acceptance trước khi coi phase 1 hoạt động

- [x] Hoàn tất discovery local và phân biệt metadata code/tài liệu với định hướng thuyết trình.
- [ ] Owner cung cấp CDP thật: base URL, repo hoặc đặc tả route aggregate, HTTP method, request/response, auth mode chỉ đọc và giới hạn site. Chỉ cần metadata, không gửi token/secret trong tài liệu hay chat.
- [ ] Xác nhận mapping `matbao.in` → workspace/account và quyền chỉ đọc tại nguồn; không scope publish, tracking write, activation hoặc customer export.
- [ ] Chốt các policy còn thiếu trong contract; schema validation chặn PII/free text/ID/extra field, nhóm nhỏ và truy vấn quá giới hạn trước khi lưu hoặc log.
- [ ] Bằng chứng đọc được aggregate đúng site/kỳ/taxonomy qua contract thật; ghi provenance, freshness, coverage, suppression và xử lý phân trang/deduplicate. Chỉ thực hiện ở lượt được giao kết nối, không trong discovery này.
- [ ] Kiểm chứng lỗi auth/site mismatch/timeout/stale/empty/suppressed không dẫn tới mock, count 0 giả hoặc trạng thái connected; không gọi endpoint ghi hay đổi tracking.
- [ ] Brief qua content quality gate và người phụ trách nội dung duyệt; không tự publish. Chưa có live test, schema test hoặc acceptance runtime nào được chạy trong lượt này.

## Content quality gate

Nguồn chính thức phải đối chiếu: https://developers.google.com/search/docs/fundamentals/using-gen-ai-content . URL được người dùng chỉ định; không fetch trong lượt offline này, không tuyên bố đã kiểm bản hiện hành.

Trước khi duyệt brief/draft: xác định nhu cầu thật và giá trị riêng cho người đọc; kiểm chứng thông tin bằng nguồn có thể truy vết và chuyên gia phù hợp; kiểm độ chính xác, liên quan, nguyên bản, đầy đủ và không lộ dữ liệu cá nhân. Tín hiệu CDP chỉ hỗ trợ chọn chủ đề, không phải chứng cứ cho mọi khẳng định trong bài. Không tạo hàng loạt nội dung ít giá trị để thao túng thứ hạng, không hứa index/rank/AI citation hoặc uplift. Người phụ trách nội dung phải duyệt chất lượng và việc công bố ngữ cảnh sử dụng AI phù hợp trước bất kỳ bước xuất bản riêng nào.

## Thông tin tối thiểu còn thiếu — một câu hỏi cho main/owner

**CDP thật phục vụ `matbao.in` có base URL nào và repo hoặc tài liệu contract nào xác định endpoint đọc aggregate theo site/kỳ/event/topic (kèm auth mode chỉ đọc, không gửi secret)?**

## Kiểm tra tài liệu

Chỉ thêm file này; đối chiếu nguồn local bằng tìm kiếm có giới hạn và kiểm `git diff --check`. Không thay code/config, không commit hoặc gọi API; kết quả discovery không đồng nghĩa hoàn tất tích hợp.
