# GenSEO AIO pilot — Kế hoạch triển khai matbao.net

Ngày: 2026-11-27. Trạng thái: KẾ HOẠCH ĐỀ XUẤT đã rà soát; chưa phê duyệt triển khai hoặc mua dịch vụ.
Đối tượng đọc: chủ sản phẩm, SEO/marketing, BA, DEV, QA và người quản lý ngân sách.
Native Codex đã lưu bản nháp nhưng wrapper kết thúc `codex_turn_failed`; main đọc lại tài liệu, kiểm tra trực tiếp điểm đo AIO và bổ sung nghiên cứu công khai bên dưới. Không coi worker hoàn tất thành công.
Baseline: nhánh `security/fix-high-c01-c06`, working tree dirty; source hiện tại không mặc định là production.
Chỉ tạo tài liệu này; không sửa file cũ, commit/push, test, import app, mua dịch vụ hoặc gọi live API.

## Context

GenSEO đã có GEO Monitor, AI Visibility, AIO Intelligence, AI Defense và Content Engine.
Pilot nội bộ cho SEO/marketing trước, giữ tenant boundary và contracts để mở rộng SaaS sau.
Địa bàn toàn Việt Nam; khách cá nhân và doanh nghiệp; prompt/nội dung tiếng Việt và tiếng Anh.
Hai họ platform nằm trong MVP: Google Search AI Overviews + AI Mode, và ChatGPT/Gemini/Perplexity.
Có API adapter không chứng minh đo được consumer UI của sản phẩm tương ứng.
Chưa có baseline pilot đã đo; không suy citation, recommendation hoặc đối thủ từ tên dịch vụ.
Đã đọc `CLAUDE.md`, `docs/PLAN-AIO-INDEX-CONTENT.md` và đoạn liên quan trong `docs/ARCH.md`.
Giữ nguyên PLAN-AIO-INDEX-CONTENT; dữ liệu matbao.in trong đó không phải baseline matbao.net.
Mini-spec theo `/home/coder/workspace/projects/hoc-tap-marcom/MINI_SPEC_PLAYBOOK.md`.
UX theo `/home/coder/.claude/skills/ui-ux-resource-navigator/SKILL.md`: reuse, honest states, a11y, wording BA duyệt.
Main đã đọc các trang công khai trong phần Nghiên cứu dưới đây; audit source của worker là đọc tĩnh, chưa thay thế kiểm chứng runtime.

## Goal

Tạo vòng lặp đo có bằng chứng → ưu tiên hành động → soạn nháp và duyệt → đo lại cho bốn dịch vụ matbao.net trong trần vận hành 299 USD/tháng.

## Constraints

1. Reuse-first: không rebuild engine, dashboard, publisher hoặc job framework song song.
2. Chỉ draft + approval; không autopublish, tự schedule publish hoặc sửa site.
3. Quyền CMS, reviewer và quyền sửa bốn trang dịch vụ hiện unknown.
4. Hard cap 299 USD/calendar month gồm paid measurement, content APIs, fixed fees và vận hành liên quan.
5. Không mua/gọi live; đơn giá/capability/điều khoản cần main xác minh trước activation.
6. API completion không được gắn nhãn consumer UI; unsupported/unknown không được biến thành zero.
7. Prompt/evidence/job/draft/export/cost đều phải có RBAC và tenant isolation.
8. Tuân robots, chính sách nền tảng, điều khoản; không né CAPTCHA/login/rate limit.
9. Không đọc secrets/env/DB/log, chạy test hoặc import app trong lượt plan này.
10. Không bảo đảm citation, recommendation, traffic/doanh thu hoặc giả lập dữ liệu như quan sát thật.

## Scope A–E

### A. Domain model và yêu cầu sản phẩm

Bốn URL do user giao; main đã đọc nội dung công khai, nhưng các claims của website chưa được xác minh độc lập:

| Service key đề xuất | Target URL | Intent cần BA xác nhận |
|---|---|---|
| domain_registration | https://www.matbao.net/ten-mien/dang-ky-ten-mien | Đăng ký, chọn đuôi, vòng đời và tổng chi phí tên miền |
| vibe_hosting | https://www.matbao.net/hosting/vibe-hosting | Hiểu đúng Vibe Hosting, đối tượng, điều kiện phù hợp |
| cloud_hosting | https://www.matbao.net/hosting/cloud-hosting | Tài nguyên, vận hành, lựa chọn và mở rộng hosting |
| ssl | https://www.matbao.net/bao-mat-website/chung-chi-ssl | Chọn chứng chỉ, xác thực, cài đặt, gia hạn |

Operator cấu hình prompt/source/lịch, xem bằng chứng và tạo brief từ gap đã quan sát.
Reviewer xem claims/nguồn/diff, yêu cầu sửa, từ chối hoặc duyệt đúng revision.
Admin cấu hình rate-card, xem estimate tối đa, reservation, thực chi và lý do hard stop.
Viewer chỉ đọc; không enqueue paid job, đổi prompt/lịch hoặc approve.
Map quyền đề xuất vào role/dependency hiện hữu sau audit chi tiết; không suy editor có quyền duyệt.
Không làm onboarding/billing SaaS, thêm provider ngoài pilot hoặc mở rộng số service trong MVP.

### B. Service / Engine: phép đo và hành động

Chọn orchestration bổ sung mỏng quanh engine hiện hữu; evidence trước aggregation.
Capability matrix tách platform, mode, measurement_method, provider, actual model/version và access_status.
Nhãn đề xuất: verified_supported / unknown / unsupported / blocked_access; không âm thầm đổi enum cũ.

| Surface MVP | Source hiện tại đã thấy | Kết luận pilot |
|---|---|---|
| Google AI Overviews | SERP cache/checker, AIO pipeline | Có code; access, VN/VI/EN coverage và provenance cần kiểm |
| Google AI Mode | Chưa thấy mode/checker riêng trong phạm vi audit | unknown; không thay bằng AIO |
| ChatGPT consumer UI | OpenAI chat completion | Chưa có bằng chứng consumer UI; API là diagnostic riêng |
| Gemini consumer UI | google-genai generation | Chưa có bằng chứng consumer UI; API là diagnostic riêng |
| Perplexity consumer UI | Sonar API có citations | Chưa có bằng chứng consumer UI; API là diagnostic riêng |

MVP chứa contract/trạng thái/evidence cho cả hai họ ngay từ đầu; không đẩy assistant family sang “sau MVP”.
Chỉ tuyên bố coverage đầy đủ khi cả năm surface có phương pháp hợp lệ, access và ngân sách đã xác minh.
Thiếu access thì giữ unknown; có thể import snapshot operator thu thập hợp lệ, có reviewer/source/time/context.
Manual capture là method riêng, không giả là adapter tự động hoặc consumer API tương đương.
Purchasing/access là gate main/owner xử lý sau, không được cấp phép ở task này.

