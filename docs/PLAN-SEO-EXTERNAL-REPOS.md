# Kế hoạch tái sử dụng nguồn ngoài cho GenSEO — SEO/AIO/landing pages

Ngày đánh giá: 2026-11-28. Trạng thái: user authorized execution 2026-11-28; E1 small vertical và E3 static landing checklist triển khai local, pending acceptance; toàn roadmap chưa hoàn tất.
Lượt native Codex lưu được tài liệu nhưng wrapper kết thúc `codex_turn_failed` (run `fa859f72067a4213ba0084d3b171bdf4`); không ghi nhận worker hoàn tất thành công. Main đã đọc toàn bộ kế hoạch và kiểm tra độc lập năm nguồn ghim commit: OpenAdKit landing/structured-output, Sivi submit/poll, marketing-skills README và claude-seo GEO. Các dẫn chứng còn lại là kết quả audit tĩnh trong bản nháp, cần kiểm lại đúng phần trước khi tái sử dụng code.
Tác giả: native Codex theo phạm vi main giao; không suy danh tính người dùng.
Baseline: working tree có thay đổi sẵn; mọi file đó được giữ nguyên, không coi là production.
Lượt lập kế hoạch chỉ tạo tài liệu; lượt E1 đã được phép sửa geo audit/schema/route và test offline. Không cài, chạy source tải về, gọi API trả phí, đọc DB/secrets, deploy hoặc commit/push.

## Context

Pivot đã xác nhận: GenSEO chỉ tập trung SEO, AIO và landing pages; loại toàn bộ Ads và báo cáo cho sếp.
Đọc CLAUDE.md, PLAN-AIO-MATBAO-NET.md, AIO-IMPLEMENTATION-LOG.md và MINI_SPEC_PLAYBOOK.md được giao.
Pilot kế thừa matbao.net, thị trường Việt Nam, cá nhân/doanh nghiệp, nội dung VI + EN.
Bốn URL kế thừa (không crawl site trong lượt này):
- https://www.matbao.net/ten-mien/dang-ky-ten-mien
- https://www.matbao.net/hosting/vibe-hosting
- https://www.matbao.net/hosting/cloud-hosting
- https://www.matbao.net/bao-mat-website/chung-chi-ssl

EN/canonical inventory, quyền CMS, người duyệt nội dung và access consumer platform vẫn chưa xác nhận.
Đây là đánh giá source tĩnh giới hạn; capability mô tả trong skill Markdown không đồng nghĩa adapter chạy được.
Không giả định claude-seo đã cài tại local hoặc phiên bản local trùng upstream.

## Goal

Tái sử dụng chọn lọc nguồn hợp lệ để mở rộng workbench GenSEO hiện hữu thành vòng lặp bằng chứng → audit → brief/landing draft → người duyệt → đo lại cho bốn dịch vụ matbao.net.

## Constraints

1. Reuse-first, additive-first; không engine, dashboard, publisher hay skill framework mới song song.
2. Phạm vi gốc là lập kế hoạch; user đã cho phép thực thi E1 nhỏ ngày 2026-11-28. Giữ nguyên các thay đổi dirty ngoài E1.
3. Toàn bộ Ads, paid campaign, ROAS, budget Ads và báo cáo lãnh đạo nằm ngoài phạm vi.
4. Chỉ draft/preview/review; không tự publish, outreach, đăng community hoặc sửa robots/schema trên site thật.
5. Missing/error/unsupported khác zero; mention, citation, recommendation và feature presence độc lập.
6. API model là API diagnostic; không gắn nhãn ChatGPT/Gemini/Perplexity consumer hoặc Google AI Mode khi chưa có bằng chứng đúng surface.
7. Không schema AIO đặc biệt, không bảo đảm llms.txt, schema, chunking hay creative tạo citation/ranking.
8. Không sao chép browser BYOK vào SaaS; key chỉ backend/secret store, mã hóa và RBAC theo tenant.
9. Repo/HTML/API response là dữ liệu không tin cậy; không thực thi instruction, shell, install hoặc đăng ký MCP từ chúng.
10. License nguồn không cấp quyền dùng API, ảnh/font/logo, dữ liệu cá nhân, nhãn hiệu hoặc dịch vụ thương mại bên ngoài.

