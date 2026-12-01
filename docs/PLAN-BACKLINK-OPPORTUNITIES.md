# BL — Cơ hội backlink có kiểm duyệt và bằng chứng

- **Ngày:** 2026-11-30.
- **Trạng thái:** Bổ sung roadmap theo yêu cầu người dùng; chưa triển khai.
- **Parent phase:** Roadmap mở rộng module backlink GenSEO, sau ưu tiên ổn định Index/AIO và các gate của [PLAN](PLAN.md).
- **Người biên soạn:** Không gán danh tính cá nhân trong lượt lập kế hoạch này.
- **Giới hạn phê duyệt:** Yêu cầu lập kế hoạch không cấp quyền gửi bài/link thật, chi ngân sách, thay UI, bật provider hoặc thay production.

## Context

Đọc cùng [PLAN.md](PLAN.md), [PLAN-AIO-INDEX-CONTENT.md](PLAN-AIO-INDEX-CONTENT.md), [ARCH.md](ARCH.md) và [CLAUDE.md](../CLAUDE.md). Cấu trúc theo Mini-Spec Playbook; đây là roadmap gồm các lát cắt BL0–BL4, không phải một đợt build toàn bộ. Mỗi lát cắt phải audit lại trước triển khai.

GenSEO có hai lớp dữ liệu liên quan: tracker/campaign ở `models/link_building.py` và snapshot/danh sách monitor ở `models/backlink.py`. Ưu tiên nối hai lớp hiện hữu, không viết lại desktop app. Nguồn thị trường bên dưới là desk research công khai do main cung cấp, đọc ngày 2026-11-30; lượt này chỉ kiểm tra source repo và sửa tài liệu, không gọi provider hay thử công cụ đối thủ.

### Tham khảo thị trường và mức bằng chứng