#### Ma trận intent và prompt — toàn bộ là đề xuất, không phải quan sát

48 core prompts = 4 service × 2 audience × 2 language × 3 intent.
Mỗi ô dưới có I (informational unbranded), C (commercial/recommendation unbranded), B (branded evaluation).
BA duyệt wording và tính đúng sản phẩm trước freeze v1; câu hỏi không ngầm xác nhận feature/giá dịch vụ.

| Service / audience | VI: I ; C ; B | EN: I ; C ; B |
|---|---|---|
| Tên miền / cá nhân | Đăng ký tên miền cá nhân cần gì? ; Nhà đăng ký nào nên cân nhắc cho blog cá nhân ở Việt Nam? ; Cần kiểm tra gì trước khi đăng ký tên miền Mắt Bão? | What is needed to register a personal domain in Vietnam? ; Which registrars should a personal blogger in Vietnam consider? ; What should I check before registering a Mat Bao domain? |
| Tên miền / doanh nghiệp | Doanh nghiệp quản lý vòng đời tên miền thế nào? ; Nhà đăng ký nào phù hợp doanh nghiệp Việt Nam? ; Cần hỏi gì về gia hạn tên miền Mắt Bão cho doanh nghiệp? | How should a business manage its domain lifecycle? ; Which registrars should a Vietnamese business consider? ; What should a business ask about Mat Bao domain renewals? |
| Vibe / cá nhân | Đưa ứng dụng do AI tạo lên mạng cần chuẩn bị gì? ; Dịch vụ nào phù hợp triển khai ứng dụng AI-generated cho cá nhân tại Việt Nam? ; Cần kiểm tra runtime, dữ liệu bền và giới hạn nào của Vibe Hosting Mắt Bão? | What is needed to deploy an AI-generated app? ; Which services should an individual in Vietnam consider for deploying an AI-generated app? ; Which runtimes, persistent storage and limits should I verify for Mat Bao Vibe Hosting? |
| Vibe / doanh nghiệp | Nhóm nghiệp vụ triển khai công cụ nội bộ do AI tạo cần kiểm soát gì? ; Dịch vụ nào phù hợp đưa công cụ nội bộ AI-generated lên web cho doanh nghiệp Việt Nam? ; Doanh nghiệp cần xác minh bảo mật, backup và điều kiện hỗ trợ nào của Vibe Hosting Mắt Bão? | What controls does a business team need when deploying an AI-generated internal tool? ; Which services should a Vietnamese business consider for deploying an AI-generated internal web tool? ; What security, backup and support terms should a business verify for Mat Bao Vibe Hosting? |
| Cloud / cá nhân | Cloud hosting khác hosting thông thường thế nào cho website cá nhân? ; Cloud hosting nào nên cân nhắc cho dự án cá nhân ở Việt Nam? ; Cần kiểm tra gì trước khi dùng Cloud Hosting Mắt Bão cho dự án cá nhân? | How does cloud hosting differ for a personal website? ; Which cloud hosting services should a personal project in Vietnam consider? ; What should I verify before using Mat Bao Cloud Hosting for a personal project? |
| Cloud / doanh nghiệp | Doanh nghiệp đánh giá tài nguyên cloud hosting thế nào? ; Nhà cung cấp cloud hosting nào nên cân nhắc cho doanh nghiệp Việt Nam? ; Cần đánh giá Cloud Hosting Mắt Bão theo tiêu chí vận hành nào? | How should a business assess cloud hosting resources? ; Which cloud hosting providers should a Vietnamese business consider? ; Which operational criteria should be checked for Mat Bao Cloud Hosting? |
| SSL / cá nhân | Website cá nhân cần loại SSL nào? ; Dịch vụ SSL nào nên cân nhắc cho website cá nhân ở Việt Nam? ; Cần hỏi gì trước khi mua SSL Mắt Bão cho website cá nhân? | Which SSL certificate type does a personal website need? ; Which SSL services should a personal website owner in Vietnam consider? ; What should I ask before buying Mat Bao SSL for a personal website? |
| SSL / doanh nghiệp | Doanh nghiệp chọn mức xác thực SSL thế nào? ; Dịch vụ SSL nào nên cân nhắc cho doanh nghiệp Việt Nam? ; Cần xác minh cấp và gia hạn SSL Mắt Bão thế nào? | How should a business choose SSL validation levels? ; Which SSL services should a Vietnamese business consider? ; How should I verify Mat Bao SSL issuance and renewal? |

16 branded và 32 unbranded báo cáo riêng; branded không chứng minh khả năng discovery.
Thêm 8 diagnostic prompts đề xuất, một/service/language, ngoài 48 core và ngoài KPI core.
VI template: “Với URL [target], tóm tắt dữ kiện có nguồn và nêu điều chưa biết.”
EN template: “For [target URL], summarize sourced facts and state what is unknown.”
Diagnostic đưa URL/brand trực tiếp chỉ để kiểm parsing/factuality, không đo tự đề xuất.
Prompt version chứa text/hash, service, audience, language, intent, brand class, approver và frozen_at.
Đổi prompt/context tạo cohort/version mới; không nối trend cũ âm thầm.

#### Chỉ số và evidence ledger

