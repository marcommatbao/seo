# Vibe Host: checklist triển khai, chưa đạt deployment ready

Phạm vi 2026-11-30: thay đổi local, không deploy, không chạy migration thật.

## Kết quả kiểm chứng và giới hạn

Worker native run `554040d37e7247a4b3513eaef5f1aad1` kết thúc
`codex_turn_failed` sau khi lưu launcher, runner, Dockerfile/env example và tài liệu;
không coi worker hoàn tất. File test dự kiến chưa được lưu, nên lệnh pytest đầu
của main exit 4 với 0 test. Main đọc hai script và thêm
`backend/tests/test_vibehost_deploy_contract.py`, rồi chạy:
`python3 -m pytest tests/test_vibehost_deploy_contract.py -q --junitxml=/tmp/seo-deploy-main.xml`:
**18 passed in 0.69s**. Kiểm port đúng/sai, default port, DDL không kết nối DB,
apply thiếu URL fail closed, lỗi không lộ URL/secret và migrations 005–007
idempotent trên SQLite riêng. `python3 deploy_migrations.py` DDL-only,
py_compile hai script và git diff --check đều exit 0. Chưa kiểm PostgreSQL,
build Docker, frontend artifact/proxy hay deploy thực tế.

Đối chiếu [VIBEHOST-MIGRATION.md](VIBEHOST-MIGRATION.md) cho stack `seo` đã có PostgreSQL/Redis và source cũ `release/vibehost-20261127`. Các trạng thái platform trong tài liệu đó chưa được kiểm lại ở lượt này.

## Source và platform — còn chặn release

- Đồng bộ release đã review sang đúng nguồn GitHub trước khi build; workspace dirty không có nghĩa source remote đã đổi. Không xuất secret/history chưa kiểm.
- Local không có thư mục `connect`. App connect trong màn hình scan phản ánh khác biệt nguồn remote; không có service local để xóa.
- Repo không sửa được scanner Vibe Host. Không chấp nhận tự sinh app/DB hoặc mật khẩu provider chỉ vì scanner đề xuất. Dùng lại DB/Redis của stack chuẩn; xác minh mapping và quyền trước thao tác.
- Cần xác minh UI/platform cho phép build args, command, port, secret injection, volume bền, one-shot migration, worker/beat và giới hạn CPU/RAM/TTL. Chưa có bằng chứng các control này được hỗ trợ. Không chuyển Compose thành manifest giả định.

## Backend và migration

Working directory là `backend` (Docker: `/app`). Command API: `python deploy_start.py`.
`PORT` mặc định **8000**, chỉ nhận số nguyên 1–65535. Docker CMD dùng launcher; entrypoint hiện có vẫn xử lý service-account JSON nếu được cấu hình. Launcher exec một uvicorn foreground, không tự bật Celery/beat hay chạy runner migration.
Không còn wildcard trust forwarded headers trong CMD; operator cần xác minh reverse proxy/trusted IP và URL redirect qua ingress thực tế.

**Giới hạn quan trọng:** `app.main` hiện vẫn có create_all/column migrations và startup scheduler/publish fallback. Launcher không vô hiệu hóa chúng. Không boot thử trên DB thật để thay cho review migration hoặc kiểm soát paid/publish side effects. File main.py không thay đổi trong task này.

Review offline (không đọc .env, không mở DB):

```sh
cd backend
python deploy_migrations.py > /tmp/genseo-005-007.sql
```

Chỉ sau backup/restore và xác minh đúng đích, người vận hành chủ động chạy với `DATABASE_URL` đã được secret store inject:

```sh
python deploy_migrations.py --apply
```

Runner gọi các hàm có sẵn của 005 → 006 → 007 trong **một** `engine.begin()`; hàm `run_migrations(connection)` dùng transaction do caller sở hữu. Không fallback SQLite, không load Settings/.env, không in URL hoặc lỗi driver chứa credential. Đây là additive create_all/checkfirst, không phải schema diff validator hay thay thế toàn bộ migration lịch sử. PostgreSQL hỗ trợ transactional DDL; SQLite test chỉ chứng minh DDL/idempotence, không chứng minh rollback DDL PostgreSQL. Rollback app giữ bảng/lịch sử, không drop dữ liệu; phục hồi backup theo kế hoạch riêng khi cần.

Celery là service riêng, chỉ bật sau khi chốt side effects và tài nguyên:

```sh
celery -A app.celery_app:celery_app worker -Q critical,default,low_priority
celery -A app.celery_app:celery_app beat
```

