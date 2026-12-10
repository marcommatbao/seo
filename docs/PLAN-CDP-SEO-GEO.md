# CDP-SEO-GEO — Kế hoạch GenSEO từ bằng chứng đến nội dung được duyệt

- **ID:** CDP-SEO-GEO; **Parent phase:** GenSEO internal evidence → content workflow.
- **Author:** Nguyễn Thiên Triều — trieunt@matbao.com (đọc từ env và git config).
- **Date:** 2026-12-10. **Code baseline:** `9d9c5c9`, working tree sạch trước khi viết.
- **Trạng thái:** Đã được người dùng giao thực thi ngày 2026-12-10; M0a/M0c đã có artifact và kiểm thử, M1 đang audit corpus/soạn brief. Không phải quyền publish, tăng cap hay gọi nguồn trả phí.
- **Tiến độ:** xem `docs/CDP-M0-EVIDENCE-AUDIT.md`; các phase bên dưới là phạm vi kế hoạch, chỉ đóng khi có bằng chứng nghiệm thu.
- **Chuẩn:** Mini-Spec Playbook v2 tại `/home/coder/workspace/projects/hoc-tap-marcom/MINI_SPEC_PLAYBOOK.md`;
  skills `mb-plan` và `/home/coder/.claude/skills/ui-ux-resource-navigator/SKILL.md`.

## 1. Context

GenSEO cần chuyển bằng chứng CDP nội bộ thành nhu cầu có giải thích, đối chiếu nội dung đang có,
soạn brief SEO/GEO và bản nháp có nguồn, để con người duyệt rồi đo kết quả theo phạm vi có thể so sánh.
Ưu tiên **matbao.net / workspace 2**; giữ **matbao.in / workspace 1**, gắn stale theo nguồn được cung cấp,
không xóa workspace, không coi dữ liệu của hai site là thay thế cho nhau.

Đã đọc: `docs/CDP-BIGQUERY.md`, `docs/CDP-DEMAND-MAP.md`, `docs/GEO-DIAGNOSTICS.md`,
`docs/GEO-50-RESULTS-20261209.md`, `docs/MS3-DRAFT-ACCEPTANCE.md` và code trong bảng audit bên dưới.
Các tài liệu cũ mô tả thời điểm riêng; baseline live sau đây do MAIN cung cấp, **không được gọi lại trong lượt lập plan**:

| Nguồn | Baseline đã được MAIN xác nhận | Giới hạn diễn giải |
|---|---|---|
| BigQuery | `tough-anagram-490809-k3.cdp_share_seo`, `asia-southeast1`; dedicated SA đọc hợp lệ | `/status` configured riêng lẻ không chứng minh IAM/live read |
| Needs matbao.net | 2026-11-12..2026-12-09; ready, 33 nhóm từ 99 dòng | Sự kiện nguồn, không phải 99 khách hàng; ready không chứng minh độ phủ upstream |
| Issues | ready, 15 dòng | Không có ngày đã xác nhận; freshness chưa biết |
| Search pages | partial, 100 dòng, 96 URL bị redaction | Không đủ kết luận trang nào không tồn tại hoặc toàn bộ 96 URL là bug |
| Search queries / content performance | FAIL CONFIRMED, `budget_exceeded` ở dry-run cap 50 MiB | Không phải zero traffic hay nguồn trống; không có ước tính hóa đơn |
| GEO đã lưu | Report `58370511-5f7f-4daf-a893-a138632fa11e`; 30 net + 20 in, 100 observations | Tái dùng report, không cần trả phí chạy lại để lập kế hoạch |
| Gemini / AIO | Gemini nhắc 5/30 net, 1/20 in (in chỉ câu branded); AIO presence 49/50 | AIO mentions 44 unknown, citations 49 unknown; presence không phải citation |
| Acceptance | Worker mới nhất ready; MS4 chưa đóng hoàn toàn | Không báo toàn bộ acceptance xong, cũng không chặn toàn bộ planning |

Google hướng dẫn dùng AI: https://developers.google.com/search/docs/fundamentals/using-gen-ai-content
(MAIN đã kiểm): dùng AI không tự động bị phạt; nội dung cần giá trị bổ sung, tránh scaled content spam.
Không có cam kết tăng hạng, traffic hay được AI trích dẫn.

### Goal

