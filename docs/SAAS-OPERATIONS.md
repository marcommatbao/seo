# SAAS-OPERATIONS — Vận hành GenSeo AI dạng SaaS

**Đối tượng:** người vận hành Mắt Bão (role `superadmin`).
**Liên quan:** [SAAS-ONBOARDING-PLAN.md](SAAS-ONBOARDING-PLAN.md) (kế hoạch), [ARCH.md](ARCH.md) (kiến trúc), [GOOGLE-OAUTH-VERIFICATION.md](GOOGLE-OAUTH-VERIFICATION.md), [DISASTER_RECOVERY.md](DISASTER_RECOVERY.md).

Tài liệu phản ánh code tại thời điểm viết; mỗi mục có đường dẫn file để đối chiếu.

---

## 1. Tổng quan mô hình khách

- **Account** = một khách (doanh nghiệp/agency) — `backend/app/models/account.py`. Workspace (website) và User thuộc đúng một Account (`Workspace.account_id`, `User.account_id`).
- **Trạng thái** (`Account.status`): `pending` (tự đăng ký, chưa xác minh email) | `trial` | `active` | `suspended` | `closed`. Chỉ `trial`/`active` là "hoạt động" (`ACTIVE_STATUSES`).
- **Account id=1 "Mắt Bão nội bộ"** (slug `matbao-noi-bo`, plan `internal`, `allow_env_fallback=True`) do `backend/app/main.py` tự tạo khi boot và gán toàn bộ dữ liệu có sẵn vào đó. Chỉ account này được dùng khoá env của Mắt Bão (Gemini, DataForSEO…), service account Google, Telegram, WordPress env… Khách khác luôn `allow_env_fallback=False`: chưa tự nhập khoá = "chưa cấu hình", không rơi về khoá Mắt Bão (`backend/app/core/credentials.py`). Không thể tạm ngưng account 1 (PATCH trả 400).
- **superadmin** có `account_id = NULL`, không thuộc khách nào, thấy mọi thứ; vào Console khách (`/admin/accounts`) cần phiên 2FA (`require_mfa_if_admin`). Console **không** có đường nào đọc khoá API/token Google của khách.
- **Gói** (`DEFAULT_PLANS`, seed idempotent khi boot; `None` = không giới hạn). Số liệu Starter/Agency là **mặc định tạm**, chờ chủ sản phẩm chốt:

| Hạn mức | internal | starter | agency |
|---|---|---|---|
| Website (`max_websites`) | không giới hạn | 3 | 30 |
| Từ khoá theo dõi (`max_tracked_keywords`) | không giới hạn | 500 | 5000 |
| Trang/lần audit (`max_crawl_pages_per_audit`) | không giới hạn | 500 | 2000 |
| Lịch audit (`max_audit_schedules`) | không giới hạn | 3 | 30 |
| Thành viên (`max_members`) | không giới hạn | 3 | 20 |
| Kết nối Google (`max_google_connections`) | không giới hạn | 1 | 10 |

Hạn mức riêng cho từng khách: PATCH `plan_overrides_json` (vd `{"max_websites": 10}`), được ưu tiên hơn gói (`plan_limits.get_limit`).

---

## 2. Biến môi trường trên Coolify

Định nghĩa trong `backend/app/config.py`. **Không ghi giá trị thật vào repo/tài liệu.**

