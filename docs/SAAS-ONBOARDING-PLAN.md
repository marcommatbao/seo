# Kế hoạch kỹ thuật: GenSEO AI thành dịch vụ SaaS đa khách hàng (multi-tenant)

**Nhánh khảo sát:** `security/fix-high-c01-c06` (HEAD `f8db09a`), ngày 13/10/2026.
**Gốc repo:** `/home/coder/workspace/projects/seo-secmerge/` — mọi đường dẫn `backend/...`, `frontend/...` dưới đây tính từ gốc này.
**Trạng thái:** CHỈ ĐỌC, chưa sửa file nào. Mọi dẫn chứng `file:line` là dòng thật trên nhánh này.

## Quyết định đã chốt (đầu vào)

- A: một bản dùng chung nhiều khách (multi-tenant), không phải mỗi khách một instance.
- Khách tự nhập khoá API (Gemini, DataForSEO, Serper/SerpApi, PSI...). Mắt Bão không trả chi phí API cho khách.
- Google: một OAuth app chung của Mắt Bão, chỉ scope đọc `webmasters.readonly` + `analytics.readonly` (+ `openid email profile`). Một lần "Kết nối Google" phục vụ cả GSC lẫn GA4.

---

## 0. Hiện trạng đã xác minh (và chỗ lệch so với giả định ban đầu)

| Giả định ban đầu | Kết quả xác minh | Dẫn chứng |
|---|---|---|
| ~20 khoá dịch vụ chỉ đặt được qua env | Đúng. 24 khoá/credential trong `Settings`; `GEMINI_API_KEY` là **bắt buộc khi boot** (`Field(...)`) nên app không khởi động nếu thiếu, trái với mô hình "khách tự nhập" | `backend/app/config.py:50-53`, `:86-230` |
| Trang Cài đặt chỉ có nút test | Đúng. `/settings/status` trả cờ `*_configured` từ env, mọi endpoint `require_admin`; không có ghi | `backend/app/api/routes/settings.py:92-115`, `:122-214`; `frontend/src/app/settings/page.tsx:70-148` |
| GSC scope gồm `webmasters` (ghi) | Đúng | `backend/app/integrations/gsc_client.py:33-36` |
| Token GSC lưu file `/app/keys/gsc_token_ws{id}.json` | Đúng, qua `KeyManager` (Fernet nếu có `KEY_ENCRYPTION_SECRET`, không thì plain JSON). **Token file còn chứa cả `client_secret` của OAuth app** | `backend/app/core/key_manager.py:144-209`; `backend/app/api/routes/gsc_command_center.py:182-190` |
| Có `GSC_SHARED_TOKEN_WORKSPACES` | Đúng, cho phép ws X dùng token ws 1 | `backend/app/core/key_manager.py:58-66`, `:183-186` |
| GA4 dùng service account | Đúng: `workspace.ga4_credentials_json` → fallback `GOOGLE_SERVICE_ACCOUNT_PATH`. **Thêm:** `connect_ga4` có chế độ `__reuse_existing__` copy SA JSON của workspace khác sang (admin-only) — trong SaaS đây là rò credential chéo tenant | `backend/app/services/ga4_service.py:36-68`, `:484-490`; `backend/app/api/routes/ga4.py:47-48` |
| SA dùng chung ở index_manager, index_scheduler, bulk_index_checker, traffic_anomaly, content_roi_service, routes/index_mgr, settings | Đúng, nhưng có **HAI file SA khác nhau**: (1) `GOOGLE_SERVICE_ACCOUNT_PATH=/app/keys/service-account.json` (GA4, health) và (2) `data/service_account.json` do admin upload qua UI cho Index Manager — thư mục `data/` không có volume nên mất khi redeploy | `backend/app/services/index_manager.py:48`, `:59-107`; `backend/docker-entrypoint.sh:4-8`; `docker-compose.yml` (khối `x-backend-common`); `backend/app/services/image_persistence.py:4-6` |
| Có `User.workspace_ids` + `assert_workspace_access` | Đúng. **Nhưng:** `admin` thấy mọi workspace; `workspace_ids` rỗng = thấy tất cả. Chỉ chặn ở lớp tạo user | `backend/app/middleware/auth_middleware.py:163-183`; `backend/app/api/routes/auth.py:24-38` |
| Auto-create admin qua `ADMIN_EMAIL`; Microsoft SSO | Đúng. Không có self-signup: `/auth/register` yêu cầu admin; SSO tự tạo user bị chặn vì `workspace_ids` rỗng | `backend/app/services/auth_service.py:318-371`; `backend/app/api/routes/auth.py:110-126`, `:261-298` |
| `KeyManager` mã hoá Fernet theo workspace | Đúng một nửa: Fernet là **một khoá toàn hệ thống** (`KEY_ENCRYPTION_SECRET`), áp cho cột `EncryptedString` và file token; không phải khoá riêng từng workspace | `backend/app/core/key_manager.py:77-138`; `backend/app/core/encrypted_types.py` |

Phát hiện thêm quan trọng cho multi-tenant (chưa nằm trong 46 lỗi đã vá):

1. **Tạo workspace trùng `site_url` đã soft-delete sẽ "hồi sinh" và ghi đè workspace cũ** (kể cả WP password, Telegram) — trong SaaS, khách B thêm URL khách A từng xoá sẽ chiếm toàn bộ dữ liệu bài viết/từ khoá của A. `backend/app/api/routes/workspace.py:154-182`. Ngoài ra `Workspace.site_url` là `unique=True` toàn bảng (`backend/app/models/workspace.py:24`) nên hai khách không thể cùng theo dõi một domain.
2. **Circuit breaker toàn cục theo tên API** (`circuit:gemini:state` trong Redis): một khách nhập khoá Gemini sai 5 lần sẽ mở circuit cho **mọi** khách. `backend/app/infrastructure/circuit_breaker.py:62-79`; `backend/app/core/gemini.py:87-106`.
3. **Gemini client là singleton process-level** tạo từ env một lần. `backend/app/core/gemini.py:42-52`. Tương tự `ai_visibility_service.py:105-178` cache client OpenAI/DeepSeek/Grok/Gemini trên instance singleton.
4. **Index Manager có route không ràng buộc workspace**: `/index/inspect-url`, `/index/inspect-bulk`, `/index/accelerate` dùng SA toàn cục, bất kỳ user đăng nhập nào gọi được cho bất kỳ `site_url` nào. `backend/app/api/routes/index_mgr.py:74-135`, `:157-165`.
5. **Cache Redis không có tenant**: `cache:kw_cluster:{workspace_id or 0}` và `cache:content_gap:{... or 0}` — thiếu workspace_id thì mọi tenant dùng chung kết quả; `fallback_chains` cache `cache:{data_type}:{key}` không có workspace. `backend/app/services/keyword_intelligence.py:382`, `:698`; `backend/app/infrastructure/fallback_chains.py:113`.
6. **Bảng `gsc_accounts` có cột `refresh_token_encrypted` nhưng không bao giờ được ghi** (route `/accounts/connect` chỉ lưu alias+site_url) — bảng chết, có thể thay bằng bảng kết nối Google mới. `backend/app/models/gsc_command_center.py:51-67`; `backend/app/api/routes/gsc_command_center.py:776-787`.
7. **Không có endpoint ngắt kết nối/thu hồi Google** (grep `delete_token|disconnect|revoke` trong routes gsc/ga4/workspace: không có). `KeyManager.delete_token` tồn tại nhưng không ai gọi.
8. `/gsc-command/wordpress/auto-submit` gọi Indexing API bằng OAuth token với `GSC_SCOPES` (không có scope `indexing`) nên sẽ bị Google 403; mặc định `workspace_id=1`. `backend/app/api/routes/gsc_command_center.py:602-658`.
9. `GET /auth/users` trả **toàn bộ** user, `PATCH/DELETE /users/{id}` chỉ kiểm vai trò, không kiểm cùng tổ chức. `backend/app/api/routes/auth.py:146-199`.
10. Không có Alembic. Migration là `ADD COLUMN IF NOT EXISTS` trong `_run_column_migrations()` + script rời trong `backend/migrations/`. `backend/app/main.py:168-414`; `backend/migrations/encrypt_workspace_secrets.py`.
11. Có pattern test cô lập sẵn (FastAPI + `dependency_overrides` + SQLite): `backend/tests/test_workspace_isolation_group_b.py`, `test_gsc_oauth_state.py`, `test_gsc_token_isolation.py`, `test_workspace_scope_hardening.py`.

---

## 1. Bảng kiểm kê khoá / credential dùng chung

