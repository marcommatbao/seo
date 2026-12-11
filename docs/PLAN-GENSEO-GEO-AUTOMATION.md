# Masterplan GenSEO — SEO, GEO và tự động hóa có kiểm soát

- **ID:** GENSEO-GEO-AUTOMATION; **Parent phase:** phát triển GenSEO theo bằng chứng.
- **Ngày:** 11/12/2026; **Người soạn:** Codex, theo yêu cầu lập kế hoạch của người dùng.
- **Baseline:** HEAD `491210b`; working tree sạch khi bắt đầu kiểm tra.
- **Trạng thái:** PLAN ONLY; chỉ tạo tài liệu này, không thực thi roadmap.
- Tài liệu này thay thế **thứ tự roadmap** trước đây; không thay lịch sử nghiệm thu, contract hay bằng chứng trong tài liệu cũ.
- Chuẩn: [Mini-Spec Playbook v2](/home/coder/workspace/projects/hoc-tap-marcom/MINI_SPEC_PLAYBOOK.md).

## Context — Bối cảnh

Người dùng đã chốt nhu cầu và trần **1.000.000 VND/tháng cho tổng API của tất cả website**,
không gồm hosting. Không hỏi lại ngân sách. GEO bao gồm Gemini, ChatGPT, Perplexity và Google AI Overview.
Hai site cùng nằm trong kế hoạch; triển khai và thu bằng chứng trước trên matbao.net rồi áp dụng cho matbao.in.
Không hiểu mong muốn tự động hóa sâu thành quyền tự xuất bản production không qua duyệt.

Nguồn bắt buộc, giữ nguyên làm tài liệu tham chiếu:

- [PLAN-CDP-SEO-GEO.md](PLAN-CDP-SEO-GEO.md): boundary CDP, planner và review theo revision.
- [SEO-LONG-TERM-CDP-GSC-GA4.md](SEO-LONG-TERM-CDP-GSC-GA4.md): intent, corpus, cohort và backlog sản phẩm.
- [GA4-SEO-MEASUREMENT-CAVEATS.md](GA4-SEO-MEASUREMENT-CAVEATS.md): giới hạn tracking/conversion.
- [M4-INAPP-BASELINE.md](M4-INAPP-BASELINE.md): baseline đã chuẩn bị, chưa có impact.
- [QUALITY-CHECK-SCHEDULING-FIX.md](QUALITY-CHECK-SCHEDULING-FIX.md) và [SCHEDULING-SAFETY.md](SCHEDULING-SAFETY.md).
- [GEO-50-RESULTS-20261209.md](GEO-50-RESULTS-20261209.md), [GEO-DIAGNOSTICS.md](GEO-DIAGNOSTICS.md).
- [CDP-M0-EVIDENCE-AUDIT.md](CDP-M0-EVIDENCE-AUDIT.md), [CDP-M1-CORPUS-AUDIT.md](CDP-M1-CORPUS-AUDIT.md),
  [M3-USER-REVISION-REVIEW-20261210.md](M3-USER-REVISION-REVIEW-20261210.md).

### Ma trận hiện trạng và mức bằng chứng

“Đã xác nhận” dưới đây là log nghiệm thu cũ hoặc thông tin MAIN/người giao cung cấp; lượt này chỉ đọc repo.
“Unit/component” không chứng minh vận hành live; “code-only” không chứng minh đã bật.