| Biến | Mặc định | Nếu thiếu / sai |
|---|---|---|
| `SIGNUP_ENABLED` | `true` | `false` → `POST /api/v1/signup` trả 403 "Đăng ký dùng thử đang tạm đóng". |
| `TRIAL_DAYS` | `14` | Số ngày dùng thử tính từ lúc khách xác minh email (hoặc lúc tạo thủ công trạng thái trial). |
| `SMTP_HOST`, `SMTP_FROM` | trống | Thiếu một trong hai = `smtp_configured()` sai → **không gửi được email** (xác minh, lời mời); API chỉ ghi log cảnh báo. Với tạo khách thủ công, response trả `owner_link` để gửi tay; với khách tự đăng ký lấy link bằng `POST /admin/accounts/{id}/owner-link`. (`services/email_service.py`) |
| `SMTP_PORT` | `587` | Cổng 465 thì đặt `SMTP_SSL=true`. |
| `SMTP_USER`, `SMTP_PASSWORD` | trống | Trống `SMTP_USER` = không đăng nhập SMTP (relay mở). |
| `SMTP_STARTTLS` / `SMTP_SSL` | `true` / `false` | Sai chế độ → lỗi kết nối, log `Gửi email ... thất bại`. |
| `BILLING_WEBHOOK_SECRET` | trống | **Phải ≥ 32 ký tự**, nếu không webhook trả **503** (`admin_accounts.py`). Dùng chung với cổng bán hàng để ký HMAC. |
| `FRONTEND_URL` | `http://localhost:3000` | Dùng dựng link trong email (`/verify-email#token=…`, `/accept-invite#token=…`, `/login`). Quên đặt ở production → khách nhận link `localhost`. |
| `GSC_CLIENT_ID`, `GSC_CLIENT_SECRET` | trống | Thiếu → khách không bấm được "Kết nối Google" (lỗi "Máy chủ chưa cấu hình OAuth client Google", `integrations/google_connection.py`). Redirect URI phải trùng đăng ký trên Google Cloud: `GOOGLE_OAUTH_REDIRECT_PATH` (mặc định `/api/v1/gsc-command/oauth/callback`). |
| `KEY_ENCRYPTION_SECRET` | trống | Khoá Fernet mã hoá khoá API và token Google của khách (`core/key_manager.py`, `core/encrypted_types.py`). **Thiếu hoặc không hợp lệ: không báo lỗi, chỉ log WARNING và lưu dạng `plain:`** (không mã hoá). Production bắt buộc đặt **trước** khi có khách nhập khoá, và **không được đổi/mất** về sau: giá trị `enc:` đã lưu sẽ không giải mã được (trả `None`, khoá coi như chưa cấu hình). |

Ngoài ra còn các biến hạ tầng (`JWT_SECRET_KEY` bắt buộc, token xác minh email ký bằng khoá JWT này, Redis…). Redis bắt buộc cho: token xác minh dùng một lần (Redis lỗi → 503), chống phát lại webhook (Redis lỗi → 503).

---

## 3. Vòng đời khách

### 3.1 Tự đăng ký
`backend/app/api/routes/signup.py`, trang `/signup`:
1. `POST /api/v1/signup` (email, tên công ty, gói `starter|agency`, `accept_terms`) — **không nhận mật khẩu**. Tạo Account `pending` + user admin với mật khẩu ngẫu nhiên. Phản hồi luôn giống nhau (không lộ email đã tồn tại).
2. Email xác minh chứa link `FRONTEND_URL/verify-email#token=…` (hiệu lực 72 giờ, dùng một lần).
3. `POST /api/v1/signup/verify` (token + mật khẩu ≥ 8 ký tự) → chủ email đặt mật khẩu, Account chuyển `trial`, `trial_ends_at = now + TRIAL_DAYS`.
4. `POST /signup/resend` gửi lại; `POST /signup/accept-invite` cho thành viên/chủ tài khoản do Mắt Bão tạo.

Đăng ký lại bằng email còn đang `pending` sẽ **thay** bản chờ cũ (chống chiếm chỗ email người khác).

### 3.2 Tạo khách thủ công
Console khách `/admin/accounts` → `POST /api/v1/admin/accounts` (`name`, `owner_email`, `plan_code`, `status` = `trial|active`, `billing_ref`). Tạo Account + user admin; gửi email mời. Chưa có SMTP → response có `owner_link`, gửi tay cho khách. Email đã có tài khoản → 400.

### 3.3 Kích hoạt / gia hạn
**Cách 1 — PATCH** `/api/v1/admin/accounts/{id}`: đổi `plan_code`, `status`, `trial_ends_at`, `paid_until`, `billing_ref`, `plan_overrides_json`. Quy tắc: `paid_until` ở quá khứ → 400; `status=active` mà `paid_until` cũ đã qua và không gửi `paid_until` mới → 400; mở lại `trial` mà hạn đã qua → tự cấp lại `TRIAL_DAYS` ngày.