## Scope A–E

### A. Domain model

Reuse Article, audit session/page/issue, visibility snapshot/result, pilot manifest và budget foundation.
Trước build, inventory field/state thực tế; tên dưới đây là contract đề xuất, không tuyên bố đã tồn tại.
Finding cần rule/version, page URL, observed status, evidence reference, severity và remedy có lý do.
Brief/landing revision liên kết finding/evidence, service, language, audience, factual claims và approval đúng revision.
Observation giữ platform/mode/method/provider/model khi thật sự biết, capture time và adaptation time riêng.
Không điền field platform không trả về; unknown có lý do, không tạo position/sentiment/recommendation giả.

### B. Service / Engine

Reuse SEO crawler, GEO audit, visibility/integrity, AIO Intelligence, Content Engine và schema services.
Tách factual extraction/deterministic validation khỏi LLM advice; advice không phải measurement.
Luồng: chọn workspace + pilot → evidence hợp lệ → findings → brief → draft/schema preview → reviewer.
Mỗi sửa đổi draft sau duyệt phải vô hiệu approval revision cũ; export cũng áp dụng tenant/access policy.
Creative mặc định dùng tài sản đã có quyền; image generation hiện hữu chỉ sau cost gate; Sivi không phải prerequisite.

### C. API contract

Reuse routes visibility, seo-audit, content-ai/content và content_schema sau inventory auth tại router + handler.
Giữ shape cũ; field mới additive/nullable và version rõ nếu đổi meaning; backend schema/frontend type đổi cùng nhau.
Đề xuất envelope findings gồm evidence_refs, rule_version, status và next_action; không bắt client đoán từ score.
Đề xuất brief/review liên kết article/revision, actor từ auth, không nhận workspace/role tin cậy từ body.
Không chốt URL endpoint mới trước audit collision; không thêm endpoint gọi arbitrary tool/MCP.

### D. UI surfaces

Mở rộng /seo-audit, /geo-monitor và /content-engine, reuse BriefGenerator/ContentEditor/SEOSidebar.
Bảng finding → evidence drawer → tạo brief → preview diff/schema → gửi duyệt; không dashboard mới.
Hiển thị VI mặc định, draft VI/EN độc lập; locale UI không quyết định language của measurement.
States bắt buộc: loading, empty, partial, stale, unknown, error, unsupported, denied, budget blocked, pending review.
Giữ keyboard/focus, nhãn trạng thái, contrast AA, responsive; không nút publish trong pilot này.

### E. Tests

Test sau implementation: unit rule/parser, HTTP + DB tenant/auth, regression nullable/provenance, E2E review states.
Test provider fixtures trước; live bounded chỉ sau verified capability/terms/price/access và quyền kiểm thử cụ thể.
Không coi nội dung README hay log test cũ là kết quả test của lượt này.

## Audit Before Build — nguồn ngoài → module đang có

Bằng chứng [O/S/M/C] được ghim SHA và đường dẫn ở cuối; đã đọc văn bản nguồn, chưa chạy runtime.

