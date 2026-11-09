#!/usr/bin/env bash
# GenSeo AI template — khởi động 4 tiến trình trong một container (Phase 7).
# Một tiến trình chết → container thoát → nền tảng khởi động lại cả container
# (không để giao diện chạy tiếp trong khi API/worker đã chết mà không ai biết).
set -euo pipefail

export DEPLOY_MODE="${DEPLOY_MODE:-template}"

# CSDL/Redis do nền tảng cấp: chấp nhận vài tên biến phổ biến
if [ -z "${DATABASE_URL:-}" ] && [ -n "${POSTGRES_URL:-}" ]; then export DATABASE_URL="$POSTGRES_URL"; fi
if [ -z "${REDIS_URL:-}" ] && [ -n "${REDIS_URI:-}" ]; then export REDIS_URL="$REDIS_URI"; fi
: "${DATABASE_URL:?Thiếu DATABASE_URL — hãy gắn PostgreSQL cho website này}"
: "${REDIS_URL:?Thiếu REDIS_URL — hãy gắn Redis cho website này}"
export CELERY_BROKER_URL="${CELERY_BROKER_URL:-$REDIS_URL}"
export CELERY_RESULT_BACKEND="${CELERY_RESULT_BACKEND:-$REDIS_URL}"
# Lịch APScheduler chỉ chạy ở MỘT tiến trình (uvicorn 1 worker) — khoá tệp trong /tmp
export SCHEDULER_LOCK_PATH="${SCHEDULER_LOCK_PATH:-/tmp/genseo-scheduler.lock}"

cd /app/backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 \
  --proxy-headers --forwarded-allow-ips=127.0.0.1 &
celery -A app.celery_app:celery_app worker -Q critical,default,low_priority \
  -c "${CELERY_CONCURRENCY:-2}" --loglevel=info &
celery -A app.celery_app:celery_app beat --schedule /tmp/celerybeat-schedule --loglevel=info &

cd /app/web
HOSTNAME=0.0.0.0 PORT="${PORT:-3000}" node server.js &

wait -n
echo "[start.sh] một tiến trình đã dừng — thoát để nền tảng khởi động lại container" >&2
exit 1