| Thành phần | Bằng chứng hiện có | Giới hạn / phần còn thiếu |
|---|---|---|
| GA4/GSC hai binding | MAIN báo đã gia hạn kết nối, đọc thật được; tài liệu chi tiết tập trung net | Không suy cấu hình hai site giống nhau; freshness/property phải lưu riêng |
| GA4 net | Có báo cáo thật; landing `(not set)` nhiều, key-event rate bất thường | Chưa chốt định nghĩa lead/order; không kết luận bot, lỗi server hay bị tấn công |
| GSC net | Query/page mẫu tối đa 300 dòng; tổng site là request riêng | Mẫu không phủ hết query; không cộng mẫu thành tổng site |
| CDP | Needs/issues có bằng chứng từng kỳ; một số nguồn partial/over cap | Không đồng nhất các kỳ; query/performance cần aggregate tối ưu từ owner |
| GEO lưu sẵn | Report `58370511-5f7f-4daf-a893-a138632fa11e`, 30 câu net + 20 in, 100 observations | Gemini API + AIO; chưa có coverage đầy đủ bốn engine |
| GEO chiều đo | Gemini mention net 5/30, in 1/20; AIO presence 49/50 | AIO mention 44 unknown, citation 49 unknown; presence không phải citation |
| Planner/Article | Có CPItem, brief, evidence/review và Article liên kết | Tái dùng; không xem status approved là bằng chứng duyệt đúng revision |
| Pilot M3 net | Bài người dùng sửa đã được MAIN sửa có mục tiêu và readback | Ảnh CNAME còn pending; không coi agent review là human approval hoàn tất |
| M4 net | Live baseline item 1 chuẩn bị, 60 observations/30 câu, status `prepared` | Canonical chưa xác minh; intervention/post-window/uplift null; chưa có M4 impact |
| Quality | Log live local deterministic, hash Article, similarity null khi thiếu corpus | Không kiểm factual toàn diện, không chứng nhận đạo văn Internet hay “do người viết” |
| Publication flag | Thông tin MAIN mới nhất: net `true` theo quyền user đã giao; in `false` | Mới hơn log hold cũ; không tự đổi flag và không suy quyền autopublish |
| Scheduled publish | Code + 22 sandbox backend/7 frontend contract được ghi nhận | Worker hiện chỉ BL3; thiếu worker publish `critical`; chưa có E2E xuất bản lịch |
| Legacy scheduling | Có `backend/app/services/publish_scheduler.py` dùng APScheduler | Không được gate Celery chứng nhận, chưa kiểm runtime hay vô hiệu đường này |
| Budget pilot | Service + unit nền tảng reserve/reconcile USD theo workspace | `NOT_ACTIVATED`, `legacy_scans_protected=false`; chưa là cap tổng app |
| Platform | Code tách `matbao_news`, `cms_headless`, `nextjs`, WordPress | Net được báo dùng matbao_news; xác minh binding thực trước ghi, không đồng nhất adapter |

## Goal — Mục tiêu

Biến dữ liệu đáng tin thành nhu cầu, kế hoạch từ khóa, nội dung có nguồn và xuất bản được kiểm soát,
để đo mentions/citations, traffic nonbrand và đơn hàng/doanh thu thật trong trần API đã chốt.
Không cam kết tăng trưởng, thứ hạng, được AI trích dẫn hoặc ROI trước khi có bằng chứng.

## Constraints — Guardrails

1. Làm ổn định luồng đã có trước tính năng mới; không tạo planner, CMS, ledger hay beta song song.
2. Trần API chung là 1 triệu/tháng; không auto-topup, nâng cap, gọi lại hay chuyển provider âm thầm.
3. Phân tích deterministic trước; chỉ gọi AI khi có mục đích, nguồn sạch và preflight chi phí đạt.
4. CDP là dữ liệu nội bộ; không gửi raw chat, PII, counts hoặc sự cố khách hàng sang provider/public export.
5. CDP giữ fixed source, SELECT-only, 50 MiB cả dry-run/execution, 100 dòng, timeout; không tự tăng giới hạn.
6. Thiếu bằng chứng giữ null/unknown/partial/blocked; không đổi thành zero/pass hay tạo thống kê giả.
7. Quyền đọc, tạo draft, duyệt nội dung và xuất bản là các quyền riêng; kiểm tenant và object ở server.
8. Mọi nội dung thuế/pháp lý, giá/khuyến mại, SSL/an toàn bảo mật cần nguồn được chuyên gia duyệt; không xuất bản khi chưa duyệt.
9. Không dùng Originality.ai, GPTZero, Copyleaks; không hứa “vòng quality” bảo đảm chất lượng hoặc vượt AI detector.
10. Chỉ một beta chuẩn, giữ TTL/tài nguyên; không bật worker, stack, preview hay gọi mạng trong lượt lập kế hoạch này.

## Scope A–E

### A. Domain model

