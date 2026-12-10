# ARCH — Kiến trúc GenSeo AI v7.0

**Cập nhật:** 2026-04-28

---

## System Overview

```
Browser
  └── Next.js 15 (port 3000, Traefik expose)
        └── FastAPI (port 8000, internal)
              ├── PostgreSQL 15  — dữ liệu chính
              ├── Redis 7        — task queue + cache
              └── Celery Workers — xử lý nền
```

Toàn bộ services chạy qua Docker Compose. Chỉ frontend (port 3000) được expose ra ngoài qua Traefik. Backend giao tiếp nội bộ qua service name `api:8000`.

---

## Thư mục chính

### Backend (`/backend/`)
| Thư mục | Vai trò |
|---------|---------|
| `app/api/routes/` | FastAPI routers — mỗi file là một nhóm endpoint |
| `app/services/` | Business logic — ~50 service modules |
| `app/models/` | SQLAlchemy ORM models |
| `app/schemas/` | Pydantic request/response schemas |
| `app/tasks.py` | Celery task definitions |
| `app/celery_app.py` | Celery app config (3 queues: critical, default, low_priority) |
| `app/integrations/` | Wrapper cho external APIs |
| `app/core/` | Auth, dependencies, exceptions |
| `app/config.py` | Settings từ env vars (Pydantic Settings) |

### Frontend (`/frontend/src/`)
| Thư mục | Vai trò |
|---------|---------|
| `app/` | Next.js App Router — ~25 pages/modules |
| `components/` | Shared UI components |
| `services/` | API call layer (fetch wrapper) |
| `hooks/` | Custom React hooks |
| `types/` | TypeScript type definitions |
| `lib/` | Utilities |

---

## Celery Queue Strategy

| Queue | Workers | Dùng cho |
|-------|---------|----------|
| `critical` | 2 | Auth, indexing API, rank tracking realtime |
| `default` | 5 | Tạo nội dung, SERP analysis, audit crawl |
| `low_priority` | 2 | Weekly summary, decay scan, ROI report |
| `beat` | 1 | Cron scheduler — kích hoạt các scheduled tasks |

---

## Data Flow — Tạo bài viết

```
User chọn từ khoá
  → Frontend POST /api/content/generate
  → FastAPI enqueue Celery task (queue: default)
  → gemini_article.py gọi Gemini API (gemini-3-flash-preview)
  → content_image_generator.py gọi Imagen 4
  → Lưu draft vào PostgreSQL
  → (tuỳ chọn) wp_publisher.py POST lên WordPress REST API
  → Websocket / polling → Frontend hiển thị kết quả
```

## Data Flow — AIO Intelligence

```
Keyword trigger (manual / beat scheduler)
  → aio_intelligence_service.py
  → DataForSEO SERP API (AIO detection)
  → ValueSERP / SerpAPI (fallback AIO text extraction)
  → Gemini phân tích citation signals
  → Lưu vào PostgreSQL
  → Telegram alert nếu có thay đổi
```

---

## External Integrations

| Service | Dùng cho | Config key |
|---------|----------|-----------|
| Google Gemini | Tạo nội dung, phân tích, brief | `GEMINI_API_KEY` |
| Google Imagen 4 | Tạo ảnh bài viết | `GEMINI_API_KEY` (chung) |
| Google Search Console / GA4 | Traffic, click, impression data (chỉ đọc) | OAuth của khách (bảng `google_connections`); `GOOGLE_SERVICE_ACCOUNT_PATH` chỉ cho account nội bộ |
| DataForSEO | SERP data, keyword volume, AIO | `DATAFORSEO_LOGIN/PASSWORD` |
| SerpApi / ValueSERP | SERP fallback, AIO text extraction | `SERPAPI_KEY` |
| Perplexity | Research, competitor intel | `PERPLEXITY_API_KEY` |
| WordPress REST API | Xuất bản bài viết, upload media | Per-workspace credentials |
| Telegram Bot | Alerts, weekly report | `TELEGRAM_BOT_TOKEN` |

---

## Multi-tenant Model (SaaS)