| Nguồn công khai | Tuyên bố của nguồn / điều học được | Giới hạn áp dụng |
|---|---|---|
| [Backlink Launchpad README](https://github.com/BoxiBoxi/backlink-launchpad) | Electron/React/TypeScript/SQLite, Windows/macOS/Linux; hồ sơ thương hiệu, AI nhiều định dạng nội dung; mở browser profile thông thường và điền title/body, **không tự submit**; kiểm link/status/rel/anchor; MV3 tùy chọn với recipe/memory | Catalog ghi không nhất quán: 414 trong body, 400+/500+ nơi khác. Chưa clone/chạy/kiểm catalog; không coi là số nguồn dùng được. Cookie/session local nhạy cảm. README nói release chưa ký; không khuyến nghị bỏ bảo vệ OS |
| [Giấy phép Launchpad](https://raw.githubusercontent.com/BoxiBoxi/backlink-launchpad/main/LICENSE) | File LICENSE thực tế: MIT, copyright 2026 Wriai | Nếu tái dùng code phải giữ notices; quyền dataset/metric bên thứ ba phải audit riêng. README loại Ahrefs DR khỏi catalog vì giấy phép. MIT không cấp quyền gửi lên website đích; hiện không sao chép code/dataset |
| [BuzzStream](https://buzzstream.com/) | Discovery metric/contact, outreach CRM, email cá nhân hóa, hoạt động/conversation nhóm, báo cáo và link monitoring | Học tổ chức workflow; không suy là catalog hay tự submit directory; chi tiết monitor chưa biết |
| [Linkody](https://www.linkody.com/) | Monitor mới/mất, rel/anchor/HTTP, report/export và competitor intersect | Học evidence/report; không quảng bá submission. Không suy khả năng Google index/DR từ marketing; metric trả phí cần nguồn có quyền |
| [BrightLocal Citation Builder](https://www.brightlocal.com/citation-builder/) | Listing/citation thủ công hoặc managed, mạng theo ngành/quốc gia, NAP/trùng lặp, báo cáo tiến độ | Citation không đồng nghĩa backlink có thể bấm hoặc bảo đảm ranking; độ phù hợp Việt Nam chưa xác minh; không mang lời hứa giá vào plan |
| [Whitespark Listings Service](https://www.whitespark.ca/listings-service/) | Dịch vụ tạo/dọn listing thủ công, directory ngành/vùng, data aggregator và báo cáo listing/status/notes; monitoring tùy gói | Không bảo đảm listing live; không suy có API hay sync thời gian thực. Học checklist và follow-up, không nhập credentials vào GenSEO; độ phủ VN chưa xác minh |
| [Yext Listings](https://www.yext.com/platform/listings) | Vendor quảng bá mạng 200+ publisher/API connections, quản lý trường hồ sơ, đồng bộ listing và phát hiện trùng/sai lệch | Quy mô là claim vendor, chưa thử; không phải 200+ backlink dofollow. Quyền tích hợp/API, publisher và phạm vi VN chưa xác minh; không mặc định được phép dùng mạng này |
| [Respona](https://respona.com/) | Homepage hiện quảng bá managed pay-per-placement outreach/content/publisher discovery/dashboard | Không giả định còn self-service CRM cũ. Không mặc định tích hợp paid placement; placement thương mại có rủi ro link spam |
| [Google link spam](https://developers.google.com/search/docs/essentials/spam-policies#link-spam) | Cảnh báo chương trình/dịch vụ tạo link để thao túng ranking, directory/bookmark chất lượng thấp và paid ranking links | Listing liên quan, hợp lệ không bị cấm đồng loạt; quảng cáo cần qualified rel sponsored/nofollow phù hợp. Không hứa tăng hạng |

Đây là tuyên bố vendor, không phải benchmark độc lập hoặc xác nhận điều khoản cho phép. Không có trial, login, bulk crawl hay kiểm thử khả năng thực tế. [Postaga](https://postaga.com/) trả 403; hai URL Semrush phỏng đoán trả 404: loại khỏi so sánh tính năng, không suy diễn. Trước mọi tương tác sau này phải kiểm điều khoản provider và website đích.

## Goal

Giúp người vận hành chọn cơ hội phù hợp, tự duyệt nội dung và theo dõi kết quả bằng bằng chứng mà không nhầm tiến độ gửi với backlink đã được xác minh.

## Constraints

1. Chỉ lập kế hoạch ở lượt này; không code, migration, install, test ứng dụng, gửi bài, đăng ký tài khoản, gọi API, đọc DB/env/secret, commit/push/deploy.
2. Additive/reuse-first; không đổi nghĩa enum cũ một cách âm thầm, không tạo engine/provider/dashboard song song.
3. Catalog là cơ hội tiềm năng, không phải contact hay site chắc chắn nhận bài; HTTP 200 không chứng minh nhận submission.
4. Tách workflow, quan sát link và Google index; thiếu bằng chứng là unknown/unverifiable/error/stale, không là 0 hoặc lost.
5. Không mass auto-submit, signup, CAPTCHA bypass, email blast hoặc mặc định mua placement. MVP không lưu password/cookie hoặc upload session lên server.
6. Tách catalog công khai khỏi campaign/brand/private notes tenant; server kiểm RBAC cho mọi write/export/job; không dùng UI làm bảo vệ duy nhất.
7. Không bịa DA/DR/spam/relevance score, contact hay inventory; không hứa ranking/index. Metric phải có nguồn, quyền sử dụng, thời điểm và phương pháp.
8. UI mới phải qua mockup và duyệt wording; không lấy việc duyệt tài liệu làm duyệt giao diện hoặc hành động thật.
9. Không lấn ưu tiên Index/AIO stabilization; không kích hoạt ledger AIO $299 `NOT_ACTIVATED`. Chi phí, admin config và quota là gate riêng theo cơ chế hiện có; chưa xác nhận cơ chế đủ cho BL.
10. Giữ nguyên mọi dirty file, gồm Index batch và `docs/AIO-IMPLEMENTATION-LOG.md`; không đặt ET/deadline/chi phí giả.

## Audit Before Build — source review ngày 2026-11-30

Các dẫn chứng là source hiện tại, không phải bằng chứng runtime hay kết quả test pass. Đường dẫn kèm dòng để DEV kiểm lại khi code thay đổi.

| Phần đã kiểm | Bằng chứng repo | Đã có / gap và việc cần xác minh |
|---|---|---|
| Model tracker | [link_building.py:26](../backend/app/models/link_building.py#L26), [72](../backend/app/models/link_building.py#L72), [182](../backend/app/models/link_building.py#L182) | Có status/link type, tenant, unique workspace+source+target, history/alerts; status trộn hiện diện với rel. Metric mặc định 0 cần phân biệt unknown trong contract mới; chưa có chứng cứ đủ cho catalog provenance |
| Campaign/prospect | [link_building.py:241](../backend/app/models/link_building.py#L241), [330](../backend/app/models/link_building.py#L330) | Có campaign và prospect; campaign có template/followup. Không được biến cơ hội thành contact hay kích hoạt auto-followup khi nối workflow mới |
| Monitor model/schema | [backlink.py:15](../backend/app/models/backlink.py#L15), [52](../backend/app/models/backlink.py#L52), [schemas/backlink.py:41](../backend/app/schemas/backlink.py#L41) | Snapshot và entry khác tracker; cần audit mapping/id để không đếm đôi. Chưa xác minh migration/schema runtime có khớp source |
| Scan/provider | [backlink_service.py:41](../backend/app/services/backlink_service.py#L41), [246](../backend/app/services/backlink_service.py#L246), [424](../backend/app/services/backlink_service.py#L424), [650](../backend/app/services/backlink_service.py#L650) | Có scan DataForSEO, sync CSV tracker, detail list giới hạn; không phải discovery catalog. Chưa kiểm license, quota, completeness hoặc freshness tài khoản thực tế; không dùng summary làm denominator catalog |
| API hiện hữu | [routes/backlink.py:30](../backend/app/api/routes/backlink.py#L30), [41](../backend/app/api/routes/backlink.py#L41), [85](../backend/app/api/routes/backlink.py#L85), [link_building.py:1209](../backend/app/api/routes/link_building.py#L1209) | Có workspace guards, scan, draft outreach, CSV import. Cần audit đầy đủ role write/export/job; membership guard không tự chứng minh role matrix đúng |
| Claim thành link | [link_building.py:751](../backend/app/api/routes/link_building.py#L751), [782](../backend/app/api/routes/link_building.py#L782) | Prospect lấy workspace từ campaign đã authorize; nhưng `won`+link_url tạo Backlink `active`, target `/`, chưa qua quan sát trong nhánh đó. Gap state machine: claim không được thành verified; cần mapping tương thích và chống retry tạo trùng |
| Fetch và match | [link_spider.py:30](../backend/app/services/link_spider.py#L30), [42](../backend/app/services/link_spider.py#L42), [160](../backend/app/services/link_spider.py#L160), [230](../backend/app/services/link_spider.py#L230) | Có cap 2 MiB, timeout, redirect limit, request hook và semaphore. HEAD lỗi gán broken; không tìm HTML gán lost; matcher dùng lowercase/substrings có nguy cơ khớp sai. Chưa đủ để kết luận lost đáng tin hoặc SSRF an toàn toàn luồng |
| Security primitive | [url_validator.py:66](../backend/app/utils/url_validator.py#L66), [100](../backend/app/utils/url_validator.py#L100) | Có validate URL/safe_fetch từng redirect; spider dùng hook khác. Cần kiểm DNS/rebinding, redirect/private IP và chính sách robots/terms trên đúng sink trước tái dùng; không mặc định helper đã bảo vệ mọi route |
| Job | [tasks.py:479](../backend/app/tasks.py#L479), [celery_app.py:129](../backend/app/celery_app.py#L129) | Hai task scan workspace/all-sites được xem chỉ log; beat khai lịch tuần không chứng minh job chạy monitor. Cần audit đường thực thi khác, idempotency, ownership, lock/retry trước nối BL3 |
| UI | [link-building/page.tsx:19](../frontend/src/app/link-building/page.tsx#L19), [265](../frontend/src/app/link-building/page.tsx#L265), [backlink-monitor/page.tsx:78](../frontend/src/app/backlink-monitor/page.tsx#L78), [OutreachEmailModal.tsx:26](../frontend/src/components/backlink-monitor/OutreachEmailModal.tsx#L26) | Có tab prospect/outreach, monitor/gap, modal draft/copy. UI prospect ghi rõ discovery chưa khả dụng, tránh sample giả; không coi đó là discovery thật. Chưa xác minh đầy đủ workspace switching, auth transport, responsive hoặc token hóa |
| Test hiện có | [test_backlink_scan.py:27](../backend/tests/test_backlink_scan.py#L27), [test_workspace_isolation_group_b.py:148](../backend/tests/test_workspace_isolation_group_b.py#L148), [test_ssrf_sinks_group_a.py:62](../backend/tests/test_ssrf_sinks_group_a.py#L62), [test_resource_limits_group_c.py:92](../backend/tests/test_resource_limits_group_c.py#L92) | Có fixture scan/provider, isolation outreach, SSRF sink, parser/resource limits; chưa chạy trong lượt này. Không chứng minh đã phủ catalog, hai trục trạng thái, export hoặc job mới |

Gap phân loại: vocabulary (prospect/contact/claim/verified), state machine (won/active/lost), UX (unknown/partial/stale), data & permission (catalog provenance, tenant/RBAC), observability (job thật và evidence/denominator). Trong phạm vi kiểm giới hạn chưa tìm được catalog curated/provenance và brand-profile workflow phù hợp; đây là điều cần audit toàn boundary trước thêm entity, không khẳng định repo hoàn toàn không có capability tương đương. Không có `routes/outreach.py` hay `services/outreach_service.py` tại đường dẫn đã tìm; route outreach nằm trong link-building. Chưa biết dữ liệu live, độ phủ catalog VN, owner duyệt catalog, quyền provider/metric và chính sách lưu evidence.

## ONE Design Choice

**Mở rộng module backlink GenSEO:** catalog có kiểm duyệt → campaign/opportunity theo workspace → content pack do người dùng duyệt → mở/copy và tự gửi → monitor có bằng chứng. Tái dùng tracker/campaign, draft service, monitor/provider và fetch/job primitives sau audit/hardening; không fork desktop, không sao chép dataset Launchpad và không nối autosubmit. Cách này tận dụng tenant/auth/UI hiện hữu và giữ trách nhiệm duyệt tại người vận hành; email CRM đầy đủ và helper browser không thuộc MVP.

## Scope

### A. Domain model

- Audit để bổ sung catalog version/source: provenance, source URL, license/quyền dataset, imported_at, last_reviewed_at, category/platform, niche, language, region, eligibility, submit_url, requires_account, cost (`verified` hoặc `unknown`, tiền tệ và ngày nguồn), link policy **claimed** khác **observed**, terms review status, active/deprecated và lý do. Entry thiếu quyền/terms không được coi là sẵn sàng gửi.
- Campaign/opportunity giữ workspace_id, catalog version/platform_id, target URL gốc và canonical key, owner/assignee theo identity có thật, private notes, brand profile version, content pack version, approval actor/time, manual submission claim và source page URL sau công bố. Brand profile gồm tên, website, mô tả, ngôn ngữ/ngành/vùng và NAP khi cần citation; không chứa credential/session.
- Unique campaign+normalized target+platform trong tenant, gồm khi import/retry. Chuẩn hóa URL theo ngữ nghĩa, giữ original, không lowercase path hay bỏ query có ý nghĩa; preview collision trước merge, không tự gộp lịch sử.
- Hai trục độc lập: workflow `draft → approved → opened → manually_submitted → pending_review → published_claimed`; có thể ghi claim thủ công với lý do/actor, không ép qua từng bước nếu không xảy ra. Observation `unknown / present / absent / unverifiable / error / stale`; mọi transition có audit. Sửa content pack sau duyệt làm mất hiệu lực approval của version cũ. Không ánh xạ claim sang `active`/won đã xác minh.
- Evidence: observed_at, source/method, source URL và final URL, target thực tế, anchor, rel tokens thực tế, HTTP, match method, lỗi/giới hạn, freshness; lưu lịch sử bất biến có retention/redaction. Chỉ kết luận mất link từ các quan sát thành công đáng tin, so sánh được trên cùng nguồn/đích; JS/login/403/429/HTML bị cắt không phải absent/lost. HTTP/link biến mất không phải Google deindex.

### B. Services / Engine

- Catalog validator + import dry-run trả row errors, duplicates, license/terms unknown và diff trước ghi; commit import theo batch/idempotency key, rollback batch không xóa campaign/evidence đã tham chiếu. Không gọi website/provider trong validator offline.
- Bộ lọc giải thích relevance/eligibility theo ngành/ngôn ngữ/vùng/loại/cost/account/terms; thiếu dữ liệu gắn unknown, không tự phát minh điểm hoặc DR. Deprecated không xóa lịch sử; kiểm lại review cũ trước dùng.
- Draft từ brand profile và yêu cầu từng nguồn: short/long description, title/body, anchor/target có nguồn, checklist fact/policy. Dữ liệu HTML/catalog là input không tin cậy, không được thành lệnh prompt/tool; sanitize render, không bịa claim/contact. AI chỉ tạo bản nháp và chịu quota/admin config hiện hữu sau audit.
- Open/copy là thao tác người dùng; ghi opened không chứng minh điền/gửi. Người dùng tự login và submit ngoài GenSEO; ghi tiến độ thủ công kèm bằng chứng/ghi chú. Không gửi email chỉ vì reuse campaign có `auto_followup`.
- BL3 nối monitor bằng ID rõ ràng và semantics mới; bounded jobs có page/batch/concurrency/time/byte limits, per-site rate limit, backoff/Retry-After, cancel, retry có giới hạn, lock/idempotency và recheck tenant/permission lúc thực thi. Kiểm robots/terms trước fetch; không mặc định cho phép crawl.
- Bảo vệ SSRF ở URL đầu vào, mọi redirect/DNS/local/private IP; kiểm TOCTOU/rebinding, không fetch credential URL. CSV import/export chống formula injection; không render HTML thô. Audit actor/tenant/batch/job, log redaction và không chứa session/nội dung nhạy cảm không cần thiết.

### C. API contract

Đề xuất nối namespace `/api/v1/link-building` hiện hữu; tên endpoint dưới đây chưa tồn tại và cần chốt ở BL0, không mở service mới.

| Nhóm đề xuất | Request / response chính |
|---|---|
| Catalog list/detail | Filter + cursor/page capped; rows có source/license/terms/review/freshness/unknown; không lộ tenant notes |
| Import preview → apply → rollback | File có size/row caps, schema version; preview_id/hash + diff/errors; apply dùng idempotency key và quyền curator; rollback theo batch có dependency report |
| Brand profile/campaign opportunity | Workspace/campaign/platform/target + version; server xác minh ownership mọi ID; trả version, workflow, observation tách biệt |
| Draft → approve → log action | Content version và expected_version; approve có quyền riêng, actor/time; opened/manual claim không tạo verified link; 409 khi version cũ/duplicate, 403 quyền, 422 lỗi field |
| Check evidence / job status / export | Source page + target thuộc opportunity; trả job_id và trạng thái thật, counters scoped; export kiểm RBAC, chống CSV formula, có source/time/method/denominator |

Mọi write/export/job enforce role matrix phía server, catalog public không có nghĩa anonymous write. Dùng schema backend và types/service frontend chung; error envelope theo convention đã audit, không trả lỗi kỹ thuật/secret thô. Reads có phân trang, response nullable đúng nghĩa; permissions từ auth chứ không tin workspace_id client. Job enqueue thành công chỉ nghĩa đã xếp hàng.

### D. UI surfaces — [ĐỀ XUẤT — chờ duyệt]

Brief theo UI/UX Resource Navigator: SaaS nội bộ cho SEO/marketing, BA/DEV/QA; ba việc chính chọn cơ hội, duyệt/copy nội dung, kiểm kết quả. Dữ liệu bảng/form/drawer; Next.js/React/Tailwind hiện hữu; tiếng Việt, theme sáng/tối theo hệ thống dự án, mật độ cân bằng. Tham chiếu luồng chỉ Launchpad (catalog/content), BuzzStream (campaign), Linkody (evidence); không sao chép layout/brand.

Mở rộng tab prospect/outreach của `/link-building` và detail/evidence tại `/backlink-monitor`; không dashboard mới, không chart mới. Catalog có filter và bảng phân trang; drawer opportunity chứa brand/content/approval/progress/evidence. Mỗi bề mặt có một hành động chính theo bước, giữ deep link cũ.

Token lấy nguyên hệ semantic surface/text/action/status, font, spacing/radius hiện có sau inventory BL0; không chọn palette/font mới hoặc copy màu hardcode hiện tại sang component mới. Dùng lại WorkspaceSwitcher, MetricLegend, bảng/form/modal/button hiện có và Lucide; không cài thư viện, ảnh hoặc tài nguyên trang trí mới. Thiếu token/component thì ghi gap trong mockup để duyệt, không tự thêm hệ khác.

Tất cả wording mới đặt trong nguồn i18n tập trung khi triển khai, BA duyệt trước merge; nhãn ví dụ đều **[ĐỀ XUẤT — chờ duyệt]**: “Cơ hội phù hợp”, “Sao chép nội dung đã duyệt”, “Mở trang gửi”, “Tôi đã gửi thủ công”, “Đã khai báo công bố”, “Chưa xác minh”, “Bằng chứng đã cũ”. Không dùng “Đã có backlink” khi mới mở/gửi/claim. Lỗi nêu chuyện gì xảy ra → vì sao nếu biết → bước tiếp theo → nơi sửa; không render stack trace.

Mỗi catalog/drawer/evidence view phải thiết kế loading, empty, error, permission, partial, unknown, stale; không thay unknown bằng 0. Hiển thị nguồn/thời điểm/mẫu số đã kiểm, số chưa kiểm riêng; loại unknown khỏi mẫu số tỷ lệ và hiển thị rõ quy tắc, không làm mất nhóm chưa biết. Write có preview/diff/xác nhận phù hợp, readback và audit; nói rõ bước nào không thể hoàn tác. Ẩn mục không thuộc quyền; server vẫn kiểm quyền.

**Gate:** duyệt mockup catalog + opportunity/content + evidence với đủ trạng thái trước implementation UI. Kiểm bàn phím, focus, nhãn icon-only, dialog focus/escape/return, tương phản AA, tiếng Việt có dấu, theme và reduced motion; 375/768/1280px không tràn ngang ngoài vùng bảng có chủ đích. Chưa dựng/duyệt mockup hoặc kiểm UI trong lượt này.

### E. Tests

Unit cho schema/state/normalization/evidence và import; integration HTTP+DB cho tenant/RBAC/version/idempotency; regression bảo vệ monitor/tracker/CSV cũ; E2E catalog→draft→approve→manual claim→evidence với fixture/sandbox được phép. Chi tiết ở Test Plan; test hiện hữu không được xem là đã phủ capability mới.

## Roadmap và phụ thuộc

| Chặng | Deliverable và gate ra |
|---|---|
| BL0 — Audit và acceptance | Inventory entity/API/job/security/quota/role matrix; kiểm provenance/license dataset/metric và terms; BA chốt eligibility, freshness, loss rule, ownership và tiêu chí batch; mockup/wording được duyệt trước làm UI |
| BL1 — Catalog và brand | Validator offline, import preview/apply/rollback, filters minh bạch; brand profile theo project/workspace và version. Mục tiêu đề xuất **20 nguồn được review**, không phải inventory đã đo; chỉ đưa nguồn có bằng chứng/quyền phù hợp, nguồn unknown không counted ready |
| BL2 — Hỗ trợ thủ công | Content pack, human approval versioned, open/copy/manual progress và audit; không autosubmit/email blast, không cookie server |
| BL3 — Evidence/report | Harden mapping claim/observation và matcher; nối monitor/provider/jobs sau audit, report có coverage/freshness/unknown, không gán deindex |
| BL4 — Helper tùy chọn, hoãn | Extension/local-session helper cần proposal, approval và threat model riêng: least privilege, explicit origins, không remote code/cookie export, tenant/profile isolation, revoke và log redaction; chưa chọn/cài/chạy |

Không thay thứ tự ổn định Index/AIO hoặc gate bảo mật/release trong PLAN. Không tự bật provider, subscription hay ledger AIO $299 `NOT_ACTIVATED`; ngân sách, quyền metric, quota và admin config phải chốt riêng. Không có ET/deadline cam kết khi chưa audit. Migration sau này additive, staging verification và rollback có evidence; không sửa DB trong lượt lập kế hoạch.

**Deliverable hẹp đầu tiên sau khi plan được duyệt:** schema catalog + validator offline + báo cáo dry-run import bằng fixture có provenance; không gọi mạng, không ghi DB/campaign, không gửi link. Chưa thực hiện deliverable đó trong lượt này.

## Test Plan — để chạy khi triển khai, chưa chạy ở lượt docs

- **Unit:** required provenance/license/terms; cost unknown khác free; semantic URL (case-sensitive path, meaningful query, relative href, lookalike domain, redirect, duplicate keys); state axes độc lập, approval invalidation, unknown không thành 0; exact target/rel/anchor; chỉ comparable successful observations mới suy loss. 200 không có nghĩa nhận submission; HTML cap/JS/login/403/429/timeout không là lost.
- **Integration HTTP+DB:** role curator/admin/editor/viewer theo matrix được duyệt; cross-tenant campaign/profile/opportunity/evidence/job/export bị chặn; workspace giả không đổi owner. Import dry-run không side effect, duplicate/retry idempotent, concurrent update 409, partial failure và rollback giữ references. Approve→edit→submit phải duyệt lại đúng version; claim không tạo `active` verified, không auto-followup. Queue ownership check lại lúc chạy, cancel/retry/lock có readback.
- **Security:** SSRF public→private redirects, IPv4/IPv6/DNS/rebinding trên sink thật; unsafe schemes; hostile HTML/prompt không chạy lệnh/script; CSV formula/newline/quotes, file/row/byte caps, audit redaction. Tái chạy SSRF/resource/isolation tests liên quan sau thay đổi; không mặc định test pass từ source.
- **Regression:** scan summary/detail/fallback, duplicate tracker/monitor mapping, các route/link UI cũ, unknown provider metrics, source/observed_at/freshness không bị tạo mới giả; job có thực thi công việc và report lỗi thật, không chỉ log. Không đổi nghĩa legacy enum mà thiếu migration/compatibility tests.
- **UI/E2E:** catalog filter→brand→draft→approve→copy/open→manual claim→monitor evidence; cả loading/empty/error/permission/partial/unknown/stale. Keyboard/focus/labels/AA; 375/768/1280px, theme, nội dung tiếng Việt dài; đổi workspace không giữ private draft/dữ liệu tenant trước.
- **Live verification sau gate:** dùng đúng beta/staging chuẩn, fixture/sandbox và đích đã xác nhận; kiểm terms và quyền tương tác trước network. Mọi gửi thật/placement/budget/production cần scope riêng; ghi timestamp/source/readback, dọn fixture và lưu kết quả thật. Không cần trial đối thủ để pass. Không live test trong lượt này.

## Success Criteria — quan sát được sau implementation

1. Có thể truy ngược từng catalog entry đến source/license/review/terms; batch mục tiêu được review và đếm lại, không hiển thị “500 nguồn dùng được” từ marketing. Unknown/deprecated không counted ready.
2. Import preview cho thấy lỗi/trùng/diff, apply lặp không tăng duplicate; rollback batch giữ campaign/evidence liên quan; kiểm tenant/role/job/export có evidence pass.
3. Một opportunity đi hết luồng human-reviewed content/manual claim mà không tự gửi, đăng ký, gửi email hay lưu cookie; sửa version đã duyệt yêu cầu duyệt lại.
4. Màn hình/report tách claim khỏi observed present; JS/login/403/429/timeout không trở thành lost; source/time/anchor/rel/target/method/freshness kiểm lại được. Unknown có số riêng, không là 0 hoặc denominator giả.
5. Monitor/job được tích hợp sau hardening và kiểm thực thi/readback; không nhầm mất link với Google deindex; không metric giả hoặc lời hứa ranking.
6. Mockup/wording được duyệt, UI pass checklist trạng thái/bàn phím/375/768/1280 và regression scope liên quan có kết quả ghi nhận thật trước release gate.

## Quyết định còn cần chốt và giới hạn hiện tại

BA/owner cần chốt người duyệt catalog, ngành/vùng/ngôn ngữ batch đầu (đặc biệt VN), taxonomy eligibility, thời hạn review/evidence và quy tắc comparable loss; DEV/security chốt role matrix, migration/mapping legacy và job/fetch/quota thực tế. Admin/owner quyết định riêng nguồn metric có license, chi phí và provider; không mặc định gói nào được bật. BL4 chỉ xét khi có nhu cầu và approval riêng.

Lượt này chỉ đọc source có giới hạn và cập nhật plan; chưa xác minh inventory/live DB/provider/terms từng website, chưa chạy ứng dụng/test/benchmark, chưa mockup và chưa triển khai. Các kết quả baseline lịch sử trong PLAN không được coi là kiểm chứng lại ngày 2026-11-30.

## Actual status — 2026-12-01, BL3 offline foundation

Đã bổ sung `evidence_contracts.py`/`evidence_parser.py` thuần offline trong `backend/app/backlink_catalog`, không nối route/persistence hoặc legacy lost/won. Kết quả chỉ `present_in_supplied_document` hoặc negative có điều kiện trong complete static document; luôn scope `supplied_html_unverified_origin`, không chứng minh live backlink/index. Test parser **65 pass**, regression catalog riêng tiến trình **110 pass**, py_compile và diff check pass. Chi tiết contract, giới hạn và bằng chứng: [BACKLINK-EVIDENCE-LOG.md](BACKLINK-EVIDENCE-LOG.md).

**Chưa hoàn tất BL3**: secure fetch/SSRF/DNS pinning/robots/terms, jobs/idempotency, persistence evidence/loss policy, UI/report và fullapp/staging verification vẫn pending. Không tự động kiểm backlink, không network/provider/AI, DB/migration, server/deploy hoặc commit/push trong lát cắt này. Các đoạn “chỉ lập kế hoạch/chưa triển khai” phía trên mô tả lượt roadmap ban đầu; actual-status này chỉ cập nhật phần offline vừa thực hiện.

### BL3 authenticated offline API slice — 2026-12-01

Added bounded `POST /api/v1/backlink-catalog/{workspace_id}/evidence/analyze`
using existing authenticated workspace/admin writer guards and JSON decoder;
strict typed request/response, no DB dependency or observation persistence.
Supplied-HTML results remain unverified, freshness/index unknown, never active
or trusted lost evidence. Contract and current DoS limitations:
[BACKLINK-EVIDENCE-API.md](BACKLINK-EVIDENCE-API.md). UI, trusted capture/network,
jobs, persistence, full-app/staging verification and deployment remain pending;
backend deploy needs main/operator action after the storage blocker is resolved.