Tái dùng `backend/app/models/content_planner.py`, `article.py`, evidence, draft review và measurement baseline.
Mỗi việc giữ workspace/site, intent, quyết định update/create/consolidate/defer/technical referral, Article link,
provenance/kỳ dữ liệu, mức đầy đủ và revision/hash được duyệt; không tạo enum trùng nghĩa có sẵn.
Mở rộng ledger pilot hiện hữu thành hạn mức chung theo tháng Việt Nam, có chiều workspace/provider/mục đích.
Bổ sung tối thiểu rate-card/version, FX/effective-from, reservation/attempt/receipt và audit điều chỉnh sau audit schema.
Knowledge public có URL, claim hỗ trợ, version, ngày kiểm, expiry, người có quyền duyệt và phạm vi sử dụng.
Source hết hạn hoặc thay version làm invalid review liên quan; tên người cụ thể và retention owner còn chờ cấu hình.

### B. Service / Engine

Một luồng: dữ liệu nội bộ → phân tích nhu cầu → audit corpus/intent → kế hoạch từ khóa → brief/context public
→ draft/ảnh → kiểm tra cục bộ + review revision → preview → xuất bản có quyền → baseline/comparison.
Allowlist context public được làm sạch; không nối nguyên response CDP vào prompt. Chặn prompt injection/URL tùy ý.
Quality kiểm source/claim, link, hình, HTML, duplication nội bộ, intent và kỹ thuật; fail không sinh lại vô hạn.
Knowledge hết hạn/thiếu thông tin sản phẩm chỉ block claim/draft phụ thuộc, không block toàn bộ planning.
Ảnh cần quyền sử dụng, alt, lưu bền, kiểm chữ/nhãn đúng; tái dùng ảnh phù hợp trước khi trả phí tạo mới.

### C. API contract

Tái dùng route planner, Article, GEO evaluations và measurement, không mở API song song.
Điểm audit: `backend/app/api/routes/content_planner.py`, `articles.py`, `ai_visibility.py`, `ga4.py`,
`backend/app/geo_evaluations/routes.py`, `backend/app/cdp/routes.py` và `service.py`.
Contract bổ sung được chốt từng mini-spec: server resolve workspace/actor, revision/hash và idempotency key;
readback receipt/revision sau ghi; 409 khi stale/conflict; lỗi an toàn, không lộ provider exception/raw data.
Không coi đề xuất contract là endpoint đã triển khai; audit cả bulk/background/CLI nội bộ app để tránh bypass cap.

### D. UI surfaces

Giữ **bố cục ba cột hiện tại**, không đổi sang tabs, không mở vòng thiết kế lại UX.
Mở rộng planner/editor/Measurement sẵn có bằng căn cứ, chi phí dự kiến/đã dùng, revision và điều kiện còn thiếu.
Thống nhất wording tiếng Việt tối thiểu với BA: “Chưa đủ dữ liệu”, “Cần duyệt lại”, “Chưa xác nhận”, “Đã xếp lịch”.
Không hiển thị “đã xuất bản” từ queued, “có tác động” từ prepared, hoặc “đã duyệt” từ quality score.
Đủ loading/empty/error/partial/stale/unknown/denied/conflict; keyboard/focus/mobile theo component hiện hữu.
Vai nghiệp vụ gọi **Người có quyền xuất bản**; mapping RBAC và danh tính cụ thể cấu hình sau, không tự gán user hiện tại.

### E. Tests

Mỗi slice có unit rule, integration DB/API, regression và live acceptance đúng phần cần chứng minh.
Không dùng mock provider để chứng nhận kết quả thật, hay SQLite tuần tự để chứng nhận race PostgreSQL.
Chỉ cập nhật bằng chứng test sau khi thực chạy; lượt này kiểm tài liệu, không chạy test ứng dụng.

## Audit Before Build

- Vocabulary/UX: phân biệt presence/mention/citation, unknown/zero, prepared/impact và queued/published.
- Data/permission: xác minh binding hai site, nguồn public, retention, RBAC, review hash và privacy boundary.
- State: audit tất cả đường generation/publish/schedule, stale review, retries và broker/DB uncertainty.
- Observability: inventory mọi paid sink, giá hiện hành và receipt; kiểm GET budget hiện chỉ pilot USD chưa bảo vệ legacy.
- Nguồn code ngân sách: `backend/app/services/aio_pilot_budget.py`, `backend/app/models/aio_pilot_budget.py`,
  `backend/migrations/002_aio_pilot_budget.py`, `backend/tests/test_aio_pilot_budget.py`.