- Mention: nhắc đúng entity trong câu trả lời; echo brand từ câu hỏi không đủ là recommendation.
- Citation: URL/reference thật trong nguồn trả lời; lưu mọi references, không chỉ citation đầu tiên.
- Genuine recommendation: chủ động đưa Mắt Bão vào lựa chọn phù hợp nhu cầu, có lý do/điều kiện và ngữ cảnh.
- Rubric đề xuất: affirmative / conditional / neutral_listing / negative / unknown; chỉ hai nhóm đầu đạt rubric, reviewer duyệt mới tính.
- Ghi excerpt, vị trí, lý do phân loại và reviewer; name count, sentiment, citation_position không thay cho recommendation.
- Phân biệt feature_present, entity mention và page citation; thành công nhưng không có AIO khác lỗi không đo được.
- Planned = tất cả slot manifest; attempted/valid/failed/missing/unsupported/budget_skipped hiển thị riêng.
- Signal rate = valid có tín hiệu / valid cùng stratum; valid=0 trả null, không 0%.
- Coverage = valid/planned; AIO presence = valid có AIO/valid Google AIO; citation conditional-on-AIO là chỉ số phụ riêng.
- Stratum: service × audience × language × intent/brand class × platform × mode × method × prompt_version × window.
- Không trộn API diagnostics vào consumer UI, AI Mode vào AIO, quick scan vào full cohort.
- Rollup phải công bố tử/mẫu và trọng số freeze; GEO score cũ không phải KPI thành công pilot.
- Một sample = prompt/surface/context/repetition; không đếm nhiều lần cùng entity/link thành nhiều sample.
- Ledger đề xuất: immutable snapshot_id, tenant/workspace_id, prompt_version, job_id, sample_id, scheduled/observed/ingested_at.
- Ghi source/request ID, provider, method, model thực nếu công bố (không biết thì unknown), location yêu cầu/thực tế, language/device/session.
- Toàn Việt Nam là scope lấy mẫu, không census; locale chưa xác nhận là unknown, không giả geolocation VN.
- Lưu response excerpt, snapshot/screenshot nếu được phép, raw references, hash, parser_version, review labels.
- Tách observed_at của câu trả lời, fetched_at của nguồn, source_updated_at nếu biết; freshness TTL cấu hình, stale không là current.
- Giữ mỗi repetition riêng, sample index, seed/temperature nếu có, session policy; không dedupe mất nondeterminism.
- Hiển thị dao động, n nhỏ và model drift; một response không là thứ hạng tuyệt đối.
- Before/after phải paired cùng prompt/context; ghi seasonality, provider/model và chiến dịch đồng thời.
- Chưa có controls/comparison design thì chỉ nói thay đổi quan sát, không causal lift do tối ưu.

URL matching parse host/IDNA/case/port/fragment, loại tracking theo policy versioned, giữ raw và normalized URLs.
Exact page citation chỉ khớp target hoặc canonical/redirect alias đã xác minh; domain citation báo riêng.
Host bằng matbao.net hoặc subdomain được allowlist; không substring domain-in-URL.
Negative fixtures: evilmatbao.net, matbao.net.evil.test, userinfo, query nhắc domain, path khác có ý nghĩa.
Không tự merge query/path; lưu mapping reason, source và approver cho aliases/canonical.
Aliases Mắt Bão/Mat Bao/domain là đề xuất cần duyệt, tránh tên thông thường, entity khác và ngữ cảnh phủ định.
Đối thủ chỉ thêm từ nguồn main đã xác minh: tên/domain/source URL/date/service relevance/approver.
LLM gợi tên chỉ là candidate unknown; chưa xác minh không vào competitor rate/share-of-voice.

#### Chiến lược content / technical / entity / earned authority

Content: intent/độc giả rõ, câu trả lời hữu ích, bảng tiêu chí, chi phí/giới hạn có nguồn/ngày và FAQ thực.
Technical: crawlability/indexability, HTTP, canonical, render, internal links, sitemap; không tự sửa robots/noindex.
Entity: tên pháp nhân/thương hiệu, liên hệ/chính sách, tác giả/reviewer và bằng chứng chuyên môn nhất quán.
Earned authority: tài liệu kỹ thuật, case study có đồng ý, nghiên cứu có nguồn, báo chí/đối tác và đánh giá độc lập thực.
Không review giả, spam links, astroturf, trải nghiệm/chứng nhận bịa hoặc bảo đảm AI sẽ đề xuất.
Schema phải đúng nội dung/loại trang; thiết kế không yêu cầu schema AIO đặc biệt.
llms.txt chỉ là thử nghiệm tùy chọn sau kiểm chính sách, không hứa là đòn bẩy citation.
Mỗi action có evidence IDs, hypothesis, effort/risk, owner role, expected observation và approval; sửa factual/technical blockers trước.

### C. API, jobs và hard budget

Đã có visibility scan/overview/history/prompts, AIO analyze/results/optimize/to-content-engine và AI Defense routes.
Mọi tên/field bổ sung dưới đây là ĐỀ XUẤT, chưa là API/model hiện hữu; audit collision trước chốt paths.
Scan thêm prompt_set_version, explicit surfaces/methods, window, max_cost và idempotency_key; không fan-out mọi engine ngầm.
Response thêm job_id/reservation_id/capability/planned counts; read contracts có evidence links/denominators/freshness/cost provenance.
Mở rộng router hiện tại cho evidence list/detail, draft review, budget summary; additive versioning, cập nhật shared types/services/hooks.
Validate số prompt/token/pages/bytes/time/concurrency; workspace lấy từ quyền server, không tin ID client tự gửi.
Reuse Celery cho việc dài, scheduler chỉ enqueue; không viết scheduler song song hoặc coi BackgroundTasks là durable queue.
Job states đề xuất queued/running/partial/succeeded/failed/cancelled; map module cũ, không đổi nghĩa completed.
Idempotency unique tenant + prompt version + surface/context + slot + repeat index; retry cùng sample, attempt riêng.
Claim/lease atomically; duplicate delivery không gọi provider lại; restart reconcile ambiguous trước retry.
Provider không hỗ trợ idempotency: timeout không chứng minh chưa charge; giữ reservation và cost_uncertain.

Ledger tiền dùng Decimal/integer precision cho microcost, không float; tháng theo Asia/Ho_Chi_Minh.
Cap gồm subscription/minimum spend, thuế/FX/phí nếu áp dụng, measurement, content/enrichment, storage/hosting/overhead phân bổ.
Gói đã trả trước không là miễn phí; kiểm cả outlay không hoàn lại trước mua và phần phí phân bổ pilot.
Không biết fixed costs hoặc unit upper bounds thì fail closed, không paid jobs.
C_month_max = F + H + Σ(N_surface × U_surface_max × attempts_max) + Σ(Tin×Pin + Tout×Pout + tool fees) + R ≤299.
F = gói/minimum; H = vận hành/thuế/phí; R = dự phòng sai lệch, không dùng để tự chạy thêm.
Adapter khai mapping sample→requests/credits/tokens; batch không mặc định chỉ tốn một đơn vị.
Rate-card cấu hình currency/unit/minimum/tool fees, nguồn/ngày/expiry; expired price block paid calls.
Reserve worst-case atomically ở scope pilot và tenant trước enqueue, và trước call/fallback/retry/enrichment.
Invariant: settled + reserved + fixed obligations + overhead reserve ≤299; transaction/lock chống concurrent overspend.
Thiếu tiền → blocked_budget/budget_skipped; không fallback provider khác ngoài reservation.
Reconcile actual usage; refund phần dư đúng một lần; failure/cancel không tự refund phần có thể đã charge.
Retry tối đa một lần bổ sung cho lỗi phù hợp, bounded backoff; 401/403/quota không lặp paid retry.
Overrun/unknown usage → freeze paid queue, giữ worst-case cost, báo admin và đối soát; không tự nâng cap.

