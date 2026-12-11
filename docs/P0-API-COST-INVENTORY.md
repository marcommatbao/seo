# P0a — Inventory chi phí API, offline

Ngày 11/12/2026; baseline `491210b`. Nguồn phạm vi: P0 trong
[masterplan](PLAN-GENSEO-GEO-AUTOMATION.md). Chỉ đọc code, thêm audit/test và tài liệu;
không đọc secret/env, query live, gọi provider, chạy migration, đổi runtime hoặc bật job.
Masterplan chưa track được giữ nguyên. GA4 do worker riêng xử lý, không sửa ở đây.

**Kết luận: pilot only, NOT_ACTIVATED; legacy unprotected.** Trần được chốt là
**1.000.000 VND/tháng chung matbao.net + matbao.in, loại hosting**. Không có bằng chứng
runtime enforce trần này. Những guard hiện có là quota/rate/circuit hoặc ledger pilot USD;
không được đổi tên thành hard cap toàn app. Code có sink không chứng minh key đã cấu hình,
workflow đang chạy hay đã bị tính tiền.

## Cách lặp lại và đọc kết quả

```bash
python3 backend/scripts/audit_paid_sinks.py > /tmp/p0-paid-sinks.json
python3 -m unittest discover -s backend/tests -p test_paid_sink_inventory.py -v
PYTHONPATH=backend python3 -m pytest --noconftest backend/tests/test_aio_pilot_budget.py -k 'not http' -q -o addopts=''
```

Tool chỉ dùng standard library/AST, quét Python trong `backend/app` và `connect`, không import
app/provider hoặc đọc environment. JSON chỉ chứa đường dẫn tương đối, dòng, ID, loại,
fingerprint AST và phân loại đã review; không xuất URL, prompt, argument, credential hay response.
Manifest [paid_sinks_manifest.json](../backend/scripts/paid_sinks_manifest.json) là snapshot
phân loại tĩnh có chủ đích, **không tự generate lại để làm test xanh**. Thêm callsite, đổi AST
argument hoặc xóa callsite làm exit 1 đến khi review cả billing, caller/fallback và cập nhật manifest.
ID = path + scope + callable + ordinal; dịch dòng không đổi ID/hash. Chèn call cùng scope có thể
đổi ordinal, cần review. Report runtime dùng dòng hiện tại; appendix dưới là snapshot lượt audit.

Các pattern: Gemini sync/async/stream, image/embed/predict, OpenAI-compatible completions/responses,
cache create, BigQuery query có `job_config`, HTTP method qua receiver phổ biến (kể cả `client2`).
Đây là heuristic, không suy đầy đủ type/call graph. Alias tùy ý, reflection, module khác, SDK mới,
wrapper mới, browser/server proxy, subprocess và dịch vụ ngoài repo có thể lọt. `.get` URL động
có false positive; `.get('field')` được bỏ qua nên URL tương đối literal có thể lọt. Hash chỉ bắt đổi
call expression, không bắt hết thay đổi config/caller/constant ở chỗ khác. Cần review thủ công
khi thêm SDK/dependency, endpoint, key, job, fallback hoặc đổi cấu hình. `reviewed` nghĩa đã gán
nhãn trong manifest, không nghĩa mọi billing uncertainty đã được giải quyết.

Snapshot: **246 candidates** = 89 `paid`, 13 `potential-paid`, 18 `metadata`,
123 `external-review`, 3 `false-positive` (dispatch nội bộ tên generate_content).
Đây là số call expression theo pattern, **không phải số request/engine/chi phí**. SDK adapter và
caller đều có thể được đếm; vòng lặp/retry có thể tạo nhiều request từ một expression.
`external-review` gồm fetch public, CMS, OAuth, Telegram, connector/Cloudflare và URL động:
đã giữ lại để review billing upstream, không gán giá 0. Danh sách đầy đủ và fingerprint ở manifest.

## Ma trận sink và guard thực tế

Quy ước: **U = unknown** (không lấy giá hiện hành qua mạng trong lượt này); **L = legacy unprotected**,
không có reserve/reconcile pilot ở callsite. Tất cả giá/rate/FX/fee và fixed subscription thực tế đều U;
không dùng comment “free/cheap”, UI pricing hoặc mặc định cap USD làm rate-card.
Key dưới đây chỉ là tên field; scope thực do credential context/account và binding workspace quyết định.