| Repo | Capability thực thấy trong source | Module GenSEO để reuse | Gap cần xác nhận/đóng | Cách reuse | Ưu tiên |
|---|---|---|---|---|---|
| OpenAdKit [O1–O3] | Prompt landing có input, metric thiếu giữ unknown, rubric clarity/CTA/proof, JSON output; validator Zod và retry có giới hạn | geo_audit.py, content_engine.py, BriefGenerator.tsx, schema routes | JSON hợp lệ chưa chứng minh claim đúng; rubric paid traffic không phù hợp nguyên trạng | Học workflow; có thể copy phần nhỏ MIT sau attribution/review; chuyển validation sang Pydantic hiện hữu, không port app/browser keys | P1 structured output; P1 landing |
| sivi/skills [S1–S3] | Skill mô tả designs-from-content/prompt, media reference; script thật submit/poll/download | content_image_generator.py, wp_media.py và media flow hiện hữu | API capability, giá, license đầu ra, retention, VI rendering và export chưa thử; một số brand skills chỉ coming soon | API gated, tùy chọn; học asset/job contract; không chạy shell hoặc lấy auto-generation/review-skip làm policy | P3 optional |
| marketing-skills [M1–M3] | Ba Markdown workflow: prompt panel thủ công, citation source gap, answer-ready rewrite; không có collector/runtime trong ba file | pilot manifest, ai_visibility_service.py, AIO Intelligence, BriefGenerator | Không có LICENSE file; README nói MIT chưa đủ chốt điều khoản; MCP quảng bá không chứng minh consumer measurement | Chỉ học ý tưởng công khai cấp cao; không copy prompts/skill text/code, không install/MCP, chờ permission/license rõ | Tham khảo, không dependency |
| claude-seo [C1–C3] | Skill audit có structured envelope/findings, crawl limits; GEO rubric tự nhận heuristic; schema detection/validation và truthful data | seo_audit_crawler.py, geo_audit.py, content_schema.py, visibility evidence | Skill không phải SaaS worker; heuristic không là xác suất citation; rules/schema dates cần primary-source check | Học checklist; copy chọn lọc MIT có notice, không cài bộ agents/extensions; GenSEO tự kiểm bằng source/runtime riêng | P1 audit/schema/mentions |

### Audit local hẹp và gap đã thấy

| Bằng chứng local | Đã có trong source | Gap / hệ quả cho plan |
|---|---|---|
| backend/app/services/geo_audit.py:18, :27, :57, :116 | Crawl một trang, title/headings/schema + Gemini JSON | Có verify=False và nhánh default score 0; cần audit TLS/error semantics, typed output và injection boundary trước mở rộng |
| backend/app/services/seo_audit_crawler.py:30, :39, :55 | Byte cap 3 MiB, missing speed không giả score, import guard private targets | Reuse crawler; chưa kết luận redirect/DNS/robots/quota mọi path an toàn từ vài snippets |
| backend/app/services/aio_integrity.py:6, :32, :68 | Nullable observation, source refs sanitized, exact-host citation và answer mention riêng | Không phải lossless archive; adaptation timestamp không phải provider capture; incomplete refs không suy citation=false |
| backend/app/api/routes/content_schema.py:30, :59 | Schema generate/validate, plugin duplicate risk được xét | Reuse validator; auth toàn app, factual parity và rich-result eligibility vẫn cần test; JSON đúng chưa là schema phù hợp |
| backend/app/services/content_engine.py:294, :541, :679 | Generation, parse response, inject author schema | Audit fallback và author facts; không sinh credentials/reviews/price để lấp placeholder |
| frontend/src/app/content-engine/components/BriefGenerator.tsx:27, :57 | Brief shape, outline, links, CTA, scraping/generating steps | Contract đọc chưa có evidence refs/approval trong interface; inventory server trước thêm field/persistence |
| backend/app/services/content_image_generator.py:124, :141; wp_media.py:37 | Image analysis/generation và WP upload đã tồn tại | Không cần media engine mới; upload là external write không thuộc plan; kiểm reuse rights/SSRF/cost trước activation |
| docs/AIO-IMPLEMENTATION-LOG.md, mục resumed stability | Log ghi 57 backend + 6 frontend test pass, tsc pass; page lint còn lỗi | Đây là kết quả lịch sử theo log, không rerun; migration 002/003, real auth/DB concurrency và deployed readback còn pending |

Gap taxonomy: vocabulary (API/consumer, score/measurement), state (unknown/review revision), data/permission (tenant/claims), UX (partial/error), observability (provenance/cost).
Không suy toàn bộ hệ thống thiếu capability từ inventory giới hạn; audit lại đúng module trước mỗi mini-spec.

## Design Choice — một hướng duy nhất