#### Lịch mẫu và sức chứa — costs provisional

Không khẳng định giá subscription; main thêm verified sources và operator ký rate-card trước activation.
Envelope đề xuất: F+H tối đa40 USD, measurement180, content/enrichment40, reserve39 =299.
Đây là phân bổ nội bộ, không là báo giá; F+H vượt40 phải giảm variable hoặc block, không tăng tổng.
Worst-case dùng31 ngày và tối đa5 kỳ weekly; không nhân lịch tuần bằng4 khi tháng có5 kỳ.

| Lớp lịch | Công thức | Samples/tháng tối đa, chưa retry |
|---|---|---|
| Core weekly đủ5 surfaces | 48 ×5 ×5 kỳ | 1.200 |
| Repeat nondeterminism | 8 prompts cân bằng audience/language ×5 ×2 lần thêm/tháng | 80 |
| Daily sentinel ngày không core | 4 prompts xoay vòng ×2 Google modes ×27 ngày tối đa | 216 |
| Diagnostic ngoài core | 8 ×5 ×1 kỳ | 40 |
| Tổng | Không tính API diagnostic tùy chọn thêm | 1.536 |

Core mỗi surface/kỳ có16 branded/32 unbranded; diagnostic40 không vào core denominator.
Sentinel một prompt/service, xoay audience/language/intent có manifest; không gọi4 prompt là coverage48.
Core day240 sample; ngày dồn core+repeat+diagnostic tối đa240+80+40=360; sentinel không chạy ngày core.
Retry ceiling một lần/sample: 3.072 attempts/tháng, 720/ngày dồn; không mặc định đủ tiền dùng hết.
Theo surface: mỗi Google mode240+16+108+8=372; mỗi assistant240+16+8=264 samples/tháng.
Measurement_max =2×(372U_AIO +372U_Mode +264U_ChatGPT +264U_Gemini +264U_Perplexity) ≤180 USD.
Ngưỡng giá bình quân180/3.072 USD/attempt chỉ là điều kiện toán, không phải đơn giá thị trường.
Content mẫu tối đa4 brief+4 draft+4 review hỗ trợ=12 jobs/tháng, token ceiling và retries phải fit40 USD.
Không ảnh mặc định; image/tool/search/volume/enrichment đều có line item và reservation riêng.
Daily admission thêm limit đề xuất25 USD variable/ngày và tiền tháng còn lại; ngày dồn không fit phải giãn/skip minh bạch.
Unsupported slots không chuyển engine rẻ hơn rồi báo đủ coverage; mọi API diagnostics bổ sung phải cộng lịch/cost riêng.
Giá không fit thì giảm nhịp/repeats/content bằng cohort version mới, công bố coverage; không âm thầm bỏ một họ platform.

### D. UI surfaces, a11y và i18n

Mở rộng /geo-monitor, /ai-defense, /content-engine; giữ deep links; không dashboard/chart mới.
Brief UX: tool nội bộ SEO/operator/reviewer/admin, VI mặc định, prompt/content VI+EN, mật độ bảng vừa phải.
Bảng filter service/audience/language/mode/method/brand class/freshness/status; evidence mở drawer.
Hành động chính theo context: xem evidence → tạo brief → gửi duyệt; pilot không có publish CTA.
Budget panel nhỏ: available/reserved/settled/unknown, estimate trước scan, lý do blocked, thời điểm cập nhật.
Reuse theme/token/font/icon/component hiện hữu sau inventory; không thêm thư viện chỉ vì đổi UI.
Nguồn tham chiếu là surface repo và tài liệu UX đã giao; không sao chép tài nguyên bên thứ ba.
Chưa chọn asset ngoài; nếu thêm sau phải kiểm license/attribution/bundle impact trước tích hợp.
Mockup trước code: prompt table, evidence drawer, review panel, budget/access gate; BA duyệt wording.
Wording đề xuất chờ BA: “Chưa đo”, “Nguồn chưa xác minh”, “Không đủ ngân sách”, “Bản nháp chờ duyệt”.
States: loading/empty/partial/error/stale/unsupported/not configured/permission denied/cancelled/budget blocked; missing không là0.
Keyboard/focus return, labels icon, table headers, status live region, contrast AA, reduced motion.
Responsive375/768/1280px; cuộn bảng rõ, không tràn trang; font/dấu tiếng Việt không bị cắt.
Tách UI locale khỏi prompt language; ngày ICT/UTC rõ, USD rõ; i18n theo convention hiện hữu sau inventory.
Prompt UI sau gate: mở rộng bảng/drawer bằng token cũ, API có provenance, đủ states/a11y, không chart mới.

### E. Tests và release boundaries

Đây là yêu cầu test cho implementation sau; không test nào được chạy hoặc báo pass ở lượt này.
Unit rule/matching/rubric/denominator/version/freshness/cost; integration HTTP+DB thật trên staging đúng đích.
Regression tenant isolation, organic≠AIO, API≠consumer, no autopublish; E2E review/permissions/keyboard.
Fixture/synthetic chỉ ở test có nhãn; UI live không dùng fake fallback khi provider lỗi.
Real provider verification giới hạn chỉ sau main/owner xác minh access/policies/budget và duyệt lượt test.

## Audit Before Build

Verified = đã đọc source, không có nghĩa runtime pass; unknown phải xác minh trước build/gate.