| Sink ID / mục đích, provider | File:dòng bằng chứng | Trigger / workspace, key names | Retry, timeout, usage và nguồn giá cần có | Cap coverage |
|---|---|---|---|---|
| GEMINI-TEXT — adapter text/stream Google | `backend/app/core/gemini.py:108,117,121,130,137` | Services/routes dùng get_gemini_model; settings.GEMINI_API_KEY, GEMINI_MODEL | HTTP 45s ở :29/:64; circuit breaker, không monetary admission; `_Resp` chỉ expose text, không receipt usage. SDK retry/version còn cần pin/kiểm | L |
| GEMINI-TEXT — draft + continuation | `backend/app/services/content_engine.py:429,454` | content route :96, tasks.py:447; workspace request → tenant settings | Continuation là attempt trả phí khác; max output không bound input/billing. Usage không được ghi vào ledger | L |
| GEMINI-CACHE — tạo/lưu prompt cache | `backend/app/services/content_engine.py:54` | generation cache miss theo key fingerprint, per process/day | TTL 86400s; lỗi chuyển inline (:71). Cache storage/token fees U; cache miss/race nhiều process cần tính, không chỉ generation tokens | L |
| GEMINI-TEXT — authoring stream/inline | `backend/app/services/gemini_brief.py:227`, `gemini_article.py:272`, `gemini_inline.py:150` | content_ai brief/article/inline; GEMINI_API_KEY và model config | Brief có idle/total deadline (:235,239); stream disconnect/partial vẫn có thể billed. Không durable usage receipt | L |
| GEMINI-TEXT — direct routes, bypass adapter | `backend/app/api/routes/content_ai.py:927,1326,1430,1570,1798`; `ai_chat.py:497`; `content_planner.py:990`; `articles.py:1431` | prompt ảnh, detect headings, optimize, advisory, chat, publish enrichment; workspace/auth của từng caller | SDK direct, timeout/output/config khác nhau; không được suy adapter guard phủ mọi call. Usage/fees U | L |
| GEMINI-IMAGE + image planning | `backend/app/services/content_image_generator.py:191,292`; `imagen_service.py:78`; `image_pipeline.py:59`; `backend/app/integrations/image_generator.py:33` | content images, content_ai batch (:662), tasks.py:512, calendar; GEMINI_API_KEY, IMAGE_MODEL_FEATURED/SECTION | Image planner cũng là text call; image retries `_MAX_RETRIES + 1`, wait_for. Imagen MAX_RETRIES=2, timeout40s (:73–108); executor vẫn có thể chạy sau timeout. Token/image/mode rate U | L |
| GEMINI-TEXT — GEO helpers + direct brief | `backend/app/services/ai_visibility_service.py:733,1160,1223,1319,1367,1426`; `backend/app/api/routes/ai_visibility.py:300` | Manual scan/suggest, scheduler, prompt generation, competitors, cluster, sentiment; GEMINI_API_KEY | Scan giới hạn prompt 15 (:254), semaphore3 (:312) chỉ bound fanout. Helper calls vẫn phát sinh ngoài selected engine observations. Không usage ledger | L |
| GEO-OPENAI-COMPAT — OpenAI, DeepSeek, xAI | `backend/app/services/ai_visibility_service.py:149,165,181,659` | scan provider-specific getters; OPENAI/DEEPSEEK/GROK_API_KEY và *_MODEL; thiếu key skip | Shared chat call max_tokens600, SDK retry/timeout không explicitly đặt ở constructors; cần bound trước admission. Không web browsing tool tại call này; usage không reconcile | L |
| PERPLEXITY — GEO + analysis + decay | `backend/app/services/ai_visibility_service.py:783`; `aio_intelligence_service.py:199`; `decay_analyzer.py:79` | GEO scan; AIO_AI_PROVIDER selection; decay diagnosis; PERPLEXITY_API_KEY | HTTP8s GEO;60s AIO. Sonar/sonar-pro + search/context fees U; GEO payload chưa explicit max output. Timeout ≠ no charge | L |
| SERPAPI — AIO, SERP, rank, trends | `backend/app/services/web_scraper.py:79,96`; `competitive_intel_service.py:281,303`; `rank_tracker_service.py:688`; `backend/app/integrations/serpapi_client.py:92` | GEO AIO prebatch, research/rank/competitive, tool wrapper; SERPAPI_KEY hoặc api_key argument | scraper có client2 follow-up lấy AIO qua serpapi_link; HTTP30s; GEO batch90s. Search credits/engine cost + subscription U. Không receipt ledger | L |
| DATAFORSEO — SERP/AIO, keyword/volume/difficulty/domain/backlinks | `backend/app/services/dataforseo_service.py:65`; `backlink_service.py:32`; `rank_tracker_service.py:31` | nhiều service; GEO ngay cả khi chỉ cần postprocess volume (:338); DATAFORSEO_LOGIN/PASSWORD | central _post HTTP60s/circuit; GEO outer AIO15s, volume8s không hủy billing chắc chắn. API payload cost có thể có nhưng chưa durable reconcile; comment giá không phải tariff | L |
| SERPER — organic/PAA | `backend/app/services/serp_analysis.py:85`; `web_scraper.py:188`; `keyword_sources/serper_service.py` | SERP analysis, fallback, keyword sources; SERPER_API_KEY | analysis15s, scraper30s; fees/credits U, không giả AIO observation từ organic | L |
| VALUESERP — SERP + volume + AIO supplement | `backend/app/services/serp_service.py:122,253`; `rank_tracker_service.py:749`; `web_scraper.py:233` | rank and keyword volume, optional AIO text; VALUESERP_API_KEY | request/loop limits khác nhau; per endpoint tariff/quota U, không đồng nhất một request = một credit | L |
| MATBAO-SEARCH — internal proxy/upstream | `backend/app/services/competitive_intel_service.py:193`; `api_health_service.py:446` | enabled internal search + paid fallback; MATBAO_SEARCH_ENABLED/URL/KEY | internal HTTP15s; probe20s; upstream billing/cache/contract U. Internal domain không chứng minh free | L |
| BRIGHTDATA — proxy traffic | `backend/app/services/api_health_service.py:251,252` | health probe qua proxy; BRIGHTDATA_USERNAME/PASSWORD/HOST/PORT | 20s, metered traffic/plan U; phải audit proxy-config changes trên crawler/fetch khác | L |
| BQ-DRY-RUN / BQ-EXECUTE — CDP fixed SELECT | `backend/app/cdp/service.py:263,265,270,272,295` | CDP routes, mapped site variants từng workspace; explicit credential source (:80–99), không ADC | Dry-run và execution MAX_BYTES50MiB,100 rows, TIMEOUT, retry=None/job_retry=None; cancel best effort. 50MiB/query không phải money/month cap; billed minimum/cache/reservation/storage contract U | L; có byte bound riêng |
| ORIGINALITY / GPTZERO / COPYLEAKS — legacy quality | `backend/app/services/content_quality.py:58,146,164`; `content_quality_free.py:64,167` | quality callers; *_API_KEY, COPYLEAKS_EMAIL; free-quality còn Gemini | Originality30s; Copyleaks auth+submit30s; GPTZero HTTP; gọi Gemini fallback cũng paid. Masterplan cấm dùng ba detector: inventory để xử lý gate sau, lượt này không gọi/tắt runtime | L; policy prohibited |
| Health probes / provider metadata | `backend/app/services/api_health_service.py:84,155,272,295,394`; `quota_tracker_service.py:77,115`; `backend/app/api/routes/account_credentials.py:92–122` | settings verify, manual health/quota; scheduler weekly metadata. Key names theo provider; PSI verify là workload, không metadata | Gemini “ping”/Perplexity là generation thật; balance/account/models tách metadata (tariff U), không coi mọi health check free | L |
| UNSPLASH — fallback ảnh | `backend/app/infrastructure/fallback_chains.py:61` | registered fallback gemini_image; header placeholder trong code (chưa thấy key wiring tại đây) | HTTP15s; quota/licensing/plan U, placeholder local URL không generation receipt | L; registration ≠ proven runtime use |
| PAGESPEED — PSI workload, billing chưa xác minh | `backend/app/services/cwv_service.py:82`; `seo_audit_crawler.py:75`; `technical_auditor.py:558`; `backend/app/api/routes/account_credentials.py:114` | audit/CWV và verify key; PSI_API_KEY hoặc provider credential | Quota/contract U; verify gọi runPagespeed thật, không chỉ list/account metadata. Xem appendix dòng chính xác | L |
| EXTERNAL-REVIEW / CMS-EXTERNAL | manifest từng path/scope + dòng runtime JSON | CMS/WordPress/NextJS/news, OAuth, public fetch, PSI, Telegram, Cloudflare; keys workspace/tenant hoặc service config | Billing từng contract U; không thấy admission ledger. Không coi phát hành CMS là phí AI tự động; external proxy có thể che paid sink | Chưa chứng minh free hoặc cap |