Ký hiệu cột "Sau này": **T** = khoá của tenant (khách nhập), **M** = khoá của Mắt Bão (env, chỉ cho vận hành nội bộ / account nội bộ), **Bỏ** = không đưa vào gói SaaS, **WS** = đã theo workspace, giữ nguyên.

### 1.1 Khoá dịch vụ bên thứ ba

| Khoá (config.py) | Nơi đọc hiện tại (file:line) | Sau này | Ghi chú |
|---|---|---|---|
| `GEMINI_API_KEY` (`config.py:50`) | Trung tâm: `core/gemini.py:49` (singleton). Đọc trực tiếp ~45 chỗ: `routes/ai_chat.py:470,491`; `routes/ai_visibility.py:242`; `routes/articles.py:1494-1495`; `routes/content_ai.py:806,1305,1669`; `routes/content_planner.py:936,986`; `routes/content.py:712,715`; `routes/seo_audit.py:1039,1084,1196,1255`; `routes/workspace.py:98`; `services/ai_copilot.py:313-315`; `ai_defense_service.py:41`; `ai_engine.py:111,118`; `aio_intelligence_service.py:74`; `ai_visibility_service.py:170-174`; `audit_scheduler.py:395-399`; `calendar_service.py:241,268,397`; `competitive_intel_service.py:315`; `competitor_analyzer.py:219,258`; `content_engine.py:289-291`; `content_image_generator.py:134-136`; `decay_analyzer.py:112`; `geo_audit.py:59`; `geo_monitor.py:118-120`; `imagen_service.py:13,31`; `image_pipeline.py:41,225`; `internal_link_injector.py:94`; `internal_link_suggester.py:178,220`; `keyword_cannibalization.py:23`; `keyword_intelligence.py:54`; `keyword_intent_classifier.py:23`; `local_seo_service.py:61,91`; `serp_content_advisor.py:68,77`; `smart_scheduler.py:68-72`; `traffic_anomaly.py:68-75`; `weekly_summary.py:378-385`; `integrations/image_generator.py:23`. **Bỏ qua Settings, đọc thẳng env:** `content_quality_free.py:126`, `gemini_inline.py:11`, `gemini_brief.py:17`, `gemini_article.py:11` | **T** | Bắt buộc cho mọi tính năng AI. Phải bỏ `Field(...)` để app boot được khi không có env. |
| `DATAFORSEO_LOGIN/PASSWORD` (`config.py:86-87`) | `dataforseo_service.py:30-33,781`; `rank_tracker_service.py:27-29`; `routes/rank_tracker.py:151,158,176`; `backlink_service.py:28-51`; `competitive_intel_service.py:252`; `audit_scheduler.py:410-412`; `quota_tracker_service.py:110-114`; `api_health_service.py:97-100`; `health_monitor.py:136`; `routes/settings.py:74-78,100` | **T** | Khách nhập cặp login/password; lưu dạng JSON mã hoá. |
| `SERPAPI_KEY`, `VALUESERP_API_KEY` (`config.py:162,164`) | `serp_service.py:17-20` (`get_valueserp_key`); `fallback_chains.py:37,45`; `ai_visibility_service.py:242,251,933,940`; `competitive_intel_service.py:262,290`; `integrations/serpapi_client.py:39` (**đọc env thẳng**); `quota_tracker_service.py:73-77`; `api_health_service.py:267-296`; `rank_scheduler.py:326-327` | **T** | Tuỳ chọn; thiếu thì rank tracker/AI visibility ở trạng thái "chưa cấu hình". |
| `SERPER_API_KEY` (`config.py:163`) | `keyword_sources/serper_service.py:37`; `serp_analysis.py:74` | **T** | Tuỳ chọn. |
| `PSI_API_KEY` (`config.py:165`) | `cwv_service.py:65` (trả **demo data** khi thiếu — phải đổi thành "chưa cấu hình"); `seo_audit_crawler.py:71` (đã trả None đúng) | **T** | Miễn phí, khách tự tạo. |
| `PERPLEXITY_API_KEY` (`config.py:168`) | `ai_visibility_service.py:812-821`; `api_health_service.py:151-157` | **T** | Tuỳ chọn. |
| `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `GROK_API_KEY` (`config.py:171-180`) | `ai_visibility_service.py:118-159`; `routes/geo_score.py:124,373` đọc `os.environ[cfg["api_key_env"]]` theo `core/geo_engines.py:38-121` | **T** | GEO/AI Visibility: engine nào thiếu khoá thì hiện "N/A — chưa cấu hình", không tính vào điểm. |
| `ORIGINALITY_API_KEY`, `GPTZERO_API_KEY`, `COPYLEAKS_*` (`config.py:196-202`) | `content_quality.py:40,61,122-123`; `content_quality_free.py:7` (env); `routes/content_ai.py:1096` (env); `routes/content_planner.py:1191` (env) | **T** | Tuỳ chọn. |
| `BRIGHTDATA_*` (`config.py:116-119`) | `competitor_analyzer.py:189-191`; `api_health_service.py:247-250` | **Bỏ** (giai đoạn đầu) hoặc **T** | Proxy crawler; không bắt buộc. Ẩn khỏi UI khách. |
| `MATBAO_SEARCH_*` (`config.py:157-159`) | `competitive_intel_service.py:186-189,243`; `api_health_service.py:437-442` | **M** (chỉ account nội bộ) hoặc **Bỏ** | API nội bộ Mắt Bão; không cấp cho khách. |
| `TELEGRAM_BOT_TOKEN/CHAT_ID` (`config.py:183-184`) | Toàn cục: `ai_visibility_service.py:1065,1124`; `api_health_service.py:319-350`. Theo workspace đã có: `workspace.telegram_bot_token` (`models/workspace.py:86-87`), `telegram_service.py:66-72` | **WS** (giữ theo workspace), **M** cho `OPS_TELEGRAM_BOT_TOKEN` (`telegram_service.py:49-60`) | Sửa 2 chỗ đọc toàn cục trong `ai_visibility_service.py` sang `send_from_workspace`. |
| `WP_SITE_URL/USERNAME/APP_PASSWORD` (`config.py:219-221`) | `content_engine.py:478-486`; `api_health_service.py:412-427`; `routes/settings.py:110` | **Bỏ** | Legacy; workspace đã có `wp_username/wp_app_password`. Xoá fallback env. |
| `BLOGGER_BLOG_ID`, `TUMBLR_*` (`config.py:108-112`) | `social_publisher.py:24-27,57` | **Bỏ** | Không có trong gói. |
| `NANO_BANANA_*` (`config.py:215-216`; cột `workspace.nano_banana_api_key`) | Chỉ còn ở model/response | **Bỏ** | Legacy. |
| `MICROSOFT_CLIENT_*` (`config.py:209-212`) | `integrations/microsoft_oauth.py:30-52`; `routes/auth.py:204-317` | **M** | SSO nội bộ Mắt Bão (`OAUTH_ALLOWED_DOMAINS`). Khách không dùng. |
| `KEY_ENCRYPTION_SECRET` (`config.py:206`) | `core/key_manager.py:78` | **M** | Khoá mã hoá at-rest toàn hệ thống. Thêm: bắt buộc (fail boot) khi `SAAS_MODE=true`. |
| `GSC_CLIENT_ID/SECRET` (`config.py:125-126`) | `integrations/gsc_client.py:59-60`; `routes/gsc_command_center.py:170-171,186-187` | **M** | OAuth app chung. **Không** lưu `client_secret` vào bản ghi token nữa. |
| `GSC_SHARED_TOKEN_WORKSPACES` (`config.py:130`) | `core/key_manager.py:58-66,183-186` | **Bỏ** | Thay bằng "workspace chọn kết nối Google thuộc cùng account". |
| `GOOGLE_SERVICE_ACCOUNT_PATH` / `GOOGLE_APPLICATION_CREDENTIALS` (`config.py:122-123,147-154`) | `ga4_service.py:54-57`; `api_health_service.py:364-383`; `routes/settings.py:103-106`; `docker-entrypoint.sh:4-8` | **Bỏ** cho khách; **M** tạm thời cho account nội bộ tới khi re-consent GA4 | Xem 1.2. |
| `data/service_account.json` (upload UI) | `index_manager.py:48-107,398-430,1003-1052,1060-1135`; `index_scheduler.py:135,73,252`; `bulk_index_checker.py:268,802,861-883`; `routes/index_mgr.py:74-135,168-186` | **T (tuỳ chọn, nâng cao)** hoặc **Bỏ** | Xem 1.2. |
| Giới hạn toàn cục `MAX_TRACKED_KEYWORDS_PER_WORKSPACE`, `MAX_AUDIT_SCHEDULES_PER_WORKSPACE`, `MAX_SCHEDULED_CRAWL_PAGES`, `RANK_DAILY_KEYWORD_CAP`, `GEO_SCAN_DAILY_GEMINI_CAP` (`config.py:139-141,231,237`) | `rank_tracker_service.py:66`; `routes/seo_audit.py:795,831`; `audit_scheduler.py:32`; `rank_scheduler.py:689`; `geo_visibility_scheduler.py:137` | Chuyển thành **hạn mức theo gói** (mục 2.4); env giữ làm trần cứng toàn hệ thống | |

### 1.2 Google: tính năng nào thay được bằng OAuth người dùng (read-only), tính năng nào KHÔNG

| Tính năng | API / scope đang dùng | Credential hiện tại | Thay bằng OAuth khách (`webmasters.readonly` + `analytics.readonly`)? | Đề xuất |
|---|---|---|---|---|
| GSC performance, sites, sitemaps, coverage, decay, keyword rankings, daily report | `searchanalytics.query`, `sites.list`, `sitemaps.list` | OAuth file token theo workspace (`gsc_client.py:104-144`), 12 module gọi `load_credentials/get_gsc_service` (dashboard_overview, gsc_command_center, ai_defense_service, content_decay, content_roi_service, deindex_monitor_service, gsc_command_center_service, internal_link_discovery, keyword_intelligence, traffic_anomaly, weekly_summary) | **Có** — chỉ cần đổi nguồn token từ file sang DB | Giữ API, thay `load_credentials(workspace_id)` bằng `google_connections` (mục 4). |
| URL Inspection (Index Manager Layer 1, bulk scan, weekly rescan) | `urlInspection.index.inspect`, scope `webmasters.readonly` | SA `data/service_account.json` ký JWT (`index_manager.py:1003-1052`) | **Có** — endpoint này chấp nhận OAuth user có quyền trên property; quota 2.000 lần/ngày/property (Google tính theo property, không theo app). SA chỉ dùng được nếu khách thêm email SA vào property của họ | Chuyển sang token OAuth của kết nối gắn với workspace; bỏ `has_service_account()` gate; thêm "workspace chưa kết nối Google → dùng crawler heuristic, ghi rõ `check_method=crawler`" (đã có provenance `index_status.py:48-50`). |
| Google Indexing API (auto-submit, accelerate tier 1, daily auto-submit) | `urlNotifications:publish`, scope `indexing` | SA (`index_manager.py:398-430`; `index_scheduler.py:125-180`); `/wordpress/auto-submit` dùng OAuth sai scope (`gsc_command_center.py:622-640`) | **KHÔNG** — cần scope `indexing` (ghi) và tài khoản gọi phải là **Owner** của property; Google chỉ cho phép chính thức với trang JobPosting/BroadcastEvent | Giai đoạn đầu: **ẩn khỏi gói SaaS** (giữ IndexNow + ping sitemap, không cần auth). Giai đoạn sau (tuỳ chọn "nâng cao"): khách upload SA JSON **của chính họ** theo workspace (cột `gsc_credentials_json` đang có, `models/workspace.py:77`), hướng dẫn thêm email SA làm Owner trong GSC; quota 200/ngày thuộc project của khách. Không bao giờ dùng SA Mắt Bão cho khách. |
| GA4 overview/top pages/channels/organic conversions, ROI, anomaly enrichment, Content ROI | GA4 Data API `runReport`, scope `analytics.readonly` | SA (`ga4_service.py:36-68`; `roi_service.py:309`; `content_roi_service.py:211-213`; `traffic_anomaly.py:148-161`) | **Có** — `BetaAnalyticsDataClient(credentials=<user Credentials>)` hoạt động với OAuth user | Thay `get_ga4_client(workspace)` để nhận `google_connections` + `ga4_property_id`. |
| Liệt kê GA4 property để khách chọn | GA4 Admin API `accountSummaries.list` (`https://analyticsadmin.googleapis.com/v1beta/accountSummaries`), scope `analytics.readonly` | Chưa có (`requirements.txt` không có `google-analytics-admin`) | **Có** | Gọi REST bằng `httpx` với Bearer token (không cần thêm thư viện) hoặc thêm `google-analytics-admin`. |
| Health check "Google SA" | File SA tồn tại | `api_health_service.py:364-383` | — | Đổi thành "số kết nối Google hoạt động / cần kết nối lại" theo account. |