- Audit generation/provider: `backend/app/services/content_engine.py`, `brief_generator.py`,
  `ai_visibility_service.py`, `backend/app/core/geo_engines.py`, `backend/app/api/routes/content_ai.py`.
- Audit publication: `publication_permission.py`, `publisher_service.py`, `news_publisher_service.py`,
  `backend/app/services/publish_scheduler.py`, `backend/app/api/routes/articles.py`, `backend/app/tasks.py`.
- Chỉ build gap đã xác nhận; đề xuất file mới/migration sau audit, không mặc định kiến trúc hiện tại đã thiếu mọi trường.

## ONE Design Choice — Mở rộng pipeline hiện hữu, gate theo bằng chứng

Chọn reuse Article/CPItem, review theo revision, evidence riêng tư, baseline/report đã lưu và ledger pilot mở rộng.
Không dựng hệ thống mới hoặc dùng một agent tự do từ CDP đến CMS: cách đó khó kiểm soát chi phí/quyền và khó đối soát.
Hai workspace tách dữ liệu và cohort; dùng chung policy/cap tổng, không sao chép evidence của net sang in.

### Ngân sách vận hành — phân bổ PROPOSED, không phải giá provider

| Nhóm API | VND/tháng đề xuất | Lý do |
|---|---:|---|
| Đo GEO nhiều engine | 350.000 | Mẫu câu cố định, lặp có chọn lọc; ưu tiên khả năng so sánh |
| Brief/viết/sửa có giới hạn | 250.000 | Tái dùng context và draft, tránh sinh lại toàn bài |
| Ảnh | 100.000 | Dùng asset đã có trước, chỉ tạo khi có nhu cầu rõ |
| Dữ liệu/search/analytics liên quan | 150.000 | SERP/grounding/BigQuery và nguồn có phí nếu phát sinh |
| Dự phòng phí/FX/sai lệch đối soát | 150.000 | Bảo vệ trần, không coi là tiền tự động được tiêu |
| **Tổng tất cả website** | **1.000.000** | **Hard cap người dùng đã chốt** |

Tỷ lệ net/in **70/30 là PROPOSED**, áp dụng phần chi có thể phân bổ cho site, chi chung phân bổ có audit;
không phải mức đã phê duyệt thực chi. Điều chỉnh cơ cấu được nhưng không vượt tổng và không lấy tiền site khác âm thầm.
Đề xuất tính cả phí invoice/VAT nếu có và chênh FX vào trần để tránh vượt; operator chốt cách tính ở finance gate
trước paid execution, không hỏi lại số ngân sách. Hosting loại trừ; GA4/GSC thường là API đọc nhưng vẫn audit billing,
quota, export/BigQuery/connector, không mặc định toàn chuỗi miễn phí.
Claude/Codex cho công việc kỹ thuật của developer mặc định thuộc quản lý engineering, không thuộc app API này.
Ledger chỉ kiểm soát paid sinks của app đã được wire; không tuyên bố kiểm soát platform SDK/CLI hay billed tools bên ngoài.

Giá và quota phải lấy rate-card provider hiện hành, mode, input/output token, search/grounding/image/tool fees,
cache và FX USD/VND do admin cấu hình có ngày hiệu lực, nguồn và lịch sử; không dùng giá trong comment làm tariff thật.
Quota khả dụng = phần tiền còn được phép tiêu / upper-bound chi phí một attempt đã kiểm; không hứa số call cố định.
Giới hạn tokens/request, output, tool/search count, ảnh và retries phải có trước preflight; không bound được thì block.
Không đủ cơ sở để hứa chạy đủ 50 câu × bốn engine hằng ngày trong 1 triệu; giảm cohort/tần suất theo chi phí thực.
OpenAI/Perplexity còn cần key phù hợp; thiếu key giữ blocked, không fallback hoặc dùng key ngoài scope.