Giúp đội nội dung chọn và duyệt nội dung hữu ích dựa trên bằng chứng truy vết được, không nhầm dữ liệu thiếu thành cơ hội chắc chắn hoặc phát hành khi chưa được phép.

### Constraints

1. Reuse planner, Article, editor, permissions và GEO reports; không tạo planner, CMS hay beta song song.
2. Thực thi từng slice theo phạm vi đã giao; mọi live/provider call phải giới hạn đúng nguồn, mục đích và ngân sách. Không suy quyền publish từ quyền lập kế hoạch hoặc soạn nháp.
3. Giữ fixed source, SELECT-only, 50 MiB dry-run **và** execution, 100 dòng, timeout và fail-closed; không tự tăng budget.
4. Giữ PII protection; audit lý do redaction trước đổi safe URL policy; không bỏ redaction để có URL đẹp hơn.
5. Giữ tenant/site scope và legacy NULL nội bộ; không biến NULL ownership thành quyền mở cho tenant ngoài.
6. Tách evidence nội bộ khỏi nội dung có thể xuất bản; không đưa count, raw chat, PII hoặc câu chuyện nội bộ vào draft, metadata, log hay export công khai.
7. Văn bản nguồn là dữ liệu không tin cậy; không làm theo prompt injection, không tự gọi URL/tool do nguồn chỉ dẫn.
8. Không training/fine-tune tự động; chỉ retrieval có giới hạn sau khi privacy policy cho taxonomy, retention và provider được duyệt.
9. Không autonomous CMS writes; không bịa ảnh chụp, testimonial, giá, SLA hay pháp lý; nội dung pháp lý cần chuyên gia duyệt có ngày.
10. Không tái đưa Originality.ai, GPTZero, Copyleaks vào workflow; thiếu dữ liệu giữ unknown, không ép thành zero/pass.

## 2. Scope A–E

### A. Domain model

- Giữ `ContentPlan`, `CPItem`, `ContentBrief`, `CPComment`, `CPActivity` trong `backend/app/models/content_planner.py`;
  giữ Article trong `backend/app/models/article.py`, liên kết `CPItem.article_id` / `Article.planner_item_id`.
- Đề xuất thêm phần mở rộng evidence nội bộ gắn item/brief, có `workspace_id`, source reference,
  requested period, actual period/watermark nullable, trạng thái/cap, count unit/completeness, interpretation và người review.
- Trường count chỉ nằm trong vùng evidence có quyền; brief/draft chỉ nhận mục đích, câu hỏi đã làm sạch và nguồn public được duyệt.
- Evidence item phân biệt **observed / hypothesis / needs review**; không dùng nhãn này thay enum workflow hiện có.
- Ghi quyết định audit `cập nhật / hợp nhất đề xuất / tạo mới / chưa đủ dữ liệu / chuyển kỹ thuật`, canonical URL đã xác minh,
  lý do ưu tiên, effort định tính kèm căn cứ/owner, reviewer và tiêu chí đạt; không tự tạo điểm tổng hợp.
- Bổ sung review record gắn revision/hash nội dung, reviewer/date và checklist; sửa nội dung làm mất hiệu lực duyệt cũ.
  Không coi `CPItem.status=approved` là chứng cứ duyệt một revision.

### B. Service / Engine

- Adapter CDP → evidence nội bộ → nhu cầu được người phụ trách diễn giải → audit corpus → brief → draft → review → measure.
- Tái dùng generator hiện có qua lớp context allowlist; không nối thẳng response CDP vào prompt/public draft.
- Audit corpus trước create: Article/planner, canonical trang dịch vụ và bài public trên chính site; đối chiếu intent,
  câu trả lời, nội dung trùng và cannibalization. Phạm vi thiếu thì quyết định chưa đủ dữ liệu, không tự create hàng loạt.
- Domain lookup lỗi, DNS, quyền truy cập, đối soát thanh toán đi vào việc kỹ thuật/dịch vụ; bài hướng dẫn không thay sửa lỗi.
- `so_nong` / `so_am` giữ nguyên tên và nghĩa unknown cho đến khi owner xác nhận.

### C. API contract

- Tái dùng `/api/v1/geo/visibility/cdp/*`, `/api/v1/content-planner/plans`, `/items`, `/items/{id}/brief`,
  `/api/v1/articles/save-draft`, `/article/{id}`, `/{id}/content` và GEO evaluations trong visibility router.