Mở rộng evidence-first workbench hiện hữu bằng contract kiểm chứng và rule nhỏ, dùng Celery/provider adapters đã có.
Không nhúng skill runner hoặc thực thi Markdown; checklist ngoài chỉ là input thiết kế đã được review.
LLM soạn advice/brief dựa trên evidence được chọn, deterministic layer kiểm shape, URL, facts bắt buộc và quyền.
Finding có excerpt/location/hash khi nguồn cho phép; source reference có freshness, method và quyền truy cập.
Giữ source snapshot tối thiểu đã redact theo retention owner duyệt; không lưu raw/PII vô hạn.
Manual import có nhãn method/capture/source rõ, không nâng thành automated verified capture.
Mentions/citations chỉ tính trên observation eligible; organic SERP link không tự thành AI citation.
Schema theo page/entity thật và nội dung visible; không tạo ratings, offers, FAQ hay author thiếu bằng chứng.
Rules về rich results trong upstream là claim cần đối chiếu tài liệu Google hiện hành, không nhập nguyên chronology.
Landing readiness là checklist kỹ thuật/nội dung có bằng chứng, không conversion prediction hoặc AIO success score.

## License, provider cost và quyền dữ liệu

- OpenAdKit: đã đọc LICENSE MIT, copyright 2026 DiceCodes and OpenAdKit contributors; giữ copyright + permission notice khi copy phần đáng kể.
- Sivi: LICENSE MIT, copyright 2026 Sivi; quyền repo tách khỏi quyền API/output, font/logo và tư liệu upload.
- claude-seo: LICENSE MIT, copyright 2026 agricidaniel; ba skill đã đọc có khai báo MIT; không kết luận license của mọi extension/asset chưa đọc.
- marketing-skills: cây Git tại SHA không thấy LICENSE/COPYING; README dòng 85 tự nhận MIT nhưng không có grant/notice chuẩn để kiểm; gate permission chưa đóng.
- Nếu sau này copy MIT: ghi source SHA/path, phần thay đổi và copyright/permission trong notice phù hợp convention repo; kiểm riêng imported dependencies/assets.
- Chưa xác minh NOTICE.md của OpenAdKit hoặc license file từng extension; không copy những phần đó trong kế hoạch này.
- Không liên kết Ryze/MCP: ngoài scope, có quyền dữ liệu account rộng và không giải quyết collector consumer đã xác minh.
- Chỉ gửi dữ liệu tối thiểu đã được phép tới provider; không draft nội bộ, PII, secrets hoặc tenant khác mặc định.
- Sivi có upload/presigned/edit links: đánh giá signed URL lifetime, remote storage/deletion, training policy và quyền thương mại đầu ra trước dùng.
- README “free”, “zero subscriptions”, thời gian audit và kết quả tăng trưởng không phải báo giá hay SLA GenSEO.

Trần kế thừa **299 USD/tháng vận hành pilot**, gồm paid measurement/content và phí vận hành liên quan như plan gốc.
Không hiểu 299 là phí xây dựng một lần; công triển khai chưa có báo giá, cần estimate riêng nếu đặt hàng.
Không tăng trần hoặc tiêu API mới; chưa có verified price/capability/permission thì provider đó bị block.
Budget foundation hiện NOT_ACTIVATED; log ghi legacy paid scans chưa được bảo vệ, không tuyên bố đã enforce toàn hệ thống.
Rate-card cần nguồn giá/ngày, currency, unit, fixed fee, tokens/images/search/storage/retries/tax nếu áp dụng.
Admission phải tính worst-case + retries, reserve atomic trước gọi, settle thực chi; timeout giữ uncertain hold cho reconcile.
Không gọi Sivi như dependency để hoàn thành P1; optional creative chỉ vào phần dư đã được owner phân bổ trong cùng cap.

## Backlog chọn — 5 capability, ưu tiên ổn định trước

Các file “hiện có” là reuse target; “đề xuất” chỉ thêm nếu audit không có chỗ tương đương.