Admission: transaction atomic giữ tiền từ **cap tổng + phân bổ site** trước gọi; fixed + settled + reserved không vượt cap.
Idempotency gắn logical action và payload; từng paid attempt/retry có reservation riêng, không xóa phí vì trùng nội dung.
Receipt có request ID, usage, rate/FX version; settle actual, chỉ release khi xác nhận không bị tính phí.
Timeout/unknown giữ reserve đến reconciliation, không tự giải phóng theo TTL; mỗi retry có cap/backoff và quyền dùng tiền.
Usage vượt estimate: giữ hold, block paid work liên quan, đối soát invoice và sửa estimator; không nâng cap tự động.
Ledger đối soát hóa đơn, chi thủ công/key dùng ngoài app phải nhập hoặc cô lập credential; chưa đủ coverage thì chưa chứng nhận hard cap.
Cảnh báo 50/80/100% tính cả committed reserve; 100% chặn call mới, thiếu số dư chặn ngay cả khi dưới 100%.
Theo tháng Asia/Ho_Chi_Minh; không reset hold chưa rõ khi sang tháng, không trừ hai lần receipt hoặc tự bù ngân sách tháng khác.

### Điều kiện tự động hóa sâu

| Mức | Hành vi | Điều kiện / quyền |
|---|---|---|
| L0 | Gợi ý thủ công, người chọn nhu cầu/nguồn | Có thể làm khi dữ liệu partial và nêu giới hạn |
| L1 | Tự đọc có lịch, phân tích deterministic, đề xuất plan | Binding/retention/RBAC/cap đọc đúng; không generation/publish |
| L2 | Tạo brief/draft/ảnh + local checks | Context public allowlist, budget admission, giới hạn số vòng; vẫn cần người duyệt |
| L3 | Lên lịch xuất bản revision đã duyệt | Opt-in riêng từng workspace, Người có quyền xuất bản, hash còn hiệu lực và worker an toàn |

L3 chưa được yêu cầu hiện tại cấp quyền vận hành tự động. Net flag true không thay opt-in hoặc review bài cụ thể;
in false tiếp tục giữ. Không suy từ quyền build đã giao thành quyền publish production mới.
L3 cần hysteresis: ngưỡng dừng/khôi phục tách biệt, thời gian ổn định, giới hạn bài/ngày, concurrency và kill switch;
con số chốt từ canary/capacity trước activation, không dùng điểm quality đơn lẻ để mở lại.
Full autopublish nội dung chưa review không nằm trong rollout; cập nhật rủi ro thấp có thể xét bằng policy tương lai,
không là mặc định và không miễn duyệt chuyên gia cho nhóm nội dung nhạy cảm.

### Roadmap ưu tiên — gate và rollback từng phase

Lịch minh họa: tuần 1–2 P0; tuần 2–3 P1; tuần 3–5 P2; tuần 5–6 P3; tuần 6–8 P4 nếu đủ gate;
P5 mở baseline sớm, chỉ so sánh sau publish/index và cửa sổ đủ dùng, có thể kéo sang ngày 90 hoặc muộn hơn.
Đây là thứ tự phụ thuộc và khả năng đội ngũ, không phải ET/deadline hay cam kết hoàn thành trong tám tuần.