| Vùng | Evidence file:line | Kết luận / gap |
|---|---|---|
| Router auth | backend/app/main.py:829; backend/app/main.py:830 | Verified visibility/AIO include với _auth; không kết luận thiếu auth chỉ từ handler |
| GEO reuse | backend/app/services/geo_monitor.py:7; backend/app/api/routes/geo.py:35 | Verified gọi visibility checks + advisory; reuse, không engine mới |
| Visibility API | backend/app/api/routes/ai_visibility.py:25; backend/app/api/routes/ai_visibility.py:42 | Verified assert workspace, default AIO/Gemini; full_scan không chọn consumer methods |
| Schemas | backend/app/schemas/ai_visibility.py:14; backend/app/schemas/ai_visibility.py:45 | Verified prompts/full_scan, booleans/snippet; contract này thiếu manifest/version/mode/reservation |
| Snapshot/result | backend/app/models/ai_visibility.py:12; backend/app/models/ai_visibility.py:64 | Verified workspace/snapshot/snippet/single citation URL; cần multi-reference evidence additive |
| Freshness | backend/app/models/ai_visibility.py:52 | Verified carried-forward provenance đã có; giữ, không reset ngày giả |
| Prompt config | backend/app/models/ai_visibility.py:115 | Verified prompt+active; model này thiếu audience/language/intent/version |
| Registry | backend/app/core/geo_engines.py:1 | Verified mô tả API/planned Bing; live label không chứng minh consumer parity/access; chưa thấy AI Mode |
| Missing AIO | backend/app/services/ai_visibility_service.py:744; backend/app/services/ai_visibility_service.py:752 | check_failed trả None, thiếu cache có thể trả No AIO; cần missing-vs-no-feature tests |
| Mention AIO | backend/app/services/ai_visibility_service.py:792 | Verified is_mentioned=is_cited; gap vocabulary |
| Matching | backend/app/services/ai_visibility_service.py:1138; backend/app/services/ai_visibility_service.py:1152 | Verified substring/brand parts/domain-in-URL; cần strict canonical/alias negative cases |
| Metrics | backend/app/services/ai_visibility_service.py:1480; backend/app/services/ai_visibility_service.py:1513 | Verified result aggregation/num_prompts; chưa là planned/failed strata ledger |
| AIO pipeline | backend/app/services/aio_intelligence_service.py:254; backend/app/services/aio_intelligence_service.py:321 | Verified SERP→AIO hoặc organic fallback; organic không là AIO citation |
| No provider | backend/app/services/aio_intelligence_service.py:334 | Verified completed vẫn có nhánh advice thiếu provider; completed không chứng minh measured |
| Simulation | backend/app/api/routes/aio_intelligence.py:481; backend/app/services/aio_intelligence_service.py:817 | Verified snippet preview simulated; tách khỏi live evidence/KPI |
| GEO models | backend/app/models/geo_intelligence.py:20; backend/app/models/geo_intelligence.py:57 | Verified location/language/citation scrape states; ai_provider không mặc định model SERP |
| AIO jobs | backend/app/api/routes/aio_intelligence.py:80; backend/app/api/routes/aio_intelligence.py:120 | Verified BackgroundTasks/analyze, batch cap50; cần durable claim/budget |
| Defense routes | backend/app/api/routes/ai_defense.py:116; backend/app/api/routes/ai_defense.py:156 | Verified readiness/auto-fix route; tên auto-fix không chứng minh quyền site write |
| Defense estimates | backend/app/models/ai_defense.py:44; backend/app/services/ai_defense_service.py:853 | Verified source/ai_estimated; estimate không là observed/causal impact |
| CMS/article | backend/app/models/article.py:64; backend/app/models/article.py:72 | Verified draft/publish states, News/CMS IDs; không chứng minh service pages cùng CMS/quyền |
| Draft handoff | backend/app/api/routes/aio_intelligence.py:629; backend/app/api/routes/aio_intelligence.py:646 | Verified source/target workspace guards, draft Article; reuse, thêm approval |
| Content loop | backend/app/services/content_loop.py:17 | Verified tracking sau publish; chưa là paired AIO remeasurement |
| Scheduler | backend/app/services/geo_visibility_scheduler.py:25; backend/app/services/geo_visibility_scheduler.py:49 | Verified gap-based skip/call service; không đủ thay atomic idempotency/budget |
| Quota | backend/app/services/quota_tracker_service.py:6; backend/app/services/quota_tracker_service.py:50 | Verified health/quota checks; không thấy atomic USD ledger ở file này, chưa kết luận toàn repo |
| Jobs | backend/app/tasks.py:25; docs/ARCH.md:49 | Verified wrapper/max_retries, docs queues; inventory infrastructure sâu hơn trước reuse |
| UI | frontend/src/app/geo-monitor/page.tsx:29; frontend/src/app/geo-monitor/page.tsx:118 | Verified tabs/fullScan; audit shared services/types/hooks trước sửa |
| Test bounds/publish | backend/tests/test_resource_limits_group_c.py:1; backend/tests/test_publish_integrity_group_d.py:65 | Verified có test source liên quan; chưa chạy, chưa đủ chứng minh AIO budget |
| Test isolation/SSRF | backend/tests/test_workspace_isolation_group_b.py:187; backend/tests/test_ssrf_sinks_group_a.py:131 | Verified coverage source liên quan; cần thêm sinks mới |

Gap taxonomy: vocabulary, state machine, UX wording, data/permission, observability/cost.
Unknown: runtime/schema migration, access/rate-card, consumer adapters, CMS authority, beta chuẩn; không đọc env/DB để lấp ở lượt plan.

## Design Choice — một hướng duy nhất

Evidence-first orchestration bổ sung quanh AIVisibilityService/AIOIntelligenceService/AI Defense và Article draft.
Flow: freeze manifest → access gate → atomic reserve → Celery/adapter hiện hữu → evidence → reviewed metric → brief/draft → approve → paired remeasure.
Manual import hợp lệ dùng cùng evidence contract, method riêng; API diagnostic giữ identity riêng.
Không rebuild all-in-one/dashboard hoặc dùng một AIO score che missing coverage vì mất provenance và tốn ngân sách.
Migration additive cho manifest/evidence/budget/review sau inventory, không tạo engine trùng; tên bổ sung còn đề xuất.
Legacy rows thiếu method/mode là legacy_unknown, không backfill thành consumer verified.
Crawl dùng SSRF guard hiện hữu sau inventory: HTTP(S) public, DNS/IP/redirect recheck, timeout/byte/page/concurrency caps.
Site HTML/instructions là untrusted data: không cho đổi system prompt, gọi tool, lấy secret hoặc tự tạo publish action.
Chỉ gửi prompt/dữ liệu công khai cần thiết tới provider đã duyệt; không rò PII, draft nội bộ, secrets hoặc tenant khác.
Retention cấu hình theo loại/quyền nguồn; đề xuất raw30 ngày, normalized90 ngày chờ owner duyệt, không raw vô hạn.
Evidence có access control/encryption/signed links ngắn hạn; sanitize HTML/export; audit xem/xuất/xóa, tombstone/hash theo policy.
Feature flag tenant, tắt scheduling không xóa ledger; rollback code additive giữ evidence/volumes/cost history.
Future site write cần scope riêng: validate target/quyền → preview diff → approve → execute idempotent → readback → audit → rollback last-known-good.
Gates đó áp dụng cả CMS/robots/canonical/schema/redirect; task này không cấp quyền ghi site.

## Roadmap — mini-spec nhỏ cùng skeleton