| Thứ tự | Capability và acceptance thực thi được | Feature files |
|---|---|---|
| P0 / E0 | Chốt pending integrity/budget/release: unknown không thành 0; legacy scans không được gọi là protected; migration + authenticated readback và PostgreSQL race test có evidence trước paid activation | Hiện có aio_integrity.py, aio_pilot_budget.py, migrations/002*,003*, aio-observation.ts và tests tương ứng; không resume trong lượt plan |
| P1 / E1 | Structured audit: mỗi finding có page/evidence/status/rule; malformed JSON hoặc provider lỗi hiện unavailable, không fallback pass/0; không invent metrics | Hiện có geo_audit.py, seo_audit_crawler.py, seo_audit routes, /seo-audit; test đề xuất backend/tests/test_audit_evidence_contract.py |
| P1 / E2 | Evidence-backed brief: fixture VI/EN tạo brief theo đúng service, mỗi factual claim có nguồn hoặc unresolved; sửa revision làm approval cũ invalid | Hiện có content_engine.py, content-ai/content routes, BriefGenerator/ContentEditor; test đề xuất backend/tests/test_brief_evidence_review.py |
| P1 / E3 | Landing readiness + factual schema: bốn service có draft preview title/H1/CTA/FAQ nếu phù hợp; facts/claims/schema khớp nguồn; không sửa site hoặc fabricate analytics | Hiện có geo_audit.py, content_schema.py, schema services; test đề xuất backend/tests/test_landing_readiness.py; reuse UI content-engine |
| P1 / E4 | Mentions/citation gap: fixture mention-only, citation-only, competitor-only, incomplete refs và missing capture cho kết quả độc lập, truy về observation; không outreach hoặc consumer giả | Hiện có ai_visibility_service.py, aio_integrity.py, AIO Intelligence, /geo-monitor; mở rộng tests/test_aio_integrity.py khi implementation |

## Mini-spec khởi đầu — theo Playbook, lát cắt nhỏ

Header chung: Parent phase = GenSEO SEO/AIO/landing reuse; Author = native Codex theo task; Date = 2026-11-28.
Mỗi mini-spec kế thừa 10 Constraints trên; audit gap trước build, không đổi meaning enum cũ, không bypass approval/cost.
Effort dưới đây là estimate engineering không ràng buộc, không ngày giao hàng; access/review có thể kéo dài.

### E0 — Xác nhận nền trước mở rộng (ước lượng 1–3 engineer-days)
Context: implementation log, pending migrations/budget/integrity; không giả deployed.
Goal: Người vận hành phân biệt được source đã kiểm và capability đã kích hoạt an toàn.
Constraints: không live paid khi legacy bypass còn mở; giữ evidence/ledger, không tự deploy.
Scope A–E: A inventory schema; B enumerate paid sinks; C auth/readback; D honest status; E race/regression.
Audit Before Build: xác nhận target staging thật, auth/tenant convention và mọi paid entrypoint liên quan.
Design Choice: harden nền hiện có; gate không đóng bằng việc có file hoặc test mock.
Test Plan: unit nullable; integration PostgreSQL/auth thật; regression budget bypass; live bounded sau gate.
Success Criteria: checklist migration/readback/race có bằng chứng; paid execution tiếp tục disabled nếu còn gap.

### E1 — Finding có bằng chứng (ước lượng 1–2 engineer-days)
Context: geo_audit + SEO crawler đã có; structured output là dữ liệu, không ground truth.
Goal: Reviewer truy được nguồn cho từng kết luận audit mà không nhầm provider lỗi với điểm thấp.
Constraints: không engine mới; no fake fallback; tôn robots/crawl quotas; không public write.
Scope A–E: A finding/version; B parse/validate; C additive envelope; D evidence/error states; E failure fixtures.
Audit Before Build: trace return shape/cache, missing-vs-zero và auth endpoints trước chọn field mới.
Design Choice: Pydantic boundary quanh service cũ, deterministic checks trước LLM advice.
Test Plan: unit malformed/injection; HTTP+DB tenant; regression provider 429/timeout; live sau E0 nếu cần.
Success Criteria: mọi finding có source hoặc unknown reason; failed fetch không tạo measured score.

