# GenSeo AI — bản TEMPLATE cho Vibe Host (Phase 7)
# ─────────────────────────────────────────────────
# MỘT container chạy cả giao diện (Next.js) + API (FastAPI) + worker + beat (Celery),
# để vừa gói Vibe Host Basic: website này + PostgreSQL + Redis = 3 chỗ.
# Build context = GỐC repo (scripts/export_template.sh đặt tệp này thành /Dockerfile).
# Chỉ cổng 3000 (Next.js) mở ra ngoài; API nghe 127.0.0.1:8000, Next.js chuyển /api/* vào.

# ── 1. Giao diện ──────────────────────────────────────────────────────
FROM node:22-bookworm-slim AS web-deps
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

FROM node:22-bookworm-slim AS web-build
WORKDIR /web
COPY --from=web-deps /web/node_modules ./node_modules
COPY frontend/ ./
# API gọi cùng tên miền (đường tương đối) — bản cài không biết trước tên miền của mình
ENV NEXT_TELEMETRY_DISABLED=1 \
    NEXT_PUBLIC_DEPLOY_MODE=template \
    NEXT_PUBLIC_API_URL= \
    BACKEND_INTERNAL_URL=http://127.0.0.1:8000
RUN npm run build

# ── 2. Chạy ───────────────────────────────────────────────────────────
FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DEPLOY_MODE=template \
    NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production
RUN apt-get update && apt-get install -y --no-install-recommends curl gcc libpq-dev \
    && rm -rf /var/lib/apt/lists/*
# Node (cùng glibc bookworm) chỉ để chạy server.js của Next standalone
COPY --from=web-build /usr/local/bin/node /usr/local/bin/node

WORKDIR /app/backend
COPY backend/requirements.txt backend/constraints.txt ./
RUN pip install --no-cache-dir --retries 5 --timeout 120 -r requirements.txt -c constraints.txt
COPY backend/ ./

WORKDIR /app/web
COPY --from=web-build /web/public ./public
COPY --from=web-build /web/.next/standalone ./
COPY --from=web-build /web/.next/static ./.next/static

COPY deploy/vibehost-template/start.sh /app/start.sh
RUN chmod +x /app/start.sh && mkdir -p /app/backend/data/media

EXPOSE 3000
HEALTHCHECK --interval=60s --timeout=10s --start-period=120s \
  CMD curl -fsS http://127.0.0.1:3000/api/v1/health/self >/dev/null || exit 1
CMD ["/app/start.sh"]