---

## 2. Mô hình tenant

### 2.1 Kết luận: cần bảng `accounts` (tổ chức/khách hàng) trên `users` và `workspaces`; `workspace_ids` không đủ

Lý do, có dẫn chứng:

1. `admin` hiện bỏ qua mọi kiểm tra workspace (`auth_middleware.py:163-164`) và là người duy nhất được tạo workspace (`routes/workspace.py:147`, kèm MFA). Khách phải tự thêm website nên cần "admin của tenant" ≠ "admin toàn hệ thống".
2. `workspace_ids` rỗng = thấy tất cả (`auth_middleware.py:181-183`; `kpi_service.py:116-129`; `routes/workspace.py:123-127`). Chỉ an toàn khi "tất cả" bị chặn trong phạm vi tổ chức.
3. Khoá API, gói, hạn mức, trạng thái thanh toán cần một chủ thể; workspace là website, không phải khách hàng.
4. Kết nối Google thuộc về người (tài khoản Google), dùng chung cho nhiều website của cùng khách.
5. `ClientAccount` (client portal, `models/client_portal.py:43-67`, JWT `role=client` `client_portal_service.py:115`) là "khách của agency" gắn 1 workspace — không dùng làm tenant; giữ nguyên hoặc ẩn.

### 2.2 Lược đồ đề xuất (migration kiểu `ADD COLUMN IF NOT EXISTS` theo `main.py:168`)

```
accounts
  id, name, slug (unique), status ('trial'|'active'|'suspended'|'closed'),
  plan_code (FK plans.code), plan_overrides_json (nullable),
  owner_user_id (FK users.id), billing_ref (mã đơn hàng/khách Mắt Bão, nullable),
  trial_ends_at, activated_at, suspended_at, allow_env_fallback (bool, default false),
  created_at, updated_at

plans (seed, không phải UI)
  code ('internal'|'starter'|'pro'|...), max_websites, max_tracked_keywords,
  max_crawl_pages_per_audit, max_audit_schedules, max_members,
  daily_ai_calls_cap (nullable), features_json (list module bật)

users         + account_id (FK, nullable cho superadmin), + email_verified_at, + invited_by
workspaces    + account_id (FK, NOT NULL sau backfill), + google_connection_id (FK, nullable)
              - bỏ unique(site_url) → unique(account_id, site_url)
```

Backfill (script `backend/migrations/002_accounts_backfill.py`, idempotent): tạo `accounts.id=1 "Mắt Bão nội bộ"` (`plan_code='internal'`, `allow_env_fallback=true`), gán mọi user có `role != superadmin` và mọi workspace vào account 1. Superadmin: `account_id=NULL`.

### 2.3 Vai trò

| Vai trò | Phạm vi | Thay đổi so với hiện tại |
|---|---|---|
| `superadmin` | Mắt Bão. `account_id=NULL`. Thấy danh sách account, gói, usage, bật/tắt; **không** đọc khoá API/token của khách (API chỉ trả fingerprint) | Giữ `require_superadmin` (`auth_middleware.py:110-116`). Các route hạ tầng (`/settings/*`, `/health/quota*`, `/index/upload-service-account`, `/health/status`) chuyển từ `require_admin` sang `require_superadmin`. |
| `admin` | **Admin của tenant**: tạo/sửa website, nhập khoá, kết nối Google, mời thành viên trong `account_id` của mình | `assert_workspace_access`: admin chỉ qua nếu `workspace.account_id == user.account_id`. `GET/PATCH/DELETE /auth/users` lọc theo `account_id`. Bỏ `require_mfa_if_admin` trên tạo workspace cho tenant admin (giữ cho superadmin) — xem câu hỏi mở 4. |
| `editor`, `viewer` | Trong account; `workspace_ids` giới hạn thêm (rỗng = mọi website của account) | Giữ `enforce_viewer_readonly` (`main.py:645-700`). |
| `client` (ClientAccount) | Không đổi | Ẩn module Client Portal với gói SaaS cho tới khi quyết định (câu hỏi 5). |

Hàm kiểm tra mới (thay cho `assert_workspace_access` hiện tại, giữ chữ ký để không sửa ~60 route):

```python
# backend/app/middleware/auth_middleware.py
def assert_workspace_access(workspace_id, user, db=None) -> None:
    # 1. superadmin -> qua
    # 2. ws = cache per-request (request.state) hoặc query Workspace.id/account_id
    # 3. ws.account_id != user.account_id -> 404 (không lộ tồn tại)
    # 4. account.status != active/trial -> 402/423 "Tài khoản tạm ngưng"
    # 5. role admin -> qua; else workspace_ids rỗng hoặc chứa id -> qua; else 403
```