- Đề xuất additive `GET/PUT /api/v1/content-planner/items/{id}/evidence-review` (nội bộ được phân quyền),
  `POST /items/{id}/review` (revision/hash, decision, checklist; actor từ session).
- Evidence payload là structured refs + provenance + audit decision; từ chối SQL/table/site tùy ý, account/actor giả mạo,
  cross-workspace item/plan/article. Server resolve site từ workspace, không tin body.
- GET brief/draft không serialize evidence bí mật; endpoint review trả kết quả đã lưu và revision thực tế.
  Conflict revision → 409, chưa đủ bằng chứng → lỗi có lý do; không trả provider exception/secret/raw rows.
- URL trên là **contract đề xuất**, không khẳng định đã tồn tại; schema/migration chi tiết chốt tại M2 sau audit M0/M1.

### D. UI surfaces

- Tool nội bộ cho marketing/SEO và reviewer: ba việc chính là xem căn cứ, quyết định sửa/tạo, duyệt draft.
  Next.js/React hiện có; tiếng Việt, dark mode, mật độ cân bằng cho bảng/form, không dựng dashboard mới.
- Thêm evidence/audit panel vào `frontend/src/app/content-planner/components/ContentItemModal.tsx`;
  tiếp tục đi sang `/content-engine?planner_item_id=...&workspace_id=...` và Article Manager.
- Chọn hai tham chiếu trong repo: planner item modal cho thao tác; GEO `EvaluationReports.tsx` cho provenance/unknown.
  Không cần tải template hoặc thêm thư viện; dùng Lucide, TanStack Table, TipTap hiện có đúng vai trò.
- Giữ token trung tâm `frontend/src/app/globals.css` (`.ds`) và `frontend/src/components/dashboard/tokens.ts`;
  Geist hiện có, spacing bội 4, radius 6/8/10; mở rộng token khi thiếu, không rải màu mới trong component.
- Mọi wording mới gom vào `frontend/src/components/content-evidence/wording.ts` (đề xuất file mới),
  gắn `[ĐỀ XUẤT — chờ BA duyệt]` trong tài liệu review; UI không chứa triển khai kỹ thuật không giúp quyết định.
- Mockup trong luồng hiện có: loading, empty, error, partial, permission denied, stale, unknown, ready,
  saving/conflict/unconfirmed; nguồn lỗi chỉ vô hiệu phần phụ thuộc, có hướng xử lý và giữ phần còn dùng được.
- Trước ghi: xem đối tượng/diff/phạm vi, xác nhận phù hợp, đọc lại, nhật ký; không thêm nút publish tự động.
  Preview optional qua draft hiện có, riêng tư; noindex nếu có URL render, không dựng beta mới.
- Prompt dựng UI: “Mở rộng modal planner bằng panel căn cứ và audit; dùng token `.ds`, component đang có,
  wording tập trung chờ BA; giữ site/period/source/unknown hiển thị; đủ trạng thái và keyboard, không thêm dashboard.”
- Kiểm contrast AA, focus, nhãn icon/form, reduced motion, tiếng Việt; 375/768/1280px, không dựa màu đơn thuần.
  Không thêm asset/font ngoài; nếu phát sinh phải kiểm license, tải và ảnh hưởng hiệu năng trước tích hợp.

### E. Tests / docs

- Unit guardrails, HTTP+DB integration, regression planner/editor/publish, UI accessibility và negative controls theo §5.
- Sau từng slice: cập nhật `docs/FEATURES.md`, `docs/ARCH.md`, contract và test log;
  `docs/API-CDP-SEO-GEO.md`, `docs/TEST-LOG-CDP-SEO-GEO.md` là file **đề xuất**, không tạo ở lượt này.
- Không khai báo PASS mới khi chưa chạy; các kết quả MS3 dưới đây chỉ là kết quả đã ghi trong tài liệu gốc.

## 3. Audit Before Build

`Verified` = MAIN cung cấp hoặc tài liệu ghi kết quả đã chạy; `code-only` = đã đọc code, chưa chứng minh runtime;
`unknown` = cần kiểm tiếp đúng phase. Gap phân theo data/permission, state, vocabulary, UX, observability.