| Phase / output và file dự kiến | Gate nghiệm thu / kiểm chứng | Rollback và rủi ro |
|---|---|---|
| **P0 Tracking + cost + failure correctness**: audit `ga4_service.py`, `gsc_command_center_service.py`, ledger/service/routes nêu trên; mini-spec `docs/MINI-SPEC-GENSEO-P0.md` (đề xuất) | Chốt event/session/order definitions; inventory mọi paid sink, budget race PostgreSQL, timeout/unknown, FX và invoice fixture; chưa đủ coverage thì paid automation đóng | Tắt paid jobs, giữ receipts/holds; không sửa tracking khi mới audit; rủi ro phí ngoài ledger |
| **P1 Needs + keyword plan hai site, net pilot trước**: planner model/routes, modal hiện hữu; `docs/GENSEO-P1-ACCEPTANCE.md` (đề xuất) | Intent/cohort riêng, phân biệt từ khóa quan sát/đề xuất, audit corpus/canonical; update/create/defer có căn cứ, không bịa volume/KD; readback đúng site | Dừng tạo item tự động, giữ evidence và bản thủ công; không xóa plan người khác; CDP blocked dùng nguồn còn hợp lệ |
| **P2 Brief/context/draft/ảnh/quality**: `content_engine.py`, `brief_generator.py`, `content_ai.py`, modal/editor; reuse M3 và review | Không CDP/PII leak, claim-source/expiry đạt, ảnh pending sửa, stale hash invalid; sửa đổi tối thiểu, bounded retries/cost; chuyên gia duyệt nhóm bắt buộc | Giữ revision trước, hủy readiness khi hash đổi; không phục hồi draft cũ đè bài user; factual/ảnh là rủi ro chính |
| **P3 Technical SEO + preview riêng tư**: Article/editor, publisher adapter thật, baseline; `docs/GENSEO-P3-ACCEPTANCE.md` (đề xuất) | Kiểm canonical/indexability/schema/link/CTA/media đúng nền tảng; preview có auth, noindex bổ sung; không đổi robots/canonical/public site tự động | Dừng/gỡ preview đúng TTL, giữ draft; revert patch có kiểm scope; không coi noindex là bảo vệ riêng tư |
| **P4 Schedule/worker an toàn**: `articles.py`, `tasks.py`, routing Celery/capability và legacy scheduler sau audit; `docs/GENSEO-P4-RUNBOOK.md` (đề xuất) | Audit backlog/Beat/APScheduler/direct paths; queue publish riêng, không thêm critical vào BL3; opt-in+review recheck lúc chạy; một canary được phép, CMS readback | Dừng dispatch/worker có scope, reconcile task ID/Article/CMS; không drain/purge backlog hay coi revoke là hoàn tác publication |
| **P5 GEO lặp kiểm soát + comparison**: GEO evaluations/reports, `measurement_baseline.py`, MeasurementPanel; `docs/GENSEO-P5-COMPARISON.md` (đề xuất) | Cohort/mode/locale khớp, unknown đúng, paid review cũng qua cap; post-window có thật và annotation; kết luận có độ phủ/giới hạn | Dừng scans trả phí, giữ baseline/report bất biến; không xóa kết quả bất lợi hoặc gán nguyên nhân tăng trưởng |

Mỗi phase tách mini-spec hẹp theo Playbook: Context/Goal/Constraints/Scope A–E/Audit/ONE Design/Test/Success.
Tên file mới ở trên là deliverable tương lai, không phải đã tồn tại; migration chọn sau audit head, thử sạch và upgrade trước áp dụng.
Không phase nào tự bật stack mới: dùng beta chuẩn đã đối chiếu inventory, DB/broker và owner; staging 12 giờ,
preview tối đa 4 giờ có watchdog/lệnh dừng và giới hạn tài nguyên; kết thúc thì dừng/gỡ route, không dùng restart loop.
P4 phải có backlog disposition và queue isolation đã review; nếu chưa có, scheduling vẫn unavailable dù net được phép xuất bản.

### Đo SEO/GEO và kinh doanh trung thực

Mỗi observation giữ engine/model/version, API hay consumer UI/SERP, web-grounding mode, locale/location,
ngày, prompt/cohort hash, branded/nonbrand, sources và `references_complete`; đổi mode không gộp so sánh.
OpenAI API trả lời không chứng minh ChatGPT Search UI; Gemini API không chứng minh Gemini UI grounded;
Perplexity API khác consumer UI; AIO qua SERP/scraped references cần ghi coverage và quyền sử dụng nguồn đo.
Mention rate chỉ trên mẫu có trạng thái mention xác định; citation rate chỉ trên mẫu citation xác định,
hiển thị cả known/unknown và coverage, URL/domain đã xác minh; AIO presence báo riêng, không quy zero từ thiếu reference.
Giữ bộ 30 net/20 in làm thư viện; chọn tập nhỏ theo khả năng trả phí, lặp đúng mode/cohort, không hứa visibility.