Vì chữ ký cũ không có `db`, dùng `SessionLocal()` ngắn hoặc một cache `workspace_id → account_id` trong Redis TTL 60s (invalidate khi tạo/xoá workspace). Khuyến nghị: thêm dependency `require_workspace_access` mở rộng để nạp `Workspace` một lần vào `request.state.workspace`, còn `assert_workspace_access` giữ nguyên tên để tương thích test hiện có.

### 2.4 Hạn mức theo gói gắn ở đâu

Một module `backend/app/services/plan_limits.py`:

```python
def get_limits(account) -> Limits            # plans + plan_overrides_json, trần cứng = env
def check_or_raise(account, metric, delta=1)  # 402 PLAN_LIMIT_REACHED {metric, used, limit}
def usage(account) -> dict                   # websites, tracked_keywords, scheduled_audits, crawl_pages_30d, ai_calls_today
```

Điểm móc (thay số env hiện tại):

| Hạn mức | Chỗ hiện tại đọc env | Móc mới |
|---|---|---|
| Số website | không có | `routes/workspace.py:151` `create_workspace` |
| Từ khoá theo dõi | `rank_tracker_service.py:66` | giữ hàm, lấy limit từ `get_limits(account)` |
| Trang crawl / lịch audit | `routes/seo_audit.py:795,831`; `audit_scheduler.py:32` | như trên |
| Rank check/ngày, GEO scan/ngày | `rank_scheduler.py:689`; `geo_visibility_scheduler.py:137` | cap theo account (Redis counter `usage:{account_id}:{metric}:{yyyymmdd}`) |
| Thành viên | không có | `routes/auth.py:114` `register_user` (tenant admin mời) |

Vì khách dùng khoá của chính họ, chi phí API không phải của Mắt Bão; hạn mức chủ yếu để phân gói và bảo vệ hạ tầng (crawl, worker). Thêm "AI calls/ngày" chỉ như trần an toàn.

### 2.5 Luồng đăng ký / kích hoạt gói — 2 phương án đơn giản

**Phương án A — Kích hoạt bằng link (khuyến nghị cho đợt đầu, không cần tích hợp thanh toán):**
1. Sale/CS Mắt Bão (superadmin) tạo account trong console: tên khách, email chủ tài khoản, gói, `billing_ref`. Endpoint `POST /api/v1/admin/accounts` (superadmin).
2. Hệ thống gửi email "Kích hoạt GenSEO AI" chứa link một lần (token ký JWT typ=`activate`, TTL 72h, lưu jti Redis).
3. Khách mở link → đặt mật khẩu → vào onboarding (thêm website → Kết nối Google → nhập khoá).
4. Gia hạn/nâng gói: superadmin sửa `plan_code`; hết hạn → `status=suspended` (job hằng ngày), UI hiện màn "tạm ngưng", job nền bỏ qua account.
Ưu: 2-3 ngày dev, không phụ thuộc hệ thống khác, kiểm soát được ai vào. Nhược: thủ công theo từng đơn.

**Phương án B — Tự đăng ký + dùng thử, kích hoạt qua webhook/CSV:**
1. Trang `/signup` public: email, tên công ty, mật khẩu; chống spam bằng rate limit hiện có (`core/rate_limiter.py`) + xác minh email (link một lần). Tạo `account(status=trial, trial_ends_at=+14d, plan=starter)` và user `admin`.
2. Khi khách mua gói ở cổng Mắt Bão: webhook `POST /api/v1/billing/webhook` (HMAC secret) hoặc superadmin import CSV `email,plan_code,expires_at` → set `status=active`.
3. Hết trial chưa mua → `suspended` (dữ liệu giữ 30 ngày rồi job xoá).
Ưu: không cần sale tạo tay, phù hợp bán rộng. Nhược: cần chống lạm dụng (một email một trial, giới hạn gói trial nhỏ), cần hệ thống thanh toán hoặc quy trình CSV.

Cả hai dùng chung: bảng `accounts`, email service (hiện **chưa có** SMTP trong config — cần thêm `SMTP_*` hoặc dịch vụ gửi mail, mục Phase 4), trang đặt mật khẩu.

---

## 3. Lớp phân giải khoá (`resolve_key`)

### 3.1 Lưu trữ

Bảng mới `tenant_credentials`:

```
id, account_id (FK), provider (varchar 32), secret (EncryptedString — TEXT, Fernet qua key_manager),
fingerprint (varchar 12: 4 ký tự cuối + sha256[:6]), status ('unverified'|'valid'|'invalid'|'quota_exceeded'),
last_verified_at, last_error (varchar 300, không chứa khoá), created_by_user_id, created_at, updated_at
UNIQUE(account_id, provider)
```

`provider` chuẩn hoá: `gemini`, `dataforseo` (secret = JSON `{"login","password"}`), `serpapi`, `valueserp`, `serper`, `psi`, `perplexity`, `openai`, `deepseek`, `grok`, `originality`, `gptzero`, `copyleaks` (JSON email+key), `brightdata` (ẩn). Telegram giữ theo workspace. Dùng lại `EncryptedString` (`core/encrypted_types.py`) và `key_manager.encrypt_value` — không thêm cơ chế mã hoá mới.

### 3.2 API duy nhất

`backend/app/core/credentials.py`:

```python
@dataclass(frozen=True)
class ResolvedKey:
    provider: str; value: str; source: Literal["tenant","platform"]; account_id: int | None; fingerprint: str

class KeyNotConfigured(Exception):   # KHÔNG phải lỗi hệ thống; route map -> HTTP 200 {"status":"not_configured"} hoặc 409 tuỳ ngữ cảnh
    provider: str; account_id: int | None

def resolve_key(provider: str, *, account_id: int | None = None, workspace_id: int | None = None,
                required: bool = True) -> ResolvedKey | None:
    """
    Thứ tự: tenant_credentials(account) -> (chỉ khi account.allow_env_fallback) env của Mắt Bão -> None.
    workspace_id được đổi sang account_id qua cache. Không có account (route toàn cục) -> None.
    required=True -> raise KeyNotConfigured. Không log giá trị khoá (log_filter đã mask, vẫn không truyền vào log).
    """
```

Ngữ cảnh tenant để giảm sửa call-site: `backend/app/core/tenant_context.py` dùng `contextvars` (`current_account_id`, `current_workspace_id`), được set bởi (a) dependency `require_workspace_access`/`get_current_user` (từ `user.account_id`), (b) wrapper task Celery `run_in_tenant(workspace_id)` thay cho `_task_or_noop` (`tasks.py:25-29`), (c) các vòng lặp scheduler khi duyệt workspace. `resolve_key("gemini")` không tham số → lấy từ context. Nếu context trống (job toàn hệ thống) → `None`.

### 3.3 Client cache và circuit breaker theo tenant

- `core/gemini.py:45-52`: thay `_client` singleton bằng `_clients: dict[fingerprint, genai.Client]` (LRU ≤ 256). `get_gemini_model(...)` gọi `resolve_key("gemini")`; raise `KeyNotConfigured` thay vì tạo client rỗng.
- `ai_visibility_service.py:105-178`: tương tự, cache theo fingerprint.
- `DataForSEOService.__init__` (`dataforseo_service.py:30-33`): nhận `ResolvedKey` qua constructor `DataForSEOService.for_current_tenant()`.
- `CircuitBreaker.for_api(name)` (`circuit_breaker.py:75`) → `for_api(name, scope=fingerprint)` ⇒ key Redis `circuit:{name}:{scope}:state`. Một tenant hỏng không kéo tenant khác. Trạng thái circuit mở = `status='invalid'/'quota_exceeded'` hiển thị ở Cài đặt.

### 3.4 Quy ước trả về khi thiếu khoá ("chưa cấu hình", không phải lỗi, không phải số bịa)

- Response schema chung: `{"status": "not_configured", "provider": "gemini", "configure_url": "/settings/api-keys#gemini"}` HTTP 200 cho GET đọc dữ liệu; HTTP 409 `PROVIDER_NOT_CONFIGURED` cho POST hành động. Frontend có component `NotConfigured` (mục 7).
- Phải sửa các chỗ đang **bịa số**: `cwv_service.py:65-67` trả `_demo_cwv` khi thiếu PSI; GSC Command tab hiện "showing sample data" (`frontend/src/app/gsc-command/page.tsx:383`). Rà bằng grep `demo_|sample data|mock` trong routes/services (đưa vào tiêu chí nghiệm thu Phase 2).
- Job nền gặp `KeyNotConfigured`: ghi `skipped_reason='not_configured'` vào bảng kết quả (vd `RankCheckSchedule`, `BulkScanSession`), không ghi ERROR log, không gửi Telegram.