**Cách 2 — Webhook** `POST /api/v1/billing/webhook` (công khai, ký HMAC):
- Header: `X-GenSeo-Timestamp` (giây Unix) và `X-GenSeo-Signature` = `hex(HMAC-SHA256(BILLING_WEBHOOK_SECRET, "{timestamp}." + body_thô))` (chấp nhận tiền tố `sha256=`). Lệch giờ > 300 giây → 401.
- Body JSON: `event_id` (bắt buộc, 8–100 ký tự, duy nhất mỗi sự kiện), `event` = `activate` | `suspend`, `account_id` **hoặc** `email` (email của **chủ** tài khoản; thành viên thường không khớp), `plan_code`, `paid_until` (ISO datetime), `billing_ref`.
- `activate`: bắt buộc `paid_until` (thiếu → 400); Account `pending`/`closed` → 409; thành công đặt `status=active`, `paid_until`, gỡ `suspended_at`, đổi gói nếu có `plan_code`. `suspend`: đặt `suspended`.
- Chống phát lại: `event_id` ghi Redis `billing:evt:{event_id}` (NX, giữ 7 ngày). Gửi lại cùng `event_id` → 200 `{"success": true, "duplicate": true}`, không xử lý lại.
- Không tìm thấy khách hoặc trỏ tới account 1 → 404.

### 3.4 Tạm ngưng
Đặt `status=suspended` (PATCH/webhook) hoặc hết hạn tự động (3.5). Hệ quả:
- API của khách trả **423** với `code: ACCOUNT_SUSPENDED` (hoặc `EMAIL_NOT_VERIFIED` khi `pending`) — `core/tenant.py` (`assert_same_account`, `assert_account_active`, `raise_if_inactive`).
- Job nền bỏ qua mọi website của khách (mục 5).
- Dữ liệu **không bị xoá**; bật lại bằng PATCH `status=trial|active` (nhớ `paid_until` mới nếu là `active`).

### 3.5 Hết hạn tự chuyển suspended
`effective_status()` trong `services/account_lifecycle.py`: `trial` có `trial_ends_at` đã qua, hoặc `active` có `paid_until` đã qua → chuyển `suspended` bằng UPDATE có điều kiện (webhook vừa gia hạn thì không bị ghi đè). Được gọi khi khách gọi API, khi Console liệt kê, và ở **mỗi lượt job nền** (`tenant_jobs.active_account_ids`) — không phụ thuộc khách đăng nhập. Lưu ý: `active` mà `paid_until` = NULL thì không bao giờ tự hết hạn.

---

## 4. Xoá dữ liệu khách

`backend/app/services/account_purge.py`. Chạy trong container backend:

```bash
# Chạy thử: chỉ đếm số dòng sẽ xoá theo bảng
python -m app.services.account_purge --account <id>

# Xoá thật
python -m app.services.account_purge --account <id> --execute --confirm-slug <slug-khách>
```