Cần một beat và cơ chế scheduler nhất quán; xác minh concurrency thực tế trong ngân sách tài nguyên. Không thêm process nền vào API để thay control còn thiếu của platform.

## Env: core và optional

- Required theo Settings: `DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`. JWT phải là secret mạnh, ổn định; Gemini phải là credential thật. Không dùng placeholder trong `.env.example` trên deployment.
- Secure storage: `KEY_ENCRYPTION_SECRET` phải là Fernet key hợp lệ; mang **đúng key hiện hữu** cùng dữ liệu/token đã mã hóa. Không sinh lại ngầm. Field hiện optional và có đường fallback trong code; không coi đó là bảo đảm mã hóa an toàn.
- Infrastructure: `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` trỏ đúng Redis chuẩn; không dùng localhost mặc định trong service tách biệt. `POSTGRES_PASSWORD` trong template phục vụ Compose, không phải yêu cầu tạo DB Vibe mới.
- Routing: `FRONTEND_URL`, `CORS_ORIGINS` (JSON list), `BACKEND_API_URL`; xác minh public origin thực tế. Không nới auth/CORS để chữa kết nối.
- Bootstrap: `ADMIN_EMAIL`, `ADMIN_INITIAL_PASSWORD` giữ nguyên cơ chế/default hiện có; không tạo hệ env mới hay công bố password.
- Optional provider: `DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`; `WP_SITE_URL`, `WP_USERNAME`, `WP_APP_PASSWORD`; `BRIGHTDATA_USERNAME`, `BRIGHTDATA_PASSWORD`, `BRIGHTDATA_HOST`, `BRIGHTDATA_PORT`. Password phải được provider cấp, không phải random app password.
- Optional khác trong config: `SERPAPI_KEY`, `SERPER_API_KEY`, `VALUESERP_API_KEY`, `PSI_API_KEY`, `PERPLEXITY_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `GROK_API_KEY`, `ORIGINALITY_API_KEY`, `GPTZERO_API_KEY`, `COPYLEAKS_API_KEY`, `COPYLEAKS_EMAIL`, `COPYLEAKS_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, Google service account/OAuth, Microsoft OAuth, Blogger/Tumblr và Matbao search. Dùng flow admin hiện có khi hỗ trợ; không tự thay cấu hình tenant bằng env.
- `.env.example` ghi các tích hợp optional dưới dạng chú thích, không có assignment rỗng/credential giả cho scanner. Điều này không bảo đảm scanner remote sẽ thay đổi hành vi.

## Frontend — giới hạn build/runtime chưa sửa

Port mặc định 3000, command standalone `node server.js`. `next.config.ts` tạo rewrites `/api/*` và `/media/*` lúc **build**. Cần `BACKEND_INTERNAL_URL` là origin backend tin cậy ở build arg; đổi biến này lúc runtime **không** cập nhật rewrite đã build. Không dùng `NEXT_PUBLIC_API_URL` cho hostname nội bộ; browser cần same-origin/public URL. Không chấp nhận localhost fallback trong deployment. Cần kiểm routing trên artifact thực tế, redirects không lộ internal host và auth/cookie hoạt động. Nếu Vibe chỉ inject runtime env, đây vẫn là blocker; cần thiết kế runtime proxy riêng có kiểm thử trước release. Không thêm open proxy trong slice này.

## Persistence và cutover

- Code mount media tại `data/media` tương đối cwd (`/app/data/media` trong Docker).
- Key manager dùng `KEY_STORAGE_PATH`, mặc định `/app/keys`, fallback `backend/keys`; OAuth/service-account paths cần map cùng dữ liệu tương ứng. `GOOGLE_SERVICE_ACCOUNT_JSON` được entrypoint ghi vào `/app/keys/service-account.json` nếu cấu hình.
- SQLite legacy mặc định trong database module là `./genseo_local.db`; Settings yêu cầu DATABASE_URL. Kiểm đúng URL/path cũ trước backup, không tạo DB rỗng thay dữ liệu nguồn.
- Chưa xác minh Vibe hỗ trợ volume/mount/path nào. Operator phải xác minh persistence qua restart, backup/restore và quyền file; không giả định filesystem container bền.
- Còn chờ source release mới, kiểm startup side effects, migration/PostgreSQL, auth/tenant isolation, worker queues, browser E2E, proxy runtime/build, security gate/dependency remediation và rollback. Chỉ cutover sau kiểm chứng; dùng một beta chuẩn, TTL và tài nguyên theo policy. Chưa có tuyên bố deployment ready.
