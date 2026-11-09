# Disaster Recovery — GenSeo AI

> Stack thực tế: **Coolify** deploy một **docker-compose** (services: `api`,
> `worker_critical/default/low`, `beat`, `frontend`, `redis`, `postgres`).
> PostgreSQL chạy như một **service trong compose** (volume `pg_data`), KHÔNG
> phải "database resource" do Coolify quản lý riêng.

## Mục tiêu (đề xuất)
- **RTO** (thời gian phục hồi): < 2 giờ
- **RPO** (mất tối đa dữ liệu): ≤ 24 giờ

## 1. Backup — làm Ở TẦNG HẠ TẦNG (khuyến nghị)

App **không** tự chạy backup service (cố tình — sửa `docker-compose.yml` sai có
thể sập cả stack). Chọn 1 trong 2:

### Cách A — Coolify scheduled backup (ưu tiên nếu Postgres là Coolify DB resource)
Nếu tách Postgres thành Coolify *Database* resource: bật **Scheduled Backups**
trong Coolify UI → cấu hình cron + **S3 destination** (offsite). Đây là cách an
toàn nhất, có offsite sẵn.

### Cách B — Cron pg_dump trên host + offsite (nếu giữ Postgres trong compose)
Thêm cron trên **host** (không sửa compose của app):
```bash
# /etc/cron.d/genseo-backup  — 02:30 hằng ngày (lệch giờ rank-check 02:00)
30 2 * * * root docker exec <postgres_container> pg_dump -U genseo -d genseo \
  | gzip > /opt/backups/genseo_$(date +\%Y\%m\%d).sql.gz \
  && find /opt/backups -name 'genseo_*.sql.gz' -mtime +30 -delete
```
**BẮT BUỘC offsite**: backup để cùng ổ với DB = mất cả hai nếu ổ/host chết.
Đẩy lên S3/B2 sau khi dump:
```bash
... && aws s3 cp /opt/backups/genseo_$(date +\%Y\%m\%d).sql.gz s3://genseo-backups/
```
(Tùy chọn) ghi `date -u +%s > /opt/backups/last_backup_epoch` và mount thư mục
đó (read-only) vào container `api` tại `/backups` → endpoint `/health/detailed`
sẽ báo "backup mới nhất X giờ trước".

## 2. Health monitoring (đã có trong app)
- `GET /api/v1/health/detailed` (superadmin) — Postgres / Redis / Celery / disk /
  backup freshness. Indicator hiển thị ở sidebar admin.
- Celery `daily-infra-health-check` (09:00) — gửi Telegram ops alert **chỉ khi có
  sự cố**. Cần set env `OPS_TELEGRAM_BOT_TOKEN` + `OPS_TELEGRAM_CHAT_ID` (nếu
  chưa set → chỉ log, không gửi).

## 3. Quy trình Restore

### Bước 1 — Lấy file backup
```bash
# Từ S3:
aws s3 cp s3://genseo-backups/genseo_YYYYMMDD.sql.gz ./
# Hoặc từ Coolify backup UI → download
```

### Bước 2 — Dừng app (giữ Postgres chạy)
Trong Coolify: stop services `api`, `worker_*`, `beat` (giữ `postgres`).
```bash
docker stop <api> <worker_critical> <worker_default> <worker_low> <beat>
```

### Bước 3 — Restore vào Postgres
```bash
gunzip -c genseo_YYYYMMDD.sql.gz | docker exec -i <postgres_container> \
  psql -U genseo -d genseo
```
> Nếu cần restore "sạch": tạo DB mới rồi đổi `DATABASE_URL`, an toàn hơn ghi đè.

### Bước 4 — Verify
```bash
docker exec <postgres_container> psql -U genseo -d genseo \
  -c "SELECT COUNT(*) FROM workspaces; SELECT COUNT(*) FROM articles;"
```

### Bước 5 — Khởi động lại + redeploy
Coolify → redeploy (hoặc `docker start` các service đã dừng).

### Bước 6 — Checklist sau restore
- [ ] `GET /api/v1/health/detailed` → overall `ok`
- [ ] Đăng nhập hoạt động
- [ ] Rank Tracker / Articles còn dữ liệu
- [ ] Celery workers > 0 (mục `celery` trong health)
- [ ] Test publish 1 bài nháp

## 4. Lưu ý quan trọng trước khi onboard khách ngoài
- **Offsite là bắt buộc** — backup cùng ổ DB không phải DR.
- **Mã hóa**: secret trong DB đã mã hóa at-rest (EncryptedString), nhưng file
  dump chứa ciphertext + cấu trúc → vẫn nên mã hóa file backup khi để offsite.
- **Test restore định kỳ** — backup chưa test restore = chưa có backup.
- **KEY_ENCRYPTION_SECRET** phải được backup AN TOÀN riêng (không nằm trong DB).
  Mất key = không giải mã được secret đã mã hóa, dù restore DB thành công.