Dòng chính xác cho mọi call expression mà detector nhận diện nằm ở appendix/JSON; một số ô trên
trỏ cả constructor/caller để giải thích chuỗi. Provider SDK có retry mặc định chưa audit theo version:
không suy “một call = một attempt” từ việc code không có vòng retry.

## Hidden fanout / fallback / đường nền cần gate cùng lúc

- `ai_visibility_service.py:261–338`: AIO thực tế ưu tiên **SerpAPI → DataForSEO cho missing**,
  khác hướng fallback ghi chung ở engine registry. Timeout có thể xảy ra sau charge của nguồn đầu;
  fallback phải có reservation riêng, giữ hold cũ uncertain. Volume fetch, helper Gemini/postprocess
  không được bỏ khỏi estimate khi UI chọn một/two engines.
- `web_scraper.py:261–308`: DataForSEO → SerpAPI → Serper; ValueSERP có helper AIO riêng,
  không tự suy là tier cuối của cùng chain. `competitive_intel_service.py:149–281`:
  Matbao Search → DataForSEO → SerpAPI; `fallback_chains.py:126–133` là registry bổ sung,
  cần trace caller khi wire gate, không coi mọi entry đã chạy live.
- `geo_visibility_scheduler.py:79,103–125,128–175`: opt-in workspace, full/quick schedules;
  Redis counter 20/15 **ước lượng units**, GET/check/INCR tách rời, fail-open khi Redis lỗi,
  cap0 unlimited, platform-key workspaces mới dùng guard. Không atomic monetary global cap;
  không phủ manual route, DataForSEO/SerpAPI hay helpers chính xác.