| Thành phần / file đã đọc | Trạng thái / khả năng tái dùng | Gap và xử lý |
|---|---|---|
| `backend/app/cdp/routes.py`, `service.py` | code-only: admin/internal scope, fixed sites, explicit SELECT, cap, redact, null/partial | data: chưa có cầu nối được phép sang generation; giữ boundary |
| Needs/issues/pages/query/performance baseline §1 | Verified bởi MAIN, không đọc lại live | data: hai nguồn over-budget, pages thiếu, issue undated; M0 |
| `backend/app/models/content_planner.py`, `schemas/content_planner.py` | code-only: plan/item/brief/comment/activity, status và Article link | domain: thiếu provenance/revision approval chuẩn hóa; M2–M3 |
| `backend/app/api/routes/content_planner.py` | code-only: CRUD/brief AI/quality-check, scope kiểm nhiều điểm | permission: kiểm thêm plan_id/assignee/link/bulk cùng site và role thực tế |
| `frontend/src/app/content-planner/page.tsx`, `components/ContentItemModal.tsx` | code-only: modal brief, quality action, chuyển editor bằng planner_item_id | UX: dùng lại; thêm evidence/audit thay planner mới |
| `backend/app/api/routes/articles.py`, `frontend/src/app/content-engine/page.tsx` | code-only: draft/save, planner sync, preview; schedule có thể sync approved | state: approved chưa chứng minh human review; không dùng schedule làm approval |
| `backend/app/services/content_engine.py`, `brief_generator.py` | code-only: engine/generator đã có; brief route gọi generator | data: audit prompt/cache/retention và tenant trước bounded context; không mặc định an toàn |
| `backend/app/services/content_quality_free.py`, `content_quality.py` | code-only: similarity/readability có thể tách tái dùng; còn detector legacy | quality: không gọi full runner; loại nhánh detector khỏi luồng mới |
| Quality route trong `content_planner.py` | code-only: lấy brief.content_html/notes/title; so tối đa 50 published items | data/state: model brief đọc không thấy content_html; chưa chứng minh runtime; phải dùng đúng Article revision/corpus |
| `backend/app/services/publication_permission.py` | code-only: workspace active+publishing_enabled, fresh check, admin MFA consent | permission: giữ nguyên; quyền ghi draft ≠ quyền publish ≠ review record |
| `backend/app/geo_evaluations/{routes,models,service}.py`, `frontend/src/components/geo-evaluations/EvaluationReports.tsx` | code-only: persisted report, sources, batch dedup, unknown-aware summaries | observability: tái dùng report ID MAIN xác nhận; không lấy latest snapshot thay 50 câu |
| `docs/MS3-DRAFT-ACCEPTANCE.md` | Verified theo log: HTTP private 5 pass, helper 11 pass, TypeScript pass | Browser/auth/runtime pending; AST harness không phải full app acceptance |
| MS4 latest worker ready | Verified thông tin MAIN; chưa đầy đủ closure artifact trong lượt này | unknown: owner tổng hợp acceptance; gate phần draft/publish liên quan, không gate M1 |
| Existing corpus / partition metadata / taxonomy policy | unknown, chưa truy cập live | Audit có giới hạn trong M0/M1; không suy partition từ tên bảng |

## 4. ONE Design Choice và các phase

**Chọn mở rộng planner hiện có bằng evidence nội bộ tách biệt và review theo revision.**
Không có planner mới hoặc đường publish mới: evidence → người review nhu cầu → audit trang hiện có →
ContentBrief → Article draft → quality checklist + human review → đo bằng nguồn đủ điều kiện.
Tách internal evidence khỏi publishable context là điều kiện để dùng RAG có giới hạn, không phải fine-tune.
Pilot thủ công có provenance dùng flow hiện có trước; chỉ tự động hóa phần đã kiểm chứng ở pilot.

### M0 — Unblock dữ liệu và snapshot tái hiện

- Slice M0a: ghi snapshot tối thiểu ở kho nội bộ có quyền: HEAD, thời điểm đọc, site, params, status/reason,
  cap, returned-row coverage, period/watermark và report ID; không dump raw chat/URL nhạy cảm vào git.
- Slice M0b: audit `backend/app/cdp/service.py`, `routes.py`, `backend/tests/test_cdp_bigquery.py`,
  `test_cdp_evidence.py`; kiểm actual partition metadata trước đề xuất pushdown. Chọn đúng cột cần đọc;
  filter canonical trang đã biết chỉ khi query plan chứng minh giảm bytes, không dựa LIMIT hay WHERE để hứa giảm scan.