### 3.5 Không bao giờ trả khoá thô

- `GET /api/v1/account/credentials` → `[{provider, configured, fingerprint, status, last_verified_at, last_error, used_by:[module...]}]`.
- `PUT /api/v1/account/credentials/{provider}` body `{secret}` → lưu, chạy test (tái dùng `api_health_service.check_*` nhưng nhận khoá tham số thay vì `get_settings()`), trả trạng thái. `DELETE` → xoá.
- Audit log (`audit_log_service.log_action`) ghi `CREDENTIAL_SET/REMOVED` với `entity_name=provider`, không ghi payload.
- Test tự động: duyệt mọi response schema/JSON của `/account/*`, `/workspaces/*`, `/settings/*` không chứa chuỗi khoá (pattern trong `core/log_filter.py:26-60`), tương tự `tests/test_session_and_secrets_group_e.py`.
- Bỏ `GlobalSettingsResponse` cho tenant; `/settings/status` chỉ superadmin.

### 3.6 Phạm vi refactor call-site

~45 vị trí Gemini + ~15 DataForSEO + ~12 SERP + ~8 khác (bảng 1.1). Cách làm an toàn từng bước: (1) thêm `resolve_key` và cho `get_settings().X` **vẫn** là fallback khi `account.allow_env_fallback` (account 1) → hành vi nội bộ không đổi; (2) đổi từng nhóm provider; (3) test "tenant không có `allow_env_fallback` và không có khoá → mọi tính năng AI trả `not_configured`, không gọi Google" bằng cách monkeypatch `genai.Client` để fail nếu được gọi.

---

## 4. OAuth Google hợp nhất

### 4.1 Đánh giá code hiện tại

- Tốt (giữ): `state` ngẫu nhiên 32 byte, PKCE bắt buộc, bản ghi flow trong Redis TTL 600s, pop một lần, callback lấy `workspace_id` từ bản ghi chứ không từ query, kiểm lại user và quyền ở callback (`gsc_command_center.py:65-88,96-137,140-159`; test `tests/test_gsc_oauth_state.py`). Đủ chống CSRF/login-CSRF cho bước code.
- Thiếu/sai cần sửa: scope ghi `webmasters` (`gsc_client.py:33-36`); token lưu file + volume `keys_data` dùng chung api/worker (`docker-compose.yml`), file chứa `client_secret`; không verify `id_token` (chưa xin `openid`) nên không biết email Google nào đã kết nối; không có ngắt kết nối/thu hồi; refresh không có khoá chống đua giữa 2 worker uvicorn + 3 worker Celery (`gsc_client.py:123-128` ghi đè file); callback redirect cứng về `/gsc-command` (`:90-92`); lỗi chỉ `error=oauth_failed` không phân biệt "từ chối scope".

### 4.2 Thiết kế

**Bảng `google_connections`** (thay thế file token và bảng chết `gsc_accounts`):

```
id, account_id (FK), user_id (FK — người bấm kết nối), google_sub (varchar 64), google_email, google_name, google_picture,
refresh_token (EncryptedString), access_token (EncryptedString, nullable), access_token_expires_at,
granted_scopes (JSON), status ('active'|'needs_reauth'|'revoked'), last_refresh_at, last_error, created_at, revoked_at
UNIQUE(account_id, google_sub)
workspaces.google_connection_id (FK, nullable)  -- website dùng kết nối nào
workspaces.gsc_property (đã có), workspaces.ga4_property_id (đã có; bỏ ga4_credentials_json khỏi luồng khách)
```

**Theo user hay theo workspace?** Theo **account, do một user tạo**, workspace trỏ tới connection. Lý do: token là của một tài khoản Google; một khách có thể có nhiều website trên cùng tài khoản Google (không bắt kết nối lại từng website), và agency có thể có nhiều tài khoản Google. Khi user tạo kết nối rời công ty: tenant admin thấy "kết nối của user X" và có thể ngắt/kết nối lại bằng tài khoản khác.

**Scope:** `openid email https://www.googleapis.com/auth/userinfo.profile https://www.googleapis.com/auth/webmasters.readonly https://www.googleapis.com/auth/analytics.readonly`. `include_granted_scopes=true`, `access_type=offline`, `prompt=consent` (giữ như `gsc_command_center.py:114-119`). Nếu khách bỏ tick một scope → lưu `granted_scopes` thật, UI báo "GA4 chưa được cấp quyền — Kết nối lại".

**Endpoints mới** (`backend/app/api/routes/google_oauth.py`, prefix `/api/v1/google`):

| Endpoint | Auth | Việc |
|---|---|---|
| `POST /oauth/start` `{return_to}` | admin/editor của account | Tạo `state`, PKCE, lưu Redis `{user_id, account_id, return_to, code_verifier, nonce}` TTL 600; trả `auth_url` |
| `GET /oauth/callback` | public (Google gọi) | Pop state; đổi code (giữ `httpx` như hiện tại hoặc `Flow.fetch_token`); **verify `id_token`** (`google.oauth2.id_token.verify_oauth2_token` với `GSC_CLIENT_ID`, kiểm `nonce`); upsert `google_connections` theo `(account_id, sub)`; redirect `FRONTEND_URL + return_to + ?google=connected&connection_id=` hoặc `?google=error&reason=scope_denied|invalid_state|exchange_failed` |
| `GET /connections` | account | Danh sách kết nối (email, scopes, status, websites đang dùng) — không trả token |
| `DELETE /connections/{id}` | tenant admin | `POST https://oauth2.googleapis.com/revoke` (token=refresh_token), set `status=revoked`, null `workspaces.google_connection_id` của các website liên quan, audit log |
| `GET /connections/{id}/gsc-sites` | account | `sites().list()` với `permissionLevel`; cache Redis 5 phút theo connection |
| `GET /connections/{id}/ga4-properties` | account | GA4 Admin `accountSummaries.list` → `[{account, property_id, display_name}]`; cache 5 phút |
| `PATCH /workspaces/{id}` (mở rộng) | account | Chọn `google_connection_id`, `gsc_property`, `ga4_property_id`; server kiểm `connection.account_id == workspace.account_id` và property nằm trong danh sách vừa liệt kê |

**Refresh/thu hồi:** `backend/app/integrations/google_connection.py`:

```python
def get_credentials(connection_id) -> google.oauth2.credentials.Credentials
    # đọc row; nếu access_token hết hạn (<60s) -> lock Redis "gconn:refresh:{id}" (SET NX EX 30)
    # refresh bằng client_id/secret từ env (KHÔNG lưu trong row); ghi lại access_token + expires_at
    # RefreshError 'invalid_grant' -> status='needs_reauth', last_error, raise GoogleReauthRequired
def gsc_service(connection_id)   # build("searchconsole","v1", AuthorizedHttp(..., timeout=30)) — giữ GSC_REQUEST_TIMEOUT_SECONDS
def ga4_data_client(connection_id)  # BetaAnalyticsDataClient(credentials=creds)
```

`gsc_client.load_credentials(workspace_id)` / `get_gsc_service(workspace_id)` giữ chữ ký, bên trong tra `workspace.google_connection_id` → không phải sửa 12 module gọi. `ga4_service.get_ga4_client(workspace)` đổi thành: nếu `workspace.google_connection_id` → OAuth; else nếu account `allow_env_fallback` và còn SA → SA (chỉ nội bộ); else `KeyNotConfigured("google")`.

**Di trú token file hiện có:** script `backend/migrations/003_import_gsc_file_tokens.py`: đọc `/app/keys/gsc_token_ws{id}.json(.enc)` qua `key_manager._try_load`, tạo `google_connections` (account 1, `user_id`=superadmin, `granted_scopes` từ file, `google_sub`=NULL tới khi re-consent), gán `workspaces.google_connection_id`; sau đó xoá file. Vì scope mới có `analytics.readonly`, các kết nối cũ hiện cờ "cần kết nối lại để dùng GA4".

**Google verification:** làm song song theo `docs/GOOGLE-OAUTH-VERIFICATION.md` (đã có, mục 6.2 đã đối chiếu code). Điều kiện tiên quyết để quay video: Phase 3 xong (chọn GSC site + GA4 property). Lưu ý ở chế độ Testing refresh token hết hạn 7 ngày → `needs_reauth` sẽ xuất hiện đúng như mô tả tài liệu.

---

## 5. Cô lập dữ liệu giữa tenant

### 5.1 Rủi ro còn lại và cách xử lý