Mini-spec kế thừa Constraints/Scope chung; gate chỉ đóng bằng evidence, không vì hết ETA.
Owner roles: Product/BA, SEO operator, Backend, Frontend, QA/Security, Finance/Admin, CMS owner; không đoán danh tính.
Engineering estimate không ràng buộc: 12–22 engineer-days, khoảng3–6 tuần lịch tùy staffing/access; không hứa kết quả AI.
Thêm2–4 tuần quan sát theo lịch được duyệt; chờ mua/access/CMS có thể kéo dài ngoài ETA.

### P0 / M0 — Capability và cohort (1–2 ngày)
Context: audit trên, bốn URL, nguồn main sẽ bổ sung, cả hai họ platform.
Goal: Có manifest và cách đo trung thực được người phụ trách chấp nhận.
Constraints: không paid calls/mua, không giả consumer support, CMS vẫn unknown.
Scope: A manifest/role map; B capability; C validation; D mockup unknown; E contract fixtures.
Audit Before Build: registry/schema/job/budget abstractions và API collision chưa chốt.
Design Choice: version manifest trong pipeline hiện hữu, chỉ thêm metadata thiếu.
Test Plan: unit48 cardinality; integration permission; regression API≠consumer; live chưa bật.
Success Criteria: BA duyệt48+8 prompt, mỗi unknown có owner/gate; main thêm verified sources/pricing/policies.

### P1 / M1 — Evidence và baseline (2–4 ngày)
Context: M0, Snapshot/Result, GEOAnalysis/GEOCitation đã có.
Goal: Mỗi slot baseline có trạng thái và evidence truy ngược được.
Constraints: không simulation/live mixing, không cohort drift, retention hữu hạn.
Scope: A evidence/version; B adapter/match; C read contract; D drawer; E missing/error tests.
Audit Before Build: raw provider response, None/error, organic fallback, model/location thực.
Design Choice: extend snapshot/result, evidence additive; capture import có method riêng.
Test Plan: adversarial URL unit; HTTP+DB tenant; regression completed≠measured; live bounded sau M2/access gate.
Success Criteria: mọi planned slot valid hoặc lý do thiếu; reviewer ký baseline, unsupported hiện unknown.

### P1 / M2 — Durable job và hard budget (2–3 ngày, trước live M1)
Context: scheduler/Celery hiện hữu, quota health chưa chứng minh ledger tiền.
Goal: Job trả phí không thể vượt tiền khả dụng đã giữ chỗ.
Constraints: atomic reserve, bounded retry, không hidden fallback/secret logging.
Scope: A reservation/usage; B claim/reconcile; C estimate/status; D budget panel; E race/crash tests.
Audit Before Build: mọi paid sink kể cả brief/volume/analysis/image, infrastructure có thể reuse.
Design Choice: một budget admission layer chung bọc calls hiện hữu, không ledger mỗi module.
Test Plan: Decimal/month unit; concurrent DB/restart/cancel; regression scan bypass; live reconcile sau approval.
Success Criteria: race không vượt299, unknown price block, timeout giữ uncertain cost, refund idempotent.

### P2 / M3 — Actions, draft và review (2–3 ngày)
Context: baseline M1 duyệt, Article/to-content-engine hiện hữu.
Goal: Operator tạo draft có căn cứ để reviewer quyết định rõ ràng.
Constraints: không publish/schedule, không fake claims/authority, CMS scope riêng.
Scope: A revision/review; B brief/checklist; C draft/review contract; D editor panel; E approval tests.
Audit Before Build: Article/planner states, publisher reachability, role mapping.
Design Choice: reuse Article/Content Engine, approval gắn revision hash; sửa draft hết hiệu lực duyệt cũ.
Test Plan: fact-source unit; revision DB integration; tenant/no-publish regression; E2E reject→revise→approve.
Success Criteria: bốn brief có evidence/intent/risk/owner; ít nhất một draft review trên staging khi triển khai.

### P3 / M4 — Paired remeasurement (2–3 ngày kỹ thuật, thêm thời gian quan sát)
Context: frozen baseline/action log; chưa được sửa site thì chỉ đo stability.
Goal: So được quan sát tương thích mà không thổi phồng tác động.
Constraints: paired context, repeated samples, controls trước causal claim, không guarantee.
Scope: A pair/cohort map; B rollup; C comparison; D bảng before/after; E denominator regression.
Audit Before Build: history/score/carry-forward và quick-vs-full comparability.
Design Choice: paired table trong surface cũ; không chart, không nối khác method.
Test Plan: strata/null/variation unit; partial pair integration; prompt/model drift regression; live theo remaining budget.
Success Criteria: matched/unmatched/failed/missing/variance/confounders rõ; thiếu mẫu báo inconclusive.

### P4 / M5 — Quality và staging release (3–5 ngày)
Context: M0–M4, mockup BA duyệt, security branch chưa được tuyên bố production-ready.
Goal: Pilot dùng được với permissions, failure states và rollback đã kiểm chứng.
Constraints: một beta chuẩn, không production deploy ở task này, không fake live data.
Scope: A retention/migration; B flags/limits; C shared contracts; D a11y/i18n; E regression/E2E.
Audit Before Build: runtime/schema, staging tách production, dependency scan và UI inventory hiện tại.
Design Choice: tích hợp nhỏ qua feature flag trên staging chuẩn; rollback previous build giữ ledger/volume.
Test Plan: clean+legacy migration, lint/typecheck/build, security regression, E2E/mobile/keyboard, approved provider smoke.
Success Criteria: QA có evidence thật, không critical/high chưa xử lý hoặc risk acceptance đúng quyền; rollback diễn tập.
Gate: nội bộ nhận pilot; public/production cần security/Gate2 và quyền vận hành riêng.

## Test Plan

Khi build ghi lệnh/commit/môi trường/số pass-fail/limits thật; không copy kết quả cũ.
Unit:48 cardinality/16 branded/32 unbranded, aliases false positives, multi-ref, negative recommendation, empty denominator.
Cost:31 ngày/5 kỳ, daily cap, fees/tokens/FX, unknown prices, two workers reserve cuối tháng, fallback/retry overhead.
Integration HTTP+DB staging đúng đích: tenantA không đọc evidence/draft/export/job tenantB; viewer không enqueue/approve.
Crash: reserve→enqueue fail, timeout/late usage, duplicate delivery, cancel running, reconcile twice, monthly boundary.
Reuse regression test_workspace_isolation_group_b.py, test_workspace_scope_hardening.py, test_resource_limits_group_c.py.
Reuse test_ssrf_guard.py, test_ssrf_sinks_group_a.py, test_publish_integrity_group_d.py; thêm sinks liên quan.
Không mock transaction/authorization đang kiểm; provider fixtures gắn source/schema labels, CI no-network guard.
UI E2E đủ states, evidence drilldown, revision invalidation, keyboard, responsive và VI/EN.
Live sau approval: tối đa1 prompt/service/surface=20 samples, chỉ access-verified supported; không tiêu để lấp unknown.
Smoke không thay baseline48, có max_cost trong299; cost uncertain/quota phải dừng, báo coverage và actual usage.
Không test hoặc deploy để kiểm tra plan; mọi kiểm chứng thực thi là implementation sau này.