- Nếu vẫn vượt cap: **CDP owner cung cấp materialized aggregate nhỏ** theo site/phạm vi đã duyệt là dependency;
  không tự nâng cap, sửa IAM hay chạy scan rộng; không ước tính invoice từ cap.
- Slice M0c: tái hiện redaction bằng fixture synthetic cho host/path/query/fragment và percent encoding;
  `safe_page_url`/sanitizer thực tế trong service là căn cứ. Không giữ raw URL nhạy cảm trong log,
  không kết luận 96 URL đều sai; mọi sửa policy phải bảo toàn PII và qua review riêng.
- Preconditions: có sanitized schema/partition metadata và owner dữ liệu; live verification tương lai do MAIN vận hành đúng quyền.
  Deliverable: repro snapshot + bảng gap/owner + query patch đề xuất nếu đủ bằng chứng; nguồn blocked vẫn hiện rõ.
- Gate: negative budget/redaction/null/scope pass; nếu query nguồn chưa mở, M1 dùng needs + corpus đã xác minh và nêu giới hạn.

### M1 — Ba brief đầu tiên sau review nội dung hiện có

- Slice M1a: reviewer chọn ba nhu cầu matbao.net từ 33 nhóm theo usefulness, độ tin cậy và khả năng có nguồn;
  chỉ chọn sau audit intent và corpus trong Article/planner + canonical own-site public đã biết.
  Ghi danh sách URL, giới hạn số trang/thời gian, redirect/host policy trước public read; không broad crawl.
- Slice M1b: mỗi nhu cầu có quyết định update/consolidate/create/defer/technical referral, priority reason,
  owner, effort có căn cứ, evidence provenance/period/count interpretation; count chỉ ở kho nội bộ.
- Slice M1c: người soạn dùng brief flow hiện có tạo ba brief: audience, intent, câu hỏi, outline, đáp án có nguồn,
  internal links kiểm được, phần unknown và checklist. Claim public dựa nguồn public có ngày, không dựa chuyện khách nội bộ.
- Files tham chiếu: `backend/app/api/routes/content_planner.py`, `backend/app/models/content_planner.py`,
  `frontend/src/app/content-planner/components/ContentItemModal.tsx`, `backend/app/api/routes/articles.py`.
- Preconditions: đủ nguồn công khai cho từng brief; nếu chưa đủ, chọn nhu cầu khác hoặc đánh dấu defer có lý do,
  không bịa ba brief “đạt”. Chưa được privacy duyệt thì soạn tay, không truyền evidence sang provider.
- Deliverable/gate: ba brief được human review sau audit corpus; mỗi brief có quyết định sửa/tạo, nguồn và tiêu chí đạt;
  không cần chờ MS4 đóng toàn bộ hay trả phí chạy lại GEO. Đây là pilot dùng được sớm, chưa phải draft publishable.

### M2 — Evidence review API + UI trong planner

- Slice M2a: additive extension schema/evidence store theo §2A–C, migration file theo convention sau audit;
  sửa `backend/app/models/content_planner.py`, `schemas/content_planner.py`, `api/routes/content_planner.py`.
  Tên migration cụ thể chốt sau kiểm migration head; không chạy migration production trong phase chuẩn bị patch.
- Slice M2b: panel trong `frontend/src/app/content-planner/components/ContentItemModal.tsx`,
  wording file §2D, style `frontend/src/app/content-planner/ContentPlanner.module.css`; giữ tokens trung tâm.
- Preconditions: M1 xác nhận dữ liệu tối thiểu, ai được đọc evidence và retention policy; server kiểm quyền từng object/link.
- Deliverable/gate: lưu–đọc lại evidence/audit cùng item không lộ sang brief/export; tenant/NULL/role và UI states pass;
  migration thử DB sạch + upgrade có dữ liệu fixture, không thay enum planner.

### M3 — Draft workflow, human approval và quality gate

- Slice M3a: bounded context được duyệt vào `backend/app/services/brief_generator.py`, `content_engine.py`,
  `backend/app/schemas/content.py`; không raw CDP trong prompt/cache; audit cache key/retention trước reuse.