| # | Rủi ro | Dẫn chứng | Xử lý |
|---|---|---|---|
| R1 | Hồi sinh workspace soft-delete của tenant khác khi trùng `site_url`; unique toàn bảng | `routes/workspace.py:154-182`; `models/workspace.py:24` | Unique `(account_id, site_url)`; chỉ hồi sinh trong cùng account; soft-delete đổi `site_url` thành `...#deleted-{id}` hoặc kiểm `account_id`. |
| R2 | Celery/scheduler duyệt `db.query(Workspace).all()` không phân biệt account bị tạm ngưng, dùng khoá env cho mọi ws | `tasks.py:336,502,747,900`; `index_scheduler.py:141`; `audit_scheduler.py:255-336`; `geo_visibility_scheduler.py:141-144` | Helper `iter_active_workspaces(db)` join `accounts.status in (trial,active)`; mỗi vòng lặp set tenant context; `KeyNotConfigured` → skip có ghi nhận. |
| R3 | Circuit breaker, Gemini client, provider client toàn cục | mục 0 (2)(3) | Theo fingerprint khoá (mục 3.3). |
| R4 | Route Index Manager không ràng buộc workspace, dùng SA toàn cục | `routes/index_mgr.py:74-135,157-165` | Thêm `workspace_id` + `require_workspace_access`; dùng kết nối Google của workspace; SA Mắt Bão chỉ cho account 1. |
| R5 | Cache Redis thiếu tenant | `keyword_intelligence.py:382,698`; `fallback_chains.py:113` | Bắt buộc `workspace_id`; tiền tố `cache:a{account_id}:...`; test grep (5.2 T6). |
| R6 | `_last_check_results[current_user.id]` in-memory, `cwv_job:{job_id}` đọc không kiểm chủ | `routes/index_mgr.py:150,191`; `routes/seo_audit.py:1151-1173` | Lưu kèm `account_id`, kiểm khi đọc. |
| R7 | `/media` mount công khai không auth; ảnh sinh ra có thể là của khách | `main.py:759-760`; `image_persistence.py` | Giữ chính sách hiện tại (ảnh lên WP khách hoặc base64 vào DB); không ghi file khách vào `data/media`; nếu cần lưu file: đường dẫn `data/media/a{account_id}/...` + route có auth. |
| R8 | Log: dòng log chỉ có `ws=` không có account; token/khoá đã mask bởi `log_filter` | `core/log_filter.py`; `celery_app.py` cài mask | Thêm `account_id` vào `LogRecord` qua contextvar filter; alert ops Telegram không chứa tên miền khách nếu gửi kênh chung. |
| R9 | User management lộ toàn bộ user, sửa/xoá chéo tenant | `routes/auth.py:146-199` | Lọc `account_id`; 404 nếu khác account. |
| R10 | `/settings/status`, `/health/quota*` lộ cấu hình/số dư Mắt Bão cho tenant admin | `routes/settings.py:92-115`; `routes/health.py:26-45` | `require_superadmin`. |
| R11 | GA4 `__reuse_existing__` copy SA giữa workspace | `ga4_service.py:484-490` | Xoá chế độ này. |
| R12 | Rate limit theo `role:sub` (user) không theo tenant | `core/rate_limiter.py:29-45` | Thêm khoá `acct:{account_id}` cho route tốn tài nguyên (crawl, AI). |
| R13 | Audit log có `workspace_id` nhưng không `account_id` | `models/audit_log.py:29` | Thêm cột `account_id`; UI audit log lọc theo account. |
| R14 | Celery result backend/Redis dùng chung | `celery_app.py` | Chấp nhận (nội bộ hạ tầng), task id không lộ ra tenant khác; không trả `AsyncResult` theo id thô. |
| R15 | Xoá tenant (đóng tài khoản) phải xoá dữ liệu mọi bảng có `workspace_id` (hơn 40 model) | `backend/app/models/*` | Script `purge_account.py` duyệt metadata tìm cột `workspace_id`/`account_id`; chạy dry-run; thu hồi Google token trước. |

Cân nhắc Postgres Row-Level Security: khả thi (một engine, `SET app.account_id` mỗi request/task) nhưng codebase dùng `SessionLocal()` rải rác (ví dụ `ga4_service.py:92`, `tasks.py`) nên dễ sót; đề xuất **không** làm trong đợt này, thay bằng test tự động (5.2) + kiểm tra tĩnh.

### 5.2 Test tự động chứng minh tenant A không thấy B (`backend/tests/test_tenant_isolation.py`)

Dựa trên pattern `tests/test_workspace_isolation_group_b.py` (FastAPI app thật + `dependency_overrides` + SQLite):

- **T1 Route matrix:** fixture tạo account A (ws 1), account B (ws 2), user admin_A, editor_A, admin_B. Duyệt `app.routes` (import `app.main` với env tối thiểu), chọn mọi route có tham số `workspace_id` hoặc `{workspace_id}`; gọi bằng admin_B tới ws 1 → kỳ vọng 403/404, không bao giờ 200. Danh sách ngoại lệ phải rỗng hoặc có lý do ghi trong test.
- **T2 Kiểm tra tĩnh:** đọc source `app/api/routes/*.py` (như `tests/test_resource_limits_group_c.py:37` đọc `app/main.py`): hàm nào nhận `workspace_id` mà không gọi `require_workspace_access`/`assert_workspace_access` → fail.
- **T3 resolve_key:** A có Gemini `KA`, B có `KB`, env có `KENV`: `resolve_key("gemini", account_id=A).fingerprint == fp(KA)`; B không có khoá và `allow_env_fallback=False` → `KeyNotConfigured`; account 1 → `KENV`.
- **T4 Job nền:** chạy `daily_traffic_anomaly_check` với monkeypatch `genai.Client.__init__` ghi lại `api_key` → mỗi lần gọi khớp đúng account của ws đang xử lý; ws của account `suspended` không được gọi.
- **T5 Google:** user A gọi `PATCH /workspaces/1 {google_connection_id: <của B>}` → 403; `GET /google/connections` của A không chứa id của B; `load_credentials(ws_B)` không bao giờ đọc row của A.
- **T6 Cache key:** grep source mọi chuỗi `cache:`/`get_redis().set*` phải chứa `account_id` hoặc `workspace_id` (danh sách ngoại lệ: `oauth_flow:`, `circuit:` có scope, `usage:`).
- **T7 Không lộ khoá:** mọi response của `/account/credentials`, `/workspaces`, `/google/connections` không khớp regex khoá trong `core/log_filter.py` và không chứa giá trị khoá đã nhập.
- **T8 Hồi sinh workspace:** B tạo ws với `site_url` A đã soft-delete → B có ws mới, ws cũ của A không đổi.
- **T9 Users:** admin_B `GET /auth/users` không thấy user của A; `PATCH /users/{id_A}` → 404.

---

## 6. Giai đoạn triển khai (mỗi giai đoạn deploy được riêng)

Ước lượng: ngày công dev thủ công (1 dev backend chính + 1 dev frontend từ Phase 2). Tổng ≈ 38-50 ngày; Phase 2 và 3 có thể chạy song song sau Phase 1.

### Phase 0 — Merge MR bảo mật (0,5 ngày)
- Phạm vi: merge `security/fix-high-c01-c06` lên prod; chạy `pytest` (tests/ hiện có) xanh.
- Nghiệm thu: 46 lỗi IDOR/SSRF/rate-limit đóng; `KEY_ENCRYPTION_SECRET` đã đặt trên prod (bắt buộc cho các phase sau); `python -m migrations.encrypt_workspace_secrets` đã chạy (0 giá trị plaintext).
- Rủi ro: thiếu `KEY_ENCRYPTION_SECRET` → mọi khoá khách sau này lưu `plain:`.

### Phase 1 — Nền tảng tenant (5-7 ngày)
- Phạm vi: bảng `accounts`, `plans`; cột `account_id` trên `users`/`workspaces`; backfill account 1; `assert_workspace_access` kiểm account; unique `(account_id, site_url)` + sửa hồi sinh; user management lọc account; tenant admin tạo workspace trong account; route hạ tầng → superadmin; `plan_limits.py` + móc `max_websites`; `tenant_context.py`.
- File chính: `backend/app/models/workspace.py`, `backend/app/models/auth.py`, `backend/app/models/account.py` (mới), `backend/app/middleware/auth_middleware.py`, `backend/app/api/routes/workspace.py`, `backend/app/api/routes/auth.py`, `backend/app/main.py` (`_run_column_migrations`), `backend/migrations/002_accounts_backfill.py`, `backend/app/services/plan_limits.py` (mới).
- Nghiệm thu đo được: T1, T2, T8, T9 xanh; người dùng nội bộ hiện tại không thấy khác biệt (smoke 10 màn hình chính); `GET /api/v1/settings/status` bằng token admin thường → 403.
- Rủi ro: sót route tự query `Workspace` không qua guard (T2 bắt); `admin` nội bộ mất quyền toàn hệ thống → nâng họ lên `superadmin` trước khi deploy.