SEO ưu tiên nonbrand hợp sản phẩm: GSC clicks/impressions/CTR/position theo query/page cohort cố định,
brand dictionary có version, intent và annotation thay đổi nội dung/tracking/index/mùa vụ/chương trình bán hàng.
GSC click khác GA4 session; không chia key-event count/session rồi gọi đó là session conversion rate.
Tracking phải chốt event name/counting/dedup, session denominator, web stream/timezone/consent và `(not set)`.
Đơn hàng/doanh thu dùng hệ thống first-party/CRM đối soát làm nguồn chuẩn, phân biệt lead đủ điều kiện,
order paid/cancel/refund, gross/net/currency và attribution window; nối aggregate được phép, không raw PII sang AI.
Baseline chuẩn bị trước can thiệp; ghi publish/index time và cửa sổ đối chiếu tương đương (ví dụ 28 ngày khi đủ dữ liệu).
Có thể dùng cohort tham chiếu phù hợp, không gọi before/after là tác động nhân quả; không dựng ROI từ score/traffic.

## Test Plan / Design Test

- Unit: rate/FX rounding, worst-case token/tool fees, threshold, null coverage, source expiry, review hash và month boundary.
- Integration: PostgreSQL concurrent reserve tổng hai site, retries/idempotency conflict, actual settle/unknown timeout,
  readback DB/API, reconciliation lặp; phát hiện call legacy chưa được gate thì nghiệm thu cap thất bại.
- Privacy/RBAC: cross-workspace/object/link, legacy NULL, actor giả, prompt injection, raw CDP vào prompt/log/export,
  nguồn hết hạn và retention cleanup; không có policy provider thì không gửi dữ liệu đó.
- Publication: review stale sau edit, đổi source/ảnh, revoked permission, worker mất, dispatch/commit unknown,
  timezone, duplicate schedule, queue trộn/backlog và đường APScheduler bypass; không blind retry.
- UI regression: ba cột giữ nguyên, wording BA duyệt, partial/error/conflict và không báo publish/impact sai.
- Live về sau: test đích staging thực đã xác minh, canary một bài được phép, đọc lại CMS và lưu bằng chứng;
  suite local không thay thế E2E, không dùng kế hoạch này để tự publish production.
- Sau từng slice chạy suite liên quan, lint/build phù hợp và migration sạch/upgrade nếu có; ghi log thật,
  cập nhật docs contract/ARCH/feature ở lượt triển khai, không sửa chúng trong lượt PLAN ONLY.

## Success Criteria / P0 backlog đầu tiên

Masterplan đạt khi hai site có thứ tự triển khai, cap tổng giải thích được, boundary privacy/publication rõ,
phase nào cũng có output/gate/rollback và không tuyên bố live mới. Thành công sản phẩm cần bằng chứng sau triển khai.
Slice tiếp theo là **budget audit + kế hoạch đọc định nghĩa GA4**, chưa generation, chưa gọi provider trả phí:

1. Lập inventory paid sinks/credentials scope và gap ledger tổng; đọc rate config đã làm sạch, không dump secret.
2. Soạn rate/FX/fee policy và test reservation race, unknown/retry; chưa kích hoạt ngân sách hay paid jobs.
3. Chuẩn bị read-only checklist event/key-event/counting/stream của từng site; live read chỉ ở lượt được giao triển khai.
4. Ghi dependency: nguồn sản phẩm/giá/chính sách ở đâu, người review chuyên môn, retention owner và RBAC publisher.
5. Đóng mini-spec P0 với bằng chứng audit; ưu tiên sửa failure correctness đã xác nhận trước thêm tính năng.

Quyết định còn **PROPOSED**: cơ cấu 350/250/100/150/150 nghìn, net/in 70/30, cách tính VAT/FX/phí invoice,
quota và lịch scan, hysteresis/canary limits, mapping RBAC/retention và policy L3. Không có câu hỏi ngân sách mới.
Các dependency này chặn đúng paid/draft/publish gate liên quan; không ngăn lập plan hoặc phân tích deterministic.
Rủi ro lớn nhất: cap chưa phủ legacy/provider billing, tracking chưa định nghĩa đúng, ảnh/fact chưa duyệt,
worker/backlog chưa cô lập và nhầm API visibility với consumer visibility; không khắc phục bằng tăng tiền/tự mở quyền.