## Success Criteria

- Chất lượng:100% planned slots có status/provenance hoặc lý do thiếu, metric tái tính được với denominator đúng.
- Recommendation có excerpt/context/review, không name-count; exact-page và domain citations tách riêng.
- An toàn: không cross-tenant leakage, paid call thiếu reserve, vượt299 hoặc autopublish trong pilot.
- Nghiệp vụ: bốn service có cohort/brief nguồn rõ, reviewer hiểu API/consumer/unknown và quyết định được bước tiếp.
- Coverage: đủ năm capability rows cả hai họ; thiếu phương pháp/access là blocked tương ứng, không pass giả MVP.
- Quan sát: baseline/repeat/paired report công bố uncertainty/coverage; không bắt buộc có citation để pass chất lượng đo.
- Mong muốn tăng unbranded qualified recommendations/citations/leads là giả thuyết, chưa đặt% lift khi chưa baseline/controls.
- GSC/referral/conversion chỉ bổ sung khi có quyền/attribution phù hợp; GSC Web không là traffic AIO riêng.

## Nghiên cứu công khai và quyết định nguồn đo — main rà ngày 2026-11-27

Chỉ đọc public pages; không đăng nhập đối thủ, crawl bulk, benchmark, mua gói hoặc gửi nội dung nội bộ. Trang marketing mô tả capability, không chứng minh hiệu quả tối ưu. Giá dưới đây là giá trang hiển thị khi đọc, chưa gồm các khoản không được nêu; phải xác nhận lại trước mua. WebSearch không trả kết quả hữu dụng; dùng trực tiếp trang chính thức. Profound fetch timeout nên không đưa vào so sánh đã xác minh.

### 1. Bốn trang thử nghiệm: cơ hội cụ thể, không phải kết luận audit kỹ thuật