### Phase 2 — Kho khoá tenant + `resolve_key` (8-12 ngày, chia nhỏ)
- 2a (3 ngày): bảng `tenant_credentials`, `core/credentials.py`, API `/account/credentials`, UI Cài đặt > Khoá API (nhập/test/xoá/trạng thái), `GEMINI_API_KEY` thành optional, `health_monitor`/`api_health_service` nhận khoá tham số.
- 2b (3 ngày): Gemini — `core/gemini.py` cache theo fingerprint, circuit breaker theo scope, đổi 45 call-site sang `resolve_key`/`get_gemini_model()`; xoá 5 chỗ `os.getenv("GEMINI_API_KEY")`.
- 2c (2 ngày): DataForSEO, SerpApi/ValueSERP/Serper, PSI (bỏ demo CWV).
- 2d (2 ngày): Perplexity/OpenAI/DeepSeek/Grok (GEO), Originality/GPTZero/Copyleaks, Telegram toàn cục → workspace; gỡ WP/Blogger/Tumblr/NanoBanana env.
- 2e (1 ngày): component `NotConfigured` frontend + rà "sample data".
- File chính: `backend/app/config.py`, `backend/app/core/credentials.py` (mới), `backend/app/core/gemini.py`, `backend/app/infrastructure/circuit_breaker.py`, `backend/app/services/dataforseo_service.py`, `backend/app/services/serp_service.py`, `backend/app/services/ai_visibility_service.py`, `backend/app/services/api_health_service.py`, `backend/app/api/routes/account_credentials.py` (mới), `frontend/src/app/settings/api-keys/page.tsx` (mới).
- Nghiệm thu: T3, T7 xanh; `grep -rn "get_settings()\.\(GEMINI_API_KEY\|DATAFORSEO_\|SERPAPI_KEY\|SERPER_API_KEY\|PSI_API_KEY\|PERPLEXITY_API_KEY\|OPENAI_API_KEY\)" app` chỉ còn trong `core/credentials.py`; app boot với env không có `GEMINI_API_KEY`; tenant thử không có khoá: 100% màn hình AI hiện "chưa cấu hình", 0 lỗi 500 (kiểm log); nhập khoá sai → trạng thái `invalid` trong ≤ 10s, không ảnh hưởng tenant khác (T4 biến thể).
- Rủi ro: regress nội bộ do call-site sót → giữ fallback env cho account 1; thời gian refactor lớn → làm theo provider, deploy từng bước.

### Phase 3 — OAuth Google hợp nhất (8-10 ngày; song song với Phase 2 sau Phase 1)
- Phạm vi: bảng `google_connections`; routes `/google/*`; scope mới; verify `id_token`; refresh có lock; revoke; liệt kê GSC sites + GA4 properties; `PATCH /workspaces` chọn connection/property; `gsc_client.load_credentials` đọc DB; `ga4_service.get_ga4_client` OAuth; URL Inspection qua OAuth; ẩn Indexing API cho tenant không có SA riêng; script di trú token file; xoá `GSC_SHARED_TOKEN_WORKSPACES`; UI Kết nối Google + chọn property.
- File chính: `backend/app/integrations/gsc_client.py`, `backend/app/integrations/google_connection.py` (mới), `backend/app/api/routes/google_oauth.py` (mới), `backend/app/api/routes/gsc_command_center.py` (bỏ OAuth cũ), `backend/app/services/ga4_service.py`, `backend/app/services/index_manager.py`, `backend/app/services/bulk_index_checker.py`, `backend/app/services/index_scheduler.py`, `backend/app/api/routes/index_mgr.py`, `backend/migrations/003_import_gsc_file_tokens.py`, `frontend/src/app/settings/google/page.tsx` (mới), `frontend/src/app/workspaces/page.tsx`.
- Nghiệm thu: T5 xanh; test state/PKCE hiện có (`test_gsc_oauth_state.py`) chuyển sang route mới và xanh; consent screen chỉ 5 scope (chụp màn hình); kết nối 1 lần → cả tab GSC Command và GA4 có dữ liệu thật; ngắt kết nối → Google "Third-party access" không còn app; `/app/keys` không còn file `gsc_token_ws*`; workspace nội bộ di trú chạy bình thường; URL Inspection trả `check_method=gsc_api` với OAuth khách.
- Rủi ro: Google chưa xác minh → giới hạn 100 user/7 ngày (vận hành với test users trong lúc chờ); mất `refresh_token` nếu khách đã từng consent mà không `prompt=consent` (giữ `prompt=consent`); quota URL Inspection theo property.

### Phase 4 — Onboarding tự phục vụ + kích hoạt gói (6-8 ngày)
- Phạm vi: phương án A (link kích hoạt) hoặc B (signup + trial) theo câu hỏi 1; email (SMTP/provider mới trong config); đặt mật khẩu; wizard 3 bước (website → Google → khoá); trang Gói & hạn mức; móc đủ hạn mức (từ khoá, crawl, audit, thành viên); job tạm ngưng khi hết hạn; màn "tài khoản tạm ngưng"; console superadmin quản lý account.
- File chính: `backend/app/api/routes/signup.py` (mới), `backend/app/api/routes/admin_accounts.py` (mới), `backend/app/services/email_service.py` (mới), `backend/app/services/plan_limits.py`, `frontend/src/app/signup|activate/page.tsx`, `frontend/src/app/onboarding/page.tsx`, `frontend/src/app/settings/plan/page.tsx`, `frontend/src/app/admin/accounts/page.tsx`.
- Nghiệm thu: khách mới từ email → dashboard có dữ liệu GSC trong ≤ 10 phút không cần Mắt Bão can thiệp (đo bằng kịch bản E2E Playwright); vượt hạn mức → 402 có `metric/used/limit`; account `suspended` → mọi API dữ liệu 423, job nền bỏ qua (T4).
- Rủi ro: spam signup (phương án B) → rate limit + xác minh email + captcha; email vào spam.

### Phase 5 — Job nền và hạ tầng theo tenant (4-6 ngày)
- Phạm vi: `iter_active_workspaces`, tenant context trong Celery (`run_in_tenant`) và 8 scheduler trong `main.py:896-1016`; `KeyNotConfigured` → `skipped_reason`; cap theo account (Redis usage counter); sửa cache key (R5, R6); `account_id` vào log và audit log; rate limit theo account cho route nặng; `purge_account.py`.
- File chính: `backend/app/tasks.py`, `backend/app/celery_app.py`, `backend/app/services/scheduler_guard.py` (thêm helper), `backend/app/services/audit_scheduler.py`, `backend/app/services/index_scheduler.py`, `backend/app/services/geo_visibility_scheduler.py`, `backend/app/services/keyword_intelligence.py`, `backend/app/infrastructure/fallback_chains.py`, `backend/app/core/log_filter.py`, `backend/app/models/audit_log.py`.
- Nghiệm thu: T4, T6 xanh; chạy beat 24h trên staging với 3 account (1 không khoá, 1 khoá sai, 1 đúng): 0 ERROR log từ account thiếu khoá, account khoá sai không làm circuit account đúng mở; log mọi dòng có `account=`.
- Rủi ro: job dài (bulk scan 500 URL/ngày/ws) nhân theo số tenant → cần giới hạn theo gói và queue riêng.

### Phase 6 — Bộ test cô lập + hardening + Google verification hoàn tất (4-5 ngày)
- Phạm vi: hoàn thiện T1-T9 thành CI gate; rà lại 1.1 bằng grep; pen-test nhanh theo `security-audit` checklist cho route mới; quay video, nộp xác minh Google (theo docs); tài liệu vận hành (tạo account, tạm ngưng, xoá).
- Nghiệm thu: CI chạy `pytest tests/test_tenant_isolation.py` bắt buộc; Verification Center = verified; `docs/ARCH.md` mục Multi-tenant cập nhật (hiện ghi token ở file, `docs/ARCH.md:105-110`).
- Rủi ro: Google xét duyệt kéo dài 2-6 tuần → không chặn go-live nội bộ/khách thử (test users).

---

## 7. Danh sách màn hình cần mockup (BA/UX dựng trước khi code)

Mỗi màn ghi rõ các trạng thái: **trống / đang tải / chưa cấu hình / lỗi / thành công**.