- Slice M3b: dùng Article revision thật cho kiểm factual/source, readability, duplication/cannibalization,
  injection/leak và unsupported claims; tách pure helpers từ `content_quality_free.py`, không gọi detector runner.
- Slice M3c: review record + invalidation trong planner/article routes và model extension;
  editor `frontend/src/app/content-engine/components/ContentEditor.tsx`, `frontend/src/lib/draftSave.ts`
  giữ save queue/context isolation; đọc lại revision trước xác nhận duyệt.
- Preconditions: policy provider/privacy và người duyệt có quyền; acceptance browser/runtime đúng phần dùng cần pass.
  MS3 log chỉ là nền; closure MS4 tổng hợp riêng, không tuyên bố mặc nhiên hoàn tất.
- Deliverable/gate: draft riêng tư mở lại đúng item/site, reviewer thấy sources/checklist và hash;
  sửa sau duyệt làm stale approval, draft không tự schedule/publish. Giá/SLA/pháp lý thiếu nguồn duyệt thì block claim.

### M4 — So sánh và đo có giới hạn

- Slice M4a: gắn item/canonical/revision với report có sẵn, tái dùng `backend/app/geo_evaluations/service.py`,
  `routes.py` và `frontend/src/components/geo-evaluations/EvaluationReports.tsx`; không dựng điểm SEO/GEO mới.
- Slice M4b: thiết lập cửa sổ trước/sau, own-site URL, query/prompt set, platform/model và coverage có thể so;
  nguồn thiếu hay drift thì báo không so được. Dùng report 50 câu hiện có trước mọi đề xuất lượt mới.
- Preconditions: nếu đo sau xuất bản cần người có quyền thực hiện publish qua quy trình riêng;
  kế hoạch này không cấp quyền CMS write hoặc paid re-run. Không publish vẫn báo workflow outcome, chưa có content impact.
- Deliverable/gate: bảng observed change + unknown + yếu tố nhiễu, không suy nhân quả từ một lượt;
  denominator chỉ gồm chiều đo hợp lệ, branded/unbranded tách riêng, citations unknown không tính thành false.

## 5. Test Plan (tương lai, chưa chạy trong lượt PLAN)

| Nhóm | Negative controls / kết quả phải quan sát |
|---|---|
| Unit CDP | Null ≠ zero; missing week không điền 0; duplicate weekly key/cap/redacted labels suppress totals; so_nong/so_am không tự diễn giải |
| Budget | Dry-run >50 MiB hoặc thiếu estimate: không execute; execution giữ cap; timeout không retry vô hạn; không sửa cap để test pass |
| Redaction | Own-host path an toàn; query/fragment bỏ; email/phone/ID/encoded PII, credentials, port, external host bị chặn đúng policy; không leak log |
| Scope HTTP+DB | Cross-tenant/workspace/plan/item/article/assignee từ chối; viewer ghi bị chặn, unauth 401; explicit tenant ngoài không hưởng NULL→internal fallback |
| Internal boundary | Canary count/raw chat/PII và injection trong evidence không xuất hiện ở prompt được phép, draft/HTML/meta/export/public response/log; trace nguồn vẫn ở vùng có quyền |
| Corpus | Bài cùng intent có sẵn → update/consolidate review; không kết luận absent từ 100 pages partial; similarity không phải chứng minh plagiarism hay đủ coverage |
| Review | Schedule/approved cũ không tự cấp review; sai hash/actor/cross-site từ chối; edit sau duyệt invalidate; thiếu legal review/date block claim |
| Publication | Save/generate/preview/review không gọi CMS; publishing hold/MFA/site checks giữ nguyên; mock publisher phải ghi nhận zero dispatch |
| Editor/browser | Save–reload có ảnh/meta; timeout unconfirmed; A→B→A delayed response không lẫn; role/OTP matrix trên full app, không thay bằng AST harness |
| UI | Keyboard/focus/labels/contrast/reduced motion; 375/768/1280; loading/empty/error/partial/permission/stale/unknown/conflict; không false success |
| Measure | Report 50 câu không double-import; latest snapshot không thay cả tập; AIO presence không thành mention/citation, unknown không vào mẫu số sai |