- **Từ chối** (kể cả khi chạy thử) khi: account 1 (không bao giờ xoá), account không tồn tại, trạng thái không thuộc `suspended|closed|pending` (khách `trial`/`active` phải tạm ngưng/đóng trước), DB có bảng nằm ngoài model mà mang cột `workspace_id`/`account_id`/`user_id`. Khi xoá thật còn từ chối nếu `--confirm-slug` sai.
- Thứ tự: (1) thu hồi phía Google mọi kết nối trong `google_connections` **và** token GSC cũ trên đĩa (`/app/keys/gsc_token_ws{id}.json*`), rồi xoá tệp token — lỗi Google thì **dừng, chưa xoá dữ liệu** (chạy lại được, phần đã thu hồi được bỏ qua); (2) xoá dữ liệu trong **một giao dịch** (nạp đủ mọi model rồi duyệt metadata: bảng có `workspace_id`, `account_id`, `user_id` và con theo khoá ngoại; bỏ qua khoá ngoại `ON DELETE SET NULL`; dòng do user của khách ghi trên website của khách KHÁC được giữ; lỗi thì rollback); (3) dọn khoá Redis của khách (best effort; phần còn lại tự hết hạn); (4) đếm lại — còn dòng mới ghi trong lúc xoá thì báo để chạy lại.
- Dòng `accounts` được **giữ làm bia mộ** (`status=closed`, slug, `suspended_at` = lúc xoá) để biết khách này đã bị xoá; mọi dữ liệu khác của khách (website, user, khoá API, kết nối Google, nhật ký của khách...) bị xoá.
- Mã thoát: 0 = ok, 2 = từ chối, 3 = còn sót dòng (chạy lại), 4 = Google chưa thu hồi được (chưa xoá gì, chạy lại sau).
- Chưa dọn: ảnh trong `data/media` (thư mục chung, không phân theo khách).
- Không hoàn tác. **Backup DB trước:** `docker-compose.yml` có service `pg_backup` (dump `postgres` mỗi 12 giờ — `BACKUP_INTERVAL_SECONDS=43200` — giữ 14 ngày, volume `pg_backups`; cùng máy chủ, không thay thế backup offsite — xem DISASTER_RECOVERY.md). Nên có dump ngay trước khi purge.
- Cache khoá trong bộ nhớ của process chạy lệnh được xoá; các process API khác thấy thay đổi sau tối đa ~30 giây (TTL cache).

---

## 5. Job nền theo khách

Các scheduler (APScheduler trong `services/*_scheduler.py`: rank, audit, index, geo_visibility, link, publish, ops_weekly, agent_monitor) và task Celery (`backend/app/tasks.py`) chạy theo website phải đi qua `services/tenant_jobs.py`:

- **Chỉ khách hoạt động:** `active_workspace_ids()` lọc website thuộc khách `trial/active` còn hạn; khách hết hạn được chuyển `suspended` ngay lượt đầu. Không tra được trạng thái (lỗi DB) → trả tập rỗng, bỏ qua lượt này (fail-closed).
- **Chạy bằng khoá của khách:** `workspace_job(ws_id)` đặt `tenant_scope`; khoá API tra theo khách sở hữu website, không rơi về khoá Mắt Bão. Khách chưa nhập khoá/chưa kết nối Google = "chưa cấu hình".
- **Trần chi phí nền tảng chỉ áp website nội bộ** (website dùng khoá Mắt Bão, `workspace_allows_platform`): `RANK_DAILY_KEYWORD_CAP` (mặc định 500, `0` = không giới hạn; `rank_scheduler.py`) và `GEO_SCAN_DAILY_GEMINI_CAP` (mặc định 300; `geo_visibility_scheduler.py`). Website khách bị giới hạn bởi hạn mức gói + khoá của chính họ. Tên "DAILY" nhưng thực tế tính theo lượt chạy.
- **Indexing API / URL Inspection bằng service account Mắt Bão** chỉ chạy cho website nội bộ (`index_manager._get_service_account` → `platform_resource_allowed`); khách đi qua OAuth Google của họ.
- **Log:** dòng log trong ngữ cảnh khách mang tiền tố `[account=N]` (`core/log_filter.py`), lọc log theo khách: `grep "\[account=7\]"`. Việc hệ thống không có tiền tố.
- **Mức log:** khách chưa cấu hình khoá/Google → **INFO** một dòng ("bỏ qua ws=… — chưa cấu hình"), không phải ERROR (`log_job_error`). Website nội bộ thiếu khoá vẫn là ERROR vì là sự cố thật.

---

## 6. Hạn mức & chống lạm dụng