1. **Kích hoạt tài khoản / Đăng ký** (`/activate?token=` hoặc `/signup`): form email, tên công ty, mật khẩu; trạng thái link hết hạn, email đã tồn tại, mật khẩu yếu.
2. **Xác minh email** (chỉ phương án B): đã gửi / gửi lại / xác minh thành công.
3. **Onboarding bước 1 — Thêm website**: tên, URL (chuẩn hoá `https://`), loại nền tảng (WordPress/khác, phần WP creds để sau); lỗi URL trùng trong tài khoản; hạn mức website.
4. **Onboarding bước 2 — Kết nối Google**: nút "Kết nối Google" (giải thích 2 quyền chỉ đọc), sau consent: danh sách property GSC (hiện `permissionLevel`, không tìm thấy → hướng dẫn thêm property ở GSC), danh sách GA4 property (không có → "Bỏ qua, cấu hình sau"); trạng thái từ chối scope, state hết hạn, tài khoản Google đã kết nối trước đó.
5. **Onboarding bước 3 — Khoá API**: Gemini (bắt buộc cho AI, link tạo khoá), DataForSEO, SerpApi/ValueSERP, PSI, Perplexity… (tuỳ chọn, có thể bỏ qua); mỗi ô: nhập → "Kiểm tra" → chip trạng thái; nêu "tính năng dùng khoá này".
6. **Hoàn tất onboarding / Dashboard lần đầu**: checklist 3 việc, cái nào thiếu hiện CTA; dashboard với dữ liệu thật hoặc ô "chưa cấu hình".
7. **Cài đặt > Khoá API** (tenant): bảng provider, fingerprint `••••ab12`, trạng thái (chưa nhập / hợp lệ / không hợp lệ / hết quota, lần kiểm cuối), nút thay/xoá (xác nhận), lịch sử thay đổi (audit).
8. **Cài đặt > Kết nối Google**: danh sách kết nối (email Google, ảnh, quyền đã cấp, websites đang dùng, trạng thái hoạt động / cần kết nối lại / đã thu hồi), nút "Kết nối tài khoản khác", "Ngắt kết nối" (cảnh báo website nào mất dữ liệu).
9. **Website > Cài đặt**: chọn kết nối Google + property GSC + property GA4 (dropdown từ API), WordPress creds (giữ), Telegram (giữ); trạng thái "kết nối này cần cấp lại quyền GA4".
10. **Component chung "Chưa cấu hình"** dùng trong GSC Command, GA4/ROI, Rank Tracker, Keyword Intel, Content Engine, GEO/AI Visibility, SEO Audit (CWV): icon + "Tính năng này cần X" + nút "Cấu hình" + (nếu lỗi khoá) "Khoá X không hợp lệ — cập nhật"; khác biệt rõ với "Chưa có dữ liệu" và "Đang tải".
11. **Gói & hạn mức**: tên gói, ngày hết hạn, thanh usage (website 2/3, từ khoá 150/500, trang crawl tháng, lịch audit, thành viên), nút "Liên hệ nâng gói"; trạng thái sắp hết hạn / hết hạn.
12. **Thành viên** (tenant): mời qua email, vai trò admin/editor/viewer, gán website; trạng thái lời mời chờ.
13. **Tài khoản tạm ngưng / hết hạn** (toàn màn): lý do, liên hệ, dữ liệu giữ đến ngày.
14. **Console Mắt Bão (superadmin) > Accounts**: danh sách (tên, gói, trạng thái, số website, kích hoạt lần cuối), tạo account + gửi link kích hoạt, đổi gói, tạm ngưng/khôi phục, xem usage; không có nút xem khoá/token.
15. **Trang công khai** cho Google verification: trang chủ giới thiệu, `/privacy`, `/terms` (nội dung theo `docs/GOOGLE-OAUTH-VERIFICATION.md` mục 9).

---

## 8. Câu hỏi còn mở cho chủ sản phẩm (tối đa 6)

1. **Bán gói qua kênh nào?** Có cổng thanh toán/portal Mắt Bão có webhook, hay sale tạo tay? → chọn phương án A hay B ở mục 2.5, và có cần trial không.
2. **Khách điển hình là doanh nghiệp 1-3 website hay agency nhiều website/nhiều tài khoản Google?** → quyết định hạn mức gói, có cho nhiều kết nối Google trong một account, và có bật Client Portal/White-label cho khách.
3. **Giữ hay bỏ Google Indexing API trong gói SaaS?** Bỏ (khuyến nghị đợt đầu) hay cho khách upload service account riêng (hướng dẫn thêm Owner trong GSC, hỗ trợ sẽ tốn công).
4. **Tenant admin có bắt buộc bật 2FA không?** Hiện admin phải có MFA mới tạo website (`routes/workspace.py:147`); với khách sẽ cản onboarding — đề xuất: khuyến khích, không bắt buộc; bắt buộc chỉ với superadmin.
5. **Module nào ẩn với khách?** Các phần nội bộ Mắt Bão: nền tảng `matbao_news`/`cms_headless`, Matbao Search, Connector API, Client Portal, BrightData, KPI Dashboard nhân viên. Cần danh sách module theo gói để `features_json`.
6. **Khi khoá của khách hết quota/không hợp lệ, hoặc gói hết hạn:** chỉ báo trong app + email, hay tạm dừng job nền ngay? Và dữ liệu giữ bao lâu sau khi đóng tài khoản (đề xuất 30 ngày rồi xoá bằng `purge_account.py`)?

---

### Critical Files for Implementation

- `/home/coder/workspace/projects/seo-secmerge/backend/app/middleware/auth_middleware.py` — `assert_workspace_access`/`require_workspace_access` là điểm chặn tenant duy nhất cho ~60 route; thêm kiểm `account_id`.
- `/home/coder/workspace/projects/seo-secmerge/backend/app/config.py` — bỏ bắt buộc `GEMINI_API_KEY`, gỡ khoá legacy, thêm cờ `SAAS_MODE`/SMTP; nguồn của 24 khoá cần chuyển sang `resolve_key`.
- `/home/coder/workspace/projects/seo-secmerge/backend/app/core/gemini.py` — singleton Gemini và circuit breaker toàn cục; phải thành cache theo fingerprint khoá tenant (ảnh hưởng ~45 call-site).
- `/home/coder/workspace/projects/seo-secmerge/backend/app/integrations/gsc_client.py` — scope OAuth (bỏ `webmasters` ghi), `load_credentials/get_gsc_service` là lớp đệm cho 12 module GSC; chuyển từ file token sang `google_connections`.
- `/home/coder/workspace/projects/seo-secmerge/backend/app/api/routes/gsc_command_center.py` — luồng OAuth hiện có (state/PKCE trong Redis) làm nền cho route `/google/*` mới; chứa Indexing API sai scope cần gỡ.
- `/home/coder/workspace/projects/seo-secmerge/backend/app/services/ga4_service.py` — `get_ga4_client` là nơi duy nhất cần đổi SA → OAuth cho GA4/ROI/anomaly.
- `/home/coder/workspace/projects/seo-secmerge/backend/app/api/routes/workspace.py` — tạo website bởi tenant admin, sửa lỗi hồi sinh workspace chéo tenant, chọn kết nối Google/property.
---

## 9. Quyết định của chủ sản phẩm (13/10/2026)

| Câu hỏi | Quyết định | Hệ quả cho kế hoạch |
|---|---|---|
| 1. Kích hoạt gói | **Tự đăng ký + dùng thử** (phương án B, mục 2.5) | Phase 4 làm `/signup` công khai + xác minh email + trial; kích hoạt khi mua qua webhook/CSV; cần SMTP, rate limit, chống lạm dụng trial. Mockup gồm màn 1 + 2 (xác minh email). |
| 2. Khách điển hình | **Cả doanh nghiệp lẫn agency, phân theo gói** | `plans` có ≥ 2 gói (vd Starter: 1-3 website, 1 kết nối Google, ít thành viên; Agency: nhiều website, nhiều kết nối Google, nhiều thành viên). Màn 8 (nhiều kết nối Google) và 12 (thành viên) cần cho gói Agency; Client Portal để sau. |
| 3. Indexing API | **Bỏ ở đợt đầu** | Ẩn auto-submit/accelerate tier 1 với tenant; giữ IndexNow + ping sitemap. Không cần SA của khách. |
| 4. 2FA tenant admin | **Khuyến khích, không bắt buộc** | Bỏ `require_mfa_if_admin` khi tenant admin tạo website; giữ bắt buộc cho superadmin. |
| 5. Module ẩn với khách | Chưa chốt | Mặc định ẩn các module nội bộ liệt kê ở câu 5 tới khi có danh sách. |
| 6. Hết quota / hết hạn / giữ dữ liệu | Chưa chốt | Mặc định: báo trong app + email, job nền tạm dừng khi `suspended`, giữ dữ liệu 30 ngày. |