Vận hành chi tiết cho superadmin: [SAAS-OPERATIONS.md](SAAS-OPERATIONS.md). Kế hoạch và lịch sử các phase: [SAAS-ONBOARDING-PLAN.md](SAAS-ONBOARDING-PLAN.md).

- **Account** (`app/models/account.py`) = một khách. `Workspace` (website) và `User` thuộc đúng một Account (`account_id`). Account id=1 "Mắt Bão nội bộ" (`allow_env_fallback=True`) giữ toàn bộ dữ liệu có sẵn; chỉ account này dùng khoá env của Mắt Bão. Trạng thái: `pending | trial | active | suspended | closed`; gói: `internal | starter | agency` (hạn mức trong bảng `plans` + `plan_overrides_json`, kiểm ở `app/services/plan_limits.py`).
- **Workspace** = một website của khách: domain riêng, GSC property, WP site riêng.
- **Phân quyền:** `superadmin` (không thuộc account, thấy mọi thứ) > `admin` > `editor` > `viewer` (trong phạm vi account của user).
- **Tenant guards** (`app/core/tenant.py`): `assert_same_account` (404 nếu workspace thuộc khách khác, 423 nếu khách tạm ngưng), `assert_account_active`, `accessible_workspace_ids`, `is_platform_admin`. Tra chủ sở hữu lỗi thì fail-closed (503).
- **Phân giải khoá theo khách** (`app/core/credentials.py`): contextvar `tenant_scope` (đặt khi xác thực request, hoặc bằng `tenant_scope(workspace_id=...)` cho job nền). `Settings.__getattribute__` (`app/config.py`) chuyển mọi lần đọc trường khoá (`GEMINI_API_KEY`, `DATAFORSEO_*`, ...) sang `resolve_field()`: không có ngữ cảnh -> khoá env; khách có khoá riêng -> khoá của khách; account nội bộ -> env; còn lại -> `None` ("chưa cấu hình"). Tài nguyên chỉ của Mắt Bão (`PLATFORM_ONLY_FIELDS`: service account, Telegram, proxy...) không bao giờ trả cho khách. Khoá cache của khách mang tiền tố `cache_scope()`.
- **Kho khoá của khách** (`app/models/tenant_credential.py`, bảng `tenant_credentials`): mỗi (account, provider) một dòng, cột `secret` kiểu `EncryptedString` (Fernet, `KEY_ENCRYPTION_SECRET`); API chỉ trả fingerprint + trạng thái, không trả khoá.
- **Kết nối Google** (`app/integrations/google_connection.py`, bảng `google_connections`): OAuth hợp nhất GSC + GA4 chỉ đọc (state + PKCE + nonce), token mã hoá trong DB, tự refresh có khoá Redis. **Không còn** file token `/app/keys/gsc_token_ws{id}.json` theo workspace như bản trước (`app/core/key_manager.py` vẫn là bộ mã hoá chung, nạp `KEY_ENCRYPTION_SECRET`).
- **Job nền** (`app/services/tenant_jobs.py`): scheduler/Celery chỉ chạy website của khách đang hoạt động (`active_workspace_ids`; khách hết hạn được chuyển `suspended` qua `effective_status` trong `account_lifecycle.py`), bọc từng website bằng `workspace_job()`; log mang tiền tố `[account=N]` (`app/core/log_filter.py`).
- **Vòng đời và chống lạm dụng:** đăng ký/xác minh (`routes/signup.py`), Console khách + webhook thanh toán HMAC (`routes/admin_accounts.py`), xoá dữ liệu khách (`services/account_purge.py`), hạn mức theo khách (`enforce_account_quota` trong `core/rate_limiter.py`).

### CDP M2 internal evidence boundary (2026-12-10)
`cp_evidence_reviews` is an independent, one-row-per-CPItem extension, registered by existing
content_planner imports before startup create_all. Scoped admin/editor GET/PUT checks internal CDP site,
item/plan/article alignment; SQL version predicate prevents lost writes. Generic CPActivity records actor only.
No relationship/serialization into brief, Article, export or provider context. Existing ContentItemModal mounts
`components/content-evidence/EvidencePanel` with abort-on-scope-change and persisted readback.
Migration/preconditions/limits: [M2 contract](API-CDP-SEO-GEO.md).