- `rank_scheduler.py:679–736`: cap keyword/day, platform-only, không tiền/ledger tổng.
  `config.py:212–215` giới hạn số object/crawl, rate limiter và circuit breaker cũng không bảo vệ tiền.
- `tasks.py:95–99,447,512,518,542,589,595,621,627,1002,1057` + `celery_app.py:55–56`:
  wrappers/queue/retry config và workflows có thể tới generation, ảnh, report, competitive/rank,
  traffic anomaly. max_retries config **không chứng minh** task thực sự autoretry mọi exception;
  khi implementation phải trace self.retry/autoretry, redelivery, DLQ và fallback sync.
- `content_decay.py:363–401`, `auto_optimizer.py:86–98`, `calendar_service.py:209–268`,
  `workflow_engine.py:871` là đường queue/batch/automation; `geo_score.py:416–509` và
  `aio_intelligence.py:65–106,274–339` có background entry. Frontend không phải boundary cap.
- Nhóm model phụ ở appendix: SEO audit/fix, GSC report, brief, keyword intelligence/intent/cannibalization,
  competitor, backlinks/outreach, internal links, calendar/smart scheduling, local SEO, policy,
  AI defense, ROI/report/weekly/anomaly. Tên “free”, “local analysis”, “read-only” không tự loại phí model.

## Fixed fees, grounding và phần chưa biết

| Hạng mục | Đã biết từ code/plan | Chưa biết / bằng chứng cần lấy trước activation |
|---|---|---|
| Trần/hosting | 1m VND tổng hai site, hosting excluded | Không đổi cap; net/in70/30 và category allocation chỉ proposed |
| Fixed API subscriptions, minimum/prepaid | Ledger có `fixed` USD; plan provider có thể có credits | Hợp đồng/invoice, fee kỳ, credits thực, ai trả phí shared account; không mặc định fixed=0 |
| FX/VAT/invoice fees | Chưa rate-card/FX/fee schema trong ledger | Owner finance, nguồn/effective date/version/rounding, VAT/fees có tính không, posted invoice fixture; policy U thì gate đóng |
| Grounding/search tools | Không thấy `GoogleSearch`/`google_search` grounding config trong model calls đã đọc; Perplexity search và SERP external có thật | Không kết luận grounding miễn phí hoặc app không bao giờ dùng; model/version/proxy tools/rates phải xác minh. `index_manager` google_search là HTTP search, không Google model grounding |
| Cache | Explicit Gemini caches.create TTL24h | Storage/token charges, shared multi-process creation, cached/uncached rate U |
| GA4/GSC | API readers/connectors, CDP BigQuery là đường riêng có billing risk | Binding/billing exports/connector fees cần owner evidence; GA4 worker audit độc lập, không sửa hoặc gọi live ở đây |
| Nano Banana / Bing | Nano Banana fields `config.py:289–290`, workspace encrypted fields; Bing planned trong geo registry | Không tìm thấy outbound Nano Banana call trong app scan; config ≠ sink đang chạy; không dự toán giá/calls cho engine chưa implement |
| SMTP / external platform | `email_service.py:39,45,51,57` send qua SMTP timeout20s (ngoài detector HTTP/SDK) | API/email provider metering/contract U. Hosting excluded không tự loại mọi dịch vụ bên ngoài |
| Runtime deployment | Chỉ có code evidence | Chưa xác minh job đang bật, credentials/provider account, invoices, actual usage, provider-side spend limit và external tools ngoài repo |

