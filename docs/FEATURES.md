# FEATURES.md — GenSeo AI (AI SEO Automation)

**Cập nhật:** 2026-07-11
**Mục đích tài liệu này:** tham chiếu KỸ THUẬT, trung thực, cho AI/chatbot hoặc dev mới hiểu nhanh: cái gì đang **thật** (gọi API thật, dữ liệu thật), cái gì đang **mock/tắt** (trung thực gắn nhãn, không bịa), và **nên làm gì tiếp theo**. Không phải tài liệu marketing — xem `docs/PRD.md` cho mục tiêu sản phẩm tổng quan.

**Quy tắc sống còn của dự án này** (đọc trước khi sửa bất cứ gì): tuyệt đối không hiển thị số liệu bịa/giả cho user thật. Khi không có dữ liệu thật, phải hiển thị trạng thái trung thực ("chưa cấu hình", "chưa đủ dữ liệu") thay vì đoán/mock. Lịch sử dự án từng có vài lần vi phạm nguyên tắc này (xem mục "Sự cố đã sửa" bên dưới) — luôn cảnh giác khi thêm module mới.

---

## 1. Trạng thái nhanh theo module

| Module | Trạng thái | Ghi chú |
|---|---|---|
| SEO Audit (crawl + chấm điểm 5 trục) | ✅ Thật | Crawl thật, AI Fix Center, xuất CSV/PDF |
| Index Manager | ✅ Thật | **1 URL / lô nhỏ** (`/index/check`, `/index/inspect-bulk`): 3 lớp thật GSC URL Inspection → Google Search → crawler heuristic. **Quét toàn site (Bulk Scan)**: gọi GSC URL Inspection thật (dùng chung `IndexManager.inspect_url_via_gsc`), trần **500 lượt/workspace/ngày** — vượt trần thì rơi về crawler heuristic. KHÔNG dùng lớp 2 (cào google.com/search) ở bulk vì Google chặn ở quy mô sitemap. Mỗi URL lưu `check_method` (`gsc_api` \| `crawler`) và hiển thị nhãn nguồn trên bảng + CSV |
| GSC Command Center | ✅ Thật | Multi-account, coverage, indexing, daily report |
| GA4 Integration | ✅ Thật | Theo workspace + fallback service account dùng chung. Một chỗ duy nhất quyết định credential: `ga4_service.get_ga4_client()` (workspace JSON → `GOOGLE_SERVICE_ACCOUNT_PATH`), cả tab GA4 (`ga4_service`) lẫn ROI Intelligence (`roi_service`) đều gọi hàm này |
| Dashboard Overview | ✅ Thật | Đã vá bug hiển thị nhầm site (07/2026) |
| Traffic Anomaly | ✅ Thật | |
| Content Engine (sinh bài AI) | ✅ Thật | Guardrail chính sách tự động + chấm E-E-A-T |
| Content Score vs SERP | ✅ Thật | Cào trang thật + fallback SERP DataForSEO→SerpAPI→Serper |
| Content Planner/Calendar/Cluster Plan | ✅ Thật | |
| Content Decay | ✅ Thật | AI viết lại qua Celery + Gemini thật |
| Internal Links | ✅ Thật | |
| Content Health | ✅ Thật (logic đúng) | Workspace test hiện 0 bài viết — chưa có tải thật để soi |
| Rank Tracker | ✅ Thật | + **Dự báo xu hướng 30 ngày** (hồi quy tuyến tính thật trên `RankHistory`, xem mục 3) |
| Backlink Monitor | ✅ Thật | |
| Social Backlink Hub | ✅ Thật | |
| Link Building | ✅ Thật | |
| GEO Monitor | ✅ Thật (đã vá 07/2026) | Trước đó Gemini tự đoán — đã sửa dùng `ai_visibility_service` thật |
| AI Defense (Entity Authority check) | ✅ Thật (đã vá 07/2026) | Trước đó mentions bịa số — đã sửa dùng API thật (OpenAI/Perplexity/Gemini/Google AIO) |
| AIO Intelligence | ✅ Thật | |
| AI Visibility Service | ✅ Thật | Engine thật cho GEO — ChatGPT/Gemini/Perplexity/Google AIO + **DeepSeek/Grok** (mới thêm 07/2026) |
| SEO Intelligence OS (Knowledge→Policy→Guardrail) | ✅ Thật | Tự động tiêm guardrail vào 8 module sinh AI |
| ROI / Content ROI | ✅ Thật | |
| Competitive Intelligence | ✅ Thật | |
| Client Portal | ✅ Thật | Đã bỏ 100% dữ liệu giả (phát hiện nghiêm trọng nhất từng có, đã vá) |
| Weekly Summary / KPI Dashboard | ✅ Thật | |
| SEO Automation (workflow engine) | ⚠️ Có sẵn, chưa dùng thật | 0 workflow chạy trong workspace test — cần khách hàng thật dùng để kiểm chứng ở scale |
| AI Chat | ✅ Thật | Trợ lý grounded theo dữ liệu thật toàn workspace |
| User Mgmt / Settings / Connector | ✅ Thật | Test kết nối thật 12 dịch vụ (xem mục 4) |
| **Local SEO Suite** | ❌ **TẮT (Sắp ra mắt)** | GBP sync / geo-grid rank / NAP check đều chưa có tích hợp thật — trung thực gắn nhãn, không bịa |
| API Health Dashboard | ✅ Thật (mới 07/2026) | 12 dịch vụ, circuit breaker thật, cảnh báo Telegram tự động |
| llms.txt | ✅ Thật (mới 07/2026) | Check thật + generator thật (xem mục 3) |

