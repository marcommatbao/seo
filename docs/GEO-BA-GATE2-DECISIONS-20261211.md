# GEO — bản chuẩn bị quyết định BA / Head of AI, 11/12/2026

Đối tượng: BA, Head of AI và Dev lead. Đây là bản đề xuất quyết định, không phải
biên bản phê duyệt Gate 2. Trạng thái Factory **GD0 / unclassified** theo kết quả
tool do main cung cấp trong giao việc; lượt này không truy vấn lại hoặc cập nhật
Factory. Không suy phase/gate đã đạt từ việc ứng dụng đã deploy.

## Quyết định về UI đang ẩn

HeadingTree, GapMatrix và CitationSignals hiện là các view được giữ lại nhưng
không truy cập được theo closeout. Lượt này không sửa frontend.

| Lựa chọn áp dụng cho cả ba view | Điều kiện / hệ quả | Đề xuất |
| --- | --- | --- |
| Giữ ẩn, giữ source | BA xác nhận mục đích, dữ liệu và tiêu chí nghiệm thu trước khi mở | Khuyến nghị hiện tại |
| Mở sau nghiệm thu | Cần chốt dữ liệu thật, trạng thái thiếu dữ liệu, phân quyền, test và wording | Chờ BA nghiệm thu; không bật trong patch này |
| Loại bỏ sau quyết định sản phẩm | Cần đánh giá dependency và phạm vi chức năng trước | Không xóa trong patch này |

BA chốt mục đích và acceptance cho từng view: HeadingTree cần xác định nguồn và
cấu trúc heading; GapMatrix cần định nghĩa gap và mẫu số so sánh; CitationSignals
cần phân biệt tín hiệu phân tích với citation quan sát được. Dev lead cung cấp
bằng chứng và test; BA nghiệm thu nghiệp vụ. Head of AI quyết định Gate 2 sau khi
đủ điều kiện. Không gán tên người hoặc tự ký thay vai phê duyệt.

## Wording đề xuất — chờ BA duyệt

| Tình huống | Đề xuất |
| --- | --- |
| Nguồn SerpAPI đã xác định | “Google SERP qua SerpAPI (cache)” |
| Chưa rõ nguồn | “Chưa xác định nguồn ghi nhận” |
| AIO có nhưng không có bằng chứng reference | “Chưa đủ dữ liệu nguồn trích dẫn để xác nhận.” |
| Chưa đủ engine coverage | “Kết quả hiện có chưa bao phủ đầy đủ các công cụ.” |
| Provider chưa cấu hình / request thất bại | “Chưa có dữ liệu để đánh giá. Kiểm tra cấu hình hoặc thử lại sau.” |

Giữ `null` khi chưa biết citation/position/completeness; không chuyển thành 0,
không gán DataForSEO cho kết quả SerpAPI, không gọi dữ liệu mới là dữ liệu cũ chỉ
vì thiếu AIO status. Wording này là đề xuất, chưa phải phê duyệt BA.

## Bảng bằng chứng hiện có

Các kết quả dưới đây là bằng chứng đã ghi trong tài liệu, không phải lượt live
mới của công việc này.

| Nội dung | Bằng chứng được ghi | Giới hạn |
| --- | --- | --- |
| Test fixture GEO và tenant | [Closeout](GEO-CLOSEOUT-20261211.md): 250 GEO + 81 tenant = 331 pass | Không chứng minh live provider hoặc nghiệm thu sản phẩm |
| SerpAPI provenance/readback | [Parser patch](GEO-AIO-PARSER-PATCH-20261211.md): một prompt / hai engine rows; `google_aio_serpapi`, `serpapi_serp_cache/v1` trên scan và overview | Không có source references; citation/position/completeness null; coverage chưa đầy đủ |
| DFS parser/ordinal | [Parser patch](GEO-AIO-PARSER-PATCH-20261211.md): fixture URL validation, dedup và ordinal persistence | References DataForSEO thật chưa được kiểm chứng |
| DFS URL prerequisite | [Preflight](GEO-DATAFORSEO-LIVE-PREFLIGHT-20261211.md): sửa hai endpoint tương đối, test transport offline | Chưa deploy trong lượt này; không có live refs |
| Build và dependency audit | [Release evidence](GEO-RELEASE-EVIDENCE-20261211.md): TypeScript/build pass; frontend audit 0; backend 107 dependencies, 0 known vulnerabilities | Bằng chứng tại revision/lượt ghi trong tài liệu; không chứng nhận bảo mật toàn sản phẩm |
| Runtime và wording | [Closeout](GEO-CLOSEOUT-20261211.md): deploy `878c3b7`, health 200, UI có nhãn SerpAPI và nguồn chưa rõ, không ghi JS exception | Không thay thế BA sign-off hoặc live non-admin denial |

## Chuẩn bị sáu checkpoint Gate 2

Theo checklist [vibe-gate2](/home/coder/.codex/skills/vibe-gate2/SKILL.md), chỉ
Head of AI có quyền quyết định Gate 2. Chưa checkpoint nào được bản này tự chấm
PASS cho toàn sản phẩm.

| Checkpoint | Bằng chứng / phần cần bổ sung | Người phụ trách theo vai |
| --- | --- | --- |
| Security | Có scoped review/dependency audit ở release evidence; live restricted-role/cross-workspace denial và chứng nhận đầy đủ còn unverified | Dev lead / phụ trách bảo mật |
| Data privacy | Parser bỏ query/fragment được ghi nhận; kiểm log PII/secret, encryption at rest, backup/retention và tuân thủ dữ liệu còn unverified | Phụ trách bảo mật / vận hành |
| Performance | Staging load test, tải kỳ vọng, p95 <500ms, p99 <2s và error rate <1% còn unverified | Dev lead / QA |
| Rollback | Release live có tham chiếu deployment trước; thực hành rollback staging, thời gian phục hồi và kiểm tra dữ liệu còn unverified | Vận hành / Dev lead |
| Monitoring | Health 200 đã được ghi; readiness DB, log aggregation, cảnh báo thử thật, on-call và uptime target còn unverified | Vận hành |
| Tech docs | Có các tài liệu GEO được dẫn; kiểm đủ README/PRD/ARCH/API/DEPLOY/PERF/SECURITY/RUNBOOK và đồng bộ revision còn unverified | Dev lead / BA |

BA cần ghi acceptance và quyết định UI/wording. Dev lead/QA/vận hành bổ sung bằng
chứng còn thiếu; main xử lý tích hợp và triển khai trong quyền đã giao. Head of AI
xem xét và ký quyết định sau cùng. Không tự phê duyệt, đổi trạng thái Factory,
tạo endpoint, bật/xóa UI hoặc suy live references từ fixture.