Nguồn giá **cần truy xuất và lưu bản đã làm sạch** ở lượt finance/rate-card sau (chưa fetch, chưa có
retrieval date nên không phải tariff hiệu lực): [Google Gemini](https://ai.google.dev/gemini-api/docs/pricing),
[OpenAI](https://openai.com/api/pricing/), [Perplexity](https://docs.perplexity.ai/getting-started/pricing),
[DeepSeek](https://api-docs.deepseek.com/quick_start/pricing), [xAI](https://docs.x.ai/docs/models),
[DataForSEO](https://dataforseo.com/pricing), [SerpAPI](https://serpapi.com/pricing),
[Serper](https://serper.dev/), [ValueSERP](https://www.valueserp.com/pricing),
[BigQuery](https://cloud.google.com/bigquery/pricing), [Bright Data](https://brightdata.com/pricing).
Với detector bị cấm, chỉ cần xác nhận không còn paid path được bật ở rollout sau; không gọi dịch vụ
để lấy giá. Với dịch vụ nội bộ/Unsplash/SMTP/CMS, cần contract/account billing của owner.
Giá UI `frontend/src/app/guide/page.tsx:366–367` và comment `dataforseo_service.py:8` là text cũ,
không dùng để tính reserve. Không đưa số đơn giá/FX từ trí nhớ vào audit.

## Evidence ledger hiện hữu và gap

| Thành phần | Bằng chứng | Đánh giá |
|---|---|---|
| Schema | `backend/app/models/aio_pilot_budget.py:8–40` | Period PK workspace/month; reservation PK workspace/key; CHECK fixed+reserved+settled<=cap, FK; chưa global billing scope, VND/FX/rate-card/provider/attempt/receipt |
| Reserve | `backend/app/services/aio_pilot_budget.py:58–96` | UPDATE lock period + conditional admission, same-key payload idempotence, positive integer micro-USD, caller transaction; nền tảng reuse tốt |
| Reconcile | service :100–137 | uncertain giữ full hold; released yêu cầu no-charge; settled<=reserved, terminal conflict reject; charge lớn hơn hold reject, chưa global freeze/invoice workflow |
| Month/config | service :19–55 | Decimal USD precision, ICT month; default299USD **không phải ngân sách user**; configure role admin, counters retained |
| Read contract | `backend/app/api/routes/ai_visibility.py:35–51` | GET pilot budget, explicitly NOT_ACTIVATED / paid_execution_available=false / legacy_scans_protected=false |
| Wiring | `rg -n 'aio_pilot_budget' backend/app` | Chỉ route read + model/service; chưa thấy reserve/reconcile trong provider execution |
| Migration | `backend/migrations/002_aio_pilot_budget.py:1–24` | DDL mặc định, explicit run_migration; không startup create_all. Không chạy/apply ở lượt này |
| Tests | `backend/tests/test_aio_pilot_budget.py:1–160` | SQLite lifecycle/concurrency/idempotence/tenant/month/role/money/rollback; HTTP test existing có privacy/tenant flags, lượt này không chạy HTTP |

PostgreSQL atomicity đang có thiết kế lock nhưng **chưa được chứng minh bằng test PostgreSQL** trong
lượt này. SQLite concurrency pass không chứng nhận PG race, multi-site global cap hay provider retry.
Không có invoice/rate/FX fixture để chứng nhận reconciliation thực tế.

## Kết quả kiểm chứng lượt P0a

- Audit CLI exit0; manifest không có new/changed/stale pattern candidates tại lúc kiểm.
- `unittest` inventory: 4 tests pass (patterns, sanitization, drift/new/stale/invalid/duplicate,
  known locations, deterministic/line shift). Không import app/main/provider.
- Pilot ledger: 11 tests pass, 1 HTTP test deselected; `--noconftest`, SQLite fixture tmp_path,
  không startup app hoặc provider. Chỉ chứng minh behavior đã test.
- Không test live, không kích hoạt cap; blockers/next code slice ở
  [mini-spec budget](MINI-SPEC-GENSEO-P0-BUDGET.md).

## Appendix — sink callsites được phân loại paid/potential/metadata

Danh sách này bổ sung ma trận ở trên; purpose là tên scope function hiện hữu. Retry/timeout/usage/rate
cho caller phụ chưa xác minh riêng là **U**, không kế thừa bound từ adapter nếu gọi SDK trực tiếp.
Để xem 123 external-review và 3 dispatch false positives, chạy CLI hoặc đọc manifest.


| Sink ID | Phân loại | Callsite / scope |
|---|---|---|
| PROVIDER-METADATA | metadata | `backend/app/api/routes/account_credentials.py:92` — `_verify` |
| PROVIDER-METADATA | metadata | `backend/app/api/routes/account_credentials.py:96` — `_verify` |
| PROVIDER-METADATA | metadata | `backend/app/api/routes/account_credentials.py:110` — `_verify` |
| PROVIDER-METADATA | metadata | `backend/app/api/routes/account_credentials.py:112` — `_verify` |
| PAGESPEED | potential-paid | `backend/app/api/routes/account_credentials.py:114` — `_verify` |
| PROVIDER-METADATA | metadata | `backend/app/api/routes/account_credentials.py:118` — `_verify` |
| PROVIDER-METADATA | metadata | `backend/app/api/routes/account_credentials.py:120` — `_verify` |
| PROVIDER-METADATA | metadata | `backend/app/api/routes/account_credentials.py:122` — `_verify` |
| GEMINI-TEXT | paid | `backend/app/api/routes/ai_chat.py:497` — `chat.event_stream` |
| GEMINI-TEXT | paid | `backend/app/api/routes/ai_visibility.py:300` — `generate_brief` |
| GEMINI-TEXT | paid | `backend/app/api/routes/articles.py:1431` — `_direct_publish` |
| GEMINI-TEXT | paid | `backend/app/api/routes/content.py:787` — `auto_improve_content` |
| GEMINI-TEXT | paid | `backend/app/api/routes/content_ai.py:1326` — `_article_to_thumbnail_prompt` |
| GEMINI-TEXT | paid | `backend/app/api/routes/content_ai.py:927` — `_heading_to_imagen_prompt` |
| GEMINI-TEXT | paid | `backend/app/api/routes/content_ai.py:1798` — `detect_headings` |
| GEMINI-TEXT | paid | `backend/app/api/routes/content_ai.py:1430` — `optimize_uploaded_article._pipeline` |
| GEMINI-TEXT | paid | `backend/app/api/routes/content_ai.py:1570` — `optimize_uploaded_article._pipeline` |
| GEMINI-TEXT | paid | `backend/app/api/routes/content_planner.py:990` — `ai_content_advisory.event_stream` |
| GEMINI-TEXT | paid | `backend/app/api/routes/gsc_command_center.py:441` — `coverage_ai_analysis` |
| GEMINI-TEXT | paid | `backend/app/api/routes/gsc_command_center.py:678` — `daily_report` |
| GEMINI-TEXT | paid | `backend/app/api/routes/seo_audit.py:1273` — `ai_analyze_cwv` |
| GEMINI-TEXT | paid | `backend/app/api/routes/seo_audit.py:1096` — `ai_fix_suggestion` |
| PROVIDER-METADATA | metadata | `backend/app/api/routes/settings.py:80` — `_dataforseo_balance` |
| BQ-DRY-RUN | metadata | `backend/app/cdp/service.py:265` — `read_rows` |
| BQ-EXECUTE | potential-paid | `backend/app/cdp/service.py:270` — `read_rows` |
| GEMINI-TEXT | paid | `backend/app/core/gemini.py:121` — `GeminiModel.generate_content` |
| GEMINI-TEXT | paid | `backend/app/core/gemini.py:117` — `GeminiModel.generate_content` |
| GEMINI-TEXT | paid | `backend/app/core/gemini.py:137` — `GeminiModel.generate_content_async` |
| SERPAPI | paid | `backend/app/infrastructure/fallback_chains.py:43` — `serpapi_fallback` |
| UNSPLASH | potential-paid | `backend/app/infrastructure/fallback_chains.py:61` — `unsplash_fallback` |
| GEMINI-IMAGE | paid | `backend/app/integrations/image_generator.py:33` — `generate_featured_image` |
| SERPAPI | paid | `backend/app/integrations/serpapi_client.py:92` — `serpapi_search` |
| GEMINI-TEXT | paid | `backend/app/services/ai_copilot.py:321` — `AICoPilot._call_gemini` |
| GEMINI-TEXT | paid | `backend/app/services/ai_copilot.py:350` — `AICoPilot._call_gemini_text` |
| GEMINI-TEXT | paid | `backend/app/services/ai_defense_service.py:80` — `_call_gemini` |
| GEMINI-TEXT | paid | `backend/app/services/ai_engine.py:150` — `AIAssistant.generate_seo_analysis` |
| GEMINI-TEXT | paid | `backend/app/services/ai_visibility_service.py:1319` — `AIVisibilityService._analyze_sentiment` |
| GEMINI-TEXT | paid | `backend/app/services/ai_visibility_service.py:733` — `AIVisibilityService._check_gemini` |
| GEO-OPENAI-COMPAT | paid | `backend/app/services/ai_visibility_service.py:659` — `AIVisibilityService._check_openai_compatible` |
| PERPLEXITY | paid | `backend/app/services/ai_visibility_service.py:783` — `AIVisibilityService._check_perplexity` |
| GEMINI-TEXT | paid | `backend/app/services/ai_visibility_service.py:1223` — `AIVisibilityService._cluster_topics` |
| GEMINI-TEXT | paid | `backend/app/services/ai_visibility_service.py:1367` — `AIVisibilityService._detect_competitors` |
| GEMINI-TEXT | paid | `backend/app/services/ai_visibility_service.py:1160` — `AIVisibilityService._generate_prompts` |
| GEMINI-TEXT | paid | `backend/app/services/ai_visibility_service.py:1426` — `AIVisibilityService.suggest_prompts` |
| PERPLEXITY | paid | `backend/app/services/aio_intelligence_service.py:199` — `PerplexityAnalyzer.analyze` |
| BRIGHTDATA | potential-paid | `backend/app/services/api_health_service.py:252` — `check_brightdata` |
| DATAFORSEO | metadata | `backend/app/services/api_health_service.py:102` — `check_dataforseo` |
| GEMINI-TEXT | paid | `backend/app/services/api_health_service.py:84` — `check_gemini` |
| MATBAO-SEARCH | potential-paid | `backend/app/services/api_health_service.py:446` — `check_matbao_search` |
| ORIGINALITY | metadata | `backend/app/services/api_health_service.py:393` — `check_originality` |
| PERPLEXITY | paid | `backend/app/services/api_health_service.py:155` — `check_perplexity` |
| SERPAPI | metadata | `backend/app/services/api_health_service.py:271` — `check_serpapi` |
| VALUESERP | metadata | `backend/app/services/api_health_service.py:294` — `check_valueserp` |
| PROVIDER-METADATA | metadata | `backend/app/services/audit_scheduler.py:428` — `AuditSchedulerService._weekly_app_health_audit` |
| PROVIDER-METADATA | metadata | `backend/app/services/audit_scheduler.py:445` — `AuditSchedulerService._weekly_app_health_audit` |
| GEMINI-TEXT | paid | `backend/app/services/auto_optimizer.py:57` — `schedule_auto_refreshes` |
| DATAFORSEO | paid | `backend/app/services/backlink_service.py:32` — `_dataforseo_request` |
| GEMINI-TEXT | paid | `backend/app/services/backlink_service.py:214` — `ai_score_backlink` |
| GEMINI-TEXT | paid | `backend/app/services/backlink_service.py:785` — `analyze_competitor_gap` |
| GEMINI-TEXT | paid | `backend/app/services/backlink_service.py:738` — `generate_outreach_email` |
| GEMINI-TEXT | paid | `backend/app/services/brief_generator.py:176` — `generate_brief_stream` |
| GEMINI-TEXT | paid | `backend/app/services/calendar_service.py:143` — `_ai_schedule_topics` |
| GEMINI-TEXT | paid | `backend/app/services/calendar_service.py:366` — `_generate_single_article` |
| GEMINI-TEXT | paid | `backend/app/services/calendar_service.py:447` — `smart_frequency_recommend` |
| GEMINI-REST | paid | `backend/app/services/competitive_intel_service.py:327` — `call_gemini_json` |
| MATBAO-SEARCH | potential-paid | `backend/app/services/competitive_intel_service.py:193` — `matbao_search` |
| SERPAPI | paid | `backend/app/services/competitive_intel_service.py:303` — `serpapi_google_trends` |
| SERPAPI | paid | `backend/app/services/competitive_intel_service.py:281` — `serpapi_search` |
| GEMINI-TEXT | paid | `backend/app/services/competitor_analyzer.py:259` — `analyze_competitor_url` |
| GEMINI-TEXT | paid | `backend/app/services/content_engine.py:429` — `ContentEngine.generate` |
| GEMINI-TEXT | paid | `backend/app/services/content_engine.py:454` — `ContentEngine.generate` |
| GEMINI-CACHE | paid | `backend/app/services/content_engine.py:54` — `_get_or_create_system_cache` |
| GEMINI-TEXT | paid | `backend/app/services/content_image_generator.py:191` — `ContentImageGenerator.analyze_sections_for_images` |
| GEMINI-IMAGE | paid | `backend/app/services/content_image_generator.py:292` — `ContentImageGenerator.generate_single_image` |
| ORIGINALITY | potential-paid | `backend/app/services/content_quality.py:58` — `check_ai_detection` |
| COPYLEAKS | potential-paid | `backend/app/services/content_quality.py:146` — `check_plagiarism_copyleaks` |
| COPYLEAKS | potential-paid | `backend/app/services/content_quality.py:164` — `check_plagiarism_copyleaks` |
| GEMINI-TEXT | paid | `backend/app/services/content_quality_free.py:167` — `check_with_gemini._run` |
| GPTZERO | potential-paid | `backend/app/services/content_quality_free.py:64` — `check_with_gptzero` |
| PAGESPEED | potential-paid | `backend/app/services/cwv_service.py:82` — `fetch_cwv` |
| DATAFORSEO | paid | `backend/app/services/dataforseo_service.py:63` — `DataForSEOService._post` |
| DATAFORSEO | metadata | `backend/app/services/dataforseo_service.py:316` — `DataForSEOService.get_balance` |
| GEMINI-TEXT | paid | `backend/app/services/decay_analyzer.py:137` — `_call_gemini_structured` |
| PERPLEXITY | paid | `backend/app/services/decay_analyzer.py:79` — `_call_perplexity` |
| GEMINI-TEXT | paid | `backend/app/services/gemini_article.py:272` — `stream_full_article` |
| GEMINI-TEXT | paid | `backend/app/services/gemini_brief.py:227` — `stream_brief` |
| GEMINI-TEXT | paid | `backend/app/services/gemini_inline.py:149` — `stream_inline_action._run_stream` |
| GEMINI-TEXT | paid | `backend/app/services/geo_audit.py:91` — `audit_url_readiness` |
| GEMINI-TEXT | paid | `backend/app/services/geo_monitor.py:312` — `GEOMonitor._generate_advisory` |
| GEMINI-IMAGE | paid | `backend/app/services/image_pipeline.py:59` — `generate_image` |
| GEMINI-IMAGE | paid | `backend/app/services/imagen_service.py:78` — `generate_image._run` |
| GEMINI-TEXT | paid | `backend/app/services/internal_link_injector.py:146` — `inject_internal_links` |
| GEMINI-TEXT | paid | `backend/app/services/internal_link_suggester.py:221` — `suggest_internal_links` |
| GEMINI-TEXT | paid | `backend/app/services/keyword_cannibalization.py:67` — `detect_cannibalization` |
| GEMINI-TEXT | paid | `backend/app/services/keyword_intelligence.py:69` — `_call_gemini` |
| GEMINI-TEXT | paid | `backend/app/services/keyword_intent_classifier.py:51` — `classify_intents` |
| SERPER | paid | `backend/app/services/keyword_sources/serper_service.py:44` — `get_paa_keywords` |
| GEMINI-TEXT | paid | `backend/app/services/link_building_service.py:161` — `OutreachEmailService.generate_email` |
| GEMINI-TEXT | paid | `backend/app/services/local_seo_service.py:104` — `GBPService.generate_gbp_post` |
| GEMINI-TEXT | paid | `backend/app/services/local_seo_service.py:74` — `GBPService.generate_review_reply` |
| GEMINI-TEXT | paid | `backend/app/services/policy_engine_service.py:83` — `_draft_policy_ai` |
| PROVIDER-METADATA | metadata | `backend/app/services/quota_tracker_service.py:115` — `QuotaTrackerService.check_dataforseo` |
| PROVIDER-METADATA | metadata | `backend/app/services/quota_tracker_service.py:77` — `QuotaTrackerService.check_serpapi` |
| DATAFORSEO | paid | `backend/app/services/rank_tracker_service.py:31` — `_dataforseo_serp` |
| SERPAPI | paid | `backend/app/services/rank_tracker_service.py:688` — `check_serp_rankings.fetch_serp` |
| VALUESERP | paid | `backend/app/services/rank_tracker_service.py:749` — `fetch_keyword_volumes` |
| GEMINI-TEXT | paid | `backend/app/services/roi_service.py:461` — `generate_monthly_report` |
| PAGESPEED | potential-paid | `backend/app/services/seo_audit_crawler.py:75` — `_fetch_psi` |
| SERPER | paid | `backend/app/services/serp_analysis.py:81` — `get_serp_overview` |
| GEMINI-TEXT | paid | `backend/app/services/serp_content_advisor.py:80` — `analyze_serp_for_content` |
| VALUESERP | paid | `backend/app/services/serp_service.py:122` — `check_single_keyword` |
| VALUESERP | paid | `backend/app/services/serp_service.py:253` — `fetch_search_volumes` |
| GEMINI-TEXT | paid | `backend/app/services/smart_scheduler.py:75` — `generate_smart_schedule` |
| PAGESPEED | potential-paid | `backend/app/services/technical_auditor.py:558` — `TechnicalAuditor._check_cwv` |
| GEMINI-TEXT | paid | `backend/app/services/traffic_anomaly.py:706` — `TrafficAnomalyDetector._generate_ai_summaries` |
| VALUESERP | paid | `backend/app/services/web_scraper.py:233` — `get_aio_text_via_valueserp` |
| SERPAPI | paid | `backend/app/services/web_scraper.py:79` — `serp_via_serpapi` |
| SERPAPI | paid | `backend/app/services/web_scraper.py:96` — `serp_via_serpapi` |
| SERPER | paid | `backend/app/services/web_scraper.py:188` — `serp_via_serper` |
| GEMINI-TEXT | paid | `backend/app/services/weekly_summary.py:408` — `_generate_ai_summary` |