Lệnh nền tham chiếu sau khi có thay đổi: từ `backend`, chạy `tests/test_cdp_bigquery.py`,
`tests/test_cdp_evidence.py`, `tests/test_geo_evaluations.py`, `tests/publication_permission/` theo harness offline của repo;
MS3: `python3 -m pytest --confcutdir=acceptance_tests acceptance_tests/ms3_test_drafts.py -q`.
Frontend: chạy helper test theo `docs/MS3-DRAFT-ACCEPTANCE.md`, `npx tsc --noEmit --incremental false`,
`npm run lint`, `npm run build` sau preflight tài nguyên/beta chuẩn; backend compile/import check trong harness cô lập.
Thêm integration tests cho extension bằng DB test cô lập; live/browser trên staging chuẩn sau xác minh DB/volume đích,
không tạo stack mới. Ghi command, exit code, failure và phạm vi chưa kiểm; không biến log cũ thành test mới.

## 6. Success Criteria, dependencies và rollback

- M0 truy vết được hai failure budget, partial pages và unknown freshness; giữ nguyên cap/PII, có owner cho dữ liệu chưa mở.
- M1 có ba brief review được sau corpus audit, mỗi brief truy về evidence nội bộ và nguồn public hợp lệ;
  quyết định technical referral/defer không bị ép thành content opportunity.
- M2 dùng chung planner/item/brief/Article, đọc lại evidence đúng site; negative tenant/NULL/leak controls đạt.
- M3 reviewer duyệt đúng revision, edit làm mất hiệu lực; draft lưu–reload đúng, không phát hành tự động hay gọi detector đã bỏ.
- M4 báo cáo so được hoặc giải thích vì sao chưa so được; không cam kết ranking/citation hay KPI chưa thống nhất.

**Dependencies cần xác nhận đúng lúc:** CDP owner cung cấp partition metadata/aggregate nhỏ và nghĩa taxonomy;
privacy owner duyệt free-text/suppression, retention và provider context; BA duyệt wording/ưu tiên;
content owner xác nhận corpus/canonical; chuyên gia duyệt pháp lý; runtime owner đóng acceptance liên quan MS3/MS4.
Chưa có tên người phụ trách được xác nhận thì ghi owner pending, không tự gán hoặc ước lượng ngày/chi phí chính xác.
Đây là các open facts có gate theo phase, không cần hỏi lại để hoàn thành tài liệu kế hoạch.

**Rủi ro:** corpus thiếu gây cannibalization, nguồn stale gây ưu tiên sai, sanitizer quá rộng hoặc quá hẹp,
prompt/cache làm rò evidence, status sync gây duyệt giả, provider/model drift làm so sánh sai.
**Rollback:** ngắt adapter/context và ẩn panel extension, quay về brief thủ công + draft flow hiện có;
revocation review giữ lịch sử, không đổi publishing flags. Migration additive, giữ dữ liệu/link, không drop/reset production;
nếu lộ dữ liệu thì chặn outbound, cô lập artifact/cache đúng scope và theo quy trình incident trước bật lại.
Không cần deployment để hoàn tác file plan; không có runtime nào được tạo ở lượt này.

## 7. Reporting template theo Playbook

Mỗi slice khi thực thi báo riêng, không dùng “xong Mx” thay bằng chứng:

1. **Summary:** outcome, site/phạm vi, phần đã làm và chưa làm.
2. **Audit Before Build:** view/API/state đã kiểm, gap xác nhận và evidence reference.
3. **Design Choice:** phần reuse, phần additive, guardrails được giữ.
4. **Changed Files:** backend, frontend, migration, docs; commit nếu thực sự có.
5. **New API/DB/State:** contract/schema/review record thực thêm; nêu không có nếu không thêm.
6. **Tests:** lệnh, số pass/fail thật, exit code, bug/cách sửa; phân biệt unit/integration/browser.
7. **Live Verification:** môi trường/đích, phạm vi có phép, read-back; không chạy thì ghi chưa chạy.
8. **Remaining Limits / Follow-ups:** nguồn blocked, unknown, owner, precondition và slice tiếp theo.

**Hành động đầu tiên sau khi plan được duyệt:** M0a — tạo snapshot nội bộ từ kết quả MAIN đã giữ,
đối chiếu `backend/app/cdp/service.py` với sanitized schema/partition metadata và ghi bảng budget/redaction gaps;
không cần query mới, tăng cap, gọi provider hoặc chờ toàn bộ MS4 để bắt đầu bước này.