---

## 2. Kiến trúc / quy ước quan trọng (đọc trước khi sửa)

- **Không có Alembic.** Migration cột mới = raw SQL trong `app/main.py::_run_column_migrations()`, chạy AUTOCOMMIT mỗi boot, lỗi được log warning (không silent).
- **`resolve_gsc_property()`** (`app/integrations/gsc_client.py`) — điểm dùng chung BẮT BUỘC cho MỌI nơi cần gọi GSC: tự thử 3 định dạng property (bare/trailing-slash/`sc-domain:`). Đây là điểm sinh bug nhiều nhất lịch sử dự án (gần nhất: Dashboard/AI Chat hiển thị nhầm dữ liệu site khác vì rơi vào fallback `sites[0]` sai). **Bất kỳ code mới nào gọi GSC phải qua hàm này, không tự viết logic retry riêng.**
- **`app/services/web_scraper.py`** — điểm dùng chung cho: cào trang thật (`scrape_url`) + chuỗi fallback SERP thật (`get_serp_data`: DataForSEO → SerpAPI → Serper.dev). Dùng chung bởi `content_scoring.py`, `aio_intelligence_service.py`, `ai_visibility_service.py`.
- **`app/services/trend_forecast.py`** — hồi quy tuyến tính thuần Python (không phụ thuộc numpy/scipy), dùng cho MỌI dự báo xu hướng dựa trên dữ liệu lịch sử thật. **Không bao giờ dùng LLM để "đoán" số liệu tương lai** — đã có tiền lệ sai (`ai_copilot.py`'s `predicted_score` là số Gemini đoán, không phải toán thật — biết để không lặp lại).
- **`app/core/geo_engines.py`** — registry tập trung cho trọng số các nền tảng AI-visibility (Google AIO 30/90, Gemini 25/90, ChatGPT 20/90, Perplexity 15/90, DeepSeek 10/90, Grok 5/90) — thang giảm 5 điểm/bậc, ưu tiên "độ tin cậy trích dẫn cho SEO" hơn thị phần thô.
- **`app/services/agent_readiness.py` + `agent_readiness_generators.py`** — mọi check/generator mới tự động xuất hiện ở Fix Center UI (data-driven qua `GENERATOR_FIELDS`/`GENERATOR_RELEVANCE`), không cần sửa frontend.
- **`app/services/api_health_service.py`** — điểm dùng chung cho MỌI check kết nối API bên thứ 3 (dùng bởi cả `/settings/test/*` route VÀ cron quota-check hằng ngày) — thêm dịch vụ mới ở đây, không viết trùng logic ở nơi khác.

---

## 3. Thay đổi lớn gần đây (07/2026, có thể liệt kê cho chatbot biết "vừa mới sửa gì")

1. **UI/UX responsive fix** — ~20 trang, lỗi tràn/che nội dung ở tablet/mobile.
2. **SEO Intelligence OS mở rộng guardrail** — từ 3 module (content_engine/content_planner/seo_audit) lên 8 module AI-generation.
3. **Đóng nốt Phase 2-5 từ audit cũ** — CSV import crash, GA4 parse bug, 6 điểm hổng GSC-retry, Local SEO honest-disable, fetch-fail UI còn sót.
4. **Sửa bug Dashboard/AI Chat hiển thị nhầm site khác** (GSC `sites[0]` fallback sai) — nghiêm trọng, ảnh hưởng số liệu thật hiển thị cho user.
5. **Content Score vs SERP** — nâng độ chính xác (cào trang thật thay vì đoán theo snippet).
6. **Sửa dữ liệu bịa nghiêm trọng ở GEO Monitor + AI Defense Entity Check** — trước đó Gemini tự đoán mentions ChatGPT/Perplexity, đã thay bằng API thật. Thêm DeepSeek + Grok.
7. **Dashboard cảnh báo API chủ động** — 2→12 dịch vụ theo dõi, circuit breaker gắn vào 5 điểm gọi API thật, cảnh báo Telegram tự động khi có dịch vụ chuyển trạng thái xấu.
8. **llms.txt** — check thật (matbao.in, matbao.net, sale.ai.vn, canvato.net, wiki.matbao.net đã xác nhận có sẵn file hợp lệ) + generator tạo file mới.
9. **Dự báo ranking 30 ngày** — hồi quy tuyến tính thật trên `RankHistory`, từ chối trung thực khi thiếu dữ liệu (thường workspace mới chỉ có 1-4 điểm dữ liệu thật/từ khóa).

## Sự cố đã sửa (để không lặp lại)

- Client Portal từng hiển thị 100% dữ liệu báo cáo giả cho khách hàng thật — nghiêm trọng nhất lịch sử dự án.
- GEO Monitor + AI Defense Entity Check từng bịa số liệu ChatGPT/Perplexity bằng cách để Gemini tự đoán.
- Dashboard Overview + AI Chat từng hiển thị dữ liệu GSC của 1 site hoàn toàn khác (do fallback sai).
- Outreach "won" từng lỗi 500 — nguyên nhân thật là thiếu cột DB `outreach_prospect_id`, không phải enum như đoán ban đầu.

---

## 4. Phụ thuộc dịch vụ bên ngoài — trạng thái thật (07/2026)

| Dịch vụ | Trạng thái | Ghi chú |
|---|---|---|
| Gemini | ✅ Kết nối tốt | |
| DataForSEO | ✅ Kết nối tốt | Balance ~$28 |
| Perplexity | ✅ Kết nối tốt | |
| OpenAI | ✅ Đã cấu hình | Dùng cho AI Visibility real-check |
| SerpApi | ✅ Kết nối tốt | ~211 searches còn lại |
| Gemini Image (Imagen 4) | ✅ Kết nối tốt | |
| Google Service Account | ✅ Kết nối tốt | Dùng fallback GA4 |
| Telegram | ✅ Kết nối tốt | Bot `@seomarketingmatbao_bot` |
| **ValueSERP** | ⚠️ Hết credit | `topup_credits_remaining: 0`, auto top-up tắt — cần bạn nạp tiền. Có fallback SerpApi nên không hỏng chức năng. |
| **Matbao Search** | ⚠️ Thiếu key | `MATBAO_SEARCH_KEY` chưa set → HTTP 403. Có fallback SerpApi nên không hỏng chức năng. |
| BrightData | ❌ Chưa cấu hình | |
| Originality.ai | ❌ Chưa cấu hình | |
| WordPress (auto-fix) | ❌ Chưa cấu hình | Từng trỏ site demo chết (`tbsupellex.com`) — đã xoá config, giờ báo trung thực "chưa cấu hình" |
| DeepSeek / Grok | ❌ Chưa cấu hình | Checker đã sẵn (thật), chỉ cần set `DEEPSEEK_API_KEY`/`GROK_API_KEY` khi cần dùng |

---

## 5. Cần cải thiện tiếp theo (đề xuất, chưa làm)

Ưu tiên theo mức độ tác động thật, không phải đoán:

1. **Local SEO Suite** — hiện tắt hoàn toàn (GBP sync, geo-grid rank, NAP check). Nếu có khách hàng cần đa địa điểm/local business, đây là gap thật cần xây integration thật (không dùng lại approach mock cũ).
2. **Backlink index depth** — không thể so với Ahrefs (35 nghìn tỷ backlink) — thực tế hạ tầng, không nên cố cạnh tranh trực diện, nên tiếp tục dựa vào DataForSEO/API bên ngoài.
3. **Content score NLP real-time nâng cao hơn** — hiện đã có cào trang thật + topic/LSI coverage; có thể nâng thêm entity-extraction thật (không chỉ Jaccard word-overlap) nếu cần chính xác hơn nữa.
4. **Mở rộng thêm nền tảng AI-search** — Copilot (Microsoft)/ChatGPT Shopping/Google AI Mode cần scraping/automation nặng hơn (không có API chat-completion công khai) — để riêng, chưa làm.
5. **GSC snapshot thành time-series thật** — hiện GSC snapshot chỉ lưu on-demand (không có cron định kỳ), nên forecast traffic (khác dự báo ranking) chưa khả thi trung thực. Cần cron thật + đổi cách tính delta (hiện tính live 2 API call, không đọc lại lịch sử lưu).
6. **AI-visibility/GEO forecast** — có cron thật từ 04/2026 nhưng opt-in + còn non 2.5 tháng — có thể làm dự báo trend cho GEO score khi dữ liệu tích lũy đủ dài hơn.
7. **SEO Automation workflow engine** — code đã có, cần khách hàng thật dùng ở scale để phát hiện bug thật (hiện 0 lượt chạy thật).
8. **Trọng số DeepSeek/Grok** trong công thức GEO Score đã set (10/90, 5/90) dựa số liệu thị phần 07/2026 — nên rà lại định kỳ (thị phần AI thay đổi nhanh).
9. **Offsite backup thật (S3/B2)** — hiện chỉ có backup local cùng server, chưa có bản offsite thật — cần credential/quyết định từ chủ dự án.
10. **matbao.vn** — 1 trong các domain thật của tài khoản, hiện chưa có `/llms.txt` (các domain khác đã có) — có thể tạo bằng generator có sẵn nếu cần SEO cho domain này.

---

*Tài liệu này nên được cập nhật mỗi khi có thay đổi lớn về trạng thái thật/mock của 1 module, để chatbot/dev luôn có bức tranh đúng hiện tại — không dựa vào comment cũ trong code (đã có tiền lệ comment stale gây hiểu nhầm, xem mục 2).*

### CDP M2 — Internal evidence review (2026-12-10)
Existing planner item modal includes an internal evidence/audit tab with scoped GET/PUT,
optimistic version + readback, unknown/partial provenance and pending human review.
No generation, revision approval or publication. See [contract](API-CDP-SEO-GEO.md) and [test log](TEST-LOG-CDP-SEO-GEO.md).