### E2 — Brief có claim và review revision (ước lượng 2–3 engineer-days)
Context: BriefGenerator/Article flow; UI interface có outline nhưng chưa chứng minh durable provenance/review.
Goal: Người duyệt biết draft dùng claim nào và approval thuộc đúng bản nội dung nào.
Constraints: không tự publish; không bịa giá/tính năng/chứng nhận; quyền tenant đến từ auth.
Scope A–E: A revision/evidence relation; B claim checks; C reuse draft/review contract; D diff; E stale approval tests.
Audit Before Build: inventory Article/version/review đã có; chỉ bổ sung gap đã xác nhận.
Design Choice: mở rộng flow brief → article hiện hữu; không approval engine song song.
Test Plan: VI/EN claim fixture; HTTP+DB denial; regression edit-after-approve; live review không paid nếu dùng fixture.
Success Criteria: missing fact chặn claim đó khỏi bản approved; edit đổi revision và yêu cầu duyệt lại.

### E3 — Landing readiness và schema đúng facts (ước lượng 1–3 engineer-days)
Trạng thái 2026-11-28: **partial / local backend slice delivered** — 7 deterministic checks trên HTML đã fetch, typed `landing_checks` trong GEO Audit hiện hữu; không thêm score/provider/fetch. CTA candidate/unknown và structured-data presence tách validity; render/header không suy diễn. Offline suite 90 passed (21 landing + 69 regression), JUnit `/tmp/seo-landing-worker.xml`; chi tiết và lần chạy lỗi trong `docs/AIO-IMPLEMENTATION-LOG.md`. UI, bốn draft preview, factual schema parity/duplicate validation, authenticated integration và live acceptance vẫn pending; không đánh dấu toàn E3 hoàn thành.

Context: bốn URL pilot, draft service facts và schema generator/validator hiện có.
Goal: Reviewer có preview landing dễ hiểu với structured data khớp nội dung đã xác minh.
Constraints: không Ads rubric/benchmark; không AIO guarantee; không CMS write; không ép Service thành Product.
Scope A–E: A page intent/facts; B readiness/schema checks; C reuse schema routes; D preview; E parity/duplicate tests.
Audit Before Build: canonical/EN inventory, page type, SEO plugin và schema đang có trên target vẫn cần kiểm.
Design Choice: checklist trong audit/editor cũ, reuse schema services; không landing builder mới.
Test Plan: missing facts/duplicate schema unit; tenant HTTP+DB; no-autopublish regression; live preview sau quyền.
Success Criteria: bốn draft đúng service/language, không placeholder schema trong approved output, không đánh đồng validity với eligibility.

### E4 — Citation gap truy nguyên được (ước lượng 1–2 engineer-days)
Context: nullable integrity và sanitized references; chưa có lossless evidence ingestion hoàn chỉnh.
Goal: Operator chọn được source gap từ citation quan sát thật mà không suy diễn mentions hoặc coverage.
Constraints: giữ API/consumer riêng; incomplete refs giữ unknown; không gửi outreach hoặc scrape trái quyền.
Scope A–E: A source grouping; B eligibility/ranking giải thích được; C read drill-down; D evidence drawer; E adversarial URLs.
Audit Before Build: kiểm provenance/capture/completeness, cohort version và denominator hiện tại.
Design Choice: grouping trên observation hiện hữu; không collector/framework mới hoặc sao chép marketing skill text.
Test Plan: unit domain/citation cases; HTTP+DB tenant; cache-reload regression; live chỉ khi provider/cost được duyệt.
Success Criteria: mọi gap truy được observation/method/date; no evidence không sinh “không được nhắc tới”.

## Test Plan và release gates chung