| Trang nguồn | Quan sát từ nội dung công khai | Việc đề xuất ưu tiên / bằng chứng cần bổ sung |
|---|---|---|
| [Tên miền](https://www.matbao.net/ten-mien/dang-ky-ten-mien) | Có đăng ký/quản lý DNS, FAQ, thông tin ICANN/VNNIC và tuyên bố xếp hạng năm 2021 | Kiểm chứng tư cách nhà đăng ký tại nguồn gốc, thời điểm xếp hạng; làm rõ đăng ký/gia hạn/chuyển nhượng và tổng chi phí, quy định .vn; không dùng xếp hạng cũ như kết quả hiện tại |
| [Vibe Hosting](https://www.matbao.net/hosting/vibe-hosting) | Dịch vụ triển khai code từ AI, hỗ trợ nhiều runtime/database, FAQ dữ liệu/backup/quyền gửi code cho AI | Phân biệt với hosting truyền thống; hướng dẫn deployment theo use case, ma trận runtime/giới hạn/data persistence/backup/trách nhiệm hỗ trợ có reviewer; không hứa khắc phục mọi lỗi AI |
| [Cloud Hosting](https://www.matbao.net/hosting/cloud-hosting) | Có plan, công nghệ, FAQ và các tuyên bố tốc độ/uptime; chưa kiểm chứng phương pháp đo hoặc SLA | Làm rõ Linux/Windows/ứng dụng phù hợp, resource/upgrade/backup/SLA; kiểm lại tính hiện hành của FAQ phần mềm và điều kiện ưu đãi; claims tốc độ cần nguồn/methodology hoặc sửa wording |
| [SSL](https://www.matbao.net/bao-mat-website/chung-chi-ssl) | Có bảng DV/OV/EV, SAN/wildcard và FAQ; một số mô tả mức bảo mật/hiển thị EV/thời hạn cần kiểm chuyên môn | Reviewer kỹ thuật xác minh validation khác encryption, hành vi trình duyệt hiện hành, thời hạn cấp/gia hạn và scope wildcard; tránh diễn đạt EV mã hóa mạnh hơn chỉ do validation |

Cả bốn bản trích đọc được chủ yếu tiếng Việt; không thấy URL EN tương ứng. Đây KHÔNG chứng minh website không có tiếng Anh: nội dung fetch có thể bị cắt. M0 phải inventory language switch/hreflang/canonical và trang EN thật. Nếu thiếu, đề xuất EN landing theo cùng intent và facts, không tạo bản dịch tự động chất lượng thấp hoặc hứa EN page là điều kiện bắt buộc được AI nhắc. Chưa đo robots/HTTP/canonical/schema hay GSC của bốn URL; không ghi indexability đã đạt.

Output content đầu tiên đề xuất: bốn brief cập nhật landing (VI), bốn English adaptation brief, một bảng so sánh Vibe vs Cloud theo nhu cầu thực, và một checklist chọn SSL do chuyên gia duyệt. Đây là backlog, không phải yêu cầu tạo tất cả trong tháng đầu; envelope tháng đầu chỉ bốn draft jobs như phần ngân sách. Các bài bổ trợ tạo theo khoảng trống nguồn thật, không sản xuất hàng loạt trước baseline.

### 2. Tài liệu nền tảng: điều gì làm được và không được hứa

- [Google AI features](https://developers.google.com/search/docs/appearance/ai-features): trang phải được index và đủ điều kiện snippet; không có thêm yêu cầu kỹ thuật, schema AIO hoặc file AI đặc biệt. Google quyết định khi nào hiển thị AIO. GSC gộp AI features vào Web performance, không dựng chỉ số AIO traffic riêng từ GSC.
- [OpenAI bots](https://developers.openai.com/api/docs/bots): OAI-SearchBot cho Search, GPTBot cho training, ChatGPT-User cho fetch do người dùng yêu cầu; không đánh đồng ba loại. Cho phép training không là điều kiện bảo đảm xuất hiện trong Search. Thay robots phải do owner duyệt, không tự mở toàn bộ crawler.
- Được nhắc đến trong LLM KHÔNG đồng nghĩa đã thay đổi kiến thức/model weights. Hướng pilot là cải thiện dữ kiện công khai và khả năng tìm kiếm/trích dẫn, không “đưa thương hiệu vào bộ nhớ AI”.
- Giới thiệu từ unbranded commercial prompts mới là chỉ báo phù hợp mục tiêu discovery; branded evaluation chỉ giúp đo tính chính xác/định vị. Tỷ lệ giới thiệu theo mẫu không phải thị phần toàn bộ người dùng AI ở Việt Nam.

### 3. Tham khảo công cụ thị trường

| Công cụ / nguồn chính thức | Capability đã thấy trên trang | Bài học áp dụng / giới hạn |
|---|---|---|
| [Ahrefs Brand Radar](https://ahrefs.com/brand-radar) | Mentions, citations, competitor views, custom prompts/lịch và các AI surfaces; trang có index 199 USD/tháng và pricing custom khác nhau | Tách database thị trường khỏi custom panel; chưa xác minh API/export/VN hoặc entitlement gói đủ pilot, không mua chỉ dựa headline |
| [Semrush AI Visibility](https://www.semrush.com/ai-seo/) | Điều hướng có prompt research/tracking, brand/perception/content và audit | Học vòng nghiên cứu→đo→hành động; page trích xuất không đủ giá/quota/coverage nên để unknown, không khẳng định gói phù hợp299 |
| [Otterly](https://www.otterly.ai/) / [pricing](https://otterly.ai/pricing) | Tracking mentions/citations, nghiên cứu prompt, recommendations, API trên gói cao hơn; bảng đọc được hiển thị Lite29 EUR/16 prompts, Standard189 EUR/120 prompts, API2.000 requests/tháng | Trang có mâu thuẫn “4 of7 engines” với “every engine”; currency/thuế/credits/engine phải quote lại. Không dùng giá29 làm giả định đủ48 prompts+năm surfaces/API |
| [DataForSEO AI Optimization](https://dataforseo.com/apis/ai-optimization-api) / [pricing](https://dataforseo.com/pricing/ai-optimization) | Phân biệt LLM Scraper với LLM Responses qua official model APIs; overview scraper hiển thị ChatGPT/Gemini, responses có Perplexity | Hợp hướng reuse adapter/pay-per-use; coverage VN, language, citations, exact modes, policy và request billing cần test. Không suy Perplexity consumer scraper từ tên suite |

Chọn MỘT kiến trúc: GenSEO là workbench + evidence ledger; ưu tiên DataForSEO cho Google AIO/AI Mode và thử nghiệm scraper ChatGPT/Gemini sau access gate; Perplexity dùng capture thủ công hợp lệ khi chưa có nguồn consumer đã xác minh. Không mua đồng thời Ahrefs/Semrush/Otterly. Official model APIs chỉ dùng hỗ trợ phân tích/draft hoặc panel diagnostics gắn nhãn, không lấp chỗ trống consumer measurements. Có thể thay provider sau này qua capability contract, nhưng không tự fallback trong cùng cohort.

Manual Perplexity cần người vận hành, đăng nhập/quyền và phương thức sử dụng hợp lệ của nền tảng; không tự động hóa né bảo vệ. Công operator không nằm trong299 USD tiền vận hành API, phải bố trí riêng. Nếu không có người/nguồn hợp lệ thì surface này blocked_access; MVP đầy đủ chưa đạt, không tuyên bố đã hỗ trợ cả năm.

### 4. Giá tham chiếu và khả năng phù hợp299 USD

| Nguồn giá chính thức | Đơn giá đọc được | Giới hạn của phép tính |
|---|---|---|
| [Google Organic SERP](https://dataforseo.com/pricing/google-serp/google-organic-serp-api) | Standard0,0006 USD/SERP; `load_async_ai_overview` thêm một base thành0,0012; Live0,002 và tổng với tùy chọn đó0,004 | Tham chiếu base; depth/parameters/request units thực tế phải rate-card hóa |
| [Google AI Mode](https://dataforseo.com/pricing/google-serp/google-ai-mode-serp-api) | Standard0,0012 USD/SERP; Priority0,0024; Live0,004; rectangles có thể nhân đôi | Không phải giá token; xác minh supported country/language bằng API metadata thực trước activation |
| [LLM Scraper overview](https://dataforseo.com/apis/ai-optimization-api) | Standard0,0012 USD/result page; Priority0,0024; Live0,004 | Page overview không đủ xác nhận mọi engine/extra fees; không dùng làm trần cam kết. Responses có phí token/provider khác |

Với lịch372 AIO +372 AI Mode +264 ChatGPT +264 Gemini và tối đa một retry, chỉ phần base tham khảo của bốn automated surfaces ở Standard là `2 × (372+372+264+264) ×0,0012 =3,0528 USD/tháng`; Live cùng giả định0,004 là10,176 USD. Đây KHÔNG phải tổng dự toán, không gồm Perplexity, model tokens, draft/analysis, depth, storage, thuế, FX, minimum funding hoặc subscription. Kết luận chỉ là sample panel nhỏ có khả năng fit, không cần tiêu hết180 USD measurement envelope.

Không có minimum top-up được xác nhận từ những trang đã đọc; phải xác minh trước nạp tiền. Khoản nạp không hoàn lại trong tháng tính vào cash-out cap, tránh nhầm usage3 USD nghĩa chỉ cần thanh toán3 USD. Tiền chưa dùng giữ lại; không tự nạp, mua API hoặc tăng số prompt để tiêu ngân sách. Rate-card upper bounds theo từng adapter và fixed costs còn là activation gate. Nếu toàn bộ299 là chi phí tăng thêm thay vì gồm hạ tầng hiện có, owner xác nhận khi activation; mặc định bảo thủ tính các chi phí phân bổ liên quan.

## Remaining questions và needs_main_action

1. Nguồn công khai/giá tham chiếu đã bổ sung bên trên; trước activation xác minh lại rate-card, exact endpoint/capability/terms và quyền dùng nguồn. Không coi page marketing là access đã được cấp.
2. Product/SEO chốt intents/aliases/EN wording/rubric và competitor sources thật; không tự bịa danh tính đối thủ.
3. Finance/Admin chốt F/H/thuế/gói có sẵn và rate-card ceilings; thiếu giá thì activation bị chặn.
4. Access owner xác nhận method/access/locale cho từng surface và purchasing gate; không mua hiện tại.
5. CMS owner xác nhận CMS bốn service pages, quyền sửa/duyệt/rollback, sandbox/readback; News/WP support không suy ra quyền đó.
6. Security/Data owner duyệt retention/external-data policy/evidence export permissions.
7. Main xác minh beta chuẩn/quyền staging trước implementation; lượt này không bật stack/test/deploy.
8. Main tích hợp nguồn và triển khai theo M0→M2→live M1→M3→M4→M5; không commit/push từ task plan này.