| Cơ chế | Lỗi | Nguồn |
|---|---|---|
| Hạn mức gói (website, từ khoá, lịch audit, thành viên, kết nối Google) | **402** `PLAN_LIMIT_REACHED` kèm `metric`, `used`, `limit` | `services/plan_limits.py` (`check_or_raise`) |
| Số trang crawl mỗi lần audit vượt gói (`crawl_pages_per_audit`) | **402** `PLAN_LIMIT_REACHED` | `plan_limits.check_crawl_pages` |
| Hạn mức theo khách cho việc nặng: `audit_start` 20 lượt/giờ (`routes/seo_audit.py`), `bulk_scan_start` 10 lượt/giờ (`routes/index_mgr.py`), cộng dồn mọi thành viên | **429** `ACCOUNT_RATE_LIMITED` | `core/rate_limiter.enforce_account_quota` (Redis `quota:{action}:a{id}:…`; account 1 và superadmin không bị; Redis lỗi thì cho qua) |
| Đăng ký công khai | 429 (slowapi) | `signup`: 5/giờ, `verify`: 20/giờ, `resend`: 3/giờ, `accept-invite`: 20/giờ; thêm tối đa 3 thư/giờ cho một địa chỉ email (im lặng, vẫn trả phản hồi chung) |
| Cache theo khách | — | `core/credentials.cache_scope()` trả `a{account_id}` (hoặc `ap` khi job hệ thống); khoá cache chứa dữ liệu của khách phải mang tiền tố này để khách B không đọc được kết quả của khách A |

---

## 7. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân thường gặp / cách xử lý |
|---|---|
| Khách không nhận email xác minh | (1) SMTP chưa cấu hình (`SMTP_HOST`+`SMTP_FROM`) → xem log "SMTP chưa cấu hình"; lấy link bằng `POST /api/v1/admin/accounts/{id}/owner-link` rồi gửi tay (chủ đã xác minh thì 400). (2) Đã vượt 3 thư/giờ hoặc `resend` 3/giờ → chờ. (3) Email đã có tài khoản → khách nhận thư "đã đăng ký", không phải thư xác minh. (4) Link quá 72 giờ hoặc đã dùng → `LINK_INVALID`, bảo khách bấm gửi lại. (5) Kiểm `FRONTEND_URL` nếu link trỏ sai host. |
| Khách báo "tài khoản tạm ngưng" (423) | Xem trạng thái ở Console: hết `trial_ends_at` hoặc `paid_until` thì tự suspended (3.5), hoặc webhook `suspend`. Gia hạn: PATCH `status=active` + `paid_until` mới, hoặc webhook `activate`. `pending` hiển thị "xác minh email". |
| Job không chạy cho một khách | Khách có `trial/active` và còn hạn? Website `is_active`? Khách đã nhập khoá/kết nối Google chưa (log INFO "chưa cấu hình")? Lọc log `[account=N]`. Lỗi DB khi tra trạng thái → job bỏ qua lượt (có log ERROR "không tra được website đang hoạt động"). |
| Webhook 503 | `BILLING_WEBHOOK_SECRET` trống/ngắn hơn 32 ký tự, hoặc Redis không dùng được (chống phát lại). |
| Webhook 401 | Sai chữ ký, thiếu header, hoặc lệch giờ > 5 phút (kiểm đồng hồ cổng bán hàng; ký trên **body thô** đúng byte gửi đi). |
| Webhook 409 | `activate` cho khách đang `pending` (chưa xác minh email) hoặc `closed`. |
| Webhook 400 | Body không hợp lệ (sai kiểu, `event_id` < 8 ký tự), hoặc `activate` thiếu `paid_until`, hoặc `plan_code` không tồn tại. |
| Webhook 404 | Không tìm thấy account/chủ tài khoản theo `account_id`/`email`, hoặc trỏ account 1. |

---

## 8. Còn tồn / chưa làm

- **Google OAuth app chưa xác minh** (chế độ Testing): refresh token hết hạn sau 7 ngày, khách phải kết nối lại; chỉ test user được cấp quyền. Quy trình xác minh: [GOOGLE-OAUTH-VERIFICATION.md](GOOGLE-OAUTH-VERIFICATION.md).
- **Chưa có CI tự động chạy test**: repo không có `.gitlab-ci.yml` (cũng không có `.github/`). Test chạy tay.
- **Chưa kiểm trạng thái khách giữa job dài**: trạng thái chỉ kiểm khi bắt đầu lượt job; khách bị tạm ngưng khi job đang chạy sẽ chạy nốt lượt đó.
- Số liệu gói Starter/Agency là mặc định tạm, chờ chốt (SAAS-ONBOARDING-PLAN.md mục 9).