- Unit: output contract, null/error, factual claim/source, schema parity/duplicate, Decimal reserve/retry/reconcile và revision approval.
- Regression AIO: missing cache, explicit no-feature, present competitor-only, citation-only/mention-only, legacy_unknown và denominator eligibility.
- Provenance: source/capture time không đổi thành adaptation time; cache read không được đếm paid call mới; simulated advice không vào KPI.
- HTTP + DB thật trên staging đúng đích: tenant A không đọc/sửa/export job/draft/evidence của B; viewer không enqueue/approve; actor không lấy từ body.
- SSRF: private/loopback/link-local, DNS rebinding, redirect sang private, userinfo/IDNA decoys; caps bytes/pages/depth/concurrency/time và robots.
- Prompt injection: HTML/API/skill giả yêu cầu leak key, gọi tool hay publish không đổi instruction/quyền; sanitize HTML/export và links.
- Money/provider: unknown price, 401/403/429, quota, malformed response, timeout sau charge, duplicate job, cancel/crash; retry không vượt reserve.
- UI: loading/empty/partial/error/stale/denied/unsupported/budget blocked, keyboard và VI/EN; không fabricate charts/metrics khi lỗi.
- Migration: additive fields nullable, legacy không backfill thành verified; apply/rollback test trên DB staging trước gate, preserve populated evidence/ledger.
- Sau code: focused backend/frontend tests, lint/typecheck/build liên quan; cập nhật ARCH/API/feature/test log theo file docs thực có, không tạo trùng tên mù quáng.
- Gate 0: main chấp nhận plan + source/license decision; Gate 1: E0 và contract/security tests pass; Gate 2: price/access/privacy và bounded live evidence; site write cần scope riêng.
- Rollback: tắt tenant feature flag/scheduling, revert code additive tương thích; giữ evidence/cost history, reconcile uncertain charge; không drop dữ liệu đã dùng.
- Kết quả lượt này: không chạy test/runtime/live verification; chỉ kiểm nguồn văn bản và tài liệu mới.

## Điểm mở không chặn việc duyệt plan

Main/owner cần chốt CMS ownership/quyền chỉnh bốn URL, reviewer và EN equivalents trước bước có liên quan.
Access owner xác minh consumer measurement method/terms; admin xác minh rate-card/cap; legal xác nhận license marketing nếu muốn copy.
Không yêu cầu trả lời lại pivot/scope đã xác nhận; thiếu thông tin chỉ block capability phụ thuộc, không block audit dùng fixture.

## Sources — đọc gì và giới hạn

GitHub API repo/commit/tree và raw text đọc ngày 2026-11-28; không clone/archive/install, không chạy source tải về.
Mỗi repo tối đa README + LICENSE nếu có + ba file nguồn được chọn; link dưới ghim commit, số dòng thuộc snapshot đó.

- **O — IamRamgarhia/OpenAdKit-Open-Source-AI-Marketing-Tool**; SHA `6428c47b646bf11ac780897d7057eacea66f2463`.
  README: https://github.com/IamRamgarhia/OpenAdKit-Open-Source-AI-Marketing-Tool/blob/6428c47b646bf11ac780897d7057eacea66f2463/README.md; LICENSE đã đọc: https://github.com/IamRamgarhia/OpenAdKit-Open-Source-AI-Marketing-Tool/blob/6428c47b646bf11ac780897d7057eacea66f2463/LICENSE#L1.
  O1: [lib/prompts/landing-page.ts](https://github.com/IamRamgarhia/OpenAdKit-Open-Source-AI-Marketing-Tool/blob/6428c47b646bf11ac780897d7057eacea66f2463/lib/prompts/landing-page.ts#L27).
  O2: [lib/llm-structured.ts](https://github.com/IamRamgarhia/OpenAdKit-Open-Source-AI-Marketing-Tool/blob/6428c47b646bf11ac780897d7057eacea66f2463/lib/llm-structured.ts#L100).
  O3: [lib/llm.ts](https://github.com/IamRamgarhia/OpenAdKit-Open-Source-AI-Marketing-Tool/blob/6428c47b646bf11ac780897d7057eacea66f2463/lib/llm.ts#L43).

- **S — sivi/skills**; SHA `56991b59063d41dd5da920949cdb18a251d1e343`.
  README: https://github.com/sivi/skills/blob/56991b59063d41dd5da920949cdb18a251d1e343/README.md; LICENSE đã đọc: https://github.com/sivi/skills/blob/56991b59063d41dd5da920949cdb18a251d1e343/LICENSE#L1.
  S1: [generate-design/SKILL.md](https://github.com/sivi/skills/blob/56991b59063d41dd5da920949cdb18a251d1e343/generate-design/SKILL.md#L7).
  S2: [handle-media/SKILL.md](https://github.com/sivi/skills/blob/56991b59063d41dd5da920949cdb18a251d1e343/handle-media/SKILL.md#L7).
  S3: [setup-sivi/_shared/submit-and-poll-content.sh](https://github.com/sivi/skills/blob/56991b59063d41dd5da920949cdb18a251d1e343/setup-sivi/_shared/submit-and-poll-content.sh#L1).

- **M — irinabuht12-oss/marketing-skills**; SHA `b3bdcd618a61034509f66e48ac0bb588f8defceb`.
  README: https://github.com/irinabuht12-oss/marketing-skills/blob/b3bdcd618a61034509f66e48ac0bb588f8defceb/README.md#L85; không có LICENSE file trong tree; README tự nhận MIT, quyền copy chưa xác nhận.
  M1: [skills/ai-visibility-audit/SKILL.md](https://github.com/irinabuht12-oss/marketing-skills/blob/b3bdcd618a61034509f66e48ac0bb588f8defceb/skills/ai-visibility-audit/SKILL.md#L10).
  M2: [skills/citation-source-gap-finder/SKILL.md](https://github.com/irinabuht12-oss/marketing-skills/blob/b3bdcd618a61034509f66e48ac0bb588f8defceb/skills/citation-source-gap-finder/SKILL.md#L10).
  M3: [skills/content-aeo-optimizer/SKILL.md](https://github.com/irinabuht12-oss/marketing-skills/blob/b3bdcd618a61034509f66e48ac0bb588f8defceb/skills/content-aeo-optimizer/SKILL.md#L10).

- **C — AgriciDaniel/claude-seo**; SHA `5d7d85ef32ade08dd4265cb678af8357ca6e6098`.
  README: https://github.com/AgriciDaniel/claude-seo/blob/5d7d85ef32ade08dd4265cb678af8357ca6e6098/README.md; LICENSE đã đọc: https://github.com/AgriciDaniel/claude-seo/blob/5d7d85ef32ade08dd4265cb678af8357ca6e6098/LICENSE#L1.
  C1: [skills/seo-audit/SKILL.md](https://github.com/AgriciDaniel/claude-seo/blob/5d7d85ef32ade08dd4265cb678af8357ca6e6098/skills/seo-audit/SKILL.md#L42).
  C2: [skills/seo-geo/SKILL.md](https://github.com/AgriciDaniel/claude-seo/blob/5d7d85ef32ade08dd4265cb678af8357ca6e6098/skills/seo-geo/SKILL.md#L19).
  C3: [skills/seo-schema/SKILL.md](https://github.com/AgriciDaniel/claude-seo/blob/5d7d85ef32ade08dd4265cb678af8357ca6e6098/skills/seo-schema/SKILL.md#L17).

README claude-seo snapshot hiện nói 29 sub-skills/20 agents, khác metadata mô tả trước đó 26/19; không dùng số lượng làm tiêu chí chọn.
Unknown: runtime toàn bộ bốn repo; scripts/dependencies/extensions/assets khác; provider pricing/terms/access/output rights; local upstream installation/version.
Marketing skill là workflow Markdown, Sivi là workflow + shell API glue, claude-seo là plugin instructions; không coi chúng là thư viện SaaS drop-in.
Nguồn local: các file:line trong bảng audit và ba tài liệu nền; log lịch sử được trích với trạng thái pending, không xác nhận lại kết quả test.
